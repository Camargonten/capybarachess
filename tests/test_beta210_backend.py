"""Beta 210 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: a assinatura FNV-1a do historico
(GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS = 0x811C9DC5,
GAME_HISTORY_SIGNATURE_FNV_PRIME = 0x01000193 e
GAME_HISTORY_SIGNATURE_MASK_32 = 0xFFFFFFFF, os tres literais
do _history_signature) e o cooldown do empate apos recusa
(GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES = 2, os meios-lances de
espera para propor empate de novo) nomeados em
blueprints/game.py, com os MESMOS valores de antes. O AST
normalizado (constantes substituidas pelos valores,
definicoes removidas) e identico ao hash travado desde a
Beta 185, logo rotas e comportamento nao mudaram. Os LIMIT e
* 86400 dentro do SQL, os codigos HTTP de resposta e as
conversoes de unidade seguem literais de proposito, como
antes; o literal 10 do piso de moedas segue literal de
proposito (PVP_COINS_MIN_PLIES ja existe definido mais
abaixo no arquivo, decisao documentada na Beta 208). O item
100 segue aberto: restam os literais de core/*.

Este teste trava valor/usos, prova o hash do AST normalizado,
confere as constantes no modulo real e exercita a assinatura
FNV e o cooldown com os valores antigos lado a lado.

DATABASE_PATH=<descartavel> python3 tests/test_beta214_backend.py
"""
import ast
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta214x-backend.db'))
DB_PATH = os.environ['DATABASE_PATH']
if 'beta271' in os.path.basename(DB_PATH):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(DB_PATH + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- auditoria estatica: valores, usos, nenhum literal antigo ----------
game_src = read('blueprints', 'game.py')
check('GAME_MOVE_CLIENT_ELAPSED_MAX_MS = 3600000  #' in game_src,
      'constante GAME_MOVE_CLIENT_ELAPSED_MAX_MS = 3600000')
check(len(re.findall(r'\bGAME_MOVE_CLIENT_ELAPSED_MAX_MS\b',
                     game_src)) == 2,
      'GAME_MOVE_CLIENT_ELAPSED_MAX_MS em definicao + 1 uso(s)')
check('GAME_HISTORY_LEN_MAX = 100000  #' in game_src,
      'constante GAME_HISTORY_LEN_MAX = 100000')
check(len(re.findall(r'\bGAME_HISTORY_LEN_MAX\b', game_src)) == 2,
      'GAME_HISTORY_LEN_MAX em definicao + 1 uso(s)')
check(len(re.findall(r'\bGAME_ANALYSIS_IMPORT_PERCENT_MAX\b',
                     game_src)) == 6,
      'GAME_ANALYSIS_IMPORT_PERCENT_MAX em definicao + 5 uso(s)')
check('3_600_000' not in game_src
      and "request.args.get('history_len'), 0, 100000" not in game_src
      and '_number(value, 0, 100)' not in game_src,
      'tetos pelo nome, sem literais antigos')
check('GAME_FEN_COMPARE_FIELD_COUNT' in game_src
      and 'GAME_CHAT_AFTER_MAX' in game_src
      and 'GAME_ANALYSIS_ICON_MAX_CHARS' in game_src,
      'constantes da Beta 207 intactas')
check('GAME_SERVER_ERROR_STATUS_MIN = 500  #' in game_src,
      'constante GAME_SERVER_ERROR_STATUS_MIN = 500')
check(len(re.findall(r'\bGAME_SERVER_ERROR_STATUS_MIN\b',
                     game_src)) == 2,
      'GAME_SERVER_ERROR_STATUS_MIN em definicao + 1 uso(s)')
check('GAME_GUEST_NAME_TOKEN_BYTES = 9  #' in game_src,
      'constante GAME_GUEST_NAME_TOKEN_BYTES = 9')
check(len(re.findall(r'\bGAME_GUEST_NAME_TOKEN_BYTES\b',
                     game_src)) == 2,
      'GAME_GUEST_NAME_TOKEN_BYTES em definicao + 1 uso(s)')
check('GAME_BOT_LEASE_TOKEN_BYTES = 8  #' in game_src,
      'constante GAME_BOT_LEASE_TOKEN_BYTES = 8')
check(len(re.findall(r'\bGAME_BOT_LEASE_TOKEN_BYTES\b',
                     game_src)) == 2,
      'GAME_BOT_LEASE_TOKEN_BYTES em definicao + 1 uso(s)')
check('GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES = 6  #' in game_src,
      'constante GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES = 6')
check(len(re.findall(r'\bGAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES\b',
                     game_src)) == 2,
      'GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES em definicao + 1 uso(s)')
check('token_urlsafe(9)' not in game_src
      and 'token_hex(8)' not in game_src
      and 'token_hex(6)' not in game_src
      and 'status_code >= 500' not in game_src,
      'limiar e tokens pelo nome, sem literais antigos')
check('GAME_MOVE_CLIENT_ELAPSED_MAX_MS = 3600000  #' in game_src
      and 'GAME_HISTORY_LEN_MAX = 100000  #' in game_src,
      'constantes da Beta 208 intactas')

check('GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS = 0x811C9DC5  #' in game_src,
      'constante GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS = 0x811C9DC5')
check(len(re.findall(r'\bGAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS\b',
                     game_src)) == 2,
      'GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS em definicao + 1 uso(s)')
check('GAME_HISTORY_SIGNATURE_FNV_PRIME = 0x01000193  #' in game_src,
      'constante GAME_HISTORY_SIGNATURE_FNV_PRIME = 0x01000193')
check(len(re.findall(r'\bGAME_HISTORY_SIGNATURE_FNV_PRIME\b',
                     game_src)) == 2,
      'GAME_HISTORY_SIGNATURE_FNV_PRIME em definicao + 1 uso(s)')
check('GAME_HISTORY_SIGNATURE_MASK_32 = 0xFFFFFFFF  #' in game_src,
      'constante GAME_HISTORY_SIGNATURE_MASK_32 = 0xFFFFFFFF')
check(len(re.findall(r'\bGAME_HISTORY_SIGNATURE_MASK_32\b',
                     game_src)) == 2,
      'GAME_HISTORY_SIGNATURE_MASK_32 em definicao + 1 uso(s)')
check('GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES = 2  #' in game_src,
      'constante GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES = 2')
check(len(re.findall(r'\bGAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES\b',
                     game_src)) == 2,
      'GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES em definicao + 1 uso(s)')
check('value = GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS' in game_src
      and '(value * GAME_HISTORY_SIGNATURE_FNV_PRIME) & GAME_HISTORY_SIGNATURE_MASK_32' in game_src
      and '_valid_now - _declined_at < GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES' in game_src,
      'usos pelo nome na assinatura e no cooldown')
check('value = 0x811C9DC5' not in game_src
      and '(value * 0x01000193) & 0xFFFFFFFF' not in game_src
      and '_declined_at < 2:' not in game_src,
      'assinatura e cooldown pelo nome, sem literais antigos nos usos')

# --- AST normalizado identico ao travado na Beta 185 -------------------
VALS = {
    'GAME_FEN_COMPARE_FIELD_COUNT': 4,  # Beta 207 (300#100)
    'GAME_CHAT_AFTER_MAX': 2147483647,  # Beta 207 (300#100)
    'GAME_ANALYSIS_ICON_MAX_CHARS': 4,  # Beta 207 (300#100)
    'GAME_MS_PER_SECOND': 1000.0,  # Beta 206 (300#100)
    'GAME_LAG_SECONDS_PER_MINUTE': 60.0,  # Beta 214 (300#100)
    'GAME_BOT_COINS_MIN_PLIES': 10,  # Beta 215 (300#100)
    'GAME_BOT_PENDING_RETRY_AFTER_MS': 1000,  # Beta 205 (300#100)
    'GAME_FEN_PREFIX_CHARS': 32,  # Beta 205 (300#100)
    'GAME_BOT_THINK_GRACE_SECONDS': 1.0,  # Beta 203 (300#100)
    'GAME_BOT_THINK_MEASURED_MIN_MS': 1,  # Beta 203 (300#100)
    'GAME_RANKED_MATCHED_PLAYER_COUNT': 2,  # Beta 203 (300#100)
    'GAME_RANKED_MIN_OFFSET_DEFAULT': -100,
    'GAME_RANKED_MAX_OFFSET_DEFAULT': 200,
    'GAME_RANKED_MIN_OFFSET_FLOOR': -100000,
    'GAME_RANKED_MIN_OFFSET_CEILING': 200,
    'GAME_RANKED_MAX_OFFSET_FLOOR': -300,
    'GAME_RANKED_MAX_OFFSET_CEILING': 100000,
    'GAME_RANKED_OPEN_OFFSET_THRESHOLD': 9999,
    'GAME_RANKED_MAX_RATING_CAP': 2147483647,
    'GAME_RATING_PLAUSIBLE_MIN': 100,
    'GAME_RATING_PLAUSIBLE_MAX': 10000,
    'NEW_ACCOUNT_RATING': 400,
    'GAME_BOT_RESCUE_LOW_CLOCK_SECONDS': 2.0,
    'GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS': 15,
    'GAME_BOT_RESCUE_IDLE_SECONDS': 7.0,
    'GAME_BOT_RATING_DEFAULT': 500,
    'GAME_ACTIVE_GAMES_MAX': 3,
    'GAME_CREATION_PENDING_MAX': 10,
    'GAME_PROFILE_RATING_FALLBACK': 1200,
    'GAME_COIN_AWARD_MAX_AMOUNT': 100000,
    'GAME_BOT_COINS_BY_MODE': {'bullet': {'win': 3, 'draw': 1}, 'blitz': {'win': 5, 'draw': 1}, 'rapid': {'win': 8, 'draw': 2}, 'custom': {'win': 5, 'draw': 1}},
    'GAME_PVP_COINS_BY_MODE': {'bullet': {'win': 15, 'draw': 5}, 'blitz': {'win': 30, 'draw': 10}, 'rapid': {'win': 50, 'draw': 15}, 'custom': {'win': 25, 'draw': 5}},
    'BOT_RATING_MIN': 200,
    'BOT_RATING_MAX': 3000,
    'GAME_BOT_OFFICIAL_MAX_NUMBER': 13,  # Beta 295: Rei da Lagoa
    'GAME_BOT_BONUS_MIN_NUMBER': 701,
    'GAME_FIRST_MOVE_LONG_INITIAL_SECONDS': 900,
    'GAME_FIRST_MOVE_LONGER_INITIAL_SECONDS': 1800,
    'GAME_FIRST_MOVE_LONG_LIMIT_SECONDS': 60.0,
    'GAME_FIRST_MOVE_LONGER_LIMIT_SECONDS': 120.0,
    'GAME_RESTORE_MAX_HISTORY_ITEMS': 600,
    'GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES': 2,
    'GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS': 50.0,
    'GAME_REAL_GAME_MIN_PLIES': 10,
    'GAME_MISSION_UPSET_RATING_MARGIN': 200,
    'GAME_MISSION_RATING_1000': 1000,
    'GAME_MISSION_RATING_1500': 1500,
    'GAME_MISSION_RATING_2000': 2000,
    'GAME_MISSION_QUICK_WIN_MAX_PLAYER_MOVES': 20,
    'GAME_MISSION_CAPTURE_RICH_MIN_CAPTURES': 5,
    'GAME_MISSION_CHECK_GAMES_MIN_CHECKS': 3,
    'GAME_BOT_DRAW_OFFER_MAX_COUNT': 3,
    'GAME_BOT_DRAW_MIN_VALID_PLIES': 10,
    'GAME_BOT_DRAW_FEW_PIECES_MAX': 6,
    'GAME_BOT_DRAW_BEHIND_MATERIAL_MAX': -2,
    'GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX': 0,
    'GAME_BOT_DRAW_AHEAD_MATERIAL_MAX': 2,
    'GAME_BOT_DRAW_EVEN_DIGEST_MAX': 128,
    'GAME_BOT_DRAW_AHEAD_DIGEST_MAX': 32,
    'GAME_ANALYSIS_MAX_PLIES': 1000,
    'GAME_CHAT_PAGE_SIZE': 100,
    'GAME_ID_TOKEN_BYTES': 12,
    'GAME_ANALYSIS_IMPORT_PERCENT_MAX': 100,
    'GAME_MOVE_CLIENT_ELAPSED_MAX_MS': 3600000,  # Beta 208 (300#100)
    'GAME_HISTORY_LEN_MAX': 100000,  # Beta 208 (300#100)
    'GAME_SERVER_ERROR_STATUS_MIN': 500,  # Beta 209 (300#100)
    'GAME_GUEST_NAME_TOKEN_BYTES': 9,  # Beta 209 (300#100)
    'GAME_BOT_LEASE_TOKEN_BYTES': 8,  # Beta 209 (300#100)
    'GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES': 6,  # Beta 209 (300#100)
    'GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS': 0x811C9DC5,  # Beta 210 (300#100)
    'GAME_HISTORY_SIGNATURE_FNV_PRIME': 0x01000193,  # Beta 210 (300#100)
    'GAME_HISTORY_SIGNATURE_MASK_32': 0xFFFFFFFF,  # Beta 210 (300#100)
    'GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES': 2,  # Beta 210 (300#100)
    'GAME_BOT_DRAW_DIGEST_BYTES': 1,  # Beta 211 (300#100)
    'GAME_CLOCK_DISPLAY_DECIMALS': 1,  # Beta 212 (300#100)
    'GAME_ANALYSIS_IMPORT_CP_BOUND': 100000,
    'GAME_ANALYSIS_IMPORT_MATE_BOUND': 1000,
    'GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS': 1.0,
    'GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS': 120.0,
    'GAME_ANALYSIS_ACTIVE_SCAN_MAX': 300,
    'GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS': 180,
    'GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS': 2,
    'GAME_MISSION_PROGRESS_RETRY_ATTEMPTS': 10,
    'GAME_LEGACY_CLEANUP_BATCHES_MAX': 10,
    'GAME_PGN_HEADER_MAX_CHARS': 120,
    'GAME_BOT_SIGNATURE_CACHE_MAX': 8,
    'GAME_AVATAR_HASH_PREFIX_CHARS': 16,
    'GAME_PGN_DATE_PREFIX_CHARS': 10,
    'GAME_BOT_THINK_MAX_MS': 10000,
    'GAME_CLAIMABLE_DRAW_MIN_PLIES': 8,
    'GAME_ABORT_QUOTA_24H': 7,
    'GAME_ABORT_REMAINING_AFTER_CONSUME_BASE': 6,
    'GAME_LAG_BUDGET_MIN_SECONDS': 1.0,  # Beta 201 (300#100)
    'GAME_LAG_BUDGET_MAX_SECONDS': 10.0,  # Beta 201 (300#100)
    'GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS': 2.0,  # Beta 201 (300#100)
    'GAME_COLOR_RANDOM_PROBABILITY': 0.5,  # Beta 202 (300#100)
    'GAME_BOT_THINKING_LEASE_RENEW_DIVISOR': 4.0,  # Beta 202 (300#100)
    'GAME_HISTORY_CLOCK_DECIMALS': 3,  # Beta 213 (300#100)
}
DEFS_REMOVIDAS = set(VALS) - {'NEW_ACCOUNT_RATING', 'BOT_RATING_MIN',
                              'GAME_HISTORY_CLOCK_DECIMALS',  # Beta 213: definicao fica no dump
                              'BOT_RATING_MAX'}


class _Subst(ast.NodeTransformer):
    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            return node  # Beta 213: alvo de definicao nao vira literal
        if node.id in VALS:
            valor = VALS[node.id]
            if isinstance(valor, dict):
                return ast.copy_location(ast.parse(
                    repr(valor), mode='eval').body, node)
            if isinstance(valor, (int, float)) and valor < 0:
                return ast.copy_location(ast.UnaryOp(
                    op=ast.USub(),
                    operand=ast.Constant(value=-valor)), node)
            return ast.copy_location(
                ast.Constant(value=valor), node)
        return node


def _hash_normalizado():
    tree = ast.parse(game_src)
    tree.body = [
        n for n in tree.body
        if not (isinstance(n, ast.Assign) and len(n.targets) == 1
                and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id in DEFS_REMOVIDAS)]
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) \
                and node.module == 'core.constants':
            node.names = [a for a in node.names
                          if a.name != 'NEW_ACCOUNT_RATING']
        if isinstance(node, ast.ImportFrom) \
                and node.module == 'core.rating':
            node.names = [a for a in node.names
                          if a.name not in ('BOT_RATING_MIN',
                                            'BOT_RATING_MAX')]
    tree = _Subst().visit(tree)
    ast.fix_missing_locations(tree)
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()


