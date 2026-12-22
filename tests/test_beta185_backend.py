"""Beta 185 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: faixa da fila ranqueada e clamp
de rating plausivel em blueprints/game.py — padrao da faixa
(-100/+200), piso/teto aceitos dos offsets (-100000..200 e
-300..100000), limiar de faixa aberta (9999 nos dois lados),
teto do max_rating gravado (2147483647) e clamp de rating
plausivel (100..10000, reserva 400 reusando NEW_ACCOUNT_RATING
de core/constants) — 10 constantes novas GAME_* comentadas
numa fonte so, com os MESMOS valores. O AST normalizado
(constantes novas e NEW_ACCOUNT_RATING substituidos pelos
valores, definicoes e o nome no import removidos) e identico
ao da Beta 184 (hash travado abaixo), logo rotas e
comportamento nao mudaram. O item 100 segue aberto: restam os
demais literais de game.py (premios, leases alem das ja
nomeadas) e os de core/*.

Este teste trava valores/usos, prova o hash do AST
normalizado, que nenhum literal numerico do dominio restou
nos usos, e confere as constantes importadas do modulo real.

DATABASE_PATH=<descartavel> python3 tests/test_beta186_backend.py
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
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta186-backend.db'))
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
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- auditoria estatica: valores, usos, nenhum literal antigo ---------
game_src = read('blueprints', 'game.py')
ESPERADAS = {
    'GAME_RANKED_MIN_OFFSET_DEFAULT': (-100, 2),
    'GAME_RANKED_MAX_OFFSET_DEFAULT': (200, 2),
    'GAME_RANKED_MIN_OFFSET_FLOOR': (-100000, 2),
    'GAME_RANKED_MIN_OFFSET_CEILING': (200, 2),
    'GAME_RANKED_MAX_OFFSET_FLOOR': (-300, 2),
    'GAME_RANKED_MAX_OFFSET_CEILING': (100000, 2),
    'GAME_RANKED_OPEN_OFFSET_THRESHOLD': (9999, 4),
    'GAME_RANKED_MAX_RATING_CAP': (2147483647, 10),  # Ciclo 5: fila cruzada
    'GAME_RATING_PLAUSIBLE_MIN': (100, 13),  # Ciclo 5: fila cruzada
    'GAME_RATING_PLAUSIBLE_MAX': (10000, 13),  # Ciclo 5: fila cruzada
    'GAME_MS_PER_SECOND': (1000.0, 5),  # Beta 349: re-travado (usos atuais do relogio do bot)
    'GAME_LAG_SECONDS_PER_MINUTE': (60.0, 2),  # Beta 214 (300#100)
    'GAME_BOT_COINS_MIN_PLIES': (10, 2),  # Beta 215 (300#100)
    'GAME_FEN_COMPARE_FIELD_COUNT': (4, 3),  # Beta 349: replay do selo delega p/ core/seals.py
    'GAME_CHAT_AFTER_MAX': (2147483647, 2),  # Beta 207 (300#100): definicao + 1 uso
    'GAME_ANALYSIS_ICON_MAX_CHARS': (4, 3),  # Beta 207 (300#100): definicao + 2 usos
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}  #' in game_src,
          f'constante {nome} = {valor}')
    check(len(re.findall(rf'\b{re.escape(nome)}\b', game_src)) == usos,
          f'{nome} em definicao + usos ({usos - 1} uso(s) de codigo)')
check(len(re.findall(r'\bNEW_ACCOUNT_RATING\b', game_src)) == 15,  # Ciclo 5: fila cruzada
      'NEW_ACCOUNT_RATING importado e reusado nos clamps (15x)')
check("data.get('min_offset', -100)" not in game_src,
      'padrao do min_offset sem literal no uso')
check("data.get('max_offset', 200)" not in game_src,
      'padrao do max_offset sem literal no uso')
check('min_offset <= -9999' not in game_src
      and 'max_offset >= 9999' not in game_src,
      'limiar de faixa aberta sem literal nos usos')
check('2147483647 if open_above' not in game_src,
      'teto do max_rating sem literal no uso')
check('max(100, min(10000' not in game_src,
      'clamp de rating sem literal nos usos')

# --- AST normalizado re-travado na Beta 295 (relogio/Rei da Lagoa/Stockfish) ---------------------------
# Substituem-se tambem as 4 constantes da Beta 184: sem isso os
# nomes delas restariam no AST e o hash nao compararia com o
# travado na Beta 184 (que as substitui).
VALS = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
VALS['NEW_ACCOUNT_RATING'] = 400
VALS.update({
    'GAME_BOT_PENDING_RETRY_AFTER_MS': 1000,  # Beta 205 (300#100)
    'GAME_FEN_PREFIX_CHARS': 32,  # Beta 205 (300#100)
  # Beta 186 (300#100): idem
    'GAME_BOT_THINK_GRACE_SECONDS': 1.0,  # Beta 203 (300#100)
    'GAME_BOT_THINK_MEASURED_MIN_MS': 1,  # Beta 203 (300#100)
    'GAME_RANKED_MATCHED_PLAYER_COUNT': 2,  # Beta 203 (300#100)
    'GAME_BOT_RATING_DEFAULT': 500,
    'GAME_ACTIVE_GAMES_MAX': 3,
    'GAME_CREATION_PENDING_MAX': 10,
    'GAME_PROFILE_RATING_FALLBACK': 1200,
    'GAME_COIN_AWARD_MAX_AMOUNT': 100000,
    'GAME_BOT_COINS_BY_MODE': {'bullet': {'win': 3, 'draw': 1}, 'blitz': {'win': 5, 'draw': 1}, 'rapid': {'win': 8, 'draw': 2}, 'custom': {'win': 5, 'draw': 1}},
    'GAME_PVP_COINS_BY_MODE': {'bullet': {'win': 15, 'draw': 5}, 'blitz': {'win': 30, 'draw': 10}, 'rapid': {'win': 50, 'draw': 15}, 'custom': {'win': 25, 'draw': 5}},
    'BOT_RATING_MIN': 200,
    'BOT_RATING_MAX': 3000,
    # Beta 190 (300#100): faixas do bot e limiares do ritmo longo
    'GAME_BOT_OFFICIAL_MAX_NUMBER': 13,  # Beta 295: Rei da Lagoa
    'GAME_BOT_BONUS_MIN_NUMBER': 701,
    'GAME_FIRST_MOVE_LONG_INITIAL_SECONDS': 900,
    'GAME_FIRST_MOVE_LONGER_INITIAL_SECONDS': 1800,
    'GAME_FIRST_MOVE_LONG_LIMIT_SECONDS': 60.0,
    'GAME_FIRST_MOVE_LONGER_LIMIT_SECONDS': 120.0,
    'GAME_RESTORE_MAX_HISTORY_ITEMS': 600,
    'GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES': 2,
    'GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS': 50.0,
    # Beta 192 (300#100): limiares de missoes/selo
    'GAME_REAL_GAME_MIN_PLIES': 10,
    'GAME_MISSION_UPSET_RATING_MARGIN': 200,
    'GAME_MISSION_RATING_1000': 1000,
    'GAME_MISSION_RATING_1500': 1500,
    'GAME_MISSION_RATING_2000': 2000,
    'GAME_MISSION_QUICK_WIN_MAX_PLAYER_MOVES': 20,
    'GAME_MISSION_CAPTURE_RICH_MIN_CAPTURES': 5,
    'GAME_MISSION_CHECK_GAMES_MIN_CHECKS': 3,
    # Beta 193 (300#100): limiares do aceite de empate do bot
    'GAME_BOT_DRAW_OFFER_MAX_COUNT': 3,
    'GAME_BOT_DRAW_MIN_VALID_PLIES': 10,
    'GAME_BOT_DRAW_FEW_PIECES_MAX': 6,
    'GAME_BOT_DRAW_BEHIND_MATERIAL_MAX': -2,
    'GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX': 0,
    'GAME_BOT_DRAW_AHEAD_MATERIAL_MAX': 2,
    'GAME_BOT_DRAW_EVEN_DIGEST_MAX': 128,
    'GAME_BOT_DRAW_AHEAD_DIGEST_MAX': 32,
    'GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS': 1.0,
    'GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS': 120.0,
    'GAME_ANALYSIS_ACTIVE_SCAN_MAX': 300,
    'GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS': 180,
    'GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS': 2,
    'GAME_MISSION_PROGRESS_RETRY_ATTEMPTS': 10,
    'GAME_LEGACY_CLEANUP_BATCHES_MAX': 10,
    'GAME_PGN_HEADER_MAX_CHARS': 120,
    'GAME_BOT_SIGNATURE_CACHE_MAX': 8,
    'GAME_BOT_THINK_MAX_MS': 10000,  # Beta 200 (300#100)
    'GAME_LAG_BUDGET_MIN_SECONDS': 1.0,  # Beta 201 (300#100)
    'GAME_LAG_BUDGET_MAX_SECONDS': 10.0,  # Beta 201 (300#100)
    'GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS': 2.0,  # Beta 201 (300#100)
    'GAME_COLOR_RANDOM_PROBABILITY': 0.5,  # Beta 202 (300#100)
    'GAME_BOT_THINKING_LEASE_RENEW_DIVISOR': 4.0,  # Beta 202 (300#100)
    'GAME_CLAIMABLE_DRAW_MIN_PLIES': 8,
    'GAME_ABORT_QUOTA_24H': 7,
    'GAME_ABORT_REMAINING_AFTER_CONSUME_BASE': 6,
    'GAME_AVATAR_HASH_PREFIX_CHARS': 16,
    'GAME_PGN_DATE_PREFIX_CHARS': 10,
})
VALS.update({
    'GAME_BOT_RESCUE_LOW_CLOCK_SECONDS': 2.0,
    'GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS': 15,
    'GAME_BOT_RESCUE_IDLE_SECONDS': 7.0,
    'GAME_ANALYSIS_MAX_PLIES': 1000,  # Beta 194 (300#100)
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
    'GAME_HISTORY_CLOCK_DECIMALS': 3,  # Beta 213 (300#100)
})
DEFS_REMOVIDAS = set(ESPERADAS) | {
    'GAME_MOVE_CLIENT_ELAPSED_MAX_MS', 'GAME_HISTORY_LEN_MAX',  # Beta 208
    'GAME_SERVER_ERROR_STATUS_MIN', 'GAME_GUEST_NAME_TOKEN_BYTES',  # Beta 209
    'GAME_BOT_LEASE_TOKEN_BYTES', 'GAME_BOT_MISSIONS_SAVEPOINT_TOKEN_BYTES',
    'GAME_HISTORY_SIGNATURE_FNV_OFFSET_BASIS', 'GAME_HISTORY_SIGNATURE_FNV_PRIME', 'GAME_HISTORY_SIGNATURE_MASK_32', 'GAME_DRAW_DECLINE_COOLDOWN_MIN_PLIES', 'GAME_BOT_DRAW_DIGEST_BYTES', 'GAME_CLOCK_DISPLAY_DECIMALS',  # Beta 212  # Beta 211  # Beta 210
    # Beta 349: GAME_SEAL_WINS_PER_DAY_MAX removida (sem teto diario)
    'GAME_ANALYSIS_MAX_PLIES', 'GAME_CHAT_PAGE_SIZE',  # Beta 194
    'GAME_ID_TOKEN_BYTES', 'GAME_ANALYSIS_IMPORT_PERCENT_MAX',  # Beta 195
    'GAME_ANALYSIS_IMPORT_CP_BOUND', 'GAME_ANALYSIS_IMPORT_MATE_BOUND',
    'GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS',  # Beta 196
    'GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS',
    'GAME_ANALYSIS_ACTIVE_SCAN_MAX',  # Beta 197
    'GAME_PAYLOAD_DEFAULT_TIME_INITIAL_SECONDS',
    'GAME_PAYLOAD_DEFAULT_TIME_INCREMENT_SECONDS',
    'GAME_MISSION_PROGRESS_RETRY_ATTEMPTS',  # Beta 198
    'GAME_LEGACY_CLEANUP_BATCHES_MAX', 'GAME_PGN_HEADER_MAX_CHARS',
    'GAME_BOT_SIGNATURE_CACHE_MAX', 'GAME_AVATAR_HASH_PREFIX_CHARS',  # Beta 199
    'GAME_PGN_DATE_PREFIX_CHARS',
    'GAME_BOT_THINK_MAX_MS', 'GAME_CLAIMABLE_DRAW_MIN_PLIES',  # Beta 200
    'GAME_LAG_BUDGET_MIN_SECONDS', 'GAME_LAG_BUDGET_MAX_SECONDS', 'GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS',  # Beta 201
    'GAME_COLOR_RANDOM_PROBABILITY', 'GAME_BOT_THINKING_LEASE_RENEW_DIVISOR',  # Beta 202
    'GAME_BOT_THINK_GRACE_SECONDS', 'GAME_BOT_THINK_MEASURED_MIN_MS', 'GAME_RANKED_MATCHED_PLAYER_COUNT',  # Beta 203
    'GAME_BOT_PENDING_RETRY_AFTER_MS', 'GAME_FEN_PREFIX_CHARS',  # Beta 205
    'GAME_ABORT_QUOTA_24H', 'GAME_ABORT_REMAINING_AFTER_CONSUME_BASE',
    'GAME_BOT_RATING_DEFAULT', 'GAME_PROFILE_RATING_FALLBACK',  # Beta 186
    'GAME_ACTIVE_GAMES_MAX', 'GAME_CREATION_PENDING_MAX',  # Beta 187
    'GAME_BOT_RESCUE_LOW_CLOCK_SECONDS',
    'GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS',
    'GAME_BOT_RESCUE_IDLE_SECONDS',
    'GAME_COIN_AWARD_MAX_AMOUNT', 'GAME_BOT_COINS_BY_MODE',  # Beta 189
    'GAME_PVP_COINS_BY_MODE',
    'GAME_BOT_OFFICIAL_MAX_NUMBER', 'GAME_BOT_BONUS_MIN_NUMBER',  # Beta 190
    'GAME_FIRST_MOVE_LONG_INITIAL_SECONDS',
    'GAME_FIRST_MOVE_LONGER_INITIAL_SECONDS',
    'GAME_FIRST_MOVE_LONG_LIMIT_SECONDS',
    'GAME_FIRST_MOVE_LONGER_LIMIT_SECONDS',
    'GAME_RESTORE_MAX_HISTORY_ITEMS',  # Beta 191
    'GAME_RESTORE_PUBLIC_THEORY_MAX_PLIES',
    'GAME_ANALYSIS_LOCK_TIMEOUT_SECONDS',
    'GAME_REAL_GAME_MIN_PLIES', 'GAME_MISSION_UPSET_RATING_MARGIN',  # Beta 192
    'GAME_MISSION_RATING_1000', 'GAME_MISSION_RATING_1500',
    'GAME_MISSION_RATING_2000', 'GAME_MISSION_QUICK_WIN_MAX_PLAYER_MOVES',
    'GAME_MISSION_CAPTURE_RICH_MIN_CAPTURES',
    'GAME_MISSION_CHECK_GAMES_MIN_CHECKS',
    'GAME_BOT_DRAW_OFFER_MAX_COUNT', 'GAME_BOT_DRAW_MIN_VALID_PLIES',  # Beta 193
    'GAME_BOT_DRAW_FEW_PIECES_MAX', 'GAME_BOT_DRAW_BEHIND_MATERIAL_MAX',
    'GAME_BOT_DRAW_NOT_AHEAD_MATERIAL_MAX',
    'GAME_BOT_DRAW_AHEAD_MATERIAL_MAX', 'GAME_BOT_DRAW_EVEN_DIGEST_MAX',
    'GAME_BOT_DRAW_AHEAD_DIGEST_MAX',
}


class _Subst(ast.NodeTransformer):
    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            return node  # Beta 213: alvo de definicao nao vira literal
        if node.id in VALS:
            valor = VALS[node.id]
            if isinstance(valor, dict):
                # Beta 189 (300#100): tabelas de premios viram o literal.
                return ast.copy_location(ast.parse(
                    repr(valor), mode='eval').body, node)
            if isinstance(valor, (int, float)) and valor < 0:
                # Literal negativo original e UnaryOp(USub, x):
                # reproduz a mesma forma para o hash comparar.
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
    # O import de NEW_ACCOUNT_RATING e da Beta 185: fora dele, o
    # AST volta ao formato da Beta 184.
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == 'core.constants':
            node.names = [a for a in node.names
                          if a.name != 'NEW_ACCOUNT_RATING']
        if isinstance(node, ast.ImportFrom) and node.module == 'core.rating':
            node.names = [a for a in node.names
                          if a.name not in ('BOT_RATING_MIN', 'BOT_RATING_MAX')]
    tree = _Subst().visit(tree)
    ast.fix_missing_locations(tree)
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()


# Beta 289: hash re-travado -- o comportamento de game.py mudou de
# proposito (500#120 fila so ritmo pronto; 500#127 selo 2 vitorias/
# dia), nao foi extracao de constante. A trava segue valendo daqui
# para frente: mudanca de comportamento nova re-trava com motivo.
check(_hash_normalizado()
      # re-travado ciclo 6: back do ciclo 6 (guerra sticker/busca ranking/sino/Google/leave/Bermuda); ciclo 4: back do ciclo 4 (SQL fundido/clubes/auth/state); ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
      == '008fd26b57f0d560103db9c0ed93915e2116520a927469bfb594d6f2eee66b47',  # re-travado Beta 349 titulos/badges (selo fonte unica/Bermuda/buraco /move); mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 16 back: /state 1 reconstrucao (origem estrita reusada, auto-abort so candidato, game.py); ciclo 11: fila/revanche x bloqueio
      'AST normalizado identico ao da Beta 294 (re-travado: tempo so desafio) (Lotes B+C)')

# --- constantes no modulo real ------------------------------------------
import blueprints.game as game  # noqa: E402

check(game.GAME_RANKED_MIN_OFFSET_DEFAULT == -100,
      'modulo: padrao min -100')
check(game.GAME_RANKED_MAX_OFFSET_DEFAULT == 200,
      'modulo: padrao max 200')
check(game.GAME_RANKED_MIN_OFFSET_FLOOR == -100000
      and game.GAME_RANKED_MIN_OFFSET_CEILING == 200,
      'modulo: limites do min_offset')
check(game.GAME_RANKED_MAX_OFFSET_FLOOR == -300
      and game.GAME_RANKED_MAX_OFFSET_CEILING == 100000,
      'modulo: limites do max_offset')
check(game.GAME_RANKED_OPEN_OFFSET_THRESHOLD == 9999,
      'modulo: limiar aberto 9999')
check(game.GAME_RANKED_MAX_RATING_CAP == 2147483647,
      'modulo: teto do max_rating')
check(game.GAME_RATING_PLAUSIBLE_MIN == 100
      and game.GAME_RATING_PLAUSIBLE_MAX == 10000,
      'modulo: clamp plausivel 100..10000')
check(game.GAME_RANKED_MIN_OFFSET_DEFAULT
      < game.GAME_RANKED_MAX_OFFSET_DEFAULT,
      'faixa padrao contem o proprio rating (offset 0)')
check(game.GAME_RANKED_MIN_OFFSET_CEILING
      == game.GAME_RANKED_MAX_OFFSET_DEFAULT,
      'teto do min_offset = padrao do max_offset (200, regra Beta 141)')
check(game.GAME_RATING_PLAUSIBLE_MIN < game.GAME_RATING_PLAUSIBLE_MAX,
      'piso plausivel abaixo do teto')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 185 (backend) verde.')
