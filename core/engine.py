"""Stockfish: pool de motores, força dos bots e regras FIDE de fim de
partida (mate/afogamento/material/repetição/50 lances/timeout).

Motor ocupado responde EngineBusyError (503 tratável) em vez de lance
aleatório; quem chama decide esperar/resgatar depois.
"""
import asyncio
import hashlib
import logging
import math
import os
import random
import time
from contextlib import contextmanager
from subprocess import TimeoutExpired
from queue import Empty, Queue
from threading import BoundedSemaphore, Lock
import chess
import chess.engine
from core.config import ENGINE_WARMUP, STOCKFISH_CANDIDATES  # Beta 141 (500#355)
from core.metrics import record_counter  # Beta 226 (500#220): contadores por área

logger = logging.getLogger("capybara_engine")

# Cada Stockfish aberto ocupa dezenas de MB (rede neural + tabela hash). No Render grátis (512 MB) quatro ao mesmo
# tempo estouram a memória, então o padrão são 2 em paralelo; as demais requisições esperam a vez.
# Em servidor maior, aumente com a variável de ambiente ENGINE_SLOTS (1 a 4).
def _engine_slots_from_env():
    # Beta 77: ENGINE_SLOTS inválido no ambiente não derruba o boot.
    try:
        return max(1, min(4, int(os.environ.get('ENGINE_SLOTS', '2') or 2)))
    except (TypeError, ValueError):
        return 2


ENGINE_SLOTS = _engine_slots_from_env()

# Beta 219 (300#100, parcial): timeout padrão de 10 s do motor — o
# mesmo literal repetido no aquecimento do pool e na criação avulsa
# (padrão das funções e saneamento dos dois caminhos). A fórmula de
# Elo (10.0 ** diff) é outra coisa e segue literal de propósito.
ENGINE_DEFAULT_TIMEOUT_SECONDS = 10.0
# Beta 220 (300#100 parcial): espera padrao de 2 s por vaga no
# pool do motor nomeada, mesmo valor; o ramo rapido de 0,25 s
# do lance do bot segue literal de proposito.
ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS = 2.0
# Beta 221 (300#100 parcial): espera rapida de 0,25 s por vaga
# no pool do motor quando o relogio do bot esta baixo (ramo
# rapido do lance do bot) nomeada, mesmo valor.
ENGINE_WAIT_TIMEOUT_FAST_SECONDS = 0.25
# Beta 222 (300#100 parcial): timeouts da busca do lance do bot
# nomeados — 0,5 s com o relógio baixo (ramo rápido) e 4,5 s no
# ramo normal — mesmos valores de antes.
ENGINE_BOT_TIMEOUT_FAST_SECONDS = 0.5
ENGINE_BOT_TIMEOUT_SLOW_SECONDS = 4.5


def engine_version_fingerprint() -> str:
    """Beta 137 (500#364): identidade do Stockfish configurado.

    O cache de análise grava esta impressão e só reaproveita se ela
    continuar igual: trocar o binário (outra versão do Stockfish)
    muda caminho/tamanho/mtime e invalida o cache, em vez de servir
    avaliação de motor antigo como se fosse do atual. Não abre o
    motor (stat é barato e a conferência roda a cada leitura de
    cache); sem binário, devolve marcador estável próprio, que
    também diverge de qualquer cache gravado com motor presente.
    """
    parts = []
    for candidate in STOCKFISH_CANDIDATES:
        try:
            stat = os.stat(candidate)
            parts.append(f"{candidate}:{stat.st_size}:{stat.st_mtime_ns}")
        except OSError:
            parts.append(f"{candidate}:ausente")
    if not parts:
        return "sem-stockfish"
    digest = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
    return f"stockfish-{digest[:16]}"


_engine_slots = BoundedSemaphore(value=ENGINE_SLOTS)
_engine_pool = Queue(maxsize=ENGINE_SLOTS)
_engine_pool_lock = Lock()
_engine_pool_created = 0

# Beta 224 (500#354): metricas do pool em memoria do processo —
# espera (slots adquiridos), busy (EngineBusyError), motores
# criados/descartados/devolvidos e falhas de encerramento. Servem
# ao log do servidor e aos testes; o /health publico segue minimo
# de proposito (Beta 138), sem expor estado interno. Contadores
# simples: o incremento e atomico o bastante sob o GIL para
# metrica operacional (nunca decide fluxo).
_engine_metrics = {
    'slots_acquired': 0,
    'busy_timeouts': 0,
    'engines_created': 0,
    'engines_discarded': 0,
    'engines_returned': 0,
    'shutdown_failures': 0,
}


def engine_pool_metrics() -> dict:
    """Beta 224 (500#354): copia das metricas do pool do motor.

    Devolve dict novo a cada chamada: quem le nao pode alterar os
    contadores internos nem ver uma leitura pela metade.
    """
    return dict(_engine_metrics)


class EngineBusyError(RuntimeError):
    """Beta 72: nenhum slot do motor ficou livre a tempo.

    Subclasse de RuntimeError para os chamadores antigos que já tratam
    RuntimeError como "motor indisponível" (ex.: /game/restore) seguirem
    funcionando. É diferente de falha real do Stockfish: quem chama pode
    responder 503 e tentar de novo, em vez de aceitar um lance aleatório
    como se fosse o lance pensado do bot.
    """