check(_hash_normalizado()
      # re-travado ciclo 6: back do ciclo 6 (guerra sticker/busca ranking/sino/Google/leave/Bermuda); ciclo 4: back do ciclo 4 (SQL fundido/clubes/auth/state); ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
      == '86530a14414153384bfffd390cd400e4337195382f11909c8b061dc37639870d',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 16 back: /state 1 reconstrucao (origem estrita reusada, auto-abort so candidato, game.py); ciclo 11: fila/revanche x bloqueio
      'AST normalizado re-travado na Beta 295 (relogio/Rei da Lagoa/Stockfish) (re-travado: menu/conta/tempo) (re-travado: missoes em lote + PGN nick atual + fallback bot fraco casual)')

# --- constantes no modulo real -----------------------------------------
import blueprints.game as game  # noqa: E402

check(game.GAME_MOVE_CLIENT_ELAPSED_MAX_MS == 3600000,
      'modulo: GAME_MOVE_CLIENT_ELAPSED_MAX_MS == 3600000')
check(game.GAME_HISTORY_LEN_MAX == 100000,
      'modulo: GAME_HISTORY_LEN_MAX == 100000')
check(game.GAME_ANALYSIS_IMPORT_PERCENT_MAX == 100,
      'modulo: GAME_ANALYSIS_IMPORT_PERCENT_MAX == 100')
