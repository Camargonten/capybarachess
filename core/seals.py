"""Selos/titulos de bot oficial: fonte unica de vitoria limpa.

Beta 349 (pedido do Gabriel): 3 vitorias limpas contra o mesmo bot
oficial liberam o titulo, mesmo no mesmo dia -- o teto de 2/dia da
Beta 289 saiu. O que continua valendo, sem afrouxar nada:

- partida contra bot oficial com selo (aba Bots ou catalogo Bermuda
  classico 31-41, que e o mesmo bot oficial; Capivara Carinhosa/Rei da Lagoa, slider
  personalizado, Stockfish generico e bonus 701+ seguem sem selo);
- vencedor gravado e o jogador, status encerrado conhecido sem
  'aborted' (empate nunca conta);
- sem dica/voltar lance (assisted) e sem restaurada (restored),
  inclusive as variantes textuais legadas;
- bot_number coerente (0 legado, o oficial ou o classico Bermuda);
- historico que replaya legalmente ate o FEN gravado, com pelo
  menos 10 meios-lances (mate real curto e a excecao conferida);
- convidado e Bot: nunca ganham selo;
- vitoria anterior ao ultimo reinicio da conta nao conta (o reset
  apaga o titulo; sem isto o backfill/progresso o ressuscitava).

Liquidacao (blueprints/game.py), progresso (blueprints/user.py) e
backfill de boot (core/db.py) chamam clean_seal_wins /
award_bot_seal_if_earned daqui: progresso exibido e concessao nunca
divergem (antes eram duas contagens e a tela mostrava 2/3 com 3
limpas no mesmo dia e 3/3 sem selo nos casos frouxos).
"""
import json
import logging
import re

import chess

from core.constants import (
    BOT_NUMBER_BY_SEAL, BOT_SEALS, CLASSIC_MODES, CLASSIC_NUMBER_BY_SEAL,
    CLASSIC_SEAL_BY_NUMBER, SEAL_WINS_REQUIRED,
)
from core.sanitize import as_text as _as_text, safe_int as _safe_int

logger = logging.getLogger('capybara_seals')

# Status encerrados conhecidos que podem contar vitoria de selo
# (whitelist fail-closed, sem 'aborted': status desconhecido nao conta).
SEAL_FINISHED_STATUSES = (
    'checkmate', 'dead_position', 'draw', 'draw_agreed', 'fifty_moves',
    'finished', 'fivefold_repetition', 'insufficient_material',
    'resigned', 'stalemate', 'seventy_five_moves', 'threefold_repetition',
    'timeout',
)
# Piso de partida real (mesmo das missoes/moedas): vitoria curta
# repetida nao farma selo; mate real curto e a excecao abaixo.
SEAL_REAL_GAME_MIN_PLIES = 10
_FEN_COMPARE_FIELDS = 4
_UCI_RE = re.compile(r'[a-h][1-8][a-h][1-8][qrbn]?')
_HISTORY_MAX_ITEMS = 10000


def seal_for_game_fields(bot_seal, classic_bot_number, classic_mode) -> str:
    """Selo da partida gravada: o bot_seal oficial, ou o derivado do
    catalogo Bermuda classico (31-41) em partida antiga que nasceu
    com bot_seal='' (antes da Beta 349 o Bermuda nao contava titulo).
    Selo fora do catalogo (MD/RF/lixo) nao deriva nada."""
    seal = _as_text(bot_seal)
    if seal in BOT_SEALS:
        return seal
    if seal:
        return ''
    if _as_text(classic_mode) not in CLASSIC_MODES:
        return ''
    return CLASSIC_SEAL_BY_NUMBER.get(_safe_int(classic_bot_number, 0), '')