def reset_engine_options(engine, threads=1, hash_mb=8) -> None:
    """Beta 136 (500#356/#361): devolve o motor reusado ao estado
    neutro — UCI_LimitStrength desligado E UCI_Elo de volta ao
    padrao (persistia do bot anterior) + Clear Hash (posicao da
    partida anterior nao contamina a busca seguinte). Opcao que o
    motor nao expoe e pulada (guardado por engine.options)."""
    options = {'Threads': threads, 'Hash': hash_mb, 'UCI_LimitStrength': False}
    supported = getattr(engine, 'options', None) or {}
    # Beta 290: Skill Level tambem volta ao maximo -- um bot fraco
    # futuro (ou analise) que o baixe nao pode contaminar o proximo
    # bot forte reusando o mesmo motor do pool.
    if 'Skill Level' in supported:
        try:
            options['Skill Level'] = int(supported['Skill Level'].max)
        except Exception:
            pass
    if 'UCI_Elo' in supported:
        try:
            options['UCI_Elo'] = int(supported['UCI_Elo'].default)
        except Exception:
            pass
    engine.configure(options)
    if 'Clear Hash' in supported:
        try:
            engine.configure({'Clear Hash': None})
        except Exception:
            pass  # limpar hash e otimizacao, nao pode derrubar o pool


def _limit_engine_memory(engine) -> None:
    """Uma thread e 8 MB de hash por motor: força de sobra para os bots e bem menos memória.

    Beta 111 (#183): falha aqui NÃO é engolida — motor que não aceita
    configure está morto ou travado; entregar assim mesmo mantinha um
    motor doente como "healthy" no pool (e sem limite de memória).
    Quem chama trata como falha de criação e tenta o próximo binário.
    """
    engine.configure({'Threads': 1, 'Hash': 8})

def _open_simple_engine(command: str, timeout: float) -> chess.engine.SimpleEngine:
    """Abre o motor UCI com timeout e limpeza forcada do processo.

    Beta 289 (300#182): o porque da copia dos internos do python-chess
    -- SimpleEngine.popen nao aceita timeout de inicializacao nem
    garante matar o subprocesso quando o handshake UCI trava/falha;
    num servidor com pool de motores, cada abertura travada vazaria um
    Stockfish zumbi segurando memoria. Esta versao espelha o
    popen/run_in_background da biblioteca (mesma ordem de criacao) e
    acrescenta so duas coisas: wait_for no initialize e a escada
    terminate -> kill no caminho de erro. Se o python-chess ganhar
    timeout/limpeza no popen, esta funcao deve sumir e voltar ao
    caminho da biblioteca.
    """
    async def initialize(future):
        transport = None
        protocol = None
        engine = None
        try:
            transport, protocol = await chess.engine.UciProtocol.popen(command)
            engine = chess.engine.SimpleEngine(transport, protocol, timeout=timeout)
            await asyncio.wait_for(protocol.initialize(), timeout)
        except BaseException:
            if engine:
                engine.close()
            elif transport:
                transport.close()
            if transport and protocol:
                process = transport.get_extra_info('subprocess')
                if process and process.returncode is None:
                    completed, _ = await asyncio.wait({protocol.returncode}, timeout=1.0)
                    if not completed:
                        process.terminate()
                        completed, _ = await asyncio.wait({protocol.returncode}, timeout=1.0)
                    if not completed:
                        process.kill()
                        await asyncio.wait({protocol.returncode}, timeout=1.0)
            raise

        future.set_result(engine)
        try:
            returncode = await protocol.returncode
            engine.returncode.set_result(returncode)
        finally:
            engine.close()
        await engine.shutdown_event.wait()

    return chess.engine.run_in_background(
        initialize,
        name=f"SimpleEngine (command={command!r})",
    )

BOT_STRENGTH_TIERS = (
    (500, 100),
    (650, 150),
    (800, 250),
    (950, 400),
    (1100, 550),
    (1250, 750),
    (1400, 1100),
    (1550, 1300),
    (1700, 1500),
    (1850, 1700),
    (2000, 1900),
    (2150, 2100),
    (2300, 2300),
    (2500, 2500),
    (2750, 2800),
    (3000, 3000),
)

def get_bot_strength_profile(bot_rating: int) -> dict[str, int | float]:
    # Beta 72: bot_rating NULL/corrompido no banco não pode derrubar a
    # consulta com TypeError; cai para o piso do perfil.
    try:
        rating = max(500, min(3000, int(bot_rating)))
    except (TypeError, ValueError, OverflowError):  # Beta 84: inf também cai no piso
        rating = 500
    tier_index = min(
        range(len(BOT_STRENGTH_TIERS)),
        key=lambda index: abs(BOT_STRENGTH_TIERS[index][0] - rating)
    )
    # Beta 111 (#185): skill_level/random_move_chance eram modelo de
    # força morto (ninguém lia; a força real é UCI_Elo/blunder_chance).
    tier_rating, think_time_ms = BOT_STRENGTH_TIERS[tier_index]
    # Beta 138 (500#358): think_time interpolado entre tiers — rating
    # 575 e 724 pensavam o mesmo tempo do tier 650 (degrau seco).
    # Nivel/rating exibidos seguem o tier mais proximo.
    if rating <= BOT_STRENGTH_TIERS[0][0]:
        think_time_ms = BOT_STRENGTH_TIERS[0][1]
    elif rating >= BOT_STRENGTH_TIERS[-1][0]:
        think_time_ms = BOT_STRENGTH_TIERS[-1][1]
    else:
        for (r1, t1), (r2, t2) in zip(BOT_STRENGTH_TIERS,
                                      BOT_STRENGTH_TIERS[1:]):
            if r1 <= rating <= r2:
                think_time_ms = int(round(
                    t1 + (t2 - t1) * (rating - r1) / (r2 - r1)))
                break
    return {
        "level": tier_index + 1,
        "rating": tier_rating,
        "think_time_ms": think_time_ms,
    }

