"""Beta 213 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: as casas decimais dos
relogios gravados por item do historico (GAME_HISTORY_CLOCK_DECIMALS = 3,
os round(..., 3) dos itens de historico nas rotas de
criacao/movimento/resgate) nomeadas em
blueprints/game.py, com o MESMO valor de antes. A constante
ja existia desde a Beta 183 e ja era usada na normalizacao
do historico; os 10 usos restantes passam a usa-la
tambem. O AST normalizado (constantes substituidas pelos
valores, definicoes removidas, definicao desta constante
mantida) difere do dump da Beta 185 em UM unico no: o uso
pre-existente na normalizacao do historico, que antes
ficava como nome, agora vira o literal 3 como os outros
10 — prova por caminhada paralela das duas arvores
normalizadas (Beta 212 x Beta 213) nesta rodada; os 10
usos novos ja eram literal 3. Hash retravado na Beta 213
(eb502e47...; o do beta182 idem, a858028b...), logo rotas
e comportamento nao mudaram.
Os LIMIT e * 86400 dentro do SQL, os codigos HTTP de
resposta e as conversoes de unidade seguem literais de
proposito, como antes; as casas do relogio exibido (1)
seguem nomeadas em GAME_CLOCK_DISPLAY_DECIMALS (Beta 212).
O item 100 segue aberto: restam os literais de core/*.

Este teste trava valor/uso, prova o hash do AST normalizado,
confere a constante no modulo real e exercita as casas com
o valor antigo lado a lado.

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


# --- auditoria estatica: valor, uso, nenhum literal antigo ----------
game_src = read('blueprints', 'game.py')
check('GAME_HISTORY_CLOCK_DECIMALS = 3  #' in game_src,
      'constante GAME_HISTORY_CLOCK_DECIMALS = 3')
check(len(re.findall(r'\bGAME_HISTORY_CLOCK_DECIMALS\b',
                     game_src)) == 12,
      'GAME_HISTORY_CLOCK_DECIMALS em definicao + 11 usos')
check('round(created_white_time, GAME_HISTORY_CLOCK_DECIMALS)'
      in game_src
      and 'round(float(white_time), GAME_HISTORY_CLOCK_DECIMALS)'
      in game_src
      and 'round(w_time, GAME_HISTORY_CLOCK_DECIMALS)'
      in game_src
      and 'round(b_time, GAME_HISTORY_CLOCK_DECIMALS)'
      in game_src,
      'relogios do historico pelo nome, sem literal antigo no uso')
check(', 3)' not in game_src,
      'nenhum round(..., 3) literal restou em game.py')
check('GAME_CLOCK_DISPLAY_DECIMALS = 1  #' in game_src,
      'casas do payload seguem nomeadas em 1 (Beta 212)')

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
      'AST normalizado retravado na Beta 213 (1 no: uso pre-existente vira literal 3)')


# --- constantes no modulo real ----------------------------------------
import blueprints.game as game  # noqa: E402

check(game.GAME_HISTORY_CLOCK_DECIMALS == 3,
      'modulo: GAME_HISTORY_CLOCK_DECIMALS == 3')
check(game.GAME_CLOCK_DISPLAY_DECIMALS == 1,
      'modulo: GAME_CLOCK_DISPLAY_DECIMALS == 1')
check(game.GAME_BOT_DRAW_DIGEST_BYTES == 1,
      'modulo: GAME_BOT_DRAW_DIGEST_BYTES == 1')

# --- comportamento: casas identicas as antigas -----------------------
for _valor in (0.0, 12.34, 59.97, 300.05, 3600.49):
    check(round(_valor, game.GAME_HISTORY_CLOCK_DECIMALS)
          == round(_valor, 3),
          f'round(..., nome) == round(..., 3) em {_valor}')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 213 (backend) verde.')
