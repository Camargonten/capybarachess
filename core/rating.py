# rating-module-v1
"""
Regras de rating do Capybara Chess (online e Bermuda).

Tudo que é número de regra está nas constantes logo abaixo: para mudar uma regra,
mude só aqui.

Fases de um rating (Beta 155, MELHORIAS_300 #44):
  1) INICIAL: conta nova nasce com rating 400 e nada fica bloqueado
     por calibracao (a calibracao 1 contra bots foi removida do
     codigo, nao so desligada; o rating calibra jogando).
  2) SEGUNDA CALIBRACAO: CALIB2_GAMES=3 partidas (online ranqueado e
     cada modo Bermuda). Fator max(40, 200-20*partidas) sobre
     (score - expectativa); o piso de vitoria CALIB2_MIN_WIN=+20 vale
     contra adversario de forca parecida ou maior e encolhe contra
     adversario muito mais fraco (Beta 143, 500#128: vencer quem esta
     400+ abaixo nao rende +20 garantidos no fim da calibracao).
     A variacao por partida e limitada a CALIB2_MAX_STEP=200.
  3) FIDE: depois das 3 partidas, ganho/perda proporcional a diferenca
     de rating (expectativa FIDE de 400 pontos), K=20 (K=10 a partir
     de 2400). Rating sempre entre MIN_RATING e MAX_RATING.
"""
import logging
import math
from core.sanitize import safe_int as _safe_int, as_text as _as_text  # Beta 95: helpers únicos
from core.metrics import record_counter  # Beta 226 (500#220): contadores por área

logger = logging.getLogger("capybara_rating")

# Beta 105 (MELHORIAS_300 #24): rating de bot só existe entre 200 e 3000
# (mesma faixa validada no /game/create para o valor do cliente). O valor
# do banco (classic_bots/games.bot_rating) nunca passava por faixa nenhuma:
# um 10^9 corrompido entrava na partida, na exibição, nas missões
# wins_2000 e na liquidação Bermuda do bot. Tudo que lê rating de bot do
# banco passa por clamp_bot_rating antes de usar.
BOT_RATING_MIN = 200
BOT_RATING_MAX = 3000


def clamp_bot_rating(value, default=500) -> int:
    """Rating de bot saneado para a faixa válida (200–3000)."""
    rating = _safe_int(value, default)
    if rating is None:
        rating = default
    return max(BOT_RATING_MIN, min(BOT_RATING_MAX, rating))

MIN_RATING = 100            # nenhum jogador tem menos que isso
# Beta 217 (MELHORIAS_300 #100, parcial): rating inicial de
# conta nova (e cura de dado corrompido <=0) numa fonte so,
# com o MESMO valor de antes (400).
# Beta 218 (MELHORIAS_300 #100, parcial): as curas de 400 do
# resto do rating.py (liquidações, perfis, Bermuda) também
# passam pelo nome; os COALESCE(rating, 400) dentro do SQL
# seguem literais de propósito, como os LIMIT.
INITIAL_RATING = 400        # rating de nascimento de toda conta
MAX_RATING = 10000          # teto plausível: acima disso é dado corrompido
CALIB2_GAMES = 3  # Beta 294: calibracao em 3 partidas (decisao Gabriel 19:49), qualquer bot
# Beta 136 (300#43): K da calibracao 2 nomeado (valores iguais):
# comeca 200, cai 20/partida, piso 40.
CALIB2_FACTOR_START = 200
CALIB2_FACTOR_STEP = 20
CALIB2_FACTOR_FLOOR = 40
CALIB2_MIN_WIN = 20         # piso de vitoria vs forca parecida/maior (escala vs fraco)
CALIB2_MAX_STEP = 200       # maior ganho/perda numa partida
# Beta 216 (MELHORIAS_300 #100, parcial): escala de expectativa
# de Elo e K FIDE numa fonte so, com os MESMOS valores de antes
# (diferenca limitada a 400 pontos nos dois lados da formula;
# K=10 a partir de 2400, K=20 abaixo disso).
ELO_EXPECTED_DIFF_CAP = 400.0  # teto da diferenca na expectativa
FIDE_K_ELITE_THRESHOLD = 2400  # rating a partir do qual o K cai
FIDE_K_ELITE = 10              # K de jogador de elite (>= 2400)
FIDE_K_BASE = 20               # K dos demais jogadores
# Beta 161 (500#140): antifarm de par na liquidação online.
# Revanche é legítima, mas farmar rating contra a MESMA conta
# (alt entregando partidas) não pode render igual a enfrentar
# gente variada. Espelha o rendimento decrescente das moedas
# (Beta 140): nas últimas 24h, as 3 primeiras liquidações do par
# valem integral, da 4ª à 6ª metade e da 7ª em diante um quarto
# — para os DOIS lados (ganho e perda encolhem juntos, soma
# continua ~zero). A partida continua contando na calibração 2;
# só a variação encolhe. Amanhã o par volta ao integral.
PAIR_DIMINISHING_FULL = 3
PAIR_DIMINISHING_HALF_UNTIL = 6


def _round(value: float) -> int:
    """Arredonda para o inteiro mais próximo; metades se afastam do zero."""
    return int(math.floor(abs(value) + 0.5)) * (1 if value >= 0 else -1)


def expected_score(rating: float, opponent_rating: float) -> float:
    # Beta 85: defesa em profundidade — float() de inteiro gigante cru
    # (chamador que não saneou) não pode derrubar a liquidação com 500.
    try:
        diff = max(-ELO_EXPECTED_DIFF_CAP,
                   min(ELO_EXPECTED_DIFF_CAP,
                       float(opponent_rating) - float(rating)))
    except (TypeError, ValueError, OverflowError):
        diff = 0.0
    return 1.0 / (1.0 + 10.0 ** (diff / ELO_EXPECTED_DIFF_CAP))


def fide_k(rating: int) -> int:
    # Beta 216 (300#100): limiar e Ks nomeados, mesmos valores.
    return FIDE_K_ELITE if rating >= FIDE_K_ELITE_THRESHOLD else FIDE_K_BASE