def _shutdown_simple_engine(engine: chess.engine.SimpleEngine) -> None:
    # Wait for UCI quit, then escalate to terminate/kill and reap a stuck child.
    process = engine.protocol.transport.get_extra_info('subprocess')
    try:
        engine.quit()
    except Exception as error:
        logger.warning("Stockfish graceful shutdown failed: %s", error)
        engine.close()

    if process is None or process.poll() is not None:
        return
    try:
        process.wait(timeout=1.0)
    except TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=1.0)
        except TimeoutExpired:
            process.kill()
            process.wait(timeout=1.0)

def _create_pooled_engine(timeout: float):
    startup_errors = []
    for candidate in STOCKFISH_CANDIDATES:
        try:
            engine = _open_simple_engine(candidate, timeout)
            try:
                _limit_engine_memory(engine)
            except Exception:
                # Beta 111 (#183): não vaza o processo do motor doente.
                try:
                    _shutdown_simple_engine(engine)
                except Exception:
                    pass
                raise
            # Beta 224 (500#354): motor novo criado com sucesso.
            _engine_metrics['engines_created'] += 1
            return engine
        except Exception as error:
            startup_errors.append((candidate, error))
            logger.exception("Falha ao iniciar Stockfish em %s", candidate)
    details = '; '.join(f'{path}: {error!r}' for path, error in startup_errors)
    raise RuntimeError(f"Não foi possível iniciar Stockfish: {details}") from (startup_errors[-1][1] if startup_errors else None)


def warm_engine_pool(timeout: float = ENGINE_DEFAULT_TIMEOUT_SECONDS) -> bool:
    """Beta 141 (500#355): aquece 1 motor de forma sincrona no boot.

    So producao (flag ENGINE_WARMUP; teste/dev nao aquecem). A reserva
    do slot e sob o mesmo lock do caminho preguicoso, entao warmup e
    primeiro uso concorrente nao criam motor alem do teto. Falha so
    loga e devolve False: boot nunca cai por causa do aquecimento e o
    primeiro lance tenta abrir de novo pelo caminho normal.
    """
    global _engine_pool_created
    if not ENGINE_WARMUP:
        return False
    with _engine_pool_lock:
        if _engine_pool_created >= 1:
            return False  # ja ha motor (aquecido ou em uso)
        _engine_pool_created += 1
    engine = None
    try:
        engine = _create_pooled_engine(_sane_seconds(timeout, ENGINE_DEFAULT_TIMEOUT_SECONDS) or ENGINE_DEFAULT_TIMEOUT_SECONDS)
        engine.timeout = _sane_seconds(timeout, ENGINE_DEFAULT_TIMEOUT_SECONDS) or ENGINE_DEFAULT_TIMEOUT_SECONDS
        reset_engine_options(engine)
        _engine_pool.put_nowait(engine)
    except Exception:
        logger.warning("Aquecimento do Stockfish falhou; primeiro uso tenta de novo.", exc_info=True)
        if engine is not None:
            try:
                _shutdown_simple_engine(engine)
            except Exception:
                logger.warning("Falha ao encerrar motor do aquecimento.", exc_info=True)
        with _engine_pool_lock:
            _engine_pool_created -= 1
        return False
    return True


def _sane_seconds(value, fallback: float) -> float:
    # Beta 128 (500#353): wait_timeout/timeout texto/None/NaN/infinito
    # levantava TypeError/ValueError cru (500) ou esperava sem teto.
    if isinstance(value, bool):
        return fallback
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return fallback
    if not math.isfinite(number):
        return fallback
    return max(0.0, min(120.0, number))


