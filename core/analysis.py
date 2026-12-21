"""Avaliação de partida (game review) com Stockfish — Beta 75.

Desenho do algoritmo (documentação completa em ``AVALIACAO.md``):

1. **Duas passadas de motor dentro de um orçamento fechado.** A primeira
   varre todas as posições com MultiPV=5; a segunda gasta a maior parte
   do orçamento refinando (MultiPV=8, mais tempo) só as posições
   críticas: mate, lance fora das linhas principais, alternativas
   empatadas, grande oscilação ou classificação perto de um limiar.
   Teoria, lance único e posição terminal recebem pouco/nenhum tempo.
2. **Perda medida na mesma busca.** A qualidade do lance jogado é
   comparada com o melhor lance usando os candidatos MultiPV da
   *mesma* posição/busca. Isso evita o ruído clássico de comparar a
   avaliação da posição anterior com uma busca independente da posição
   seguinte (horizonte e profundidade diferentes fingindo ganho/perda).
   A busca da posição seguinte só é usada quando o lance jogado ficou
   fora das linhas devolvidas pelo motor.
3. **Escala única de pontos esperados (0–100).** Centipawns viram
   chance pela fórmula pública do Lichess; mate tem tratamento próprio
   por distância (mate em 1 vale mais que mate em 10, e perder mate
   forçado nunca é um lance comum).
4. **Mineral = qualidade × dificuldade × contexto.** Não basta ser o
   melhor lance: raridade exige gap para a segunda alternativa, poucas
   alternativas razoáveis e posição complexa/crítica. Lance único,
   forçado ou recaptura óbvia tem teto de raridade. Perder pontos numa
   posição já decidida pesa menos que perder os mesmos pontos numa
   posição igualada — salvo quando cruza a fronteira do resultado
   (vitória → empate/derrota, mate perdido/cedido).
5. **Precisão sem ajuste arbitrário.** Precisão do lance pela fórmula
   pública do Lichess sobre a perda *efetiva* (contextualizada);
   precisão da partida combinando média ponderada por volatilidade
   local e média harmônica (uma capivarada não some no meio de lances
   triviais). Teoria e lance único/forçado não entram na média.

Sem números na classificação, sem critério de sacrifício e com Livro
para teoria, como o Gabriel definiu. O resultado é cacheado por
partida; ``PRECISION_VERSION`` invalida qualquer cache de algoritmo
anterior.
"""
import hashlib
import logging
import math
import os
import time
from dataclasses import dataclass

import chess
import chess.engine

from core.engine import ENGINE_SLOTS, engine_version_fingerprint, stockfish_engine  # Beta 289 (500#352)
from core.opening_book import book_info, opening_book_stats, warm_opening_book
from core.metrics import record_counter  # Beta 226 (500#220): contadores por área

logger = logging.getLogger("capybara_analysis")

# Beta 75: qualquer cache gravado por algoritmo anterior (versão <= 6)
# é ignorado. A segunda revisão 5x corrigiu tetos no quase-melhor,
# calibração de mate adiado/apressado, MultiPV incompleto, recaptura
# óbvia por valor, prazo/reuso da 1ª passada e saneamento numérico.
PRECISION_VERSION = 88  # Beta 290: precisao sem desconto duplo + forçado so quando jogado + harmonica 50%

# Beta 225 (500#380): cancelamento cooperativo da análise de partida
# inteira. O endpoint registra um evento por análise em andamento e
# o loop confere antes de cada posição (1ª passada e refinamento);
# cancelado, sai na hora com esta exceção — nada é gravado em cache
# e o slot do motor é liberado no finally da rota. Sem evento (todos
# os outros chamadores), o comportamento é o de sempre.
class AnalysisCancelled(Exception):
    """Análise cancelada pelo cliente (saiu da revisão)."""

# Orçamento total de busca da revisão. O teto protege o timeout do
# servidor no Render grátis; partidas curtas usam menos que o teto.
# Latência (relato do Hugo via Gabriel): antes 0,6 s/posição x fator
# 1,75 = 1,05 s/posição com teto de 42 s (partida de 40 lances =
# 41 posições batia no teto; a espera passava de 20 s no celular).
# Agora 0,4 x 1,75 = 0,70 s/posição com teto de 30 s (-33% por
# posição, -29% no teto): 40 lances -> 28,7 s, 20 lances -> 14,7 s.
# O corte é proporcional nas duas passadas (varredura MultiPV=5 fica
# com 40% = 0,28 s/posição em média; refinamento MultiPV=8 segue
# concentrado nas posições críticas, teto de 2,2 s/posição intacto),
# então a qualidade cai pouco: quem perde tempo é a posição comum,
# não a crítica. Env CAPYBARA_ANALYSIS_TOTAL_BUDGET_SECONDS ainda
# pode ampliar o TETO em servidor maior (a fórmula por posição não
# muda). Fórmula pública p/ o front estimar o ETA antes de pedir:
#   eta = min(teto, max(2, (lances + 1) * 0,70))
# (analysis_eta_seconds abaixo; o payload devolve os mesmos números
# em 'analysis_eta'.)
ANALYSIS_TOTAL_BUDGET_SECONDS = 30.0
ANALYSIS_SECONDS_PER_POSITION = 0.4
ANALYSIS_BUDGET_FACTOR = 1.75
ANALYSIS_MIN_BUDGET_SECONDS = 2.0
# Efetivo por posição (base x fator): 0,70 s — é este o número do ETA.
ANALYSIS_BUDGET_SECONDS_PER_POSITION = round(
    ANALYSIS_SECONDS_PER_POSITION * ANALYSIS_BUDGET_FACTOR, 6)  # 0,70 exato
ANALYSIS_FIRST_PASS_SHARE = 0.40
ANALYSIS_FIRST_PASS_MULTIPV = 5
ANALYSIS_REFINEMENT_MULTIPV = 8
ANALYSIS_MAX_REFINEMENT_SECONDS = 2.2
# Beta 143: teto absoluto de uma busca de posição. É o maior teto de
# refinamento configurável por env (10 s, ver _ANALYSIS_ENV): antes
# _evaluate_position cortava qualquer busca em 5 s, então configurar
# refinamento de 6–10 s alocava tempo que a busca nunca usava. O
# prazo duro da análise continua mandando — quem chama corta pelo
# orçamento restante antes de despachar.
ANALYSIS_MAX_POSITION_SECONDS = 10.0

# Beta 142 (500#379): servidor maior pode ampliar o orçamento sem
# editar código, por variáveis de ambiente lidas a cada análise
# (trocar a env e reiniciar basta; valor inválido/fora da faixa cai
# no padrão ou é limitado à faixa segura). Os padrões acima seguem
# valendo para o Render grátis. Faixas: orçamento 5–300 s, fatia da
# 1ª passada 10–90%, MultiPV 1–16 (refinamento nunca abaixo da
# varredura), teto de refinamento 0,5–10 s por posição.
_ANALYSIS_ENV = {
    'total_budget_seconds': ('CAPYBARA_ANALYSIS_TOTAL_BUDGET_SECONDS',
                             ANALYSIS_TOTAL_BUDGET_SECONDS, 5.0, 300.0),
    'first_pass_share': ('CAPYBARA_ANALYSIS_FIRST_PASS_SHARE',
                         ANALYSIS_FIRST_PASS_SHARE, 0.10, 0.90),
    'first_pass_multipv': ('CAPYBARA_ANALYSIS_FIRST_PASS_MULTIPV',
                           ANALYSIS_FIRST_PASS_MULTIPV, 1, 16),
    'refinement_multipv': ('CAPYBARA_ANALYSIS_REFINEMENT_MULTIPV',
                           ANALYSIS_REFINEMENT_MULTIPV, 1, 16),
    'max_refinement_seconds': ('CAPYBARA_ANALYSIS_MAX_REFINEMENT_SECONDS',
                               ANALYSIS_MAX_REFINEMENT_SECONDS, 0.5,
                               ANALYSIS_MAX_POSITION_SECONDS),
}


def analysis_budget_config() -> dict:
    """Orçamento efetivo da análise (padrões + env do servidor)."""
    config = {}
    for key, (env_name, default, low, high) in _ANALYSIS_ENV.items():
        raw = os.environ.get(env_name)
        try:
            value = float(raw) if raw not in (None, '') else float(default)
        except (TypeError, ValueError, OverflowError):
            value = float(default)
        if not math.isfinite(value):
            value = float(default)
        value = max(float(low), min(float(high), value))
        config[key] = int(value) if isinstance(default, int) else value
    # Refinamento com menos linhas que a varredura perderia precisão
    # em vez de ganhar: o piso é a própria varredura configurada.
    config['refinement_multipv'] = max(
        config['refinement_multipv'], config['first_pass_multipv'])
    return config


def analysis_budget_for_positions(positions, seconds_per_position=None,
                                  config=None) -> float:
    """Orçamento (s) p/ `positions` posições: a fórmula única.

    min(teto, max(piso, posições x base x fator)) — com os padrões,
    min(30, max(2, posições x 0,70)). analyze_game e o ETA do front
    leem daqui, sem cada um remontar a conta e divergir."""
    if config is None:
        config = analysis_budget_config()
    base = _finite_positive(
        ANALYSIS_SECONDS_PER_POSITION if seconds_per_position is None
        else seconds_per_position, ANALYSIS_SECONDS_PER_POSITION)
    try:
        count = max(1, min(100_001, int(positions)))  # teto anti-overflow
    except (TypeError, ValueError, OverflowError):
        count = 1
    return round(min(config['total_budget_seconds'],
                     max(ANALYSIS_MIN_BUDGET_SECONDS,
                         count * base * ANALYSIS_BUDGET_FACTOR)), 6)


def analysis_eta_seconds(plies, config=None) -> float:
    """ETA (s) da análise de uma partida com `plies` meios-lances.

    Posições = lances + 1 (a inicial também é avaliada). É teto de
    orçamento, não promessa de relógio: livro/repetição/terminal
    gastam menos, então o tempo real costuma ficar abaixo."""
    try:
        count = max(0, int(plies))
    except (TypeError, ValueError, OverflowError):
        count = 0
    return analysis_budget_for_positions(count + 1, config=config)


def _budget_fingerprint(config=None) -> str:
    """Orçamento muda a precisão: cache de outro orçamento não serve."""
    if config is None:
        config = analysis_budget_config()
    material = '|'.join(f'{key}={config[key]}' for key in sorted(config))
    # Base/fator da fórmula por posição também são orçamento: mudar
    # 0,4/1,75 sem mudar o teto não pode servir cache do cálculo
    # antigo (partida curta nem encosta no teto).
    material += (f'|spp={ANALYSIS_SECONDS_PER_POSITION}'
                 f'|factor={ANALYSIS_BUDGET_FACTOR}')
    return 'orcamento-' + hashlib.sha256(
        material.encode('utf-8')).hexdigest()[:16]


def _default_budget_fingerprint() -> str:
    defaults = {key: default for key, (_env, default, _lo, _hi)
                in _ANALYSIS_ENV.items()}
    return _budget_fingerprint(defaults)


def book_version_fingerprint() -> str:
    """Beta 137 (500#364): identidade do Livro usado na análise.

    Combina o checksum esperado do banco empacotado (constante que o
    rebuild do livro atualiza junto), os contadores do banco
    carregado e o fallback legado. Livro novo, livro que parou de
    carregar ou fallback alterado mudam a impressão e invalidam o
    cache: classificação de teoria velha não é servida como atual.
    """
    from core import opening_book as _book_module
    stats = opening_book_stats()
    material = "|".join([
        str(getattr(_book_module, '_EXPECTED_SHA256', '')),
        str(bool(stats.get('loaded'))),
        str(stats.get('positions', 0)),
        str(stats.get('named', 0)),
        hashlib.sha256(
            "\n".join(BOOK_LINES).encode("utf-8")).hexdigest()[:12],
    ])
    return "livro-" + hashlib.sha256(
        material.encode("utf-8")).hexdigest()[:16]


def analysis_cache_versions() -> dict:
    """Beta 137 (500#364): versões gravadas junto do cache."""
    return {
        'engine_version': engine_version_fingerprint(),
        'book_version': book_version_fingerprint(),
        # Beta 142 (500#379): ampliar o orçamento por env invalida o
        # cache calculado com orçamento menor (e vice-versa).
        'budget_version': _budget_fingerprint(),
    }


def analysis_cache_versions_match(payload) -> bool:
    """Beta 137 (500#364): cache sem os campos ou com versão
    divergente (motor/livro trocados desde o cálculo) não serve."""
    if not isinstance(payload, dict):
        return False
    current = analysis_cache_versions()
    return (payload.get('engine_version') == current['engine_version']
            and payload.get('book_version') == current['book_version']
            # Cache anterior a este campo foi calculado no orçamento
            # padrão: só invalida se o servidor mudou o orçamento.
            and payload.get('budget_version',
                            _default_budget_fingerprint())
            == current['budget_version'])

PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
                chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

# Beta 142 (300#194): TODOS os limiares de mineral num lugar só.
# Antes estavam espalhados por classify_move, difficulty_score,
# effective_loss e AVALIACAO.md (que agora só espelha esta tabela).
# Mudar um mineral = mudar aqui e na tabela do documento.
# Perda efetiva mínima -> mineral (da pior para a melhor faixa).
MINERAL_LOSS_THRESHOLDS = (
    (30.0, 'capivara'), (20.0, 'gafe'), (12.0, 'erro'),
    (6.5, 'imprecisao'), (3.5, 'ok'), (1.6, 'bom'),
)
# Dificuldade mínima -> raridade do melhor lance.
MINERAL_RARITY_THRESHOLDS = (
    (72.0, 'super_brilhante'), (55.0, 'brilhante'),
    (35.0, 'excelente'),
)
NEAR_BEST_MAX_LOSS = 0.75       # quase-melhor: perda até isto
NEAR_BEST_MIN_DIFFICULTY = 55.0  # ...numa posição difícil assim
# Dificuldade: pesos de cada componente (soma limitada a 100).
DIFFICULTY_GAP_MAX_POINTS = 55.0
DIFFICULTY_GAP_SATURATION = 25.0
DIFFICULTY_SCARCITY_POINTS = {1: 30.0, 2: 22.0, 3: 15.0, 4: 9.0, 5: 5.0}
DIFFICULTY_CRITICALITY_POINTS = 5.0
# Pisos de perda efetiva ligados a mate (ver effective_loss).
MATE_LOST_FLOORS = ((85.0, 12.0), (65.0, 20.0), (0.0, 32.0))
MATE_CONCEDED_FLOORS = ((25.0, 32.0), (10.0, 20.0), (0.0, 12.0))

CATEGORIES = {
    'livro': {'label': 'Livro (teoria)', 'icon': '', 'color': '#a16207'},
    'super_brilhante': {'label': 'Diamante rosa', 'icon': '', 'color': '#ec4899'},
    'brilhante': {'label': 'Diamante', 'icon': '', 'color': '#06b6d4'},
    'excelente': {'label': 'Diamante preto', 'icon': '◆', 'color': '#111827'},
    'melhor': {'label': 'Rubi', 'icon': '', 'color': '#dc2626'},
    'bom': {'label': 'Esmeralda', 'icon': '', 'color': '#16a34a'},
    'ok': {'label': 'Ouro', 'icon': '', 'color': '#eab308'},
    'imprecisao': {'label': 'Cobre', 'icon': '', 'color': '#ea580c'},
    'erro': {'label': 'Ferro', 'icon': '', 'color': '#64748b'},
    'gafe': {'label': 'Carvão', 'icon': '●', 'color': '#1f2937'},
    'capivara': {'label': 'Pedra (capivarada)', 'icon': '', 'color': '#78716c'},
}

# Beta 73: o Livro de verdade é o banco de posições de teoria em
# core/opening_book.py (3.865 linhas nomeadas, detecção por posição,
# transposição conta). As linhas abaixo são só fallback legado para o
# caso de o arquivo de dados estar ausente/corrompido — nunca a fonte
# principal, porque prefixo curto marcava teoria só nos primeiros
# lances e ignorava transposição.
BOOK_LINES = [
    'e2e4 e7e5 g1f3 b8c6 f1b5', 'e2e4 e7e5 g1f3 b8c6 f1c4',
    'e2e4 e7e5 g1f3 g8f6', 'e2e4 c7c5 g1f3', 'e2e4 e7e6 d2d4',
    'e2e4 c7c6 d2d4', 'e2e4 d7d6 d2d4', 'e2e4 d7d5',
    'd2d4 d7d5 c2c4', 'd2d4 g8f6 c2c4', 'd2d4 d7d5 g1f3',
    'c2c4 e7e5', 'c2c4 c7c5', 'g1f3 d7d5', 'g1f3 g8f6',
    'e2e4 e7e5 f1c4', 'e2e4 e7e5 d2d4', 'd2d4 f7f5',
    'e2e4 g7g6 d2d4', 'e2e4 b7b6 d2d4',
]
BOOK_PREFIXES = set()
for _line in BOOK_LINES:
    _parts = _line.split()
    for _i in range(1, len(_parts) + 1):
        BOOK_PREFIXES.add(' '.join(_parts[:_i]))


def _book_infos(boards, moves_uci):
    """Info de livro por lance: posição *resultante* está na teoria?

    Com o banco carregado, só a posição manda (transposição conta).
    Sem banco (arquivo ausente), cai para os prefixos legados para a
    revisão não perder o Livro por completo.
    """
    infos = [book_info(board) for board in boards[1:]]
    if not opening_book_stats()['loaded']:
        infos = [
            {'eco': None, 'name': None}
            if ' '.join(moves_uci[:index + 1]) in BOOK_PREFIXES else None
            for index in range(len(moves_uci))
        ]
    # Beta 74: Livro é transição teórica, não só pousar numa posição
    # conhecida depois de sair da teoria. A posição anterior também
    # precisa ser teórica (o 1º lance parte da posição inicial). Isso
    # preserva transposições — nelas as posições intermediárias também
    # estão no banco — e impede que um retorno acidental ao banco
    # esconda o lance da precisão como se fosse teoria jogada.
    for index in range(1, len(infos)):
        if infos[index - 1] is None:
            infos[index] = None
    return infos


def _clamp(value, low, high):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # Beta 84: inteiro gigante/inf volta ao piso
        return float(low)
    if math.isnan(number):
        return float(low)
    return max(low, min(high, number))


def _finite_positive(value, fallback):
    """Beta 74: orçamento/tempo inválido não vira busca infinita/NaN."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # Beta 84
        return float(fallback)
    return number if math.isfinite(number) and number > 0 else float(fallback)


def _finite_clamp(value, low, high, fallback=None):
    """Beta 75: NaN/infinito/tipo errado nunca atravessa o classificador."""
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # Beta 84
        number = float(low if fallback is None else fallback)
    if not math.isfinite(number):
        number = float(low if fallback is None else fallback)
    return max(float(low), min(float(high), number))


def _safe_count(value, fallback=0, maximum=1000):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):  # Beta 84
        return fallback
    if not math.isfinite(number):
        return fallback
    return max(0, min(maximum, int(number)))


def win_pct(cp_white: float) -> float:
    """Chance das brancas (0–100) a partir de centipawns (fórmula Lichess)."""
    cp = _clamp(cp_white, -1500.0, 1500.0)
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def expected_white(cp_white=None, mate_white=None) -> float:
    """Pontos esperados das brancas (0–100), com mate por distância.

    Mate não é "cp infinito igual para todos": mate em 1 fica colado
    em 100, mate longo fica um pouco abaixo (ainda é vitória forçada,
    mas há mais lances para errar). O mesmo vale, espelhado, para mate
    sofrido. Sem mate, usa a curva logística do Lichess.
    """
    if mate_white is not None:
        try:
            mate = int(mate_white)
        except (TypeError, ValueError, OverflowError):  # Beta 84: mate inf vira sem mate
            mate = 0
        # Beta 87 (D5): mate inteiro gigante estourava OverflowError no
        # float da escala abaixo — limita à faixa que o cache já valida.
        mate = max(-1000, min(1000, mate))
        # Beta 74: mate forçado fica sempre acima de qualquer vantagem
        # em centipeões (o teto da curva é ~99,60 em +1500cp). A escala
        # anterior punha mate em 5+ abaixo de +1500cp e podia eleger um
        # lance sem mate como "melhor" que o mate forçado.
        if mate > 0:
            return 100.0 - min(0.38, 0.04 + 0.02 * (mate - 1))
        if mate < 0:
            return min(0.38, 0.04 + 0.02 * (abs(mate) - 1))
        # Beta 132 (500#378): mate 0 e terminal — sinal vem do cp, nao
        # cai na curva logistica (0 cp virava 50% em posicao decidida).
        try:
            _cp0 = float(cp_white)
        except (TypeError, ValueError, OverflowError):  # Beta 133: cp gigante
            _cp0 = 0.0
        return 100.0 if _cp0 > 0 else (0.0 if _cp0 < 0 else 50.0)
    return win_pct(_finite_clamp(cp_white, -1500.0, 1500.0, 0.0))


def _score_white(score):
    """(cp das brancas, mate das brancas ou None), tolerante a lixo."""
    white = score.white()
    if white.is_mate():
        mate = white.mate()
        if mate is None:
            return 0, None
        # cp de exibição preserva o sinal e ordena mates mais curtos
        # acima dos longos, sem fingir que mate é centipawn comum.
        if mate == 0:
            return 0, 0
        return (10000 - 10 * abs(mate)) * (1 if mate > 0 else -1), mate
    score = white.score()
    return (int(score) if isinstance(score, (int, float))
            and math.isfinite(float(score)) else 0), None



@dataclass
class MoveContext:
    """Tudo o que o classificador pode saber sobre um lance.

    Valores de ``expected_*`` estão na perspectiva de quem moveu
    (0 = perdido, 50 = igualado, 100 = ganho). ``mate_before`` /
    ``mate_after`` também: positivo = quem moveu dá mate em N,
    negativo = sofre mate em N, ``None`` = sem mate forçado.
    """
    expected_best: float
    expected_played: float
    expected_second: float | None = None
    rank: int | None = None
    reasonable_count: int = 3
    legal_count: int = 30
    tactical_count: int = 0
    in_book: bool = False
    only_move: bool = False
    forced: bool = False
    obvious_recapture: bool = False
    delivered_mate: bool = False
    mate_before: int | None = None
    mate_after: int | None = None

    @property
    def best(self) -> float:
        return _finite_clamp(self.expected_best, 0.0, 100.0, 50.0)

    @property
    def played(self) -> float:
        # Mate entregue é terminal: dado inconsistente não pode fazer
        # o lance de mate parecer perda.
        if self.delivered_mate:
            return 100.0
        return _finite_clamp(self.expected_played, 0.0, 100.0, self.best)

    @property
    def second(self) -> float | None:
        if self.expected_second is None:
            return None
        return min(self.best, _finite_clamp(
            self.expected_second, 0.0, 100.0, self.best))

    @property
    def loss(self) -> float:
        return max(0.0, self.best - self.played)

    @property
    def gap(self) -> float:
        if self.second is None:
            return 0.0
        return max(0.0, self.best - self.second)


def effective_loss(ctx: MoveContext) -> float:
    """Perda contextualizada: o mesmo número pesa diferente por contexto.

    - Posição já ganha/perdida: escorregar sem cruzar a fronteira do
      resultado pesa menos (converter 98→90 continua ganho; 8→3 já
      estava perdido).
    - Cruzar fronteira (ganho→igualado, igualado→perdido) pesa cheio.
    - Perder mate forçado ou ceder mate forçado tem piso de perda,
      porque o resultado esperado muda de natureza, não só de número.
    """
    loss = ctx.loss
    best, played = ctx.best, ctx.played
    if best >= 90 and played >= 80:
        loss *= 0.45
    elif best >= 80 and played >= 68:
        loss *= 0.65
    elif best <= 10:
        loss *= 0.45
    elif best <= 20 and played <= 22:
        loss *= 0.65

    # Mate perdido: tinha mate forçado e não tem mais. Beta 74: mate
    # entregue usa mate_after=0 (terminal) e não pode cair neste piso;
    # antes, dar mate em 1 tinha precisão de ~58%.
    if (ctx.mate_before is not None and ctx.mate_before > 0
            and not ctx.delivered_mate):
        if ctx.mate_after is None or ctx.mate_after <= 0:
            for floor_at, floor in MATE_LOST_FLOORS:
                if played >= floor_at:
                    loss = max(loss, floor)
                    break
        elif ctx.mate_after > ctx.mate_before:
            # Beta 75: adiar mate também é perda de qualidade, mas em
            # escala menor que perder o mate. Mate em 1 -> 2/3 não pode
            # parecer lance perfeito só porque a escala satura perto de
            # 100; adiar muito continua imprecisão, não gafe.
            delay = ctx.mate_after - ctx.mate_before
            loss = max(loss, 1.6 if delay == 1 else
                       3.5 if delay == 2 else 4.0)
    # Mate cedido: não sofria mate forçado e passou a sofrer.
    if (ctx.mate_after is not None and ctx.mate_after < 0
            and (ctx.mate_before is None or ctx.mate_before >= 0)
            and not ctx.delivered_mate):
        for floor_at, floor in MATE_CONCEDED_FLOORS:
            if best >= floor_at:
                loss = max(loss, floor)
                break
    # Beta 75: apressar o próprio mate forçado (ex.: mate sofrido em 10
    # virando mate sofrido em 1) quase não mexia na escala saturada e
    # ganhava precisão ~100. O resultado já era derrota, então o piso é
    # moderado e cresce com o quanto a resistência foi encurtada.
    if (ctx.mate_before is not None and ctx.mate_before < 0
            and ctx.mate_after is not None and ctx.mate_after < 0
            and ctx.mate_after > ctx.mate_before and not ctx.delivered_mate):
        hastened = ctx.mate_after - ctx.mate_before
        loss = max(loss, 6.5 if hastened >= 5 else
                   3.5 if hastened >= 2 else 1.6)
    return _finite_clamp(loss, 0.0, 100.0, 0.0)


def difficulty_score(ctx: MoveContext) -> float:
    """Dificuldade de achar o melhor lance (0–100), sem sacrifício.

    Componentes: gap para a segunda alternativa (o sinal mais forte),
    escassez de alternativas razoáveis, complexidade da posição
    (lances legais/táticos) e criticidade (posição igualada, salvamento
    ou conversão em que a segunda alternativa desaba).
    """
    gap_points = (min(ctx.gap, DIFFICULTY_GAP_SATURATION)
                  / DIFFICULTY_GAP_SATURATION * DIFFICULTY_GAP_MAX_POINTS)
    reasonable = max(1, _safe_count(ctx.reasonable_count, 3, 100))
    scarcity = DIFFICULTY_SCARCITY_POINTS.get(reasonable, 0.0)
    legal_count = _safe_count(ctx.legal_count, 0, 300)
    tactical_count = _safe_count(ctx.tactical_count, 0, 300)
    complexity = 0.0
    if legal_count >= 35:
        complexity += 7.0
    elif legal_count >= 25:
        complexity += 5.0
    elif legal_count >= 15:
        complexity += 3.0
    if tactical_count >= 8:
        complexity += 3.0
    elif tactical_count >= 4:
        complexity += 1.5

    criticality = 0.0
    second = ctx.second
    if 35.0 <= ctx.best <= 65.0:
        criticality = DIFFICULTY_CRITICALITY_POINTS
    elif ctx.best < 35.0 and second is not None and second < 20.0:
        criticality = DIFFICULTY_CRITICALITY_POINTS  # salvamento: só este lance segura a posição
    elif ctx.best > 65.0 and second is not None and second < 50.0:
        criticality = DIFFICULTY_CRITICALITY_POINTS  # conversão: errar devolve o jogo ao adversário
    return _finite_clamp(
        gap_points + scarcity + complexity + criticality, 0.0, 100.0, 0.0)


# Ordem de raridade para aplicar tetos (só/forçado/recaptura óbvia).
_RARITY_ORDER = [
    'capivara', 'gafe', 'erro', 'imprecisao', 'ok', 'bom', 'melhor',
    'excelente', 'brilhante', 'super_brilhante',
]


def _cap_category(category: str, cap: str) -> str:
    if category not in _RARITY_ORDER or cap not in _RARITY_ORDER:
        return category
    return category if _RARITY_ORDER.index(category) <= _RARITY_ORDER.index(cap) else cap


def classify_move(ctx: MoveContext) -> str:
    """Mineral do lance: função pura, determinística e testável."""
    if ctx.in_book:
        return 'livro'

    loss = effective_loss(ctx)
    difficulty = difficulty_score(ctx)
    is_best = ctx.rank == 1 and ctx.loss <= NEAR_BEST_MAX_LOSS

    # --- Faixas de perda (qualidade manda antes da raridade) ---
    if not ctx.delivered_mate:
        for threshold, category in MINERAL_LOSS_THRESHOLDS:
            if loss >= threshold and (category != 'bom' or not is_best):
                return category

    # --- Lance bom/melhor: raridade pela dificuldade ---
    if is_best or ctx.delivered_mate:
        category = 'melhor'
        for threshold, rarity in MINERAL_RARITY_THRESHOLDS:
            if difficulty >= threshold:
                category = rarity
                break
        # Tetos de honestidade: o que qualquer jogador acharia não é
        # diamante rosa, por maior que seja o gap no papel.
        if ctx.only_move or ctx.forced:
            category = _cap_category(category, 'melhor')
        elif ctx.obvious_recapture:
            category = _cap_category(category, 'excelente')
        # Ainda sofrendo mate forçado, o melhor lance é defesa digna,
        # não brilhantismo — salvo se ele escapou do mate.
        if (ctx.mate_before is not None and ctx.mate_before < 0
                and ctx.mate_after is not None and ctx.mate_after < 0):
            category = _cap_category(category, 'excelente')
        return category

    # Não é o melhor, mas é praticamente equivalente numa posição em
    # que achar um lance bom era difícil: diamante preto, nunca acima.
    # Beta 75: os tetos de honestidade também valem aqui — antes, um
    # quase-melhor forçado/único/recaptura óbvia furava o teto que o
    # próprio melhor lance respeitava.
    if ctx.loss <= NEAR_BEST_MAX_LOSS and difficulty >= NEAR_BEST_MIN_DIFFICULTY:
        category = 'excelente'
        if ctx.only_move or ctx.forced:
            category = _cap_category(category, 'melhor')
        elif ctx.obvious_recapture:
            category = _cap_category(category, 'excelente')
        if (ctx.mate_before is not None and ctx.mate_before < 0
                and ctx.mate_after is not None and ctx.mate_after < 0):
            category = _cap_category(category, 'excelente')
        return category
    return 'bom'



def move_accuracy(win_before: float, win_after: float,
                  ctx: MoveContext | None = None) -> float:
    """Precisão do lance (0–100): fórmula Lichess sobre a perda.

    Beta 290 (partida do Gabriel: pretas 80% levando mate em 12):
    a perda EFETIVA desconta posicao ja perdida/ganha (x0,45) por
    cima da saturacao natural da escala de pontos esperados --
    desconto duplo que transformava lance em posicao morta em
    lance "bom". Precisao usa a perda BRUTA, mantendo os pisos de
    mate da efetiva (max das duas: a efetiva so supera a bruta nos
    pisos). O mineral continua na perda efetiva (classify_move).
    """
    if ctx is not None:
        drop = max(ctx.loss, effective_loss(ctx))
    else:
        before = _finite_clamp(win_before, 0.0, 100.0, 50.0)
        after = _finite_clamp(win_after, 0.0, 100.0, before)
        drop = max(0.0, before - after)
    raw = 103.1668 * math.exp(-0.04354 * drop) - 3.1669
    return round(_clamp(raw, 0.0, 100.0), 2)


def overall_accuracy(entries) -> float | None:
    """Precisão da partida a partir de [(precisão, peso), ...].

    Combina média ponderada (volatilidade/criticidade) com média
    harmônica ponderada: a harmônica impede que dezenas de lances
    triviais escondam uma capivarada, sem o ajuste arbitrário antigo.
    """
    values = []
    # Beta 128 (500#373): teto de entradas — lista gigante (corrompida
    # ou forjada) não vira segundos de CPU/memória; partida real tem
    # no máximo algumas centenas de lances por lado.
    try:
        iterator = iter(entries or [])
    except TypeError:
        return None
    for _index, entry in enumerate(iterator):
        if _index >= 2000:
            break
        try:
            acc_raw, weight_raw = entry
            acc = float(acc_raw)
            weight = float(weight_raw)
        except (TypeError, ValueError, OverflowError):  # Beta 84
            continue
        if not (math.isfinite(acc) and math.isfinite(weight)) or weight <= 0:
            continue
        values.append((_finite_clamp(acc, 0.0, 100.0, 0.0),
                       min(weight, 10.0)))
    if not values:
        return None
    total_weight = sum(weight for _acc, weight in values)
    arithmetic = sum(acc * weight for acc, weight in values) / total_weight
    harmonic = total_weight / sum(
        weight / max(acc, 1.0) for acc, weight in values)
    # Beta 290: 50/50 (era 70/30) -- em partida curta com colapso,
    # a aritmetica cheia de lances triviais escondia as gafes.
    return round(_clamp(0.50 * arithmetic + 0.50 * harmonic, 0.0, 100.0), 1)


# Beta 142 (500#366): a contagem tática só é usada em faixas
# (>= 4 e >= 8 em dificuldade/alocação/criticidade). Contar além do
# teto pagava um gives_check (push+is_check+pop) por lance legal em
# cada uma das ~241 posições antes de qualquer busca, sem mudar
# nenhuma classificação. O teto é a maior faixa usada.
TACTICAL_COUNT_CAP = 8


def _material_and_queens(board: chess.Board):
    """Material total e damas por bitboard, sem montar piece_map."""
    material = 0
    queens = 0
    for piece_type, value in PIECE_VALUES.items():
        if piece_type == chess.KING:
            continue
        count = (chess.popcount(board.pieces_mask(piece_type, chess.WHITE))
                 + chess.popcount(board.pieces_mask(piece_type, chess.BLACK)))
        material += value * count
        if piece_type == chess.QUEEN:
            queens = count
    return material, queens


def _phase(board: chess.Board, material=None, queens=None) -> str:
    if material is None or queens is None:
        material, queens = _material_and_queens(board)
    if board.fullmove_number <= 10 and material >= 56:
        return 'opening'
    if queens == 0 or material <= 26:
        return 'endgame'
    return 'middlegame'


def _position_features(board: chess.Board, cache=None) -> dict:
    """Características da posição, com cache opcional por EPD.

    Beta 142 (500#366): posição repetida na partida (repetição,
    ida-e-volta) não regenera legais nem reconta táticos. O cache
    guarda só o que depende da posição (EPD): fase depende também do
    número do lance e terminal depende de contadores/histórico
    (75 lances, quíntupla repetição), então os dois são calculados
    por ocorrência a partir dos dados cacheados.
    """
    epd = board.epd() if cache is not None else None
    base = cache.get(epd) if cache is not None else None
    if base is None:
        legal_count = 0
        tactical = 0
        for move in board.legal_moves:
            legal_count += 1
            if tactical < TACTICAL_COUNT_CAP and (
                    board.is_capture(move) or board.gives_check(move)):
                tactical += 1
        material, queens = _material_and_queens(board)
        base = {
            'legal_count': legal_count,
            'tactical_count': tactical,
            'in_check': board.is_check(),
            'material': material,
            'queens': queens,
            'insufficient': board.is_insufficient_material(),
        }
        if cache is not None:
            cache[epd] = base
    # Terminal sem is_game_over(): ele regenerava os legais (mate/
    # afogamento) que acabamos de contar. Mesma semântica do
    # outcome(claim_draw=False): sem legais, material insuficiente,
    # 75 lances ou quíntupla repetição.
    terminal = (
        base['legal_count'] == 0 or base['insufficient']
        or board.is_seventyfive_moves()
        # Quíntupla exige 5 ocorrências da mesma posição: no mínimo
        # 16 meios-lances reversíveis entre a 1ª e a 5ª, logo relógio
        # de meios-lances abaixo disso dispensa varrer o histórico.
        or (board.halfmove_clock >= 16
            and board.is_fivefold_repetition()))
    return {
        'legal_count': base['legal_count'],
        'tactical_count': base['tactical_count'],
        'in_check': base['in_check'],
        'phase': _phase(board, base['material'], base['queens']),
        'terminal': terminal,
    }


def _terminal_evaluation(board: chess.Board) -> dict:
    if board.is_checkmate():
        # Beta 75: mate já entregue é mate 0 (não "mate em 1" de novo);
        # a chance é 0/100 exata, sem passar pela curva de centipeões.
        cp = -10000 if board.turn == chess.WHITE else 10000
        return {'cp': cp, 'mate': 0,
                'win_white': 0.0 if board.turn == chess.WHITE else 100.0,
                'candidates': [], 'depth': None, 'seconds': 0.0,
                'multipv': 0}
    return {'cp': 0, 'mate': None, 'win_white': 50.0,
            'candidates': [], 'depth': None, 'seconds': 0.0, 'multipv': 0}


# Beta 137 (500#362): valores materiais em centipeões do fallback
# heurístico (sem motor). Rei fora: mate é posição terminal, já
# tratada antes de qualquer fallback.
_HEURISTIC_CP = {chess.PAWN: 100, chess.KNIGHT: 320, chess.BISHOP: 330,
                 chess.ROOK: 500, chess.QUEEN: 900, chess.KING: 0}


def _cheap_evaluation(board) -> dict:
    """Ciclo 2: avaliacao so de material (~0,03 ms) para quando ate a
    heuristica nao cabe mais no orcamento da analise. Marcada
    estimated; o refinamento a prioriza se sobrar orcamento."""
    if board.is_game_over():
        return _terminal_evaluation(board)
    cp = 0
    for piece in board.piece_map().values():
        value = _HEURISTIC_CP[piece.piece_type]
        cp += value if piece.color == chess.WHITE else -value
    return {'cp': cp, 'mate': None, 'win_white': expected_white(cp, None),
            'candidates': [], 'depth': None, 'seconds': 0.0,
            'multipv': 0, 'estimated': True}


def _claimable_draw(board) -> bool:
    """Beta 145: empate reclamável por quem está a mover (50 lances
    ou tripla repetição), espelhando claimable_draw_reason do motor
    com guarda de custo: a reivindicação de tripla (incluindo a
    iminente, em que o lance declarado cria a 3ª ocorrência) exige
    pelo menos 7 meios-lances reversíveis. Mate entregue não é
    empate reclamável (a partida já acabou)."""
    if board.is_checkmate():
        return False
    if board.halfmove_clock >= 100:
        return True
    return (board.halfmove_clock >= 7
            and board.can_claim_threefold_repetition())


def _evaluation_reuse_key(board, occurrence):
    """Beta 145: chave de reuso de avaliação entre ocorrências.

    O EPD não carrega relógio de meios-lances nem histórico: a mesma
    posição com relógio 10 e 99 reusava a avaliação longe do empate
    na ocorrência em que o adversário já podia reivindicar (e o
    Stockfish avalia diferente com a regra dos 50 perto). Abaixo de
    70 o reuso segue como antes; de 70 em diante cada relógio é uma
    avaliação própria. A ocorrência (1ª/2ª/3ª) não entra na chave:
    a posição é a mesma para o motor e a reivindicação de tripla é
    tratada nos contextos (piso/teto de 50%); separar a 3ª só
    queimava busca e quebrava a consistência da mesma posição."""
    clock = board.halfmove_clock if board.halfmove_clock >= 70 else -1
    return (board.epd(), clock)


def _recapture_possible(board, color, square) -> bool:
    """Beta 148: a casa está defendida por quem pode recapturar?

    A SEE-lite contava qualquer atacante como defensor, mas peça
    cravada no rei não recaptura fora da linha da cravada: capturar
    peão com a torre "defendida" por cavalo cravado saía como ganho
    de peão no topo dos candidatos, quando a dama recapturava a
    torre limpa e o lance era capivara. Defensor cravado só conta
    se a casa de recaptura está na linha da cravada (``board.pin``:
    recapturar ao longo da linha, inclusive capturando quem crava,
    mantém o rei coberto — cavalo cravado nunca recaptura, porque
    o destino do cavalo nunca cai nessa linha). Rei nunca está
    cravado e segue contando como antes; limite restante da
    SEE-lite (en passant cravado) segue como aproximação
    documentada (rei so recaptura para casa legal desde a
    Beta 199). Custo: ``attackers`` já
    era pago; ``is_pinned`` só roda para defensor existente.
    Beta 199: o rei so conta como defensor que recaptura
    quando capturar para a casa e legal (o rei nao pode
    mover para xeque): com a capturadora ja na casa, qualquer
    defesa adversaria torna a captura ilegal; com o alvo na
    casa, a capturadora ataca de fora e so defende quem mais
    ataca junto (uma unica atacante e a propria capturadora,
    que some ao ser capturada). Peao defendido so pelo rei
    com defesa de verdade vale o ganho cheio na SEE-lite,
    como o defensor cravado fora da linha. Custo: um
    attackers extra so quando o rei e um dos atacantes da
    casa (defesa de rei a uma casa, raro nos candidatos);
    vale com qualquer vez no tabuleiro. Ataque descoberto
    pela saida do rei nao e enxergado (aproximacao).
    """
    for defender_square in board.attackers(color, square):
        defender = board.piece_at(defender_square)
        if defender is not None and defender.piece_type == chess.KING:
            # Beta 199: rei so recaptura para casa nao
            # defendida pelo adversario; casa defendida nao e
            # recaptura de verdade (o rei nao pode mover para
            # xeque), entao a SEE-lite nao desconta a defesa
            # do rei sozinho. attackers do adversario vale com
            # qualquer vez no tabuleiro (a precificacao de
            # capturas roda com a vez de quem moveu).
            adversario = (chess.BLACK if color == chess.WHITE
                          else chess.WHITE)
            ocupante = board.piece_at(square)
            if ocupante is not None and ocupante.color != color:
                # Capturadora ja esta na casa (defesa posta a
                # prova): qualquer ataque adversario a casa e
                # defesa de verdade contra o rei.
                if not board.attackers(adversario, square):
                    return True
            elif len(board.attackers(adversario, square)) <= 1:
                # Alvo na casa: a capturadora ataca de fora e
                # e um dos atacantes; so o segundo atacante e
                # defesa que sobra depois da captura do rei.
                return True
            continue
        if not board.is_pinned(color, defender_square):
            return True
        if square in board.pin(color, defender_square):
            return True
    return False


def _quiet_fork_threat(board, mover_is_white) -> bool:
    """Beta 149: o lance candidato criou garfo silencioso?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Garfo aqui é ataque simultâneo a duas peças adversárias de
    menor para cima, cada uma capturável com ganho SEE-lite de pelo
    menos um peão: peça sem defesa vale o valor cheio; peça defendida
    vale o valor menos o atacante mais barato que pode capturar de
    verdade (rei fora — rei não captura peça defendida — e atacante
    cravado fora da linha da cravada não captura, como na Beta 148;
    defensor cravado não recaptura, via ``_recapture_possible``).
    Peão como alvo e cravada simples seguem sem preço (limite
    documentado): exigir dois alvos de menor para cima mantém o
    gatilho raro — nas posições de amostra, 0 a 1 candidato por
    posição — e a precificação por respostas decide o valor real,
    incluindo defesa dupla, captura do atacante e contra-xeque.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    targets = 0
    for piece_type in (chess.QUEEN, chess.ROOK,
                       chess.BISHOP, chess.KNIGHT):
        for square in board.pieces(piece_type, opponent):
            cheapest = None
            for attacker_square in board.attackers(mover, square):
                attacker = board.piece_at(attacker_square)
                if attacker.piece_type == chess.KING:
                    continue
                if (board.is_pinned(mover, attacker_square)
                        and square not in board.pin(mover,
                                                    attacker_square)):
                    continue
                value = _HEURISTIC_CP[attacker.piece_type]
                if cheapest is None or value < cheapest:
                    cheapest = value
            if cheapest is None:
                continue
            gain = _HEURISTIC_CP[piece_type]
            if _recapture_possible(board, opponent, square):
                gain -= cheapest
            if gain >= 100:
                targets += 1
                if targets >= 2:
                    return True
    return False


def _quiet_double_attack_cross_defense_threat(board, mover_is_white, move) -> bool:
    """Beta 193: ataque duplo com defesa cruzada e movida pendurada?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    A defesa cruzada entre alvos da Beta 162 exige a peça movida
    defendida (pendurada, ela cai na resposta e a ameaça não
    consome tempo) e um dos ataques novo. Aqui fica o subconjunto
    que sobra, com o peão como segundo alvo: a movida ataca um
    alvo maior e um peão defendido efetivamente só pelo alvo
    maior, cada um na conta da Beta 156 (valor cheio sem defesa;
    defendido, valor menos a peça movida quando há recaptura —
    alvo maior com ganho de pelo menos um peão, peão abaixo
    disso), mas a própria movida está pendurada (atacante
    efetivo do destino e nenhuma defesa efetiva). Exemplo:
    cavalo e3-d5 atacando a torre b6 e o peão b4 (defendido só
    pela torre), com o peão c6 cobrindo d5: sem este gatilho o
    lance valia o material parado e empatava com lance quieto
    seguro; precificado, a pior resposta é o peão c6 tomar o
    cavalo e o lance desce ao seu valor real. Peça movida
    cravada no rei só conta com os dois alvos na linha da
    cravada, como na Beta 156; defensor cravado fora da linha da
    defesa não conta como defensor efetivo. Quem decide o valor
    real é a precificação por respostas
    (``_quiet_threat_value``): captura da movida, alvo que foge
    ainda defendendo o peão, fuga do peão que ainda defende o
    alvo e contra-xeque entram na pior resposta, então ameaça
    parável não infla. Beta 196: o alvo maior pode ser um peão
    sem recaptura efetiva (ganho cheio na conta da Beta 156),
    defendendo o segundo peão sozinho — cavalo pendurado
    atacando os peões b4 (sem defesa) e c3 (defendido só por
    b4), coberto pelo peão c6, vale a pior resposta em vez do
    SEE-lite parado. Limites documentados restantes: movida
    defendida (a Beta 162 precifica), ataque antigo sem
    pendura e ataque duplo em que a movida não ataca os dois
    alvos seguem sem preço neste gatilho. Custo: só os alvos
    da peça movida (até 8 casas) e os defensores do peão.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que não corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido (roque fica fora, como na
        # Beta 156) ou xeque já precificado: sem ataque duplo
        # silencioso para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei só captura/defende na linha (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # O subconjunto da Beta 193: a movida pendurada que a Beta
    # 162 exclui de propósito — atacante efetivo do destino e
    # nenhuma defesa efetiva (sem recaptura possível no destino).
    if not (any(effective(opponent, square, move.to_square)
                for square in board.attackers(opponent,
                                              move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    moved_pinned = board.is_pinned(mover, move.to_square)
    moved_pin = (board.pin(mover, move.to_square)
                 if moved_pinned else None)
    big_squares = []
    big_pawn_squares = []
    pawn_defenders = []
    for square in board.attacks(move.to_square):
        piece = board.piece_at(square)
        if (piece is None or piece.color != opponent
                or piece.piece_type == chess.KING):
            continue
        if moved_pinned and square not in moved_pin:
            continue
        gain = _HEURISTIC_CP[piece.piece_type]
        if _recapture_possible(board, opponent, square):
            gain -= _HEURISTIC_CP[moved.piece_type]
        if piece.piece_type == chess.PAWN:
            if gain >= 100:
                # Peao sem defesa efetiva: a Beta 156 ja precifica
                # sozinho; aqui ele pode ser o alvo maior que
                # defende o segundo peao (Beta 196).
                big_pawn_squares.append(square)
                continue
            defenders = [
                defender_square for defender_square in
                board.attackers(opponent, square)
                if effective(opponent, defender_square, square)]
            if len(defenders) == 1:
                pawn_defenders.append(defenders[0])
        elif gain >= 100:
            big_squares.append(square)
    return any(defender in big_squares
               or defender in big_pawn_squares
               for defender in pawn_defenders)


def _quiet_discovered_cross_defense_threat(board, mover_is_white,
                                           move) -> bool:
    """Beta 194: o lance candidato criou descoberto com defesa
    cruzada?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde
    a Beta 147). Era o limite documentado do descoberto da
    Beta 155: a deslizante descoberta ataca o alvo maior e a
    peca movida ataca um peao defendido so pelo alvo maior, entao
    o SEE-lite descontava a defesa do peao e o ganho dele ficava
    abaixo de um peao, embora salvar o alvo maior abandonasse o
    peao. Exemplo: cavalo que sai da frente da torre descobrindo
    ataque a dama e ataca o peao que so a dama defende valia o
    material parado, porque a Beta 155 exige ganho de pelo menos
    um peao na perna da movida e a Beta 162 exige os dois alvos
    atacados pela propria movida. Aqui dispara esse subconjunto:
    a deslizante atras da origem passa a atacar alvo de peca
    maior capturavel com ganho SEE-lite de pelo menos um peao
    (conta da Beta 155) e a peca movida ataca um peao cujo unico
    defensor efetivo e esse alvo, com ganho abaixo de um peao
    (acima disso a Beta 155 ja precifica). Peca movida pendurada
    sem defesa fica fora, como na Beta 162 (cai na resposta e a
    ameaca nao consome tempo); cravados so contam na linha da
    cravada, como nas outras ameacas. Quem decide o valor real e
    a precificacao por respostas (``_quiet_threat_value``): alvo
    que foge ainda defendendo o peao, segundo defensor, defesa
    nova, captura de quem ataca, bloqueio da linha descoberta,
    contra-xeque e contra-captura entram na pior resposta, entao
    ameaca paravel nao infla. Limites documentados: alvo
    descoberto que e peao (a perna de peao da Beta 155 ja
    precifica quando a movida ataca o outro alvo com ganho),
    dois peoes como alvos e descoberto em que a movida nao ataca
    peao defendido so pelo alvo seguem sem preco neste gatilho.
    Custo: so deslizantes que ja atacam a origem sao examinadas,
    e os ataques da movida so sao varridos com um alvo descoberto
    de peca maior com ganho.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido (roque descoberto fica
        # fora, como na Beta 155) ou xeque ja precificado: sem
        # ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e a ameaca
    # nao consome tempo nenhum: fora do subconjunto seguro, como
    # na Beta 162.
    if (any(effective(opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    moved_pinned = board.is_pinned(mover, move.to_square)
    moved_pin = (board.pin(mover, move.to_square)
                 if moved_pinned else None)
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A propria peca movida atacando a origem nao e a
            # deslizante de tras: nada foi descoberto por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela origem
        # que a peca movida desocupou, ate o primeiro alvo atras
        # (mesma varredura da Beta 155).
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive a
            # movida pousando na linha) ou rei adversario (xeque
            # descoberto, ja precificado) nao sao alvo silencioso.
            break
        if target is None or target.piece_type == chess.PAWN:
            # Alvo descoberto e peao: a perna de peao da Beta 155
            # cobre o caso quando a movida ataca o outro alvo com
            # ganho; aqui so o alvo de peca maior.
            continue
        if (board.is_pinned(mover, slider_square)
                and target_square not in board.pin(mover,
                                                   slider_square)):
            continue
        gain = _HEURISTIC_CP[target.piece_type]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        # Segunda perna: a peca movida ataca um peao defendido
        # efetivamente so pelo alvo descoberto, com ganho abaixo
        # de um peao (acima disso a Beta 155 ja precifica).
        for square in board.attacks(move.to_square):
            if square == target_square:
                continue
            piece = board.piece_at(square)
            if (piece is None or piece.color != opponent
                    or piece.piece_type != chess.PAWN):
                continue
            if moved_pinned and square not in moved_pin:
                continue
            pawn_gain = _HEURISTIC_CP[chess.PAWN]
            if _recapture_possible(board, opponent, square):
                pawn_gain -= _HEURISTIC_CP[moved.piece_type]
            if pawn_gain >= 100:
                continue
            defenders = [
                defender_square for defender_square in
                board.attackers(opponent, square)
                if effective(opponent, defender_square, square)]
            if defenders == [target_square]:
                return True
    return False


def _quiet_discovered_pawn_cross_defense_threat(board, mover_is_white,
                                                move) -> bool:
    """Beta 197: descoberto em peao com defesa mutua?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde a
    Beta 147). Era o limite documentado das Betas 155 e 164: a
    deslizante descoberta ataca um peao defendido so pela peca
    maior que a movida ataca, e essa peca maior e defendida so
    pelo peao — defesa mutua entre os dois alvos. O SEE-lite
    desconta as duas defesas antes de saber que salvar um alvo
    abandona o outro, entao os dois ganhos ficam abaixo de um
    peao e o lance valia o material parado, embora a peca maior
    fugindo perdesse o peao e o peao fugindo perdesse a peca
    maior. Exemplo: dama que sai da frente do bispo descobrindo
    ataque ao peao e5 e ataca o bispo f4, defendidos um pelo
    outro, valia o material parado, porque o descoberto da
    Beta 155 exige ganho de pelo menos um peao nas duas pernas,
    a desobstrucao com defesa cruzada da Beta 164 exige ganho
    de pelo menos um peao no alvo descoberto e a Beta 194 exige
    o alvo descoberto de peca maior. Aqui dispara esse
    subconjunto: a deslizante atras da origem passa a atacar um
    peao com ganho SEE-lite abaixo de um peao (defendido) cujo
    unico defensor efetivo e a peca maior, e a peca movida ataca
    essa peca maior (de menor para cima) cujo unico defensor
    efetivo e o peao, tambem com ganho abaixo de um peao. Peao
    descoberto sem defesa fica fora (a Beta 164 precifica);
    peca maior com ganho de pelo menos um peao tambem (limite
    documentado restante). Peca movida pendurada sem defesa
    fica fora, como nas Betas 162, 163 e 164 (cai na resposta e
    a ameaca nao consome tempo); cravados so contam na linha da
    cravada, como nas outras ameacas. Quem decide o valor real
    e a precificacao por respostas (``_quiet_threat_value``):
    peao que foge ainda defendendo a peca maior, peca maior que
    foge ainda defendendo o peao, segundo defensor de qualquer
    dos dois, defesa nova, captura de quem ataca, bloqueio da
    linha descoberta, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Custo: so
    deslizantes que ja atacam a origem sao examinadas, e os
    ataques da movida so sao varridos com um peao descoberto
    defendido com unico defensor.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido (roque descoberto fica
        # fora, como nas Betas 155, 163 e 164) ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e a ameaca
    # nao consome tempo nenhum: fora do subconjunto seguro, como
    # nas Betas 162, 163 e 164.
    if (any(effective(opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    moved_pinned = board.is_pinned(mover, move.to_square)
    moved_pin = (board.pin(mover, move.to_square)
                 if moved_pinned else None)
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A propria peca movida atacando a origem nao e a
            # deslizante de tras: nada foi descoberto por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela origem
        # que a peca movida desocupou, ate o primeiro alvo atras
        # (mesma varredura das Betas 155, 163 e 164).
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive a
            # movida pousando na linha) ou rei adversario (xeque
            # descoberto, ja precificado) nao sao alvo silencioso.
            break
        if target is None or target.piece_type != chess.PAWN:
            # Alvo descoberto de peca maior: a Beta 194 cobre o
            # espelho (peao defendido so pelo alvo maior); aqui so
            # o peao descoberto em defesa mutua.
            continue
        if (board.is_pinned(mover, slider_square)
                and target_square not in board.pin(mover,
                                                   slider_square)):
            continue
        gain = _HEURISTIC_CP[chess.PAWN]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain >= 100:
            # Peao descoberto sem recaptura efetiva: a defesa
            # cruzada da Beta 164 ja precifica este subconjunto.
            continue
        pawn_defenders = [
            defender_square for defender_square in
            board.attackers(opponent, target_square)
            if effective(opponent, defender_square, target_square)]
        if len(pawn_defenders) != 1:
            continue
        # Segunda perna: a peca movida ataca o unico defensor do
        # peao (peca de menor para cima) defendido efetivamente
        # so pelo peao, com ganho abaixo de um peao (acima disso
        # segue como limite documentado).
        big_square = pawn_defenders[0]
        big = board.piece_at(big_square)
        if (big is None or big.piece_type == chess.PAWN
                or big.piece_type == chess.KING
                or big_square not in board.attacks(move.to_square)
                or (moved_pinned and big_square not in moved_pin)):
            continue
        big_gain = _HEURISTIC_CP[big.piece_type]
        if _recapture_possible(board, opponent, big_square):
            big_gain -= _HEURISTIC_CP[moved.piece_type]
        if big_gain >= 100:
            continue
        defenders = [
            defender_square for defender_square in
            board.attackers(opponent, big_square)
            if effective(opponent, defender_square, big_square)]
        if defenders == [target_square]:
            return True
    return False


def _quiet_discovered_pawn_cross_defense_gain_threat(board, mover_is_white,
                                                move) -> bool:
    """Beta 198: descoberto em peao com defesa mutua e ganho na peca maior?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde a
    Beta 147). Era o limite documentado das Betas 155 e 164: a
    deslizante descoberta ataca um peao defendido so pela peca
    maior que a movida ataca, e essa peca maior e defendida so
    pelo peao — defesa mutua entre os dois alvos. O SEE-lite
    desconta as duas defesas antes de saber que salvar um alvo
    abandona o outro, entao os dois ganhos ficam abaixo de um
    peao e o lance valia o material parado, embora a peca maior
    fugindo perdesse o peao e o peao fugindo perdesse a peca
    maior. Exemplo: dama que sai da frente do bispo descobrindo
    ataque ao peao e5 e ataca o bispo f4, defendidos um pelo
    outro, valia o material parado, porque o descoberto da
    Beta 155 exige ganho de pelo menos um peao nas duas pernas,
    a desobstrucao com defesa cruzada da Beta 164 exige ganho
    de pelo menos um peao no alvo descoberto e a Beta 194 exige
    o alvo descoberto de peca maior. Aqui dispara esse
    subconjunto: a deslizante atras da origem passa a atacar um
    peao com ganho SEE-lite abaixo de um peao (defendido) cujo
    unico defensor efetivo e a peca maior, e a peca movida ataca
    essa peca maior (de menor para cima) cujo unico defensor
    efetivo e o peao, tambem com ganho abaixo de um peao. Peao
    descoberto sem defesa fica fora (a Beta 164 precifica);
    peca maior com ganho de pelo menos um peao fica para a
    Beta 198, que fecha esse limite documentado. Peca movida pendurada sem defesa
    fica fora, como nas Betas 162, 163 e 164 (cai na resposta e
    a ameaca nao consome tempo); cravados so contam na linha da
    cravada, como nas outras ameacas. Quem decide o valor real
    e a precificacao por respostas (``_quiet_threat_value``):
    peao que foge ainda defendendo a peca maior, peca maior que
    foge ainda defendendo o peao, segundo defensor de qualquer
    dos dois, defesa nova, captura de quem ataca, bloqueio da
    linha descoberta, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Custo: so
    deslizantes que ja atacam a origem sao examinadas, e os
    ataques da movida so sao varridos com um peao descoberto
    defendido com unico defensor.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido (roque descoberto fica
        # fora, como nas Betas 155, 163 e 164) ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e a ameaca
    # nao consome tempo nenhum: fora do subconjunto seguro, como
    # nas Betas 162, 163 e 164.
    if (any(effective(opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    moved_pinned = board.is_pinned(mover, move.to_square)
    moved_pin = (board.pin(mover, move.to_square)
                 if moved_pinned else None)
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A propria peca movida atacando a origem nao e a
            # deslizante de tras: nada foi descoberto por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela origem
        # que a peca movida desocupou, ate o primeiro alvo atras
        # (mesma varredura das Betas 155, 163 e 164).
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive a
            # movida pousando na linha) ou rei adversario (xeque
            # descoberto, ja precificado) nao sao alvo silencioso.
            break
        if target is None or target.piece_type != chess.PAWN:
            # Alvo descoberto de peca maior: a Beta 194 cobre o
            # espelho (peao defendido so pelo alvo maior); aqui so
            # o peao descoberto em defesa mutua.
            continue
        if (board.is_pinned(mover, slider_square)
                and target_square not in board.pin(mover,
                                                   slider_square)):
            continue
        gain = _HEURISTIC_CP[chess.PAWN]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain >= 100:
            # Peao descoberto sem recaptura efetiva: a defesa
            # cruzada da Beta 164 ja precifica este subconjunto.
            continue
        pawn_defenders = [
            defender_square for defender_square in
            board.attackers(opponent, target_square)
            if effective(opponent, defender_square, target_square)]
        if len(pawn_defenders) != 1:
            continue
        # Segunda perna: a peca movida ataca o unico defensor do
        # peao (peca de menor para cima) defendido efetivamente
        # so pelo peao, com ganho de pelo menos um peao (abaixo
        # disso a Beta 197 ja precifica).
        big_square = pawn_defenders[0]
        big = board.piece_at(big_square)
        if (big is None or big.piece_type == chess.PAWN
                or big.piece_type == chess.KING
                or big_square not in board.attacks(move.to_square)
                or (moved_pinned and big_square not in moved_pin)):
            continue
        big_gain = _HEURISTIC_CP[big.piece_type]
        if _recapture_possible(board, opponent, big_square):
            big_gain -= _HEURISTIC_CP[moved.piece_type]
        if big_gain < 100:
            # Peca maior com ganho abaixo de um peao na defesa
            # mutua: a Beta 197 ja precifica este subconjunto.
            continue
        defenders = [
            defender_square for defender_square in
            board.attackers(opponent, big_square)
            if effective(opponent, defender_square, big_square)]
        if defenders == [target_square]:
            return True
    return False


def _quiet_pin_threat(board, mover_is_white, move) -> bool:
    """Beta 150: o lance candidato criou cravada que ganha peca?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Peca adversaria cravada no rei nao foge da linha da cravada:
    se captura-la no lance seguinte ganha pelo menos um peao no
    SEE-lite (sem defesa vale o valor cheio; defendida vale o valor
    menos o atacante mais barato que pode capturar de verdade —
    rei fora e atacante cravado fora da linha fora, como no garfo
    da Beta 149; defensor cravado nao recaptura, via
    ``_recapture_possible``), a cravada consome o tempo do
    adversario igual ao garfo: ele precisa defender a peca,
    bloquear a linha, capturar quem crava ou contra-atacar, e a
    precificacao por respostas (``_quiet_fork_value``) decide o
    valor real de cada saida. Antes, cravar cavalo indefeso no rei
    valia o material parado e empatava com lance quieto que
    jogava a peca fora. Relevancia: so dispara quando o lance
    criou a cravada ou passou a atacar a peca cravada (destino na
    linha da cravada ou atacando a casa, ou origem na linha —
    cravada descoberta ao sair a peca que bloqueava); cravada
    antiga sem relacao com o lance nao dispara, mantendo o
    gatilho raro e o teto de precificacoes por posicao. Peao
    cravado entra (ganhar o peao cravado e ganho real), mas so
    indefeso ou com atacante mais barato que a defesa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if board.king(opponent) is None:
        # Posicao corrompida sem rei: nao ha cravada possivel.
        return False
    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for square in board.pieces(piece_type, opponent):
            if not board.is_pinned(opponent, square):
                continue
            pin_mask = board.pin(opponent, square)
            if (move.to_square not in pin_mask
                    and move.from_square not in pin_mask
                    and move.to_square not in board.attackers(
                        mover, square)):
                continue
            cheapest = None
            for attacker_square in board.attackers(mover, square):
                attacker = board.piece_at(attacker_square)
                if attacker.piece_type == chess.KING:
                    continue
                if (board.is_pinned(mover, attacker_square)
                        and square not in board.pin(mover,
                                                    attacker_square)):
                    continue
                value = _HEURISTIC_CP[attacker.piece_type]
                if cheapest is None or value < cheapest:
                    cheapest = value
            if cheapest is None:
                continue
            gain = _HEURISTIC_CP[piece_type]
            if _recapture_possible(board, opponent, square):
                gain -= cheapest
            if gain >= 100:
                return True
    return False


def _quiet_skewer_threat(board, mover_is_white, move) -> bool:
    """Beta 151: o lance candidato criou espeto silencioso?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Espeto aqui é peça deslizante (bispo, torre ou dama) atacando
    uma peça adversária com outra peça adversária atrás dela na
    mesma linha — vale também o raio-X inverso, com a peça menor
    na frente: se a da frente fica, ela cai; se ela sai da linha,
    cai a de trás. Só dispara quando capturar qualquer uma das
    duas com a deslizante ganha pelo menos um peão no SEE-lite
    (valor da peça menos o da deslizante, se a casa é defendida
    por quem recaptura de verdade — defensor cravado fora, via
    ``_recapture_possible``; a defesa da peça de trás conta a peça
    da frente como defensora, porque o caso comum é ela sair
    defendendo a de trás). Sem isso, espeto de dama em dama/torre
    ou com cavalo defendido atrás disparava e a precificação só
    confirmava o material parado, queimando o teto de ameaças.
    Antes, cravar o espeto bispo em dama com torre atrás valia o
    material parado e empatava com lance quieto que jogava fora
    a troca. Relevância: só dispara quando o lance moveu a
    deslizante, descobriu a linha ao sair da frente dela ou passou
    a defender a deslizante; espeto antigo sem relação com o lance
    não dispara, mantendo o gatilho raro — e a varredura só olha
    essas deslizantes candidatas, não todas as do tabuleiro a cada
    lance. Deslizante cravada no rei só conta se as duas
    casas estão na linha da cravada (capturar fora dela é ilegal).
    Quem decide o valor real é a precificação por respostas
    (``_quiet_threat_value``): defesa da peça de trás, captura da
    deslizante, bloqueio, contra-xeque e contra-captura entram na
    pior resposta, e captura que afoga ou deixa material
    insuficiente vale o empate, não o material no papel.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    diagonal = ((1, 1), (1, -1), (-1, 1), (-1, -1))
    straight = ((1, 0), (-1, 0), (0, 1), (0, -1))
    directions_by_type = {chess.BISHOP: diagonal, chess.ROOK: straight,
                          chess.QUEEN: diagonal + straight}
    # Deslizantes candidatas pela relação com o lance: a movida
    # (destino, incluindo promoção e a torre do roque, que ataca a
    # casa do rei), as que atacam o destino (o lance passou a
    # defendê-las) e as que atacam a origem (linha descoberta ao
    # sair a peça que bloqueava — dessas, só vale a linha que
    # passava pela origem, conferido no ``between`` abaixo).
    relevant = {}
    for square in board.attackers(mover, move.from_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = False
    for square in board.attackers(mover, move.to_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = True
    moved = board.piece_at(move.to_square)
    if moved is not None and moved.color == mover and (
            moved.piece_type in directions_by_type):
        relevant[move.to_square] = True
    for square, automatic in relevant.items():
        slider_type = board.piece_at(square).piece_type
        directions = directions_by_type[slider_type]
        slider_value = _HEURISTIC_CP[slider_type]
        file_from = chess.square_file(square)
        rank_from = chess.square_rank(square)
        for step_file, step_rank in directions:
            # Anda a linha: primeira peça é a da frente, segunda
            # é a de trás; peça própria ou rei na frente (xeque
            # ou cravada, já precificados) encerra a linha.
            front = None
            between = []
            file_to, rank_to = file_from, rank_from
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                target = chess.square(file_to, rank_to)
                piece = board.piece_at(target)
                if piece is None:
                    if front is None:
                        between.append(target)
                    continue
                if piece.color != opponent or (
                        piece.piece_type == chess.KING):
                    break
                if front is None:
                    front = (target, piece.piece_type)
                    continue
                # Espeto completo: frente e trás adversárias.
                behind = (target, piece.piece_type)
                gains = []
                for target_square, target_type in (front, behind):
                    gain = _HEURISTIC_CP[target_type]
                    if _recapture_possible(board, opponent,
                                           target_square):
                        gain -= slider_value
                    gains.append(gain)
                if min(gains) < 100:
                    break
                if board.is_pinned(mover, square):
                    pin_mask = board.pin(mover, square)
                    if (front[0] not in pin_mask
                            or behind[0] not in pin_mask):
                        break
                if automatic or move.from_square in between:
                    return True
                break
    return False


def _quiet_skewer_cross_defense_threat(board, mover_is_white, move) -> bool:
    """Beta 192: espeto silencioso com defesa cruzada da peça de trás?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Era o limite do espeto da Beta 151: a deslizante ataca a peça
    da frente com outra peça adversária atrás dela na mesma
    linha, mas a de trás só é defendida pela da frente — o ganho
    SEE-lite da de trás descontava a recaptura pela da frente e
    ficava abaixo de um peão, embora salvar a da frente
    abandonasse a de trás. Exemplo: dama em b5 espetando o peão
    c4 com o cavalo d3 atrás, defendido só pelo peão: o peão que
    foge perde o cavalo para a dama, o cavalo que foge perde o
    peão, e o lance valia o material parado. Só dispara o
    subconjunto seguro: ganho da frente de pelo menos um peão no
    SEE-lite (como na Beta 151), ganho da de trás abaixo de um
    peão (acima disso a Beta 151 já precifica na cadeia), a de
    trás de menor para cima defendida efetivamente só pela da
    frente (com segundo
    defensor, fugir com a da frente não abandona nada; sem
    defensor efetivo, o ganho baixo não veio da defesa cruzada)
    e relevância como no espeto (deslizante movida, linha
    descoberta ao sair a peça da frente dela ou deslizante
    defendida pelo destino). Deslizante cravada no rei só conta
    com as duas casas na linha da cravada, como na Beta 151;
    defensor cravado fora da linha da defesa não conta como
    defensor efetivo. Quem decide o valor real é a precificação
    por respostas (``_quiet_threat_value``): frente que foge
    ainda defendendo a de trás, fuga da de trás que ainda
    defende a frente, captura da deslizante, bloqueio,
    contra-xeque e contra-captura entram na pior resposta,
    então ameaça parável não infla. Limites documentados:
    frente defendida só pela de trás (ganho da frente abaixo de
    um peão), espeto com o rei atrás (xeque) e peão como peça
    de trás seguem sem preço neste gatilho. Custo: a mesma varredura das deslizantes
    candidatas do espeto; os defensores da de trás só são
    varridos com frente e trás montadas.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or board.turn != opponent or board.is_check()):
        # Dado podre (lance que não corresponde ao tabuleiro ou
        # vez errada) ou xeque já precificado: sem espeto
        # silencioso para afirmar.
        return False
    diagonal = ((1, 1), (1, -1), (-1, 1), (-1, -1))
    straight = ((1, 0), (-1, 0), (0, 1), (0, -1))
    directions_by_type = {chess.BISHOP: diagonal, chess.ROOK: straight,
                          chess.QUEEN: diagonal + straight}
    # Deslizantes candidatas pela relação com o lance, como no
    # espeto da Beta 151: as que atacam a origem (linha descoberta
    # ao sair a peça que bloqueava), as que atacam o destino (o
    # lance passou a defendê-las) e a própria peça movida.
    relevant = {}
    for square in board.attackers(mover, move.from_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = False
    for square in board.attackers(mover, move.to_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = True
    if moved.piece_type in directions_by_type:
        relevant[move.to_square] = True
    for square, automatic in relevant.items():
        slider_type = board.piece_at(square).piece_type
        directions = directions_by_type[slider_type]
        slider_value = _HEURISTIC_CP[slider_type]
        file_from = chess.square_file(square)
        rank_from = chess.square_rank(square)
        for step_file, step_rank in directions:
            # Anda a linha como no espeto: primeira peça é a da
            # frente, segunda é a de trás; peça própria ou rei na
            # frente (xeque ou cravada, já precificados) encerra.
            front = None
            between = []
            file_to, rank_to = file_from, rank_from
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                target = chess.square(file_to, rank_to)
                piece = board.piece_at(target)
                if piece is None:
                    if front is None:
                        between.append(target)
                    continue
                if piece.color != opponent or (
                        piece.piece_type == chess.KING):
                    break
                if front is None:
                    front = (target, piece.piece_type)
                    continue
                # Espeto completo: frente e trás adversárias.
                behind = (target, piece.piece_type)
                if behind[1] == chess.PAWN:
                    # Peao atras segue no espeto comum/SEE-lite:
                    # o ganho dele e de um peao e a defesa cruzada
                    # aqui e sobre peca de tras de menor para cima.
                    break
                front_gain = _HEURISTIC_CP[front[1]]
                if _recapture_possible(board, opponent, front[0]):
                    front_gain -= slider_value
                behind_gain = _HEURISTIC_CP[behind[1]]
                if _recapture_possible(board, opponent, behind[0]):
                    behind_gain -= slider_value
                if front_gain < 100 or behind_gain >= 100:
                    break
                if board.is_pinned(mover, square):
                    pin_mask = board.pin(mover, square)
                    if (front[0] not in pin_mask
                            or behind[0] not in pin_mask):
                        break
                # Defesa cruzada: a de trás só é defendida
                # efetivamente pela da frente (cravado só defende
                # na linha da cravada, como nas outras ameaças).
                defenders = [
                    defender_square for defender_square in
                    board.attackers(opponent, behind[0])
                    if not board.is_pinned(opponent, defender_square)
                    or behind[0] in board.pin(opponent,
                                              defender_square)]
                if defenders != [front[0]]:
                    break
                if automatic or move.from_square in between:
                    return True
                break
    return False


def _quiet_skewer_cross_defense_pawn_threat(board, mover_is_white,
                                            move) -> bool:
    """Beta 195: espeto silencioso com peao atras defendido so
    pela peca da frente?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Era o limite documentado do espeto com defesa cruzada da
    Beta 192: a deslizante ataca a peça da frente com um peão
    adversário atrás dela na mesma linha, defendido só pela peça
    da frente — o ganho SEE-lite do peão descontava a recaptura
    pela peça da frente e ficava abaixo de um peão, embora salvar
    a da frente abandonasse o peão. Exemplo: dama em b5 espetando
    o peão c4 com o peão d3 atrás, defendido só pelo peão da
    frente: o peão da frente que foge perde o peão de trás para a
    dama, o peão de trás que foge perde o da frente, e o lance
    valia o material parado. Só dispara o subconjunto seguro,
    espelho da Beta 192 com o peão atrás: ganho da frente de pelo
    menos um peão no SEE-lite (como na Beta 151), ganho do peão de
    trás abaixo de um peão (acima disso o espeto comum já
    precifica na cadeia), o peão de trás defendido efetivamente
    só pela peça da frente (com segundo defensor, fugir com a da
    frente não abandona nada; sem defensor efetivo, o ganho baixo
    não veio da defesa cruzada) e relevância como no espeto
    (deslizante movida, linha descoberta ao sair a peça da frente
    dela ou deslizante defendida pelo destino). Deslizante
    cravada no rei só conta com as duas casas na linha da
    cravada, como nas Betas 151/192; defensor cravado fora da
    linha da defesa não conta como defensor efetivo. Quem decide
    o valor real é a precificação por respostas
    (``_quiet_threat_value``): frente que foge ainda defendendo o
    peão de trás, fuga do peão que ainda defende a frente,
    captura da deslizante, bloqueio, contra-xeque e
    contra-captura entram na pior resposta, então ameaça parável
    não infla. Limites documentados: frente defendida só pelo
    peão de trás (ganho da frente abaixo de um peão — capturar a
    frente seguiria não lucrativo mesmo sem o peão, então a
    precificação não moveria o valor) e espeto com o rei atrás
    (xeque) seguem sem preço neste gatilho. Custo: a mesma
    varredura das deslizantes candidatas do espeto; os defensores
    do peão de trás só são varridos com frente e trás montadas.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or board.turn != opponent or board.is_check()):
        # Dado podre (lance que não corresponde ao tabuleiro ou
        # vez errada) ou xeque já precificado: sem espeto
        # silencioso para afirmar.
        return False
    diagonal = ((1, 1), (1, -1), (-1, 1), (-1, -1))
    straight = ((1, 0), (-1, 0), (0, 1), (0, -1))
    directions_by_type = {chess.BISHOP: diagonal, chess.ROOK: straight,
                          chess.QUEEN: diagonal + straight}
    # Deslizantes candidatas pela relação com o lance, como no
    # espeto da Beta 151: as que atacam a origem (linha descoberta
    # ao sair a peça que bloqueava), as que atacam o destino (o
    # lance passou a defendê-las) e a própria peça movida.
    relevant = {}
    for square in board.attackers(mover, move.from_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = False
    for square in board.attackers(mover, move.to_square):
        piece = board.piece_at(square)
        if piece.piece_type in directions_by_type:
            relevant[square] = True
    if moved.piece_type in directions_by_type:
        relevant[move.to_square] = True
    for square, automatic in relevant.items():
        slider_type = board.piece_at(square).piece_type
        directions = directions_by_type[slider_type]
        slider_value = _HEURISTIC_CP[slider_type]
        file_from = chess.square_file(square)
        rank_from = chess.square_rank(square)
        for step_file, step_rank in directions:
            # Anda a linha como no espeto: primeira peça é a da
            # frente, segunda é o peão de trás; peça própria ou
            # rei na frente (xeque ou cravada, já precificados)
            # encerra.
            front = None
            between = []
            file_to, rank_to = file_from, rank_from
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                target = chess.square(file_to, rank_to)
                piece = board.piece_at(target)
                if piece is None:
                    if front is None:
                        between.append(target)
                    continue
                if piece.color != opponent or (
                        piece.piece_type == chess.KING):
                    break
                if front is None:
                    front = (target, piece.piece_type)
                    continue
                # Espeto completo: frente adversária e peão atrás.
                behind = (target, piece.piece_type)
                if behind[1] != chess.PAWN:
                    # Peca de tras de menor para cima e o caso da
                    # Beta 192, que precifica na cadeia antes.
                    break
                front_gain = _HEURISTIC_CP[front[1]]
                if _recapture_possible(board, opponent, front[0]):
                    front_gain -= slider_value
                behind_gain = _HEURISTIC_CP[behind[1]]
                if _recapture_possible(board, opponent, behind[0]):
                    behind_gain -= slider_value
                if front_gain < 100 or behind_gain >= 100:
                    break
                if board.is_pinned(mover, square):
                    pin_mask = board.pin(mover, square)
                    if (front[0] not in pin_mask
                            or behind[0] not in pin_mask):
                        break
                # Defesa cruzada: o peao de tras so e defendido
                # efetivamente pela peca da frente (cravado so
                # defende na linha da cravada, como nas outras
                # ameacas).
                defenders = [
                    defender_square for defender_square in
                    board.attackers(opponent, behind[0])
                    if not board.is_pinned(opponent, defender_square)
                    or behind[0] in board.pin(opponent,
                                              defender_square)]
                if defenders != [front[0]]:
                    break
                if automatic or move.from_square in between:
                    return True
                break
    return False


def _quiet_promotion_threat(board, mover_is_white, move) -> bool:
    """Beta 152: o lance candidato criou ameaça de promoção?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Peão que chega à sétima ameaça virar dama no lance seguinte e
    consome o tempo do adversário igual ao garfo/cravada/espeto:
    ele precisa capturar o peão, controlar a casa de promoção,
    bloquear, dar xeque/mate ou contra-promover, e a precificação
    por respostas (``_quiet_threat_value``) decide o valor real de
    cada saída. Antes, peão na sétima com promoção imparável valia
    o material parado e empatava com lance quieto que jogava fora
    a dama. Só dispara quando promover a dama já ganharia pelo
    menos um peão se o adversário passasse a vez: a recaptura é
    conferida simulando a promoção numa cópia e procurando captura
    legal da casa — assim rei não "recaptura" casa defendida (a
    defesa descoberta da torre atrás do peão conta, porque a
    simulação já tirou o peão da linha), defensor cravado não
    recaptura e peão cravado/bloqueado nem tem promoção legal na
    cópia. Promoção menor nunca ganha mais que a dama no SEE-lite
    (mesma casa, mesma recaptura), então basta testar a dama.
    Limites documentados: peão que já estava na sétima e lance que
    só mantém a ameaça, e peão passado na sexta, seguem sem preço
    — o gatilho é o lance que cria a ameaça, mantendo o custo raro
    (só peão chegando à sétima paga a cópia).
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    piece = board.piece_at(move.to_square)
    if (piece is None or piece.color != mover
            or piece.piece_type != chess.PAWN):
        return False
    seventh = 6 if mover_is_white else 1
    if chess.square_rank(move.to_square) != seventh:
        return False
    # Cópia sem histórico com a vez de quem moveu: "se o adversário
    # passasse, a promoção ganha?" En passant da cópia é limpo
    # porque a vez trocada não tem captura en passant legítima.
    probe = board.copy(stack=False)
    probe.turn = mover
    probe.ep_square = None
    for promotion in probe.legal_moves:
        if (promotion.from_square != move.to_square
                or promotion.promotion != chess.QUEEN):
            continue
        captured = probe.piece_at(promotion.to_square)
        if captured is not None and captured.piece_type == chess.KING:
            # Posição corrompida: promover capturando o rei não é
            # ameaça, é dado podre.
            continue
        gain = (_HEURISTIC_CP[chess.QUEEN] - _HEURISTIC_CP[chess.PAWN]
                + (_HEURISTIC_CP[captured.piece_type]
                   if captured is not None else 0))
        probe.push(promotion)
        try:
            # Captura legal da casa de promoção é a recaptura real:
            # qualquer lance legal para a casa ocupada pela dama é
            # captura dela (roque/peão duplo para casa ocupada não
            # são legais).
            if any(reply.to_square == promotion.to_square
                   for reply in probe.legal_moves):
                gain -= _HEURISTIC_CP[chess.QUEEN]
        finally:
            probe.pop()
        if gain >= 100:
            return True
    return False


def _quiet_trapped_threat(board, mover_is_white, move) -> bool:
    """Beta 153: o lance candidato encurralou uma peça sem fuga?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Peça adversária de menor para cima atacada com ganho SEE-lite de
    pelo menos um peão (sem defesa vale o valor cheio; defendida vale
    o valor menos o atacante mais barato que pode capturar de
    verdade — rei fora e atacante cravado fora da linha da cravada
    fora, como no garfo da Beta 149; defensor cravado não recaptura,
    via ``_recapture_possible``) normalmente foge no lance seguinte,
    e por isso ataque simples não tem preço. Mas se nenhum lance
    legal dela chega a casa não atacada por quem moveu, ela está
    encurralada: o adversário precisa defendê-la, capturar quem
    ataca, contra-atacar ou dar xeque, e a precificação por
    respostas (``_quiet_threat_value``) decide o valor real de cada
    saída. Antes, peão que encurralava o bispo no canto valia o
    material parado e empatava com lance quieto que jogava a peça
    fora. Relevância: só dispara quando o lance ataca a peça, cobre
    uma casa de fuga dela ou descobriu o ataque ao sair da linha da
    deslizante; peça encurralada antiga sem relação com o lance não
    dispara, mantendo o gatilho raro e o teto de precificações por
    posição. Fuga para casa atacada só por peça cravada, fuga dando
    xeque e captura de quem ataca com defesa da casa podem disparar
    sem ganho real — quem decide é a precificação, que só enxerga
    capturas legais seguintes e a pior resposta, então falso
    positivo custa no máximo uma precificação do teto, nunca infla.
    Beta 187: peão encurralado entra no mesmo gatilho só no caso
    seguro — peão sem NENHUM lance legal (bloqueado na frente e sem
    captura, inclusive en passant): sem lance de fuga para contar,
    promoção e en passant não mudam a conta porque nem existem
    como lance legal; peão com qualquer lance legal (mesmo para
    casa atacada) segue sem preço, como na Beta 153. A relevância
    é a mesma (ataca o peão, descobriu o ataque ou cobre a casa de
    captura dele). Beta 191: o subconjunto que faltava entra —
    peão COM lances legais, mas todos os destinos atacados por
    quem moveu (empurrar, capturar, en passant ou promover só
    pousam em casa atacada): sem destino seguro, mover o peão
    perde o peão do mesmo jeito, então ele segue o fluxo comum
    das demais peças (a checagem de fuga logo abaixo já pula
    quem tem destino não atacado). Promoção tem vários lances
    para a mesma casa; o destino é o que conta. A captura do defensor em que a peça movida não
    ataca o alvo nem cobre fuga é precificada pelo gatilho próprio
    da Beta 188, no fim da cadeia.
    Custo: a varredura
    de alvos é a do garfo; os lances legais só são gerados, com
    ``from_mask``, para alvo com ganho e relevância possível (a peça
    movida ataca o alvo, descobriu o ataque ou alcança alguma casa
    que o alvo alcança — fuga legal de menor/dama/torre é sempre
    casa atacada por ela, então fora disso não há cobertura).
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or board.turn != opponent):
        # Dado podre (lance que não corresponde ao tabuleiro ou vez
        # errada): sem peça movida e vez do adversário não há
        # relevância nem fuga legal para afirmar.
        return False
    moved_attacks = board.attacks(move.to_square)
    # Beta 187/Beta 191: o peão entra na varredura no fluxo comum
    # (sem lance legal, Beta 187; todos os destinos atacados,
    # Beta 191); destino não atacado pula na checagem de fuga.
    for piece_type in (chess.QUEEN, chess.ROOK,
                       chess.BISHOP, chess.KNIGHT, chess.PAWN):
        for square in board.pieces(piece_type, opponent):
            attackers = board.attackers(mover, square)
            if not attackers:
                continue
            cheapest = None
            for attacker_square in attackers:
                attacker = board.piece_at(attacker_square)
                if attacker.piece_type == chess.KING:
                    continue
                if (board.is_pinned(mover, attacker_square)
                        and square not in board.pin(mover,
                                                    attacker_square)):
                    continue
                value = _HEURISTIC_CP[attacker.piece_type]
                if cheapest is None or value < cheapest:
                    cheapest = value
            if cheapest is None:
                continue
            gain = _HEURISTIC_CP[piece_type]
            if _recapture_possible(board, opponent, square):
                gain -= cheapest
            if gain < 100:
                continue
            # Relevância direta (a peça movida ataca o alvo) ou
            # descoberta (a origem estava entre a deslizante que
            # ataca e o alvo); a cobertura de fuga é conferida
            # abaixo, junto das casas de fuga.
            relevant = move.to_square in attackers or any(
                chess.BB_SQUARES[move.from_square] & chess.between(
                    attacker_square, square)
                for attacker_square in attackers)
            if not relevant and not (
                    moved_attacks & board.attacks(square)):
                # Nem ataca, nem descobriu, nem alcança casa que o
                # alvo alcança: não cobre fuga nenhuma dele.
                continue
            escapes = [escape.to_square for escape in
                       board.generate_legal_moves(
                           from_mask=chess.BB_SQUARES[square])]
            # Beta 191: peão com lances legais segue o fluxo comum
            # — a guarda abaixo pula quem tem destino não atacado;
            # com todos os destinos atacados, mover perde o peão
            # do mesmo jeito e ele está encurralado como os demais.
            if any(not board.attackers(mover, escape)
                   for escape in escapes):
                # Tem fuga para casa não atacada: ataque simples,
                # o adversário só tira a peça e nada se ganha.
                continue
            if relevant or any(move.to_square in board.attackers(
                    mover, escape) for escape in escapes):
                return True
    return False


def _quiet_mate_threat(board, mover_is_white, move) -> bool:
    """Beta 154: o lance candidato criou ameaça de mate em 1?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque já é precificado por respostas desde a Beta 147).
    Ameaça de mate consome o tempo do adversário igual ao garfo/
    cravada/espeto/promoção/encurralamento: ele precisa parar o
    mate, e a precificação por respostas (``_quiet_threat_value``)
    decide o valor real de cada saída — defesa, bloqueio, fuga do
    rei, captura de quem ameaça, contra-xeque e contra-mate entram
    na pior resposta. Antes, torre que chegava à coluna aberta
    ameaçando mate na última fileira valia o material parado e
    empatava com lance quieto que jogava o mate fora. A ameaça é
    conferida de verdade numa cópia com a vez de quem moveu ("se o
    adversário passasse, há mate em 1 legal?"), então falso
    positivo não existe: só o custo da cópia. Relevância mantém a
    cópia rara: só paga quem ataca a zona de perigo do rei (casa do
    rei, vizinhas, anel de cavalo do mate sufocado e duas casas na
    fileira/coluna do rei, onde cai o mate de última fileira),
    pousa nessa zona cobrindo fuga, roca defendendo a zona ou
    descobre deslizante que ataca a zona ao sair da linha dela.
    Limites documentados: mate ameaçado de longe sem tocar a zona
    (dama que ameaça mate na outra ponta da fileira do rei) segue
    sem preço. Beta 200: capturar o defensor do mate sem tocar a
    zona entra na relevância — a peça capturada atacava a fileira,
    coluna ou diagonal do rei antes do lance (cópia com o lance
    desfeito); o mate em 1
    seguinte é conferido na mesma cópia de sempre, então segundo
    defensor que sobra não dispara. Beta 201: defensor capturado
    en passant também entra — a casa da capturada é a do peão
    adversário ao lado da origem (fileira do destino, coluna da
    origem), não a casa de pouso; a relevância usa os ataques
    dessa casa antes do lance. Beta 202: qualquer captura roda
    o ramo (peão diagonal ou peça não-peão), então capturar o
    defensor já tocando a zona também estende a zona às linhas
    do rei. Limite restante: mate ameaçado de longe sem tocar a
    zona/linhas e sem capturar o defensor segue sem preço.
    Beta 203: mate de longe na fileira do rei entra na relevância
    quando a peça movida é deslizante e ataca a fileira do rei sem
    tocar a zona (dama em a1 ameaçando mate em a8), ou quando uma
    deslizante descoberta ao sair da origem ataca a fileira (bispo
    sai da coluna a e a torre a1 ameaça Ra8#). A fileira é o recorte
    de custo: atacar a fileira do rei sem tocar a zona é raro nos
    lances quietos (2,3% da movida deslizante e 0,6% da descoberta
    nas amostras de meio-jogo), então a cópia de conferência quase
    nunca roda à toa; as candidatas ao mate distante são as
    deslizantes que atacam a fileira, e o mate continua conferido
    lance a lance. Limite restante: mate de longe na coluna ou na
    diagonal do rei sem tocar a zona e sem capturar o defensor
    segue sem preço.
    Beta 204: mate de longe na coluna do rei entra na relevância
    pelo mesmo recorte da fileira — peça movida deslizante que
    ataca a coluna sem tocar a zona (dama em h8 ameaçando mate em
    g8 contra rei em g1), ou deslizante descoberta ao sair da
    origem que ataca a coluna (bispo sai da fileira 8 e a torre
    a8 ameaça Ra8-g8#). A coluna é o espelho exato da fileira:
    atacar a coluna sem tocar a zona é raro nos lances quietos,
    então a cópia de conferência quase nunca roda à toa, e o
    mate continua conferido lance a lance. Limite restante:
    mate de longe só na diagonal do rei sem tocar a zona/linhas
    e sem capturar o defensor segue sem preço.
    Beta 205: mate de longe na diagonal do rei entra na
    relevância pelo mesmo recorte — peça movida deslizante que
    ataca a diagonal sem tocar a zona/linhas (dama em c8
    ameaçando mate em c5 contra rei em g1, com a casa do mate
    coberta pelo bispo), ou deslizante descoberta ao sair da
    origem que ataca a diagonal (cavalo sai de d2 e o bispo c1
    ameaça a casa e3 coberta pela dama). A diagonal é o espelho
    da fileira/coluna: atacar a diagonal sem tocar a
    zona/linhas é raro nos lances quietos (5,0% das movidas
    quietas deslizantes nas amostras de meio-jogo da Beta 205),
    então a cópia de conferência quase nunca roda à toa, e o
    mate continua conferido lance a lance. Limite restante:
    mate de longe em casa fora das linhas do rei (salto de
    cavalo) sem tocar a zona/linhas/diagonal e sem capturar o
    defensor segue sem preço.
    Beta 206: capturar o defensor do mate de cavalo entra na
    relevância — a casa do mate pode pousar no anel de cavalo
    do rei (fora das linhas dele, a um salto de distância) e
    a capturada defendia essa casa sem atacar nenhuma linha
    do rei (torre toma o cavalo de b5 que defendia d6 contra
    o rei em e8; o lance seguinte, cavalo para d6, é mate).
    O ramo da captura passa a estender a zona também ao anel
    de cavalo do rei, então a cópia de conferência gera o
    salto do mate; segundo defensor que sobra não dispara.
    Limite restante: mate de longe sem tocar a zona, as
    linhas, a diagonal ou o anel do rei e sem capturar o
    defensor segue sem preço.
    Beta 207: candidato já relevante pela zona também gera as
    deslizantes distantes que miram as linhas do rei na cópia
    de conferência. Antes a geração do mate de longe só rodava
    quando o candidato entrava pelo ramo distante (`distant`),
    então quem já era relevante por atacar/pousar/descobrir a
    zona seguia sem gerar a torre/bispo que fecha o mate longe
    (cavalo cobre a fuga em f8 e a torre h1 fecha em h8; dama
    cobre e7/f8 e o bispo e2 fecha em h5): o lance valia o
    material parado embora o mate em 1 seguinte existisse. A
    porta de relevância não muda (a cópia roda nos mesmos
    candidatos); só a geração dentro dela inclui as deslizantes
    das linhas, e o mate continua conferido lance a lance.
    Limite restante: candidato que não toca zona/linhas/
    diagonal/anel nem captura o defensor segue sem preço
    mesmo criando o mate (ex.: bispo sai da coluna e a
    descoberta não mira zona nem linhas), e mate por avanço de
    peão que não é a peça movida e não ataca a zona também
    segue sem geração.
    Beta 208: candidato já relevante também gera o mate
    descoberto — as peças de quem moveu que estão entre uma
    deslizante própria e o rei adversário entram em
    ``mate_pieces``. Antes a peça que sairia da linha só era
    gerada se atacasse a zona/linhas na posição atual, fosse a
    própria movida ou fosse deslizante mirando as linhas;
    cavalo em b8 bloqueando a torre a8 contra o rei em g8 não
    atacava nada da zona e o mate descoberto Na6 nem era
    gerado na cópia, embora existisse. O pré-filtro logo
    abaixo já deixa passar quem sai de entre a deslizante e o
    rei (``discovered_from``), e o mate continua conferido
    lance a lance, então falso positivo não existe — só o
    custo de gerar as peças entre as deslizantes e o rei.
    Limite restante: candidato que não toca zona/linhas/
    diagonal/anel nem captura o defensor segue sem preço
    mesmo criando o mate, e mate por avanço de peão que não
    é a peça movida e não ataca a zona também segue sem
    geração.
    Beta 209: os dois limites de peão fecham. (a) Peão que
    pousa na sétima fileira relativa entra na relevância
    quando a casa de promoção (um passo adiante) cai na
    fileira, coluna ou diagonal do rei: peão em a7 contra
    rei em g8 não ataca a zona (só b8) nem pousa nela, mas
    a8 é a fileira do rei, então a cópia roda e confere o
    mate de promoção lance a lance. (b) Na cópia, os peões
    de quem moveu sempre geram lances: promoção de peão que
    não é o movido e não ataca a zona (a7-a8=D contra rei
    em g8, com o candidato cobrindo a fuga pela zona) era
    mate em 1 que nem era gerado; o pré-filtro (alinhado,
    perto do rei, descoberto ou roque) mais ``gives_check``
    e ``is_checkmate`` na cópia mantêm falso positivo zero —
    só o custo de gerar os peões, medido no teste. Limite
    restante: candidato quieto que não toca zona/linhas/
    diagonal/anel, não captura o defensor e não é peão
    chegando à sétima com promoção nas linhas segue sem
    preço mesmo criando o mate (ex.: bloqueia longe a
    interposição do defensor), e mate de peão só é gerado
    quando a cópia já roda por outro ramo de relevância.
    Beta 210: o segundo limite fecha — peão de quem moveu
    que já está na sétima fileira relativa, com a casa de
    promoção na fileira, coluna ou diagonal do rei, liga a
    cópia mesmo quando o candidato é irrelevante (cavalo
    quieto longe e a promoção a7-a8=D# seguinte valia o
    material parado, 620, embora o mate em 1 existisse).
    A promoção é conferida lance a lance na cópia, então
    promoção bloqueada ou interposição que sobra não
    disparam. Limite restante: candidato quieto que
    bloqueia longe a interposição do defensor e mate por
    avanço de peão não-movido que não promove (peão na
    sexta empurrando para a sétima) seguem sem preço
    quando o candidato não toca zona/linhas/diagonal/anel,
    não captura o defensor e não é peão na sétima.
    Beta 211: o último limite de peão fecha — peão de quem
    moveu na sexta fileira relativa, com a casa de promoção
    (duas casas adiante, mesma coluna) na fileira, coluna ou
    diagonal do rei, também liga a cópia com candidato
    irrelevante (cavalo quieto longe e o avanço b6-b7# —
    peão na sétima dando xeque, sem promover — valia o
    material parado embora o mate em 1 existisse). O avanço
    é conferido lance a lance na cópia, então avanço
    bloqueado, peão só na quinta ou avanço sem mate não
    disparam.
    Beta 212: o mesmo vale para o peão já na quinta fileira
    relativa — o avanço para a sexta pode ser o mate (a5-a6#
    contra rei em b7, peão na sexta dando xeque sem
    promover), e a casa de promoção segue sendo a
    referência das linhas; o avanço é conferido lance a
    lance na cópia, então peão só na quarta, avanço
    bloqueado ou avanço sem mate não disparam. Limite
    restante: candidato quieto que bloqueia longe a
    interposição do defensor segue sem preço quando não
    toca zona/linhas/diagonal/anel, não captura o defensor
    e não há peão de quem moveu na quinta/sexta/sétima com
    promoção nas linhas.
    Beta 213: o mesmo vale para o peão já na quarta fileira
    relativa — o avanço para a quinta pode ser o mate
    (a4-a5# contra rei em b6, peão na quinta dando xeque
    sem promover), e a casa de promoção segue sendo a
    referência das linhas; o avanço é conferido lance a
    lance na cópia, então peão só na terceira, avanço
    bloqueado ou avanço sem mate não disparam. Limite
    restante: candidato quieto que bloqueia longe a
    interposição do defensor segue sem preço quando não
    toca zona/linhas/diagonal/anel, não captura o defensor
    e não há peão de quem moveu na quarta/quinta/sexta/
    sétima com promoção nas linhas.
    Beta 214: o mesmo vale para o peão já na terceira
    fileira relativa — o avanço para a quarta pode ser o
    mate (a3-a4# contra rei em b5, peão na quarta dando
    xeque sem promover), e a casa de promoção segue sendo
    a referência das linhas; o avanço é conferido lance a
    lance na cópia, então peão só na segunda, avanço
    bloqueado ou avanço sem mate não disparam.
    Beta 215: o mesmo vale para o peão já na segunda
    fileira relativa — o avanço para a terceira pode ser
    o mate (a2-a3# contra rei em b4, peão na terceira
    dando xeque sem promover), e a casa de promoção
    (seis casas adiante) segue sendo a referência das
    linhas; o avanço é conferido lance a lance na cópia,
    então peão só na primeira, avanço bloqueado, promoção
    fora das linhas ou avanço sem mate não disparam.
    Beta 216: cavalo de quem moveu já pronto para o salto do
    mate no anel do rei também liga a cópia com candidato
    irrelevante — cavalo que ataca casa vazia do anel de
    cavalo do rei, apoiada por outra peça de quem moveu e
    sem ataque do adversário (rei quieto longe e o Nd6#
    seguinte valia o material parado, 1950, embora o mate
    em 1 existisse). O recorte apoio + casa livre + sem
    ataque do adversário é raro (~2% dos lances quietos nas
    amostras da Beta 216) e o salto é conferido lance a
    lance na cópia, então casa ocupada, sem apoio, defendida
    pelo adversário ou cavalo longe não disparam.
    Beta 217: deslizante de quem moveu já pronta para o
    mate na zona de perigo também liga a cópia com
    candidato irrelevante — deslizante que ataca casa
    vazia da zona de perigo, apoiada por outra peça de
    quem moveu e sem ataque do adversário (torre em e1
    pronta para Te8# e o rei quieto longe valia o material
    parado, 1060, embora o mate em 1 existisse). O recorte
    casa livre da zona + apoio + sem ataque do adversário
    é raro e o mate continua conferido lance a lance na
    cópia, então casa ocupada, sem apoio, defendida pelo
    adversário ou deslizante longe não disparam.
    Limite restante: candidato quieto que bloqueia longe
    a interposição do defensor segue sem preço quando não
    toca zona/linhas/diagonal/anel, não captura o defensor,
    não há peão de quem moveu na segunda/terceira/quarta/
    quinta/sexta/sétima com promoção nas linhas, não há
    cavalo pronto para o salto do mate no anel pelo recorte
    da Beta 216 e nenhuma deslizante pronta para a zona
    pelo recorte da Beta 217 (casa ocupada, sem apoio ou
    defendida pelo adversário ficam fora pelo custo).
    Beta 218: deslizante de quem moveu já pronta para o
    mate nas linhas do rei também liga a cópia com
    candidato irrelevante — deslizante que ataca casa
    vazia da fileira, coluna ou diagonal do rei, apoiada
    por outra peça de quem moveu e sem ataque do
    adversário (torre em a1 pronta para Ta8# contra o rei
    em g8 e o rei quieto longe valia o material parado,
    1390, embora o mate em 1 existisse). O recorte é casa
    livre das linhas + apoio + sem ataque do adversário,
    raro nos quietos, e o mate continua conferido lance
    a lance na cópia, então casa ocupada, sem apoio,
    defendida pelo adversário ou cavalo (não deslizante)
    pronto para as linhas não disparam. Limite restante:
    candidato quieto que bloqueia longe a interposição do
    defensor segue sem preço quando não toca zona/linhas/
    diagonal/anel, não captura o defensor, não há peão de
    quem moveu na segunda..setima com promoção nas linhas,
    não há cavalo pronto para o anel, nenhuma deslizante
    pronta para a zona nem para as linhas (casa ocupada,
    sem apoio ou defendida ficam fora pelo custo), e
    cavalo pronto para casa das linhas segue fora.
    Beta 219: cavalo de quem moveu já pronto para a casa
    das linhas do rei (fileira, coluna ou diagonal) também
    liga a cópia com candidato irrelevante — cavalo em d5
    pronto para Nb4 descobrindo o bispo a8 contra o rei em
    e4, com o rei quieto longe valendo o material parado
    embora o mate em 1 seguinte existisse. O recorte é o
    espelho do deslizante da Beta 218: casa vazia das
    linhas, atacada pelo cavalo, apoiada por outra peça de
    quem moveu e sem ataque do adversário — raro — e o
    salto continua conferido lance a lance na cópia, então
    casa ocupada, sem apoio, defendida pelo adversário ou
    cavalo longe não disparam. Limite restante: candidato
    quieto que bloqueia longe a interposição do defensor
    segue sem preço quando não toca zona/linhas/diagonal/
    anel, não captura o defensor, não há peão de quem moveu
    na segunda..setima com promoção nas linhas, não há
    cavalo pronto para o anel, nenhuma deslizante pronta
    para a zona nem para as linhas e nenhum cavalo pronto
    para as linhas (casa ocupada, sem apoio ou defendida
    ficam fora pelo custo).
    Beta 220: peão de quem moveu já pronto para avançar
    para a casa das linhas do rei (fileira, coluna ou
    diagonal) também liga a cópia com candidato
    irrelevante — peão em a4 pronto para a5# contra o rei
    em b6 valia o material parado (2470) embora o mate em
    1 seguinte existisse. O recorte é a casa de avanço
    (um passo à frente) vazia nas linhas — distinto do
    recorte de promoção das Betas 210-215, que exige a
    casa de promoção nas linhas e perdia o avanço que
    cruza a diagonal e sai dela na promoção — e o avanço
    continua conferido lance a lance na cópia, então
    avanço bloqueado, peão longe das linhas ou avanço sem
    mate não disparam. Limite restante: candidato quieto
    que bloqueia longe a interposição do defensor segue
    sem preço quando não toca zona/linhas/diagonal/anel,
    não captura o defensor, não há peão de quem moveu na
    segunda..setima com promoção nas linhas, nenhum peão
    pronto para avançar às linhas, não há cavalo pronto
    para o anel, nenhuma deslizante pronta para a zona
    nem para as linhas e nenhum cavalo pronto para as
    linhas (casa ocupada, sem apoio ou defendida ficam
    fora pelo custo).
    Beta 221: peão de quem moveu na fileira inicial
    pronto para o avanço duplo para a casa das linhas do
    rei também liga a cópia com candidato irrelevante —
    peão em a2 pronto para a4# contra o rei em b5 valia o
    material parado (1290) embora o mate em 1 seguinte
    existisse. O recorte é a casa do avanço duplo (duas
    casas à frente) vazia nas linhas, com a casa do meio
    também vazia — distinto do avanço simples da Beta 220
    (a3 fora das linhas) e da promoção das Betas 210-215
    (a8 fora das linhas) — e o avanço continua conferido
    lance a lance na cópia, então avanço bloqueado no meio
    ou no destino, peão longe das linhas ou avanço sem
    mate não disparam. Limite restante: candidato quieto
    que bloqueia longe a interposição do defensor segue
    sem preço quando não toca zona/linhas/diagonal/anel,
    não captura o defensor, não há peão de quem moveu na
    segunda..setima com promoção nas linhas, nenhum peão
    pronto para avançar às linhas nem para o avanço duplo
    às linhas, não há cavalo pronto para o anel, nenhuma
    deslizante pronta para a zona nem para as linhas e
    nenhum cavalo pronto para as linhas (casa ocupada,
    sem apoio ou defendida ficam fora pelo custo).
    Beta 222: peão de quem moveu já pronto para capturar
    para a casa das linhas do rei (fileira, coluna ou
    diagonal) também liga a cópia com candidato irrelevante
    — peão em b5 pronto para bxc6# contra o rei em d7 valia
    o material parado embora o mate em 1 seguinte existisse.
    O recorte é a casa de captura diagonal (um passo à
    frente e um ao lado) ocupada por peça adversária que não
    o rei e nas linhas — distinto do avanço simples da Beta
    220 (casa reta vazia), do avanço duplo da Beta 221 e da
    promoção das Betas 210-215 (casa de promoção nas linhas,
    que perdia a captura que cruza a diagonal e sai dela na
    promoção) — e a captura continua conferida lance a
    lance na cópia logo abaixo, então casa vazia, própria,
    fora das linhas ou captura sem mate não disparam.
    Limite restante: candidato quieto que bloqueia longe a
    interposição do defensor segue sem preço quando não toca
    zona/linhas/diagonal/anel, não captura o defensor, não há
    peão de quem moveu na segunda..setima com promoção nas
    linhas, nenhum peão pronto para avançar às linhas, para
    o avanço duplo às linhas nem para capturar às linhas,
    não há cavalo pronto para o anel, nenhuma deslizante
    pronta para a zona nem para as linhas e nenhum cavalo
    pronto para as linhas (casa ocupada, sem apoio ou
    defendida ficam fora pelo custo); teto de 2 ameaças
    segue valendo.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    moved = board.piece_at(move.to_square)
    king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or board.turn != opponent or king_square is None
            or board.is_check()):
        # Dado podre (lance que não corresponde ao tabuleiro, vez
        # errada ou sem rei) ou xeque já precificado: sem ameaça
        # silenciosa para afirmar.
        return False
    king_file = chess.square_file(king_square)
    king_rank = chess.square_rank(king_square)
    danger = (int(board.attacks(king_square))
              | chess.BB_SQUARES[king_square]
              | chess.BB_KNIGHT_ATTACKS[king_square])
    for step in (-2, -1, 1, 2):
        if 0 <= king_file + step < 8:
            danger |= chess.BB_SQUARES[
                chess.square(king_file + step, king_rank)]
        if 0 <= king_rank + step < 8:
            danger |= chess.BB_SQUARES[
                chess.square(king_file, king_rank + step)]
    # Beta 203: fileira do rei adversário — é nela que mora o mate
    # de longe (torre/dama na outra ponta da fileira). O recorte é
    # só a fileira, pelo custo medido (docstring acima).
    # Beta 204: coluna do rei adversário — o espelho exato da
    # fileira (dama na outra ponta da coluna ameaçando o mate na
    # casa distante da coluna).
    # Beta 205: diagonais do rei adversário logo abaixo — o
    # espelho da fileira/coluna (bispo/dama na outra ponta da
    # diagonal ameaçando o mate na casa distante dela).
    king_rank_mask = 0
    king_file_mask = 0
    for step in range(8):
        king_rank_mask |= chess.BB_SQUARES[chess.square(step, king_rank)]
        king_file_mask |= chess.BB_SQUARES[chess.square(king_file, step)]
    # Beta 205: diagonais do rei adversário — é nelas que mora o
    # mate de longe na diagonal (bispo/dama mirando a casa
    # distante da diagonal). O recorte é o espelho da
    # fileira/coluna (docstring acima).
    king_diagonal_mask = 0
    for square in range(64):
        if abs(chess.square_file(square) - king_file) == abs(
                chess.square_rank(square) - king_rank):
            king_diagonal_mask |= chess.BB_SQUARES[square]
    relevant = bool(int(board.attacks(move.to_square)) & danger) or (
        chess.BB_SQUARES[move.to_square] & danger)
    if not relevant and moved.piece_type == chess.KING and abs(
            chess.square_file(move.to_square)
            - chess.square_file(move.from_square)) == 2:
        # Roque: quem ameaça é a torre que pousa ao lado do rei.
        rook_file = 5 if chess.square_file(move.to_square) == 6 else 3
        rook_square = chess.square(
            rook_file, chess.square_rank(move.to_square))
        rook = board.piece_at(rook_square)
        relevant = (rook is not None and rook.color == mover
                    and rook.piece_type == chess.ROOK
                    and bool(int(board.attacks(rook_square)) & danger))
    # Beta 203: mate de longe na fileira do rei pela descoberta ou
    # pela própria movida deslizante. `distant_sliders` guarda as
    # deslizantes descobertas que atacam a fileira sem tocar a zona.
    distant = False
    distant_sliders = 0
    if not relevant:
        # Descoberta: a peça movida saiu da linha de uma deslizante
        # própria que agora ataca a zona de perigo.
        for slider_square in board.attackers(mover, move.from_square):
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            for target in chess.SquareSet(
                    int(board.attacks(slider_square)) & danger):
                if chess.BB_SQUARES[move.from_square] & chess.between(
                        slider_square, target):
                    relevant = True
                    break
            if relevant:
                break
            # Beta 203: a mesma descoberta mirando a fileira do rei
            # (longe da zona): a deslizante vira candidata ao mate
            # distante na cópia de conferência.
            # Beta 204: idem mirando a coluna do rei.
            # Beta 205: idem mirando a diagonal do rei.
            for target in chess.SquareSet(
                    int(board.attacks(slider_square))
                    & (king_rank_mask | king_file_mask
                       | king_diagonal_mask)):
                if chess.BB_SQUARES[move.from_square] & chess.between(
                        slider_square, target):
                    distant_sliders |= chess.BB_SQUARES[slider_square]
                    break
    # Beta 201: captura diagonal de peão (comum ou en passant)
    # roda o ramo mesmo já relevante — o peão que pousa atacando
    # a zona pode ter tirado o defensor de um mate distante nas
    # linhas do rei, e sem estender a zona a cópia de conferência
    # nem gera o lance do mate. Beta 202: qualquer captura roda
    # o ramo, não só a de peão — dama que captura o defensor já
    # tocando a zona pela fileira (ex.: Qxb7 atacando e7) seguia
    # sem a extensão às linhas do rei, e o mate distante da torre
    # nem era gerado na cópia. A porta é peça movida não-peão ou
    # peão diagonal (toda captura cai num dos dois; peão reto
    # nunca captura); lance quieto de não-peão já relevante paga
    # a cópia à toa e sai sem extensão (capturada vazia). O mate
    # continua conferido lance a lance na cópia, então falso
    # positivo não existe — só o custo da cópia.
    diagonal_pawn = (moved.piece_type == chess.PAWN
                     and chess.square_file(move.to_square)
                     != chess.square_file(move.from_square))
    if (not relevant or diagonal_pawn
            or moved.piece_type != chess.PAWN) \
            and board.move_stack and board.move_stack[-1] == move:
        # Beta 200: a captura tirou o defensor do mate sem tocar a
        # zona de perigo (ex.: cavalo toma o bispo que defendia a8
        # e a torre dá mate na fila seguinte). Relevância é a peça
        # capturada atacar a zona antes do lance; o mate em 1 é
        # conferido logo abaixo na cópia, então defesa que sobra
        # (segundo defensor) não dispara. Cópia só neste ramo, com
        # o lance desfeito para enxergar a capturada.
        before = board.copy()
        before.pop()
        # Beta 201: en passant captura o peão adversário que está
        # ao lado da origem (mesma fileira da origem, fileira do
        # destino), não a peça da casa de pouso (vazia). Sem isto,
        # o defensor capturado en passant seguia sem preço.
        captured_square = move.to_square
        if (moved.piece_type == chess.PAWN
                and chess.square_file(move.to_square)
                != chess.square_file(move.from_square)
                and before.piece_at(move.to_square) is None):
            captured_square = chess.square(
                chess.square_file(move.to_square),
                chess.square_rank(move.from_square))
        captured = before.piece_at(captured_square)
        if captured is not None and captured.color == opponent:
            # A casa do mate pode pousar longe na fileira, coluna
            # ou diagonal do rei (torre em a8 contra rei em g8):
            # a zona de perigo estende so neste ramo para as
            # linhas do rei, e a conferência do mate logo abaixo
            # gera os lances dessas casas tambem.
            # Beta 206: a casa do mate de cavalo pousa no anel de
            # cavalo do rei, fora das linhas dele (cavalo em d6
            # contra o rei em e8); a capturada que defendia so
            # esse anel (cavalo de b5) sem atacar linha nenhuma
            # tambem entra na relevância, com o mesmo estender
            # da zona — o mate continua conferido lance a lance.
            lines = chess.BB_KNIGHT_ATTACKS[king_square]
            for square in range(64):
                if (chess.square_file(square) == king_file
                        or chess.square_rank(square) == king_rank
                        or abs(chess.square_file(square) - king_file)
                        == abs(chess.square_rank(square)
                               - king_rank)):
                    lines |= chess.BB_SQUARES[square]
            if int(before.attacks(captured_square)) & lines:
                relevant = True
                danger |= lines
    if not relevant and moved.piece_type in (
            chess.BISHOP, chess.ROOK, chess.QUEEN) \
            and int(board.attacks(move.to_square)) & (
                king_rank_mask | king_file_mask | king_diagonal_mask):
        # Beta 203: a movida deslizante ataca a fileira do rei sem
        # tocar a zona (dama em a1 ameaçando mate em a8) — o mate de
        # longe é conferido na cópia logo abaixo, como nos demais
        # ramos, então falso positivo não existe.
        # Beta 204: idem atacando a coluna do rei (dama em h8
        # ameaçando mate em g8 contra rei em g1).
        # Beta 205: idem atacando a diagonal do rei (dama em c8
        # ameaçando mate em c5 contra rei em g1).
        distant = True
    if distant_sliders:
        distant = True
    if distant:
        relevant = True
    if not relevant and moved.piece_type == chess.PAWN:
        # Beta 209: peão que pousa na sétima fileira relativa
        # com a casa de promoção nas linhas do rei (peão em a7,
        # promoção em a8 na fileira do rei em g8) — o peão não
        # ataca a zona (só b8) nem pousa nela, mas o mate de
        # promoção seguinte existe; a cópia confere lance a
        # lance, então promoção bloqueada não dispara.
        seventh_rank = 6 if mover_is_white else 1
        if chess.square_rank(move.to_square) == seventh_rank:
            promotion_square = chess.square(
                chess.square_file(move.to_square),
                7 if mover_is_white else 0)
            if chess.BB_SQUARES[promotion_square] & (
                    king_rank_mask | king_file_mask
                    | king_diagonal_mask):
                relevant = True
    if not relevant:
        # Beta 210: peão de quem moveu já na sétima relativa
        # com promoção nas linhas do rei também liga a cópia,
        # mesmo com candidato irrelevante (cavalo quieto longe
        # e a promoção seguinte é mate): antes a cópia só
        # rodava por outro ramo de relevância e o mate de
        # peão nem era gerado. A promoção é conferida lance a
        # lance na cópia, então bloqueio/interposição não
        # disparam; o custo é só varrer os peões de quem moveu.
        # Beta 211: o mesmo vale para o peão já na sexta
        # relativa — o avanço para a sétima (sem promover)
        # pode ser o mate (b6-b7# contra rei em a8), e a
        # casa de promoção segue sendo a referência das
        # linhas; o avanço é conferido lance a lance.
        # Beta 212: idem para o peão já na quinta relativa —
        # o avanço para a sexta pode ser o mate (a5-a6#
        # contra rei em b7); peão só na quarta não liga.
        # Beta 213: idem para o peão já na quarta relativa —
        # o avanço para a quinta pode ser o mate (a4-a5#
        # contra rei em b6); peão só na terceira não liga.
        # Beta 214: idem para o peão já na terceira relativa —
        # o avanço para a quarta pode ser o mate (a3-a4#
        # contra rei em b5); peão só na segunda não liga.
        # Beta 215: idem para o peão já na segunda relativa —
        # o avanço para a terceira pode ser o mate (a2-a3#
        # contra rei em b4); peão só na primeira não liga.
        seventh_rank = 6 if mover_is_white else 1
        sixth_rank = 5 if mover_is_white else 2
        fifth_rank = 4 if mover_is_white else 3
        fourth_rank = 3 if mover_is_white else 4
        third_rank = 2 if mover_is_white else 5
        second_rank = 1 if mover_is_white else 6
        promotion_rank = 7 if mover_is_white else 0
        for pawn_square in board.pieces(chess.PAWN, mover):
            if chess.square_rank(pawn_square) not in (
                    seventh_rank, sixth_rank, fifth_rank,
                    fourth_rank, third_rank, second_rank):
                continue
            promotion_square = chess.square(
                chess.square_file(pawn_square), promotion_rank)
            if chess.BB_SQUARES[promotion_square] & (
                    king_rank_mask | king_file_mask
                    | king_diagonal_mask):
                relevant = True
                break
    if not relevant:
        # Beta 216: cavalo de quem moveu já pronto para o
        # salto do mate no anel do rei também liga a cópia,
        # mesmo com candidato irrelevante (rei quieto longe
        # e o Nd6# seguinte existia sem preço). O recorte é
        # casa vazia do anel de cavalo do rei, atacada pelo
        # cavalo, apoiada por outra peça de quem moveu e sem
        # ataque do adversário — raro (~2% dos quietos nas
        # amostras da Beta 216) — e o salto continua
        # conferido lance a lance na cópia logo abaixo.
        knight_ring = chess.BB_KNIGHT_ATTACKS[king_square]
        for knight_square in board.pieces(chess.KNIGHT, mover):
            for target in chess.SquareSet(
                    int(board.attacks(knight_square))
                    & knight_ring):
                if board.piece_at(target) is None \
                        and int(board.attackers_mask(
                            mover, target)) & ~chess.BB_SQUARES[
                                knight_square] \
                        and not board.attackers_mask(
                            opponent, target):
                    relevant = True
                    break
            if relevant:
                break
    if not relevant:
        # Beta 217: deslizante de quem moveu já pronta para
        # o mate na zona de perigo também liga a cópia,
        # mesmo com candidato irrelevante (torre em e1
        # pronta para Te8# e o rei quieto longe valia o
        # material parado). O recorte é casa vazia da zona
        # de perigo, atacada pela deslizante, apoiada por
        # outra peça de quem moveu e sem ataque do
        # adversário — raro — e o mate continua conferido
        # lance a lance na cópia logo abaixo.
        ready_sliders = (board.pieces_mask(chess.BISHOP, mover)
                         | board.pieces_mask(chess.ROOK, mover)
                         | board.pieces_mask(chess.QUEEN, mover))
        for slider_square in chess.SquareSet(ready_sliders):
            for target in chess.SquareSet(
                    int(board.attacks(slider_square)) & danger):
                if board.piece_at(target) is None \
                        and int(board.attackers_mask(
                            mover, target)) & ~chess.BB_SQUARES[
                                slider_square] \
                        and not board.attackers_mask(
                            opponent, target):
                    relevant = True
                    break
            if relevant:
                break
    if not relevant:
        # Beta 218: deslizante de quem moveu já pronta para
        # o mate nas linhas do rei (fileira, coluna ou
        # diagonal) também liga a cópia, mesmo com candidato
        # irrelevante (torre em a1 pronta para Ta8# e o rei
        # quieto longe valia o material parado). O recorte é
        # casa vazia das linhas, atacada pela deslizante,
        # apoiada por outra peça de quem moveu e sem ataque
        # do adversário — raro — e o mate continua conferido
        # lance a lance na cópia logo abaixo.
        lines_mask = (king_rank_mask | king_file_mask
                      | king_diagonal_mask)
        ready_sliders = (board.pieces_mask(chess.BISHOP, mover)
                         | board.pieces_mask(chess.ROOK, mover)
                         | board.pieces_mask(chess.QUEEN, mover))
        for slider_square in chess.SquareSet(ready_sliders):
            for target in chess.SquareSet(
                    int(board.attacks(slider_square)) & lines_mask):
                if board.piece_at(target) is None \
                        and int(board.attackers_mask(
                            mover, target)) & ~chess.BB_SQUARES[
                                slider_square] \
                        and not board.attackers_mask(
                            opponent, target):
                    relevant = True
                    break
            if relevant:
                break
    if not relevant:
        # Beta 219: cavalo de quem moveu já pronto para a
        # casa das linhas do rei (fileira, coluna ou
        # diagonal) também liga a cópia, mesmo com candidato
        # irrelevante (cavalo em d5 pronto para Nb4
        # descobrindo o bispo a8 contra o rei em e4 e o rei
        # quieto longe valia o material parado). O recorte é
        # casa vazia das linhas, atacada pelo cavalo, apoiada
        # por outra peça de quem moveu e sem ataque do
        # adversário — raro — e o salto continua conferido
        # lance a lance na cópia logo abaixo.
        lines_mask = (king_rank_mask | king_file_mask
                      | king_diagonal_mask)
        for knight_square in board.pieces(chess.KNIGHT, mover):
            for target in chess.SquareSet(
                    int(board.attacks(knight_square)) & lines_mask):
                if board.piece_at(target) is None \
                        and int(board.attackers_mask(
                            mover, target)) & ~chess.BB_SQUARES[
                                knight_square] \
                        and not board.attackers_mask(
                            opponent, target):
                    relevant = True
                    break
            if relevant:
                break
    if not relevant:
        # Beta 220: peão de quem moveu já pronto para
        # avançar para a casa das linhas do rei (fileira,
        # coluna ou diagonal) também liga a cópia, mesmo
        # com candidato irrelevante (peão em a4 pronto
        # para a5# contra o rei em b6 e o rei quieto longe
        # valia o material parado). O recorte é a casa de
        # avanço (um passo à frente) vazia nas linhas —
        # distinto do recorte de promoção das Betas
        # 210-215, que exige a casa de promoção nas linhas
        # e perdia o avanço que cruza a diagonal e sai
        # dela na promoção — e o avanço continua conferido
        # lance a lance na cópia logo abaixo.
        lines_mask = (king_rank_mask | king_file_mask
                      | king_diagonal_mask)
        advance_step = 1 if mover_is_white else -1
        promotion_rank = 7 if mover_is_white else 0
        for pawn_square in board.pieces(chess.PAWN, mover):
            pawn_rank = chess.square_rank(pawn_square)
            if pawn_rank == promotion_rank:
                # Peão na última fileira não avança: a
                # promoção dele é o recorte das Betas
                # 210-215, já conferido acima.
                continue
            advance_square = chess.square(
                chess.square_file(pawn_square),
                pawn_rank + advance_step)
            if chess.BB_SQUARES[advance_square] & lines_mask \
                    and board.piece_at(advance_square) is None:
                relevant = True
                break
    if not relevant:
        # Beta 221: peão de quem moveu na fileira inicial
        # pronto para o avanço duplo para a casa das linhas
        # do rei também liga a cópia, mesmo com candidato
        # irrelevante (peão em a2 pronto para a4# contra o
        # rei em b5 e o rei quieto longe valia o material
        # parado). O recorte é a casa do avanço duplo (duas
        # casas à frente) vazia nas linhas, com a casa do
        # meio também vazia — distinto do avanço simples da
        # Beta 220 (a3 fora das linhas) e da promoção das
        # Betas 210-215 (a8 fora das linhas) — e o avanço
        # continua conferido lance a lance na cópia logo
        # abaixo, então avanço bloqueado no meio ou no
        # destino, peão longe das linhas ou avanço sem mate
        # não disparam.
        lines_mask = (king_rank_mask | king_file_mask
                      | king_diagonal_mask)
        start_rank = 1 if mover_is_white else 6
        step = 1 if mover_is_white else -1
        for pawn_square in board.pieces(chess.PAWN, mover):
            if chess.square_rank(pawn_square) != start_rank:
                continue
            pawn_file = chess.square_file(pawn_square)
            mid_square = chess.square(
                pawn_file, start_rank + step)
            double_square = chess.square(
                pawn_file, start_rank + 2 * step)
            if chess.BB_SQUARES[double_square] & lines_mask \
                    and board.piece_at(mid_square) is None \
                    and board.piece_at(double_square) is None:
                relevant = True
                break
    if not relevant:
        # Beta 222: peão de quem moveu já pronto para
        # capturar para a casa das linhas do rei também liga
        # a cópia, mesmo com candidato irrelevante (peão em
        # b5 pronto para bxc6# contra o rei em d7 e o rei
        # quieto longe valia o material parado). O recorte é
        # a casa de captura diagonal (um passo à frente e um
        # ao lado) ocupada por peça adversária que não o rei
        # e nas linhas — distinto do avanço simples da Beta
        # 220 (casa reta vazia), do avanço duplo da Beta 221
        # e da promoção das Betas 210-215 (casa de promoção
        # nas linhas, que perdia a captura que cruza a
        # diagonal e sai dela na promoção) — e a captura
        # continua conferida lance a lance na cópia logo
        # abaixo, então casa vazia, própria, fora das linhas
        # ou captura sem mate não disparam.
        lines_mask = (king_rank_mask | king_file_mask
                      | king_diagonal_mask)
        step = 1 if mover_is_white else -1
        for pawn_square in board.pieces(chess.PAWN, mover):
            pawn_file = chess.square_file(pawn_square)
            pawn_rank = chess.square_rank(pawn_square)
            if not 0 <= pawn_rank + step < 8:
                continue
            for file_delta in (-1, 1):
                if not 0 <= pawn_file + file_delta < 8:
                    continue
                capture_square = chess.square(
                    pawn_file + file_delta, pawn_rank + step)
                if not chess.BB_SQUARES[capture_square] & lines_mask:
                    continue
                victim = board.piece_at(capture_square)
                if victim is not None \
                        and victim.color == opponent \
                        and victim.piece_type != chess.KING:
                    relevant = True
                    break
            if relevant:
                break
    if not relevant:
        return False
    # Cópia sem histórico com a vez de quem moveu: "se o adversário
    # passasse, o mate em 1 existe?" En passant da cópia é limpo
    # porque a vez trocada não tem captura en passant legítima.
    probe = board.copy(stack=False)
    probe.turn = mover
    probe.ep_square = None
    # Só gera lances de quem pode dar o mate: peça que já ataca a
    # zona de perigo (o mate pousa nela ou cobre a fuga), a peça
    # movida e o rei com roque disponível (mate de roque). Gerar
    # todos os legais da cópia a cada candidato relevante custava
    # mais que a própria precificação nas amostras de meio-jogo.
    mate_pieces = chess.BB_SQUARES[move.to_square]
    for target in chess.SquareSet(danger):
        mate_pieces |= board.attackers_mask(mover, target)
    mover_king = board.king(mover)
    if mover_king is not None and board.has_castling_rights(mover):
        mate_pieces |= chess.BB_SQUARES[mover_king]
    # Beta 203: candidatas ao mate de longe na fileira são as
    # deslizantes que atacam a fileira (a torre descoberta, a
    # própria movida e as demais que miram a outra ponta); o
    # mate continua conferido lance a lance no pré-filtro e na
    # cópia, então gerar a mais só custa tempo de CPU.
    # Beta 204: idem para as deslizantes que atacam a coluna.
    # Beta 205: idem para as que atacam a diagonal.
    # Beta 207: a geração das deslizantes distantes roda sempre
    # que a cópia roda (relevante é sempre verdade aqui). Antes
    # ela só rodava com `distant` ligado — candidato que já era
    # relevante pela zona (ataca/pousa/descobre a zona) seguia
    # sem gerar a torre/bispo distante que dá o mate de longe
    # (cavalo cobre a fuga e a torre h1 fecha em h8; dama cobre
    # e7/f8 e o bispo e2 fecha em h5). O mate continua conferido
    # lance a lance, então falso positivo não existe — só o
    # custo de gerar as deslizantes que miram as linhas do rei.
    mate_pieces |= distant_sliders
    slider_mask = (board.pieces_mask(chess.BISHOP, mover)
                   | board.pieces_mask(chess.ROOK, mover)
                   | board.pieces_mask(chess.QUEEN, mover))
    for target in chess.SquareSet(
            king_rank_mask | king_file_mask | king_diagonal_mask):
        mate_pieces |= board.attackers_mask(
            mover, target) & slider_mask
    # Beta 208: peças de quem moveu entre uma deslizante própria
    # e o rei adversário também geram o lance do mate — sair da
    # linha descobrindo a deslizante (cavalo em b8 sai e a torre
    # a8 fecha a fileira) é mate descoberto mesmo quando a peça
    # que sai não ataca a zona nem nenhuma linha do rei na
    # posição atual, então ela não entrava em mate_pieces pelos
    # ramos acima. O pré-filtro logo abaixo já deixa passar quem
    # sai de entre a deslizante e o rei (discovered_from), e o
    # mate continua conferido lance a lance.
    for slider_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for slider_square in board.pieces(slider_type, mover):
            mate_pieces |= (board.occupied_co[mover]
                            & chess.between(slider_square, king_square))
    # Beta 209: peões de quem moveu também geram o lance do
    # mate na cópia — promoção de peão que não é o movido e
    # não ataca a zona (peão em a7 promovendo em a8 contra o
    # rei em g8: ataca só b8, fora da zona) era mate em 1
    # que nem era gerado. O pré-filtro logo abaixo (alinhado
    # com o rei, perto dele, descoberto ou roque) mais
    # gives_check/is_checkmate na cópia mantêm falso positivo
    # zero; o custo é só gerar os peões de quem moveu.
    mate_pieces |= board.pieces_mask(chess.PAWN, mover)
    near_king = (int(board.attacks(king_square))
                 | chess.BB_SQUARES[king_square]
                 | chess.BB_KNIGHT_ATTACKS[king_square])
    discovered_from = 0
    for slider_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for slider_square in board.pieces(slider_type, mover):
            discovered_from |= chess.between(slider_square, king_square)
    for mate_move in probe.generate_legal_moves(from_mask=mate_pieces):
        captured = probe.piece_at(mate_move.to_square)
        if captured is not None and captured.piece_type == chess.KING:
            # Posição corrompida: capturar o rei não é mate.
            continue
        # Pré-filtro do mate quieto da precificação: pousa atacando
        # o rei, descobre deslizante alinhada ou é roque.
        aligned = (
            chess.square_file(mate_move.to_square) == king_file
            or chess.square_rank(mate_move.to_square) == king_rank
            or abs(chess.square_file(mate_move.to_square) - king_file)
            == abs(chess.square_rank(mate_move.to_square) - king_rank))
        if (not aligned
                and not (chess.BB_SQUARES[mate_move.to_square]
                         & near_king)
                and not (chess.BB_SQUARES[mate_move.from_square]
                         & discovered_from)
                and not probe.is_castling(mate_move)):
            continue
        if not probe.gives_check(mate_move):
            continue
        probe.push(mate_move)
        try:
            if probe.is_checkmate():
                return True
        finally:
            probe.pop()
    return False


def _quiet_discovered_threat(board, mover_is_white, move) -> bool:
    """Beta 155: o lance candidato criou ataque descoberto duplo?

    ``board`` está logo após o candidato, vez do adversário e sem
    xeque (xeque descoberto já é precificado por respostas desde a
    Beta 147). Ataque descoberto simples — a peça sai da frente da
    deslizante e ela passa a atacar uma peça — não ganha nada
    sozinho: o adversário só tira o alvo da linha. E o descoberto
    duplo com os dois alvos de menor para cima já é o garfo da
    Beta 149, que varre todos os alvos atacados. O buraco era a
    perna de peão: o garfo exclui peão como alvo, então cavalo que
    saía da coluna da torre descobrindo ataque à dama e atacando
    peão indefeso valia o material parado e nem entrava nos
    candidatos, embora o adversário salve a dama e perca o peão.
    Aqui só dispara esse caso: a deslizante atrás da origem passa
    a atacar alvo capturável com ganho SEE-lite de pelo menos um
    peão (sem defesa vale o valor cheio; defendido vale o valor
    menos a deslizante — defensor cravado não recaptura, via
    ``_recapture_possible``), a peça movida ataca outro alvo
    também com ganho de pelo menos um peão, e pelo menos um dos
    dois alvos é peão. Deslizante ou peça movida cravada no rei só
    conta capturando na linha da cravada, como nas outras
    ameaças. Quem decide o valor real é a precificação por
    respostas (``_quiet_threat_value``): defesa dos dois alvos,
    captura de quem ataca, bloqueio da linha descoberta,
    contra-xeque e contra-captura entram na pior resposta, então
    ameaça parável não infla. Limites documentados: defesa
    cruzada entre os alvos (a dama descoberta defendendo o peão
    atacado, que foge e o indefende) segue sem preço, porque o
    SEE-lite desconta a defesa antes de saber que ela foge; rei
    como peça movida (roque descoberto) também fica fora.
    Custo: só deslizantes que já atacam a origem são examinadas,
    e os alvos da peça movida só são varridos se a linha
    descoberta achou alvo com ganho.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()):
        # Dado podre (lance que não corresponde ao tabuleiro, vez
        # errada), rei movido ou xeque já precificado: sem ameaça
        # silenciosa para afirmar.
        return False
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A própria peça movida atacando a origem não é a
            # deslizante de trás: nada foi descoberto por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direção da linha: da deslizante, passando pela origem
        # que a peça movida desocupou, até o primeiro alvo atrás.
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peça da linha encerra: própria (inclusive a
            # movida pousando na linha) ou rei adversário (xeque
            # descoberto, já precificado) não são alvo silencioso.
            break
        if target is None:
            continue
        if (board.is_pinned(mover, slider_square)
                and target_square not in board.pin(mover,
                                                   slider_square)):
            continue
        gain = _HEURISTIC_CP[target.piece_type]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        # Segunda perna: a peça movida ataca outro alvo com ganho,
        # e pelo menos um dos alvos é peão (sem peão é o garfo da
        # Beta 149, já precificado no teto comum).
        moved_pinned = board.is_pinned(mover, move.to_square)
        moved_pin = (board.pin(mover, move.to_square)
                     if moved_pinned else None)
        for square in board.attacks(move.to_square):
            if square == target_square:
                continue
            piece = board.piece_at(square)
            if (piece is None or piece.color != opponent
                    or piece.piece_type == chess.KING):
                continue
            if (target.piece_type != chess.PAWN
                    and piece.piece_type != chess.PAWN):
                continue
            if moved_pinned and square not in moved_pin:
                continue
            second_gain = _HEURISTIC_CP[piece.piece_type]
            if _recapture_possible(board, opponent, square):
                second_gain -= _HEURISTIC_CP[moved.piece_type]
            if second_gain >= 100:
                return True
    return False


def _quiet_double_attack_threat(board, mover_is_white, move) -> bool:
    """Beta 156: o lance candidato criou ataque duplo com peao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    O garfo da Beta 149 exige dois alvos de menor para cima e o
    descoberto da Beta 155 exige deslizante atras da origem: cavalo
    que pousava atacando a dama e um peao indefeso, sem nada atras,
    valia o material parado e nem entrava nos candidatos, embora o
    adversario salve a dama e perca o peao. Aqui a peca movida
    ataca dois alvos adversarios capturaveis com ganho SEE-lite de
    pelo menos um peao cada (sem defesa vale o valor cheio;
    defendido vale o valor menos a peca movida — defensor cravado
    nao recaptura, via ``_recapture_possible``), e pelo menos um
    dos alvos e peao (sem peao e o garfo da Beta 149, ja
    precificado no teto comum). Vale tambem peao+peao indefesos.
    Peca movida cravada no rei so conta capturando na linha da
    cravada, como nas outras ameacas; rei como peca movida (roque)
    fica fora. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): defesa dos dois alvos,
    captura de quem ataca, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Limites
    documentados: defesa cruzada entre os alvos (a dama atacada
    defendendo o peao, que foge e o indefende) segue sem preco,
    porque o SEE-lite desconta a defesa antes de saber que ela
    foge; ataque duplo criado por outra peca que nao a movida
    (descoberta sem perna de peao na peca movida) tambem segue.
    Custo: so os ataques da peca movida sao varridos.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada), rei movido ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    moved_pinned = board.is_pinned(mover, move.to_square)
    moved_pin = (board.pin(mover, move.to_square)
                 if moved_pinned else None)
    targets = 0
    pawn_target = False
    for square in board.attacks(move.to_square):
        piece = board.piece_at(square)
        if (piece is None or piece.color != opponent
                or piece.piece_type == chess.KING):
            continue
        if moved_pinned and square not in moved_pin:
            continue
        gain = _HEURISTIC_CP[piece.piece_type]
        if _recapture_possible(board, opponent, square):
            gain -= _HEURISTIC_CP[moved.piece_type]
        if gain < 100:
            continue
        targets += 1
        if piece.piece_type == chess.PAWN:
            pawn_target = True
        if targets >= 2 and pawn_target:
            return True
    return False


def _quiet_relative_pin_threat(board, mover_is_white, move) -> bool:
    """Beta 157: o lance candidato explorou cravada relativa?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Na cravada relativa a deslizante ataca uma peca adversaria com
    outra peca adversaria atras dela na mesma linha, sem rei atras:
    a da frente pode sair da linha, mas expoe a de tras. O espeto
    da Beta 151 exige ganho capturando qualquer uma das duas com a
    propria deslizante, entao bispo cravando cavalo defendido na
    dama nao disparava (capturar o cavalo com o bispo perde a
    troca) — mesmo quando um peao atacava o cavalo: ficar perde o
    cavalo pelo peao, sair expoe a dama ao bispo, e o lance do peao
    valia o material parado. Aqui dispara esse caso: a deslizante
    captura a peca de tras com ganho SEE-lite de pelo menos um
    peao (sem defesa vale o valor cheio; defendida vale o valor
    menos a deslizante — defensor cravado nao recaptura, via
    ``_recapture_possible``) e outra peca de quem moveu, que nao a
    deslizante nem o rei, captura a da frente tambem com ganho de
    pelo menos um peao. Relevancia: o lance moveu a deslizante,
    moveu o atacante barato ou descobriu a linha ao sair da frente
    dela; cravada relativa antiga sem relacao com o lance nao
    dispara. Deslizante ou atacante cravado no rei so conta
    capturando na linha da cravada, como nas outras ameacas; rei
    atras e a cravada da Beta 150 e rei como peca movida (roque)
    fica fora. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): defesa extra da frente,
    captura de quem ataca, bloqueio da linha, fuga da peca de
    tras, contra-xeque e contra-captura entram na pior resposta,
    entao ameaca paravel nao infla. Limites documentados: captura
    do defensor da frente/de tras sem tocar na linha nem nos
    atacantes e defesa da deslizante/atacante que muda a conta
    seguem sem preco. Custo: so deslizantes ligadas ao lance sao
    varridas (a movida, as que atacam a origem — linha descoberta
    — e as que atacam alvo que a peca movida ataca).
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei adversario), rei movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    diagonal = ((1, 1), (1, -1), (-1, 1), (-1, -1))
    straight = ((1, 0), (-1, 0), (0, 1), (0, -1))
    directions_by_type = {chess.BISHOP: diagonal, chess.ROOK: straight,
                          chess.QUEEN: diagonal + straight}
    # Deslizantes candidatas pela relacao com o lance, como no
    # espeto da Beta 151: a movida, as que atacam a origem (linha
    # descoberta ao sair a peca que bloqueava) e as que atacam um
    # alvo que a peca movida passou a atacar (o atacante barato).
    relevant = set()
    if moved.piece_type in directions_by_type:
        relevant.add(move.to_square)
    for square in board.attackers(mover, move.from_square):
        if board.piece_at(square).piece_type in directions_by_type:
            relevant.add(square)
    for target in board.attacks(move.to_square):
        piece = board.piece_at(target)
        if (piece is None or piece.color != opponent
                or piece.piece_type == chess.KING):
            continue
        for square in board.attackers(mover, target):
            if (square != move.to_square
                    and board.piece_at(square).piece_type
                    in directions_by_type):
                relevant.add(square)
    for square in relevant:
        slider_type = board.piece_at(square).piece_type
        slider_value = _HEURISTIC_CP[slider_type]
        slider_pinned = board.is_pinned(mover, square)
        slider_pin = (board.pin(mover, square)
                      if slider_pinned else None)
        file_from = chess.square_file(square)
        rank_from = chess.square_rank(square)
        for step_file, step_rank in directions_by_type[slider_type]:
            # Anda a linha: primeira peca adversaria e a da frente,
            # segunda e a de tras; peca propria ou rei encerra a
            # linha (rei atras e a cravada da Beta 150, ja
            # precificada no teto comum).
            front = None
            file_to, rank_to = file_from, rank_from
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                target = chess.square(file_to, rank_to)
                piece = board.piece_at(target)
                if piece is None:
                    continue
                if piece.color != opponent or (
                        piece.piece_type == chess.KING):
                    break
                if front is None:
                    front = (target, piece.piece_type)
                    continue
                # Cravada relativa completa: frente e tras
                # adversarias. A deslizante precisa ganhar capturando
                # a de tras quando a da frente sair da linha.
                behind_gain = _HEURISTIC_CP[piece.piece_type]
                if _recapture_possible(board, opponent, target):
                    behind_gain -= slider_value
                if behind_gain < 100:
                    break
                if slider_pinned and target not in slider_pin:
                    break
                # Atacante barato da frente: outra peca, sem o rei,
                # capturando com ganho de pelo menos um peao.
                front_square, front_type = front
                front_defended = _recapture_possible(
                    board, opponent, front_square)
                for attacker_square in board.attackers(
                        mover, front_square):
                    if attacker_square == square:
                        continue
                    attacker = board.piece_at(attacker_square)
                    if attacker.piece_type == chess.KING:
                        continue
                    if (board.is_pinned(mover, attacker_square)
                            and front_square not in board.pin(
                                mover, attacker_square)):
                        continue
                    front_gain = _HEURISTIC_CP[front_type]
                    if front_defended:
                        front_gain -= _HEURISTIC_CP[
                            attacker.piece_type]
                    if front_gain < 100:
                        continue
                    # Relevancia de verdade: moveu a deslizante,
                    # moveu o atacante barato ou saiu da linha
                    # entre a deslizante e a frente.
                    if (move.to_square in (square, attacker_square)
                            or chess.BB_SQUARES[move.from_square]
                            & chess.between(square, front_square)):
                        return True
                break
    return False


def _quiet_overloaded_defender_threat(board, mover_is_white,
                                      move) -> bool:
    """Beta 158: o lance candidato explorou defensor sobrecarregado?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    A peca movida pousou atacada por um unico defensor adversario
    (sem o rei) que tambem defende outra peca adversaria de menor
    para cima, atacada por outra peca de quem moveu: se o defensor
    recaptura a isca, abandona a outra peca; se salva a outra, a
    isca fica com o que capturou ou recua. Antes, bispo que
    capturava peao defendido so pela dama que tambem defendia a
    torre atacada pela torre valia a troca perdida no SEE-lite e
    nem entrava nos candidatos, embora recapturar perdesse a torre
    e nao recapturar perdesse o peao. So dispara quando capturar a
    outra peca depois do desvio ganha pelo menos um peao alem do
    valor da isca (defesa de terceiro conta, e defensor que pousa
    na casa da isca ainda defendendo a outra peca tambem conta —
    conferido simulando a recaptura numa copia), e a isca tem casa
    vazia de recuo nao atacada, para o preco nao supor que ela
    sobrevive encurralada. Defensor ou atacante cravado no rei so
    conta capturando na linha da cravada, como nas outras ameacas;
    rei como peca movida (roque) fica fora. Quem decide o valor
    real e a precificacao por respostas (``_quiet_threat_value``):
    defesa extra da outra peca, captura de quem a ataca,
    contra-xeque e contra-captura entram na pior resposta, entao
    ameaca paravel nao infla. Limites documentados: outra peca
    sendo peao, isca sem recuo seguro e desvio em que quem ataca a
    outra peca e a propria isca seguem sem preco. Custo: so os
    atacantes da casa da isca e as pecas que o defensor defende
    sao varridos; a copia so e paga com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura na linha da cravada (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Defensor unico da isca: com dois recapturadores, um recaptura
    # sem abandonar a outra peca e nao ha sobrecarga.
    defenders = [square for square in board.attackers(
        opponent, move.to_square)
        if effective(opponent, square, move.to_square)]
    if len(defenders) != 1:
        return False
    defender_square = defenders[0]
    defender = board.piece_at(defender_square)
    if defender.piece_type == chess.KING:
        return False
    moved_value = _HEURISTIC_CP[moved.piece_type]
    for piece_type in (chess.QUEEN, chess.ROOK,
                       chess.BISHOP, chess.KNIGHT):
        for target_square in board.pieces(piece_type, opponent):
            if target_square == defender_square:
                continue
            # O defensor precisa defender de verdade a outra peca.
            if (defender_square not in board.attackers(
                    opponent, target_square)
                    or not effective(opponent, defender_square,
                                     target_square)):
                continue
            # Defesa que sobra depois do desvio: terceiro defensor
            # ou o proprio defensor pousando na casa da isca ainda
            # defendendo o alvo (simulado na copia).
            other_defended = any(
                square != defender_square
                and effective(opponent, square, target_square)
                for square in board.attackers(
                    opponent, target_square))
            if not other_defended:
                probe = board.copy(stack=False)
                recapture = chess.Move(
                    defender_square, move.to_square,
                    promotion=(chess.QUEEN
                               if defender.piece_type == chess.PAWN
                               and chess.square_rank(move.to_square)
                               in (0, 7) else None))
                if recapture in probe.legal_moves:
                    probe.push(recapture)
                    other_defended = (
                        move.to_square in probe.attackers(
                            opponent, target_square)
                        and (not probe.is_pinned(
                            opponent, move.to_square)
                            or target_square in probe.pin(
                                opponent, move.to_square)))
            for attacker_square in board.attackers(
                    mover, target_square):
                if attacker_square == move.to_square:
                    continue
                attacker = board.piece_at(attacker_square)
                if (attacker.piece_type == chess.KING
                        or not effective(mover, attacker_square,
                                         target_square)):
                    continue
                gain = _HEURISTIC_CP[piece_type]
                if other_defended:
                    gain -= _HEURISTIC_CP[attacker.piece_type]
                if gain - moved_value < 100:
                    continue
                # Recuo seguro da isca: casa vazia nao atacada, em
                # lance legal de quem moveu (copia com a vez dele;
                # en passant limpo, como na promocao da Beta 152).
                probe = board.copy(stack=False)
                probe.turn = mover
                probe.ep_square = None
                if any(probe.piece_at(retreat.to_square) is None
                       and not probe.attackers(
                           opponent, retreat.to_square)
                       for retreat in probe.generate_legal_moves(
                           from_mask=chess.BB_SQUARES[
                               move.to_square])):
                    return True
    return False


def _quiet_interference_threat(board, mover_is_white, move) -> bool:
    """Beta 159: o lance candidato fez interferencia que ganha peca?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Na interferencia a peca movida pousa entre uma deslizante
    adversaria e a peca que ela defendia na mesma linha, cortando
    a defesa: o alvo fica sem defesa efetiva e outra peca de quem
    moveu o captura com ganho. Antes, cavalo que se interpunha
    entre a torre e o peao defendido por ela valia o material
    parado e empatava com lance quieto, embora o peao caisse no
    lance seguinte. Interferencia generica nao ganha sozinha — o
    alvo foge, ou a deslizante captura a peca interposta e volta
    a defender o alvo da casa nova — entao so dispara o subconjunto
    seguro: o alvo nao tem lance legal para casa nao atacada por
    quem moveu (peao bloqueado entra; menor/dama/torre encurralados
    tambem, mas a relevancia aqui e o corte da defesa, nao o
    encurralamento da Beta 153, que exclui peao), a peca interposta
    esta defendida por quem recaptura de verdade e a deslizante
    defensora vale pelo menos a interposta (capturar a interposta
    perde a deslizante na recaptura, sem lucro), e o atacante do
    alvo nao e a propria interposta nem o rei. Defensor cravado
    so conta defendendo na linha da cravada e atacante cravado so
    captura na linha da cravada, como nas outras ameacas; rei como
    peca movida (roque) fica fora. Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``): defesa
    nova do alvo, captura de quem ataca, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca paravel
    nao infla. Limites documentados: alvo com fuga segura, alvo
    ainda defendido por terceiro (mesmo com ganho SEE-lite),
    interposta sem defesa ou mais valiosa que a deslizante e
    atacante sendo a propria interposta seguem sem preco. Custo:
    so deslizantes adversarias alinhadas com o destino sao
    varridas, e a fuga do alvo so e gerada com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False
    # Interposta sem defesa cai para a deslizante, que volta a
    # defender o alvo da casa dela: sem ganho para precificar.
    if not _recapture_possible(board, mover, move.to_square):
        return False
    moved_value = _HEURISTIC_CP[moved.piece_type]
    file_to = chess.square_file(move.to_square)
    rank_to = chess.square_rank(move.to_square)
    for slider_type in (chess.QUEEN, chess.ROOK, chess.BISHOP):
        if _HEURISTIC_CP[slider_type] < moved_value:
            # Deslizante mais barata que a interposta captura e
            # mesmo recapturada sai no lucro: fora do subconjunto.
            continue
        for slider_square in board.pieces(slider_type, opponent):
            step_file = ((file_to > chess.square_file(slider_square))
                         - (file_to < chess.square_file(slider_square)))
            step_rank = ((rank_to > chess.square_rank(slider_square))
                         - (rank_to < chess.square_rank(slider_square)))
            straight = step_file == 0 or step_rank == 0
            diagonal = (abs(file_to - chess.square_file(slider_square))
                        == abs(rank_to
                               - chess.square_rank(slider_square)))
            if ((slider_type == chess.ROOK and not straight)
                    or (slider_type == chess.BISHOP and not diagonal)
                    or (slider_type == chess.QUEEN
                        and not (straight or diagonal))):
                continue
            # Entre a deslizante e a interposta nao pode haver peca:
            # com peca no meio a defesa ja estava cortada antes.
            blocked = any(
                board.piece_at(square) is not None
                for square in chess.SquareSet(
                    chess.between(slider_square, move.to_square)))
            if blocked:
                continue
            # Atras da interposta, na mesma direcao, a primeira peca
            # e o alvo defendido; casa vazia ate a borda, peca
            # propria ou rei adversario encerram a linha sem alvo.
            target_square = None
            target = None
            file_next, rank_next = file_to, rank_to
            while True:
                file_next += step_file
                rank_next += step_rank
                if not (0 <= file_next < 8 and 0 <= rank_next < 8):
                    break
                square = chess.square(file_next, rank_next)
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if (piece.color == opponent
                        and piece.piece_type != chess.KING):
                    target_square, target = square, piece
                break
            if target is None:
                continue
            # Deslizante cravada fora da linha da cravada nao
            # defendia o alvo de verdade: o corte nao criou nada.
            if (board.is_pinned(opponent, slider_square)
                    and target_square not in board.pin(
                        opponent, slider_square)):
                continue
            # Alvo ainda defendido por terceiro: a interferencia
            # nao o deixou capturavel sem recaptura.
            if _recapture_possible(board, opponent, target_square):
                continue
            # Atacante de verdade do alvo: outra peca, sem o rei,
            # capturando na linha da cravada se estiver cravado.
            if not any(
                    attacker_square != move.to_square
                    and board.piece_at(attacker_square).piece_type
                    != chess.KING
                    and (not board.is_pinned(mover, attacker_square)
                         or target_square in board.pin(
                             mover, attacker_square))
                    for attacker_square in board.attackers(
                        mover, target_square)):
                continue
            # Alvo com fuga para casa nao atacada so sai da linha
            # e nada se ganha: interferencia sem ganho nao dispara.
            if any(not board.attackers(mover, escape.to_square)
                   for escape in board.generate_legal_moves(
                       from_mask=chess.BB_SQUARES[target_square])):
                continue
            return True
    return False


def _quiet_defender_removal_threat(board, mover_is_white,
                                   move, was_capture=None) -> bool:
    """Beta 160: o lance candidato removeu o defensor unico?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Na remocao do defensor a peca movida captura a unica peca que
    defendia um alvo adversario atacado por outra peca de quem
    moveu: se o adversario recaptura a peca movida, o alvo cai no
    lance seguinte; se ele salva o alvo, a peca capturada fica
    perdida. Antes, bispo que capturava o cavalo defensor unico da
    torre atacada pelo cavalo valia so a troca perdida no SEE-lite
    (a recaptura do bispo), embora salvar a torre perdesse o
    cavalo e recapturar perdesse a torre — limite documentado da
    Beta 153. A estrutura e conferida na posicao anterior ao
    candidato (copia com ``pop`` do lance do topo da pilha, que
    precisa ser o candidato): o capturado defendia de verdade o
    alvo (defensor cravado fora da linha da cravada nao defende),
    era o unico defensor efetivo, o alvo ja era atacado por outra
    peca de quem moveu e, depois do lance, o alvo ficou sem
    defesa efetiva e a peca movida esta atacada por recapturador
    de verdade (sem o rei — rei recapturando casa defendida e
    ilegal e a estrutura
    viraria falso positivo comum; limite documentado). Atacante
    do alvo cravado so captura na linha da cravada, como nas
    outras ameacas; rei como peca movida (roque) fica fora e
    captura en passant entra, com o peao capturado na casa dele.
    Quem decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): defesa nova do alvo, captura de
    quem o ataca, contra-xeque e contra-captura entram na pior
    resposta, entao ameaca paravel nao infla. Limites
    documentados: alvo ainda defendido por terceiro, peca movida
    sem recaptura possivel (a captura ja vale o material no
    SEE-lite), atacante sendo a propria peca movida e tabuleiro
    sem o candidato no topo da pilha seguem sem preco. Custo: a
    cadeia informa ``was_capture`` e lance quieto nem varre
    recapturadores; so captura paga a copia da posicao anterior
    e a varredura dos alvos adversarios.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False
    if was_capture is False:
        # Lance quieto nao remove defensor nenhum.
        return False
    # Sem recaptura possivel a captura ja vale o material cheio
    # no SEE-lite e nao ha dilema para precificar. Rei como unico
    # recapturador fica fora (ver docstring).
    if not any(
            board.piece_at(square).piece_type != chess.KING
            and (not board.is_pinned(opponent, square)
                 or move.to_square in board.pin(opponent, square))
            for square in board.attackers(opponent, move.to_square)):
        return False
    # Posicao anterior ao candidato: so existe se ele e o lance
    # do topo da pilha; sem isso nao da para saber quem foi
    # capturado nem quem ele defendia.
    if not board.move_stack or board.peek() != move:
        return False
    before = board.copy()
    before.pop()
    captured_square = move.to_square
    captured = before.piece_at(captured_square)
    if captured is None and before.is_en_passant(move):
        # En passant: o peao capturado esta na coluna do destino
        # e na fileira da origem, nao na casa de destino.
        captured_square = chess.square(
            chess.square_file(move.to_square),
            chess.square_rank(move.from_square))
        captured = before.piece_at(captured_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING):
        # Lance quieto nao remove defensor nenhum; capturar o rei
        # e dado podre, nao ameaca.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for target_square in board.pieces(piece_type, opponent):
            if target_square == captured_square:
                continue
            # O capturado era o unico defensor efetivo do alvo e
            # o alvo ficou sem defesa depois da remocao.
            defenders_before = [
                square for square in before.attackers(
                    opponent, target_square)
                if effective(before, opponent, square,
                             target_square)]
            if defenders_before != [captured_square]:
                continue
            if _recapture_possible(board, opponent, target_square):
                continue
            # Outra peca de quem moveu ja atacava o alvo antes da
            # remocao (atacante cravado fora da linha nao conta):
            # e ela quem captura o alvo se o adversario recapturar
            # a peca movida em vez de salvar o alvo.
            if not any(
                    attacker_square != move.from_square
                    and before.piece_at(attacker_square).piece_type
                    != chess.KING
                    and effective(before, mover, attacker_square,
                                  target_square)
                    for attacker_square in before.attackers(
                        mover, target_square)):
                continue
            # O atacante continua atacando depois do lance (a peca
            # movida pode ter bloqueado a linha dele ao pousar).
            if any(attacker_square != move.to_square
                   and board.piece_at(attacker_square).piece_type
                   != chess.KING
                   and effective(board, mover, attacker_square,
                                 target_square)
                   for attacker_square in board.attackers(
                       mover, target_square)):
                return True
    return False


def _quiet_defender_attack_threat(board, mover_is_white, move) -> bool:
    """Beta 161: o lance candidato atacou o defensor unico (desvio)?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    No desvio a peca movida passa a atacar a unica peca (de menor
    para cima) que defende um alvo adversario ja atacado por outra
    peca de quem moveu: ficar perde o defensor por troca no minimo
    igual (captura-lo com a peca movida nao perde material no
    SEE-lite) e sair com ele abandona o alvo. Antes, cavalo que
    atacava o bispo defensor unico do peao atacado pelo outro
    cavalo valia o material parado e empatava com lance quieto,
    embora salvar o bispo perdesse o peao e ficar perdesse o bispo
    pelo cavalo: o garfo (Beta 149) exige dois alvos de menor para
    cima com ganho de um peao e aqui o ganho sobre o defensor e
    pequeno e o alvo e peao; o ataque duplo (Beta 156) exige a
    propria peca movida atacando os dois alvos com ganho; o
    defensor sobrecarregado (Beta 158) e a isca atacada pelo
    defensor, e a remocao (Beta 160) captura o defensor em vez de
    ataca-lo. So dispara o subconjunto seguro: capturar o alvo
    com o defensor ainda no lugar nao ganha um peao (senao o ganho
    ja existia sem desvio), a peca movida nao esta pendurada sem
    defesa e o ataque ao defensor nasceu neste lance (ataque que
    ja existia da casa de origem nao e ameaca nova do candidato).
    Defensor, atacante do alvo e peca movida cravados so contam
    capturando na linha da cravada, como nas outras ameacas; rei
    como peca movida (roque), defensor ou atacante do alvo fica
    fora. Quem decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): defensor que foge ainda defendendo
    o alvo, defesa nova do alvo, captura de quem ataca,
    contra-xeque e contra-captura entram na pior resposta, entao
    ameaca paravel nao infla. Limites documentados: defensor peao,
    alvo atacado so pela peca movida, peca movida pendurada sem
    defesa e ataque ao defensor preexistente seguem sem preco.
    Custo: so os ataques da peca movida e as casas que o defensor
    ataca sao varridos; a copia da posicao anterior so e paga com
    a estrutura completa, para conferir a relevancia.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o desvio
    # nao consome tempo nenhum: fora do subconjunto seguro.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    moved_value = _HEURISTIC_CP[moved.piece_type]
    before = None
    for defender_square in board.attacks(move.to_square):
        defender = board.piece_at(defender_square)
        if (defender is None or defender.color != opponent
                or defender.piece_type in (chess.KING, chess.PAWN)
                or not effective(board, mover, move.to_square,
                                 defender_square)):
            continue
        # Ficar precisa custar o defensor por troca no minimo
        # igual; defensor que a peca movida nao captura sem perda
        # simplesmente fica defendendo o alvo.
        gain_defender = _HEURISTIC_CP[defender.piece_type]
        if _recapture_possible(board, opponent, defender_square):
            gain_defender -= moved_value
        if gain_defender < 0:
            continue
        # Alvos possiveis sao as pecas que o defensor ataca: fora
        # dessas casas ele nao defende nada.
        for target_square in board.attacks(defender_square):
            if target_square == move.to_square:
                continue
            target = board.piece_at(target_square)
            if (target is None or target.color != opponent
                    or target.piece_type == chess.KING):
                continue
            # O defensor atacado e o unico defensor efetivo do
            # alvo: com segundo defensor, sair com ele nao
            # abandona nada.
            defenders = [
                square for square in board.attackers(
                    opponent, target_square)
                if effective(board, opponent, square,
                             target_square)]
            if defenders != [defender_square]:
                continue
            # Outra peca de quem moveu ja ataca o alvo (rei fora,
            # cravado so na linha da cravada): e ela quem captura
            # o alvo se o defensor sair. Capturar o alvo com o
            # defensor no lugar ainda nao ganha um peao, senao o
            # ganho ja existia sem o desvio.
            cheapest = None
            for attacker_square in board.attackers(
                    mover, target_square):
                if attacker_square == move.to_square:
                    continue
                attacker = board.piece_at(attacker_square)
                if (attacker.piece_type == chess.KING
                        or not effective(board, mover,
                                         attacker_square,
                                         target_square)):
                    continue
                value = _HEURISTIC_CP[attacker.piece_type]
                if cheapest is None or value < cheapest:
                    cheapest = value
            if cheapest is None:
                continue
            if _HEURISTIC_CP[target.piece_type] - cheapest >= 100:
                continue
            # Relevancia: o ataque ao defensor nasceu neste lance.
            # A posicao anterior so existe com o candidato no topo
            # da pilha; sem ela, o ataque atual basta (como nas
            # ameacas que nao leem a pilha).
            if board.move_stack and board.peek() == move:
                if before is None:
                    before = board.copy()
                    before.pop()
                if (move.from_square in before.attackers(
                        mover, defender_square)
                        and effective(before, mover,
                                      move.from_square,
                                      defender_square)):
                    break
            return True
    return False


def _quiet_cross_defense_threat(board, mover_is_white, move) -> bool:
    """Beta 162: o lance candidato criou ataque duplo com defesa
    cruzada?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado do descoberto (Beta 155) e do ataque
    duplo (Beta 156): a peca movida ataca dois alvos, mas um deles
    so e defendido pelo outro, entao o SEE-lite descontava a
    defesa do segundo alvo e o ganho dele ficava abaixo de um
    peao, embora salvar o primeiro alvo abandonasse o segundo.
    Exemplo: cavalo que ataca o bispo e o peao que so o bispo
    defende valia o material parado, porque capturar o peao com o
    cavalo "perdia" a troca para o bispo — mas o bispo precisa
    fugir do cavalo e nenhuma fuga dele continua defendendo o
    peao. Aqui dispara esse caso: a peca movida ataca um alvo
    capturavel com ganho SEE-lite de pelo menos um peao e outro
    alvo cujo unico defensor efetivo e o primeiro alvo, com ganho
    SEE-lite abaixo de um peao (acima disso ja era garfo da
    Beta 149 ou ataque duplo da Beta 156, precificados antes na
    cadeia). Cravados so contam capturando/defendendo na linha da
    cravada, como nas outras ameacas; rei como peca movida
    (roque) ou alvo fica fora, e peca movida pendurada sem defesa
    tambem (cai na resposta e a ameaca nao consome tempo). O
    ataque precisa ser novo: se a peca ja atacava os dois alvos
    da casa de origem, a ameaca ja existia e nao e merito do
    candidato. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): defensor que foge ainda
    defendendo o outro alvo, segundo defensor, defesa nova,
    captura de quem ataca, contra-xeque e contra-captura entram
    na pior resposta, entao ameaca paravel nao infla. Custo: so
    os ataques da peca movida e os defensores dos alvos dela sao
    varridos; a copia da posicao anterior so e paga com a
    estrutura completa, para conferir a relevancia.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e a ameaca
    # nao consome tempo nenhum: fora do subconjunto seguro.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    # Alvos da peca movida com o ganho SEE-lite de captura-la:
    # sem defesa vale o valor cheio; defendido vale o valor menos
    # a peca movida (defensor cravado nao recaptura).
    targets = []
    for square in board.attacks(move.to_square):
        piece = board.piece_at(square)
        if (piece is None or piece.color != opponent
                or piece.piece_type == chess.KING
                or not effective(board, mover, move.to_square,
                                 square)):
            continue
        gain = _HEURISTIC_CP[piece.piece_type]
        if _recapture_possible(board, opponent, square):
            gain -= _HEURISTIC_CP[moved.piece_type]
        targets.append((square, gain))
    before = None
    for defender_square, defender_gain in targets:
        if defender_gain < 100:
            continue
        for target_square, target_gain in targets:
            if target_square == defender_square or target_gain >= 100:
                continue
            # O outro alvo so e defendido pelo primeiro: com
            # segundo defensor, fugir com o primeiro nao abandona
            # nada; sem a defesa cruzada, o ganho abaixo de um
            # peao e so captura ruim, nao ameaca.
            defenders = [
                square for square in board.attackers(
                    opponent, target_square)
                if effective(board, opponent, square,
                             target_square)]
            if defenders != [defender_square]:
                continue
            # Relevancia: pelo menos um dos dois ataques nasceu
            # neste lance. A posicao anterior so existe com o
            # candidato no topo da pilha; sem ela, o ataque atual
            # basta (como nas ameacas que nao leem a pilha).
            if board.move_stack and board.peek() == move:
                if before is None:
                    before = board.copy()
                    before.pop()
                if (move.from_square in before.attackers(
                        mover, defender_square)
                        and effective(before, mover,
                                      move.from_square,
                                      defender_square)
                        and move.from_square in before.attackers(
                            mover, target_square)
                        and effective(before, mover,
                                      move.from_square,
                                      target_square)):
                    continue
            return True
    return False


def _quiet_clearance_threat(board, mover_is_white, move) -> bool:
    """Beta 163: o lance candidato fez desobstrucao dupla?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde
    a Beta 147). Na desobstrucao a peca movida sai da frente de
    uma deslizante propria e ela passa a atacar um alvo: sozinha,
    o adversario apenas tira o alvo da linha. O descoberto da
    Beta 155 exige que a propria peca movida ataque o segundo
    alvo e o ataque duplo da Beta 156 idem, entao cavalo que
    saia da diagonal do bispo descobrindo ataque a torre, com
    outro cavalo atacando peao indefeso, valia o material parado
    e parecia perda de um peao, embora salvar a torre perdesse o
    peao. Aqui dispara esse caso: a deslizante atras da origem
    passa a atacar alvo capturavel com ganho SEE-lite de pelo
    menos um peao (sem defesa vale o valor cheio; defendido vale
    o valor menos a deslizante — defensor cravado nao recaptura,
    via ``_recapture_possible``) e outra peca de quem moveu, que
    nao a movida, a deslizante nem o rei, ataca outro alvo tambem
    com ganho de pelo menos um peao, com pelo menos um dos dois
    alvos sendo peao (sem peao e o garfo da Beta 149, ja
    precificado no teto comum). A origem entre a deslizante e o
    alvo garante que o ataque dela nasceu neste lance; a segunda
    perna pode ja existir, como o alvo do desvio da Beta 161.
    Deslizante ou segundo atacante cravado no rei so conta
    capturando na linha da cravada, como nas outras ameacas; rei
    como peca movida (roque) ou alvo fica fora, e peca movida
    pendurada sem defesa tambem (cai na resposta e a ameaca nao
    consome tempo). Quem decide o valor real e a precificacao
    por respostas (``_quiet_threat_value``): alvo que foge ainda
    defendendo o outro, defesa nova, bloqueio da linha,
    captura de quem ataca, contra-xeque e contra-captura entram
    na pior resposta, entao ameaca paravel nao infla. Limite
    documentado: desobstrucao pela casa do peao capturado en
    passant, sem passar pela origem, segue sem preco (a segunda
    perna defendida so pelo alvo da deslizante e a defesa
    cruzada da Beta 164). Custo: so
    deslizantes que ja atacam a origem sao examinadas, e a
    varredura da segunda perna so e paga com a primeira completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A propria peca movida atacando a origem nao e a
            # deslizante de tras: nada foi desobstruido por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela origem
        # que a peca movida desocupou, ate o primeiro alvo atras.
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive a
            # movida pousando na linha) ou rei adversario (xeque
            # descoberto, ja precificado) nao sao alvo silencioso.
            break
        if target is None:
            continue
        if not effective(mover, slider_square, target_square):
            continue
        gain = _HEURISTIC_CP[target.piece_type]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        # Peca movida pendurada sem defesa cai na resposta e a
        # ameaca nao consome tempo nenhum: fora do subconjunto
        # seguro. Conferido so com a primeira perna completa,
        # para nao pagar a varredura em candidato comum.
        if (any(effective(opponent, square, move.to_square)
                for square in board.attackers(opponent,
                                              move.to_square))
                and not _recapture_possible(board, mover,
                                            move.to_square)):
            return False
        # Segunda perna: outra peca ataca outro alvo com ganho, e
        # pelo menos um dos alvos e peao (sem peao e o garfo da
        # Beta 149, ja precificado no teto comum).
        for piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP,
                           chess.ROOK, chess.QUEEN):
            if target.piece_type != chess.PAWN and (
                    piece_type != chess.PAWN):
                continue
            for second_square in board.pieces(piece_type, opponent):
                if second_square == target_square:
                    continue
                defended = _recapture_possible(
                    board, opponent, second_square)
                for attacker_square in board.attackers(
                        mover, second_square):
                    if attacker_square in (move.to_square,
                                           slider_square):
                        continue
                    attacker = board.piece_at(attacker_square)
                    if attacker.piece_type == chess.KING:
                        continue
                    if not effective(mover, attacker_square,
                                     second_square):
                        continue
                    second_gain = _HEURISTIC_CP[piece_type]
                    if defended:
                        second_gain -= _HEURISTIC_CP[
                            attacker.piece_type]
                    if second_gain >= 100:
                        return True
    return False


def _quiet_clearance_cross_defense_threat(board, mover_is_white,
                                          move) -> bool:
    """Beta 164: o lance fez desobstrucao com defesa cruzada?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde
    a Beta 147). Era o limite documentado da desobstrucao da
    Beta 163 (e do descoberto da Beta 155): a peca movida sai da
    frente de uma deslizante propria e ela passa a atacar um
    alvo capturavel com ganho SEE-lite de pelo menos um peao,
    mas o segundo alvo so e defendido pelo primeiro, entao o
    ganho dele ficava abaixo de um peao e a desobstrucao valia o
    material parado — embora salvar o primeiro alvo abandonasse
    o segundo. Exemplo: cavalo que saia da diagonal do bispo
    descobrindo ataque a torre, com outro cavalo atacando o peao
    bloqueado que so a torre defendia, parecia lance neutro,
    embora a torre fugindo perdesse o peao e ficar perdesse a
    torre. Aqui dispara esse caso: o segundo alvo e atacado por
    peca de quem moveu que nao a deslizante nem o rei (a propria
    peca movida conta, fechando tambem a defesa cruzada do
    descoberto), o unico defensor efetivo dele e o alvo da
    deslizante e o ganho SEE-lite sobre ele e menor que um peao
    (acima disso ja era a desobstrucao da Beta 163, precificada
    antes na cadeia). A origem entre a deslizante e o alvo dela
    garante que esse ataque nasceu neste lance; o ataque ao
    segundo alvo pode ja existir, como na Beta 163. Deslizante
    ou atacante do segundo alvo cravado no rei so conta
    capturando na linha da cravada, e defensor cravado fora da
    linha nao e o defensor unico efetivo, como nas outras
    ameacas; rei como peca movida (roque) ou alvo fica fora, e
    peca movida pendurada sem defesa tambem (cai na resposta e a
    ameaca nao consome tempo). Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``): alvo
    da deslizante que foge ainda defendendo o segundo, segundo
    alvo que foge, defesa nova, bloqueio da linha, captura de
    quem ataca, contra-xeque e contra-captura entram na pior
    resposta, entao ameaca paravel nao infla. Limite
    documentado: desobstrucao pela casa do peao capturado en
    passant, sem passar pela origem, segue sem preco. Custo: so
    deslizantes que ja atacam a origem sao examinadas, e a
    varredura do segundo alvo so e paga com a primeira perna
    completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # A propria peca movida atacando a origem nao e a
            # deslizante de tras: nada foi desobstruido por ela.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela origem
        # que a peca movida desocupou, ate o primeiro alvo atras.
        step_file = ((origin_file > chess.square_file(slider_square))
                     - (origin_file < chess.square_file(slider_square)))
        step_rank = ((origin_rank > chess.square_rank(slider_square))
                     - (origin_rank < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive a
            # movida pousando na linha) ou rei adversario (xeque
            # descoberto, ja precificado) nao sao alvo silencioso.
            break
        if target is None:
            continue
        if not effective(mover, slider_square, target_square):
            continue
        gain = _HEURISTIC_CP[target.piece_type]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        # Peca movida pendurada sem defesa cai na resposta e a
        # ameaca nao consome tempo nenhum: fora do subconjunto
        # seguro. Conferido so com a primeira perna completa,
        # para nao pagar a varredura em candidato comum.
        if (any(effective(opponent, square, move.to_square)
                for square in board.attackers(opponent,
                                              move.to_square))
                and not _recapture_possible(board, mover,
                                            move.to_square)):
            return False
        # Segunda perna com defesa cruzada: outro alvo atacado
        # por quem moveu (menos a deslizante e o rei), cujo unico
        # defensor efetivo e o alvo da deslizante. Com segundo
        # defensor, fugir com o primeiro nao abandona nada; com
        # ganho de pelo menos um peao, ja era a Beta 163.
        for piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP,
                           chess.ROOK, chess.QUEEN):
            for second_square in board.pieces(piece_type, opponent):
                if second_square == target_square:
                    continue
                defenders = [
                    square for square in board.attackers(
                        opponent, second_square)
                    if effective(opponent, square, second_square)]
                if defenders != [target_square]:
                    continue
                for attacker_square in board.attackers(
                        mover, second_square):
                    if attacker_square == slider_square:
                        continue
                    attacker = board.piece_at(attacker_square)
                    if attacker.piece_type == chess.KING:
                        continue
                    if not effective(mover, attacker_square,
                                     second_square):
                        continue
                    # O defensor unico recaptura de verdade (ele
                    # e efetivo), entao o ganho de agora desconta
                    # o atacante; sem ele, capturar o segundo
                    # alvo vale o valor cheio na precificacao.
                    second_gain = (_HEURISTIC_CP[piece_type]
                                   - _HEURISTIC_CP[
                                       attacker.piece_type])
                    if second_gain < 100:
                        return True
    return False


def _quiet_promotion_overload_threat(board, mover_is_white,
                                     move, was_capture=None) -> bool:
    """Beta 165: o lance sobrecarregou o defensor da promocao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei). A peca movida capturou uma isca atacada
    so por esse controlador e sem defesa propria: recapturar a
    isca tira o controlador da casa de promocao e o peao vira
    dama; bloquear a casa, fugir ou passar mantem a captura da
    isca. Antes, bispo que capturava peao defendido so pela torre
    que controlava a casa de promocao valia a troca perdida no
    SEE-lite (a recaptura da torre) e nem entrava nos candidatos,
    embora recapturar perdesse para a dama nova e nao recapturar
    perdesse o peao. Nao e o defensor sobrecarregado da Beta 158
    (que exige outra peca de menor para cima atacada) nem a
    ameaca de promocao da Beta 152 (que exige o peao chegando a
    setima neste lance): aqui a segunda perna e a casa de
    promocao, nao uma peca. So dispara o subconjunto seguro:
    captura de verdade (isca quieta sem captura nao ganha nada
    quando o controlador bloqueia), isca sem defesa (defendida, o
    SEE-lite ja precifica a recaptura), isca que nao e o proprio
    peao da setima (recapturada, nao sobra quem promova) e
    promocao que paga a isca com folga de um peao (dama de isca
    nao paga). A promocao precisa ser legal se o adversario
    passasse a vez (peao cravado fora da coluna nao promove), e
    controlador ou segundo atacante cravado so conta capturando
    na linha da cravada, como nas outras ameacas; rei como peca
    movida (roque) ou controlador fica fora. Quem decide o valor
    real e a precificacao por respostas (``_quiet_threat_value``):
    controlador que recaptura ainda controlando a casa, captura
    do peao da setima, defesa nova da casa, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca paravel
    nao infla. Limites documentados: promocao so por captura
    (casa da frente ocupada), controlador rei e isca defendida
    seguem sem preco. Custo: a cadeia informa ``was_capture`` e
    lance quieto nem varre atacantes; a copia da promocao so e
    paga com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido ou xeque ja precificado:
        # sem ameaca silenciosa para afirmar.
        return False
    if was_capture is None:
        # Sem a cadeia informar, a captura so e provavel com o
        # candidato no topo da pilha (como na remocao da Beta 160);
        # sem pilha, nao da para afirmar que a isca capturou algo.
        if not board.move_stack or board.peek() != move:
            return False
        before = board.copy()
        before.pop()
        was_capture = (before.piece_at(move.to_square) is not None
                       or before.is_en_passant(move))
    if not was_capture:
        # Isca quieta: o controlador bloqueia a promocao e nada
        # foi ganho, entao nao ha dilema para precificar.
        return False
    # Promover paga a isca com folga de um peao: dama (900) de
    # isca capturando peao nao se paga nem promovendo.
    if (_HEURISTIC_CP[chess.QUEEN] - _HEURISTIC_CP[chess.PAWN]
            - _HEURISTIC_CP[moved.piece_type] < 100):
        return False
    # Isca defendida ja vale a captura no SEE-lite (a recaptura
    # perde o controlador): sem ganho novo para precificar.
    if _recapture_possible(board, mover, move.to_square):
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Controlador unico da isca: com segundo recapturador, ele
    # recaptura sem liberar a casa de promocao e nao ha
    # sobrecarga. Rei controlador fica fora (ver docstring).
    attackers = [square for square in board.attackers(
        opponent, move.to_square)
        if effective(opponent, square, move.to_square)]
    if len(attackers) != 1:
        return False
    controller_square = attackers[0]
    if board.piece_at(controller_square).piece_type == chess.KING:
        return False
    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if (chess.square_rank(pawn_square) != seventh
                or pawn_square == move.to_square):
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco (limite documentado).
            continue
        # O mesmo controlador e o unico defensor efetivo da casa
        # de promocao: com segundo controlador, recapturar a isca
        # nao libera a promocao.
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(opponent, square, promotion_square)]
        if controllers != [controller_square]:
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e a isca so cai.
        # Copia sem historico, en passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_en_passant_clearance_threat(board, mover_is_white,
                                       move,
                                       was_en_passant=None) -> bool:
    """Beta 166: a captura en passant desobstruiu uma deslizante?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque descoberto ja e precificado por respostas desde
    a Beta 147). Era o limite documentado da desobstrucao da
    Beta 163 e da desobstrucao com defesa cruzada da Beta 164:
    nelas a peca movida sai da frente da deslizante pela casa de
    origem, mas na captura en passant quem bloqueava a linha era
    o peao capturado, que sai do tabuleiro sem passar pela
    origem nem pelo destino do peao que captura. Exemplo: peao
    e5xd6 en passant tira o peao d5 da diagonal do bispo a2, que
    passa a atacar a torre e6, com outro cavalo atacando o peao
    c6 — o lance valia so o peao capturado no SEE-lite, embora
    salvar a torre perdesse o peao c6 e recapturar o peao d6
    perdesse a torre para o cavalo que o defendia. Aqui dispara
    esse caso: uma deslizante propria alinhada com a casa do
    peao capturado passa a atacar, atras dela, alvo capturavel
    com ganho SEE-lite de pelo menos um peao (sem defesa vale o
    valor cheio; defendido vale o valor menos a deslizante —
    defensor cravado nao recaptura, via ``_recapture_possible``)
    e outra peca de quem moveu, que nao a deslizante nem o rei
    (a propria peca movida conta, porque o descoberto da
    Beta 155 tambem so enxerga a linha da origem), ataca um
    segundo alvo tambem com ganho de pelo menos um peao e pelo
    menos um dos alvos sendo peao (sem peao e o garfo da
    Beta 149, ja precificado no teto comum) — ou o segundo alvo
    so e defendido pelo alvo da deslizante e o ganho sobre ele
    e menor que um peao, a defesa cruzada da Beta 164 pela casa
    do peao capturado. A casa do peao capturado entre a
    deslizante e o alvo dela garante que esse ataque nasceu
    neste lance; o ataque ao segundo alvo pode ja existir, como
    na Beta 163. Deslizante ou atacante do segundo alvo cravado
    no rei so conta capturando na linha da cravada, e defensor
    cravado fora da linha nao e o defensor unico efetivo, como
    nas outras ameacas; rei como alvo fica fora e peao movido
    pendurado sem defesa tambem (cai na resposta e a ameaca nao
    consome tempo). Quem decide o valor real e a precificacao
    por respostas (``_quiet_threat_value``): alvo da deslizante
    que foge ainda defendendo o segundo, segundo alvo que foge,
    defesa nova, bloqueio da linha, captura de quem ataca,
    contra-xeque e contra-captura entram na pior resposta, entao
    ameaca paravel nao infla. Custo: a cadeia informa
    ``was_en_passant`` e lance que nao e en passant nem varre
    deslizantes; so a captura en passant paga a varredura, rara
    por natureza.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), promocao (en passant nunca promove)
        # ou xeque ja precificado: sem ameaca silenciosa para
        # afirmar. Rei movido (roque) cai no tipo da peca.
        return False
    # Geometria da captura en passant: peao na quinta fileira
    # capturando na diagonal para a sexta; o peao capturado
    # estava na coluna do destino e na fileira da origem, casa
    # vazia depois do lance.
    from_rank = 4 if mover_is_white else 3
    step_rank = 1 if mover_is_white else -1
    if (chess.square_rank(move.from_square) != from_rank
            or chess.square_rank(move.to_square)
            != from_rank + step_rank
            or abs(chess.square_file(move.to_square)
                   - chess.square_file(move.from_square)) != 1):
        return False
    captured_square = chess.square(
        chess.square_file(move.to_square),
        chess.square_rank(move.from_square))
    if board.piece_at(captured_square) is not None:
        return False
    if was_en_passant is False:
        # Captura comum na diagonal nao tira peao nenhum da linha
        # da deslizante: a desobstrucao pela origem ja e a
        # Beta 163/164, precificada antes na cadeia.
        return False
    if was_en_passant is None:
        # Sem a cadeia informar, so o candidato no topo da pilha
        # prova a captura: era en passant legal e havia peao
        # adversario na casa capturada (en passant cravado nem e
        # legal). Com a cadeia informando, o candidato ja veio
        # dos lances legais e a copia e dispensada, como na
        # sobrecarga da Beta 165.
        if not board.move_stack or board.peek() != move:
            return False
        before = board.copy()
        before.pop()
        captured = before.piece_at(captured_square)
        if (not before.is_en_passant(move)
                or move not in before.legal_moves
                or captured is None
                or captured.color != opponent
                or captured.piece_type != chess.PAWN):
            return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    captured_file = chess.square_file(captured_square)
    captured_rank = chess.square_rank(captured_square)
    for slider_square in board.attackers(mover, captured_square):
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        # Direcao da linha: da deslizante, passando pela casa que
        # o peao capturado desocupou, ate o primeiro alvo atras.
        step_file = ((captured_file
                      > chess.square_file(slider_square))
                     - (captured_file
                        < chess.square_file(slider_square)))
        step_rank = ((captured_rank
                      > chess.square_rank(slider_square))
                     - (captured_rank
                        < chess.square_rank(slider_square)))
        file_to, rank_to = captured_file, captured_rank
        target_square = None
        target = None
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if piece.color == opponent and (
                    piece.piece_type != chess.KING):
                target_square, target = square, piece
            # Primeira peca da linha encerra: propria (inclusive o
            # peao movido pousando na linha) ou rei adversario
            # (xeque descoberto, ja precificado) nao sao alvo
            # silencioso.
            break
        if target is None:
            continue
        if not effective(mover, slider_square, target_square):
            continue
        gain = _HEURISTIC_CP[target.piece_type]
        if _recapture_possible(board, opponent, target_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        # Peao movido pendurado sem defesa cai na resposta e a
        # ameaca nao consome tempo nenhum: fora do subconjunto
        # seguro. Conferido so com a primeira perna completa,
        # para nao pagar a varredura em candidato comum.
        if (any(effective(opponent, square, move.to_square)
                for square in board.attackers(opponent,
                                              move.to_square))
                and not _recapture_possible(board, mover,
                                            move.to_square)):
            return False
        # Segunda perna: outro alvo atacado por quem moveu (menos
        # a deslizante e o rei; o peao movido conta). Com ganho
        # de pelo menos um peao e pelo menos um alvo peao e a
        # desobstrucao da Beta 163 pela casa capturada; com ganho
        # menor e o alvo da deslizante como unico defensor
        # efetivo e a defesa cruzada da Beta 164 idem.
        for piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP,
                           chess.ROOK, chess.QUEEN):
            for second_square in board.pieces(piece_type, opponent):
                if second_square == target_square:
                    continue
                defended = _recapture_possible(
                    board, opponent, second_square)
                for attacker_square in board.attackers(
                        mover, second_square):
                    if attacker_square == slider_square:
                        continue
                    attacker = board.piece_at(attacker_square)
                    if attacker.piece_type == chess.KING:
                        continue
                    if not effective(mover, attacker_square,
                                     second_square):
                        continue
                    second_gain = _HEURISTIC_CP[piece_type]
                    if defended:
                        second_gain -= _HEURISTIC_CP[
                            attacker.piece_type]
                    if second_gain >= 100:
                        if (target.piece_type == chess.PAWN
                                or piece_type == chess.PAWN):
                            return True
                        continue
                    defenders = [
                        square for square in board.attackers(
                            opponent, second_square)
                        if effective(opponent, square,
                                     second_square)]
                    if defenders == [target_square]:
                        return True
    return False


def _quiet_promotion_controller_attack_threat(board, mover_is_white,
                                              move) -> bool:
    """Beta 167: a peca movida atacou o controlador da promocao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei), e a peca movida ataca ao mesmo tempo
    esse controlador e a casa de promocao, capturando o
    controlador com ganho SEE-lite de pelo menos um peao: ficar
    perde o controlador, bloquear a casa de promocao perde o
    controlador para a peca movida que a defende e fugir com ele
    libera a promocao (controlador cavalo nem tem casa de fuga
    que siga controlando a promocao, fora o bloqueio). Antes,
    torre que atacava o cavalo unico controlador da casa de
    promocao defendendo a casa valia o material parado e
    empatava com lance quieto, embora toda resposta perdesse o
    cavalo ou promovesse o peao. Nao e a
    sobrecarga da Beta 165 (que exige captura de isca defendida
    so pelo controlador: isca quieta sem captura era o limite
    documentado dela, porque o controlador bloqueava a casa sem
    custo — aqui bloquear custa o controlador, defendido pela
    peca movida), nem a ameaca de promocao da Beta 152 (que
    exige o peao chegando a setima neste lance; peao ja na
    setima com lance de apoio era o limite documentado dela),
    nem o ataque ao defensor da Beta 161 (a segunda perna aqui
    e a casa de promocao vazia, nao uma peca defendida). So
    dispara o subconjunto seguro: controlador unico efetivo
    (segundo controlador mantem a casa quando o primeiro cai),
    captura do controlador com ganho de pelo menos um peao
    (controlador defendido demais simplesmente fica), peca
    movida nao pendurada sem defesa (cai na resposta e o dilema
    some) e promocao legal se o adversario passasse a vez (peao
    cravado fora da coluna nao promove). Peca movida, controlador
    e segundo controlador cravados so contam capturando na linha
    da cravada, como nas outras ameacas; rei ou peao como peca
    movida (roque e a promocao da Beta 152) e rei controlador
    ficam fora. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): captura da peca movida
    defendida, captura do peao da setima, defesa nova do
    controlador ou da casa, controlador que foge ainda
    controlando a casa, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Limites
    documentados: controlador rei, peca movida peao e ganho de
    captura menor que um peao seguem sem preco. Custo: sem peao
    na setima o teste de bitboard encerra na hora; a copia da
    promocao so e paga com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei/peao movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como no ataque ao defensor da Beta 161.
    if (any(effective(opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como na sobrecarga da Beta 165.
            continue
        # A peca movida defende a casa de promocao: bloquear a
        # casa com o controlador perde o controlador para ela.
        if (promotion_square not in board.attacks(move.to_square)
                or not effective(mover, move.to_square,
                                 promotion_square)):
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao. Rei controlador fica fora (ver
        # docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # A peca movida ataca o controlador e captura-lo ganha
        # pelo menos um peao no SEE-lite: controlador defendido
        # demais simplesmente fica controlando a casa.
        if (controller_square not in board.attacks(move.to_square)
                or not effective(mover, move.to_square,
                                 controller_square)):
            continue
        gain = _HEURISTIC_CP[controller.piece_type]
        if _recapture_possible(board, opponent, controller_square):
            gain -= _HEURISTIC_CP[moved.piece_type]
        if gain < 100:
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_controller_removal_threat(board, mover_is_white,
                                               move,
                                               was_capture=None) -> bool:
    """Beta 168: o lance capturou o controlador da promocao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia, e a peca movida capturou a unica peca
    adversaria efetiva (sem o rei) que controlava essa casa,
    sem que outra peca adversaria passe a controla-la depois da
    captura (deslizante atras do controlador nao libera nada):
    recapturar a peca movida sem passar a controlar a casa,
    bloquear, defender a casa de novo ou capturar o peao sao as
    unicas saidas, e quem decide o valor e a precificacao por
    respostas. Antes, torre que capturava o cavalo unico
    controlador da casa de promocao, recapturada por peao que
    nao controla a casa, valia a troca perdida no SEE-lite e
    ficava fora dos candidatos, embora a recaptura liberasse a
    promocao. Nao e a sobrecarga da Beta 165 (a isca la e outra
    peca defendida so pelo controlador; aqui a capturada e o
    proprio controlador), nem o ataque ao controlador da
    Beta 167 (la a peca movida ataca sem capturar e defende a
    casa; aqui ela captura e nao precisa defender a casa), nem
    a remocao do defensor da Beta 160 (a segunda perna aqui e a
    casa de promocao vazia, nao uma peca defendida), nem a
    ameaca de promocao da Beta 152 (o peao ja estava na setima).
    So dispara o subconjunto seguro: captura de verdade provada
    pela pilha (sem o candidato no topo nao da para saber quem
    foi capturado), controlador unico efetivo antes e nenhum
    controlador efetivo depois, promocao legal se o adversario
    passasse a vez (peao cravado fora da coluna nao promove) e
    ganho potencial de pelo menos um peao somando capturada e
    promocao e descontando a peca movida se ela puder ser
    recapturada. Controlador ou segundo controlador cravado so
    conta capturando na linha da cravada, como nas outras
    ameacas; rei ou peao como peca movida (roque, en passant e
    a promocao da Beta 152) e rei capturado ficam fora. Quem
    decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): recaptura que pousa controlando a
    casa, bloqueio defendido, defesa nova da casa, captura do
    peao da setima, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Limites
    documentados: promocao so por captura (casa da frente
    ocupada), peca movida rei/peao e controlador rei seguem
    sem preco. Custo: sem peao na setima o teste de bitboard
    encerra na hora; a copia da posicao anterior so e paga em
    captura com peao na setima, e a da promocao so com a
    estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei/peao movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    if was_capture is False:
        # Lance quieto nao remove controlador nenhum: atacar o
        # controlador sem capturar e a Beta 167, precificada
        # antes na cadeia.
        return False
    # Sem peao na setima nao ha casa de promocao para liberar:
    # o bitboard encerra o caso comum sem copiar posicao nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False
    if not board.move_stack or board.peek() != move:
        # Sem o candidato no topo da pilha nao da para provar
        # quem foi capturado nem que ele controlava a casa: a
        # cadeia sempre empilha o candidato antes de perguntar.
        return False
    # Posicao anterior reconstruida uma unica vez: e nela que a
    # capturada precisa ser a unica controladora efetiva da casa.
    before = board.copy()
    before.pop()
    captured = before.piece_at(move.to_square)
    origin = before.piece_at(move.from_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING
            or origin is None or origin.color != mover
            or origin.piece_type != moved.piece_type):
        # Captura en passant (destino vazio antes), captura de
        # peca propria ou lance que nao corresponde a pilha:
        # fora do subconjunto seguro.
        return False
    # Ganho potencial: capturada mais promocao, descontando a
    # peca movida se o adversario puder recaptura-la. Abaixo de
    # um peao nem a promocao paga a remocao e o gatilho so
    # gastaria o teto proprio.
    potential = (_HEURISTIC_CP[captured.piece_type]
                 + _HEURISTIC_CP[chess.QUEEN]
                 - _HEURISTIC_CP[chess.PAWN])
    if _recapture_possible(board, opponent, move.to_square):
        potential -= _HEURISTIC_CP[moved.piece_type]
    if potential < 100:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148), conferido na posicao de cada lado do lance.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada (inclusive pela propria peca
            # movida capturando nela): promocao so por captura
            # segue sem preco, como nas Betas 165 e 167.
            continue
        # Antes: a capturada era a unica controladora efetiva da
        # casa. Com segundo controlador, captura-la nao libera
        # a promocao.
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if controllers_before != [move.to_square]:
            continue
        # Depois: ninguem do adversario controla a casa. Se a
        # captura desobstruiu uma deslizante atras do
        # controlador, a casa segue controlada e nada liberou.
        if any(effective(board, opponent, square,
                         promotion_square)
               for square in board.attackers(opponent,
                                             promotion_square)):
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e remover o
        # controlador nao custa nada ao adversario. Copia sem
        # historico, en passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_interference_threat(board, mover_is_white,
                                         move) -> bool:
    """Beta 169: a peca movida cortou o controle da promocao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia, e a peca movida pousou entre a unica
    deslizante adversaria efetiva que controlava essa casa e a
    propria casa, cortando o controle sem que outra peca
    adversaria passe a controla-la: capturar a interposta perde
    a deslizante na recaptura (que pode ser a propria promocao
    capturando, como peao da setima recapturando na oitava),
    bloquear, defender a casa de novo ou capturar o peao sao as
    unicas saidas, e quem decide o valor e a precificacao por
    respostas. Antes, cavalo que se interpunha entre a torre e a
    casa de promocao, defendido pelo peao da setima, valia o
    material parado e empatava com lance quieto, embora toda
    resposta promovesse o peao ou perdesse a torre. Nao e a
    interferencia da Beta 159 (la atras da interposta ha uma
    peca defendida sem fuga; aqui atras ha a casa de promocao
    vazia, que a Beta 159 nao enxerga), nem a sobrecarga da
    Beta 165 (a isca la e capturada e defendida so pelo
    controlador), nem o ataque ao controlador da Beta 167 (a
    interposta nao precisa atacar o controlador nem defender a
    casa), nem a remocao do controlador da Beta 168 (o
    controlador segue vivo, so perdeu a linha), nem a ameaca de
    promocao da Beta 152 (o peao ja estava na setima). So
    dispara o subconjunto seguro: controlador unico efetivo
    antes e nenhum controlador efetivo depois (segundo
    controlador mantem a casa, inclusive descoberto pela origem
    vagada), interposta defendida por quem recaptura de verdade
    (sem defesa a deslizante captura e volta a controlar a casa
    da casa nova) e nao mais valiosa que a deslizante (capturar
    interposta mais valiosa sai no lucro mesmo recapturada), e
    promocao legal se o adversario passasse a vez (peao cravado
    fora da coluna nao promove). Controlador ou segundo
    controlador cravado so conta controlando na linha da
    cravada, como nas outras ameacas; rei ou peao como peca
    movida (roque, en passant e a promocao da Beta 152) ficam
    fora. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): captura da interposta
    por outra peca, bloqueio da casa, defesa nova da casa,
    captura do peao da setima, contra-xeque e contra-captura
    entram na pior resposta, entao ameaca paravel nao infla.
    Limites documentados: controlador que nao e deslizante
    (cavalo/rei nao tem linha para cortar), promocao so por
    captura (casa da frente ocupada), interposta sem defesa ou
    mais valiosa que a deslizante e peca movida rei/peao seguem
    sem preco. Custo: sem peao na setima o teste de bitboard
    encerra na hora; a copia da posicao anterior so e paga com
    a estrutura completa (casa livre depois e interposta na
    linha de uma deslizante adversaria), e a da promocao so no
    fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei/peao movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para liberar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False
    # Interposta sem defesa cai para a deslizante, que volta a
    # controlar a casa da casa nova: sem ganho para precificar,
    # como na interferencia da Beta 159.
    if not _recapture_possible(board, mover, move.to_square):
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148), conferido na posicao de cada lado do lance.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165, 167 e 168.
            continue
        # Depois: ninguem do adversario controla a casa. Segundo
        # controlador (inclusive descoberto pela origem vagada)
        # mantem a promocao recapturada e nada liberou.
        if any(effective(board, opponent, square,
                         promotion_square)
               for square in board.attackers(opponent,
                                             promotion_square)):
            continue
        # A interposta esta entre uma deslizante adversaria e a
        # casa, com a linha ate ela livre (a deslizante a ataca)
        # e sem valer menos que a interposta: deslizante mais
        # barata captura e mesmo recapturada sai no lucro.
        sliders = []
        for slider_type in (chess.QUEEN, chess.ROOK, chess.BISHOP):
            if (_HEURISTIC_CP[slider_type]
                    < _HEURISTIC_CP[moved.piece_type]):
                continue
            for slider_square in board.pieces(slider_type,
                                              opponent):
                if (move.to_square in chess.SquareSet(chess.between(
                        slider_square, promotion_square))
                        and move.to_square
                        in board.attacks(slider_square)):
                    sliders.append(slider_square)
        if not sliders:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a deslizante controlava a casa antes: a cadeia
            # sempre empilha o candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: e nela que
        # a deslizante precisa ser a unica controladora efetiva
        # da casa (com segundo controlador, cortar a linha dela
        # nao libera a promocao; se a casa ja estava livre, o
        # lance nao criou ameaca nenhuma).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type):
            # Lance que nao corresponde a pilha: fora do
            # subconjunto seguro.
            return False
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if (len(controllers_before) != 1
                or controllers_before[0] not in sliders):
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e cortar o controle
        # nao custa nada ao adversario. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_clearance_threat(board, mover_is_white,
                                      move) -> bool:
    """Beta 170: a peca movida desobstruiu a casa de promocao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima e a casa de promocao
    estava ocupada pela propria peca movida, que saiu dela sem
    que nenhuma peca adversaria efetiva passe a controla-la: o
    peao promove no lance seguinte, salvo o adversario bloquear
    ou passar a controlar a casa, capturar o peao da setima ou
    dar contra-xeque, e quem decide o valor e a precificacao por
    respostas. Antes, cavalo parado na casa de promocao que
    saia dela liberando a promocao valia o material parado e
    empatava com lance quieto, embora toda resposta promovesse
    o peao. Nao e a ameaca de promocao da Beta 152 (o peao ja
    estava na setima e quem se moveu foi a peca que bloqueava a
    casa), nem a desobstrucao da Beta 163 (la a origem vagada
    abre linha de deslizante para um alvo; aqui abre a casa de
    promocao vazia, que a Beta 163 nao enxerga), nem a
    interferencia da Beta 169 (la a peca movida pousa entre a
    deslizante controladora e a casa; aqui ela sai da casa e
    nao havia controlador, havia bloqueio proprio). So dispara
    o subconjunto seguro: nenhum controlador efetivo depois
    (controlador presente, inclusive o rei, recaptura a dama
    promovida sem defesa conferida aqui), ganho potencial de
    pelo menos um peao somando a promocao e descontando a peca
    movida se ela puder ser capturada, e promocao legal se o
    adversario passasse a vez (peao cravado fora da coluna nao
    promove). Controlador cravado so conta controlando na linha
    da cravada, como nas outras ameacas; rei ou peao como peca
    movida (roque, en passant e a promocao da Beta 152) ficam
    fora. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): bloqueio da casa,
    defesa nova da casa, captura do peao da setima, captura da
    peca movida, contra-xeque e contra-captura entram na pior
    resposta, entao ameaca paravel nao infla. Limites
    documentados: casa de promocao controlada depois da saida
    (mesmo defendida por quem moveu), rei desobstruindo a casa
    e peca movida capturavel valiosa demais seguem sem preco.
    Custo: sem peao na setima o teste de bitboard encerra na
    hora, e so lance cuja origem e a casa de promocao desse
    peao paga o resto; a copia da posicao anterior so e paga
    com a estrutura completa, e a da promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei/peao movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para
    # desobstruir: o bitboard encerra o caso comum sem varrer
    # peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not board.is_pinned(color, square)
                or target in board.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if move.from_square != promotion_square:
            # A peca movida nao saiu da casa de promocao deste
            # peao: se a casa ja estava livre, o lance nao criou
            # ameaca nenhuma (promocao ja era possivel antes).
            continue
        if board.piece_at(promotion_square) is not None:
            # Outra peca segue na casa (dado podre ou bloqueio
            # que nao era a peca movida): nada desobstruiu.
            continue
        # Depois: ninguem do adversario controla a casa. Com
        # controlador efetivo, a dama promovida e recapturada e
        # a desobstrucao sozinha nao libera ganho seguro.
        if any(effective(opponent, square, promotion_square)
               for square in board.attackers(opponent,
                                             promotion_square)):
            continue
        # Ganho potencial: a promocao, descontando a peca movida
        # se o adversario puder captura-la na casa nova. Abaixo
        # de um peao nem a promocao paga a saida e o gatilho so
        # gastaria o teto proprio.
        potential = (_HEURISTIC_CP[chess.QUEEN]
                     - _HEURISTIC_CP[chess.PAWN])
        if _recapture_possible(board, opponent, move.to_square):
            potential -= _HEURISTIC_CP[moved.piece_type]
        if potential < 100:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a peca movida era o bloqueio da casa: a cadeia
            # sempre empilha o candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: e nela
        # que a peca movida precisa estar na casa de promocao e
        # o peao ja precisa estar na setima.
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        pawn_before = before.piece_at(pawn_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN):
            # Lance que nao corresponde a pilha: fora do
            # subconjunto seguro.
            return False
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e desobstruir a
        # casa nao custa nada ao adversario. Copia sem
        # historico, en passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_cross_defense_threat(board, mover_is_white,
                                          move) -> bool:
    """Beta 171: ataque e defesa da promocao em pecas divididas?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei), e as duas pernas do dilema da Beta 167
    estao divididas: a peca movida ataca o controlador e outra
    peca defende a casa de promocao, ou a peca movida defende a
    casa e outra peca ataca o controlador, capturando-o com
    ganho SEE-lite de pelo menos um peao. Ficar perde o
    controlador, bloquear a casa perde quem bloqueia para quem
    a defende e fugir com o controlador libera a promocao.
    Antes, cavalo que passava a atacar o cavalo unico
    controlador da casa defendida pelo bispo valia o material
    parado e empatava com lance quieto, embora toda resposta
    perdesse o controlador ou promovesse o peao. Nao e o ataque ao
    controlador da Beta 167 (la a propria peca movida faz as
    duas pernas; aqui exatamente uma perna e dela e a outra ja
    estava posta por outra peca), nem a defesa cruzada da
    Beta 162 (a segunda perna aqui e a casa de promocao vazia,
    nao uma peca defendida pelo alvo), nem o ataque ao defensor
    da Beta 161 (o controlador nao defende peca nenhuma, ele
    controla a casa vazia). So dispara o subconjunto seguro:
    controlador unico efetivo (segundo controlador mantem a
    casa quando o primeiro cai), captura do controlador com
    ganho de pelo menos um peao (controlador defendido demais
    simplesmente fica), peca movida nao pendurada sem defesa
    (cai na resposta e o dilema some), perna da peca movida
    nova neste lance (dilema que ja existia antes nao e merito
    do candidato) e promocao legal se o adversario passasse a
    vez (peao cravado fora da coluna nao promove). Pecas
    cravadas so contam capturando/defendendo na linha da
    cravada, como nas outras ameacas; rei ou peao como peca
    movida (roque e a promocao da Beta 152) e rei controlador
    ficam fora. Beta 172: a outra perna pode ser peao (limite
    documentado da Beta 171) — peao que ataca o controlador
    captura-o com ganho SEE-lite de pelo menos um peao, e peao
    que defende a casa captura quem bloqueia promovendo; a
    precificacao por respostas continua decidindo o valor,
    entao peao cravado fora da linha ou capturavel na resposta
    nao infla. Outra perna de rei segue fora. Quem decide o valor
    real e a precificacao por respostas
    (``_quiet_threat_value``): captura da peca movida defendida,
    captura do peao da setima ou de quem faz a outra perna,
    defesa nova do controlador ou da casa, controlador que
    foge ainda controlando a casa, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei,
    outra perna de rei/peao, perna nova criada por desobstrucao
    de terceira peca e promocao so por captura (casa da frente
    ocupada) seguem sem preco. Custo: sem peao na setima o
    teste de bitboard encerra na hora; a copia da posicao
    anterior so e paga com a estrutura completa, e a da
    promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei/peao movido ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como no ataque ao controlador da Beta 167.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 170.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao. Rei controlador fica fora (ver
        # docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # Exatamente uma perna e da peca movida: as duas e a
        # Beta 167, nenhuma e dilema alheio sem merito do lance.
        moved_attacks = (
            controller_square in board.attacks(move.to_square)
            and effective(board, mover, move.to_square,
                          controller_square))
        moved_defends = (
            promotion_square in board.attacks(move.to_square)
            and effective(board, mover, move.to_square,
                          promotion_square))
        if moved_attacks == moved_defends:
            continue
        if moved_attacks:
            # A outra perna defende a casa: bloquear perde quem
            # bloqueia para ela. Rei fora; peao entra na Beta 172
            # (captura quem bloqueia promovendo, ver docstring).
            other_leg = any(
                square != move.to_square
                and board.piece_at(square).piece_type != chess.KING
                and effective(board, mover, square,
                              promotion_square)
                for square in board.attackers(mover,
                                              promotion_square))
            attacker_square = move.to_square
            leg_target = controller_square
        else:
            # A outra perna ataca o controlador: ficar perde o
            # controlador para ela. Rei fora; peao entra na
            # Beta 172 (captura barata, ver docstring).
            other_squares = [
                square for square in board.attackers(
                    mover, controller_square)
                if square != move.to_square
                and board.piece_at(square).piece_type != chess.KING
                and effective(board, mover, square,
                              controller_square)]
            other_leg = bool(other_squares)
            # Quem captura o controlador e a outra perna mais
            # barata: e o ganho dela que precisa pagar um peao.
            attacker_square = (
                min(other_squares,
                    key=lambda square: _HEURISTIC_CP[
                        board.piece_at(square).piece_type])
                if other_squares else None)
            leg_target = promotion_square
        if not other_leg:
            continue
        # Capturar o controlador ganha pelo menos um peao no
        # SEE-lite: controlador defendido demais simplesmente
        # fica controlando a casa.
        gain = _HEURISTIC_CP[controller.piece_type]
        if _recapture_possible(board, opponent, controller_square):
            gain -= _HEURISTIC_CP[
                board.piece_at(attacker_square).piece_type]
        if gain < 100:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a perna da peca movida e nova neste lance: a
            # cadeia sempre empilha o candidato antes de
            # perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: a peca
        # movida precisa estar na origem e ainda nao fazer a
        # perna dela (dilema preexistente nao e merito do
        # candidato).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type):
            # Lance que nao corresponde a pilha: fora do
            # subconjunto seguro.
            return False
        if (leg_target in before.attacks(move.from_square)
                and effective(before, mover, move.from_square,
                              leg_target)):
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_cross_clearance_threat(board, mover_is_white,
                                            move) -> bool:
    """Beta 173: perna nova da defesa cruzada por desobstrucao?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei), e o dilema da Beta 171 nasce neste lance
    sem a peca movida fazer perna nenhuma: ela sai da frente de
    uma deslizante propria e a deslizante passa a atacar o
    controlador (outra peca ja defendia a casa) ou a defender a
    casa (outra peca ja atacava o controlador, capturando-o com
    ganho SEE-lite de pelo menos um peao). Era o limite
    documentado da Beta 171 (perna nova criada por desobstrucao
    de terceira peca): cavalo que saia da coluna da torre
    descobrindo o ataque ao cavalo unico controlador da casa
    defendida pelo bispo valia o material parado, embora ficar
    perdesse o controlador, bloquear perdesse quem bloqueia e
    fugir promovesse o peao; e cavalo que saia da diagonal do
    bispo liberando a defesa da casa, com o peao ja atacando o
    controlador, idem. Nao e a defesa cruzada da Beta 171 (la a
    propria peca movida faz uma perna; aqui ela nao faz nenhuma
    e quem entra e a deslizante desobstruida), nem a
    desobstrucao dupla da Beta 163 (a segunda perna aqui e a
    casa de promocao vazia, nao outra peca atacada), nem a
    desobstrucao da casa da Beta 170 (a origem vagada nao e a
    casa de promocao, e a linha que abre). So dispara o
    subconjunto seguro: controlador unico efetivo (segundo
    controlador mantem a casa), captura do controlador com
    ganho de pelo menos um peao (controlador defendido demais
    simplesmente fica), peca movida nao pendurada sem defesa
    (cai na resposta e o dilema some), origem entre a
    deslizante e o alvo da perna (a perna nasceu neste lance;
    dilema preexistente nao e merito do candidato) e promocao
    legal se o adversario passasse a vez (peao cravado fora da
    coluna nao promove). Pecas cravadas so contam
    capturando/defendendo na linha da cravada, como nas outras
    ameacas; rei como peca movida (roque), controlador rei,
    outra perna de rei e promocao so por captura (casa da
    frente ocupada) ficam fora; outra perna de peao entra, como
    na Beta 172. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): captura da peca movida
    defendida, captura do peao da setima ou de quem faz a outra
    perna, defesa nova do controlador ou da casa, controlador
    que foge ainda controlando a casa, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei,
    outra perna de rei, desobstrucao pela casa do peao
    capturado en passant sem passar pela origem e promocao so
    por captura seguem sem preco. Custo: sem peao na setima o
    teste de bitboard encerra na hora; so deslizantes que ja
    atacam a origem sao examinadas, e as copias da posicao
    anterior e da promocao so sao pagas com a estrutura
    completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), rei movido, promocao ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na defesa cruzada da Beta 171.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 172.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao. Rei controlador fica fora (ver
        # docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # A peca movida nao faz perna nenhuma: se ela ataca o
        # controlador ou defende a casa, e a Beta 167/171,
        # precificada antes na cadeia.
        if ((controller_square in board.attacks(move.to_square)
                and effective(board, mover, move.to_square,
                              controller_square))
                or (promotion_square in board.attacks(move.to_square)
                    and effective(board, mover, move.to_square,
                                  promotion_square))):
            continue
        # Deslizante atras da origem: a linha dela, passando
        # pela origem que a peca movida desocupou, precisa
        # chegar ao controlador ou a casa de promocao vazia
        # antes de qualquer peca (inclusive a movida pousando
        # na linha, que continua bloqueando).
        for slider_square in board.attackers(mover,
                                             move.from_square):
            if slider_square == move.to_square:
                # A propria peca movida atacando a origem nao e
                # a deslizante de tras: nada foi desobstruido.
                continue
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            step_file = ((origin_file
                          > chess.square_file(slider_square))
                         - (origin_file
                            < chess.square_file(slider_square)))
            step_rank = ((origin_rank
                          > chess.square_rank(slider_square))
                         - (origin_rank
                            < chess.square_rank(slider_square)))
            file_to, rank_to = origin_file, origin_rank
            slider_attacks = False
            slider_defends = False
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                square = chess.square(file_to, rank_to)
                if square == promotion_square:
                    # Casa vazia na linha aberta: a deslizante
                    # passou a defender a promocao.
                    slider_defends = True
                    break
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if square == controller_square:
                    slider_attacks = True
                # Primeira peca da linha encerra: propria
                # (inclusive a movida) ou outra adversaria nao
                # e a perna nova.
                break
            if slider_attacks == slider_defends:
                continue
            leg_target = (controller_square if slider_attacks
                          else promotion_square)
            if not effective(board, mover, slider_square,
                             leg_target):
                continue
            if slider_attacks:
                # A outra perna defende a casa: bloquear perde
                # quem bloqueia para ela. Rei fora; peao entra
                # (Beta 172). Nem a movida nem a deslizante
                # contam: as pernas sao de pecas distintas.
                other_leg = any(
                    square not in (move.to_square, slider_square)
                    and board.piece_at(square).piece_type
                    != chess.KING
                    and effective(board, mover, square,
                                  promotion_square)
                    for square in board.attackers(
                        mover, promotion_square))
                attacker_square = slider_square
            else:
                # A outra perna ataca o controlador: ficar
                # perde o controlador para ela. Rei fora; peao
                # entra (Beta 172).
                other_squares = [
                    square for square in board.attackers(
                        mover, controller_square)
                    if square not in (move.to_square, slider_square)
                    and board.piece_at(square).piece_type
                    != chess.KING
                    and effective(board, mover, square,
                                  controller_square)]
                other_leg = bool(other_squares)
                # Quem captura o controlador e a outra perna
                # mais barata: e o ganho dela que precisa pagar
                # um peao.
                attacker_square = (
                    min(other_squares,
                        key=lambda square: _HEURISTIC_CP[
                            board.piece_at(square).piece_type])
                    if other_squares else None)
            if not other_leg:
                continue
            # Capturar o controlador ganha pelo menos um peao
            # no SEE-lite: controlador defendido demais
            # simplesmente fica controlando a casa.
            gain = _HEURISTIC_CP[controller.piece_type]
            if _recapture_possible(board, opponent,
                                   controller_square):
                gain -= _HEURISTIC_CP[
                    board.piece_at(attacker_square).piece_type]
            if gain < 100:
                continue
            if not board.move_stack or board.peek() != move:
                # Sem o candidato no topo da pilha nao da para
                # provar que a peca movida estava na origem
                # bloqueando a linha: a cadeia sempre empilha o
                # candidato antes de perguntar.
                return False
            # Posicao anterior reconstruida uma unica vez: a
            # peca movida precisa estar na origem (bloqueando a
            # deslizante, que por isso nao fazia a perna) e a
            # deslizante precisa ja estar atras dela.
            before = board.copy()
            before.pop()
            origin = before.piece_at(move.from_square)
            behind = before.piece_at(slider_square)
            if (origin is None or origin.color != mover
                    or origin.piece_type != moved.piece_type
                    or behind is None or behind.color != mover
                    or behind.piece_type != slider.piece_type):
                # Lance que nao corresponde a pilha: fora do
                # subconjunto seguro.
                return False
            # Promocao legal se o adversario passasse a vez:
            # peao cravado fora da coluna nao promove e fugir
            # com o controlador nao custa nada. Copia sem
            # historico, en passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == promotion_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False


def _quiet_promotion_cross_en_passant_clearance_threat(
        board, mover_is_white, move, was_en_passant=None) -> bool:
    """Beta 174: perna nova da defesa cruzada por en passant?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado da Beta 173: la a peca movida saia
    da frente da deslizante pela casa de origem, mas na captura
    en passant quem bloqueava a linha era o peao capturado, que
    sai do tabuleiro sem passar pela origem nem pelo destino.
    Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei), e o dilema da Beta 171 nasce neste
    lance sem o peao movido fazer perna nenhuma: a captura en
    passant tira o peao bloqueador da frente de uma deslizante
    propria, que passa a atacar o controlador (outra peca ja
    defendia a casa) ou a defender a casa (outra peca ja atacava
    o controlador, capturando-o com ganho SEE-lite de pelo
    menos um peao). Exemplo: peao b5xc6 en passant tira o peao
    c5 da diagonal do bispo a3, que passa a atacar o cavalo d6
    unico controlador da casa e8 defendida pelo bispo h5 — o
    lance valia o material parado, embora ficar perdesse o
    cavalo, bloquear e8 perdesse o cavalo para o bispo h5 e
    fugir promovesse o peao; e peao c5xb6 en passant tirando o
    peao b5 da diagonal do bispo a4, que passa a defender e8 com
    o peao g5 ja atacando o controlador f6, idem. Nao e a
    desobstrucao da Beta 173 (a casa vagada nao e a origem do
    peao movido, e a do peao capturado), nem a desobstrucao en
    passant da Beta 166 (a segunda perna aqui e a casa de
    promocao vazia, nao outro alvo atacado), nem a defesa
    cruzada da Beta 171 (o peao movido nao faz perna nenhuma).
    So dispara o subconjunto seguro: controlador unico efetivo
    (segundo controlador mantem a casa), captura do controlador
    com ganho de pelo menos um peao (controlador defendido
    demais simplesmente fica), peao movido nao pendurado sem
    defesa (cai na resposta e o dilema some), casa do peao
    capturado entre a deslizante e o alvo da perna (a perna
    nasceu neste lance; dilema preexistente nao e merito do
    candidato) e promocao legal se o adversario passasse a vez
    (peao cravado fora da coluna nao promove). Pecas cravadas
    so contam capturando/defendendo na linha da cravada, como
    nas outras ameacas; controlador rei, outra perna de rei e
    promocao so por captura (casa da frente ocupada) ficam fora;
    outra perna de peao entra, como na Beta 172. Quem decide o
    valor real e a precificacao por respostas
    (``_quiet_threat_value``): captura do peao movido defendida,
    captura do peao da setima ou de quem faz a outra perna,
    defesa nova do controlador ou da casa, controlador que
    foge ainda controlando a casa, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei,
    outra perna de rei e promocao so por captura seguem sem
    preco. Custo: a cadeia informa ``was_en_passant`` e lance
    que nao e en passant nem varre deslizantes; sem peao na
    setima o teste de bitboard encerra na hora, e a copia da
    promocao so e paga com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or board.king(opponent) is None
            or board.king(mover) is None):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada ou sem rei), promocao (en passant nunca promove)
        # ou xeque ja precificado: sem ameaca silenciosa para
        # afirmar.
        return False
    # Geometria da captura en passant (Beta 166): peao na quinta
    # fileira capturando na diagonal para a sexta; o peao
    # capturado estava na coluna do destino e na fileira da
    # origem, casa vazia depois do lance.
    from_rank = 4 if mover_is_white else 3
    step_rank = 1 if mover_is_white else -1
    if (chess.square_rank(move.from_square) != from_rank
            or chess.square_rank(move.to_square)
            != from_rank + step_rank
            or abs(chess.square_file(move.to_square)
                   - chess.square_file(move.from_square)) != 1):
        return False
    captured_square = chess.square(
        chess.square_file(move.to_square),
        chess.square_rank(move.from_square))
    if board.piece_at(captured_square) is not None:
        return False
    if was_en_passant is False:
        # Captura comum na diagonal nao tira peao nenhum da linha
        # da deslizante: sem desobstrucao pela casa capturada.
        return False
    if was_en_passant is None:
        # Sem a cadeia informar, so o candidato no topo da pilha
        # prova a captura: era en passant legal e havia peao
        # adversario na casa capturada (Beta 166).
        if not board.move_stack or board.peek() != move:
            return False
        before = board.copy()
        before.pop()
        captured = before.piece_at(captured_square)
        if (not before.is_en_passant(move)
                or move not in before.legal_moves
                or captured is None
                or captured.color != opponent
                or captured.piece_type != chess.PAWN):
            return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peao movido pendurado sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na desobstrucao da Beta 173.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    captured_file = chess.square_file(captured_square)
    captured_rank = chess.square_rank(captured_square)
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 173.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao. Rei controlador fica fora (ver
        # docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # O peao movido nao faz perna nenhuma: se ele ataca o
        # controlador ou defende a casa, nao e esta desobstrucao
        # (a defesa cruzada da Beta 171 exclui peao movido).
        if ((controller_square in board.attacks(move.to_square)
                and effective(board, mover, move.to_square,
                              controller_square))
                or (promotion_square in board.attacks(move.to_square)
                    and effective(board, mover, move.to_square,
                                  promotion_square))):
            continue
        # Deslizante atras da casa do peao capturado: a linha
        # dela, passando pela casa que o capturado desocupou,
        # precisa chegar ao controlador ou a casa de promocao
        # vazia antes de qualquer peca (inclusive o peao movido
        # pousando na linha, que continua bloqueando).
        for slider_square in board.attackers(mover,
                                             captured_square):
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            step_file = ((captured_file
                          > chess.square_file(slider_square))
                         - (captured_file
                            < chess.square_file(slider_square)))
            step_rank = ((captured_rank
                          > chess.square_rank(slider_square))
                         - (captured_rank
                            < chess.square_rank(slider_square)))
            file_to, rank_to = captured_file, captured_rank
            slider_attacks = False
            slider_defends = False
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                square = chess.square(file_to, rank_to)
                if square == promotion_square:
                    # Casa vazia na linha aberta: a deslizante
                    # passou a defender a promocao.
                    slider_defends = True
                    break
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if square == controller_square:
                    slider_attacks = True
                # Primeira peca da linha encerra: propria
                # (inclusive o peao movido) ou outra adversaria
                # nao e a perna nova.
                break
            if slider_attacks == slider_defends:
                continue
            leg_target = (controller_square if slider_attacks
                          else promotion_square)
            if not effective(board, mover, slider_square,
                             leg_target):
                continue
            if slider_attacks:
                # A outra perna defende a casa: bloquear perde
                # quem bloqueia para ela. Rei fora; peao entra
                # (Beta 172). Nem o peao movido nem a deslizante
                # contam: as pernas sao de pecas distintas.
                other_leg = any(
                    square not in (move.to_square, slider_square)
                    and board.piece_at(square).piece_type
                    != chess.KING
                    and effective(board, mover, square,
                                  promotion_square)
                    for square in board.attackers(
                        mover, promotion_square))
                attacker_square = slider_square
            else:
                # A outra perna ataca o controlador: ficar
                # perde o controlador para ela. Rei fora; peao
                # entra (Beta 172).
                other_squares = [
                    square for square in board.attackers(
                        mover, controller_square)
                    if square not in (move.to_square, slider_square)
                    and board.piece_at(square).piece_type
                    != chess.KING
                    and effective(board, mover, square,
                                  controller_square)]
                other_leg = bool(other_squares)
                # Quem captura o controlador e a outra perna
                # mais barata: e o ganho dela que precisa pagar
                # um peao.
                attacker_square = (
                    min(other_squares,
                        key=lambda square: _HEURISTIC_CP[
                            board.piece_at(square).piece_type])
                    if other_squares else None)
            if not other_leg:
                continue
            # Capturar o controlador ganha pelo menos um peao
            # no SEE-lite: controlador defendido demais
            # simplesmente fica controlando a casa.
            gain = _HEURISTIC_CP[controller.piece_type]
            if _recapture_possible(board, opponent,
                                   controller_square):
                gain -= _HEURISTIC_CP[
                    board.piece_at(attacker_square).piece_type]
            if gain < 100:
                continue
            # Promocao legal se o adversario passasse a vez:
            # peao cravado fora da coluna nao promove e fugir
            # com o controlador nao custa nada. Copia sem
            # historico, en passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == promotion_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False


def _quiet_promotion_cross_king_leg_threat(board, mover_is_white,
                                           move) -> bool:
    """Beta 175: outra perna da defesa cruzada e o rei?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 171 a 174: a defesa
    cruzada da promocao aceitava outra perna de peca e de peao
    (Beta 172), mas nao de rei. Um peao de quem moveu ja esta na
    setima, com a casa de promocao vazia e controlada por uma
    unica peca adversaria efetiva (sem o rei), e o dilema nasce
    neste lance com as pernas divididas entre a peca movida e o
    rei de quem moveu: a movida passa a atacar o controlador e
    o rei ja defendia a casa (bloquear perde quem bloqueia para
    o rei, que captura na casa sem segundo controlador para
    defende-la), ou a movida passa a defender a casa e o rei ja
    atacava o controlador (ficar perde o controlador para o
    rei). Exemplo: cavalo b4-a6 ataca o cavalo c7 unico
    controlador da casa e8 do peao e7 defendida pelo rei f7 — o
    lance valia o SEE-lite, embora ficar perdesse o controlador,
    bloquear e8 perdesse ele para o rei e fugir promovesse o
    peao; e cavalo a5-c6 defendendo d8 com o rei d6 ja atacando
    o controlador e6 da casa do peao d7, idem. Nao e a defesa
    cruzada da Beta 171 (la a outra perna nao e o rei; aqui ela
    e so o rei, sem outra peca fazendo a mesma perna), nem o
    ataque ao controlador da Beta 167 (as duas pernas nao
    estao na movida
    nem ja estavam no rei: rei fazendo as duas pernas e dilema
    preexistente, sem merito do candidato). So dispara o
    subconjunto seguro: controlador unico efetivo (segundo
    controlador mantem a casa e ainda defenderia quem bloqueia
    do rei), captura do controlador com ganho de pelo menos um
    peao — na perna do rei, controlador defendido nao dispara,
    porque o rei nao captura casa defendida (o SEE-lite com rei
    de valor zero inflaria) —, peca movida nao pendurada sem
    defesa (cai na resposta e o dilema some), perna da movida
    nova neste lance e promocao legal se o adversario passasse
    a vez (peao cravado fora da coluna nao promove). Rei
    cravado nao existe e a perna dele e adjacencia, sem linha
    para bloquear; reis adjacentes sao posicao podre e nao
    disparam. Pecas cravadas so contam na linha da cravada,
    como nas outras ameacas; rei ou peao como peca movida (roque
    e promocao), controlador rei e promocao so por captura
    (casa da frente ocupada) seguem fora. Quem decide o valor
    real e a precificacao por respostas
    (``_quiet_threat_value``): captura da peca movida defendida,
    captura do peao da setima, bloqueio defendido por outra
    peca, defesa nova do controlador ou da casa, controlador
    que foge ainda controlando a casa, contra-xeque e
    contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei,
    perna de rei criada por desobstrucao ou en passant (Betas
    173/174 com rei na outra perna) e promocao so por captura
    seguem sem preco. Custo: sem peao na setima o teste de
    bitboard encerra na hora; a copia da posicao anterior so e
    paga com a estrutura completa, e a da promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido ou
        # xeque ja precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado, mas a mesma
        # funcao serve para a peca movida e o controlador.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na defesa cruzada da Beta 171.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 174.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao, e o segundo ainda defenderia quem
        # bloqueia da captura do rei. Rei controlador fica fora
        # (ver docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # Exatamente uma perna e da peca movida: as duas e a
        # Beta 167, nenhuma e dilema alheio sem merito do lance.
        moved_attacks = (
            controller_square in board.attacks(move.to_square)
            and effective(board, mover, move.to_square,
                          controller_square))
        moved_defends = (
            promotion_square in board.attacks(move.to_square)
            and effective(board, mover, move.to_square,
                          promotion_square))
        if moved_attacks == moved_defends:
            continue
        # A outra perna e so do rei: outra peca fazendo a mesma
        # perna e a defesa cruzada da Beta 171/172, ja precificada
        # antes na cadeia; e rei fazendo tambem a perna da movida
        # e dilema que ja existia antes do candidato.
        king_attacks = (
            controller_square in board.attacks(king_square))
        king_defends = (
            promotion_square in board.attacks(king_square))
        if moved_attacks:
            if not king_defends or king_attacks:
                continue
            if any(square not in (move.to_square, king_square)
                   for square in board.attackers(
                       mover, promotion_square)):
                continue
            # Capturar o controlador ganha pelo menos um peao no
            # SEE-lite: controlador defendido demais simplesmente
            # fica controlando a casa.
            gain = _HEURISTIC_CP[controller.piece_type]
            if _recapture_possible(board, opponent,
                                   controller_square):
                gain -= _HEURISTIC_CP[moved.piece_type]
            if gain < 100:
                continue
            leg_target = controller_square
        else:
            if not king_attacks or king_defends:
                continue
            if any(square not in (move.to_square, king_square)
                   for square in board.attackers(
                       mover, controller_square)):
                continue
            # Quem captura o controlador e o rei: controlador
            # defendido nao pode ser capturado por ele, entao
            # simplesmente fica controlando a casa. Sem defesa, o
            # ganho e o controlador inteiro (pelo menos um peao).
            if _recapture_possible(board, opponent,
                                   controller_square):
                continue
            if _HEURISTIC_CP[controller.piece_type] < 100:
                continue
            leg_target = promotion_square
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a perna da peca movida e nova neste lance: a
            # cadeia sempre empilha o candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: a peca
        # movida precisa estar na origem e ainda nao fazer a
        # perna dela (dilema preexistente nao e merito do
        # candidato). A perna do rei e adjacencia e ja estava
        # posta: o rei nao se moveu neste lance.
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type):
            # Lance que nao corresponde a pilha: fora do
            # subconjunto seguro.
            return False
        if (leg_target in before.attacks(move.from_square)
                and effective(before, mover, move.from_square,
                              leg_target)):
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_cross_clearance_king_leg_threat(
        board, mover_is_white, move) -> bool:
    """Beta 176: desobstrucao na defesa cruzada com rei na outra
    perna?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 173 e 175: a desobstrucao
    na defesa cruzada da promocao (173) exigia outra perna de
    peca ou peao, e a outra perna de rei (175) exigia a propria
    peca movida fazendo a perna nova. Um peao de quem moveu ja
    esta na setima, com a casa de promocao vazia e controlada
    por uma unica peca adversaria efetiva (sem o rei), e o
    dilema nasce neste lance sem a peca movida fazer perna
    nenhuma: ela sai da frente de uma deslizante propria, que
    passa a atacar o controlador enquanto o rei ja defendia a
    casa, ou a defender a casa enquanto o rei ja atacava o
    controlador. Exemplo: cavalo b7-a5 sai da fileira da torre
    a7, que passa a atacar o cavalo c7 unico controlador da
    casa e8 do peao e7 defendida pelo rei f7 — o lance valia o
    material parado, embora ficar perdesse o controlador para
    a torre, bloquear e8 perdesse ele para o rei e fugir
    promovesse o peao; e cavalo b8-a6 sai da fileira da torre
    a8, que passa a defender a casa d8 do peao d7 com o rei d6
    ja atacando o controlador e6, idem. Nao e a desobstrucao da
    Beta 173 (la a outra perna nao e o rei; aqui ela e so o rei,
    sem outra peca fazendo a mesma perna), nem a outra perna de
    rei da Beta 175 (la a movida faz a perna nova; aqui quem
    entra e a deslizante desobstruida e a movida nao faz
    nenhuma), nem a defesa cruzada da Beta 171. So dispara o
    subconjunto seguro: controlador unico efetivo (segundo
    controlador mantem a casa e ainda defenderia quem bloqueia
    do rei), deslizante como unica peca da perna nova e rei sem
    fazer essa perna (dilema preexistente nao e merito do
    candidato), captura do controlador com ganho de pelo menos
    um peao — na perna do rei, controlador defendido nao
    dispara, porque o rei nao captura casa defendida —, peca
    movida nao pendurada sem defesa, origem entre a deslizante
    e o alvo da perna e promocao legal se o adversario passasse
    a vez (peao cravado fora da coluna nao promove). Rei
    cravado nao existe e a perna dele e adjacencia, sem linha
    para bloquear; reis adjacentes sao posicao podre e nao
    disparam. Pecas cravadas so contam na linha da cravada,
    como nas outras ameacas; rei ou peao como peca movida
    (roque, en passant e promocao), controlador rei e promocao
    so por captura (casa da frente ocupada) seguem fora. Quem
    decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): captura da peca movida defendida,
    captura do peao da setima ou da deslizante, defesa nova do
    controlador ou da casa, controlador que foge ainda
    controlando a casa, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Limites
    documentados: controlador rei e promocao so por captura
    seguem sem preco (desobstrucao en passant com rei na outra
    perna entrou na Beta 177 e peao movido desobstruindo, na
    Beta 178).
    Custo: sem peao na setima o teste de bitboard encerra na
    hora; so deslizantes que ja atacam a origem sao examinadas,
    e as copias da posicao anterior e da promocao so sao pagas
    com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido ou
        # xeque ja precificado: sem ameaca silenciosa para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado, mas a mesma
        # funcao serve para a movida, a deslizante e o controlador.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na desobstrucao da Beta 173.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 175.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao, e o segundo ainda defenderia quem
        # bloqueia da captura do rei. Rei controlador fica fora
        # (ver docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # A peca movida nao faz perna nenhuma: se ela ataca o
        # controlador ou defende a casa, e a Beta 167/171/175,
        # precificada antes na cadeia.
        if ((controller_square in board.attacks(move.to_square)
                and effective(board, mover, move.to_square,
                              controller_square))
                or (promotion_square in board.attacks(move.to_square)
                    and effective(board, mover, move.to_square,
                                  promotion_square))):
            continue
        # Deslizante atras da origem: a linha dela, passando
        # pela origem que a peca movida desocupou, precisa
        # chegar ao controlador ou a casa de promocao vazia
        # antes de qualquer peca (inclusive a movida pousando
        # na linha, que continua bloqueando).
        for slider_square in board.attackers(mover,
                                             move.from_square):
            if slider_square == move.to_square:
                # A propria peca movida atacando a origem nao e
                # a deslizante de tras: nada foi desobstruido.
                continue
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            step_file = ((origin_file
                          > chess.square_file(slider_square))
                         - (origin_file
                            < chess.square_file(slider_square)))
            step_rank = ((origin_rank
                          > chess.square_rank(slider_square))
                         - (origin_rank
                            < chess.square_rank(slider_square)))
            file_to, rank_to = origin_file, origin_rank
            slider_attacks = False
            slider_defends = False
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                square = chess.square(file_to, rank_to)
                if square == promotion_square:
                    # Casa vazia na linha aberta: a deslizante
                    # passou a defender a promocao.
                    slider_defends = True
                    break
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if square == controller_square:
                    slider_attacks = True
                # Primeira peca da linha encerra: propria
                # (inclusive a movida) ou outra adversaria nao
                # e a perna nova.
                break
            if slider_attacks == slider_defends:
                continue
            leg_target = (controller_square if slider_attacks
                          else promotion_square)
            if not effective(board, mover, slider_square,
                             leg_target):
                continue
            # A outra perna e so do rei e o rei nao faz a perna
            # da deslizante: outra peca na outra perna e a
            # desobstrucao da Beta 173, ja precificada antes na
            # cadeia; rei ou terceira peca na perna da
            # deslizante e dilema que ja existia antes do lance.
            king_attacks = (
                controller_square in board.attacks(king_square))
            king_defends = (
                promotion_square in board.attacks(king_square))
            if slider_attacks:
                if not king_defends or king_attacks:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                # Capturar o controlador com a deslizante ganha
                # pelo menos um peao no SEE-lite: controlador
                # defendido demais simplesmente fica controlando
                # a casa.
                gain = _HEURISTIC_CP[controller.piece_type]
                if _recapture_possible(board, opponent,
                                       controller_square):
                    gain -= _HEURISTIC_CP[slider.piece_type]
                if gain < 100:
                    continue
            else:
                if not king_attacks or king_defends:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                # Quem captura o controlador e o rei: controlador
                # defendido nao pode ser capturado por ele, entao
                # simplesmente fica controlando a casa. Sem
                # defesa, o ganho e o controlador inteiro (pelo
                # menos um peao).
                if _recapture_possible(board, opponent,
                                       controller_square):
                    continue
                if _HEURISTIC_CP[controller.piece_type] < 100:
                    continue
            if not board.move_stack or board.peek() != move:
                # Sem o candidato no topo da pilha nao da para
                # provar que a peca movida estava na origem
                # bloqueando a linha: a cadeia sempre empilha o
                # candidato antes de perguntar.
                return False
            # Posicao anterior reconstruida uma unica vez: a
            # peca movida precisa estar na origem (bloqueando a
            # deslizante, que por isso nao fazia a perna) e a
            # deslizante precisa ja estar atras dela. A perna
            # do rei e adjacencia e ja estava posta: o rei nao
            # se moveu neste lance.
            before = board.copy()
            before.pop()
            origin = before.piece_at(move.from_square)
            behind = before.piece_at(slider_square)
            if (origin is None or origin.color != mover
                    or origin.piece_type != moved.piece_type
                    or behind is None or behind.color != mover
                    or behind.piece_type != slider.piece_type):
                # Lance que nao corresponde a pilha: fora do
                # subconjunto seguro.
                return False
            # Promocao legal se o adversario passasse a vez:
            # peao cravado fora da coluna nao promove e fugir
            # com o controlador nao custa nada. Copia sem
            # historico, en passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == promotion_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False


def _quiet_promotion_cross_en_passant_clearance_king_leg_threat(
        board, mover_is_white, move, was_en_passant=None) -> bool:
    """Beta 177: desobstrucao en passant na defesa cruzada da
    promocao com o rei na outra perna?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 174 e 176: a desobstrucao
    en passant na defesa cruzada (174) exigia outra perna de peca
    ou peao, e a desobstrucao com rei na outra perna (176) exigia
    a peca movida saindo da frente da deslizante. Um peao de quem
    moveu ja esta na setima, com a casa de promocao vazia e
    controlada por uma unica peca adversaria efetiva (sem o rei),
    e o dilema nasce neste lance sem o peao movido fazer perna
    nenhuma: a captura en passant tira o peao bloqueador da
    frente de uma deslizante propria, que passa a atacar o
    controlador enquanto o rei ja defendia a casa, ou a defender
    a casa enquanto o rei ja atacava o controlador. Exemplo:
    peao b5xc6 en passant tira o peao c5 da diagonal do bispo a3,
    que passa a atacar o cavalo d6 unico controlador da casa e8
    do peao e7 defendida pelo rei f8 — o lance valia o material
    parado, embora ficar perdesse o controlador para o bispo,
    bloquear e8 perdesse ele para o rei e fugir promovesse o
    peao; e peao d5xe6 en passant tirando o peao e5 da diagonal
    do bispo b2, que passa a defender h8 com o rei g5 ja atacando
    o controlador g6 da casa do peao h7, idem. Nao e a desobstrucao en passant da
    Beta 174 (la a outra perna nao e o rei; aqui ela e so o rei,
    sem outra peca fazendo a mesma perna), nem a desobstrucao da
    Beta 176 (la quem sai da linha e a peca movida; aqui e o peao
    capturado, que sai sem passar pela origem nem pelo destino),
    nem a outra perna de rei da Beta 175 (o peao movido nao faz
    perna nenhuma). So dispara o subconjunto seguro: controlador
    unico efetivo (segundo controlador mantem a casa e ainda
    defenderia quem bloqueia do rei), deslizante como unica peca
    da perna nova e rei sem fazer essa perna (dilema preexistente
    nao e merito do candidato), captura do controlador com ganho
    de pelo menos um peao — na perna do rei, controlador
    defendido nao dispara, porque o rei nao captura casa
    defendida —, peao movido nao pendurado sem defesa, casa do
    peao capturado entre a deslizante e o alvo da perna e
    promocao legal se o adversario passasse a vez (peao cravado
    fora da coluna nao promove). Rei cravado nao existe e a perna
    dele e adjacencia, sem linha para bloquear; reis adjacentes
    sao posicao podre e nao disparam. Pecas cravadas so contam na
    linha da cravada, como nas outras ameacas; controlador rei e
    promocao so por captura (casa da frente ocupada) seguem fora.
    Quem decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): captura do peao movido defendida,
    captura do peao da setima ou da deslizante, defesa nova do
    controlador ou da casa, controlador que foge ainda
    controlando a casa, contra-xeque e contra-captura entram na
    pior resposta, entao ameaca paravel nao infla. Limites
    documentados: controlador rei e promocao so por captura
    seguem sem preco (peao movido desobstruindo sem ser en
    passant entrou na Beta 178).
    Custo: a cadeia informa ``was_en_passant`` e lance que nao e
    en passant nem varre deslizantes; sem peao na setima o teste
    de bitboard encerra na hora, e a copia da promocao so e paga
    com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), promocao (en
        # passant nunca promove) ou xeque ja precificado: sem
        # ameaca silenciosa para afirmar.
        return False
    # Geometria da captura en passant (Betas 166 e 174): peao na
    # quinta fileira capturando na diagonal para a sexta; o peao
    # capturado estava na coluna do destino e na fileira da
    # origem, casa vazia depois do lance.
    from_rank = 4 if mover_is_white else 3
    step_rank = 1 if mover_is_white else -1
    if (chess.square_rank(move.from_square) != from_rank
            or chess.square_rank(move.to_square)
            != from_rank + step_rank
            or abs(chess.square_file(move.to_square)
                   - chess.square_file(move.from_square)) != 1):
        return False
    captured_square = chess.square(
        chess.square_file(move.to_square),
        chess.square_rank(move.from_square))
    if board.piece_at(captured_square) is not None:
        return False
    if was_en_passant is False:
        # Captura comum na diagonal nao tira peao nenhum da linha
        # da deslizante: sem desobstrucao pela casa capturada.
        return False
    if was_en_passant is None:
        # Sem a cadeia informar, so o candidato no topo da pilha
        # prova a captura: era en passant legal e havia peao
        # adversario na casa capturada (Beta 166).
        if not board.move_stack or board.peek() != move:
            return False
        before = board.copy()
        before.pop()
        captured = before.piece_at(captured_square)
        if (not before.is_en_passant(move)
                or move not in before.legal_moves
                or captured is None
                or captured.color != opponent
                or captured.piece_type != chess.PAWN):
            return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado, mas a mesma
        # funcao serve para a deslizante e o controlador.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peao movido pendurado sem defesa cai na resposta e o dilema
    # nao consome tempo nenhum: fora do subconjunto seguro, como
    # na desobstrucao en passant da Beta 174.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    captured_file = chess.square_file(captured_square)
    captured_rank = chess.square_rank(captured_square)
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 176.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao, e o segundo ainda defenderia quem
        # bloqueia da captura do rei. Rei controlador fica fora
        # (ver docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # O peao movido nao faz perna nenhuma: se ele ataca o
        # controlador ou defende a casa, nao e esta desobstrucao
        # (a defesa cruzada da Beta 171 exclui peao movido).
        if ((controller_square in board.attacks(move.to_square)
                and effective(board, mover, move.to_square,
                              controller_square))
                or (promotion_square in board.attacks(move.to_square)
                    and effective(board, mover, move.to_square,
                                  promotion_square))):
            continue
        # Deslizante atras da casa do peao capturado: a linha
        # dela, passando pela casa que o capturado desocupou,
        # precisa chegar ao controlador ou a casa de promocao
        # vazia antes de qualquer peca (inclusive o peao movido
        # pousando na linha, que continua bloqueando).
        for slider_square in board.attackers(mover,
                                             captured_square):
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            step_file = ((captured_file
                          > chess.square_file(slider_square))
                         - (captured_file
                            < chess.square_file(slider_square)))
            step_rank = ((captured_rank
                          > chess.square_rank(slider_square))
                         - (captured_rank
                            < chess.square_rank(slider_square)))
            file_to, rank_to = captured_file, captured_rank
            slider_attacks = False
            slider_defends = False
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                square = chess.square(file_to, rank_to)
                if square == promotion_square:
                    # Casa vazia na linha aberta: a deslizante
                    # passou a defender a promocao.
                    slider_defends = True
                    break
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if square == controller_square:
                    slider_attacks = True
                # Primeira peca da linha encerra: propria
                # (inclusive o peao movido) ou outra adversaria
                # nao e a perna nova.
                break
            if slider_attacks == slider_defends:
                continue
            leg_target = (controller_square if slider_attacks
                          else promotion_square)
            if not effective(board, mover, slider_square,
                             leg_target):
                continue
            # A outra perna e so do rei e o rei nao faz a perna da
            # deslizante: outra peca na outra perna e a
            # desobstrucao en passant da Beta 174, ja precificada
            # antes na cadeia; rei ou terceira peca na perna da
            # deslizante e dilema que ja existia antes do lance.
            king_attacks = (
                controller_square in board.attacks(king_square))
            king_defends = (
                promotion_square in board.attacks(king_square))
            if slider_attacks:
                if not king_defends or king_attacks:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                # Capturar o controlador com a deslizante ganha
                # pelo menos um peao no SEE-lite: controlador
                # defendido demais simplesmente fica controlando
                # a casa.
                gain = _HEURISTIC_CP[controller.piece_type]
                if _recapture_possible(board, opponent,
                                       controller_square):
                    gain -= _HEURISTIC_CP[slider.piece_type]
                if gain < 100:
                    continue
            else:
                if not king_attacks or king_defends:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                # Quem captura o controlador e o rei: controlador
                # defendido nao pode ser capturado por ele, entao
                # simplesmente fica controlando a casa. Sem
                # defesa, o ganho e o controlador inteiro (pelo
                # menos um peao).
                if _recapture_possible(board, opponent,
                                       controller_square):
                    continue
                if _HEURISTIC_CP[controller.piece_type] < 100:
                    continue
            # Promocao legal se o adversario passasse a vez: peao
            # cravado fora da coluna nao promove e fugir com o
            # controlador nao custa nada. Copia sem historico, en
            # passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == promotion_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False


def _quiet_promotion_cross_pawn_clearance_king_leg_threat(
        board, mover_is_white, move, was_en_passant=None) -> bool:
    """Beta 178: peao movido desobstruindo na defesa cruzada da
    promocao com o rei na outra perna?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 176 e 177: a desobstrucao
    com rei na outra perna (176) exigia peca movida que nao fosse
    peao, e a desobstrucao de peao com rei na outra perna (177)
    exigia a captura en passant tirando o peao adversario da
    linha. Um peao de quem moveu ja esta na setima, com a casa de
    promocao vazia e controlada por uma unica peca adversaria
    efetiva (sem o rei), e o dilema nasce neste lance sem o peao
    movido fazer perna nenhuma: ele mesmo sai da frente de uma
    deslizante propria (avanco simples ou duplo, ou captura
    comum), que passa a atacar o controlador enquanto o rei ja
    defendia a casa, ou a defender a casa enquanto o rei ja
    atacava o controlador. Exemplo: peao c5-c6 sai da diagonal
    do bispo a3, que passa a atacar o cavalo d6 unico controlador
    da casa e8 do peao e7 defendida pelo rei f8 — o lance valia
    o material parado, embora ficar perdesse o controlador para
    o bispo, bloquear e8 perdesse ele para o rei e fugir
    promovesse o peao; e peao e5-e6 saindo da diagonal do bispo
    b2, que passa a defender h8 com o rei g5 ja atacando o
    controlador g6 da casa do peao h7, idem. Nao e a
    desobstrucao da Beta 176 (la quem sai da linha e peca que nao
    e peao; aqui e o proprio peao movido), nem a en passant da
    Beta 177 (la quem sai e o peao capturado; captura en passant
    nao dispara aqui), nem a desobstrucao da Beta 173 (la a outra
    perna nao e o rei; aqui ela e so o rei, sem outra peca
    fazendo a mesma perna), nem a outra perna de rei da Beta 175
    (o peao movido nao faz perna nenhuma). So dispara o
    subconjunto seguro: geometria de peao conferida (avanco,
    avanco duplo da casa inicial ou captura diagonal comum, com
    a casa de destino coerente na posicao anterior), controlador
    unico efetivo (segundo controlador mantem a casa e ainda
    defenderia quem bloqueia do rei), deslizante como unica peca
    da perna nova e rei sem fazer essa perna (dilema preexistente
    nao e merito do candidato), captura do controlador com ganho
    de pelo menos um peao — na perna do rei, controlador
    defendido nao dispara, porque o rei nao captura casa
    defendida —, peao movido nao pendurado sem defesa, origem
    entre a deslizante e o alvo da perna, peao da setima distinto
    do movido e promocao legal se o adversario passasse a vez
    (peao cravado fora da coluna nao promove). Rei cravado nao
    existe e a perna dele e adjacencia, sem linha para bloquear;
    reis adjacentes sao posicao podre e nao disparam. Pecas
    cravadas so contam na linha da cravada, como nas outras
    ameacas; controlador rei, peao que chega a setima
    desobstruindo e promocao so por captura (casa da frente
    ocupada) seguem fora. Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``): captura
    do peao movido defendida, captura do peao da setima ou da
    deslizante, defesa nova do controlador ou da casa,
    controlador que foge ainda controlando a casa, contra-xeque
    e contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei,
    peao chegando a setima desobstruindo e promocao so por
    captura seguem sem preco. Custo: sem peao na setima o teste
    de bitboard encerra na hora; so deslizantes que ja atacam a
    origem sao examinadas, e as copias da posicao anterior e da
    promocao so sao pagas com a estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), peca movida que nao
        # e peao, promocao ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    # Geometria de peao sem en passant (Beta 177): avanco simples,
    # avanco duplo so da casa inicial ou captura diagonal comum.
    # A cadeia informa ``was_en_passant``; a posicao anterior,
    # conferida adiante com a estrutura completa, prova o resto
    # (destino vazio no avanco, peca adversaria na captura).
    if was_en_passant is True:
        return False
    forward = 1 if mover_is_white else -1
    file_delta = (chess.square_file(move.to_square)
                  - chess.square_file(move.from_square))
    rank_delta = (chess.square_rank(move.to_square)
                  - chess.square_rank(move.from_square))
    if not ((rank_delta == forward and abs(file_delta) <= 1)
            or (file_delta == 0 and rank_delta == 2 * forward
                and chess.square_rank(move.from_square)
                == (1 if mover_is_white else 6))):
        return False
    # Sem peao na setima nao ha casa de promocao para disputar:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado, mas a mesma
        # funcao serve para a movida, a deslizante e o controlador.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peao movido pendurado sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na desobstrucao da Beta 173.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    for pawn_square in board.pieces(chess.PAWN, mover):
        if (chess.square_rank(pawn_square) != seventh
                or pawn_square == move.to_square):
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 175.
            continue
        # Controlador unico efetivo da casa: com segundo
        # controlador, capturar ou bloquear com o primeiro nao
        # libera a promocao, e o segundo ainda defenderia quem
        # bloqueia da captura do rei. Rei controlador fica fora
        # (ver docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if len(controllers) != 1:
            continue
        controller_square = controllers[0]
        controller = board.piece_at(controller_square)
        if controller.piece_type == chess.KING:
            continue
        # O peao movido nao faz perna nenhuma: se ele ataca o
        # controlador ou defende a casa, e a Beta 167/171/175,
        # precificada antes na cadeia. E o peao da setima ja
        # estava la: peao que chega a setima desobstruindo segue
        # fora (a ameaca de promocao da Beta 152 cobre o caso em
        # que promover ja ganha).
        if ((controller_square in board.attacks(move.to_square)
                and effective(board, mover, move.to_square,
                              controller_square))
                or (promotion_square in board.attacks(move.to_square)
                    and effective(board, mover, move.to_square,
                                  promotion_square))):
            continue
        # Deslizante atras da origem: a linha dela, passando
        # pela origem que o peao movido desocupou, precisa
        # chegar ao controlador ou a casa de promocao vazia
        # antes de qualquer peca (inclusive a movida pousando
        # na linha, que continua bloqueando).
        for slider_square in board.attackers(mover,
                                             move.from_square):
            if slider_square == move.to_square:
                # O proprio peao movido atacando a origem nao e
                # a deslizante de tras: nada foi desobstruido.
                continue
            slider = board.piece_at(slider_square)
            if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                         chess.QUEEN):
                continue
            step_file = ((origin_file
                          > chess.square_file(slider_square))
                         - (origin_file
                            < chess.square_file(slider_square)))
            step_rank = ((origin_rank
                          > chess.square_rank(slider_square))
                         - (origin_rank
                            < chess.square_rank(slider_square)))
            file_to, rank_to = origin_file, origin_rank
            slider_attacks = False
            slider_defends = False
            while True:
                file_to += step_file
                rank_to += step_rank
                if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                    break
                square = chess.square(file_to, rank_to)
                if square == promotion_square:
                    # Casa vazia na linha aberta: a deslizante
                    # passou a defender a promocao.
                    slider_defends = True
                    break
                piece = board.piece_at(square)
                if piece is None:
                    continue
                if square == controller_square:
                    slider_attacks = True
                # Primeira peca da linha encerra: propria
                # (inclusive o peao movido pousando na linha) ou
                # outra adversaria nao e a perna nova.
                break
            if slider_attacks == slider_defends:
                continue
            leg_target = (controller_square if slider_attacks
                          else promotion_square)
            if not effective(board, mover, slider_square,
                             leg_target):
                continue
            # A outra perna e so do rei e o rei nao faz a perna
            # da deslizante: outra peca na outra perna e a
            # desobstrucao da Beta 173, ja precificada antes na
            # cadeia; rei ou terceira peca na perna da
            # deslizante e dilema que ja existia antes do lance.
            king_attacks = (
                controller_square in board.attacks(king_square))
            king_defends = (
                promotion_square in board.attacks(king_square))
            if slider_attacks:
                if not king_defends or king_attacks:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                # Capturar o controlador com a deslizante ganha
                # pelo menos um peao no SEE-lite: controlador
                # defendido demais simplesmente fica controlando
                # a casa.
                gain = _HEURISTIC_CP[controller.piece_type]
                if _recapture_possible(board, opponent,
                                       controller_square):
                    gain -= _HEURISTIC_CP[slider.piece_type]
                if gain < 100:
                    continue
            else:
                if not king_attacks or king_defends:
                    continue
                if any(square not in (slider_square, king_square)
                       and effective(board, mover, square,
                                     controller_square)
                       for square in board.attackers(
                           mover, controller_square)):
                    continue
                if any(square != slider_square
                       and effective(board, mover, square,
                                     promotion_square)
                       for square in board.attackers(
                           mover, promotion_square)):
                    continue
                # Quem captura o controlador e o rei: controlador
                # defendido nao pode ser capturado por ele, entao
                # simplesmente fica controlando a casa. Sem
                # defesa, o ganho e o controlador inteiro (pelo
                # menos um peao).
                if _recapture_possible(board, opponent,
                                       controller_square):
                    continue
                if _HEURISTIC_CP[controller.piece_type] < 100:
                    continue
            if not board.move_stack or board.peek() != move:
                # Sem o candidato no topo da pilha nao da para
                # provar que a peca movida estava na origem
                # bloqueando a linha: a cadeia sempre empilha o
                # candidato antes de perguntar.
                return False
            # Posicao anterior reconstruida uma unica vez: o
            # peao movido precisa estar na origem (bloqueando a
            # deslizante, que por isso nao fazia a perna) e a
            # deslizante precisa ja estar atras dela. A perna
            # do rei e adjacencia e ja estava posta: o rei nao
            # se moveu neste lance.
            before = board.copy()
            before.pop()
            origin = before.piece_at(move.from_square)
            behind = before.piece_at(slider_square)
            destination_before = before.piece_at(move.to_square)
            if (origin is None or origin.color != mover
                    or origin.piece_type != chess.PAWN
                    or behind is None or behind.color != mover
                    or behind.piece_type != slider.piece_type
                    or before.turn != mover
                    or before.is_en_passant(move)
                    or (abs(rank_delta) == 2
                        and before.piece_at(
                            move.from_square + 8 * forward)
                        is not None)
                    or (file_delta == 0
                        and destination_before is not None)
                    or (file_delta != 0
                        and (destination_before is None
                             or destination_before.color != opponent
                             or destination_before.piece_type
                             == chess.KING))):
                # Lance que nao corresponde a pilha (origem sem o
                # peao, deslizante trocada, en passant disfarcado
                # de captura comum, avanco para casa ocupada ou
                # captura de casa vazia/do rei): fora do
                # subconjunto seguro.
                return False
            # Promocao legal se o adversario passasse a vez:
            # peao cravado fora da coluna nao promove e fugir
            # com o controlador nao custa nada. Copia sem
            # historico, en passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == promotion_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False


def _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
        board, mover_is_white, move, was_en_passant=None) -> bool:
    """Beta 179: peao chegando a setima desobstruindo na defesa
    cruzada da promocao com o rei na outra perna?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado da Beta 178: la o peao movido
    desobstruia a deslizante, mas o peao da setima era outro, ja
    estava la; peao que chegava a setima desobstruindo ficava
    fora. Aqui o proprio peao que chega a setima (avanco da sexta
    ou captura comum da sexta) sai da frente de uma deslizante
    propria, que passa a atacar o unico controlador efetivo (sem
    o rei) da casa de promocao dele, enquanto o rei ja defendia
    essa casa. Exemplo: peao e6-e7 sai da fileira da torre h6,
    que passa a atacar o cavalo d6 unico controlador da casa e8
    defendida pelo rei f8 — o lance valia o material parado
    (280), embora ficar perdesse o controlador para a torre,
    bloquear e8 perdesse ele para o rei e fugir promovesse o
    peao. Nao duplica a ameaca de promocao da Beta 152: com
    controlador unico na casa, promover de imediato perde a dama
    para ele na conta daquela ameaca (ganho negativo), entao ela
    nao dispara neste subconjunto; e este gatilho e o ultimo da
    cadeia, precificado uma unica vez pelas respostas, sem somar
    premio nenhum por cima de outro gatilho. A orientacao
    espelhada da Beta 178 (deslizante defendendo a casa) e
    geometricamente impossivel aqui: a linha da deslizante pela
    origem, na sexta, ate a casa de promocao, na oitava e no
    maximo uma coluna ao lado, nao e linha de deslizante, e na
    mesma coluna o peao pousando na setima continua bloqueando.
    So dispara o subconjunto seguro: geometria de peao conferida
    (avanco ou captura diagonal comum da sexta, com a casa de
    destino coerente na posicao anterior; avanco duplo nao chega
    a setima e captura en passant pousa na sexta, fora daqui),
    controlador unico efetivo (segundo controlador mantem a casa
    e ainda defenderia quem bloqueia do rei), deslizante como
    unica peca atacando o controlador e rei sem atacar ele
    (dilema preexistente ou de outra peca nao e merito do
    candidato), nenhuma outra peca defendendo a casa, captura do
    controlador pela deslizante com ganho de pelo menos um peao
    (controlador defendido demais simplesmente fica controlando
    a casa), peao movido nao pendurado sem defesa, origem entre
    a deslizante e o controlador, peao da setima sendo o proprio
    movido e promocao legal se o adversario passasse a vez (peao
    cravado fora da coluna nao promove). Rei cravado nao existe
    e a perna dele e adjacencia, sem linha para bloquear; reis
    adjacentes sao posicao podre e nao disparam. Pecas cravadas
    so contam na linha da cravada, como nas outras ameacas;
    controlador rei e promocao so por captura (casa da frente
    ocupada) seguem fora. Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``): captura
    do peao que chegou defendida por outra peca, captura da
    deslizante, defesa nova do controlador ou da casa,
    controlador que foge ainda controlando a casa, contra-xeque
    e contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Limites documentados: controlador rei e
    promocao so por captura seguem sem preco. Custo: sem peao
    movido pousando na setima o teste encerra na hora; so
    deslizantes que ja atacam a origem sao examinadas, e as
    copias da posicao anterior e da promocao so sao pagas com a
    estrutura completa.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    seventh = 6 if mover_is_white else 1
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or chess.square_rank(move.to_square) != seventh
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), peca movida que nao
        # e peao chegando a setima, promocao ou xeque ja
        # precificado: sem ameaca silenciosa para afirmar.
        return False
    # Geometria de peao sem en passant: avanco simples ou captura
    # diagonal comum, sempre da sexta para a setima (avanco duplo
    # nao alcanca a setima). A cadeia informa ``was_en_passant``;
    # a posicao anterior, conferida adiante com a estrutura
    # completa, prova o resto (destino vazio no avanco, peca
    # adversaria na captura).
    if was_en_passant is True:
        return False
    forward = 1 if mover_is_white else -1
    file_delta = (chess.square_file(move.to_square)
                  - chess.square_file(move.from_square))
    rank_delta = (chess.square_rank(move.to_square)
                  - chess.square_rank(move.from_square))
    if not (rank_delta == forward and abs(file_delta) <= 1):
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado, mas a mesma
        # funcao serve para a movida, a deslizante e o controlador.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peao que chegou pendurado sem defesa cai na resposta e o
    # dilema nao consome tempo nenhum: fora do subconjunto
    # seguro, como na desobstrucao da Beta 178. (Com a perna do
    # rei posta ele defende o peao, mas a guarda vale para dado
    # podre e para a ordem das conferencias.)
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    pawn_square = move.to_square
    promotion_square = pawn_square + (8 if mover_is_white else -8)
    if board.piece_at(promotion_square) is not None:
        # Casa da frente ocupada: promocao so por captura segue
        # sem preco, como nas Betas 165 a 178.
        return False
    # Controlador unico efetivo da casa: com segundo controlador,
    # capturar ou bloquear com o primeiro nao libera a promocao,
    # e o segundo ainda defenderia quem bloqueia da captura do
    # rei. Rei controlador fica fora (ver docstring). E e ele que
    # impede a duplicacao com a Beta 152: promover de imediato
    # perderia a dama para esse controlador na conta dela.
    controllers = [square for square in board.attackers(
        opponent, promotion_square)
        if effective(board, opponent, square, promotion_square)]
    if len(controllers) != 1:
        return False
    controller_square = controllers[0]
    controller = board.piece_at(controller_square)
    if controller.piece_type == chess.KING:
        return False
    # O peao que chegou nao faz perna nenhuma alem de ser o peao
    # da setima: se ele ataca o controlador, a perna e dele, nao
    # da deslizante desobstruida.
    if (controller_square in board.attacks(move.to_square)
            and effective(board, mover, move.to_square,
                          controller_square)):
        return False
    origin_file = chess.square_file(move.from_square)
    origin_rank = chess.square_rank(move.from_square)
    # Deslizante atras da origem: a linha dela, passando pela
    # origem que o peao desocupou ao chegar a setima, precisa
    # chegar ao controlador antes de qualquer peca (inclusive o
    # proprio peao pousando na linha, que continua bloqueando).
    for slider_square in board.attackers(mover, move.from_square):
        if slider_square == move.to_square:
            # O proprio peao movido atacando a origem nao e a
            # deslizante de tras: nada foi desobstruido.
            continue
        slider = board.piece_at(slider_square)
        if slider.piece_type not in (chess.BISHOP, chess.ROOK,
                                     chess.QUEEN):
            continue
        step_file = ((origin_file
                      > chess.square_file(slider_square))
                     - (origin_file
                        < chess.square_file(slider_square)))
        step_rank = ((origin_rank
                      > chess.square_rank(slider_square))
                     - (origin_rank
                        < chess.square_rank(slider_square)))
        file_to, rank_to = origin_file, origin_rank
        slider_attacks = False
        while True:
            file_to += step_file
            rank_to += step_rank
            if not (0 <= file_to < 8 and 0 <= rank_to < 8):
                break
            square = chess.square(file_to, rank_to)
            piece = board.piece_at(square)
            if piece is None:
                continue
            if square == controller_square:
                slider_attacks = True
            # Primeira peca da linha encerra: propria (inclusive
            # o peao que chegou pousando na linha) ou outra
            # adversaria nao e a perna nova.
            break
        if not slider_attacks:
            continue
        if not effective(board, mover, slider_square,
                         controller_square):
            continue
        # A outra perna e so do rei e o rei nao ataca o
        # controlador: outra peca defendendo a casa ou atacando
        # o controlador e dilema de outra peca ou preexistente,
        # sem merito deste lance (e a Beta 173/178 ja precifica
        # os casos dela antes na cadeia).
        king_attacks = (
            controller_square in board.attacks(king_square))
        king_defends = (
            promotion_square in board.attacks(king_square))
        if not king_defends or king_attacks:
            continue
        if any(square != king_square
               and effective(board, mover, square,
                             promotion_square)
               for square in board.attackers(
                   mover, promotion_square)):
            continue
        if any(square != slider_square
               and effective(board, mover, square,
                             controller_square)
               for square in board.attackers(
                   mover, controller_square)):
            continue
        # Capturar o controlador com a deslizante ganha pelo
        # menos um peao no SEE-lite: controlador defendido demais
        # simplesmente fica controlando a casa.
        gain = _HEURISTIC_CP[controller.piece_type]
        if _recapture_possible(board, opponent, controller_square):
            gain -= _HEURISTIC_CP[slider.piece_type]
        if gain < 100:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que o peao estava na origem bloqueando a linha: a
            # cadeia sempre empilha o candidato antes de
            # perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: o peao
        # precisa estar na origem, na sexta (bloqueando a
        # deslizante, que por isso nao atacava o controlador), e
        # a deslizante precisa ja estar atras dela. A perna do
        # rei e adjacencia e ja estava posta: o rei nao se moveu
        # neste lance.
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        behind = before.piece_at(slider_square)
        destination_before = before.piece_at(move.to_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != chess.PAWN
                or behind is None or behind.color != mover
                or behind.piece_type != slider.piece_type
                or before.turn != mover
                or before.is_en_passant(move)
                or (file_delta == 0
                    and destination_before is not None)
                or (file_delta != 0
                    and (destination_before is None
                         or destination_before.color != opponent
                         or destination_before.piece_type
                         == chess.KING))):
            # Lance que nao corresponde a pilha (origem sem o
            # peao, deslizante trocada, en passant disfarcado de
            # captura comum, avanco para casa ocupada ou captura
            # de casa vazia/do rei): fora do subconjunto seguro.
            return False
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_king_controller_defense_threat(
        board, mover_is_white, move) -> bool:
    """Beta 180: defesa nova da casa de promocao com o rei
    adversario como unico controlador?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 165 a 179: controlador rei
    ficava fora de toda a familia da promocao, porque atacar o
    controlador seria xeque e capturar ele nao existe. Mas com o
    rei como unico controlador efetivo da casa de promocao de um
    peao ja na setima, uma perna so basta: a peca movida passa a
    defender a casa, e o rei nao captura a dama promovida em casa
    defendida, nao bloqueia a casa (bloquear e entrar nela,
    defendida) e nao captura o peao defendido. Exemplo: bispo
    c2-a4 passa a defender e8, casa do peao e7 controlada so pelo
    rei f7 e com o peao defendido pelo rei d6 — o lance valia o
    material parado (430), embora toda resposta legal do rei
    promovesse o peao; cavalo d5-c7 defendendo e8 idem (420), e
    captura pousando na defesa idem. Nao duplica a ameaca de
    promocao da Beta 152 (la o peao chega a setima neste lance;
    aqui o peao ja estava la e quem se move e o defensor), nem a
    defesa cruzada das Betas 171 a 179 (la o controlador nao e o
    rei e as duas pernas sao necessarias; aqui a perna de ataque
    ao controlador e impossivel e desnecessaria). So dispara o
    subconjunto seguro: controlador unico efetivo sendo o rei
    adversario (segundo controlador capturaria a dama promovida
    ou defenderia quem bloqueia), peca movida como unica
    defensora efetiva da casa e com a defesa nova neste lance
    (outra defensora ou defesa preexistente e promocao que ja
    era imparavel, sem merito do candidato; defesa nova por
    desobstrucao de terceira peca segue fora), peca movida e
    peao da setima nao pendurados sem defesa (caem na resposta e
    o dilema some; rei nao captura peao defendido, mas outra
    peca capturando o peao e a ameaca paravel precificada),
    estrutura ja posta na posicao anterior (peao na setima, casa
    vazia e rei unico controlador tambem antes — capturar o
    segundo controlador pousando na defesa segue fora) e
    promocao legal se o adversario passasse a vez (peao cravado
    fora da coluna nao promove). Pecas cravadas so contam
    defendendo na linha da cravada, como nas outras ameacas;
    rei ou peao como peca movida (roque, en passant e a
    promocao da Beta 152), controlador que nao e rei com uma
    perna so e promocao so por captura (casa da frente ocupada)
    seguem fora. Reis adjacentes sao posicao podre e nao
    disparam. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): captura do peao
    defendida por outra peca, captura da defensora defendida,
    bloqueio defendido da casa, segundo controlador novo,
    contra-xeque e contra-captura entram na pior resposta, entao
    ameaca paravel nao infla. Limites documentados: defesa nova
    por desobstrucao, captura do segundo controlador e promocao
    so por captura seguem sem preco (o rei movido defendendo a
    casa entrou na Beta 181 e o peao movido na Beta 182, em
    gatilhos proprios depois deste). Custo: sem peao
    na setima o teste de bitboard encerra na hora; a copia da
    posicao anterior so e paga com a estrutura completa, e a da
    promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido ou
        # xeque ja precificado: sem ameaca silenciosa para
        # afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para defender:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peca movida pendurada sem defesa cai na resposta e a
    # defesa da casa some junto: fora do subconjunto seguro,
    # como na defesa cruzada da Beta 171.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 179.
            continue
        # Controlador unico efetivo sendo o rei adversario: com
        # segundo controlador, a dama promovida cai para ele ou
        # quem bloqueia a casa fica defendido; controlador que
        # nao e rei com uma perna so segue fora (ver docstring).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if controllers != [opponent_king_square]:
            continue
        # A peca movida e a unica defensora efetiva da casa:
        # outra defensora e promocao que ja era imparavel antes
        # do candidato (o rei ja nao capturava a dama), sem
        # merito deste lance.
        defenders = [square for square in board.attackers(
            mover, promotion_square)
            if effective(board, mover, square, promotion_square)]
        if defenders != [move.to_square]:
            continue
        # Peao pendurado sem defesa cai na resposta (o rei
        # controlador ataca o peao na geometria comum) e o
        # dilema nao consome tempo nenhum.
        if (any(effective(board, opponent, square, pawn_square)
                for square in board.attackers(opponent,
                                              pawn_square))
                and not _recapture_possible(board, mover,
                                            pawn_square)):
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a defesa e nova neste lance: a cadeia sempre
            # empilha o candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: a peca
        # movida precisa estar na origem ainda sem defender a
        # casa (defesa preexistente nao e merito do candidato),
        # e a estrutura precisa ja estar posta (peao na setima,
        # casa vazia, rei unico controlador tambem antes).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        pawn_before = before.piece_at(pawn_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN
                or before.piece_at(promotion_square) is not None
                or before.turn != mover):
            # Lance que nao corresponde a pilha: fora do
            # subconjunto seguro.
            return False
        if (promotion_square in before.attacks(move.from_square)
                and effective(before, mover, move.from_square,
                              promotion_square)):
            continue
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if controllers_before != [opponent_king_square]:
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o rei
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_king_controller_king_defense_threat(
        board, mover_is_white, move) -> bool:
    """Beta 181: rei movido defendendo a casa de promocao com o
    rei adversario como unico controlador?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era parte do limite documentado da Beta 180 (rei ou peao
    movido defendendo a casa seguia fora): la a peca movida que
    passa a defender a casa do peao ja na setima nao podia ser o
    rei. Mas o rei e a defensora mais segura de todas: nao pode
    ser capturado, nao fica cravado e, vizinho da casa de
    promocao, defende tambem o peao da setima. Exemplo: rei
    d6-d7 passa a defender e8, casa do peao e7 controlada so pelo
    rei f7 — o lance valia o material parado (430 com bispo c2,
    100 so com rei e peao), embora o rei adversario nao capture a
    dama promovida em casa defendida, nao bloqueie a casa
    defendida e nao capture o peao defendido pelo rei; rei c8-d8
    defendendo e8 idem, e captura do rei pousando na defesa
    idem. Nao duplica a ameaca de promocao da Beta 152 (la o peao
    chega a setima neste lance; aqui o peao ja estava la e quem
    se move e o rei), nem a Beta 180 (la a defensora movida nao
    e o rei; este gatilho roda depois dela, so para o rei
    movido). So dispara o subconjunto seguro: controlador unico
    efetivo sendo o rei adversario antes e depois (segundo
    controlador capturaria a dama promovida ou defenderia quem
    bloqueia; capturar o segundo controlador pousando na defesa
    segue fora), rei movido como unico defensor efetivo da casa
    e com a defesa nova neste lance (outra defensora antes ou
    depois, ou defesa preexistente do rei, e promocao que ja era
    imparavel, sem merito do candidato), estrutura ja posta na
    posicao anterior (peao na setima e casa vazia tambem antes)
    e promocao legal se o adversario passasse a vez (peao
    cravado fora da coluna nao promove — o rei vizinho pode ser
    justamente quem esta atras do peao na linha da cravada).
    Roque nao entra (o rei anda uma casa so; geometricamente o
    roque nem pousa vizinho da casa de promocao propria), defesa
    nova por desobstrucao e promocao so por captura (casa da
    frente ocupada) seguem fora (o peao movido defendendo a casa
    entrou na Beta 182, em gatilho proprio depois deste). Reis
    adjacentes, rei duplicado/ausente e
    lance que nao corresponde a pilha sao posicao podre e nao
    disparam. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): captura do peao por peca
    defendida, segundo controlador novo, bloqueio defendido da
    casa, contra-xeque que afasta o rei defensor e
    contra-captura entram na pior resposta, entao ameaca
    paravel nao infla. Custo: sem peao na setima o teste de
    bitboard encerra na hora; a copia da posicao anterior so e
    paga com a estrutura completa, e a da promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.KING
            or move.promotion is not None
            # Roque anda duas colunas e nao e a defesa de uma
            # casa so deste gatilho; rei de verdade anda uma.
            or abs(chess.square_file(move.to_square)
                   - chess.square_file(move.from_square)) > 1
            or abs(chess.square_rank(move.to_square)
                   - chess.square_rank(move.from_square)) > 1
            or board.turn != opponent or board.is_check()
            or king_square != move.to_square
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), peca movida que nao
        # e o rei ou xeque ja precificado: sem ameaca silenciosa
        # para afirmar.
        return False
    # Sem peao na setima nao ha casa de promocao para defender:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: qual rei defende a casa
        # nao e afirmavel.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148). O rei nunca esta cravado; a regra vale para
        # os outros controladores/defensores da casa.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 180.
            continue
        # Controlador unico efetivo sendo o rei adversario: com
        # segundo controlador, a dama promovida cai para ele ou
        # quem bloqueia a casa fica defendido; controlador que
        # nao e rei com uma perna so segue fora (ver Beta 180).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if controllers != [opponent_king_square]:
            continue
        # O rei movido e o unico defensor efetivo da casa: outra
        # defensora e promocao que ja era imparavel antes do
        # candidato (o rei adversario ja nao capturava a dama),
        # sem merito deste lance.
        defenders = [square for square in board.attackers(
            mover, promotion_square)
            if effective(board, mover, square, promotion_square)]
        if defenders != [move.to_square]:
            continue
        # Peao pendurado sem defesa cai na resposta e o dilema
        # nao consome tempo nenhum. Vizinho da casa de promocao,
        # o rei defende tambem o peao, entao na pratica quem
        # decide e a precificacao (captura do peao por peca
        # defendida entra na pior resposta); a guarda fica como
        # nas Betas 165 a 180, por seguranca em posicao podre.
        if (any(effective(board, opponent, square, pawn_square)
                for square in board.attackers(opponent,
                                              pawn_square))
                and not _recapture_possible(board, mover,
                                            pawn_square)):
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # que a defesa e nova neste lance: a cadeia sempre
            # empilha o candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: o rei
        # precisa estar na origem ainda sem defender a casa
        # (defesa preexistente nao e merito do candidato), sem
        # outra defensora da casa, e a estrutura precisa ja estar
        # posta (peao na setima, casa vazia, rei adversario unico
        # controlador tambem antes — capturar o segundo
        # controlador pousando na defesa segue fora).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        destination_before = before.piece_at(move.to_square)
        pawn_before = before.piece_at(pawn_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != chess.KING
                or (destination_before is not None
                    and (destination_before.color != opponent
                         or destination_before.piece_type
                         == chess.KING))
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN
                or before.piece_at(promotion_square) is not None
                or before.turn != mover):
            # Lance que nao corresponde a pilha (origem sem o rei,
            # captura de peca propria/do rei adversario): fora do
            # subconjunto seguro.
            return False
        defenders_before = [
            square for square in before.attackers(
                mover, promotion_square)
            if effective(before, mover, square, promotion_square)]
        if defenders_before:
            continue
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if controllers_before != [opponent_king_square]:
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o rei
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False

def _quiet_promotion_king_controller_pawn_defense_threat(
        board, mover_is_white, move) -> bool:
    """Beta 182: peao movido defendendo a casa de promocao com o
    rei adversario como unico controlador?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 180/181 (peao movido
    defendendo a casa seguia fora, pois o defensor peao estaria
    ele mesmo na setima, territorio da Beta 152). Mas nem sempre
    a Beta 152 precifica: ela so dispara quando a promocao do
    proprio peao movido ja ganharia pelo menos um peao, e ha o
    caso em que a promocao dele esta parada (casa dele controlada
    com recaptura, por exemplo cavalo controlando d8) e mesmo
    assim o lance destrava a promocao do peao vizinho que ja
    estava na setima. Exemplo: peao c6 captura d7 e passa a
    defender e8, casa do peao e7 controlada so pelo rei f7 e com
    o peao e7 defendido pelo rei d6 — o lance valia o material
    parado (210), embora o rei adversario nao capture a dama
    promovida em casa defendida pelo peao, nao bloqueie a casa
    defendida e nao capture o peao defendido; avanco d6-d7
    defendendo e8 com a promocao propria d8 controlada pelo
    cavalo e6 e o peao e7 defendido pelo bispo b4 idem (210).
    Nao duplica a Beta 152 (guarda
    explicita: se a promocao do peao movido ja ganhava, quem
    precifica e ela), nem as Betas 180/181 (la a defensora
    movida nao e o peao; este gatilho roda depois delas, so para
    o peao movido). So dispara o subconjunto seguro: controlador
    unico efetivo sendo o rei adversario antes e depois (segundo
    controlador capturaria a dama promovida ou defenderia quem
    bloqueia; capturar o segundo controlador pousando na defesa
    segue fora), peao movido como unico defensor efetivo da casa
    (outra defensora antes ou depois e promocao que ja era
    imparavel, sem merito do candidato; a defesa do peao e
    sempre nova, pois da sexta ele nao alcanca a oitava), peao
    movido e peao da setima nao pendurados sem defesa (caem na
    resposta e o dilema some), estrutura ja posta na posicao
    anterior (peao vizinho na setima e casa vazia tambem antes)
    e promocao do peao vizinho legal se o adversario passasse a
    vez (peao cravado fora da coluna nao promove). Peao defensor
    cravado so conta defendendo na linha da cravada, como nas
    outras ameacas. Defesa nova por desobstrucao de terceira
    peca, captura do segundo controlador e promocao so por
    captura (casa da frente ocupada) seguem fora; en passant
    pousa na sexta e nunca defende a oitava. Reis adjacentes,
    rei duplicado/ausente e lance que nao corresponde a pilha
    sao posicao podre e nao disparam. Quem decide o valor real e
    a precificacao por respostas (``_quiet_threat_value``):
    captura do peao vizinho por peca defendida, captura do peao
    defensor, segundo controlador novo, bloqueio defendido da
    casa, contra-xeque e contra-captura entram na pior resposta,
    entao ameaca paravel nao infla. Custo: sem peao na setima o
    teste de bitboard encerra na hora; a copia da posicao
    anterior so e paga com a estrutura completa, e a da promocao
    so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    seventh = 6 if mover_is_white else 1
    sixth = 5 if mover_is_white else 2
    if (moved is None or moved.color != mover
            or moved.piece_type != chess.PAWN
            or move.promotion is not None
            # Peao que defende a oitava pousou na setima vindo da
            # sexta, avancando ou capturando uma coluna so; en
            # passant pousa na sexta e roque nem e peao.
            or chess.square_rank(move.to_square) != seventh
            or chess.square_rank(move.from_square) != sixth
            or abs(chess.square_file(move.to_square)
                   - chess.square_file(move.from_square)) > 1
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), peca movida que nao
        # e o peao da setima ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: qual rei controla a casa
        # nao e afirmavel.
        return False
    # Sem outro peao na setima nao ha casa de promocao vizinha
    # para defender: o bitboard encerra o caso comum. O peao
    # movido sozinho na setima e territorio da Beta 152.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not (board.pieces_mask(chess.PAWN, mover) & seventh_mask
            & ~chess.BB_SQUARES[move.to_square]):
        return False
    if _quiet_promotion_threat(board, mover_is_white, move):
        # A promocao do proprio peao movido ja ganhava: quem
        # precifica e a Beta 152, sem duplicar o premio aqui.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Peao defensor pendurado sem defesa cai na resposta e a
    # defesa da casa some junto: fora do subconjunto seguro,
    # como na Beta 180.
    if (any(effective(board, opponent, square, move.to_square)
            for square in board.attackers(opponent, move.to_square))
            and not _recapture_possible(board, mover,
                                        move.to_square)):
        return False
    for pawn_square in board.pieces(chess.PAWN, mover):
        if (chess.square_rank(pawn_square) != seventh
                or pawn_square == move.to_square):
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 165 a 181.
            continue
        # Controlador unico efetivo sendo o rei adversario: com
        # segundo controlador, a dama promovida cai para ele ou
        # quem bloqueia a casa fica defendido; controlador que
        # nao e rei com uma perna so segue fora (ver Beta 180).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if controllers != [opponent_king_square]:
            continue
        # O peao movido e o unico defensor efetivo da casa: outra
        # defensora e promocao que ja era imparavel antes do
        # candidato (o rei adversario ja nao capturava a dama),
        # sem merito deste lance.
        defenders = [square for square in board.attackers(
            mover, promotion_square)
            if effective(board, mover, square, promotion_square)]
        if defenders != [move.to_square]:
            continue
        # Peao vizinho pendurado sem defesa cai na resposta (o
        # rei controlador ataca o peao na geometria comum) e o
        # dilema nao consome tempo nenhum.
        if (any(effective(board, opponent, square, pawn_square)
                for square in board.attackers(opponent,
                                              pawn_square))
                and not _recapture_possible(board, mover,
                                            pawn_square)):
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # a estrutura anterior: a cadeia sempre empilha o
            # candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: o peao
        # precisa estar na origem, o destino precisa combinar com
        # avanco (casa vazia) ou captura (peca adversaria que nao
        # e o rei), sem outra defensora da casa, e a estrutura
        # precisa ja estar posta (peao vizinho na setima, casa
        # vazia, rei adversario unico controlador tambem antes —
        # capturar o segundo controlador pousando na defesa segue
        # fora).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        destination_before = before.piece_at(move.to_square)
        pawn_before = before.piece_at(pawn_square)
        file_delta = abs(chess.square_file(move.to_square)
                         - chess.square_file(move.from_square))
        if (origin is None or origin.color != mover
                or origin.piece_type != chess.PAWN
                or before.is_en_passant(move)
                or (file_delta == 0
                    and destination_before is not None)
                or (file_delta != 0
                    and (destination_before is None
                         or destination_before.color != opponent
                         or destination_before.piece_type
                         == chess.KING))
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN
                or before.piece_at(promotion_square) is not None
                or before.turn != mover):
            # Lance que nao corresponde a pilha (origem sem o
            # peao, en passant disfarcado, avanco para casa
            # ocupada ou captura de casa vazia/do rei): fora do
            # subconjunto seguro.
            return False
        defenders_before = [
            square for square in before.attackers(
                mover, promotion_square)
            if effective(before, mover, square, promotion_square)]
        if defenders_before:
            continue
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if controllers_before != [opponent_king_square]:
            continue
        # Promocao do peao vizinho legal se o adversario passasse
        # a vez: peao cravado fora da coluna nao promove e fugir
        # com o rei controlador nao custa nada. Copia sem
        # historico, en passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_king_controller_discovered_defense_threat(
        board, mover_is_white, move) -> bool:
    """Beta 183: defesa descoberta da casa de promocao com o
    rei adversario como unico controlador?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 180 a 182 (defesa nova por
    desobstrucao de terceira peca seguia fora): nas tres, quem
    passa a defender a casa e a propria peca movida; aqui quem
    defende e uma terceira peca deslizante cuja linha para a
    casa estava fechada pela peca que se moveu. Exemplo: torre
    c6 sai da diagonal a4-e8 e o bispo a4 passa a defender e8,
    casa do peao e7 controlada so pelo rei f7 e com o peao
    defendido pelo rei d6 — o lance valia o material parado
    (930), embora o rei adversario nao capture a dama promovida
    em casa defendida pelo bispo, nao bloqueie a casa defendida
    e nao capture o peao defendido; cavalo c6-b8 desobstruindo
    o mesmo bispo idem (750), e torre desobstruindo a defesa de
    outra torre pela oitava idem. Nao duplica as Betas 180 a 182
    (la a defensora e a peca movida, com tetos proprios
    anteriores na cadeia; aqui a defensora nao se moveu) nem a
    ameaca de promocao da Beta 152 (la o peao chega a setima
    neste lance; aqui o peao ja estava la e quem se move e a
    peca que fechava a linha). So dispara o subconjunto seguro:
    controlador unico efetivo sendo o rei adversario antes e
    depois (segundo controlador capturaria a dama promovida ou
    defenderia quem bloqueia; capturar o segundo controlador
    desobstruindo segue fora), defensora unica efetiva depois
    do lance e nenhuma antes (defesa preexistente e promocao
    que ja era imparavel, sem merito do candidato), defensora
    deslizante que nao se moveu, origem da peca movida
    estritamente entre a defensora e a casa de promocao (a
    desobstrucao e o merito do lance), defensora e peao da
    setima nao pendurados sem defesa (caem na resposta e o
    dilema some), estrutura ja posta na posicao anterior
    (peao na setima e casa vazia tambem antes) e promocao legal
    se o adversario passasse a vez (peao cravado fora da coluna
    nao promove). A peca movida pode ser qualquer tipo (a
    defesa nao depende dela depois do lance) e pode capturar
    pousando fora da linha, mas roque e en passant seguem fora
    (movem duas pecas ou tiram uma terceira da linha, outro
    mecanismo). Pecas cravadas so contam defendendo na linha
    da cravada, como nas outras ameacas. Reis adjacentes, rei
    duplicado/ausente e lance que nao corresponde a pilha sao
    posicao podre e nao disparam. Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``):
    captura da defensora defendida, captura do peao por peca
    defendida, segundo controlador novo, bloqueio defendido da
    casa, contra-xeque e contra-captura entram na pior resposta,
    entao ameaca paravel nao infla. Custo: sem peao na setima o
    teste de bitboard encerra na hora; a copia da posicao
    anterior so e paga com a estrutura completa, e a da promocao
    so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), roque/en passant
        # ou xeque ja precificado: sem ameaca silenciosa para
        # afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: qual rei controla a casa
        # nao e afirmavel.
        return False
    # Sem peao na setima nao ha casa de promocao para defender:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 180 a 182.
            continue
        # Controlador unico efetivo sendo o rei adversario: com
        # segundo controlador, a dama promovida cai para ele ou
        # quem bloqueia a casa fica defendido; controlador que
        # nao e rei com uma perna so segue fora (ver Beta 180).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if controllers != [opponent_king_square]:
            continue
        # A defensora unica efetiva depois do lance: outra
        # defensora e promocao que ja era imparavel (o rei ja
        # nao capturava a dama), sem merito do candidato; a
        # defensora precisa ser deslizante e nao pode ser a
        # peca movida (essa e o territorio das Betas 180 a 182).
        defenders = [square for square in board.attackers(
            mover, promotion_square)
            if effective(board, mover, square, promotion_square)]
        if len(defenders) != 1:
            continue
        defender_square = defenders[0]
        defender = board.piece_at(defender_square)
        if (defender is None or defender.color != mover
                or defender.piece_type not in (
                    chess.BISHOP, chess.ROOK, chess.QUEEN)
                or defender_square in (move.from_square,
                                       move.to_square)):
            continue
        # Defensora pendurada sem defesa cai na resposta e a
        # defesa da casa some junto: fora do subconjunto seguro,
        # como na Beta 180.
        if (any(effective(board, opponent, square, defender_square)
                for square in board.attackers(opponent,
                                              defender_square))
                and not _recapture_possible(board, mover,
                                            defender_square)):
            continue
        # Peao pendurado sem defesa cai na resposta (o rei
        # controlador ataca o peao na geometria comum) e o
        # dilema nao consome tempo nenhum.
        if (any(effective(board, opponent, square, pawn_square)
                for square in board.attackers(opponent,
                                              pawn_square))
                and not _recapture_possible(board, mover,
                                            pawn_square)):
            continue
        # A origem precisa estar estritamente entre a defensora
        # e a casa de promocao, na mesma linha (coluna, fileira
        # ou diagonal): e a peca que fechava a linha, e tira-la
        # dela e o merito do lance. Destino que segue fechando
        # a linha nao defende (a defensora nao atacaria a casa)
        # e ja caiu no teste de defensora unica acima.
        delta_file = (chess.square_file(promotion_square)
                      - chess.square_file(defender_square))
        delta_rank = (chess.square_rank(promotion_square)
                      - chess.square_rank(defender_square))
        if delta_file != 0 and delta_rank != 0 \
                and abs(delta_file) != abs(delta_rank):
            continue
        distance = max(abs(delta_file), abs(delta_rank))
        if distance < 2:
            continue
        step_file = (delta_file // distance if delta_file else 0)
        step_rank = (delta_rank // distance if delta_rank else 0)
        between = [chess.square(
            chess.square_file(defender_square) + step_file * k,
            chess.square_rank(defender_square) + step_rank * k)
            for k in range(1, distance)]
        if move.from_square not in between:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # a estrutura anterior: a cadeia sempre empilha o
            # candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: a peca
        # movida precisa estar na origem, o destino precisa
        # combinar com casa vazia ou captura de peca adversaria
        # que nao e o rei, a defensora precisa estar na mesma
        # casa com o mesmo tipo, nenhuma defensora efetiva da
        # casa antes (defesa preexistente nao e merito do
        # candidato) e a estrutura precisa ja estar posta
        # (peao na setima, casa vazia, rei adversario unico
        # controlador tambem antes — capturar o segundo
        # controlador desobstruindo segue fora).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        destination_before = before.piece_at(move.to_square)
        pawn_before = before.piece_at(pawn_square)
        defender_before = before.piece_at(defender_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type
                or (destination_before is not None
                    and (destination_before.color != opponent
                         or destination_before.piece_type
                         == chess.KING))
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN
                or defender_before is None
                or defender_before.color != mover
                or defender_before.piece_type != defender.piece_type
                or before.piece_at(promotion_square) is not None
                or before.turn != mover):
            # Lance que nao corresponde a pilha (origem sem a
            # peca, captura da propria peca ou do rei): fora do
            # subconjunto seguro.
            return False
        defenders_before = [
            square for square in before.attackers(
                mover, promotion_square)
            if effective(before, mover, square, promotion_square)]
        if defenders_before:
            continue
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if controllers_before != [opponent_king_square]:
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o rei
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_king_controller_discovered_capture_threat(
        board, mover_is_white, move) -> bool:
    """Beta 184: defesa descoberta da casa de promocao
    capturando o segundo controlador (rei unico)?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado da Beta 183 (capturar o segundo
    controlador desobstruindo seguia fora): la os controladores
    da casa antes do lance eram so o rei adversario; aqui eram
    o rei adversario e mais um, e o lance captura exatamente
    esse segundo controlador ao sair da linha da defensora.
    Exemplo: cavalo c6 captura a torre b8, segundo controlador
    de e8 ao lado do rei f7, e o bispo a4 passa a ser o unico
    defensor efetivo da casa do peao e7, com o peao defendido
    pela dama e4 — o lance valia so a materialidade da captura
    (1650), embora o rei adversario nao
    capture a dama promovida em casa defendida pelo bispo,
    nao bloqueie a casa defendida e nao capture o peao
    defendido; espelho das pretas idem. Nao duplica a Beta 183
    (la nao ha captura de controlador: antes so o rei
    controlava a casa), nem as Betas 180 a 182 (la a defensora
    e a peca movida), nem a remocao do controlador da Beta 168
    (la a capturada e a unica controladora antes; aqui sobra
    o rei controlando), nem a ameaca de promocao da Beta 152
    (o peao ja estava na setima). So dispara o subconjunto
    seguro: controladores efetivos antes exatamente {rei
    adversario, casa da capturada} e depois so o rei,
    capturada adversaria que nao e o rei (destino vazio antes
    — en passant — ou peca que nao controlava a casa ficam
    fora), defensora unica efetiva depois e nenhuma antes,
    defensora deslizante que nao se moveu, origem da movida
    estritamente entre a defensora e a casa, defensora e peao
    nao pendurados sem defesa, estrutura ja posta na posicao
    anterior e promocao legal se o adversario passasse a vez.
    A peca movida pode ser qualquer tipo (a defesa nao depende
    dela depois do lance), mas roque e en passant seguem fora.
    Pecas cravadas so contam na linha da cravada, como nas
    outras ameacas. Reis adjacentes, duplicados ou ausentes e
    lance que nao corresponde a pilha nao disparam. Quem
    decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``), entao ameaca paravel nao infla.
    Custo: sem peao na setima o teste de bitboard encerra na
    hora; a copia da posicao anterior so e paga com a
    estrutura completa, e a da promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), roque/en passant
        # ou xeque ja precificado: sem ameaca silenciosa para
        # afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: qual rei controla a casa
        # nao e afirmavel.
        return False
    # Sem peao na setima nao ha casa de promocao para defender:
    # o bitboard encerra o caso comum sem varrer peca nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        promotion_square = pawn_square + (8 if mover_is_white
                                          else -8)
        if board.piece_at(promotion_square) is not None:
            # Casa da frente ocupada: promocao so por captura
            # segue sem preco, como nas Betas 180 a 182.
            continue
        # Controlador unico efetivo sendo o rei adversario: com
        # segundo controlador, a dama promovida cai para ele ou
        # quem bloqueia a casa fica defendido; controlador que
        # nao e rei com uma perna so segue fora (ver Beta 180).
        controllers = [square for square in board.attackers(
            opponent, promotion_square)
            if effective(board, opponent, square, promotion_square)]
        if controllers != [opponent_king_square]:
            continue
        # A defensora unica efetiva depois do lance: outra
        # defensora e promocao que ja era imparavel (o rei ja
        # nao capturava a dama), sem merito do candidato; a
        # defensora precisa ser deslizante e nao pode ser a
        # peca movida (essa e o territorio das Betas 180 a 182).
        defenders = [square for square in board.attackers(
            mover, promotion_square)
            if effective(board, mover, square, promotion_square)]
        if len(defenders) != 1:
            continue
        defender_square = defenders[0]
        defender = board.piece_at(defender_square)
        if (defender is None or defender.color != mover
                or defender.piece_type not in (
                    chess.BISHOP, chess.ROOK, chess.QUEEN)
                or defender_square in (move.from_square,
                                       move.to_square)):
            continue
        # Defensora pendurada sem defesa cai na resposta e a
        # defesa da casa some junto: fora do subconjunto seguro,
        # como na Beta 180.
        if (any(effective(board, opponent, square, defender_square)
                for square in board.attackers(opponent,
                                              defender_square))
                and not _recapture_possible(board, mover,
                                            defender_square)):
            continue
        # Peao pendurado sem defesa cai na resposta (o rei
        # controlador ataca o peao na geometria comum) e o
        # dilema nao consome tempo nenhum.
        if (any(effective(board, opponent, square, pawn_square)
                for square in board.attackers(opponent,
                                              pawn_square))
                and not _recapture_possible(board, mover,
                                            pawn_square)):
            continue
        # A origem precisa estar estritamente entre a defensora
        # e a casa de promocao, na mesma linha (coluna, fileira
        # ou diagonal): e a peca que fechava a linha, e tira-la
        # dela e o merito do lance. Destino que segue fechando
        # a linha nao defende (a defensora nao atacaria a casa)
        # e ja caiu no teste de defensora unica acima.
        delta_file = (chess.square_file(promotion_square)
                      - chess.square_file(defender_square))
        delta_rank = (chess.square_rank(promotion_square)
                      - chess.square_rank(defender_square))
        if delta_file != 0 and delta_rank != 0 \
                and abs(delta_file) != abs(delta_rank):
            continue
        distance = max(abs(delta_file), abs(delta_rank))
        if distance < 2:
            continue
        step_file = (delta_file // distance if delta_file else 0)
        step_rank = (delta_rank // distance if delta_rank else 0)
        between = [chess.square(
            chess.square_file(defender_square) + step_file * k,
            chess.square_rank(defender_square) + step_rank * k)
            for k in range(1, distance)]
        if move.from_square not in between:
            continue
        if not board.move_stack or board.peek() != move:
            # Sem o candidato no topo da pilha nao da para provar
            # a estrutura anterior: a cadeia sempre empilha o
            # candidato antes de perguntar.
            return False
        # Posicao anterior reconstruida uma unica vez: a peca
        # movida precisa estar na origem, o destino precisa ser
        # a captura da peca adversaria que nao e o rei (o
        # segundo controlador, conferido logo abaixo), a
        # defensora precisa estar na mesma
        # casa com o mesmo tipo, nenhuma defensora efetiva da
        # casa antes (defesa preexistente nao e merito do
        # candidato) e a estrutura precisa ja estar posta
        # (peao na setima e casa vazia tambem antes; os
        # controladores antes eram o rei adversario e a
        # capturada — segundo controlador que sobra ou que nao
        # e o da captura mantem a casa disputada).
        before = board.copy()
        before.pop()
        origin = before.piece_at(move.from_square)
        destination_before = before.piece_at(move.to_square)
        pawn_before = before.piece_at(pawn_square)
        defender_before = before.piece_at(defender_square)
        if (origin is None or origin.color != mover
                or origin.piece_type != moved.piece_type
                or destination_before is None
                or destination_before.color != opponent
                or destination_before.piece_type == chess.KING
                or pawn_before is None
                or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN
                or defender_before is None
                or defender_before.color != mover
                or defender_before.piece_type != defender.piece_type
                or before.piece_at(promotion_square) is not None
                or before.turn != mover):
            # Lance que nao corresponde a pilha (origem sem a
            # peca, captura da propria peca ou do rei): fora do
            # subconjunto seguro.
            return False
        defenders_before = [
            square for square in before.attackers(
                mover, promotion_square)
            if effective(before, mover, square, promotion_square)]
        if defenders_before:
            continue
        controllers_before = [
            square for square in before.attackers(
                opponent, promotion_square)
            if effective(before, opponent, square,
                         promotion_square)]
        if (len(controllers_before) != 2
                or set(controllers_before)
                != {opponent_king_square, move.to_square}):
            continue
        # Promocao legal se o adversario passasse a vez: peao
        # cravado fora da coluna nao promove e fugir com o rei
        # controlador nao custa nada. Copia sem historico, en
        # passant limpo (Beta 152).
        probe = board.copy(stack=False)
        probe.turn = mover
        probe.ep_square = None
        if any(promotion.from_square == pawn_square
               and promotion.to_square == promotion_square
               and promotion.promotion == chess.QUEEN
               for promotion in probe.legal_moves):
            return True
    return False


def _quiet_promotion_capture_controller_removal_threat(
        board, mover_is_white, move, was_capture=None) -> bool:
    """Beta 185: remocao do controlador da promocao so por
    captura (casa da frente ocupada)?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado das Betas 168 e 180 a 184 (casa da
    frente ocupada, promocao so por captura, seguia sem preco):
    la a casa de promocao e a da frente e esta vazia; aqui ela
    esta ocupada por peca comum que nao e o rei, entao o peao
    da setima so promove capturando na diagonal. Exemplo:
    peao a7 com a propria torre a8 bloqueando a frente, cavalo
    b8 cravado pela torre no rei d8 como vitima da
    captura-promocao e bispo c7 como unico controlador efetivo
    de b8; cavalo a6 captura o bispo e o lance valia so a
    materialidade da captura, embora axb8=Q passe a ser
    imparavel (o rei nao captura a dama em casa sem controlador
    e o cavalo cravado nao foge); espelho das pretas idem. Nao
    duplica a Beta 168 (la a casa da frente esta vazia e a
    capturada e a unica controladora dela; aqui a da frente
    segue ocupada e a captura-promocao e na diagonal),
    nem a ameaca de promocao da Beta 152 (o peao ja estava na
    setima e quem move e outra peca), nem as Betas 180 a 184 (la
    a defensora da casa vazia e descoberta/movida; aqui nao ha
    defensora nenhuma, ha um controlador unico removido).
    So dispara o subconjunto seguro: captura de verdade provada
    pela pilha, peao da setima parado, casa da frente ocupada
    por peca comum nao rei antes e depois, vitima adversaria nao
    rei na diagonal, capturada como unico controlador efetivo
    da diagonal antes e nenhum depois, promocao por captura
    legal se o adversario passasse a vez (peao cravado fora da
    diagonal nao promove) e ganho potencial de pelo menos um
    peao somando vitima e promocao e descontando a peca movida
    se ela puder ser recapturada. Peca movida rei/peao, roque,
    en passant, casa da frente vazia, segundo controlador
    sobrando, capturada que nao controlava a diagonal, sem rei
    e rei duplicado nao disparam. Quem decide o valor real e a
    precificacao por respostas (``_quiet_threat_value``), entao
    ameaca paravel (controlador defendido recapturando a movida)
    nao infla. Custo: sem peao na setima o teste de bitboard
    encerra na hora; a copia da posicao anterior so e paga com
    captura e peao na setima, e a da promocao so no fim.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    king_square = board.king(mover)
    opponent_king_square = board.king(opponent)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or king_square is None
            or opponent_king_square is None
            or chess.square_distance(king_square,
                                     opponent_king_square) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido,
        # roque/en passant ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: qual controlador foi
        # removido nao e afirmavel.
        return False
    if was_capture is False:
        # Lance quieto nao remove controlador nenhum.
        return False
    # Sem peao na setima nao ha promocao por captura para
    # liberar: o bitboard encerra o caso comum sem copiar
    # posicao nenhuma.
    seventh_mask = (chess.BB_RANK_7 if mover_is_white
                    else chess.BB_RANK_2)
    if not board.pieces_mask(chess.PAWN, mover) & seventh_mask:
        return False
    if not board.move_stack or board.peek() != move:
        # Sem o candidato no topo da pilha nao da para provar
        # quem foi capturado nem que ele controlava a diagonal:
        # a cadeia sempre empilha o candidato antes de perguntar.
        return False
    # Posicao anterior reconstruida uma unica vez: e nela que a
    # capturada precisa ser a unica controladora efetiva da
    # diagonal de promocao.
    before = board.copy()
    before.pop()
    captured = before.piece_at(move.to_square)
    origin = before.piece_at(move.from_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING
            or origin is None or origin.color != mover
            or origin.piece_type != moved.piece_type):
        # Captura en passant (destino vazio antes), captura de
        # peca propria ou lance que nao corresponde a pilha:
        # fora do subconjunto seguro.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/controla na linha da cravada
        # (Beta 148), conferido na posicao de cada lado do lance.
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    seventh = 6 if mover_is_white else 1
    promotion_rank = 7 if mover_is_white else 0
    for pawn_square in board.pieces(chess.PAWN, mover):
        if chess.square_rank(pawn_square) != seventh:
            continue
        # O peao precisa ja estar na setima antes do lance: quem
        # moveu foi outra peca (peao movido saiu no guarda acima)
        # e a copia anterior confere o mesmo peao parado.
        pawn_before = before.piece_at(pawn_square)
        if (pawn_before is None or pawn_before.color != mover
                or pawn_before.piece_type != chess.PAWN):
            continue
        straight_square = pawn_square + (8 if mover_is_white
                                         else -8)
        straight_after = board.piece_at(straight_square)
        straight_before = before.piece_at(straight_square)
        if (straight_after is None
                or straight_after.piece_type == chess.KING
                or straight_before is None
                or straight_before.piece_type == chess.KING):
            # Casa da frente vazia: promocao quieta e o
            # territorio das Betas 168 e 180 a 184; ocupada pelo
            # rei e posicao podre. Aqui so a frente ocupada por
            # peca comum (de qualquer cor: ate a propria torre
            # do dono bloqueia o avanco) forca a promocao por
            # captura.
            continue
        pawn_file = chess.square_file(pawn_square)
        for file_offset in (-1, 1):
            target_file = pawn_file + file_offset
            if not 0 <= target_file <= 7:
                continue
            capture_square = chess.square(target_file, promotion_rank)
            if capture_square == move.to_square:
                continue
            victim = board.piece_at(capture_square)
            victim_before = before.piece_at(capture_square)
            if (victim is None or victim.color != opponent
                    or victim.piece_type == chess.KING
                    or victim_before is None
                    or victim_before.color != opponent
                    or victim_before.piece_type == chess.KING):
                # Sem vitima adversaria na diagonal nao ha
                # captura-promocao para liberar.
                continue
            # Antes: a capturada era a unica controladora
            # efetiva da diagonal. Com segundo controlador,
            # remove-la nao libera a captura-promocao.
            controllers_before = [
                square for square in before.attackers(
                    opponent, capture_square)
                if effective(before, opponent, square,
                             capture_square)]
            if controllers_before != [move.to_square]:
                continue
            # Depois: ninguem do adversario controla a diagonal.
            # Se a captura desobstruiu uma deslizante atras do
            # controlador, a casa segue controlada e nada liberou.
            if any(effective(board, opponent, square,
                             capture_square)
                   for square in board.attackers(opponent,
                                                 capture_square)):
                continue
            # Ganho potencial: vitima mais promocao, descontando
            # a peca movida se o adversario puder recaptura-la.
            # Abaixo de um peao nem a promocao paga a remocao e o
            # gatilho so gastaria o teto proprio.
            potential = (_HEURISTIC_CP[victim.piece_type]
                         + _HEURISTIC_CP[chess.QUEEN]
                         - _HEURISTIC_CP[chess.PAWN])
            if _recapture_possible(board, opponent, move.to_square):
                potential -= _HEURISTIC_CP[moved.piece_type]
            if potential < 100:
                continue
            # Captura-promocao legal se o adversario passasse a
            # vez: peao cravado fora da diagonal nao promove e
            # remover o controlador nao custa nada ao adversario.
            # Copia sem historico, en passant limpo (Beta 152).
            probe = board.copy(stack=False)
            probe.turn = mover
            probe.ep_square = None
            if any(promotion.from_square == pawn_square
                   and promotion.to_square == capture_square
                   and promotion.promotion == chess.QUEEN
                   for promotion in probe.legal_moves):
                return True
    return False



def _forced_reply_value(board, mover_is_white, material_cp):
    """Beta 147: valor de um lance que dá xeque, na heurística.

    ``board`` está logo após o lance candidato: adversário em xeque,
    vez dele. Antes o candidato valia só o material imediato menos a
    pior captura de resposta (SEE-lite): garfo com xeque que ganha a
    torre valia o material parado e nem entrava nos candidatos, e
    sacrifício que força mate em 2 parecia perda de dama. Xeque
    consome o tempo do adversário — ele não pode defender a peça
    atacada a menos que a própria resposta ao xeque defenda — então
    cada resposta legal é precificada pelo material após ela e pela
    melhor captura/promoção seguinte de quem deu o xeque (material
    exato após a captura menos a melhor captura/promoção de resposta
    do adversário, SEE-lite), ou mate em 1 seguinte. O candidato vale a pior resposta: se todas levam
    a mate, é mate em 2; se alguma resposta dá mate em quem moveu,
    é mate sofrido em 1. Retorna (cp, mate) na perspectiva das
    brancas, nas convenções do restante da heurística. Limites:
    garfo silencioso usa a variante barata ``_quiet_fork_value``
    (Beta 149), porque as respostas a um garfo são todas as legais,
    não só as de sair do xeque; cravada simples segue sem preço;
    defensor cravado já não conta como recaptura (Beta 148). Custo limitado: só lances com xeque pagam, e as
    respostas a um xeque são poucas.
    """
    mover_sign = 1 if mover_is_white else -1
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    worst_value = None
    worst_mate = None
    for reply in board.legal_moves:
        board.push(reply)
        try:
            if board.is_checkmate():
                # A resposta ao xeque deu mate em quem moveu.
                value, mate = -9990, -1
            elif (board.is_stalemate()
                    or board.is_insufficient_material()
                    or board.is_seventyfive_moves()
                    or (board.halfmove_clock >= 16
                        and board.is_fivefold_repetition())):
                value, mate = 0, None
            else:
                base = material_cp(board) * mover_sign
                value, mate = base, None
                for move in board.legal_moves:
                    if board.is_capture(move) or move.promotion:
                        captured = board.piece_at(move.to_square)
                        gain = (_HEURISTIC_CP[captured.piece_type]
                                if captured is not None else
                                # Captura sem peça no destino: en
                                # passant (peão) ou promoção sem captura.
                                100 if board.is_capture(move) else 0)
                        capturer_value = _HEURISTIC_CP[
                            board.piece_at(move.from_square).piece_type]
                        if move.promotion:
                            gain += (_HEURISTIC_CP[move.promotion]
                                     - _HEURISTIC_CP[chess.PAWN])
                            capturer_value = _HEURISTIC_CP[move.promotion]
                        # Beta 148: defensor cravado nao recaptura.
                        if _recapture_possible(board, opponent,
                                               move.to_square):
                            gain -= capturer_value
                        # Captura com ganho ou com xeque: a segunda
                        # pode ser mate mesmo com ganho SEE negativo
                        # (recaptura defendida que fecha o mate).
                        if gain > 0 or board.gives_check(move):
                            # Captura que empata na hora (afogamento/
                            # material insuficiente) vale o empate,
                            # não o material ganho no papel.
                            board.push(move)
                            try:
                                if board.is_checkmate():
                                    value, mate = 9980, 2
                                elif gain > 0 and (
                                        board.is_stalemate()
                                        or board.is_insufficient_material()):
                                    value = max(value, 0)
                                elif gain > 0:
                                    # Material exato apos a captura
                                    # menos a melhor resposta forcada
                                    # do adversario (captura/promocao
                                    # SEE-lite ou mate). Sem isto,
                                    # capturar o peao ignorando a
                                    # promocao seguinte valia o
                                    # material cheio no papel.
                                    capture_value = (
                                        material_cp(board) * mover_sign)
                                    opponent_gain = 0
                                    for answer in board.legal_moves:
                                        if (board.is_capture(answer)
                                                or answer.promotion):
                                            taken = board.piece_at(
                                                answer.to_square)
                                            answer_gain = (
                                                _HEURISTIC_CP[
                                                    taken.piece_type]
                                                if taken is not None else
                                                100 if board.is_capture(
                                                    answer) else 0)
                                            taker_value = _HEURISTIC_CP[
                                                board.piece_at(
                                                    answer.from_square
                                                ).piece_type]
                                            if answer.promotion:
                                                answer_gain += (
                                                    _HEURISTIC_CP[
                                                        answer.promotion]
                                                    - _HEURISTIC_CP[
                                                        chess.PAWN])
                                                taker_value = _HEURISTIC_CP[
                                                    answer.promotion]
                                            if _recapture_possible(
                                                    board,
                                                    chess.WHITE
                                                    if mover_is_white
                                                    else chess.BLACK,
                                                    answer.to_square):
                                                answer_gain -= taker_value
                                            opponent_gain = max(
                                                opponent_gain, answer_gain)
                                            board.push(answer)
                                            try:
                                                if board.is_checkmate():
                                                    opponent_gain = 9990
                                                elif (
                                                        board.is_stalemate()
                                                        or board
                                                        .is_insufficient_material()):
                                                    # Resposta que empata
                                                    # na hora zera o ganho
                                                    # da captura no papel.
                                                    opponent_gain = max(
                                                        opponent_gain,
                                                        capture_value)
                                            finally:
                                                board.pop()
                                        elif board.gives_check(answer):
                                            board.push(answer)
                                            try:
                                                if board.is_checkmate():
                                                    opponent_gain = 9990
                                            finally:
                                                board.pop()
                                        if opponent_gain >= 9990:
                                            break
                                    value = max(
                                        value, capture_value
                                        - max(0, opponent_gain))
                            finally:
                                board.pop()
                    elif board.gives_check(move):
                        # Mate em 1 sem captura também fecha o mate
                        # em 2 (ex.: torre recaptura dando mate é
                        # captura, acima; dama quieta de mate, aqui).
                        board.push(move)
                        try:
                            if board.is_checkmate():
                                value, mate = 9980, 2
                        finally:
                            board.pop()
                    if mate == 2:
                        break
                if mate is None and _claimable_draw(board):
                    # Quem deu o xeque pode reivindicar o empate em
                    # vez de capturar: piso de empate, como na
                    # posição inicial da heurística.
                    value = max(value, 0)
        finally:
            board.pop()
        if worst_value is None or value < worst_value:
            worst_value, worst_mate = value, mate
            if worst_value <= -9990:
                break
    if worst_value is None:
        # Sem resposta legal o chamador já tratou mate/afogamento;
        # guarda para nunca devolver lixo se a posição mudar.
        return material_cp(board), None
    mate_white = (worst_mate * mover_sign
                  if worst_mate is not None else None)
    return worst_value * mover_sign, mate_white


# Nome antigo (Beta 147) mantido como apelido: a precificação por
# respostas nasceu para xeque; a Beta 149 só renomeou a função ao
# adicionar a variante do garfo silencioso, sem mudar a semântica.
_checking_move_value = _forced_reply_value


def _counter_capture_gain(board, mover, opponent,
                          exclude_square=None,
                          exclude_attacker_square=None) -> int:
    """Beta 149: melhor contra-captura do adversário, SEE-lite.

    ``board`` está após a resposta do adversário, vez de quem fez o
    garfo. Se ele capturar um alvo, o adversário pode ignorar a
    recaptura e capturar outra peça (ou promover): o ganho do garfo
    é o alvo menos a maior dessas opções, não só menos a recaptura.
    Aproximação conservadora: a contra-captura é medida na posição
    atual, sem simular a captura do alvo. Beta 156: a peça que vai
    capturar o alvo (``exclude_square``, a origem dela) não é alvo
    de contra-captura — ela sai da casa capturando, e contá-la
    anulava ameaça de peão defendida só pelo ataque ao atacante
    (dama/bispo atacando o cavalo que captura o peão e some da
    casa); capturá-la no destino já é a recaptura, contada à
    parte. E a peça capturada (``exclude_attacker_square``) não
    contra-captura: ela sai do tabuleiro. O resto segue
    conservador (defesa descoberta pela captura não entra).
    Atacante cravado fora da linha não conta; rei só captura peça
    sem defesa.
    """
    best = 0
    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for square in board.pieces(piece_type, mover):
            if square == exclude_square:
                continue
            defended = None
            cheapest = None
            for attacker_square in board.attackers(opponent, square):
                if attacker_square == exclude_attacker_square:
                    continue
                attacker = board.piece_at(attacker_square)
                if (board.is_pinned(opponent, attacker_square)
                        and square not in board.pin(opponent,
                                                    attacker_square)):
                    continue
                if attacker.piece_type == chess.KING:
                    if defended is None:
                        defended = _recapture_possible(board, mover,
                                                       square)
                    if defended:
                        continue
                    cheapest = 0
                    break
                value = _HEURISTIC_CP[attacker.piece_type]
                if cheapest is None or value < cheapest:
                    cheapest = value
            if cheapest is None:
                continue
            if defended is None:
                defended = _recapture_possible(board, mover, square)
            gain = _HEURISTIC_CP[piece_type] - (cheapest if defended
                                                else 0)
            if gain > best:
                best = gain
    # Promoção iminente também é contra-jogo: peão na sétima com
    # casa de promoção livre e sem defesa vira dama em vez de
    # recapturar. Casa defendida recaptura a dama e não compensa.
    seventh = 6 if opponent == chess.WHITE else 1
    step = 8 if opponent == chess.WHITE else -8
    for square in board.pieces(chess.PAWN, opponent):
        if square == exclude_attacker_square:
            continue
        if chess.square_rank(square) != seventh:
            continue
        for target in (square + step, square + step - 1,
                       square + step + 1):
            if not 0 <= target < 64:
                continue
            if abs(chess.square_file(target)
                   - chess.square_file(square)) > 1:
                continue
            if target == exclude_square:
                continue
            occupant = board.piece_at(target)
            if target == square + step:
                if occupant is not None:
                    continue
            elif occupant is None or occupant.color != mover:
                continue
            if (board.is_pinned(opponent, square)
                    and target not in board.pin(opponent, square)):
                continue
            if not _recapture_possible(board, mover, target):
                captured = (_HEURISTIC_CP[occupant.piece_type]
                            if occupant is not None else 0)
                best = max(best, captured + _HEURISTIC_CP[chess.QUEEN]
                           - _HEURISTIC_CP[chess.PAWN])
    return best


def _quiet_defender_removal_king_threat(board, mover_is_white,
                                        move, was_capture=None) -> bool:
    """Beta 186: remocao do defensor unico com o rei como unico
    recapturador e a peca movida defendida?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado da remocao do defensor da Beta 160
    (e da SEE-lite da Beta 148): o rei como unico recapturador
    ficava fora porque rei recapturando casa sem defesa e legal e
    salva o alvo; mas quando a peca movida pousou defendida por
    outra peca de quem moveu, o rei nao pode recaptura-la (casa
    defendida e ilegal para o rei) e o alvo cai no lance seguinte
    do mesmo jeito. Exemplo: bispo captura o cavalo unico defensor
    da torre atacada pela dama, pousando defendido por peao e com
    o rei adversario como unico atacante da casa; o SEE-lite
    contava o rei como recapturador e o lance valia a troca
    empatada, embora o rei nao possa recapturar e a torre caia se
    nao fugir; espelho das pretas idem. Nao duplica a Beta 160
    (la ha recapturador que nao e o rei; aqui so o rei ataca a
    casa e ele esta impedido pela defesa), nem a captura comum
    sem recapturador nenhum (o SEE-lite ja paga o material cheio).
    So dispara o subconjunto seguro: captura de verdade provada
    pela pilha, peca movida defendida de verdade (defensor cravado
    fora da linha nao defende), nenhum recapturador que nao seja o
    rei, rei adversario atacando a casa, capturada como unico
    defensor efetivo do alvo antes, alvo sem defesa depois, alvo
    ja atacado por outra peca de quem moveu antes e depois do
    lance. Peca movida rei/peao, roque, alvo defendido por
    terceiro, segundo defensor do alvo, sem rei e rei duplicado
    nao disparam. Quem decide o valor real e a precificacao por
    respostas (``_quiet_threat_value``): torre que foge, defesa
    nova do alvo, captura de quem ataca e contra-xeque entram na
    pior resposta, entao ameaca paravel nao infla. Custo: lance
    quieto nem varre; a copia da posicao anterior so e paga com
    captura, rei atacando a casa e peca movida defendida.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or board.king(mover) is None
            or board.king(opponent) is None
            or chess.square_distance(board.king(mover),
                                     board.king(opponent)) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido,
        # roque/en passant ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: quem recaptura nao e
        # afirmavel.
        return False
    if was_capture is False:
        # Lance quieto nao remove defensor nenhum.
        return False
    # O unico recapturador e o rei adversario: qualquer atacante
    # que nao o rei (cravado fora da linha nao conta) recaptura de
    # verdade e o caso e da Beta 160, nao deste gatilho.
    opponent_king_square = board.king(opponent)
    king_attacks = False
    for square in board.attackers(opponent, move.to_square):
        if square == opponent_king_square:
            king_attacks = True
            continue
        if (not board.is_pinned(opponent, square)
                or move.to_square in board.pin(opponent, square)):
            return False
    if not king_attacks:
        # Sem o rei atacando a casa nao ha recaptura impedida para
        # afirmar: com recapturador comum e a Beta 160; sem nenhum,
        # o SEE-lite ja paga o material cheio.
        return False
    # A peca movida precisa estar defendida por outra peca de quem
    # moveu (cravado fora da linha nao defende): e a defesa que
    # torna a recaptura do rei ilegal. O rei de quem moveu
    # defendendo tambem conta (reis a distancia legal ja foram
    # conferidos acima).
    if not any(
            (not board.is_pinned(mover, square)
             or move.to_square in board.pin(mover, square))
            for square in board.attackers(mover, move.to_square)
            if square != move.to_square):
        return False
    # Posicao anterior ao candidato: so existe se ele e o lance
    # do topo da pilha; sem isso nao da para saber quem foi
    # capturado nem quem ele defendia.
    if not board.move_stack or board.peek() != move:
        return False
    before = board.copy()
    before.pop()
    captured = before.piece_at(move.to_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING):
        # Lance quieto nao remove defensor nenhum; capturar o rei
        # e dado podre, nao ameaca.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for target_square in board.pieces(piece_type, opponent):
            if target_square == move.to_square:
                continue
            # O capturado era o unico defensor efetivo do alvo e
            # o alvo ficou sem defesa depois da remocao.
            defenders_before = [
                square for square in before.attackers(
                    opponent, target_square)
                if effective(before, opponent, square,
                             target_square)]
            if defenders_before != [move.to_square]:
                continue
            if _recapture_possible(board, opponent, target_square):
                continue
            # Outra peca de quem moveu ja atacava o alvo antes da
            # remocao (atacante cravado fora da linha nao conta):
            # e ela quem captura o alvo no lance seguinte.
            if not any(
                    attacker_square != move.from_square
                    and before.piece_at(attacker_square).piece_type
                    != chess.KING
                    and effective(before, mover, attacker_square,
                                  target_square)
                    for attacker_square in before.attackers(
                        mover, target_square)):
                continue
            # O atacante continua atacando depois do lance (a peca
            # movida pode ter bloqueado a linha dele ao pousar).
            if any(attacker_square != move.to_square
                   and board.piece_at(attacker_square).piece_type
                   != chess.KING
                   and effective(board, mover, attacker_square,
                                 target_square)
                   for attacker_square in board.attackers(
                       mover, target_square)):
                return True
    return False


def _quiet_trapped_defender_removal_threat(board, mover_is_white,
                                           move, was_capture=None) -> bool:
    """Beta 188: captura do defensor unico encurralou o alvo?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite restante documentado da peca encurralada da
    Beta 153: quando o lance captura o defensor do alvo
    encurralado, mas a peca movida nao ataca o alvo nem cobre
    fuga dele, a relevanca da Beta 153 nao disparava e o alvo
    valia o material parado. Exemplo: bispo que captura o cavalo
    unico defensor do bispo adversario encurralado na ultima
    fileira valia so o material da captura no SEE-lite, embora o
    bispo encurralado e indefeso caia no lance seguinte se o
    adversario nao salvar o dia de outra forma; espelho das
    pretas idem. So dispara o subconjunto seguro: captura de
    verdade provada pela pilha (en passant e promocao fora),
    nenhum recapturador efetivo da peca movida (com recapturador
    comum e a remocao da Beta 160; com o rei como unico e a
    Beta 186), o capturado era o unico defensor efetivo do alvo
    antes do lance, o alvo ficou sem defesa depois, a peca movida
    NAO ataca o alvo (esse e o caso da Beta 153, precificado
    antes na cadeia), outra peca de quem moveu ataca o alvo
    depois do lance (atacante cravado fora da linha nao conta) e
    o alvo nao tem fuga legal para casa nao atacada por quem
    moveu (encurralado de verdade, como na Beta 153; peao sem
    lance legal nenhum conta como encurralado, como na Beta
    187). Rei como alvo ou como peca movida, roque, alvo
    defendido por terceiro e segundo defensor nao disparam.
    Quem decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): defesa nova do alvo, captura do
    atacante, contra-xeque e contra-captura entram na pior
    resposta, entao ameaca paravel nao infla. Custo: lance
    quieto nem varre; a copia da posicao anterior so e paga com
    captura sem recapturador efetivo.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type == chess.KING
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or board.king(mover) is None
            or board.king(opponent) is None
            or chess.square_distance(board.king(mover),
                                     board.king(opponent)) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei movido,
        # promocao/roque/en passant ou xeque ja precificado: sem
        # ameaca silenciosa para afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: quem recaptura nao e
        # afirmavel.
        return False
    if was_capture is False:
        # Lance quieto nao remove defensor nenhum.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    # Qualquer recapturador efetivo da peca movida (inclusive o
    # rei) e caso das Betas 160/186, nao deste subconjunto: sem
    # recapturador, o dilema e so o alvo encurralado indefeso.
    if any(effective(board, opponent, square, move.to_square)
           for square in board.attackers(opponent, move.to_square)):
        return False
    # Posicao anterior ao candidato: so existe se ele e o lance
    # do topo da pilha; sem isso nao da para saber quem foi
    # capturado nem quem ele defendia.
    if not board.move_stack or board.peek() != move:
        return False
    before = board.copy()
    before.pop()
    captured = before.piece_at(move.to_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING):
        # Lance quieto nao remove defensor nenhum; capturar o rei
        # e dado podre, nao ameaca.
        return False
    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for target_square in board.pieces(piece_type, opponent):
            if target_square == move.to_square:
                continue
            # O capturado era o unico defensor efetivo do alvo e
            # o alvo ficou sem defesa depois da remocao.
            defenders_before = [
                square for square in before.attackers(
                    opponent, target_square)
                if effective(before, opponent, square,
                             target_square)]
            if defenders_before != [move.to_square]:
                continue
            if _recapture_possible(board, opponent, target_square):
                continue
            # A peca movida atacando o alvo e o caso da Beta 153
            # (relevancia direta), precificado antes na cadeia;
            # aqui so o defensor removido muda a conta.
            if (move.to_square in board.attackers(mover, target_square)
                    and effective(board, mover, move.to_square,
                                  target_square)):
                continue
            # Outra peca de quem moveu ataca o alvo depois do
            # lance (atacante cravado fora da linha nao conta): e
            # ela quem captura o alvo no lance seguinte.
            if not any(
                    attacker_square != move.to_square
                    and board.piece_at(attacker_square).piece_type
                    != chess.KING
                    and effective(board, mover, attacker_square,
                                  target_square)
                    for attacker_square in board.attackers(
                        mover, target_square)):
                continue
            # Encurralado de verdade: nenhuma fuga legal (peao sem
            # lance legal nenhum conta, como na Beta 187) chega a
            # casa nao atacada por quem moveu.
            escapes = [escape.to_square for escape in
                       board.generate_legal_moves(
                           from_mask=chess.BB_SQUARES[target_square])]
            if any(not board.attackers(mover, escape)
                   for escape in escapes):
                continue
            return True
    return False


def _quiet_defender_removal_king_discovered_threat(board, mover_is_white,
                                                   move, was_capture=None) -> bool:
    """Beta 189: defensor unico removido, rei recapturador impedido
    e atacante descoberto so depois do lance?

    ``board`` esta logo apos o candidato, vez do adversario e sem
    xeque (xeque ja e precificado por respostas desde a Beta 147).
    Era o limite documentado da remocao com rei da Beta 186: la o
    atacante ja atacava o alvo antes do lance; aqui quem ataca o
    alvo so depois e a peca de quem moveu descoberta pela saida
    da peca movida da linha dela ou liberada da cravada quando o
    cravador (o defensor capturado) cai.
    Exemplo: bispo d7xe6 captura o cavalo unico defensor do bispo
    d8, descobre a torre d1 sobre o bispo e pousa defendido por
    peao com o rei adversario como unico recapturador; o rei nao
    pode recapturar casa defendida e o bispo so se salva fugindo
    com o cavalo ja perdido — o SEE-lite contava o rei como
    recapturador e o lance valia a troca, embora o cavalo caia de
    graca; espelho das pretas idem. Nao duplica a Beta 186 (la ha
    atacante antes do lance; aqui nenhum, fora a propria origem),
    nem a Beta 153 (la o alvo esta encurralado sem fuga; aqui a
    fuga existe e quem decide e a precificacao por respostas),
    nem a captura comum sem recapturador (o SEE-lite ja paga o
    material cheio). So dispara o subconjunto seguro: captura de
    verdade provada pela pilha, peca movida defendida de verdade
    (defensor cravado fora da linha nao defende), nenhum
    recapturador que nao seja o rei adversario atacando a casa,
    capturada como unico defensor efetivo do alvo antes, alvo sem
    defesa depois, nenhum atacante efetivo do alvo antes (fora a
    origem) e atacante descoberto atacando depois. Beta 190
    estende: a propria movida pousando atacante tambem conta,
    desde que da origem nao atacasse efetivamente o alvo
    (com ataque efetivo antes e a Beta 186). Peca movida
    rei/peao, roque, alvo defendido por terceiro, segundo
    defensor do alvo, sem rei e rei duplicado nao disparam. Quem
    decide o valor real e a precificacao por respostas
    (``_quiet_threat_value``): alvo que foge, defesa nova, captura
    de quem ataca e contra-xeque entram na pior resposta, entao
    ameaca paravel nao infla. Custo: lance quieto nem varre; a
    copia da posicao anterior so e paga com captura, rei atacando
    a casa e peca movida defendida.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    if move is None or move.from_square == move.to_square:
        return False
    moved = board.piece_at(move.to_square)
    if (moved is None or moved.color != mover
            or moved.piece_type in (chess.KING, chess.PAWN)
            or move.promotion is not None
            or board.is_castling(move) or board.is_en_passant(move)
            or board.turn != opponent or board.is_check()
            or board.king(mover) is None
            or board.king(opponent) is None
            or chess.square_distance(board.king(mover),
                                     board.king(opponent)) <= 1):
        # Dado podre (lance que nao corresponde ao tabuleiro, vez
        # errada, sem rei ou reis adjacentes), rei/peao movido,
        # roque/en passant ou xeque ja precificado: sem ameaca
        # silenciosa para afirmar.
        return False
    if (len(board.pieces(chess.KING, mover)) != 1
            or len(board.pieces(chess.KING, opponent)) != 1):
        # Rei duplicado e posicao podre: quem recaptura nao e
        # afirmavel.
        return False
    if was_capture is False:
        # Lance quieto nao remove defensor nenhum.
        return False
    # O unico recapturador e o rei adversario: qualquer atacante
    # que nao o rei (cravado fora da linha nao conta) recaptura de
    # verdade e o caso e da Beta 160, nao deste gatilho.
    opponent_king_square = board.king(opponent)
    king_attacks = False
    for square in board.attackers(opponent, move.to_square):
        if square == opponent_king_square:
            king_attacks = True
            continue
        if (not board.is_pinned(opponent, square)
                or move.to_square in board.pin(opponent, square)):
            return False
    if not king_attacks:
        # Sem o rei atacando a casa nao ha recaptura impedida para
        # afirmar: com recapturador comum e a Beta 160; sem nenhum,
        # o SEE-lite ja paga o material cheio.
        return False
    # A peca movida precisa estar defendida por outra peca de quem
    # moveu (cravado fora da linha nao defende): e a defesa que
    # torna a recaptura do rei ilegal. O rei de quem moveu
    # defendendo tambem conta (reis a distancia legal ja foram
    # conferidos acima).
    if not any(
            (not board.is_pinned(mover, square)
             or move.to_square in board.pin(mover, square))
            for square in board.attackers(mover, move.to_square)
            if square != move.to_square):
        return False
    # Posicao anterior ao candidato: so existe se ele e o lance
    # do topo da pilha; sem isso nao da para saber quem foi
    # capturado nem quem ele defendia.
    if not board.move_stack or board.peek() != move:
        return False
    before = board.copy()
    before.pop()
    captured = before.piece_at(move.to_square)
    if (captured is None or captured.color != opponent
            or captured.piece_type == chess.KING):
        # Lance quieto nao remove defensor nenhum; capturar o rei
        # e dado podre, nao ameaca.
        return False

    def effective(position, color, square, target):
        # Cravado no rei so captura/defende na linha da cravada
        # (Beta 148).
        return (not position.is_pinned(color, square)
                or target in position.pin(color, square))

    for piece_type in (chess.QUEEN, chess.ROOK, chess.BISHOP,
                       chess.KNIGHT, chess.PAWN):
        for target_square in board.pieces(piece_type, opponent):
            if target_square == move.to_square:
                continue
            # O capturado era o unico defensor efetivo do alvo e
            # o alvo ficou sem defesa depois da remocao.
            defenders_before = [
                square for square in before.attackers(
                    opponent, target_square)
                if effective(before, opponent, square,
                             target_square)]
            if defenders_before != [move.to_square]:
                continue
            if _recapture_possible(board, opponent, target_square):
                continue
            # Nenhuma outra peca de quem moveu atacava o alvo
            # antes da remocao (atacante cravado fora da linha nao
            # conta; a propria origem fica fora): com atacante
            # antes e a Beta 186, nao deste gatilho.
            if any(
                    attacker_square != move.from_square
                    and before.piece_at(attacker_square).piece_type
                    != chess.KING
                    and effective(before, mover, attacker_square,
                                  target_square)
                    for attacker_square in before.attackers(
                        mover, target_square)):
                continue
            # Atacante que so ataca depois do lance: peca de
            # quem moveu efetiva depois (descoberta pela saida
            # da origem ou liberada da cravada ao cair o
            # cravador, que era o defensor capturado); como
            # nenhum atacante efetivo existia antes (guarda
            # acima), e ela quem captura o alvo no lance
            # seguinte. Beta 190: a propria peca movida tambem
            # conta quando pousa atacando o alvo sem o atacar
            # efetivamente da origem (com ataque antes e a
            # Beta 186, conferido aqui na posicao anterior).
            for attacker_square in board.attackers(
                    mover, target_square):
                if board.piece_at(attacker_square).piece_type == chess.KING:
                    continue
                if not effective(board, mover, attacker_square,
                                 target_square):
                    continue
                if attacker_square == move.to_square and (
                        move.from_square in before.attackers(
                            mover, target_square)
                        and effective(before, mover, move.from_square,
                                      target_square)):
                    continue
                return True
    return False


def _quiet_fork_value(board, mover_is_white, material_cp):
    """Beta 149: valor do garfo silencioso, variante barata.

    Mesma ideia de ``_forced_reply_value`` — o candidato vale a pior
    resposta legal do adversário — mas sem simular a captura
    seguinte lance a lance: as respostas a um garfo são todas as
    legais (~30-40, contra poucas para sair do xeque) e a versão
    completa custava ~70 ms extras num meio-jogo cheio, contra o
    prazo duro que a heurística protege. Aqui o material após a
    resposta é incremental (captura/promoção da resposta), a melhor
    captura seguinte é SEE-lite (alvo menos recaptura, defensor
    cravado fora) limitada pela melhor contra-captura/promoção do
    adversário, e mate é conferido em captura/promoção com xeque e,
    desde a Beta 154, também em lance quieto que dá mate (ameaça de
    mate na última fileira fecha com torre quieta, não com captura).
    Limites documentados: contra-mate sem captura segue sem preço —
    subestima ou mantém o valor, nunca infla a ameaça além da
    captura SEE-lite e do mate conferido lance a lance. Captura do alvo que
    afoga ou deixa material insuficiente vale o empate (Beta 150). Empate automático/reclamável e
    mate sofrido na resposta seguem precificados como no xeque.
    Retorna (cp, mate) na perspectiva das brancas.
    """
    mover = chess.WHITE if mover_is_white else chess.BLACK
    opponent = chess.BLACK if mover_is_white else chess.WHITE
    mover_sign = 1 if mover_is_white else -1
    material_before = material_cp(board) * mover_sign
    # Respostas ordenadas pelo material após elas (capturas e
    # promoções primeiro): a pior resposta costuma aparecer cedo e
    # permite podar o resto. Poda segura: o valor de uma resposta é
    # mate sofrido, empate (0) ou base + ganho de captura (>= base),
    # logo resposta sem xeque nunca vale menos que min(base, 0); se
    # a pior já está nesse piso, precificar as demais não muda nada.
    replies = []
    for reply in board.legal_moves:
        # Material após a resposta, sem remontar o mapa de peças:
        # captura tira a peça de quem garfou, promoção soma a troca
        # do peão pela peça promovida para o adversário.
        base = material_before
        if board.is_capture(reply):
            captured = board.piece_at(reply.to_square)
            base -= (_HEURISTIC_CP[captured.piece_type]
                     if captured is not None else 100)
        if reply.promotion:
            base -= (_HEURISTIC_CP[reply.promotion]
                     - _HEURISTIC_CP[chess.PAWN])
        replies.append((base, reply.uci(), reply))
    replies.sort(key=lambda item: (item[0], item[1]))
    worst_value = None
    worst_mate = None
    for base, _uci, reply in replies:
        if (worst_value is not None
                and worst_value <= min(base, 0)
                and not board.gives_check(reply)):
            continue
        board.push(reply)
        try:
            legal = list(board.legal_moves)
            if not legal:
                # Sem lance legal: mate sofrido se em xeque,
                # afogamento (empate) se não.
                if board.is_check():
                    value, mate = -9990, -1
                else:
                    value, mate = 0, None
            elif (board.is_insufficient_material()
                    or board.halfmove_clock >= 150
                    or (board.halfmove_clock >= 16
                        and board.is_fivefold_repetition())):
                value, mate = 0, None
            else:
                # Capturas seguintes primeiro, sem contra-captura:
                # se nenhuma ganha nem no SEE-lite puro, a contra-
                # captura não muda o valor e a varredura dela é
                # dispensada (caso comum quando a resposta defende).
                captures = []
                mate = None
                # Beta 150: captura do alvo que afoga o adversario
                # ou deixa material insuficiente empata na hora —
                # o ganho no papel nao existe (quem ameaca pode
                # nao capturar e manter o material, mas nao ganha
                # a peca). Afogamento so e plausivel com poucas
                # pecas adversarias; o guarda de contagem mantem
                # o custo zero no meio-jogo cheio.
                few_opponent_pieces = (
                    chess.popcount(board.occupied_co[opponent]) <= 3)
                for move in legal:
                    if not board.is_capture(move) and not move.promotion:
                        continue
                    captured = board.piece_at(move.to_square)
                    gain = (_HEURISTIC_CP[captured.piece_type]
                            if captured is not None else
                            100 if board.is_capture(move) else 0)
                    capturer_value = _HEURISTIC_CP[
                        board.piece_at(move.from_square).piece_type]
                    if move.promotion:
                        gain += (_HEURISTIC_CP[move.promotion]
                                 - _HEURISTIC_CP[chess.PAWN])
                        capturer_value = _HEURISTIC_CP[move.promotion]
                    if move.promotion:
                        # Beta 152: recaptura da promoção conferida
                        # simulando o lance, não pelo SEE-lite. Rei
                        # controlando a casa de promoção não recaptura
                        # dama defendida (a torre atrás do peão passa
                        # a defender quando o peão sai da linha, o
                        # que ``attackers`` antes do lance não vê), e
                        # defensor cravado ou que não resolve o xeque
                        # da promoção também não recaptura. Custo só
                        # quando há promoção seguinte possível.
                        board.push(move)
                        try:
                            recapture_cost = (
                                capturer_value if any(
                                    answer.to_square == move.to_square
                                    for answer in board.legal_moves)
                                else 0)
                        finally:
                            board.pop()
                    else:
                        recapture_cost = (
                            capturer_value if _recapture_possible(
                                board, opponent, move.to_square) else 0)
                    draws = False
                    if (board.gives_check(move)
                            or (few_opponent_pieces
                                and gain > recapture_cost)):
                        board.push(move)
                        try:
                            if board.is_checkmate():
                                mate = 2
                            elif (board.is_stalemate()
                                  or board.is_insufficient_material()):
                                draws = True
                        finally:
                            board.pop()
                        if mate == 2:
                            break
                    captures.append((gain, recapture_cost, draws,
                                         move.from_square,
                                         move.to_square))
                if mate is None:
                    # Beta 154: mate quieto seguinte também fecha a
                    # ameaça. Antes só captura/promoção com xeque
                    # contava como mate, então resposta que não
                    # parava o mate de última fileira (torre quieta
                    # na oitava) valia o material parado e a ameaça
                    # de mate precificada não pagava nada. Pré-filtro
                    # barato: mate quieto pousa atacando o rei (zona
                    # do rei, anel de cavalo ou mesma
                    # fileira/coluna/diagonal), descobre deslizante
                    # alinhada com o rei (origem entre ela e o rei)
                    # ou é roque; o gives_check confere o resto.
                    king_square = board.king(opponent)
                    if king_square is not None:
                        king_file = chess.square_file(king_square)
                        king_rank = chess.square_rank(king_square)
                        near_king = (
                            int(board.attacks(king_square))
                            | chess.BB_SQUARES[king_square]
                            | chess.BB_KNIGHT_ATTACKS[king_square])
                        discovered_from = 0
                        for slider_type in (chess.BISHOP, chess.ROOK,
                                            chess.QUEEN):
                            for slider_square in board.pieces(
                                    slider_type, mover):
                                discovered_from |= chess.between(
                                    slider_square, king_square)
                        for move in legal:
                            if (board.is_capture(move)
                                    or move.promotion):
                                continue
                            aligned = (
                                chess.square_file(move.to_square)
                                == king_file
                                or chess.square_rank(move.to_square)
                                == king_rank
                                or abs(chess.square_file(move.to_square)
                                       - king_file)
                                == abs(chess.square_rank(move.to_square)
                                       - king_rank))
                            if (not aligned
                                    and not (chess.BB_SQUARES[
                                        move.to_square] & near_king)
                                    and not (chess.BB_SQUARES[
                                        move.from_square]
                                        & discovered_from)
                                    and not board.is_castling(move)):
                                continue
                            if not board.gives_check(move):
                                continue
                            board.push(move)
                            try:
                                if board.is_checkmate():
                                    mate = 2
                            finally:
                                board.pop()
                            if mate == 2:
                                break
                if mate == 2:
                    value = 9980
                else:
                    best_gain = 0
                    if any(gain > recapture_cost
                           for gain, recapture_cost, *_rest
                           in captures):
                        # Beta 156: contra-captura por captura,
                        # sem contar a peca que captura nem a
                        # capturada (ver _counter_capture_gain);
                        # cache por par origem/destino, porque
                        # varias capturas dividem o mesmo par.
                        counters = {}
                        for (gain, recapture_cost, draws,
                             from_square, to_square) in captures:
                            key = (from_square, to_square)
                            if key not in counters:
                                counters[key] = _counter_capture_gain(
                                    board, mover, opponent,
                                    exclude_square=from_square,
                                    exclude_attacker_square=to_square)
                            counter = counters[key]
                            if draws:
                                # Captura que empata vale o empate
                                # (ganho = -base), nunca o material
                                # no papel; a contra-captura nao
                                # muda empate automatico.
                                best_gain = max(best_gain, -base)
                                continue
                            # O adversário escolhe entre recapturar e
                            # a melhor contra-captura/promoção: o
                            # ganho real desconta a maior das perdas.
                            best_gain = max(
                                best_gain,
                                gain - max(recapture_cost, counter))
                    value = base + best_gain
                if mate is None and value < 0 and _claimable_draw(board):
                    # Quem garfou pode reivindicar o empate em vez de
                    # capturar: piso de empate, como no xeque.
                    value = 0
        finally:
            board.pop()
        if worst_value is None or value < worst_value:
            worst_value, worst_mate = value, mate
            if worst_value <= -9990:
                break
    if worst_value is None:
        # Sem resposta legal o chamador já tratou mate/afogamento;
        # guarda para nunca devolver lixo se a posição mudar.
        return material_cp(board), None
    mate_white = (worst_mate * mover_sign
                  if worst_mate is not None else None)
    return worst_value * mover_sign, mate_white



# Beta 150: a precificacao barata por respostas nasceu para o garfo
# silencioso, mas a logica (pior resposta legal, captura seguinte
# SEE-lite limitada pela contra-captura) vale para qualquer ameaca
# silenciosa que consome o tempo do adversario — a cravada
# (Beta 150), o espeto (Beta 151), a promocao na setima (Beta
# 152), a peca encurralada (Beta 153), a ameaca de mate em 1
# (Beta 154), o ataque descoberto com perna de peao (Beta 155),
# o ataque duplo com perna de peao (Beta 156) e a cravada
# relativa explorada por atacante barato (Beta 157), o defensor
# sobrecarregado (Beta 158), a interferencia (Beta 159), a
# remocao do defensor (Beta 160), o ataque ao defensor
# (Beta 161), a defesa cruzada (Beta 162), a desobstrucao
# (Beta 163), a desobstrucao com defesa cruzada (Beta 164) e a
# sobrecarga do defensor da promocao (Beta 165), a
# desobstrucao en passant (Beta 166), o ataque ao controlador
# da promocao (Beta 167), a remocao do controlador da
# promocao (Beta 168), a interferencia na casa de promocao
# (Beta 169), a desobstrucao da casa de promocao (Beta 170)
# a defesa cruzada da promocao (Beta 171), a desobstrucao
# nela (Beta 173), a desobstrucao en passant nela (Beta 174)
# e a outra perna de rei nela (Beta 175) e a desobstrucao
# nela com rei na outra perna (Beta 176) e o espeto com
# defesa cruzada (Beta 192) e o espeto com peao atras defendido
# so pela frente (Beta 195) usam a mesma
# funcao, sem
# mudar a semantica do garfo.
_quiet_threat_value = _quiet_fork_value


def _heuristic_evaluation(board) -> dict:
    """Beta 137 (500#362): avaliação sem motor para o prazo duro.

    Quando o orçamento da 1ª passada acaba, a posição restante não
    pode disparar busca nova (era assim que 240 lances estouravam o
    teto: cada posição ainda chamava o motor, mesmo que por 0,01 s,
    mais o custo fixo de cada chamada). Material + mobilidade rasa
    mantêm barrinha e classificação plausíveis, marcadas como
    estimadas, sem gastar um milissegundo de Stockfish. Candidatos:
    os melhores lances pela mesma heurística após o lance (captura
    boa sobe, pendurar peça desce), no mesmo formato do motor.
    """
    if board.is_game_over():
        return _terminal_evaluation(board)

    def material_cp(position) -> int:
        total = 0
        for piece in position.piece_map().values():
            value = _HEURISTIC_CP[piece.piece_type]
            total += value if piece.color == chess.WHITE else -value
        return total

    base_cp = material_cp(board)
    mover_is_white = board.turn == chess.WHITE
    # Beta 149 a 167: teto de ameaças silenciosas
    # (garfo, cravada, espeto, promoção na sétima, peça encurralada,
    # ameaça de mate em 1, ataque descoberto, ataque duplo com peão,
    # cravada relativa explorada por atacante barato, defensor
    # sobrecarregado, interferência, remoção do defensor e ataque
    # ao defensor)
    # precificadas por posição. Precificar todas as respostas tem
    # custo por candidato; o gatilho é raro (0 a 1 candidato nas
    # amostras), mas posição construída com muitas peças penduradas
    # não pode estourar o prazo duro que a heurística existe para
    # proteger. Acima do teto, o candidato mantém o valor SEE-lite
    # de antes. A ameaça de mate tem teto próprio menor (2): ela é
    # confirmada lance a lance na cópia, vale mais que qualquer
    # ameaça de peça e não pode ficar sem preço só porque candidatos
    # anteriores na ordem legal consumiram o teto comum. O ataque
    # descoberto (Beta 155) também tem teto próprio (2) pelo mesmo
    # motivo: é ameaça dupla conferida nas duas pernas e não pode
    # ficar sem preço porque o teto comum acabou antes dele. O
    # ataque duplo com perna de peão (Beta 156), a cravada
    # relativa (Beta 157), o defensor sobrecarregado (Beta 158), a
    # interferência (Beta 159), a remoção do defensor (Beta 160), o
    # ataque ao defensor (Beta 161), a defesa cruzada (Beta 162),
    # a desobstrução (Beta 163) e a desobstrução com defesa
    # cruzada (Beta 164), a sobrecarga da promocao (Beta 165), a
    # desobstrucao en passant (Beta 166), o ataque ao
    # controlador da promocao (Beta 167), a remocao do
    # controlador da promocao (Beta 168), a interferencia na
    # casa de promocao (Beta 169), a desobstrucao da casa de
    # promocao (Beta 170), a defesa cruzada da promocao
    # (Beta 171), a desobstrucao nela (Beta 173), a
    # desobstrucao en passant nela (Beta 174), a outra perna
    # de rei nela (Beta 175), a desobstrucao nela com rei na
    # outra perna (Beta 176), a desobstrucao en passant nela
    # com rei na outra perna (Beta 177) e o peao movido
    # desobstruindo nela com rei na outra perna (Beta 178) e o
    # peao chegando a setima desobstruindo nela com rei na outra
    # perna (Beta 179) e a defesa nova da casa de promocao com
    # controlador rei unico (Beta 180) e o rei movido defendendo
    # a casa de promocao com controlador rei unico (Beta 181)
    # idem. O espeto com defesa cruzada (Beta 192) idem,
    # com teto proprio.
    quiet_threats_priced = 0
    mate_threats_priced = 0
    discovered_threats_priced = 0
    double_attack_threats_priced = 0
    relative_pin_threats_priced = 0
    overloaded_defender_threats_priced = 0
    interference_threats_priced = 0
    defender_removal_threats_priced = 0
    defender_attack_threats_priced = 0
    cross_defense_threats_priced = 0
    clearance_threats_priced = 0
    clearance_cross_defense_threats_priced = 0
    promotion_overload_threats_priced = 0
    en_passant_clearance_threats_priced = 0
    promotion_controller_attack_threats_priced = 0
    promotion_controller_removal_threats_priced = 0
    promotion_interference_threats_priced = 0
    promotion_clearance_threats_priced = 0
    promotion_cross_defense_threats_priced = 0
    promotion_cross_clearance_threats_priced = 0
    promotion_cross_ep_clearance_threats_priced = 0
    promotion_cross_king_leg_threats_priced = 0
    promotion_cross_clearance_king_leg_threats_priced = 0
    promotion_cross_ep_clearance_king_leg_threats_priced = 0
    promotion_cross_pawn_clearance_king_leg_threats_priced = 0
    promotion_cross_arriving_pawn_clearance_king_leg_threats_priced = 0
    promotion_king_controller_defense_threats_priced = 0
    promotion_king_controller_king_defense_threats_priced = 0
    promotion_king_controller_pawn_defense_threats_priced = 0
    promotion_king_controller_discovered_defense_threats_priced = 0
    promotion_king_controller_discovered_capture_threats_priced = 0
    promotion_capture_controller_removal_threats_priced = 0
    defender_removal_king_threats_priced = 0
    trapped_defender_removal_threats_priced = 0
    defender_removal_king_discovered_threats_priced = 0
    skewer_cross_defense_threats_priced = 0
    double_attack_cross_defense_threats_priced = 0
    discovered_cross_defense_threats_priced = 0
    skewer_cross_defense_pawn_threats_priced = 0
    discovered_pawn_cross_defense_threats_priced = 0
    discovered_pawn_cross_defense_gain_threats_priced = 0
    scored = []
    for move in board.legal_moves:
        # Beta 150: material imediato do candidato (perspectiva de
        # quem move), para desempatar cp igual a favor do ganho ja
        # realizado: capturar o peao agora e cravar o peao para
        # capturar depois valem o mesmo cp, mas a captura imediata
        # nao depende de resposta nenhuma e fica no topo.
        captured = board.piece_at(move.to_square)
        immediate_cp = base_cp * (1 if mover_is_white else -1)
        # Beta 160: a remocao do defensor so dispara em captura;
        # guardar aqui evita copia da posicao anterior em lance
        # quieto (``captured`` e reusado na SEE-lite das respostas).
        candidate_capture = (captured is not None
                             or board.is_en_passant(move))
        # Beta 166: a desobstrucao en passant so dispara na
        # captura en passant; guardar aqui evita reconstruir a
        # posicao anterior para saber se um peao saiu da linha.
        candidate_en_passant = board.is_en_passant(move)
        if captured is not None:
            immediate_cp += _HEURISTIC_CP[captured.piece_type]
        elif board.is_en_passant(move):
            immediate_cp += _HEURISTIC_CP[chess.PAWN]
        if move.promotion:
            immediate_cp += (_HEURISTIC_CP[move.promotion]
                             - _HEURISTIC_CP[chess.PAWN])
        board.push(move)
        try:
            if board.is_checkmate():
                # Beta 143: mate em 1 é mate de verdade também na
                # heurística (mate=+1/-1 na perspectiva das brancas,
                # cp na convenção do _score_white). Antes mate=None
                # e cp saturado na curva: perder o mate em 1 caía no
                # desconto de posição ganha e virava "ouro", sem o
                # piso de mate perdido dos minerais; e a posição
                # seguinte com mate em 1 do adversário não gerava o
                # piso de mate cedido.
                cp_after = 9990 if mover_is_white else -9990
                mate_after = 1 if mover_is_white else -1
            elif (board.is_stalemate()
                    or board.is_insufficient_material()
                    or board.is_seventyfive_moves()
                    or (board.halfmove_clock >= 16
                        and board.is_fivefold_repetition())):
                # Beta 144: empate automatico (75 lances/quinntupla,
                # mesma guarda de custo de _position_features) tambem
                # e cp 0 na heuristica. Antes, lance de dama que
                # empatava posicao ganha valia o material cheio,
                # ocupava o topo dos candidatos e o mineral saia
                # "melhor"; o lance de peao que zerava o relogio e
                # mantinha a vitoria ficava fora dos candidatos.
                # Mate continua tendo precedencia (ramo acima).
                cp_after = 0
                mate_after = None
            elif _claimable_draw(board):
                # Beta 145: o lance entrega ao adversário a
                # reivindicação de empate (50 lances/tripla). Quem
                # está ganhando perde a vitória (vale 0); quem está
                # perdendo não ganha nada, porque o adversário não
                # reivindica — o valor continua o material.
                material = material_cp(board)
                cp_after = min(0, material) if mover_is_white else max(0, material)
                mate_after = None
            else:
                cp_after = material_cp(board)
                mate_after = None
                # Beta 145: SEE-lite de capturas. Antes o candidato
                # valia só o material após o próprio lance: capturar
                # peão defendido com a dama saía "excelente" e o
                # lance seguro parecia perda. Agora cada captura
                # legal do adversário é precificada (peça capturada,
                # promoção, recaptura se a casa é defendida) e o
                # candidato vale a pior resposta — o adversário pode
                # recusar, então nunca acima do material imediato.
                # Beta 148: defensor cravado no rei não conta como
                # recaptura (ver _recapture_possible).
                # Beta 146: resposta forçada sem captura também é
                # precificada. Antes, lance que permitia mate em 1
                # sem captura (ex.: capturar peão e levar torre na
                # última fileira) ocupava o topo dos candidatos e o
                # lance seguro parecia perda; e promoção sem captura
                # do adversário não custava nada no papel, então
                # ignorar o peão prestes a virar dama empatava com
                # controlar a casa de promoção. Xeque que não é mate
                # segue sem preço (só o mate muda a natureza do
                # lance); promoção defendida é recapturada na conta,
                # como na captura com promoção.
                mover_sign = 1 if mover_is_white else -1
                worst_mover_cp = cp_after * mover_sign
                for reply in board.legal_moves:
                    is_capture = board.is_capture(reply)
                    if (not is_capture and not reply.promotion
                            and not board.gives_check(reply)):
                        continue
                    if is_capture:
                        captured = board.piece_at(reply.to_square)
                        captured_value = (
                            _HEURISTIC_CP[captured.piece_type]
                            if captured is not None else 100)
                        capturer = board.piece_at(reply.from_square)
                        capturer_value = _HEURISTIC_CP[capturer.piece_type]
                        promotion_gain = 0
                        if reply.promotion:
                            promotion_gain = (
                                _HEURISTIC_CP[reply.promotion]
                                - _HEURISTIC_CP[chess.PAWN])
                            capturer_value = _HEURISTIC_CP[reply.promotion]
                        # Beta 148: defensor cravado nao recaptura.
                        defended = _recapture_possible(
                            board,
                            chess.WHITE if mover_is_white else chess.BLACK,
                            reply.to_square)
                        reply_cp = (cp_after * mover_sign - captured_value
                                    - promotion_gain
                                    + (capturer_value if defended else 0))
                    elif reply.promotion:
                        promotion_gain = (
                            _HEURISTIC_CP[reply.promotion]
                            - _HEURISTIC_CP[chess.PAWN])
                        # Beta 148: defensor cravado nao recaptura.
                        defended = _recapture_possible(
                            board,
                            chess.WHITE if mover_is_white else chess.BLACK,
                            reply.to_square)
                        reply_cp = (cp_after * mover_sign - promotion_gain
                                    + (_HEURISTIC_CP[reply.promotion]
                                       if defended else 0))
                    else:
                        # Xeque sem captura/promoção: só vale se for
                        # mate (conferido logo abaixo); sem mate, o
                        # candidato mantém o material imediato.
                        reply_cp = cp_after * mover_sign
                    # Resposta que é mate vale mate, não material.
                    board.push(reply)
                    try:
                        if board.is_checkmate():
                            reply_cp = -9990
                            mate_after = -1 if mover_is_white else 1
                    finally:
                        board.pop()
                    if reply_cp < worst_mover_cp:
                        worst_mover_cp = reply_cp
                        if reply_cp <= -9990:
                            break
                cp_after = worst_mover_cp * mover_sign
                if board.is_check():
                    # Beta 147: xeque consome o tempo do adversário;
                    # o valor exato por resposta (material + captura
                    # seguinte ou mate em 2) substitui a SEE-lite,
                    # que não enxergava a peça ganha pelo xeque.
                    cp_after, mate_after = _forced_reply_value(
                        board, mover_is_white, material_cp)
                elif mate_after is None:
                    # Beta 149 a 167: garfo, cravada, espeto,
                    # promoção na sétima, peça encurralada, ameaça
                    # de mate em 1, ataque descoberto, ataque duplo
                    # com peão, cravada relativa, defensor
                    # sobrecarregado, interferência, remoção do
                    # defensor e ataque ao defensor silenciosos
                    # também
                    # consomem o tempo do adversário — ele salva um
                    # alvo e perde o outro, defende/bloqueia a
                    # cravada, tira a peça da frente do espeto e
                    # perde a de trás, para o peão prestes a virar
                    # dama, defende a peça sem fuga, para o mate,
                    # salva a peça da linha descoberta e perde o
                    # peão, segura a peça cravada na dama e perde
                    # ela para o atacante barato, recaptura a isca
                    # e abandona a peça que o defensor protegia,
                    # perde a peça cuja defesa a interferência
                    # cortou, perde o alvo cujo defensor único
                    # foi capturado, salva o defensor atacado e
                    # abandona o alvo que ele defendia ou salva o
                    # alvo que defendia o outro e abandona esse
                    # outro, salva o alvo da linha desobstruída
                    # e perde o outro ou salva o defensor que a
                    # linha desobstruída atacou e abandona o alvo
                    # que só ele defendia, recaptura a isca e
                    # libera a casa de promoção ou mantém a
                    # captura da isca, salva o alvo que a captura
                    # en passant desobstruiu e perde o outro, fica
                    # com o controlador da promocao e perde ele,
                    # bloqueia a casa e perde ele para quem a
                    # defende ou foge e libera a promocao, salvo
                    # defesa
                    # dupla/captura do atacante/contra-xeque, que a
                    # precificação por respostas enxerga. Sem isto,
                    # a ameaça valia o material parado e empatava
                    # com lance quieto.
                    # Mate sofrido na resposta (mate_after da
                    # SEE-lite) dispensa a precificação: o candidato
                    # já vale mate contra.
                    other_threat = quiet_threats_priced < 4 and (
                        _quiet_fork_threat(board, mover_is_white)
                        or _quiet_pin_threat(board, mover_is_white, move)
                        or _quiet_skewer_threat(board, mover_is_white,
                                                move)
                        or _quiet_promotion_threat(
                            board, mover_is_white, move)
                        or _quiet_trapped_threat(
                            board, mover_is_white, move))
                    mate_threat = (not other_threat
                                   and mate_threats_priced < 2
                                   and _quiet_mate_threat(
                                       board, mover_is_white, move))
                    # Beta 155: descoberto só é conferido se os
                    # gatilhos anteriores não precificaram o lance
                    # (a precificação é a mesma) e dentro do teto
                    # próprio dele.
                    discovered_threat = (
                        not other_threat and not mate_threat
                        and discovered_threats_priced < 2
                        and _quiet_discovered_threat(
                            board, mover_is_white, move))
                    # Beta 156: ataque duplo idem, no teto proprio.
                    double_attack_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and double_attack_threats_priced < 2
                        and _quiet_double_attack_threat(
                            board, mover_is_white, move))
                    # Beta 157: cravada relativa idem, no teto
                    # proprio, depois dos gatilhos anteriores para
                    # nao mudar a ordem de precificacao deles.
                    relative_pin_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and relative_pin_threats_priced < 2
                        and _quiet_relative_pin_threat(
                            board, mover_is_white, move))
                    # Beta 158: defensor sobrecarregado idem, no
                    # teto proprio, depois dos gatilhos anteriores
                    # para nao mudar a ordem de precificacao deles.
                    overloaded_defender_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and overloaded_defender_threats_priced < 2
                        and _quiet_overloaded_defender_threat(
                            board, mover_is_white, move))
                    # Beta 159: interferencia idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior.
                    interference_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and interference_threats_priced < 2
                        and _quiet_interference_threat(
                            board, mover_is_white, move))
                    # Beta 160: remocao do defensor idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior.
                    defender_removal_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and defender_removal_threats_priced < 2
                        and _quiet_defender_removal_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 161: ataque ao defensor idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior.
                    defender_attack_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and defender_attack_threats_priced < 2
                        and _quiet_defender_attack_threat(
                            board, mover_is_white, move))
                    # Beta 162: defesa cruzada idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior.
                    cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and cross_defense_threats_priced < 2
                        and _quiet_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 163: desobstrucao idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior.
                    clearance_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and clearance_threats_priced < 2
                        and _quiet_clearance_threat(
                            board, mover_is_white, move))
                    # Beta 164: desobstrucao com defesa cruzada
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior.
                    clearance_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and clearance_cross_defense_threats_priced < 2
                        and _quiet_clearance_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 165: sobrecarga do defensor da
                    # promocao idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior.
                    promotion_overload_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and promotion_overload_threats_priced < 2
                        and _quiet_promotion_overload_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 166: desobstrucao en passant idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior.
                    en_passant_clearance_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and en_passant_clearance_threats_priced < 2
                        and _quiet_en_passant_clearance_threat(
                            board, mover_is_white, move,
                            was_en_passant=candidate_en_passant))
                    # Beta 167: ataque ao controlador da
                    # promocao idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior.
                    promotion_controller_attack_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and promotion_controller_attack_threats_priced < 2
                        and _quiet_promotion_controller_attack_threat(
                            board, mover_is_white, move))
                    # Beta 168: remocao do controlador da
                    # promocao idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior.
                    promotion_controller_removal_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and promotion_controller_removal_threats_priced < 2
                        and _quiet_promotion_controller_removal_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 169: interferencia na casa de
                    # promocao idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior.
                    promotion_interference_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and promotion_interference_threats_priced < 2
                        and _quiet_promotion_interference_threat(
                            board, mover_is_white, move))
                    # Beta 170: desobstrucao da casa de promocao
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior.
                    promotion_clearance_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and promotion_clearance_threats_priced < 2
                        and _quiet_promotion_clearance_threat(
                            board, mover_is_white, move))
                    # Beta 171: defesa cruzada da promocao idem,
                    # no teto proprio, por ultimo na cadeia para
                    # nao mudar a ordem de precificacao anterior.
                    promotion_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and promotion_cross_defense_threats_priced < 2
                        and _quiet_promotion_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 173: desobstrucao na defesa cruzada da
                    # promocao idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior.
                    promotion_cross_clearance_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and promotion_cross_clearance_threats_priced < 2
                        and _quiet_promotion_cross_clearance_threat(
                            board, mover_is_white, move))
                    # Beta 174: desobstrucao en passant na defesa
                    # cruzada da promocao idem, no teto proprio,
                    # por ultimo na cadeia para nao mudar a ordem
                    # de precificacao anterior.
                    promotion_cross_ep_clearance_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and promotion_cross_ep_clearance_threats_priced < 2
                        and _quiet_promotion_cross_en_passant_clearance_threat(
                            board, mover_is_white, move,
                            was_en_passant=candidate_en_passant))
                    # Beta 175: outra perna de rei na defesa
                    # cruzada da promocao idem, no teto proprio,
                    # por ultimo na cadeia para nao mudar a ordem
                    # de precificacao anterior.
                    promotion_cross_king_leg_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and promotion_cross_king_leg_threats_priced < 2
                        and _quiet_promotion_cross_king_leg_threat(
                            board, mover_is_white, move))
                    # Beta 176: desobstrucao na defesa cruzada da
                    # promocao com rei na outra perna idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior.
                    promotion_cross_clearance_king_leg_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and promotion_cross_clearance_king_leg_threats_priced < 2
                        and _quiet_promotion_cross_clearance_king_leg_threat(
                            board, mover_is_white, move))
                    # Beta 177: desobstrucao en passant na defesa
                    # cruzada da promocao com rei na outra perna
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior.
                    promotion_cross_ep_clearance_king_leg_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and promotion_cross_ep_clearance_king_leg_threats_priced < 2
                        and _quiet_promotion_cross_en_passant_clearance_king_leg_threat(
                            board, mover_is_white, move,
                            was_en_passant=candidate_en_passant))
                    # Beta 178: peao movido desobstruindo na defesa
                    # cruzada da promocao com rei na outra perna
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior.
                    promotion_cross_pawn_clearance_king_leg_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and promotion_cross_pawn_clearance_king_leg_threats_priced < 2
                        and _quiet_promotion_cross_pawn_clearance_king_leg_threat(
                            board, mover_is_white, move,
                            was_en_passant=candidate_en_passant))
                    # Beta 179: peao chegando a setima
                    # desobstruindo na defesa cruzada da promocao
                    # com rei na outra perna idem, no teto
                    # proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (e
                    # sem duplicar a ameaca de promocao da
                    # Beta 152, que nao dispara com controlador
                    # unico na casa).
                    promotion_cross_arriving_pawn_clearance_king_leg_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and promotion_cross_arriving_pawn_clearance_king_leg_threats_priced < 2
                        and _quiet_promotion_cross_arriving_pawn_clearance_king_leg_threat(
                            board, mover_is_white, move,
                            was_en_passant=candidate_en_passant))
                    # Beta 180: defesa nova da casa de promocao
                    # com controlador rei unico idem, no teto
                    # proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (e
                    # sem duplicar a ameaca de promocao da
                    # Beta 152, em que o peao chega a setima
                    # neste lance; aqui quem se move e o
                    # defensor e o peao ja estava la).
                    promotion_king_controller_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and promotion_king_controller_defense_threats_priced < 2
                        and _quiet_promotion_king_controller_defense_threat(
                            board, mover_is_white, move))
                    # Beta 181: rei movido defendendo a casa de
                    # promocao com controlador rei unico idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (a
                    # Beta 180 cobre a defensora movida que nao e
                    # o rei; aqui quem se move e o proprio rei).
                    promotion_king_controller_king_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and promotion_king_controller_king_defense_threats_priced < 2
                        and _quiet_promotion_king_controller_king_defense_threat(
                            board, mover_is_white, move))
                    # Beta 182: peao movido defendendo a casa de
                    # promocao com controlador rei unico idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (a
                    # Beta 152 precifica quando a promocao do
                    # proprio peao movido ja ganhava; aqui ela
                    # esta parada e quem destrava e a defesa da
                    # casa vizinha).
                    promotion_king_controller_pawn_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and promotion_king_controller_pawn_defense_threats_priced < 2
                        and _quiet_promotion_king_controller_pawn_defense_threat(
                            board, mover_is_white, move))
                    # Beta 183: defesa descoberta da casa de
                    # promocao com controlador rei unico idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (as
                    # Betas 180 a 182 cobrem a defensora movida;
                    # aqui a defensora e uma terceira peca cuja
                    # linha o lance desobstruiu).
                    promotion_king_controller_discovered_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and promotion_king_controller_discovered_defense_threats_priced < 2
                        and _quiet_promotion_king_controller_discovered_defense_threat(
                            board, mover_is_white, move))
                    # Beta 184: defesa descoberta capturando
                    # o segundo controlador da casa de promocao
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior (a Beta 183 cobre a desobstrucao
                    # sem captura de controlador; aqui a capturada
                    # era o segundo controlador ao lado do rei).
                    promotion_king_controller_discovered_capture_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and promotion_king_controller_discovered_capture_threats_priced < 2
                        and _quiet_promotion_king_controller_discovered_capture_threat(
                            board, mover_is_white, move))
                    # Beta 185: remocao do controlador unico da
                    # diagonal de promocao com a casa da frente
                    # ocupada (promocao so por captura) idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (as
                    # Betas 168 e 180 a 184 cobrem a casa da frente
                    # vazia; aqui ela segue ocupada).
                    promotion_capture_controller_removal_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and promotion_capture_controller_removal_threats_priced < 2
                        and _quiet_promotion_capture_controller_removal_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 186: remocao do defensor unico com o rei
                    # como unico recapturador e a peca movida
                    # defendida idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior (a Beta 160 cobre o
                    # recapturador que nao e o rei; aqui so o rei
                    # ataca a casa e esta impedido pela defesa).
                    defender_removal_king_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and defender_removal_king_threats_priced < 2
                        and _quiet_defender_removal_king_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 188: captura do defensor unico do alvo
                    # encurralado idem, no teto proprio, por ultimo
                    # na cadeia para nao mudar a ordem de
                    # precificacao anterior (a Beta 153 cobre a
                    # peca movida atacando ou cobrindo fuga; aqui a
                    # peca movida nao ataca o alvo).
                    trapped_defender_removal_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and trapped_defender_removal_threats_priced < 2
                        and _quiet_trapped_defender_removal_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 189: remocao do defensor unico com rei
                    # impedido e atacante descoberto idem, no teto
                    # proprio, por ultimo na cadeia para nao mudar
                    # a ordem de precificacao anterior (a Beta 186
                    # cobre o atacante que ja atacava antes; aqui
                    # so o descoberto ataca depois).
                    defender_removal_king_discovered_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and defender_removal_king_discovered_threats_priced < 2
                        and _quiet_defender_removal_king_discovered_threat(
                            board, mover_is_white, move,
                            was_capture=candidate_capture))
                    # Beta 192: espeto com defesa cruzada idem,
                    # no teto proprio, por ultimo na cadeia para
                    # nao mudar a ordem de precificacao anterior
                    # (a Beta 151 exige ganho de um peao nas duas
                    # pernas; aqui a de tras so e defendida pela
                    # da frente).
                    skewer_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and skewer_cross_defense_threats_priced < 2
                        and _quiet_skewer_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 193: ataque duplo com defesa cruzada
                    # e movida pendurada idem, no teto proprio,
                    # por ultimo na cadeia para nao mudar a ordem
                    # de precificacao anterior (a Beta 162 exige
                    # a movida defendida).
                    double_attack_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and not skewer_cross_defense_threat
                        and double_attack_cross_defense_threats_priced < 2
                        and _quiet_double_attack_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 194: descoberto com defesa cruzada
                    # idem, no teto proprio, por ultimo na cadeia
                    # para nao mudar a ordem de precificacao
                    # anterior (a Beta 155 exige ganho na perna
                    # da movida e a Beta 162 exige os dois alvos
                    # atacados pela movida).
                    discovered_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and not skewer_cross_defense_threat
                        and not double_attack_cross_defense_threat
                        and discovered_cross_defense_threats_priced < 2
                        and _quiet_discovered_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 195: espeto com peao atras idem, no
                    # teto proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (a
                    # Beta 192 exclui o peao como peca de tras).
                    skewer_cross_defense_pawn_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and not skewer_cross_defense_threat
                        and not double_attack_cross_defense_threat
                        and not discovered_cross_defense_threat
                        and skewer_cross_defense_pawn_threats_priced < 2
                        and _quiet_skewer_cross_defense_pawn_threat(
                            board, mover_is_white, move))
                    # Beta 197: descoberto em peao com defesa
                    # cruzada idem, no teto proprio, por ultimo na
                    # cadeia para nao mudar a ordem de
                    # precificacao anterior (a Beta 155 exige
                    # ganho na perna da movida e a Beta 194 exige
                    # o alvo descoberto de peca maior).
                    discovered_pawn_cross_defense_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and not skewer_cross_defense_threat
                        and not double_attack_cross_defense_threat
                        and not discovered_cross_defense_threat
                        and not skewer_cross_defense_pawn_threat
                        and discovered_pawn_cross_defense_threats_priced < 2
                        and _quiet_discovered_pawn_cross_defense_threat(
                            board, mover_is_white, move))
                    # Beta 198: descoberto em peao com defesa
                    # mutua e ganho na peca maior idem, no teto
                    # proprio, por ultimo na cadeia para nao
                    # mudar a ordem de precificacao anterior (a
                    # Beta 197 exige ganho abaixo de um peao na
                    # peca maior).
                    discovered_pawn_cross_defense_gain_threat = (
                        not other_threat and not mate_threat
                        and not discovered_threat
                        and not double_attack_threat
                        and not relative_pin_threat
                        and not overloaded_defender_threat
                        and not interference_threat
                        and not defender_removal_threat
                        and not defender_attack_threat
                        and not cross_defense_threat
                        and not clearance_threat
                        and not clearance_cross_defense_threat
                        and not promotion_overload_threat
                        and not en_passant_clearance_threat
                        and not promotion_controller_attack_threat
                        and not promotion_controller_removal_threat
                        and not promotion_interference_threat
                        and not promotion_clearance_threat
                        and not promotion_cross_defense_threat
                        and not promotion_cross_clearance_threat
                        and not promotion_cross_ep_clearance_threat
                        and not promotion_cross_king_leg_threat
                        and not promotion_cross_clearance_king_leg_threat
                        and not promotion_cross_ep_clearance_king_leg_threat
                        and not promotion_cross_pawn_clearance_king_leg_threat
                        and not promotion_cross_arriving_pawn_clearance_king_leg_threat
                        and not promotion_king_controller_defense_threat
                        and not promotion_king_controller_king_defense_threat
                        and not promotion_king_controller_pawn_defense_threat
                        and not promotion_king_controller_discovered_defense_threat
                        and not promotion_king_controller_discovered_capture_threat
                        and not promotion_capture_controller_removal_threat
                        and not defender_removal_king_threat
                        and not trapped_defender_removal_threat
                        and not defender_removal_king_discovered_threat
                        and not skewer_cross_defense_threat
                        and not double_attack_cross_defense_threat
                        and not discovered_cross_defense_threat
                        and not skewer_cross_defense_pawn_threat
                        and not discovered_pawn_cross_defense_threat
                        and discovered_pawn_cross_defense_gain_threats_priced < 2
                        and _quiet_discovered_pawn_cross_defense_gain_threat(
                            board, mover_is_white, move))
                    if (other_threat or mate_threat or discovered_threat
                            or double_attack_threat
                            or relative_pin_threat
                            or overloaded_defender_threat
                            or interference_threat
                            or defender_removal_threat
                            or defender_attack_threat
                            or cross_defense_threat
                            or clearance_threat
                            or clearance_cross_defense_threat
                            or promotion_overload_threat
                            or en_passant_clearance_threat
                            or promotion_controller_attack_threat
                            or promotion_controller_removal_threat
                            or promotion_interference_threat
                            or promotion_clearance_threat
                            or promotion_cross_defense_threat
                            or promotion_cross_clearance_threat
                            or promotion_cross_ep_clearance_threat
                            or promotion_cross_king_leg_threat
                            or promotion_cross_clearance_king_leg_threat
                            or promotion_cross_ep_clearance_king_leg_threat
                            or promotion_cross_pawn_clearance_king_leg_threat
                            or promotion_cross_arriving_pawn_clearance_king_leg_threat
                            or promotion_king_controller_defense_threat
                            or promotion_king_controller_king_defense_threat
                            or promotion_king_controller_pawn_defense_threat
                            or promotion_king_controller_discovered_defense_threat
                            or promotion_king_controller_discovered_capture_threat
                            or promotion_capture_controller_removal_threat
                            or defender_removal_king_threat
                            or trapped_defender_removal_threat
                            or defender_removal_king_discovered_threat
                            or skewer_cross_defense_threat
                            or double_attack_cross_defense_threat
                            or discovered_cross_defense_threat
                            or skewer_cross_defense_pawn_threat
                            or discovered_pawn_cross_defense_threat
                            or discovered_pawn_cross_defense_gain_threat):
                        if mate_threat:
                            mate_threats_priced += 1
                        elif discovered_threat:
                            discovered_threats_priced += 1
                        elif double_attack_threat:
                            double_attack_threats_priced += 1
                        elif relative_pin_threat:
                            relative_pin_threats_priced += 1
                        elif overloaded_defender_threat:
                            overloaded_defender_threats_priced += 1
                        elif interference_threat:
                            interference_threats_priced += 1
                        elif defender_removal_threat:
                            defender_removal_threats_priced += 1
                        elif defender_attack_threat:
                            defender_attack_threats_priced += 1
                        elif cross_defense_threat:
                            cross_defense_threats_priced += 1
                        elif clearance_threat:
                            clearance_threats_priced += 1
                        elif clearance_cross_defense_threat:
                            clearance_cross_defense_threats_priced += 1
                        elif promotion_overload_threat:
                            promotion_overload_threats_priced += 1
                        elif en_passant_clearance_threat:
                            en_passant_clearance_threats_priced += 1
                        elif promotion_controller_attack_threat:
                            promotion_controller_attack_threats_priced += 1
                        elif promotion_controller_removal_threat:
                            promotion_controller_removal_threats_priced += 1
                        elif promotion_interference_threat:
                            promotion_interference_threats_priced += 1
                        elif promotion_clearance_threat:
                            promotion_clearance_threats_priced += 1
                        elif promotion_cross_defense_threat:
                            promotion_cross_defense_threats_priced += 1
                        elif promotion_cross_clearance_threat:
                            promotion_cross_clearance_threats_priced += 1
                        elif promotion_cross_ep_clearance_threat:
                            promotion_cross_ep_clearance_threats_priced += 1
                        elif promotion_cross_king_leg_threat:
                            promotion_cross_king_leg_threats_priced += 1
                        elif promotion_cross_clearance_king_leg_threat:
                            promotion_cross_clearance_king_leg_threats_priced += 1
                        elif promotion_cross_ep_clearance_king_leg_threat:
                            promotion_cross_ep_clearance_king_leg_threats_priced += 1
                        elif promotion_cross_pawn_clearance_king_leg_threat:
                            promotion_cross_pawn_clearance_king_leg_threats_priced += 1
                        elif promotion_cross_arriving_pawn_clearance_king_leg_threat:
                            promotion_cross_arriving_pawn_clearance_king_leg_threats_priced += 1
                        elif promotion_king_controller_defense_threat:
                            promotion_king_controller_defense_threats_priced += 1
                        elif promotion_king_controller_king_defense_threat:
                            promotion_king_controller_king_defense_threats_priced += 1
                        elif promotion_king_controller_pawn_defense_threat:
                            promotion_king_controller_pawn_defense_threats_priced += 1
                        elif promotion_king_controller_discovered_defense_threat:
                            promotion_king_controller_discovered_defense_threats_priced += 1
                        elif promotion_king_controller_discovered_capture_threat:
                            promotion_king_controller_discovered_capture_threats_priced += 1
                        elif promotion_capture_controller_removal_threat:
                            promotion_capture_controller_removal_threats_priced += 1
                        elif defender_removal_king_threat:
                            defender_removal_king_threats_priced += 1
                        elif trapped_defender_removal_threat:
                            trapped_defender_removal_threats_priced += 1
                        elif defender_removal_king_discovered_threat:
                            defender_removal_king_discovered_threats_priced += 1
                        elif skewer_cross_defense_threat:
                            skewer_cross_defense_threats_priced += 1
                        elif double_attack_cross_defense_threat:
                            double_attack_cross_defense_threats_priced += 1
                        elif discovered_cross_defense_threat:
                            discovered_cross_defense_threats_priced += 1
                        elif skewer_cross_defense_pawn_threat:
                            skewer_cross_defense_pawn_threats_priced += 1
                        elif discovered_pawn_cross_defense_threat:
                            discovered_pawn_cross_defense_threats_priced += 1
                        elif discovered_pawn_cross_defense_gain_threat:
                            discovered_pawn_cross_defense_gain_threats_priced += 1
                        else:
                            quiet_threats_priced += 1
                        cp_after, mate_after = _quiet_threat_value(
                            board, mover_is_white, material_cp)
        finally:
            board.pop()
        scored.append((move.uci(), cp_after, mate_after, immediate_cp))
    scored.sort(key=lambda item: (-item[1] if mover_is_white else item[1],
                                  -item[3], item[0]))
    candidates = [{
        'uci': uci,
        'cp': cp_after,
        'mate': mate_after,
        'win_white': expected_white(cp_after, mate_after),
        'depth': None,
    } for uci, cp_after, mate_after, _imm
        in scored[:ANALYSIS_FIRST_PASS_MULTIPV]]
    best_cp = candidates[0]['cp'] if candidates else base_cp
    best_mate = candidates[0]['mate'] if candidates else None
    if best_mate is None and _claimable_draw(board):
        # Beta 145: quem move pode reivindicar o empate em vez de
        # jogar — a posição nunca vale menos que o empate para ele.
        best_cp = max(0, best_cp) if mover_is_white else min(0, best_cp)
    return {
        'cp': best_cp,
        'mate': best_mate,
        'win_white': expected_white(best_cp, best_mate),
        'candidates': candidates,
        'depth': None,
        'seconds': 0.0,
        # multipv = candidatos entregues: o _build_contexts não pode
        # concluir escassez de alternativas a partir de lista curta
        # heurística como se fosse MultiPV completo do motor.
        'multipv': len(candidates),
        'estimated': True,
    }


def _extract_candidates(infos, board: chess.Board) -> list[dict]:
    """Normaliza a saída MultiPV; ignora linhas podres, nunca quebra."""
    if isinstance(infos, dict):
        infos = [infos]
    candidates = []
    legal_ucis = {move.uci() for move in board.legal_moves}
    for engine_rank, info in enumerate(infos or []):
        if not isinstance(info, dict) or info.get('score') is None:
            continue
        pv = info.get('pv') or []
        if not pv:
            continue
        try:
            move = pv[0]
            uci = move.uci()
            if uci not in legal_ucis:
                continue
            cp, mate = _score_white(info['score'])
            if mate == 0:
                # Beta 132 (500#378): mate 0 perde o sinal no _score_white;
                # quem esta a mover levou mate.
                cp = -10000 if board.turn == chess.WHITE else 10000
        except Exception:
            continue
        depth = info.get('depth')
        # Beta 75: depth NaN/infinito derrubava a extração inteira.
        depth = (_safe_count(depth, 0, 999)
                 if isinstance(depth, (int, float))
                 and not isinstance(depth, bool)
                 and math.isfinite(float(depth)) else None)
        candidates.append({
            'uci': uci,
            'cp': cp,
            'mate': mate,
            'win_white': expected_white(cp, mate),
            'depth': depth,
            '_engine_rank': engine_rank,
        })
    # Beta 74: ordena pela escala esperada e, no empate dela (ex.:
    # +1600cp e +3000cp têm o mesmo valor após o teto da curva), pelo
    # cp de quem move e pela ordem original do motor. O desempate por
    # UCI da Beta 73 podia eleger a2a3 (+1600) acima de e2e4 (+3000).
    mover_is_white = board.turn == chess.WHITE

    def sort_key(candidate):
        expected = (candidate['win_white'] if mover_is_white
                    else 100.0 - candidate['win_white'])
        cp_mover = candidate['cp'] if mover_is_white else -candidate['cp']
        return (-expected, -cp_mover, candidate['_engine_rank'])

    candidates.sort(key=sort_key)
    # Beta 75: linha duplicada do motor fica com a melhor avaliação,
    # não com a primeira que apareceu (que podia ser a pior).
    deduped = []
    seen = set()
    for candidate in candidates:
        if candidate['uci'] in seen:
            continue
        seen.add(candidate['uci'])
        candidate.pop('_engine_rank', None)
        deduped.append(candidate)
    return deduped


def _evaluate_position(engine, board, seconds, multipv) -> dict:
    if board.is_game_over():
        return _terminal_evaluation(board)
    legal_count = board.legal_moves.count()
    # Beta 75: tempo/MultiPV NaN, infinito ou negativo vindos de
    # chamador/teste não podem virar busca inválida nem exceção.
    # Beta 143: teto alinhado ao maior refinamento configurável
    # (10 s); valor absurdo continua cortado, nunca busca infinita.
    seconds = _finite_clamp(seconds, 0.01, ANALYSIS_MAX_POSITION_SECONDS,
                            0.05)
    multipv = max(1, min(_safe_count(multipv, 1, 64) or 1, legal_count))
    infos = engine.analyse(
        board,
        chess.engine.Limit(time=seconds),
        multipv=multipv,
    )
    candidates = _extract_candidates(infos, board)
    if not candidates:
        raise RuntimeError('Stockfish não devolveu avaliação para a posição.')
    best = candidates[0]
    return {
        'cp': best['cp'],
        'mate': best['mate'],
        'win_white': best['win_white'],
        'candidates': candidates,
        'depth': best['depth'],
        'seconds': seconds,
        'multipv': multipv,
    }


def _analysis_engine_options():
    """Beta 289 (500#352): (threads, hash_mb) da analise pelo pool.

    Antes cada analise pedia Threads=2 e Hash=64: com 2 motores no
    pool eram 4 threads disputando ~1,5 CPU e 128 MB so de tabela
    hash nos 512 MB do Render — contencao que atrasava a propria
    analise e o lance do bot. Agora o agregado e limitado: com 2+
    slots, cada analise usa 1 thread/32 MB (total <= 2 threads e
    <= 64 MB com o pool cheio de analises; na pratica o semaforo da
    rota ja reserva um slot p/ partida); com 1 slot so, a analise
    unica mantem Threads=2/Hash=64 de antes. Precisao: o ganho vem
    do tempo adaptativo + refinamento, nao de hash gigante, e sem
    contencao a busca rende mais por segundo de relogio."""
    if ENGINE_SLOTS >= 2:
        return 1, 32
    return 2, 64


def _configure_analysis_engine(engine) -> None:
    # Beta 73: Hash 64 (era 128) porque há até 2 motores no pool e o
    # Render grátis tem 512 MB; o ganho de precisão vem do tempo
    # adaptativo + refinamento, não de tabela gigante. Beta 289
    # (500#352): threads/hash adaptativos ao tamanho do pool.
    # Beta 133 (500#351): motor que recusa Threads/Hash nao derruba a
    # analise nem e descartado como doente — tenta so desligar o
    # limite de forca; motor morto de verdade falha na busca depois.
    try:
        # Beta 136 (500#356/#361): reset completo (UCI_Elo/Clear Hash).
        from core.engine import reset_engine_options
        _threads, _hash_mb = _analysis_engine_options()
        reset_engine_options(engine, threads=_threads, hash_mb=_hash_mb)
    except Exception:
        try:
            engine.configure({'UCI_LimitStrength': False})
        except Exception:
            pass  # segue com as opcoes atuais do motor


def _distribute_capped(allocations, weights, remaining, cap):
    """Distribui ``remaining`` proporcional ao peso, com teto.

    Beta 142 (300#195): algoritmo único das duas passadas (antes
    copiado na varredura e no refinamento, divergindo em silêncio).
    ``allocations``/``weights`` são dicts por índice; a distribuição
    soma no máximo ``remaining`` sobre o que já estava alocado,
    redistribuindo o que o teto cortou de quem bateu no teto.
    """
    pending = [index for index in weights
               if weights[index] > 0 and allocations.get(index, 0.0) < cap]
    while pending and remaining > 0.001:
        total = sum(weights[index] for index in pending) or 1.0
        capped = []
        for index in pending:
            share = remaining * weights[index] / total
            room = cap - allocations.get(index, 0.0)
            if share >= room:
                allocations[index] = allocations.get(index, 0.0) + room
                remaining -= room
                capped.append(index)
        if not capped:
            for index in pending:
                allocations[index] = (allocations.get(index, 0.0)
                                      + remaining * weights[index] / total)
            break
        pending = [index for index in pending if index not in capped]
    return allocations


def _first_pass_allocations(boards, features, in_book_flags, pool_seconds):
    """Tempo da 1ª passada por posição, proporcional à complexidade."""
    weights = []
    for index, feat in enumerate(features):
        if feat['terminal']:
            weights.append(0.0)
            continue
        weight = 1.0
        if index < len(in_book_flags) and in_book_flags[index]:
            weight *= 0.45  # teoria: barrinha basta, sem refinar
        if feat['legal_count'] <= 1:
            weight *= 0.35  # lance único não precisa de busca longa
        elif feat['legal_count'] >= 35:
            weight *= 1.30
        elif feat['legal_count'] >= 25:
            weight *= 1.15
        if feat['tactical_count'] >= 8:
            weight *= 1.20
        if feat['in_check']:
            weight *= 1.10
        if feat['phase'] == 'endgame':
            weight *= 0.85
        weights.append(weight)
    # Beta 75: pool NaN/negativo vira zero, não alocação fantasma.
    remaining = _finite_clamp(pool_seconds, 0.0, 3600.0, 0.0)
    pending = [index for index, weight in enumerate(weights) if weight > 0]
    # Teto por posição proporcional ao orçamento: teto fixo de 0,5 s
    # distorceria partidas curtas (todas as posições no teto, sem
    # diferenciar complexa de forçada).
    cap = max(0.50, 2.0 * remaining / max(1, len(pending)))
    distributed = _distribute_capped(
        {}, {index: weights[index] for index in pending}, remaining, cap)
    return [distributed.get(index, 0.0) for index in range(len(weights))]


def _refinement_allocations(scores, pool_seconds, first_seconds=None,
                            max_refinement_seconds=None):
    """Distribui o refinamento só onde ele pode mudar a classificação.

    Beta 74: a distribuição anterior recalculava a fatia com o saldo
    já reduzido dentro do laço, então posições iguais recebiam tempos
    diferentes conforme a ordem e parte do orçamento ficava sem uso.
    Também diluía o pool por quase todas as posições. Agora seleciona
    as mais críticas, garante concessão mínima maior que a busca da
    1ª passada quando informada e distribui o restante de uma vez,
    proporcional a sqrt(score), com teto e redistribuição.
    """
    pool = _finite_positive(pool_seconds, 0.0)
    if pool <= 0:
        return {}
    # Beta 142 (500#379): teto por posição vem da configuração do
    # servidor quando informado; sem informação, o padrão de sempre.
    max_seconds = _finite_clamp(
        max_refinement_seconds, 0.5, ANALYSIS_MAX_POSITION_SECONDS,
        ANALYSIS_MAX_REFINEMENT_SECONDS)
    first_seconds = first_seconds or []
    candidates = []
    for index, raw_score in enumerate(scores or []):
        try:
            score = float(raw_score)
        except (TypeError, ValueError, OverflowError):  # Beta 84
            continue
        if not math.isfinite(score) or score <= 0:
            continue
        first = 0.0
        if index < len(first_seconds):
            first = _finite_positive(first_seconds[index], 0.0)
        minimum = min(
            max_seconds,
            pool,
            max(0.45, 1.35 * first),
        )
        candidates.append((index, score, minimum))
    if not candidates:
        return {}
    candidates.sort(key=lambda item: (-item[1], item[0]))

    # No máximo 32 posições: refinamento é aprofundamento seletivo,
    # não uma segunda varredura rasa da partida inteira.
    max_positions = max(1, min(32, int(pool / 0.45)))
    selected = []
    minimum_total = 0.0
    for candidate in candidates[:max_positions]:
        if selected and minimum_total + candidate[2] > pool:
            continue
        selected.append(candidate)
        minimum_total += candidate[2]
        if minimum_total >= pool:
            break
    if not selected:
        return {}

    allocations = {index: minimum for index, _score, minimum in selected}
    remaining = pool - sum(allocations.values())
    # Beta 75: em partida curta, poucas posições críticas podem usar
    # mais que o teto padrão (até 4 s) em vez de deixar pool sem uso;
    # com muitas críticas o teto continua 2,2 s.
    cap = max(max_seconds, min(4.0, pool / max(1, len(selected))))
    return _distribute_capped(
        allocations,
        {index: math.sqrt(score) for index, score, _minimum in selected},
        remaining, cap)

def _mover_expected(candidate, mover_is_white):
    """Pontos esperados do candidato na perspectiva de quem move."""
    return (candidate['win_white'] if mover_is_white
            else 100.0 - candidate['win_white'])


def _mover_mate(mate_white, mover_is_white):
    """Mate na perspectiva de quem move (positivo = dá mate)."""
    if mate_white is None:
        return None
    return mate_white if mover_is_white else -mate_white


def _candidate_summary(evaluation, move, legal_count, mover_is_white):
    """Resumo dos candidatos MultiPV para o contexto do lance.

    Beta 142 (300#196): extraído de _build_contexts, que misturava
    candidatos, mate e recaptura numa função só. Devolve dict com
    expected_best/second, mate_before, reasonable, rank e o
    candidato do lance jogado (ou None fora das linhas).
    """
    candidates = evaluation['candidates']
    if not candidates:
        # Sem candidatos (não deveria ocorrer fora de terminal):
        # usa a avaliação da posição como melhor estimativa.
        return {
            'expected_best': (evaluation['win_white'] if mover_is_white
                              else 100.0 - evaluation['win_white']),
            'expected_second': None,
            'mate_before': _mover_mate(evaluation['mate'], mover_is_white),
            'reasonable': 3, 'rank': None, 'played_candidate': None,
        }
    best = candidates[0]
    expected_best = _mover_expected(best, mover_is_white)
    reasonable = sum(
        1 for candidate in candidates
        if expected_best - _mover_expected(candidate, mover_is_white) <= 2.0)
    # Beta 74: MultiPV truncado não prova que só há 5/8 lances
    # razoáveis. Se todas as linhas devolvidas são razoáveis e
    # ainda há lances legais fora delas, usa 6 como sentinela
    # de "6 ou mais" (escassez zero), sem inflar a dificuldade.
    if reasonable == len(candidates) and len(candidates) < legal_count:
        reasonable = max(reasonable, 6)
    # Beta 75: MultiPV incompleto (motor devolveu menos linhas
    # que o pedido havendo lances legais fora delas) não prova
    # escassez. Sem isso, 1 linha devolvida em posição com 30
    # lances inflava a dificuldade como se fosse lance único.
    requested = _safe_count(evaluation.get('multipv'), 0, 64)
    if requested and len(candidates) < min(requested, legal_count):
        reasonable = max(reasonable, 6)
    played_candidate = next(
        (c for c in candidates if c['uci'] == move.uci()), None)
    return {
        'expected_best': expected_best,
        'expected_second': (_mover_expected(candidates[1], mover_is_white)
                            if len(candidates) > 1 else None),
        'mate_before': _mover_mate(best['mate'], mover_is_white),
        'reasonable': reasonable,
        'rank': next((i + 1 for i, candidate in enumerate(candidates)
                      if candidate['uci'] == move.uci()), None),
        'played_candidate': played_candidate,
    }


def _mate_after_move(after_board, next_evaluation, played_candidate,
                     mover_is_white):
    """(mate entregue, mate após o lance na perspectiva de quem moveu)."""
    if after_board.is_checkmate():
        return True, 0
    mate_after = _mover_mate(next_evaluation['mate'], mover_is_white)
    if mate_after is not None and mate_after > 0:
        # Beta 125: mate_after vem da posicao SEGUINTE (mates que
        # ainda faltam depois do lance jogado); mate_before conta
        # o lance jogado. Sem somar 1, adiar mate em 2 para mate
        # em 3 parecia delay 0 e a precisao ficava ~100. Mate
        # sofrido (negativo) conta lances do adversario: nao soma.
        mate_after += 1
    if mate_after is None and played_candidate is not None:
        # Candidato avaliado na posicao anterior: ja inclui o lance.
        mate_after = _mover_mate(played_candidate['mate'], mover_is_white)
    return False, mate_after


def _is_obvious_recapture(boards, moves, index):
    """Capturar de volta onde o adversário acabou de capturar.

    Beta 75: valor importa — dama recapturando torre não é o lance
    que qualquer um vê do mesmo jeito que peão recapturando cavalo.
    """
    if index <= 0:
        return False
    board, move = boards[index], moves[index]
    if not board.is_capture(move):
        return False
    previous = moves[index - 1]
    if (previous.to_square != move.to_square
            or not boards[index - 1].is_capture(previous)):
        return False
    recapturer = board.piece_at(move.from_square)
    attacker = board.piece_at(move.to_square)
    if recapturer is None or attacker is None:
        return False
    return (PIECE_VALUES[recapturer.piece_type]
            <= PIECE_VALUES[attacker.piece_type] + 2)


def _build_contexts(boards, moves, moves_uci, evaluations, features,
                    book_infos=None):
    """Monta o MoveContext de cada lance a partir das avaliações."""
    contexts = []
    for index, move in enumerate(moves):
        board = boards[index]
        mover_is_white = board.turn == chess.WHITE
        feat = features[index]
        summary = _candidate_summary(
            evaluations[index], move, feat['legal_count'], mover_is_white)
        expected_best = summary['expected_best']
        played_candidate = summary['played_candidate']

        next_evaluation = evaluations[index + 1]
        expected_after = (next_evaluation['win_white'] if mover_is_white
                          else 100.0 - next_evaluation['win_white'])
        if played_candidate is not None:
            # Mesma busca, mesmo horizonte: comparação limpa.
            expected_played = _mover_expected(played_candidate, mover_is_white)
        else:
            # Fora das linhas MultiPV: usa a posição seguinte, mas sem
            # fingir que o lance superou o melhor por ruído de busca.
            expected_played = min(expected_after, expected_best)

        # Beta 145: empate reclamável também no caminho do motor (a
        # busca recebe só o FEN, sem histórico de repetição). Posição
        # reclamável por quem move: reivindicar era opção real, piso
        # de 50%. Lance que entrega a reivindicação ao adversário:
        # teto de 50% (mate entregue continua vitória).
        if _claimable_draw(board) and expected_best < 50.0:
            expected_best = 50.0
        if (expected_played > 50.0
                and not boards[index + 1].is_checkmate()
                and _claimable_draw(boards[index + 1])):
            expected_played = 50.0
        delivered_mate, mate_after = _mate_after_move(
            boards[index + 1], next_evaluation, played_candidate,
            mover_is_white)
        reasonable = summary['reasonable']
        contexts.append(MoveContext(
            expected_best=expected_best,
            expected_played=expected_played,
            expected_second=summary['expected_second'],
            rank=summary['rank'],
            reasonable_count=max(1, reasonable),
            legal_count=feat['legal_count'],
            tactical_count=feat['tactical_count'],
            in_book=bool(book_infos and book_infos[index] is not None),
            only_move=feat['legal_count'] <= 1,
            forced=feat['legal_count'] <= 1 or (
                feat['in_check'] and reasonable <= 1),
            obvious_recapture=_is_obvious_recapture(boards, moves, index),
            delivered_mate=delivered_mate,
            mate_before=summary['mate_before'],
            mate_after=mate_after,
        ))
    return contexts


def _criticality_scores(contexts, evaluations, terminal_flags=None):
    """Quais posições merecem a 2ª passada (refinamento) e quanto.

    Beta 111 (#197): o bônus de 55% para a posição seguinte não vai
    para posição terminal (mate/afogamento): ela nunca é refinada,
    então o orçamento reservado ali era desperdiçado sem redistribuir.
    """
    scores = [0.0] * len(evaluations)
    for index, ctx in enumerate(contexts):
        # Beta 142 (500#377): fronteira de saída do livro. O lance de
        # teoria em si não refina, mas a posição em que o jogador
        # deixa a teoria (index + 1, onde decide o 1º lance sem livro)
        # ganha bônus: é ali que gap/perda do lance de saída são
        # medidos, e a varredura vinha descontando as posições de
        # teoria vizinhas. Saída forçada/terminal não ganha nada.
        if (ctx.in_book and index + 1 < len(contexts)
                and not contexts[index + 1].in_book
                and not contexts[index + 1].only_move
                and not (terminal_flags and index + 1 < len(terminal_flags)
                         and terminal_flags[index + 1])):
            scores[index + 1] += 3.0
        if ctx.in_book or ctx.only_move:
            continue
        score = 1.0
        # Beta 142: posição que a 1ª passada só estimou pela
        # heurística (prazo duro estourado) é a que mais ganha com
        # busca de verdade no refinamento — antes ela competia em
        # pé de igualdade com posição já medida pelo motor.
        if (index < len(evaluations)
                and isinstance(evaluations[index], dict)
                and evaluations[index].get('estimated')):
            score += 6.0
        if ctx.rank is None:
            score += 4.0  # lance fora das linhas: medir de verdade
        if ctx.mate_before is not None or ctx.mate_after is not None:
            score += 5.0
        if ctx.gap >= 4.0:
            score += 3.0  # raridade depende de confirmar o gap
        if ctx.expected_second is not None and ctx.gap <= 1.0:
            score += 2.5  # alternativas empatadas: busca curta oscila
        if ctx.loss >= 6.0:
            score += 3.0
        if 2.5 <= effective_loss(ctx) <= 14.0:
            score += 2.0  # perto dos limiares de mineral
        if ctx.reasonable_count <= 2:
            score += 2.0
        if ctx.tactical_count >= 8:
            score += 1.5
        scores[index] += score
        # A posição seguinte confirma a perda/mate do lance crítico —
        # exceto se ela é terminal (não há busca para refinar).
        if index + 1 < len(scores) and not (
                terminal_flags and index + 1 < len(terminal_flags)
                and terminal_flags[index + 1]):
            scores[index + 1] += score * 0.55
    return scores


def _local_volatility(win_series, index):
    """Oscilação ao redor do lance, sem contar a transição do lance.

    Beta 74: a janela anterior incluía a posição seguinte, então a
    própria capivarada aumentava a volatilidade e o peso dela na
    precisão. Aqui entram só as transições vizinhas (antes e depois),
    nunca ``index -> index + 1``.
    """
    changes = []
    for start in (index - 2, index - 1, index + 1, index + 2):
        if 0 <= start < len(win_series) - 1:
            changes.append(win_series[start + 1] - win_series[start])
    if not changes:
        return 0.0
    return math.sqrt(sum(change ** 2 for change in changes) / len(changes))


def _accuracy_entry(ctx, accuracy, win_series, index):
    """(precisao, peso) do lance na media da partida, ou None fora.

    Beta 290: tres correcoes do caso Gabriel (pretas 80% com mate
    em 12 sofrido):
    1) Forcado so sai da media se o lance JOGADO foi o razoavel
       (rank 1 ou perda <= 2). Antes, existir uma defesa boa que o
       jogador nao achou (8...Ke7 permitindo promocao) apagava o
       erro da media justamente por ele ter errado.
    2) Peso minimo para perda grande (>= 15): a volatilidade exclui
       a transicao do proprio lance, entao a gafe pesava menos que
       os vizinhos triviais dela.
    3) Mate sofrido em 1 (mate_before == -1) pesa 35%, simetrico ao
       mate dado em 1 -- resistir sem saida nao e lance critico.
    """
    if ctx.in_book or ctx.only_move:
        return None
    if ctx.forced and (ctx.rank == 1 or ctx.loss <= 2.0):
        return None
    volatility = _local_volatility(win_series, index)
    criticality = 0.65 + 0.35 * (
        1.0 - abs(ctx.expected_best - 50.0) / 50.0)
    weight = (0.55 + min(1.8, volatility / 14.0)) * criticality
    if ctx.obvious_recapture:
        weight *= 0.35
    # Beta 75: mate em 1 óbvio não infla a precisão da partida
    # com o mesmo peso de um lance crítico de meio-jogo.
    if ctx.delivered_mate or ctx.mate_before == 1 or ctx.mate_before == -1:
        weight *= 0.35
    if ctx.loss >= 15.0:
        weight = max(weight, 1.2)
    return (accuracy, weight)


def game_accuracies_heuristic(moves_uci):
    """Precisoes (brancas, pretas) pela heuristica, sem Stockfish.

    Beta 290: caminho do benchmark/teste da partida do Gabriel --
    mesmas pecas da analise real (avaliacao heuristica, contextos,
    _accuracy_entry, overall_accuracy), so sem a busca do motor.
    Os numeros absolutos diferem dos de producao; a faixa prova a
    agregacao (lado que colapsa nao sai com precisao alta).
    """
    boards = [chess.Board()]
    moves = []
    for uci in moves_uci:
        move = chess.Move.from_uci(uci)
        moves.append(move)
        boards.append(boards[-1].copy())
        boards[-1].push(move)
    evaluations = [_heuristic_evaluation(board) for board in boards]
    features = [_position_features(board) for board in boards]
    book_infos = _book_infos(boards, list(moves_uci))
    contexts = _build_contexts(boards, moves, list(moves_uci),
                               evaluations, features, book_infos)
    win_series = [ev['win_white'] for ev in evaluations]
    entries = {chess.WHITE: [], chess.BLACK: []}
    for index, ctx in enumerate(contexts):
        entry = _accuracy_entry(
            ctx, move_accuracy(ctx.expected_best, ctx.expected_played, ctx),
            win_series, index)
        if entry is not None:
            entries[boards[index].turn].append(entry)
    return (overall_accuracy(entries[chess.WHITE]),
            overall_accuracy(entries[chess.BLACK]))

def analyze_game(moves_uci, seconds_per_position=ANALYSIS_SECONDS_PER_POSITION, total_budget=None,
                 engine_factory=None, is_cancelled=None):
    """Analisa a partida inteira. Retorna dict pronto para JSON.

    Beta 225 (500#380): is_cancelled (callable sem argumentos) é
    conferido antes de cada posição; se ficar verdadeiro no meio,
    AnalysisCancelled sobe e nada é cacheado pelo chamador.
    """
    # Beta 74: string solta não é histórico (iterar viraria caracteres)
    # e item não-string é registro corrompido, não lance para converter.
    if moves_uci is None:
        moves_uci = []
    if isinstance(moves_uci, (str, bytes)) or not hasattr(moves_uci, '__iter__'):
        raise ValueError('Histórico de lances inválido.')
    # Beta 133: teto antes de consumir — gerador gigante/infinito nao
    # e lido inteiro so para depois recusar pelo tamanho.
    from itertools import islice as _islice
    moves_uci = list(_islice(moves_uci, 1001))
    # Beta 75: histórico gigante não vira milhares de tabuleiros na
    # memória antes de qualquer validação de orçamento.
    if len(moves_uci) > 1000:
        raise ValueError('Histórico de lances longo demais.')
    # Beta 132 (500#365): aceita dict {'uci': ...} e caixa alta, normaliza
    # para minusculas (hash/livro/motor veem sempre a mesma forma).
    _normalized = []
    for _entry in moves_uci:
        _uci = _entry.get('uci') if isinstance(_entry, dict) else _entry
        if not isinstance(_uci, str):
            raise ValueError('Histórico de lances inválido.')
        _normalized.append(_uci.strip().lower())
    moves_uci = _normalized
    if any(len(uci) > 5 for uci in moves_uci):
        raise ValueError('Histórico de lances inválido.')
    board = chess.Board()
    boards = [board.copy()]
    moves = []
    for uci in moves_uci:
        try:
            move = chess.Move.from_uci(str(uci))
        except (TypeError, ValueError) as error:
            raise ValueError(f'Lance inválido no histórico: {uci!r}') from error
        if not board.is_legal(move):
            raise ValueError(f'Lance ilegal no histórico: {uci!r}')
        moves.append(move)
        board.push(move)
        boards.append(board.copy())

    # Ciclo 4: warm-up do livro ANTES do relogio — a carga unica
    # fria (leitura/validacao do banco) nao e custo desta partida;
    # dentro do orcamento ela degradava a 1a analise pos-deploy e
    # quebrava o determinismo frio x quente (test_beta141). As
    # features da partida seguem dentro do orcamento (ciclo 2).
    warm_opening_book()
    budget_config = analysis_budget_config()
    if total_budget is None:
        # Fórmula única (analysis_budget_for_positions): padrões =
        # min(30, max(2, posições x 0,70)).
        total_budget = analysis_budget_for_positions(
            len(boards), seconds_per_position, budget_config)
    total_budget = _clamp(
        _finite_positive(total_budget, budget_config['total_budget_seconds']),
        1.0, budget_config['total_budget_seconds'])
    started = time.monotonic()
    # Prazo da heuristica: depois dele, so avaliacao barata de material,
    # deixando >=25% do orcamento p/ refinamento/finalizacao.
    heuristic_deadline = started + total_budget - max(1.0, total_budget * 0.25)

    def _fallback_evaluation(position):
        if time.monotonic() < heuristic_deadline:
            return _heuristic_evaluation(position)
        return _cheap_evaluation(position)

    _features_cache = {}
    features = [_position_features(position, _features_cache)
                for position in boards]
    book_infos = _book_infos(boards, moves_uci)
    # Beta 75: desconto de teoria na posição cujo lance é Livro (a
    # classificação não depende da busca) e também na posição final
    # teórica; a posição de saída da teoria mantém tempo cheio, porque
    # é ela que mede o lance que deixou o livro.
    in_book_flags = [info is not None for info in book_infos] + [
        bool(book_infos and book_infos[-1] is not None)]

    factory = engine_factory or stockfish_engine

    # Beta 225 (500#380): cancelamento cooperativo — conferido antes
    # de abrir o motor, em cada posição da 1ª passada e em cada
    # refinamento. Sem is_cancelled, nunca cancela (custo zero).
    def _cancelled():
        return is_cancelled is not None and is_cancelled()

    if _cancelled():
        raise AnalysisCancelled('Análise cancelada antes de começar.')

    with factory(timeout=15.0) as engine:
        _configure_analysis_engine(engine)
        first_pool = total_budget * budget_config['first_pass_share']
        allocations = _first_pass_allocations(
            boards, features, in_book_flags, first_pool)
        # Beta 75: a 1ª passada respeita o relógio real (antes só o
        # refinamento olhava o prazo; motor lento estourava o timeout
        # da rota), reaproveita posição repetida (repetição na partida
        # não precisa de busca nova) e tenta de novo curto se uma
        # posição falhar, em vez de perder a revisão inteira.
        evaluations = []
        seen_positions = {}
        # Beta 145: ocorrência de cada posição (1ª, 2ª, 3ª...) para a
        # chave de reuso não misturar relógio alto/tripla com a
        # avaliação da ocorrência comum (ver _evaluation_reuse_key).
        _occurrence_counts = {}
        _reuse_keys = []
        for _position in boards:
            _epd_only = _position.epd()
            _occurrence_counts[_epd_only] = _occurrence_counts.get(_epd_only, 0) + 1
            _reuse_keys.append(_evaluation_reuse_key(
                _position, _occurrence_counts[_epd_only]))
        # Beta 137 (500#362): prazo DURO da 1ª passada. Antes o teto
        # era só a soma das alocações: o custo fixo de cada chamada
        # ao motor (e o retry) empurrava o relógio real para além do
        # orçamento em partida longa, e mesmo com o orçamento
        # estourado cada posição restante ainda disparava uma busca
        # de 0,01-0,03 s. Agora, antes de CADA posição, o prazo é
        # conferido: busca nova só começa se couber inteira antes do
        # fim da fatia da 1ª passada (tempo cortado pelo que resta);
        # sem folga, reusa posição repetida ou cai para a heurística
        # sem motor. Posição terminal nunca chama o motor.
        first_pass_deadline = started + first_pool
        for index, (position, seconds) in enumerate(
                zip(boards, allocations)):
            # Beta 225 (500#380): cancelado no meio — sai já, sem
            # gastar o orçamento restante nem gravar cache parcial.
            if _cancelled():
                raise AnalysisCancelled('Análise cancelada.')
            epd = _reuse_keys[index]
            if features[index]['terminal']:
                evaluations.append(_terminal_evaluation(position))
                continue
            if epd in seen_positions:
                reused = dict(seen_positions[epd])
                reused['seconds'] = 0.0
                evaluations.append(reused)
                continue
            remaining_first = first_pass_deadline - time.monotonic()
            if remaining_first < 0.02:
                evaluation = _fallback_evaluation(position)
                seen_positions[epd] = evaluation
                evaluations.append(evaluation)
                continue
            seconds = min(seconds, remaining_first)
            try:
                evaluation = _evaluate_position(
                    engine, position, seconds,
                    budget_config['first_pass_multipv'])
            except Exception:
                # Beta 111 (#200): retry com rastro no log — mas só
                # dentro do prazo duro; fora dele, heurística em vez
                # de outra busca (e falha do retry também não perde
                # a revisão inteira).
                logger.warning("Avaliação falhou na posição %s; tentando de novo curto.", index, exc_info=True)
                remaining_first = first_pass_deadline - time.monotonic()
                if remaining_first < 0.02:
                    record_counter('engine_fallback')  # Beta 226 (500#220)
                    evaluation = _fallback_evaluation(position)
                else:
                    try:
                        evaluation = _evaluate_position(
                            engine, position,
                            min(0.05, seconds, remaining_first), 1)
                    except Exception:
                        record_counter('engine_fallback')  # Beta 226 (500#220)
                        logger.warning("Retry da posição %s falhou; usando heurística.", index, exc_info=True)
                        evaluation = _fallback_evaluation(position)
            seen_positions[epd] = evaluation
            evaluations.append(evaluation)

        # Segunda passada: só onde a precisão da classificação depende
        # dela. O relógio real manda: se a 1ª passada estourou, o
        # refinamento encolhe em vez de estourar o timeout da rota.
        contexts = _build_contexts(
            boards, moves, moves_uci, evaluations, features, book_infos)
        scores = _criticality_scores(
            contexts, evaluations,
            terminal_flags=[feat['terminal'] for feat in features])
        elapsed = time.monotonic() - started
        refinement_pool = max(
            0.0, min(total_budget * (1.0 - budget_config['first_pass_share']),
                     total_budget - elapsed - 0.75))
        refinement = _refinement_allocations(
            scores, refinement_pool, allocations,
            max_refinement_seconds=budget_config['max_refinement_seconds'])
        # Beta 141: posicao repetida (mesmo EPD) refina UMA vez so.
        # Antes cada ocorrencia selecionada disparava a sua busca na
        # mesma posicao: orcamento queimado em duplicidade e o total
        # de segundos contava buscas redundantes. Fica a ocorrencia de
        # maior alocacao (empate: a primeira, de maior score na ordem
        # de selecao); a propagacao por EPD abaixo distribui a
        # avaliacao refinada para as demais ocorrencias, cada uma
        # mantendo os proprios segundos da 1a passada — total honesto.
        _refine_by_epd = {}
        for _index, _allocated in refinement.items():
            _epd = _reuse_keys[_index]
            _kept = _refine_by_epd.get(_epd)
            if _kept is None or _allocated > refinement[_kept]:
                _refine_by_epd[_epd] = _index
        refinement = {_index: refinement[_index]
                      for _index in _refine_by_epd.values()}
        _refined_indices = set()
        # Beta 74: se o motor atrasar, refina primeiro o mais crítico,
        # não simplesmente as posições mais cedo da partida.
        for index in sorted(refinement, key=lambda i: (-scores[i], i)):
            # Beta 225 (500#380): idem na 2ª passada.
            if _cancelled():
                raise AnalysisCancelled('Análise cancelada.')
            # Beta 137 (500#362): mesmo prazo duro no refinamento —
            # a busca despachada é cortada pelo que resta do
            # orçamento total, não só conferida antes de começar.
            remaining_total = total_budget - 0.25 - (
                time.monotonic() - started)
            if remaining_total < 0.05:
                break
            if features[index]['terminal']:
                continue
            try:
                refined = _evaluate_position(
                    engine, boards[index],
                    min(refinement[index], remaining_total),
                    budget_config['refinement_multipv'])
            except Exception:
                # Refinamento é melhoria, não requisito: mantém a
                # avaliação da 1ª passada em vez de perder a revisão.
                # Beta 111 (#200): mas com rastro no log.
                logger.warning("Refinamento falhou na posição %s; mantendo 1ª passada.", index, exc_info=True)
                continue
            refined['seconds'] = evaluations[index]['seconds'] + refined['seconds']
            evaluations[index] = refined
            _refined_indices.add(index)  # Beta 141: fonte da propagacao
        # Beta 111 (#199): posição repetida reaproveitou a avaliação
        # rasa da 1ª ocorrência; se uma ocorrência foi refinada, todas
        # as ocorrências da mesma posição (EPD) recebem a refinada —
        # senão o mesmo tabuleiro tinha duas avaliações inconsistentes
        # na mesma revisão.
        best_by_epd = {}
        for index, position in enumerate(boards):
            if features[index]['terminal']:
                continue
            epd = _reuse_keys[index]
            current = best_by_epd.get(epd)
            # Beta 141: ocorrencia refinada e a fonte, mesmo se os
            # segundos dela (reuso da 1a passada = 0 + busca cortada
            # pelo prazo) forem menores que os da ocorrencia rasa —
            # sem isso a propagacao apagava o refinamento unico.
            if current is None or (
                    (index in _refined_indices, evaluations[index]['seconds'])
                    > (current in _refined_indices,
                       evaluations[current]['seconds'])):
                best_by_epd[epd] = index
        for index, position in enumerate(boards):
            if features[index]['terminal']:
                continue
            source = best_by_epd.get(_reuse_keys[index])
            if source is not None and source != index:
                propagated = dict(evaluations[source])
                propagated['seconds'] = evaluations[index]['seconds']
                evaluations[index] = propagated

    contexts = _build_contexts(boards, moves, moves_uci, evaluations,
                               features, book_infos)
    reviewed = []
    accuracies = {chess.WHITE: [], chess.BLACK: []}
    counts = {chess.WHITE: {}, chess.BLACK: {}}
    # Volatilidade das transições vizinhas, sem a transição do próprio
    # lance — erro não pode aumentar o próprio peso (Beta 74).
    win_series = [evaluation['win_white'] for evaluation in evaluations]

    for index, (move, ctx) in enumerate(zip(moves, contexts)):
        board = boards[index]
        mover = board.turn
        category = classify_move(ctx)
        accuracy = move_accuracy(ctx.expected_best, ctx.expected_played, ctx)
        _acc_entry = _accuracy_entry(ctx, accuracy, win_series, index)
        if _acc_entry is not None:
            accuracies[mover].append(_acc_entry)
        counts[mover][category] = counts[mover].get(category, 0) + 1

        candidates = evaluations[index]['candidates']
        best_san = None
        if candidates:
            try:
                best_san = board.san(chess.Move.from_uci(candidates[0]['uci']))
            except (ValueError, AssertionError):
                best_san = None
        reviewed.append({
            'ply': index + 1,
            'san': board.san(move),
            'uci': move.uci(),
            'color': 'white' if mover == chess.WHITE else 'black',
            'category': category,
            'label': CATEGORIES[category]['label'],
            'icon': CATEGORIES[category]['icon'],
            'color_hex': CATEGORIES[category]['color'],
            'rank': ctx.rank,
            'accuracy': round(accuracy, 1),
            # Beta 144 (300#201): so os nomes claros. Os legados
            # win_before/win_after/cp_before/cp_after (enganosos:
            # win_before era o esperado do MELHOR lance, cp_after o
            # melhor do adversario na posicao seguinte) sairam da
            # emissao; o cliente le os novos (com fallback p/ cache
            # antigo) e o validador de cache aceita os dois.
            'expected_best': round(ctx.expected_best, 1),
            'expected_played': round(ctx.expected_played, 1),
            'cp_best': evaluations[index]['cp'],
            'cp_next_best': evaluations[index + 1]['cp'],
            # Beta 75: cp do lance jogado (perspectiva das brancas, da
            # mesma busca) separado do cp da posição seguinte, que é o
            # melhor lance do adversário — não o resultado do lance.
            'cp_played': (
                next((c['cp'] for c in candidates
                      if c['uci'] == move.uci()), None)),
            'best_san': best_san,
            'book': book_infos[index] is not None,
            'opening_eco': (book_infos[index] or {}).get('eco'),
            'opening_name': (book_infos[index] or {}).get('name'),
        })

    total_search = sum(evaluation['seconds'] for evaluation in evaluations)
    # Abertura da partida: linha nomeada mais profunda alcançada.
    opening = None
    book_plies = 0
    for index, info in enumerate(book_infos):
        if info is None:
            break
        book_plies = index + 1
        if info.get('name'):
            opening = {'eco': info['eco'], 'name': info['name'],
                       'ply': index + 1, 'book_plies': book_plies}
    if opening is not None:
        opening['book_plies'] = book_plies
    return {
        # Beta 75: o cache confere o histórico exato, não só o tamanho.
        'history_hash': hashlib.sha256(
            '\n'.join(moves_uci).encode('utf-8')).hexdigest(),
        'opening': opening,
        'positions': [
            {'cp': evaluation['cp'], 'mate': evaluation['mate'],
             'win_white': round(evaluation['win_white'], 1),
             'best_uci': (evaluation['candidates'][0]['uci']
                          if evaluation['candidates'] else None),
             'depth': evaluation['depth'],
             'seconds': round(evaluation['seconds'], 3)}  # Beta 136 (500#372)
            for evaluation in evaluations
        ],
        'moves': reviewed,
        'accuracy': {'white': overall_accuracy(accuracies[chess.WHITE]),
                     'black': overall_accuracy(accuracies[chess.BLACK])},
        'counts': {'white': counts[chess.WHITE], 'black': counts[chess.BLACK]},
        'categories': CATEGORIES,
        'engine': 'Stockfish',
        # Beta 137 (500#364): motor/livro exatos deste cálculo; o
        # cache só reaproveita enquanto os dois continuarem iguais.
        **analysis_cache_versions(),
        'precision_version': PRECISION_VERSION,
        'seconds_per_position': round(total_search / max(1, len(boards)), 3),
        'analysis_budget_seconds': round(total_budget, 2),
        # Fórmula do ETA p/ o front estimar a PRÓXIMA análise sem
        # chutar: eta = min(max_budget_seconds,
        #   max(min_budget_seconds,
        #       (lances + 1) * budget_seconds_per_position)).
        'analysis_eta': {
            'positions': len(boards),
            'budget_seconds_per_position': round(
                ANALYSIS_BUDGET_SECONDS_PER_POSITION, 3),
            'base_seconds_per_position': ANALYSIS_SECONDS_PER_POSITION,
            'budget_factor': ANALYSIS_BUDGET_FACTOR,
            'min_budget_seconds': ANALYSIS_MIN_BUDGET_SECONDS,
            'max_budget_seconds': budget_config['total_budget_seconds'],
            'estimated_budget_seconds': round(total_budget, 2),
        },
    }


def analyze_position(board, seconds=None, engine_factory=None):
    """Avaliação de uma posição (explorar na revisão / juiz de Estudos)."""
    if board.is_game_over():
        terminal = _terminal_evaluation(board)
        return {'cp': terminal['cp'], 'mate': terminal['mate'],
                'win_white': round(terminal['win_white'], 1),
                'best_uci': None, 'depth': None,
                'book': book_info(board)}
    book = book_info(board)
    if seconds is None:
        feat = _position_features(board)
        # Posição complexa/tática merece mais busca; lance único, menos.
        # Beta 75: posição de teoria dispensa busca longa na exploração.
        seconds = 0.35 if feat['legal_count'] <= 1 else (
            0.45 if book is not None else (
                1.1 if feat['tactical_count'] >= 8
                or feat['legal_count'] >= 35 else 0.75))
    # Beta 74: tempo externo inválido/enorme não prende um slot do pool.
    seconds = _clamp(_finite_positive(seconds, 0.75), 0.05, 2.0)
    factory = engine_factory or stockfish_engine
    with factory(timeout=15.0) as engine:
        _configure_analysis_engine(engine)
        evaluation = _evaluate_position(
            engine, board, seconds, ANALYSIS_FIRST_PASS_MULTIPV)
    candidates = evaluation['candidates']
    return {'cp': evaluation['cp'], 'mate': evaluation['mate'],
            'win_white': round(evaluation['win_white'], 1),
            'best_uci': candidates[0]['uci'] if candidates else None,
            'depth': evaluation['depth'],
            'book': book}