def _history_ucis(history):
    """UCIs do historico gravado, com o mesmo saneamento do
    _normalize_history de blueprints/game.py (item nao-dict some,
    uci nao-texto vira '', uci cortado em 5)."""
    raw = history
    if isinstance(raw, (bytes, bytearray, memoryview)):
        raw = bytes(raw).decode('utf-8', 'replace')
    if isinstance(raw, str):
        try:
            raw = json.loads(raw or '[]')
        except (TypeError, ValueError):
            return []
    if not isinstance(raw, list):
        return []
    ucis = []
    for item in raw[:_HISTORY_MAX_ITEMS]:
        if not isinstance(item, dict):
            continue
        uci = item.get('uci')
        ucis.append(uci[:5] if isinstance(uci, str) else '')
    return ucis


def _valid_uci(uci) -> bool:
    return isinstance(uci, str) and len(uci) in (4, 5) and \
        _UCI_RE.fullmatch(uci.lower()) is not None


def history_replays_to_fen(history, fen) -> bool:
    """Historico legal que chega no FEN gravado (Beta 135): UCI
    ilegal, lance a mais/menos ou FEN de outra posicao nao conta.
    Compara tabuleiro, vez, roque e en-passant; contadores tolerados."""
    fen_text = _as_text(fen)
    if not fen_text or len(fen_text) > 120 or \
            re.fullmatch(r'[A-Za-z0-9/ -]+', fen_text) is None or \
            len(fen_text.split(' ')) != 6:
        return False
    try:
        recorded = chess.Board(fen_text)
        if not recorded.is_valid():
            return False
    except (ValueError, TypeError, AssertionError):
        return False
    board = chess.Board()
    for uci in _history_ucis(history):
        if not _valid_uci(uci):
            return False
        move = chess.Move.from_uci(uci.lower())
        if not board.is_legal(move):
            return False
        board.push(move)
    return board.fen().split(' ')[:_FEN_COMPARE_FIELDS] == \
        recorded.fen().split(' ')[:_FEN_COMPARE_FIELDS]


def _reset_cutoff(conn, username) -> str:
    """Instante do ultimo reinicio da conta ('' se nunca reiniciou
    depois da Beta 349). Vitoria gravada ate ele nao conta mais."""
    try:
        row = conn.execute(
            "SELECT value FROM server_state WHERE key = ?",
            (f"seal_reset:{username.casefold()}",)).fetchone()
    except Exception:
        # Schema minimo de teste sem server_state: sem marca, sem corte.
        # No app a tabela sempre existe (init_db); erro de verdade aqui
        # nao pode derrubar a liquidacao da partida.
        return ''
    return _as_text(row['value']) if row else ''


def _seal_win_counts(row, seal) -> bool:
    """Uma linha de games (ja pre-filtrada no SQL) e vitoria limpa?"""
    bot_number = _safe_int(row['bot_number'], 0)
    if bot_number not in (0, BOT_NUMBER_BY_SEAL[seal],
                          CLASSIC_NUMBER_BY_SEAL[seal]):
        return False
    if not history_replays_to_fen(row['history'], row['fen']):
        return False
    ucis = _history_ucis(row['history'])
    if sum(1 for uci in ucis if _valid_uci(uci)) >= SEAL_REAL_GAME_MIN_PLIES:
        return True
    # Excecao do mate real curto (ex.: mate do pastor): status
    # checkmate, FEN de fato em mate e vencedor coerente com a vez.
    if _as_text(row['status']) != 'checkmate':
        return False
    try:
        mate_board = chess.Board(_as_text(row['fen']))
    except (ValueError, TypeError, AssertionError):
        return False
    if not mate_board.is_checkmate():
        return False
    return _as_text(row['winner']) == (
        'white' if mate_board.turn == chess.BLACK else 'black')