@contextmanager
def stockfish_engine(timeout: float = ENGINE_DEFAULT_TIMEOUT_SECONDS, wait_timeout: float = ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS):
    """Pool reutilizável: não abre/fecha Stockfish a cada lance."""
    global _engine_pool_created
    timeout = _sane_seconds(timeout, ENGINE_DEFAULT_TIMEOUT_SECONDS) or ENGINE_DEFAULT_TIMEOUT_SECONDS
    wait_timeout = _sane_seconds(wait_timeout, ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS)
    if not _engine_slots.acquire(timeout=wait_timeout):
        # Beta 72: slot ocupado é indisponibilidade temporária, não falha
        # do motor — sinaliza com exceção própria (ver EngineBusyError).
        # Beta 224 (500#354): busy conta e loga com o retrato do pool.
        _engine_metrics['busy_timeouts'] += 1
        record_counter('engine_busy')  # Beta 226 (500#220)
        logger.warning(
            "Motor ocupado (busy=%s adquiridos=%s criados=%s).",
            _engine_metrics['busy_timeouts'],
            _engine_metrics['slots_acquired'],
            _engine_metrics['engines_created'],
        )
        raise EngineBusyError("Motor ocupado; tente novamente em instantes.")
    # Beta 224 (500#354): cada checkout e uma sessao de busca no pool.
    _engine_metrics['slots_acquired'] += 1
    engine = None
    healthy = False
    try:
        try:
            engine = _engine_pool.get_nowait()
        except Empty:
            with _engine_pool_lock:
                should_create = _engine_pool_created < ENGINE_SLOTS
                if should_create:
                    _engine_pool_created += 1
            if should_create:
                try:
                    engine = _create_pooled_engine(timeout)
                except Exception:
                    with _engine_pool_lock:
                        _engine_pool_created -= 1
                    raise
            else:
                try:
                    engine = _engine_pool.get(timeout=wait_timeout)
                except Empty:
                    # Beta 72: pool sem motor livre no prazo = ocupado.
                    # Beta 224 (500#354): conta busy tambem neste ramo.
                    _engine_metrics['busy_timeouts'] += 1
                    record_counter('engine_busy')  # Beta 226 (500#220)
                    raise EngineBusyError("Motor ocupado; tente novamente em instantes.")
        # Beta 111 (#184/#186): o timeout pedido vale também no motor
        # reutilizado (antes só o da criação contava) e motor que falha
        # ao reconfigurar NÃO é entregue — podia estar morto ou com
        # UCI_LimitStrength preso do uso anterior. Descarta, cria um
        # novo uma vez; se o novo também falhar, a exceção sobe.
        try:
            engine.timeout = timeout
            reset_engine_options(engine)  # Beta 136 (500#356/#361)
        except Exception:
            logger.warning("Stockfish reutilizado não reconfigurou; descartando e criando novo.", exc_info=True)
            # Beta 224 (500#354): motor descartado por nao reconfigurar.
            _engine_metrics['engines_discarded'] += 1
            try:
                _shutdown_simple_engine(engine)
            except Exception:
                _engine_metrics['shutdown_failures'] += 1
                logger.warning("Falha ao encerrar motor descartado do pool.", exc_info=True)
            with _engine_pool_lock:
                _engine_pool_created -= 1
            engine = None
            with _engine_pool_lock:
                _engine_pool_created += 1
            try:
                engine = _create_pooled_engine(timeout)
                engine.timeout = timeout
                reset_engine_options(engine)  # Beta 136 (500#356/#361)
            except Exception:
                with _engine_pool_lock:
                    _engine_pool_created -= 1
                if engine is not None:
                    try:
                        _shutdown_simple_engine(engine)
                    except Exception:
                        pass
                    engine = None
                raise
        yield engine
        healthy = True
    finally:
        # Beta 87 (D1): shutdown com exceção NUNCA escapa daqui — antes,
        # a exceção do encerramento saía antes do decremento/release e
        # vazava 1 slot por falha (2 falhas = pool morto até reiniciar).
        if engine is not None:
            pooled = False
            if healthy:
                try:
                    _engine_pool.put_nowait(engine)
                    pooled = True
                    # Beta 224 (500#354): motor devolvido ao pool.
                    _engine_metrics['engines_returned'] += 1
                except Exception:
                    pooled = False
            if not pooled:
                # Beta 224 (500#354): motor nao devolvido = descartado.
                _engine_metrics['engines_discarded'] += 1
                try:
                    _shutdown_simple_engine(engine)
                except Exception:
                    _engine_metrics['shutdown_failures'] += 1
                    logger.warning("Falha ao encerrar motor do pool; slot liberado mesmo assim.", exc_info=True)
                with _engine_pool_lock:
                    _engine_pool_created -= 1
        _engine_slots.release()


def elo_expected(rating_a: float, rating_b: float) -> float:
    # Beta 85: defesa em profundidade — texto/inteiro gigante cru (chamador
    # que não saneou, ex.: simulação de bots) não derruba com TypeError/
    # OverflowError; sem leitura confiável, os dois lados são iguais.
    try:
        if isinstance(rating_a, bool) or isinstance(rating_b, bool):
            raise TypeError('bool nao e rating')  # Beta 96
        # Beta 111 (#189): clamp ±400 — além disso a expectativa já
        # satura (>91%) e rating corrompido gigante não vira 0/1 exato
        # nem estoura o expoente; a fórmula clássica segue dentro.
        diff = max(-400.0, min(400.0, float(rating_b) - float(rating_a)))
    except (TypeError, ValueError, OverflowError):
        diff = 0.0
    return 1.0 / (1.0 + 10.0 ** (diff / 400.0))

# Beta 86: apply_fide_rating_update removido — código morto sem
# chamadores (a liquidação real vive em core/rating.py desde a Beta 52).

def check_fide_end_conditions(board: chess.Board):
    """
    Retorna (is_over, status, winner, reason) segundo as regras FIDE oficiais:
    - Xeque-mate
    - Afogamento (Stalemate)
    - Insuficiência de material
    - 75 lances sem captura/peão (compulsório FIDE)
    - 5 repetições de posição (compulsório FIDE)
    Tripla repetição e 50 lances NÃO encerram aqui: são reivindicáveis
    pelo jogador da vez (ver claimable_draw_reason), nunca automáticos
    antes de a posição/contador realmente atingir o limite.
    """
    if board.is_checkmate():
        winner = 'black' if board.turn == chess.WHITE else 'white'
        return True, 'checkmate', winner, 'Vitória por Xeque-mate!'

    if board.is_stalemate():
        return True, 'stalemate', 'draw', 'Empate por Afogamento (Stalemate)!'

    if board.is_insufficient_material():
        return True, 'insufficient_material', 'draw', 'Empate por Material Insuficiente!'

    # Posição morta segura: rei+bispo x rei+bispo com bispos da mesma cor.
    pieces = board.piece_map()
    if len(pieces) == 4:
        bishops = [(sq, pc) for sq, pc in pieces.items() if pc.piece_type == chess.BISHOP]
        kings = [pc for pc in pieces.values() if pc.piece_type == chess.KING]
        if len(bishops) == 2 and len(kings) == 2 and bishops[0][1].color != bishops[1][1].color:
            colors = {(chess.square_file(sq) + chess.square_rank(sq)) % 2 for sq, _ in bishops}
            if len(colors) == 1:
                return True, 'dead_position', 'draw', 'Empate por posição morta!'

    if board.is_seventyfive_moves():
        return True, 'seventy_five_moves', 'draw', 'Empate compulsório FIDE (Regra dos 75 lances)!'

    if board.is_fivefold_repetition():
        return True, 'fivefold_repetition', 'draw', 'Empate compulsório FIDE (5 repetições de posição)!'

    return False, 'active', None, None