def compute_update(rating: int, base_rating: int, calib2_games: int, opponent_rating: float, score: float) -> dict:
    """Calcula a variação de rating de UMA partida (2ª calibração ou FIDE)."""
    # Beta 78: saneia NULL/texto (rating 'abc', calib2_games 'x') em vez de
    # derrubar a liquidação com exceção (ver _safe_int acima).
    rating = _safe_int(rating, INITIAL_RATING) or INITIAL_RATING
    # Beta 87 (A6): rating negativo corrompido (truthy) passava e a
    # calibração 2 mantinha o negativo para sempre (min(rating, floor)
    # com rating<0 devolve o próprio negativo). <=0 volta ao padrão 400.
    if rating <= 0:
        rating = INITIAL_RATING
    # Rating positivo fora da faixa (ex.: 50 ou 10^9 corrompido) é curado
    # para a faixa válida na entrada: derrota em 50 não rende +50 pelo piso
    # e 10^9 não persiste na liquidação.
    rating = max(MIN_RATING, min(MAX_RATING, rating))
    calib2_games = max(0, _safe_int(calib2_games, 0))
    opponent_rating = _safe_int(opponent_rating, rating)
    # Beta 93: rating negativo corrompido do ADVERSÁRIO (truthy) distorcia a
    # expectativa (vencer quem está em -500 rendia +20 em vez de +100).
    # Mesma cura <=0 -> 400 já aplicada ao rating próprio na Beta 87 (A6).
    if opponent_rating <= 0:
        opponent_rating = INITIAL_RATING
    # Idem para o adversário: fora da faixa distorcia a expectativa.
    opponent_rating = max(MIN_RATING, min(MAX_RATING, opponent_rating))
    try:
        score = float(score)
    except (TypeError, ValueError, OverflowError):
        score = 0.0
    if not math.isfinite(score):
        score = 0.0
    score = max(0.0, min(1.0, score))
    expected = expected_score(rating, opponent_rating)
    if calib2_games < CALIB2_GAMES:
        base = _safe_int(base_rating, rating) or rating
        # Beta 104 (MELHORIAS_300 #28): base gigante corrompida (ex.: 10^15)
        # fazia o piso da calibração 2 ficar acima do rating para sempre —
        # o jogador nunca perdia pontos. Base fora da faixa plausível volta
        # ao rating atual (mesma cura dos ratings <= 0 acima).
        if base <= 0 or base > MAX_RATING:
            base = rating
        base = max(MIN_RATING, base)
        raw = max(CALIB2_FACTOR_FLOOR, CALIB2_FACTOR_START - CALIB2_FACTOR_STEP * calib2_games) * (score - expected)  # Beta 136 (300#43)
        if score >= 1.0:
            # Beta 143 (500#128): piso proporcional a surpresa da
            # vitoria. Expectativa 0,5 (forca igual) ou menor mantem
            # +20; expectativa alta (adversario muito mais fraco)
            # encolhe o piso na mesma proporcao de (1 - expectativa),
            # entao farmar fraco no fim da calibracao rende o raw
            # pequeno, nao +20 fixos. Monotonico: adversario mais
            # forte nunca rende menos que um mais fraco.
            min_win = _round(CALIB2_MIN_WIN * min(1.0, (1.0 - expected) / 0.5))
            delta = min(CALIB2_MAX_STEP, max(min_win, _round(raw)))
        elif score <= 0.0:
            delta = max(-CALIB2_MAX_STEP, min(0, _round(raw)))
        else:
            delta = max(-CALIB2_MAX_STEP, min(CALIB2_MAX_STEP, _round(raw)))
        # Beta 135 (500#129): o piso antigo era base - 10000, sempre
        # <= MIN_RATING (base <= MAX_RATING); o piso real e MIN_RATING.
        new_rating = min(MAX_RATING, max(rating + delta, MIN_RATING))
        return {
            "phase": "calib2", "step": calib2_games + 1, "total": CALIB2_GAMES,
            "delta": new_rating - rating, "new_rating": new_rating,
            "base_rating": base, "calib2_games": calib2_games + 1,
        }
    delta = _round(fide_k(rating) * (score - expected))
    new_rating = min(MAX_RATING, max(MIN_RATING, rating + delta))
    # Base fora da faixa também não persiste (0 continua sendo o sentinela).
    base = _safe_int(base_rating, 0)
    if base > MAX_RATING:
        base = rating
    elif 0 < base < MIN_RATING:
        base = MIN_RATING
    return {
        "phase": "fide", "step": 0, "total": 0,
        "delta": new_rating - rating, "new_rating": new_rating,
        "base_rating": base, "calib2_games": calib2_games,  # Beta 78: saneado (fuzz)
    }


def preview_deltas(rating, calib2_games, opponent_rating, pair_factor=1.0):
    """Beta 351: previsao de variacao (vitoria/empate/derrota) com a
    MESMA regra da liquidacao: compute_update (calibracao 3 primeiras,
    K FIDE, piso MIN_RATING) e, no online, o fator antifarm do par
    encolhendo a variacao igual ao settle_pvp_ratings. Nao escreve
    nada; e so leitura para a tela mostrar antes/durante a partida."""
    old_rating = _safe_int(rating, INITIAL_RATING) or INITIAL_RATING
    if opponent_rating is None:
        return None
    try:
        factor = float(pair_factor)
    except (TypeError, ValueError, OverflowError):
        factor = 1.0
    if not math.isfinite(factor) or factor <= 0 or factor > 1:
        factor = 1.0
    out = {}
    for label, score in (("win", 1.0), ("draw", 0.5), ("loss", 0.0)):
        result = compute_update(old_rating, 0, calib2_games,
                                opponent_rating, score)
        new_rating = min(MAX_RATING, max(MIN_RATING,
            result["new_rating"] - result["delta"]
            + _round(result["delta"] * factor)))
        out[label] = new_rating - old_rating
    out["calibrating"] = max(0, _safe_int(calib2_games, 0)) < CALIB2_GAMES
    return out


# ------------------------------------------------------------------ banco de dados
def _player_score(winner: str, player_color: str) -> float:
    if winner == 'draw':
        return 0.5
    return 1.0 if winner == player_color else 0.0


def _is_bot(name) -> bool:
    return bool(name) and str(name).startswith('Bot:')