def clean_seal_wins(conn, username, seal=None, limit_per_seal=None):
    """{selo: vitorias limpas} do jogador (todos os selos ou um so).

    Sem teto por dia: 3 limpas no mesmo dia contam 3. Com
    limit_per_seal, para de revalidar um selo ao atingir o limite
    (progresso/concessao so precisam saber se chegou a 3)."""
    username = _as_text(username)
    wanted = [seal] if seal else sorted(BOT_SEALS, key=lambda s: BOT_NUMBER_BY_SEAL[s])
    wins = {s: 0 for s in wanted if s in BOT_SEALS}
    if not username or username.startswith(('Convidado_', 'Bot:')) or not wins:
        return wins
    cutoff = _reset_cutoff(conn, username)
    status_ph = ', '.join('?' for _ in SEAL_FINISHED_STATUSES)
    seal_ph = ', '.join('?' for _ in wins)
    classic_numbers = sorted(CLASSIC_SEAL_BY_NUMBER)
    classic_ph = ', '.join('?' for _ in classic_numbers)
    mode_ph = ', '.join('?' for _ in CLASSIC_MODES)
    rows = conn.execute(
        f"""SELECT history, fen, bot_number, bot_seal, classic_bot_number,
                   classic_mode, status, winner, updated_at FROM games
            WHERE CAST(game_type AS TEXT) = 'bot'
              AND COALESCE(CAST(restored AS INTEGER), 0) = 0
              AND COALESCE(CAST(assisted AS INTEGER), 0) = 0
              AND lower(trim(COALESCE(CAST(restored AS TEXT), '')))
                  NOT IN ('true', 'yes', 'sim')
              AND lower(trim(COALESCE(CAST(assisted AS TEXT), '')))
                  NOT IN ('true', 'yes', 'sim')
              AND CAST(status AS TEXT) IN ({status_ph})
              AND ((CAST(white_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'white')
                OR (CAST(black_user AS TEXT) = ? AND CAST(winner AS TEXT) = 'black'))
              AND (CAST(bot_seal AS TEXT) IN ({seal_ph})
                OR (COALESCE(CAST(bot_seal AS TEXT), '') = ''
                    AND CAST(classic_bot_number AS INTEGER) IN ({classic_ph})
                    AND CAST(classic_mode AS TEXT) IN ({mode_ph})))""",
        SEAL_FINISHED_STATUSES + (username, username)
        + tuple(wins) + tuple(classic_numbers) + tuple(sorted(CLASSIC_MODES)),
    ).fetchall()
    for row in rows:
        row_seal = seal_for_game_fields(
            row['bot_seal'], row['classic_bot_number'], row['classic_mode'])
        if row_seal not in wins:
            continue
        if limit_per_seal and wins[row_seal] >= limit_per_seal:
            continue
        if cutoff and not (_as_text(row['updated_at']) > cutoff):
            continue
        if _seal_win_counts(row, row_seal):
            wins[row_seal] += 1
    return wins


def award_bot_seal_if_earned(conn, username, seal) -> bool:
    """Concede o selo se o jogador ja tem SEAL_WINS_REQUIRED vitorias
    limpas contra esse bot (qualquer dia). Idempotente: PK
    (username, seal) + INSERT OR IGNORE; pentacoin ST/SP uma vez so
    pela PK de pentacoin_grants. Selo novo nasce nao visto
    (seen_at NULL) p/ o badge vermelho acender."""
    seal = _as_text(seal)
    username = _as_text(username)
    if seal not in BOT_SEALS or not username or \
            username.startswith(('Convidado_', 'Bot:')):
        return False
    if conn.execute(
            "SELECT 1 FROM achievements WHERE CAST(username AS TEXT) = ? "
            "AND CAST(seal AS TEXT) = ? LIMIT 1",
            (username, seal)).fetchone():
        return False
    if clean_seal_wins(conn, username, seal,
                       limit_per_seal=SEAL_WINS_REQUIRED)[seal] < SEAL_WINS_REQUIRED:
        return False
    earned = conn.execute(
        "INSERT OR IGNORE INTO achievements (username, seal, seen_at) "
        "VALUES (?, ?, NULL)", (username, seal)).rowcount >= 1
    if earned and seal in ('ST', 'SP'):
        # Pentacoin raro uma vez (Fish +3, Camargo +2); MD/RF nunca.
        from core.pentacoin import grant_pentacoins
        grant_pentacoins(conn, username,
                         'seal_stockfish' if seal == 'ST' else 'seal_super_gm')
    return earned