def claimable_draw_reason(board: chess.Board):
    """Empate reivindicável AGORA pelo jogador da vez, ou None.

    Usa a posição atual de verdade: is_repetition(3) só é verdadeiro quando
    a posição atual já ocorreu três vezes (mesmas peças, mesmo jogador da
    vez e mesmos direitos de roque/en passant). can_claim_* também seria
    verdadeiro quando um lance futuro poderia produzir a condição, o que
    encerrava a partida um meio-lance antes da hora.
    """
    # Beta 127 (500#346): posicao terminal nao e reivindicavel — mate ou
    # afogamento com halfmove >= 100 (linha legada/corrompida ainda
    # 'active') virava empate liquidado em vez de vitoria/empate real.
    if board.is_game_over():
        return None
    if board.is_repetition(3):
        return 'threefold_repetition', 'Empate reivindicado por tripla repetição de posição.'
    if board.halfmove_clock >= 100:
        return 'fifty_moves', 'Empate reivindicado pela regra dos 50 lances.'
    return None

def mate_possible(board: chess.Board, winner_color) -> bool:
    """Existe alguma sequência legal que termine em mate do lado vencedor?

    Critério da FIDE para timeout/desistência: não basta o material do
    vencedor isolado; peças do adversário podem bloquear casas de fuga e
    viabilizar mate até com um único bispo/cavalo.
    """
    winner_pieces = [piece for piece in board.piece_map().values()
                     if piece.color == winner_color and piece.piece_type != chess.KING]
    if not winner_pieces:
        return False
    if any(piece.piece_type in (chess.PAWN, chess.ROOK, chess.QUEEN) for piece in winner_pieces):
        return True
    minors = [piece for piece in winner_pieces if piece.piece_type in (chess.BISHOP, chess.KNIGHT)]
    if len(minors) >= 2:
        # Beta 95: K+BB da mesma cor contra rei pelado nunca dá mate
        # (timeout é empate FIDE); com peça adversária bloqueando, dá.
        bishops = [sq for sq, piece in board.piece_map().items()
                   if piece.color == winner_color and piece.piece_type == chess.BISHOP]
        only_same_color_bishops = len(bishops) == len(minors) and len({(chess.square_file(sq) + chess.square_rank(sq)) % 2 for sq in bishops}) == 1
        opponent_bare = not any(piece.color != winner_color and piece.piece_type != chess.KING
                                for piece in board.piece_map().values())
        return not (only_same_color_bishops and opponent_bare)
    opponent_has_piece = any(piece.color != winner_color and piece.piece_type != chess.KING
                             for piece in board.piece_map().values())
    return bool(minors) and opponent_has_piece

def check_timeout_fide(board: chess.Board, side_flagged: str):
    """
    Regra FIDE 6.9:
    Se o tempo de um jogador expira, o oponente vence, EXCETO se o oponente
    tiver material insuficiente para aplicar xeque-mate legal.
    Nesse caso, o resultado é EMPATE.
    """
    # Beta 128 (500#345): lado inválido/corrompido não inventa vencedor
    # (antes qualquer lixo virava "pretas caíram, brancas vencem").
    if side_flagged not in ('white', 'black') or not isinstance(board, chess.Board):
        return 'draw', 'Tempo esgotado! Empate automático (registro do relógio inconsistente).'
    opponent_color = chess.BLACK if side_flagged == 'white' else chess.WHITE
    if not mate_possible(board, opponent_color):
        return 'draw', 'Tempo esgotado! Empate FIDE automático (adversário sem material para dar mate).'
    else:
        winner = 'black' if side_flagged == 'white' else 'white'
        return winner, f'Tempo esgotado! Derrota por tempo das {"Brancas" if side_flagged == "white" else "Pretas"}.'

def categorize_time_control(time_initial: int, time_increment: int = 0) -> str:
    # Beta 87 (D2): texto/NULL/gigante (dado legado no SQLite) vira 0 em
    # vez de TypeError derrubar a liquidação inteira com 500 em loop.
    def _num(value) -> int:
        if isinstance(value, bool):
            return 0  # Beta 96: True nao e ritmo de 1s
        try:
            return max(0, int(float(value)))
        except (TypeError, ValueError, OverflowError):
            return 0
    total = _num(time_initial) + 40 * _num(time_increment)
    if total < 180:
        return 'bullet'
    elif total < 600:
        return 'blitz'
    elif total <= 1800:
        return 'rapid'
    return 'custom'

UCI_ELO_FLOOR = 1320

def blunder_chance(rating: int) -> float:
    """Beta 292: chance de erro grosseiro ponderado abaixo do piso UCI.

    A calibracao antiga somava blunder frequente com escolha quase
    sempre boa no depth 2; o benchmark mostrou bot fraco forte demais
    e descontinuidade perto de 1320. Agora o erro principal vem da
    amostragem por perda (temperatura) e esta cauda e menor."""
    points = ((300, 0.65), (500, 0.57), (700, 0.45), (900, 0.33), (1100, 0.20), (1320, 0.08))
    # Beta 96: rating texto/None/NaN nao derruba o bot.
    try:
        rating = float(rating)
    except (TypeError, ValueError, OverflowError):
        rating = 300.0
    if rating != rating:
        rating = 300.0
    rating = max(points[0][0], min(points[-1][0], rating))
    for (r1, p1), (r2, p2) in zip(points, points[1:]):
        if rating <= r2:
            return p1 + (p2 - p1) * (rating - r1) / (r2 - r1)
    return points[-1][1]

def _interpolate_points(points, rating):
    rating = max(points[0][0], min(points[-1][0], float(rating)))
    for (r1, v1), (r2, v2) in zip(points, points[1:]):
        if rating <= r2:
            return v1 + (v2 - v1) * (rating - r1) / (r2 - r1)
    return points[-1][1]