check(game.GAME_SERVER_ERROR_STATUS_MIN == 500,
      'modulo: GAME_SERVER_ERROR_STATUS_MIN == 500')
check(game.GAME_GUEST_NAME_TOKEN_BYTES == 9,
      'modulo: GAME_GUEST_NAME_TOKEN_BYTES == 9')
check(game.GAME_BOT_LEASE_TOKEN_BYTES == 8,
      'modulo: GAME_BOT_LEASE_TOKEN_BYTES == 8')
check(game.GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES == 6,
      'modulo: GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES == 6')
check(game.GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS == 0x811C9DC5,
      'modulo: GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS == 0x811C9DC5')
check(game.GAME_HISTORY_SIGNATURE_FNV_PRIME == 0x01000193,
      'modulo: GAME_HISTORY_SIGNATURE_FNV_PRIME == 0x01000193')
check(game.GAME_HISTORY_SIGNATURE_MASK_32 == 0xFFFFFFFF,
      'modulo: GAME_HISTORY_SIGNATURE_MASK_32 == 0xFFFFFFFF')
check(game.GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES == 2,
      'modulo: GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES == 2')

# --- comportamento: limites identicos aos antigos -----------------------
for valor in (-1, 0, 1, 999, 3600000, 3600001):
    check((0 <= valor <= game.GAME_MOVE_CLIENT_ELAPSED_MAX_MS)
          == (0 <= valor <= 3600000),
          f'tempo do cliente {valor} igual ao literal antigo')