def backfill_earned_seals(conn) -> int:
    """Reparo de boot (Beta 349): quem ja venceu 3x limpo e ficou sem
    titulo (teto de 2/dia ou Bermuda sem bot_seal) recebe agora.

    Pre-filtro barato por (vencedor, selo) sem conceder direto: cada
    candidato sem linha em achievements passa pela mesma concessao
    da liquidacao (revalida replay/plies/assisted/restored/bot_number
    e o corte do reinicio). Conta excluida/anonimizada nao entra
    (exige linha em users); convidado/Bot: fora. Idempotente pelas
    PKs de achievements e pentacoin_grants mesmo rodando 2x ou com
    dois workers. Devolve quantos selos novos foram concedidos."""
    status_ph = ', '.join('?' for _ in SEAL_FINISHED_STATUSES)
    seal_ph = ', '.join('?' for _ in BOT_SEALS)
    classic_ph = ', '.join('?' for _ in CLASSIC_SEAL_BY_NUMBER)
    mode_ph = ', '.join('?' for _ in CLASSIC_MODES)
    # Selo efetivo da linha: bot_seal oficial ou, vazio, o classico
    # Bermuda 31-41 mapeado (CASE montado so das constantes).
    classic_case = ' '.join(
        f"WHEN {number} THEN '{s}'"
        for number, s in sorted(CLASSIC_SEAL_BY_NUMBER.items()))
    rows = conn.execute(
        f"""SELECT victor, seal FROM (
                SELECT CASE WHEN CAST(winner AS TEXT) = 'white'
                            THEN CAST(white_user AS TEXT)
                            ELSE CAST(black_user AS TEXT) END AS victor,
                       CASE WHEN CAST(bot_seal AS TEXT) IN ({seal_ph})
                            THEN CAST(bot_seal AS TEXT)
                            ELSE CASE CAST(classic_bot_number AS INTEGER)
                                 {classic_case} END END AS seal
                FROM games
                WHERE CAST(game_type AS TEXT) = 'bot'
                  AND COALESCE(CAST(restored AS INTEGER), 0) = 0
                  AND COALESCE(CAST(assisted AS INTEGER), 0) = 0
                  AND CAST(status AS TEXT) IN ({status_ph})
                  AND CAST(winner AS TEXT) IN ('white', 'black')
                  AND (CAST(bot_seal AS TEXT) IN ({seal_ph})
                    OR (COALESCE(CAST(bot_seal AS TEXT), '') = ''
                        AND CAST(classic_bot_number AS INTEGER) IN ({classic_ph})
                        AND CAST(classic_mode AS TEXT) IN ({mode_ph})))
            ) AS candidates
            WHERE seal IS NOT NULL
              AND victor NOT LIKE 'Convidado\\_%' ESCAPE '\\'
              AND victor NOT LIKE 'Bot:%'
              AND EXISTS (SELECT 1 FROM users
                          WHERE CAST(users.username AS TEXT) = candidates.victor)
              AND NOT EXISTS (SELECT 1 FROM achievements
                              WHERE CAST(achievements.username AS TEXT) = candidates.victor
                                AND CAST(achievements.seal AS TEXT) = candidates.seal)
            GROUP BY victor, seal
            HAVING COUNT(*) >= ?""",
        tuple(sorted(BOT_SEALS, key=lambda s: BOT_NUMBER_BY_SEAL[s]))
        + SEAL_FINISHED_STATUSES
        + tuple(sorted(BOT_SEALS, key=lambda s: BOT_NUMBER_BY_SEAL[s]))
        + tuple(sorted(CLASSIC_SEAL_BY_NUMBER))
        + tuple(sorted(CLASSIC_MODES))
        + (SEAL_WINS_REQUIRED,),
    ).fetchall()
    granted = 0
    for row in rows:
        if award_bot_seal_if_earned(conn, row['victor'], row['seal']):
            granted += 1
    return granted