def bot_strength_parameters(bot_rating) -> dict:
    """Beta 292: mapeamento unico rating -> parametros do Stockfish.

    Monotonico por construcao: temperatura e blunder caem quando o
    rating sobe; UCI_Elo sobe ate 2999; 3000 e forca total (teto real,
    sem cap escondido). A faixa real do binario e aplicada em
    _configure_bot_strength, porque producao (Debian bookworm) traz
    Stockfish 15.1 com UCI_Elo maximo 2850 -- pedir 3000 levantava
    EngineError no python-chess e o Fish nunca calculava lance."""
    try:
        rating = int(float(bot_rating))
    except (TypeError, ValueError, OverflowError):
        rating = 500
    rating = max(100, min(3000, rating))
    if rating >= 3000:
        return {'rating': rating, 'mode': 'full', 'uci_elo': None,
                'temperature_cp': 0.0, 'blunder_chance': 0.0,
                'depth': None, 'multipv': 1}
    if rating >= UCI_ELO_FLOOR:
        return {'rating': rating, 'mode': 'uci_elo', 'uci_elo': rating,
                'temperature_cp': 0.0, 'blunder_chance': 0.0,
                'depth': None, 'multipv': 1}
    temperature = _interpolate_points(
        ((300, 900.0), (500, 620.0), (700, 480.0), (900, 360.0),
         (1100, 250.0), (1320, 130.0)), rating)
    return {'rating': rating, 'mode': 'weak', 'uci_elo': None,
            'temperature_cp': temperature,
            'blunder_chance': blunder_chance(rating),
            'depth': 3, 'multipv': 8}


def _configure_bot_strength(engine, rating: int) -> dict:
    """Beta 292: configura respeitando min/max reais do binario.

    - 3000: LimitStrength desligado + Skill maximo (forca total).
    - Acima do maximo do binario (ex. 2900 no SF 15.1, max 2850):
      forca total, nunca EngineError nem lance aleatorio.
    - Abaixo do minimo do binario (ex. 1320-1349 no SF 15.1, min
      1350): clamp para o minimo.
    - Sem opcao UCI_Elo: Skill Level proporcional como fallback."""
    params = bot_strength_parameters(rating)
    supported = getattr(engine, 'options', None) or {}
    skill_max = None
    if 'Skill Level' in supported:
        try:
            skill_max = int(supported['Skill Level'].max)
        except Exception:
            skill_max = None
    if params['mode'] == 'full':
        options = {'UCI_LimitStrength': False}
        if skill_max is not None:
            options['Skill Level'] = skill_max
        engine.configure(options)
        return params
    if 'UCI_Elo' not in supported:
        if skill_max is not None:
            # Fallback sem UCI_Elo: skill sobe monotonicamente.
            frac = max(0.0, min(1.0, (rating - UCI_ELO_FLOOR) / (3000 - UCI_ELO_FLOOR)))
            engine.configure({'UCI_LimitStrength': False,
                              'Skill Level': int(round(frac * skill_max))})
        else:
            engine.configure({'UCI_LimitStrength': False})
        return params
    option = supported['UCI_Elo']
    try:
        elo_min, elo_max = int(option.min), int(option.max)
    except Exception:
        elo_min, elo_max = UCI_ELO_FLOOR, 3190
    if rating > elo_max:
        options = {'UCI_LimitStrength': False}
        if skill_max is not None:
            options['Skill Level'] = skill_max
        engine.configure(options)
        params = dict(params, mode='full', uci_elo=None)
        return params
    elo = max(elo_min, min(elo_max, rating))
    # UCI_Elo antes de ligar LimitStrength (ordem dos setoption).
    engine.configure({'UCI_Elo': elo, 'UCI_LimitStrength': True})
    return dict(params, uci_elo=elo)


_BLUNDER_PIECE_CP = {chess.PAWN: 100, chess.KNIGHT: 320,
                     chess.BISHOP: 330, chess.ROOK: 500,
                     chess.QUEEN: 900, chess.KING: 0}


def _weighted_blunder_move(board: chess.Board, legal_moves) -> str:
    """Beta 138 (500#349): blunder ponderado pela perda imediata.

    O sorteio uniforme entregava mate em 1 e dama pendurada com a
    mesma chance de um lance so ruim — bot fraco parecia quebrado,
    nao humano. Peso cai com a perda material de 1 lance (melhor
    captura do adversario, desconto da captura propria e da defesa
    da casa) e desaba se o lance permite mate em 1 ou entrega mate
    (blunder nao e lance vencedor). Piso pequeno mantem o erro
    possivel: e ponderacao, nao proibicao.
    """
    mover = board.turn
    weights = []
    for move in legal_moves:
        captured = board.piece_at(move.to_square)
        gain = _BLUNDER_PIECE_CP[captured.piece_type] if captured else 0
        if move.promotion:
            gain += _BLUNDER_PIECE_CP[move.promotion] - 100
        board.push(move)
        try:
            if board.is_checkmate():
                loss = 10000  # blunder nao entrega mate a favor
            else:
                loss = 0
                # list(): push/pop durante a iteracao do gerador
                # de legais pularia lances (conferencia 5x).
                for reply in list(board.legal_moves):
                    board.push(reply)
                    mate = board.is_checkmate()
                    board.pop()
                    if mate:
                        loss = 5000
                        break
                    victim = board.piece_at(reply.to_square)
                    if victim is None or victim.color != mover:
                        continue
                    value = _BLUNDER_PIECE_CP[victim.piece_type]
                    # Casa defendida: captura custa a peca atacante.
                    if board.attackers(mover, reply.to_square):
                        attacker = board.piece_at(reply.from_square)
                        value -= _BLUNDER_PIECE_CP[attacker.piece_type] \
                            if attacker else 0
                    loss = max(loss, value)
        finally:
            board.pop()
        net_loss = max(0, loss - gain)
        weights.append(max(0.01, math.exp(-net_loss / 250.0)))
    return random.choices(legal_moves, weights=weights)[0].uci()


