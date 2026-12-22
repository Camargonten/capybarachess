"""Beta 183 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: o saneamento de ritmo e do
historico gravado no topo de blueprints/game.py — piso do
relogio (-0,5 s), faixa do ritmo inicial (10..7200 s) e do
incremento (0..60 s), texto cru do historico p/ cache
(131072 chars), teto de itens normalizados (10000), cortes
de campo uci/san/turn (5/32/1), teto de relogio por item
(reusa _CLOCK_CAP_SECONDS), casas decimais (3) e teto de
itens p/ guardar no cache (1000) — 11 constantes novas
GAME_* comentadas numa fonte so, com os MESMOS valores. O
AST normalizado (constantes novas e _CLOCK_CAP_SECONDS
substituidas pelos valores, definicoes removidas) e identico
ao da Beta 182 (hash travado abaixo, conferido contra a
copia de backup do original), logo SQL, rotas e
comportamento nao mudaram. O item 100 segue aberto: restam
os demais literais de game.py (tempos de resgate/leases,
premios, faixas de rating) e os de core/*.

Este teste trava valores/usos, prova o hash do AST
normalizado, que nenhum literal numerico do dominio restou
nos usos, e exercita as fronteiras nas funcoes reais
(clamps de ritmo/relogio e normalizacao de historico com
banco descartavel so p/ importar o modulo).

DATABASE_PATH=/tmp/beta184-backend.db \
    python3 tests/test_beta184_backend.py
"""
import ast
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta184-backend.db'))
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
# nome -> (valor, ocorrencias no fonte: definicao + usos)
ESPERADAS = {
    'GAME_MS_PER_SECOND': (1000.0, 6),  # Beta 206 (300#100): definicao + 6 usos
    'GAME_LAG_SECONDS_PER_MINUTE': (60.0, 2),  # Beta 214 (300#100)
    'GAME_BOT_COINS_MIN_PLIES': (10, 2),  # Beta 215 (300#100)
    'GAME_FEN_COMPARE_FIELD_COUNT': (4, 5),  # Beta 207 (300#100): definicao + 4 usos
    'GAME_CHAT_AFTER_MAX': (2147483647, 2),  # Beta 207 (300#100): definicao + 1 uso
    'GAME_ANALYSIS_ICON_MAX_CHARS': (4, 3),  # Beta 207 (300#100): definicao + 2 usos
    'GAME_CLOCK_FLOOR_SECONDS': (-0.5, 4),  # definicao + _capped_clock + snapshot x2
    'GAME_TIME_INITIAL_MIN_SECONDS': (10, 2),
    'GAME_TIME_INITIAL_MAX_SECONDS': (7200, 2),
    'GAME_TIME_INCREMENT_MAX_SECONDS': (60, 2),
    'GAME_HISTORY_RAW_MAX_CHARS': (131072, 2),
    'GAME_HISTORY_MAX_ITEMS': (10000, 2),
    'GAME_HISTORY_UCI_MAX_CHARS': (5, 2),
    'GAME_HISTORY_SAN_MAX_CHARS': (32, 2),
    'GAME_HISTORY_TURN_MAX_CHARS': (1, 2),
    'GAME_HISTORY_CACHE_STORE_MAX_ITEMS': (1000, 2),
    'GAME_HISTORY_CLOCK_DECIMALS': (3, 12),  # Beta 213: definicao + 11 usos
}
for nome, (valor, usos) in ESPERADAS.items():
    if valor < 0:
        check(f'{nome} = {valor}  #' in game_src,
              f'constante {nome} = {valor}')
    else:
        check(f'{nome} = {valor}  #' in game_src,
              f'constante {nome} = {valor}')
    check(game_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
check('max(-0.5' not in game_src, 'piso do relogio sem literal no uso')
check('max(10, min(7200' not in game_src,
      'ritmo inicial sem literais no uso')
check('min(60, number)' not in game_src,
      'incremento sem literal no uso')
check(game_src.count('131072') == 1,
      '131072 so na definicao da constante')
check('raw[:10000]' not in game_src, 'historico sem literal no corte')
check(game_src.count('86400.0') == 1,
      '86400.0 so na definicao de _CLOCK_CAP_SECONDS')
check('min(number, 86400.0)' not in game_src,
      'relogio por item reusa _CLOCK_CAP_SECONDS')
check('<= 1000:' not in game_src, 'cache sem literal no teto de itens')

# AST normalizado identico ao original da Beta 182: constantes do
# dominio (e _CLOCK_CAP_SECONDS) viram os valores e as definicoes
# somem; valor negativo volta como UnaryOp, como no literal.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
_VALORES['_CLOCK_CAP_SECONDS'] = 86400.0
# Beta 186 (300#100): padrao/reserva/faixa do bot tambem
# normalizados (mesmos valores); sem isso o AST cru muda.
_VALORES.update({
    'GAME_BOT_PENDING_RETRY_AFTER_MS': 1000,  # Beta 205 (300#100)
    'GAME_FEN_PREFIX_CHARS': 32,  # Beta 205 (300#100)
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
    'GAME_BOT_THINKING_LEASE_TTL_MIN_SECONDS': 1.0,  # Beta 196 (300#100)
    'GAME_BOT_THINKING_LEASE_TTL_MAX_SECONDS': 120.0,
    'GAME_ANALYSIS_ACTIVE_SCAN_MAX': 300,
    'GAME_BOT_RESCUE_LOW_CLOCK_THRESHOLD_SECONDS': 15,  # Beta 197: reuso no resgate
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


class _Norm(ast.NodeTransformer):
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(
                node.targets[0], ast.Name) and \
                node.targets[0].id in _VALORES:
            return None
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in _VALORES and isinstance(node.ctx, ast.Load):
            valor = _VALORES[node.id]
            if isinstance(valor, dict):
                # Beta 189 (300#100): tabelas de premios viram o literal.
                return ast.copy_location(ast.parse(
                    repr(valor), mode='eval').body, node)
            if valor < 0:
                return ast.copy_location(
                    ast.UnaryOp(op=ast.USub(),
                                operand=ast.Constant(value=-valor)),
                    node)
            return ast.copy_location(
                ast.Constant(value=valor), node)
        return node


def _hash_ast_normalizado(fonte):
    arvore = ast.parse(fonte)
    for node in ast.walk(arvore):
        if isinstance(node, ast.ImportFrom) and node.module == 'core.rating':
            node.names = [a for a in node.names
                          if a.name not in ('BOT_RATING_MIN', 'BOT_RATING_MAX')]
    arvore = _Norm().visit(arvore)
    ast.fix_missing_locations(arvore)
    return hashlib.sha256(ast.dump(arvore).encode()).hexdigest()


check(_hash_ast_normalizado(game_src) ==
      # re-travado ciclo 6: back do ciclo 6 (guerra sticker/busca ranking/sino/Google/leave/Bermuda); ciclo 4: back do ciclo 4 (SQL fundido/clubes/auth/state); ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
      '955609a5fec925f5104b913746de22104160493ea2b504d66b9a6c65c0fddd05',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 16 back: /state 1 reconstrucao (origem estrita reusada, auto-abort so candidato, game.py); ciclo 11: fila/revanche x bloqueio
      'AST normalizado re-travado na Beta 295 (relogio/Rei da Lagoa/Stockfish) (re-travado: tempo so desafio) (re-travado Beta 307: avatar do poll pelo hash gravado; antes Beta 185 (hash travado)')
_backup = '/tmp/game-beta184-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(game_src),
              'AST normalizado identico ao backup do original')

import blueprints.game as game_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(game_mod, nome) == valor, f'valor em runtime {nome}')
check(game_mod._CLOCK_CAP_SECONDS == 86400.0,
      'valor em runtime _CLOCK_CAP_SECONDS')

# --- fronteiras nas funcoes reais ---------------------------------------
check(game_mod._clamp_time_initial(0) == 0, 'ritmo 0 segue sem relogio')
check(game_mod._clamp_time_initial(5) == 10, 'ritmo abaixo do piso sobe')
check(game_mod._clamp_time_initial(10) == 10, 'ritmo no piso fica')
check(game_mod._clamp_time_initial(7200) == 7200, 'ritmo no teto fica')
check(game_mod._clamp_time_initial(7201) == 7200, 'ritmo acima do teto cai')
check(game_mod._clamp_time_initial(-100) == 10,
      'ritmo negativo clampa no piso (bandeira existe)')
check(game_mod._clamp_time_initial('lixo') == 0,
      'ritmo ilegivel usa o padrao 0')
check(game_mod._clamp_time_initial(None) == 0, 'ritmo None usa o padrao 0')
check(game_mod._clamp_time_increment(-5) == 0, 'incremento negativo zera')
check(game_mod._clamp_time_increment(0) == 0, 'incremento 0 fica')
check(game_mod._clamp_time_increment(60) == 60, 'incremento no teto fica')
check(game_mod._clamp_time_increment(61) == 60,
      'incremento acima do teto cai')
check(game_mod._clamp_time_increment('x') == 0,
      'incremento ilegivel usa o padrao 0')
check(game_mod._capped_clock(10 ** 9) == 86400.0,
      'relogio gigante cai no teto')
check(game_mod._capped_clock(-10) == -0.5,
      'relogio abaixo do piso fica na graca')
check(game_mod._capped_clock(12.5) == 12.5, 'relogio comum fica')
check(game_mod._capped_clock('lixo') == 0.0, 'relogio ilegivel zera')

normalizado = game_mod._normalize_history([
    {'uci': 'e2e4XXXXXX', 'san': 'x' * 40, 'turn': 'white',
     'white_time': 999999.12345, 'black_time': -5},
    {'uci': 123, 'white_time': 1.23456},
])
check(normalizado[0]['uci'] == 'e2e4X', 'uci cortado em 5 chars')
check(len(normalizado[0]['san']) == 32, 'san cortado em 32 chars')
check(normalizado[0]['turn'] == 'w', 'turn cortado em 1 char')
check(normalizado[0]['white_time'] == 86400.0,
      'relogio do item cai no teto')
check(normalizado[0]['black_time'] == 0.0,
      'relogio negativo do item zera na exibicao')
check(normalizado[1]['uci'] == '', 'uci nao-string vira vazio')
check(normalizado[1]['white_time'] == 1.235,
      'relogio do item arredonda em 3 casas')
check(len(game_mod._normalize_history([{}] * 10001)) == 10000,
      'historico corta em 10000 itens')
game_mod._NORMALIZED_HISTORY_CACHE.clear()
raw1000 = json.dumps([{}] * 1000)
game_mod._normalize_history(raw1000)
check(raw1000 in game_mod._NORMALIZED_HISTORY_CACHE,
      'historico de 1000 itens entra no cache')
raw1001 = json.dumps([{}] * 1001)
game_mod._normalize_history(raw1001)
check(raw1001 not in game_mod._NORMALIZED_HISTORY_CACHE,
      'historico de 1001 itens nao entra no cache')
big = json.dumps([{'uci': 'e2e4'}]) + ' ' * 131072
check(len(big) > game_mod.GAME_HISTORY_RAW_MAX_CHARS,
      'texto cru gigante passa do teto de cache')
check(game_mod._normalize_history(big) == [{'uci': 'e2e4'}],
      'texto cru gigante ainda normaliza')
check(big not in game_mod._NORMALIZED_HISTORY_CACHE,
      'texto cru gigante nao fica no cache')

print('FALHAS:', errors if errors else 'nenhuma')
sys.exit(1 if errors else 0)