def record_result(conn, game_id, username, kind, mode, old_rating, new_rating, phase, step, total):
    # Beta 116: ids saneados e prévia em BLOB curada antes de gravar;
    # o INSERT OR REPLACE antigo não casava a PK com a linha BLOB e
    # deixava dois registros da mesma liquidação.
    game_id, username, kind = _as_text(game_id), _as_text(username), _as_text(kind)
    if not game_id or not username or not kind:
        return
    # Beta 121: old/new absurdos (ex.: 10^9 corrompido) nao gravam delta
    # gigante no registro; clamp na faixa humana antes de gravar.
    old_rating = max(MIN_RATING, min(MAX_RATING, _safe_int(old_rating, INITIAL_RATING) or INITIAL_RATING))
    new_rating = max(MIN_RATING, min(MAX_RATING, _safe_int(new_rating, INITIAL_RATING) or INITIAL_RATING))
    # Beta 132 (500#139): primeiro registro vence — segunda chamada nao
    # apaga a trilha da liquidacao original (DELETE+INSERT antigo).
    if _already_recorded(conn, game_id, username, kind) is not None:
        return
    conn.execute(
        """INSERT OR IGNORE INTO game_rating_results
           (game_id, username, kind, mode, old_rating, new_rating, delta, phase, step, total)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (game_id, username, kind, _as_text(mode), old_rating, new_rating,
         new_rating - old_rating, _as_text(phase), _safe_int(step, 0), _safe_int(total, 0))  # Beta 78/121
    )


def _already_recorded(conn, game_id, username, kind):
    # Beta 116: linha prévia em BLOB não casava a igualdade crua e o
    # rating liquidava de novo. CAST reconhece; delta/new_rating
    # voltam saneados (BLOB neles vazava para o payload).
    game_id, username, kind = _as_text(game_id), _as_text(username), _as_text(kind)
    if not game_id:
        return None
    row = conn.execute(
        "SELECT delta, new_rating FROM game_rating_results "
        "WHERE CAST(game_id AS TEXT) = ? AND CAST(username AS TEXT) = ? AND CAST(kind AS TEXT) = ?",
        (game_id, username, kind)
    ).fetchone()
    if row is None:
        return None
    # Beta 121: delta/new gravados absurdos voltam clampados ao payload.
    return {'delta': max(-MAX_RATING, min(MAX_RATING, _safe_int(row['delta'], 0))),
            'new_rating': max(MIN_RATING, min(MAX_RATING, _safe_int(row['new_rating'], INITIAL_RATING) or INITIAL_RATING))}


def _game_players_match(conn, game_id, white_user, black_user) -> bool:
    """Beta 123: a partida precisa existir e os jogadores precisam ser
    os da linha gravada. Sem isto, settle direto com game_id fantasma
    (ou jogadores trocados) mudava rating e gravava registro de
    liquidacao sem partida nenhuma (reproduzido: rating 400->500 e
    delta Bermuda 182 com ids inexistentes). BLOB casa via CAST."""
    row = conn.execute(
        "SELECT white_user, black_user FROM games WHERE CAST(id AS TEXT) = ?",
        (_as_text(game_id),)).fetchone()
    return bool(row) and _as_text(row['white_user']) == _as_text(white_user) \
        and _as_text(row['black_user']) == _as_text(black_user)


def pair_rating_factor(prior_settlements) -> float:
    """Beta 161 (500#140): fator da variação pelo histórico do par.

    Contagem podre (negativa/texto) vale 0 — o chamador conta do
    banco com COUNT, então isto é só defesa em profundidade.
    """
    prior = max(0, _safe_int(prior_settlements, 0))
    if prior < PAIR_DIMINISHING_FULL:
        return 1.0
    if prior < PAIR_DIMINISHING_HALF_UNTIL:
        return 0.5
    return 0.25


_pair_rating_factor = pair_rating_factor  # alias legado (testes)


def _pair_settlements_last_day(conn, game_id, white_user, black_user) -> int:
    """Beta 161 (500#140): liquidações online do par nas últimas 24h.

    Conta partidas distintas (os dois registros da mesma partida
    são uma só), fora a atual — retry de liquidação parcial usa o
    mesmo fator da primeira tentativa. Cor trocada conta igual.
    CAST em tudo: linha legada em BLOB conta como texto, senão o
    farm escapava pelo BLOB. Carimbo ilegível ou no futuro além da
    folga de relógio conta como recente (fail-closed: apagar o
    rastro não rearma o integral).
    """
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM ("
        "SELECT CAST(r.game_id AS TEXT) AS gid "
        "FROM game_rating_results r "
        "JOIN games g ON CAST(g.id AS TEXT) = CAST(r.game_id AS TEXT) "
        "WHERE CAST(r.kind AS TEXT) = 'online' "
        "AND CAST(r.username AS TEXT) IN (?, ?) "
        "AND CAST(r.game_id AS TEXT) <> ? "
        "AND ((CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?) "
        "OR (CAST(g.white_user AS TEXT) = ? AND CAST(g.black_user AS TEXT) = ?)) "
        "AND (datetime(CAST(r.created_at AS TEXT)) IS NULL "
        "OR datetime(CAST(r.created_at AS TEXT)) > datetime('now', '+5 minutes') "
        "OR datetime(CAST(r.created_at AS TEXT)) >= datetime('now', '-1 day')) "
        "GROUP BY CAST(r.game_id AS TEXT)) AS pair_games",
        (white_user, black_user, game_id,
         white_user, black_user, black_user, white_user)).fetchone()
    return max(0, _safe_int(row['n'], 0)) if row else 0


def settle_pvp_ratings(conn, game_id, white_user, black_user, winner, mode='blitz'):
    """Rating online das duas pessoas de uma partida ranqueada entre humanos."""
    # Beta 116: sem game_id não há idempotência; não liquida.
    game_id, white_user, black_user = _as_text(game_id), _as_text(white_user), _as_text(black_user)
    if not game_id:
        return
    if not white_user or not black_user or _is_bot(white_user) or _is_bot(black_user) or not winner:
        return
    # Beta 105 (MELHORIAS_300 #29): partida contra si mesmo colapsava o
    # dict `rows` (um só registro, delta de +100) e winner fora da
    # whitelist virava derrota dos DOIS (_player_score trata qualquer outro
    # valor como 0). Nada disso é resultado válido: sai sem gravar nada.
    if white_user == black_user or winner not in ('white', 'black', 'draw'):
        return
    if not _game_players_match(conn, game_id, white_user, black_user):  # Beta 123
        return
    rows = {}
    for name in (white_user, black_user):
        rows[name] = conn.execute(
            # Beta 119: username em BLOB nao liquidava (CAST casa a conta)
            "SELECT rating, calib_base_rating, calib2_games FROM users WHERE CAST(username AS TEXT) = ?", (name,)  # Beta 144 (300#36)
        ).fetchone()
    if not rows[white_user] or not rows[black_user]:
        return
    # Beta 52 (bug profundo): a 1a calibracao foi excluida do jogo, mas o
    # portao "os dois calibrated" ficou: conta nova nascia com calibrated=0
    # para sempre e o rating online ranqueado nunca mudava (reproduzido:
    # partida ranqueada encerrada sem nenhuma linha em game_rating_results).
    # Sem portão: toda conta liquida pela 2ª calibração/FIDE a partir do
    # rating atual (400 no cadastro), como na regra vigente.
    # Beta 78: rating NULL/texto saneado já no snapshot (a guarda rating = ?
    # nunca casaria com NULL e compute_update derrubava a liquidação).
    ratings = {name: (_safe_int(rows[name]['rating'], INITIAL_RATING) or INITIAL_RATING) for name in rows}
    # Beta 294: online separado por classe (bullet/blitz/rapid).
    mode = mode if mode in ('bullet', 'blitz', 'rapid') else 'blitz'
    for name in rows:
        conn.execute(
            "INSERT INTO online_profiles (username, mode, rating, calib_base_rating, calib2_games) "
            "SELECT ?, ?, ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM online_profiles "
            "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?)",
            (name, mode, ratings[name], _safe_int(rows[name]['calib_base_rating'], 0),
             max(0, _safe_int(rows[name]['calib2_games'], 0)), name, mode))
        prof = conn.execute(
            "SELECT rating FROM online_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (name, mode)).fetchone()
        if prof:
            ratings[name] = _safe_int(prof['rating'], ratings[name]) or ratings[name]
    # Beta 161 (500#140): fator do par calculado uma vez, antes dos
    # dois lados — ganho e perda encolhem pelo mesmo fator e o
    # retry parcial (um lado já registrado) não muda o fator,
    # porque a partida atual fica fora da contagem.
    pair_factor = pair_rating_factor(
        _pair_settlements_last_day(conn, game_id, white_user, black_user))
    # Beta 226 (500#220): variação encolhida pelo anti-farm conta
    # na métrica da área (1 por liquidação, não por jogador).
    if pair_factor < 1.0:
        record_counter('farm_guard')
    # Beta 135 (500#165): UPDATEs dos dois em ordem canonica de
    # username — duas liquidacoes cruzadas no PG nao travam em ciclo.
    for name, color, opponent in sorted(
            ((white_user, 'white', black_user), (black_user, 'black', white_user)),
            key=lambda item: item[0]):
        if _already_recorded(conn, game_id, name, 'online'):
            continue
        # Beta 105 (MELHORIAS_300 #19): o loop otimista esgotava as 10
        # tentativas em silêncio (linha apagada entre snapshot e UPDATE) e
        # o chamador devolvia fim de partida com rating_change=0 como
        # sucesso — liquidação perdida sem deixar rastro. Agora o esgotamento
        # sem registro e com a conta ainda viva vira aviso no log, para
        # investigação/retry posterior (a conta apagada no meio não é erro).
        recorded = False
        # Beta 65 (bug profundo): a liquidação gravava o rating ABSOLUTO
        # calculado da leitura inicial, sem guarda. Duas partidas do mesmo
        # jogador terminando juntas (travas game:{id} diferentes; no
        # PostgreSQL elas não se excluem) liam o mesmo rating e a segunda
        # escrita apagava a variação da primeira (lost update — reproduzido:
        # duas vitórias, calib2_games parava em 1). Agora o UPDATE só vale
        # sobre a linha lida (rating + calib2_games); se outra liquidação
        # passou no meio, relê a linha atual e recalcula sobre ela. O rating
        # do adversário continua o de antes DESTA partida (ratings[opponent]).
        # Beta 72: 10 tentativas (eram 3) — com 3, corridas repetidas
        # esgotavam a guarda otimista e a liquidação se perdia em silêncio.
        for _attempt in range(10):
            # Beta 72: claim único reconferido a cada tentativa — se outra
            # liquidação desta mesma partida já registrou, não liquida de novo.
            if _already_recorded(conn, game_id, name, 'online'):
                break
            row = conn.execute(
                "SELECT rating, calib_base_rating, calib2_games FROM online_profiles "
                "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (name, mode)
            ).fetchone()
            if not row:
                break
            # Beta 78: valores saneados alimentam cálculo E guardas (NULL não
            # casa em rating = NULL; texto não casa em COALESCE = ? numérico).
            old_rating = _safe_int(row['rating'], INITIAL_RATING) or INITIAL_RATING
            old_calib2 = max(0, _safe_int(row['calib2_games'], 0))
            # Beta 80 (bug profundo): rating/calib2 em TEXTO nunca casa a
            # guarda COALESCE(...) = ? numérica — as 10 tentativas falhavam
            # e, com o claim da partida já consumido por quem chamou, o
            # rating daquela partida se perdia para sempre. Valor podre
            # (impossível no PostgreSQL, de coluna tipada) é curado para o
            # saneado, casando pelo texto cru, e o loop recomeça limpo.
            # Beta 120: calib2_games NEGATIVO é int, mas a guarda
            # COALESCE(calib2_games, 0) = 0 nunca casa com -5: o loop
            # otimista esgotava e a liquidação se perdia. Negativo
            # também cura (grava o saneado max(0, ...) casando pelo
            # valor cru no CAST abaixo).
            if not isinstance(row['rating'], int) or not isinstance(row['calib2_games'], int) or row['calib2_games'] < 0:  # Beta 90: BLOB/NULL/float também curam
                conn.execute(
                    "UPDATE online_profiles SET rating = ?, calib2_games = ? WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
                    (old_rating, old_calib2, name, mode))
                continue
            result = compute_update(old_rating, row['calib_base_rating'] or 0, old_calib2,
                                    ratings[opponent], _player_score(winner, color))
            # Beta 161 (500#140): encolhe só a variação (delta já
            # nasce sobre o rating saneado/clampado); calib2_games
            # avança igual — farmar o mesmo par queima a calibração
            # rendendo cada vez menos.
            new_rating = min(MAX_RATING, max(MIN_RATING,
                result['new_rating'] - result['delta']
                + _round(result['delta'] * pair_factor)))
            updated = conn.execute(
                "UPDATE online_profiles SET rating = ?, calib_base_rating = ?, calib2_games = ?, "
                "games_played = COALESCE(games_played, 0) + 1 "
                "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND COALESCE(rating, 400) = ? AND COALESCE(calib2_games, 0) = ?",
                (new_rating, result['base_rating'], result['calib2_games'], name, mode,
                 old_rating, old_calib2)
            )
            if updated.rowcount >= 1:
                # users.rating segue como espelho legado da ultima classe jogada.
                conn.execute("UPDATE users SET rating = ?, calib_base_rating = ?, calib2_games = ? "
                             "WHERE CAST(username AS TEXT) = ?",
                             (new_rating, result['base_rating'], result['calib2_games'], name))
            if updated.rowcount >= 1:
                record_result(conn, game_id, name, 'online', mode, old_rating, new_rating,
                              result['phase'], result['step'], result['total'])
                recorded = True
                break
        if not recorded and not _already_recorded(conn, game_id, name, 'online'):
            still_there = conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?", (name,)).fetchone()
            if still_there:
                record_counter('settlement_lost')  # Beta 226 (500#220)
                logger.warning("liquidação online perdida: game %s user %s sem registro após 10 tentativas",
                               game_id, name)


def settle_bermuda_rating(conn, game_id, game_type, classic_mode, classic_bot_number, bot_rating,
                          white_user, black_user, winner, valid_modes):
    """Rating Bermuda (modo offline contra bots) de um modo: Bullet, Blitz ou Rápida."""
    game_type, classic_mode = _as_text(game_type), _as_text(classic_mode)  # Beta 100: BLOB não perde a liquidação em silêncio
    game_id, white_user, black_user = _as_text(game_id), _as_text(white_user), _as_text(black_user)  # Beta 116
    if not game_id or game_type != 'bot' or classic_mode not in valid_modes or not classic_bot_number or not winner:
        return 0
    # Beta 105 (MELHORIAS_300 #29): idem à liquidação online — winner fora
    # da whitelist e partida contra si mesmo saem sem gravar nada.
    if winner not in ('white', 'black', 'draw') or white_user == black_user:
        return 0
    bot_is_white = _is_bot(white_user)
    player_user = black_user if bot_is_white else white_user
    player_color = 'black' if bot_is_white else 'white'
    if not player_user or _is_bot(player_user):
        return 0
    if not _game_players_match(conn, game_id, white_user, black_user):  # Beta 123
        return 0
    previous = _already_recorded(conn, game_id, player_user, 'bermuda')
    if previous:
        return previous['delta']
    # Beta 105 (MELHORIAS_300 #19/#30): perfil ausente devolvia 0 e a
    # liquidação se perdia — garante o perfil antes de liquidar (conta
    # inexistente não ganha perfil, ver ensure_bermuda_profiles).
    ensure_bermuda_profiles(conn, player_user, valid_modes)
    # Beta 105 (MELHORIAS_300 #24): rating do bot corrompido (ex.: 10^9)
    # distorcia a expectativa e a missão wins_2000; faixa válida antes de usar.
    bot_rating = clamp_bot_rating(bot_rating, 500)
    # Beta 65: UPDATE guardado por rating + calib2_games lidos (mesma regra
    # da liquidação online). Duas partidas Bermuda terminando juntas não
    # podem apagar a variação uma da outra; sem casar, relê e recalcula.
    # Beta 72: 10 tentativas (eram 3) — com 3, corridas repetidas
    # esgotavam a guarda otimista e a liquidação se perdia em silêncio.
    for _attempt in range(10):
        # Beta 72: claim único reconferido a cada tentativa (idem online).
        if _already_recorded(conn, game_id, player_user, 'bermuda'):
            return 0
        profile = conn.execute(
            "SELECT rating, calib_base_rating, calib2_games FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (player_user, classic_mode)
        ).fetchone()
        if not profile:
            return 0
        # Beta 78: perfil saneado (NULL/texto não derruba nem trava a guarda).
        prof_rating = _safe_int(profile['rating'], INITIAL_RATING) or INITIAL_RATING
        prof_calib2 = max(0, _safe_int(profile['calib2_games'], 0))
        # Beta 80: mesma cura da liquidação online — texto em rating/calib2
        # nunca casaria a guarda e o claim queimado perdia o rating.
        # Beta 120: calib2_games negativo idem ao PvP (guarda = 0
        # nunca casa com o negativo; cura grava o saneado).
        if not isinstance(profile['rating'], int) or not isinstance(profile['calib2_games'], int) or profile['calib2_games'] < 0:  # Beta 90: BLOB/NULL/float também curam
            conn.execute(
                "UPDATE classic_profiles SET rating = ?, calib2_games = ? WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? "
                "AND COALESCE(CAST(rating AS TEXT), '') = COALESCE(CAST(? AS TEXT), '') "
                "AND COALESCE(CAST(calib2_games AS TEXT), '') = COALESCE(CAST(? AS TEXT), '')",
                (prof_rating, prof_calib2, player_user, classic_mode, profile['rating'], profile['calib2_games']))
            continue
        result = compute_update(prof_rating, profile['calib_base_rating'] or 0, prof_calib2,
                                bot_rating or 0, _player_score(winner, player_color))
        # Beta 104 (300#27): COALESCE em games_played — NULL legado somava NULL para sempre.
        updated = conn.execute(
            """UPDATE classic_profiles SET rating = ?, games_played = COALESCE(games_played, 0) + 1,
                      calib_base_rating = ?, calib2_games = ?
               WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND COALESCE(rating, 400) = ? AND COALESCE(calib2_games, 0) = ?""",
            (result['new_rating'], result['base_rating'], result['calib2_games'], player_user, classic_mode,
             prof_rating, prof_calib2)
        )
        if updated.rowcount < 1:
            continue
        record_result(conn, game_id, player_user, 'bermuda', classic_mode, prof_rating, result['new_rating'],
                      result['phase'], result['step'], result['total'])
        _settle_bermuda_bot_rating(conn, player_user, classic_mode, classic_bot_number, prof_rating,
                                   _player_score(winner, player_color))
        return result['delta']
    # Beta 105 (MELHORIAS_300 #19): loop esgotado sem gravar — aviso no log.
    record_counter('settlement_lost')  # Beta 226 (500#220)
    logger.warning("liquidação bermuda perdida: game %s user %s mode %s sem registro após 10 tentativas",
                   game_id, player_user, classic_mode)
    return 0


def _settle_bermuda_bot_rating(conn, player_user, classic_mode, bot_number, player_rating_before, player_score):
    """O bot enfrentado também ganha ou perde rating (Elo comum, mesmos K da simulação dos bots)."""
    player_user, classic_mode = _as_text(player_user), _as_text(classic_mode)  # Beta 116
    # Beta 65: UPDATE guardado pelo rating lido; se a simulação dos bots ou
    # outra partida mexeu no rating no meio, relê e recalcula (sem apagar a
    # variação alheia com a escrita absoluta).
    # Beta 72: 10 tentativas (eram 3) — com 3, corridas repetidas
    # esgotavam a guarda otimista e a liquidação se perdia em silêncio.
    for _attempt in range(10):
        bot = conn.execute(
            "SELECT rating FROM classic_bots WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND CAST(bot_number AS INTEGER) = ?",
            (player_user, classic_mode, bot_number)
        ).fetchone()
        if not bot:
            return
        # Beta 80 (bug profundo): rating cru do bot (NULL/texto) derrubava a
        # liquidação DEPOIS de o rating do jogador já ter sido gravado — a
        # exceção desfazia tudo, /move e o resgate respondiam 500 em loop e
        # a partida Bermuda daquele bot ficava travada para sempre.
        # Saneia na leitura e cura o valor podre antes da guarda.
        raw_before = bot['rating']
        before = _safe_int(raw_before, INITIAL_RATING) or INITIAL_RATING
        # Beta 105 (MELHORIAS_300 #24): rating de bot fora da faixa (ex.:
        # 10^9 corrompido) persistia sem teto — só havia o piso max(200).
        # Cura o valor podre para a faixa válida antes da guarda, como os
        # demais campos corrompidos.
        if not isinstance(raw_before, int) or before < BOT_RATING_MIN or before > BOT_RATING_MAX:
            before = clamp_bot_rating(raw_before, INITIAL_RATING)
            conn.execute(
                "UPDATE classic_bots SET rating = ? WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND CAST(bot_number AS INTEGER) = ? "
                "AND COALESCE(CAST(rating AS TEXT), '') = COALESCE(CAST(? AS TEXT), '')",
                (before, player_user, classic_mode, bot_number, raw_before))
            continue
        k = 8 if before >= 2500 else (14 if before >= 1800 else 28)
        expected = expected_score(before, player_rating_before)
        after = max(BOT_RATING_MIN, min(BOT_RATING_MAX, _round(before + k * ((1.0 - player_score) - expected))))
        updated = conn.execute(
            "UPDATE classic_bots SET rating = ? WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND CAST(bot_number AS INTEGER) = ? AND rating = ?",
            (after, player_user, classic_mode, bot_number, before)
        )
        if updated.rowcount >= 1:
            return
    # Beta 116 (padrao Beta 105): loop esgotado sem gravar o rating do
    # bot nao some em silencio (o do jogador ja foi registrado, entao
    # uma nova chamada nao refaz esta parte; o aviso e o rastro).
    record_counter('settlement_lost')  # Beta 226 (500#220)
    logger.warning("rating do bot bermuda perdido: user %s mode %s bot %s sem escrita apos 10 tentativas",
                   player_user, classic_mode, bot_number)


def ensure_bermuda_profiles(conn, username, valid_modes):
    """Garante o rating Bermuda (Bullet/Blitz/Rápida) de um jogador, com a mesma semente usada no perfil clássico."""
    user = conn.execute("SELECT rating, calibrated FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    # Beta 105 (MELHORIAS_300 #30): conta inexistente ganhava 3 perfis
    # (um por modo) — perfil sem dono. Sem conta, não cria nada.
    if not user:
        return
    # Beta 105: calibrated em texto ('yes') virava 0 no _safe_int e o perfil
    # nascia com 400 mesmo com a conta em 2000. Texto de confirmação
    # ('1'/'true'/'yes') também vale como calibrado; a semente é o rating
    # da conta quando calibrada, 400 nos demais casos.
    calibrated_text = _as_text(user['calibrated']).strip().lower()
    calibrated = bool(_safe_int(user['calibrated'])) or calibrated_text in ('1', 'true', 'yes')
    # Beta 119: semente clampada na faixa humana — rating corrompido
    # (ex.: 999999999) era promovido a perfil Bermuda persistente.
    seed_rating = (max(MIN_RATING, min(MAX_RATING, _safe_int(user['rating'], INITIAL_RATING) or INITIAL_RATING)) if calibrated else INITIAL_RATING)
    for mode in valid_modes:
        # Beta 117: perfil em BLOB nao casa a PK do INSERT OR IGNORE e
        # nascia um perfil texto zerado ao lado (progresso resetado).
        conn.execute(
            "INSERT INTO classic_profiles (username, mode, rating) SELECT ?, ?, ? "
            "WHERE NOT EXISTS (SELECT 1 FROM classic_profiles "
            "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?)",
            (username, mode, seed_rating, username, mode))


def settle_bermuda_pvp_rating(conn, game_id, classic_mode, white_user, black_user, winner, valid_modes):
    """Partida Bermuda entre dois jogadores: o rating Bermuda do ritmo (Bullet/Blitz/Rápida) dos dois é atualizado."""
    classic_mode = _as_text(classic_mode)  # Beta 100
    game_id, white_user, black_user = _as_text(game_id), _as_text(white_user), _as_text(black_user)  # Beta 116
    if not game_id or classic_mode not in valid_modes or not winner or not white_user or not black_user:
        return 0
    # Beta 105 (MELHORIAS_300 #29): idem à liquidação online — winner fora
    # da whitelist e partida contra si mesmo saem sem gravar nada.
    if winner not in ('white', 'black', 'draw') or white_user == black_user:
        return 0
    if _is_bot(white_user) or _is_bot(black_user):
        return 0
    if not _game_players_match(conn, game_id, white_user, black_user):  # Beta 123
        return 0
    for user in (white_user, black_user):
        ensure_bermuda_profiles(conn, user, valid_modes)
    profiles = {
        user: conn.execute(
            "SELECT rating, calib_base_rating, calib2_games FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (user, classic_mode)
        ).fetchone()
        for user in (white_user, black_user)
    }
    # Beta 78: profile apagado entre o ensure e o snapshot (exclusão de conta
    # concorrente no PostgreSQL) derrubava a liquidação com TypeError em
    # profiles[opponent]['rating']; sem os dois perfis, sai cedo como as
    # demais liquidações.
    if not profiles.get(white_user) or not profiles.get(black_user):
        return 0
    deltas = {}
    # Beta 135 (500#166): idem ordem canonica nos UPDATEs Bermuda.
    for user, color in sorted(((white_user, 'white'), (black_user, 'black')),
                              key=lambda item: item[0]):
        previous = _already_recorded(conn, game_id, user, 'bermuda')
        if previous:
            deltas[user] = previous['delta']
            continue
        opponent = black_user if user == white_user else white_user
        # Os dois são atualizados com o rating que o adversário tinha ANTES da partida.
        # Beta 65: UPDATE guardado por rating + calib2_games lidos; se outra
        # liquidação do mesmo jogador passou no meio, relê e recalcula sobre
        # a linha atual (o rating do adversário continua o inicial acima).
        # Beta 72: 10 tentativas (eram 3) — com 3, corridas repetidas
        # esgotavam a guarda otimista e a liquidação se perdia em silêncio.
        for _attempt in range(10):
            # Beta 72: claim único reconferido a cada tentativa (idem online).
            if _already_recorded(conn, game_id, user, 'bermuda'):
                break
            profile = conn.execute(
                "SELECT rating, calib_base_rating, calib2_games FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
                (user, classic_mode)
            ).fetchone()
            if not profile:
                break
            # Beta 78: saneados como nos demais caminhos (ver acima).
            prof_rating = _safe_int(profile['rating'], INITIAL_RATING) or INITIAL_RATING
            prof_calib2 = max(0, _safe_int(profile['calib2_games'], 0))
            # Beta 80: mesma cura das demais liquidações (texto nunca casa a
            # guarda; claim queimado perdia o rating Bermuda PvP).
            # Beta 120: calib2_games negativo idem ao PvP/Bermuda.
            if not isinstance(profile['rating'], int) or not isinstance(profile['calib2_games'], int) or profile['calib2_games'] < 0:  # Beta 90: BLOB/NULL/float também curam
                conn.execute(
                    "UPDATE classic_profiles SET rating = ?, calib2_games = ? WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? "
                    "AND COALESCE(CAST(rating AS TEXT), '') = COALESCE(CAST(? AS TEXT), '') "
                    "AND COALESCE(CAST(calib2_games AS TEXT), '') = COALESCE(CAST(? AS TEXT), '')",
                    (prof_rating, prof_calib2, user, classic_mode, profile['rating'], profile['calib2_games']))
                continue
            opp_rating = _safe_int(profiles[opponent]['rating'], INITIAL_RATING) or INITIAL_RATING
            result = compute_update(prof_rating, profile['calib_base_rating'] or 0, prof_calib2,
                                    opp_rating, _player_score(winner, color))
            # Beta 104 (300#27): COALESCE em games_played (idem acima).
            updated = conn.execute(
                """UPDATE classic_profiles SET rating = ?, games_played = COALESCE(games_played, 0) + 1,
                          calib_base_rating = ?, calib2_games = ?
                   WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ? AND COALESCE(rating, 400) = ? AND COALESCE(calib2_games, 0) = ?""",
                (result['new_rating'], result['base_rating'], result['calib2_games'], user, classic_mode,
                 prof_rating, prof_calib2)
            )
            if updated.rowcount < 1:
                continue
            record_result(conn, game_id, user, 'bermuda', classic_mode, prof_rating, result['new_rating'],
                          result['phase'], result['step'], result['total'])
            deltas[user] = result['delta']
            break
        # Beta 105 (MELHORIAS_300 #19): loop esgotado sem gravar e sem
        # registro prévio — aviso no log (conta apagada no meio não é erro).
        if user not in deltas and not _already_recorded(conn, game_id, user, 'bermuda'):
            still_there = conn.execute(
                "SELECT 1 FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (user, classic_mode)).fetchone()
            if still_there:
                record_counter('settlement_lost')  # Beta 226 (500#220)
                logger.warning("liquidação bermuda pvp perdida: game %s user %s mode %s sem registro após 10 tentativas",
                               game_id, user, classic_mode)
    return deltas.get(white_user, 0)


# Beta 327 (latencia): sentinela de "sem leitura previa" do
# describe_ratings. O poll /state (800 ms) ja le as linhas dos dois
# jogadores para nome/capa; passar essas linhas aqui dispensa as
# releituras de rating/perfil DESTE poll — so na 1a chamada, antes de
# qualquer escrita (as chamadas pos-liquidacao seguem sem os
# parametros e releem frescas, como sempre). None explicito = linha
# confirmadamente inexistente na leitura previa; a sentinela = nao
# lida (comportamento legado, SQL de sempre).
RATING_PRE_NOT_READ = object()


def online_class_mode(time_initial, time_increment=0) -> str:
    """Ciclo 2: classe online do ritmo, espelhando a liquidacao
    (custom -> blitz, como settle_pvp_ratings). Fila/cabecalho e
    liquidacao leem a MESMA classe."""
    def _num(value):
        if isinstance(value, bool):
            return 0
        try:
            return max(0, int(float(value)))
        except (TypeError, ValueError, OverflowError):
            return 0
    total = _num(time_initial) + 40 * _num(time_increment)
    if total < 180:
        return 'bullet'
    if total < 600:
        return 'blitz'
    if total <= 1800:
        return 'rapid'
    return 'blitz'


def online_profile_rating(conn, username, mode, mirror_rating,
                          mirror_calib2=0):
    """Rating/calib da classe; sem perfil, o espelho (fallback = seed
    que a liquidacao usaria). Nao escreve em caminho quente."""
    if mode not in ('bullet', 'blitz', 'rapid'):
        return mirror_rating, mirror_calib2
    row = conn.execute(
        "SELECT rating, calib2_games FROM online_profiles "
        "WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
        (_as_text(username), mode)).fetchone()
    if not row:
        return mirror_rating, mirror_calib2
    return (_safe_int(row['rating'], mirror_rating) or mirror_rating,
            max(0, _safe_int(row['calib2_games'], 0)))


def describe_ratings(conn, game_type, classic_mode, bot_number, bot_rating, white_user, black_user, current_user,
                     pre_user=RATING_PRE_NOT_READ, pre_opp_user=RATING_PRE_NOT_READ,
                     pre_profile=RATING_PRE_NOT_READ, pre_opp_profile=RATING_PRE_NOT_READ,
                     online_mode='', rated=False, game_id='',
                     classic_bot_number=0, rating_blocked=False, pair_factor=None):
    """Ratings que o cabeçalho da partida deve mostrar para quem está jogando."""
    if current_user not in (white_user, black_user):
        return {}
    opponent = black_user if current_user == white_user else white_user
    user = pre_user if pre_user is not RATING_PRE_NOT_READ else conn.execute(
        "SELECT rating, calib_base_rating, calib2_games FROM users WHERE CAST(username AS TEXT) = ?",  # Beta 119; Beta 144 (300#36): calibrated/calibration_games nao eram lidos
        (current_user,)
    ).fetchone()
    if not user:
        return {}
    if classic_mode:
        profile = pre_profile if pre_profile is not RATING_PRE_NOT_READ else conn.execute(
            "SELECT rating, calib_base_rating, calib2_games FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?",
            (current_user, classic_mode)
        ).fetchone()
        opp_rating = bot_rating
        if game_type == 'pvp' and opponent:
            opp_profile = pre_opp_profile if pre_opp_profile is not RATING_PRE_NOT_READ else conn.execute(
                "SELECT rating FROM classic_profiles WHERE CAST(username AS TEXT) = ? AND CAST(mode AS TEXT) = ?", (opponent, classic_mode)
            ).fetchone()
            opp_rating = opp_profile['rating'] if opp_profile else None
        # Beta 80: exibição saneada — calib2_games/rating em texto derrubava
        # o poll /state com TypeError a cada 800 ms (tela morta, embora o
        # lance ainda passasse). Mesmo saneamento das liquidações.
        # Beta 105 (MELHORIAS_300 #31): sem perfil, exibia 400 fictício com
        # calibrating=False — jogador novo parecia ter rating medido. Sem
        # perfil não há rating: None (o cliente cai para o rating da conta)
        # e calibrando, como jogador novo de fato está.
        # Beta 105 (#24): rating de bot do banco passa pela faixa válida.
        my_rating = (max(MIN_RATING, min(MAX_RATING, _safe_int(profile['rating'], INITIAL_RATING) or INITIAL_RATING)) if profile else None)  # Beta 119: clamp humano
        opp_display = (clamp_bot_rating(opp_rating, INITIAL_RATING) if game_type == 'bot' and opp_rating is not None
                       else ((max(MIN_RATING, min(MAX_RATING, _safe_int(opp_rating, INITIAL_RATING) or INITIAL_RATING))) if opp_rating is not None else None))
        # Beta 351: previsao Bermuda so onde a liquidacao existe:
        # PvP Bermuda ou bot oficial Bermuda nao assistido/restaurado.
        # Sem perfil nao inventa semente: preview None.
        preview = None
        if profile and opp_display is not None and not rating_blocked and not (rated and game_type == 'pvp') and (
                game_type == 'pvp'
                or (game_type == 'bot' and _safe_int(classic_bot_number, 0))):
            preview = preview_deltas(
                _safe_int(profile['rating'], INITIAL_RATING) or INITIAL_RATING,
                profile['calib2_games'], opp_display)
        return {
            "kind": "bermuda", "mode": _as_text(classic_mode),  # Beta 93: BLOB não derruba o /state
            "my_rating": my_rating,
            "opp_rating": opp_display,
            "calibrating": (max(0, _safe_int(profile['calib2_games'], 0)) < CALIB2_GAMES) if profile else True,
            "preview": preview,
        }
    # Beta 72: a exibição não usa mais a calibração 1 (excluída do jogo):
    # "calibrando" é a 2ª calibração em andamento (calib2_games <
    # CALIB2_GAMES), igual ao PvP e ao Bermuda. Antes o ramo contra bot
    # mostrava calibração 1 e o PvP exigia calibrated=1 (invertido: conta
    # nova nunca aparecia calibrando). calibration_step continua no
    # payload (contrato), agora contando a 2ª calibração.
    # Beta 80: calib2/rating saneados também aqui (ver ramo Bermuda acima).
    my_calib2 = max(0, _safe_int(user['calib2_games'], 0))
    calibrating = my_calib2 < CALIB2_GAMES
    my_rating = max(MIN_RATING, min(MAX_RATING, _safe_int(user['rating'], INITIAL_RATING) or INITIAL_RATING))  # Beta 119
    if game_type == 'bot':
        return {
            # Beta 136 (500#190): treino contra bot nao e 'online'.
            "kind": "bot", "mode": "", "my_rating": my_rating,
            # Beta 105 (#24): rating de bot do banco passa pela faixa válida.
            "opp_rating": clamp_bot_rating(bot_rating, INITIAL_RATING) if bot_rating is not None else None,
            "calibrating": calibrating,
            "calibration_step": my_calib2 + 1 if calibrating else 0,
            "preview": None,  # Beta 351: treino contra bot nao liquida
        }
    # Beta 327: linha previa do adversario (mesma leitura do cabecalho)
    # dispensa o SELECT separado; sem ela, o SELECT legado de sempre.
    opp_row = (pre_opp_user if pre_opp_user is not RATING_PRE_NOT_READ
               else conn.execute("SELECT rating FROM users WHERE CAST(username AS TEXT) = ?", (opponent,)).fetchone()) if opponent else None
    opp_rating = ((max(MIN_RATING, min(MAX_RATING, _safe_int(opp_row['rating'], INITIAL_RATING) or INITIAL_RATING))) if opp_row else None)
    # Ciclo 2: cabecalho PvP mostra o rating DA CLASSE da partida
    # (antes: espelho da ultima classe jogada). Sem perfil da classe,
    # fallback = espelho (seed da liquidacao).
    # Ciclo 4: se as linhas previas ja trazem o perfil da classe
    # (subqueries escalares da leitura do cabecalho no /state),
    # nenhum SQL novo; sem a coluna (pos-liquidacao, gemea, conta
    # ausente) vale a consulta de sempre, 1 SQL p/ os dois lados.
    if online_mode in ('bullet', 'blitz', 'rapid'):
        def _preloaded(row):
            return (row is not None
                    and 'online_profile_present' in row.keys())
        if _preloaded(user) and (opp_row is not None
                                 and _preloaded(opp_row)
                                 or not opponent):
            _prof = {}
            if _safe_int(user['online_profile_present'], 0):
                _prof[current_user] = {
                    'rating': user['online_rating'],
                    'calib2_games': user['online_calib2_games']}
            if opponent and _safe_int(
                    opp_row['online_profile_present'], 0):
                _prof[opponent] = {
                    'rating': opp_row['online_rating'],
                    'calib2_games': opp_row['online_calib2_games']}
        else:
            _prof = {}
            for _r in conn.execute(
                    "SELECT username, rating, calib2_games FROM online_profiles "
                    "WHERE CAST(username AS TEXT) IN (?, ?) AND CAST(mode AS TEXT) = ?",
                    (current_user, opponent, online_mode)).fetchall():
                _prof.setdefault(_as_text(_r['username']), _r)
        if current_user in _prof:
            my_rating = max(MIN_RATING, min(MAX_RATING,
                _safe_int(_prof[current_user]['rating'], my_rating) or my_rating))
            my_calib2 = max(0, _safe_int(
                _prof[current_user]['calib2_games'], 0))
            calibrating = my_calib2 < CALIB2_GAMES
        if opponent in _prof:
            opp_rating = max(MIN_RATING, min(MAX_RATING,
                _safe_int(_prof[opponent]['rating'], opp_rating or INITIAL_RATING)
                or (opp_rating or INITIAL_RATING)))
    # Beta 351: previsao ranqueada com o antifarm do par (mesma
    # contagem da liquidacao, partida atual fora). Casual (rated=0)
    # nao mostra variacao inexistente.
    preview = None
    if rated and opponent and opp_rating is not None:
        # pair_factor pronto (subquery da leitura do cabecalho do
        # poll) dispensa SQL novo; sem ele, conta aqui (mesma regra).
        factor = pair_factor if pair_factor is not None else (
            pair_rating_factor(_pair_settlements_last_day(
                conn, _as_text(game_id), white_user, black_user))
            if game_id else 1.0)
        preview = preview_deltas(my_rating, my_calib2, opp_rating,
                                 factor)
    return {
        "kind": "online", "mode": online_mode if online_mode in ('bullet', 'blitz', 'rapid') else "",
        "my_rating": my_rating, "opp_rating": opp_rating,
        "calibrating": calibrating,
        "preview": preview,
    }


def get_rating_summary(conn, game_id, username, prefer_kind=None):
    # Beta 105 (MELHORIAS_300 #32): sem ORDER BY, a linha escolhida era a
    # que a PK devolvesse primeiro — com registros online e bermuda para o
    # mesmo jogo/usuário, o resumo variava. Ordem determinística: mais
    # recente primeiro (e kind como desempate).
    rows = conn.execute(
        "SELECT kind, mode, old_rating, new_rating, delta, phase, step, total FROM game_rating_results "
        # Ciclo 10: (created_at IS NULL) ASC = NULL por ultimo no
        # DESC, como no SQLite; sem o termo o PG escolhia o resumo
        # sem data como o mais recente.
        "WHERE CAST(game_id AS TEXT) = ? AND CAST(username AS TEXT) = ? "
        "ORDER BY (created_at IS NULL) ASC, created_at DESC, kind ASC",
        (_as_text(game_id), _as_text(username))  # Beta 116: registro em BLOB aparece no resumo
    ).fetchall()
    if not rows:
        return None
    chosen = next((r for r in rows if _as_text(r['kind']) == prefer_kind), rows[0]) if prefer_kind else rows[0]
    # Beta 89: valores crus vazavam texto/gigante no payload pós-jogo
    # (rating_change/new_rating do cliente); saneia como nos demais payloads.
    # Beta 105 (#32): kind/mode/phase em BLOB derrubavam o json.dumps do
    # resumo com TypeError — decodifica como nos demais payloads; delta é
    # recalculado (new-old) em vez de confiar no gravado, que podia divergir.
    # Beta 121: resumo tambem clampado (delta recalculado ja nasce sao).
    old_rating = max(MIN_RATING, min(MAX_RATING, _safe_int(chosen['old_rating'], INITIAL_RATING) or INITIAL_RATING))
    new_rating = max(MIN_RATING, min(MAX_RATING, _safe_int(chosen['new_rating'], INITIAL_RATING) or INITIAL_RATING))
    return {
        "kind": _as_text(chosen['kind']), "mode": _as_text(chosen['mode']),
        "old_rating": old_rating,
        "new_rating": new_rating, "delta": new_rating - old_rating,
        "phase": _as_text(chosen['phase']),
        "step": _safe_int(chosen['step']), "total": _safe_int(chosen['total']),
    }


def retroactive_bermuda_settlement(conn, valid_modes):
    """Beta 294: ingressa partidas antigas contra bot oficial que nunca
    liquidaram Bermuda (classic_mode vazio fora da aba Bermuda).
    Idempotente: game_rating_results e o claim; quem ja liquidou nao
    liquida de novo. Assistida/restaurada/abortada fora. Sem moeda."""
    from core.engine import categorize_time_control
    rows = conn.execute(
        "SELECT id, white_user, black_user, winner, bot_number, bot_rating, "
        "bot_seal, classic_mode, classic_bot_number, time_initial, time_increment "
        "FROM games WHERE CAST(game_type AS TEXT) = 'bot' "
        "AND CAST(winner AS TEXT) IN ('white', 'black', 'draw') "
        "AND COALESCE(CAST(restored AS INTEGER), 0) = 0 "
        "AND COALESCE(CAST(assisted AS INTEGER), 0) = 0 "
        "ORDER BY created_at ASC, id ASC").fetchall()
    settled = 0
    for row in rows:
        seal = _as_text(row['bot_seal'])
        number = _safe_int(row['classic_bot_number'], 0) or _safe_int(row['bot_number'], 0)
        if not seal and not number:
            continue
        mode = _as_text(row['classic_mode'])
        if mode not in valid_modes:
            mode = categorize_time_control(row['time_initial'], row['time_increment'])
        if mode not in valid_modes:
            continue
        if _already_recorded(conn, _as_text(row['id']),
                             _as_text(row['black_user']) if _is_bot(row['white_user']) else _as_text(row['white_user']),
                             'bermuda'):
            continue
        conn.execute(
            "UPDATE games SET classic_mode = ?, classic_bot_number = ? WHERE CAST(id AS TEXT) = ?",
            (mode, number or 1, _as_text(row['id'])))
        delta = settle_bermuda_rating(
            conn, row['id'], 'bot', mode, number or 1, row['bot_rating'],
            row['white_user'], row['black_user'], row['winner'], valid_modes)
        settled += 1
    return settled


def pair_factor_for(conn, first_user, second_user):
    """Fator antifarm do par para previsão fora de partida (ex.:
    central do torneio online antes de a partida existir). Mesma
    contagem da liquidação, sem partida atual para excluir."""
    first_user, second_user = _as_text(first_user), _as_text(second_user)
    if not first_user or not second_user or first_user == second_user:
        return 1.0
    return pair_rating_factor(_pair_settlements_last_day(
        conn, '', first_user, second_user))