def _pick_bot_move(engine, board: chess.Board, bot_rating: int, profile: dict, think_time_ms: int) -> str:
    try:
        rating = max(100, min(3000, int(float(bot_rating))))
    except (TypeError, ValueError, OverflowError):
        rating = 500
    legal_moves = list(board.legal_moves)
    params = bot_strength_parameters(rating)
    if params['mode'] in ('uci_elo', 'full'):
        # Beta 292: clamp pela faixa real do binario / forca total no
        # teto (ver _configure_bot_strength). Sem isso o Fish 3000
        # quebrava no Stockfish 15.1 de producao (UCI_Elo max 2850).
        _configure_bot_strength(engine, rating)
        result = engine.play(board, chess.engine.Limit(time=think_time_ms / 1000), info=chess.engine.INFO_NONE)
        if result.move and board.is_legal(result.move):
            return result.move.uci()
        raise RuntimeError("Stockfish não retornou um lance legal para a posição.")

    if len(legal_moves) == 1:
        return legal_moves[0].uci()
    if random.random() < params['blunder_chance']:
        return _weighted_blunder_move(board, legal_moves)
    # Beta 292: amostragem por perda em centipeoes (softmax). O modelo
    # antigo escolhia entre 4 candidatos do depth 2 com peso fixo,
    # ignorando o tamanho do erro: bot de 1000 acertava como 1400+.
    # Agora candidato muito pior tem chance muito menor, e a
    # temperatura cai monotonicamente com o rating (erro humano).
    # Beta 346: bot fraco tambem respeita o teto de tempo do
    # relogio (analyse so por profundidade estourava o relogio
    # sem limite e o think devolvido era piso artificial).
    infos = engine.analyse(
        board,
        chess.engine.Limit(depth=params['depth'],
                           time=max(0.001, think_time_ms / 1000)),
        multipv=min(params['multipv'], len(legal_moves)))
    legal_set = set(legal_moves)
    scored = []
    for info in infos:
        pv = info.get('pv') or []
        if not pv or pv[0] not in legal_set or 'score' not in info:
            continue
        cp = info['score'].pov(board.turn).score(mate_score=10000)
        if cp is None:
            continue
        scored.append((pv[0], cp))
    if not scored:
        return random.choice(legal_moves).uci()
    best_cp = max(cp for _, cp in scored)
    temperature = max(1.0, params['temperature_cp'])
    weights = [math.exp(-max(0, best_cp - cp) / temperature) for _, cp in scored]
    return random.choices([move for move, _ in scored], weights=weights)[0].uci()

# O bot "pensa" pelo menos isso antes de jogar, exceto com o relógio quase no fim.
# Beta 130 (500#348/#359): relacao com ritmos curtos — com 20 s ou menos
# o bot joga ao toque; entre 20 s e 24 s o pensamento e limitado ao que
# sobra acima dos 20 s (com 21 s pensa 1 s, nao 4 s), para um bullet
# 15+0/30+0 nao perder o relogio so no sono artificial do bot. Sem
# relogio (remaining None) valem os 4 s cheios, como sempre.
BOT_MIN_THINK_SECONDS = 4.0
BOT_INSTANT_BELOW_SECONDS = 20.0