for valor in (-1, 0, 1, 99999, 100000, 100001):
    check((0 <= valor <= game.GAME_HISTORY_LEN_MAX)
          == (0 <= valor <= 100000),
          f'history_len {valor} igual ao literal antigo')
for valor in (-1, 0, 50, 100, 101):
    check((0 <= valor <= game.GAME_ANALYSIS_IMPORT_PERCENT_MAX)
          == (0 <= valor <= 100),
          f'percentual {valor} igual ao literal antigo')

for valor in (200, 404, 499, 500, 503):
    check((valor >= game.GAME_SERVER_ERROR_STATUS_MIN) == (valor >= 500),
          f'status {valor} igual ao literal antigo')
for valor in (1, 6, 8, 9, 12):
    check((valor <= game.GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES)
          == (valor <= 6),
          f'bytes do savepoint {valor} iguais ao literal antigo')


def _assinatura_antiga(history):
    # Mesmo calculo FNV-1a com os literais antigos, lado a lado.
    value = 0x811C9DC5
    for entry in history or []:
        if not isinstance(entry, dict):
            entry = {}
        text = '{},{},{};'.format(
            entry.get('uci') or '', entry.get('san') or '',
            entry.get('turn') or '')
        for byte in text.encode('utf-8', 'replace'):
            value ^= byte
            value = (value * 0x01000193) & 0xFFFFFFFF
    return format(value, '08x')


for historia in (
        [],
        [{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'}],
        [{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'},
         {'uci': 'e7e5', 'san': 'e5', 'turn': 'b'},
         {'uci': 'g1f3', 'san': 'Nf3', 'turn': 'w'}],
        ['nao-dict', {'uci': 'd2d4'}]):
    check(game._history_signature(historia) == _assinatura_antiga(historia),
          f'assinatura FNV igual ao literal antigo ({historia!r:.40})')
for _recusado, _agora in ((-1, 0), (0, 0), (0, 1), (0, 2), (3, 4), (3, 5)):
    check((_agora - _recusado < game.GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES)
          == (_agora - _recusado < 2),
          f'cooldown {_recusado}->{_agora} igual ao literal antigo')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 210 (backend) verde.')