def get_bot_move_fide(board: chess.Board, bot_rating: int, remaining_time: float | None = None,
                      raise_on_busy: bool = False, min_think_seconds: float | None = None):
    """
    Calcula lances em processos UCI limitados por timeout e slots concorrentes.

    Beta 72: com ``raise_on_busy=True``, motor ocupado (sem slot) levanta
    EngineBusyError em vez de devolver um lance aleatório disfarçado de
    lance do bot — o chamador responde 503 e o lance é recalculado depois
    (resgate do /state). O padrão False preserva o comportamento antigo
    para chamadores fora de blueprints/game.py. Falha real do Stockfish
    (binário ausente/quebrado) em bot forte ou chamador estrito
    também levanta EngineBusyError (Beta 290: nunca lance aleatório
    disfarçado); só bot fraco casual sem raise_on_busy cai para
    lance legal aleatório.
    """
    if board.is_game_over():
        return None, 0

    profile = get_bot_strength_profile(bot_rating)
    # Beta 77: relógio/rating corrompidos não mudam a regra do bot.
    try:
        remaining = float(remaining_time) if remaining_time is not None else None
    except (TypeError, ValueError, OverflowError):
        remaining = None
    if remaining is not None and not math.isfinite(remaining):
        remaining = None
    # Regra do jogo: bot pensa 4 segundos; só joga ao toque com 20s ou menos no relógio.
    # Beta 130 (500#348): o teto efetivo nasce aqui para o think_time_ms
    # devolvido (que sai do relogio do bot) bater com o sono real.
    try:
        _min_think = BOT_MIN_THINK_SECONDS if min_think_seconds is None else float(min_think_seconds)
    except (TypeError, ValueError, OverflowError):
        _min_think = BOT_MIN_THINK_SECONDS
    if not math.isfinite(_min_think):
        _min_think = BOT_MIN_THINK_SECONDS
    _min_think = max(0.0, min(_min_think, BOT_MIN_THINK_SECONDS))
    if remaining is not None and remaining > BOT_INSTANT_BELOW_SECONDS:
        _min_think = min(_min_think, remaining - BOT_INSTANT_BELOW_SECONDS)
    fast = remaining is not None and remaining <= BOT_INSTANT_BELOW_SECONDS
    # Beta 290 (relato do Gabriel, Fish 3000 jogando como aleatorio):
    # dois tetos silenciosos derrubavam a forca anunciada.
    # (1) Modo rapido buscava 1 ms: com relogio <= 20 s qualquer bot,
    #     ate o Fish, virava lance quase cego. Agora ha piso de busca
    #     por faixa (250 ms elite / 120 ms forte / 30 ms fraco) e teto
    #     proporcional ao relogio restante -- 200 ms de Stockfish ja
    #     e taticamente decente e nao estoura relogio nem slot.
    # (2) Qualquer falha do Stockfish (timeout de protocolo, binario
    #     sem UCI_Elo, motor morto) caia em lance ALEATORIO uniforme
    #     disfarcado de lance pensado. Bot forte (>= UCI_Elo) ou
    #     chamador estrito nunca recebe aleatorio: levanta
    #     EngineBusyError e o chamador responde 503/resgate, como ja
    #     fazia com motor ocupado. Aleatorio so resta para bot fraco
    #     em treino casual sem raise_on_busy.
    try:
        _rating_int = int(float(bot_rating))
    except (TypeError, ValueError, OverflowError):
        _rating_int = 500
    _strong = _rating_int >= UCI_ELO_FLOOR
    _strict = bool(raise_on_busy) or _strong
    if remaining is not None and remaining <= 0:
        # Beta 346: relogio zerado nem busca (bandeira do bot e
        # <= 0, sem graca); quem chama liquida o timeout.
        return None, 0
    if fast:
        _floor_ms = 250 if _rating_int >= 2400 else 120 if _rating_int >= UCI_ELO_FLOOR else 30
        # Beta 346: teto duro pelo restante (margem de 50 ms) -- o
        # piso de busca nao vence mais o relogio (bot com 0,1 s
        # buscava 250 ms e jogava a 0:00 com a graca antiga).
        _cap_ms = max(1.0, remaining * 1000 - 50.0)
        engine_think_ms = int(min(_cap_ms,
                                  max(_floor_ms,
                                      min(profile['think_time_ms'],
                                          remaining * 1000 / 40))))
        think_time_ms = engine_think_ms
    else:
        # Beta 290: o sono artificial tambem respeita o relogio --
        # em bullet o bot queimava 4 s/lance e empurrava o proprio
        # relogio para o modo rapido. Teto: restante/25 (60 s -> 2,4 s;
        # 100 s+ nao muda os 4 s de sempre).
        if remaining is not None:
            _min_think = min(_min_think, max(0.3, remaining / 25.0))
        engine_think_ms = profile['think_time_ms']
        think_time_ms = max(1, int(round(_min_think * 1000)))
    started_at = time.monotonic()
    try:
        if not STOCKFISH_CANDIDATES:
            record_counter('engine_fallback')  # Beta 226 (500#220)
            if _strong:
                logger.error("Nenhum binario Stockfish executavel; bot forte nao joga aleatorio.")
                raise EngineBusyError("Stockfish indisponivel para o bot.")
            if raise_on_busy:
                # Beta 290: fraco estrito -- quem chama decide (selo/
                # Bermuda/rating recusam aleatorio; treino casual aceita
                # o fallback legal do chamador, ex. restore).
                raise RuntimeError("Stockfish indisponivel para o bot.")
            logger.error("Nenhum binário Stockfish executável encontrado; bot joga lance legal.")
            move = random.choice(list(board.legal_moves)).uci()
        else:
            # Beta 290: timeout de protocolo com margem sobre a busca
            # (era 4,5 s fixos para busca de 3 s do Fish; em CPU fraca
            # configure+busca+resposta estourava e caia no aleatorio).
            timeout_seconds = max(
                ENGINE_BOT_TIMEOUT_FAST_SECONDS if fast else ENGINE_BOT_TIMEOUT_SLOW_SECONDS,
                engine_think_ms / 1000 + (1.0 if fast else 4.0))
            # Beta 77: com relógio baixo, esperar 2 s por slot pode custar
            # a bandeira; a fila do motor também fica curta no modo rápido.
            wait_timeout = ENGINE_WAIT_TIMEOUT_FAST_SECONDS if fast else ENGINE_WAIT_TIMEOUT_DEFAULT_SECONDS
            with stockfish_engine(timeout=timeout_seconds, wait_timeout=wait_timeout) as engine:
                move = _pick_bot_move(engine, board, bot_rating, profile, engine_think_ms)
    except EngineBusyError:
        if _strict:
            # Beta 72: sem dormir os 4 s de "pensamento": a resposta 503
            # deve ser rápida e nenhum lance aleatório é inventado.
            raise
        # Beta 111 (#187): lance aleatório de emergência sempre com
        # rastro no log — antes era indistinguível de lance pensado.
        record_counter('engine_fallback')  # Beta 226 (500#220)
        logger.warning("Motor ocupado sem raise_on_busy; bot joga lance legal aleatório.")
        move = random.choice(list(board.legal_moves)).uci()
    except Exception as exc:
        record_counter('engine_fallback')  # Beta 226 (500#220)
        if _strong:
            logger.exception("Falha do Stockfish no bot forte; 503 em vez de lance aleatorio.")
            raise EngineBusyError("Stockfish falhou ao calcular o lance do bot.") from exc
        if raise_on_busy:
            logger.exception("Falha do Stockfish no bot fraco estrito; chamador decide.")
            raise RuntimeError("Stockfish falhou ao calcular o lance do bot.") from exc
        logger.exception("Falha do Stockfish ao calcular lance do bot; jogando lance legal aleatório.")
        move = random.choice(list(board.legal_moves)).uci()
    # Beta 77: a dica de treino pede min_think_seconds=0 e não dorme os
    # 4 s artificiais do lance do bot (a força de busca não muda).
    # Beta 130: usa o teto ja limitado pelo relogio (_min_think acima).
    min_think = _min_think
    if not fast and min_think > 0:
        time.sleep(max(0.0, min_think - (time.monotonic() - started_at)))
    return move, think_time_ms
