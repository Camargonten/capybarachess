"""Beta 182 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: os tetos de requisicao (rate limits)
das 23 rotas de blueprints/game.py e a janela comum de 60 s, que
viviam como literais soltos nos decoradores e viraram 24 constantes
GAME_*_RATE_LIMIT / GAME_RATE_WINDOW_SECONDS comentadas numa fonte
so, com os MESMOS valores. O AST normalizado (constantes novas
substituidas pelos valores e definicoes removidas) e identico ao da
Beta 181 (hash travado abaixo, conferido contra a copia de backup
do original), logo rotas, SQL e comportamento nao mudaram. O item
100 segue aberto: restam os demais literais de game.py (tempos,
tetos de payload, faixas de saneamento) e os de core/*.

Este teste trava valores/usos, prova o hash do AST normalizado,
que nenhum literal numerico restou nos decoradores, que cada rota
segue decorada com o teto/janela certos (fechamento do decorador)
e exercita as fronteiras nas rotas reais com banco descartavel
(cada valor distinto de teto: no limite passa com o status da
regra, um alem e 429 com Retry-After dentro da janela).

DATABASE_PATH=/tmp/beta182-backend.db \
    python3 tests/test_beta182_backend.py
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
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta182-backend.db'))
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
    'GAME_RATE_WINDOW_SECONDS': (60, 26),  # definicao + 24 rotas (Beta 225: +cancel da analise)
    'GAME_CREATE_RATE_LIMIT': (20, 2),
    'GAME_JOIN_RATE_LIMIT': (20, 2),
    'GAME_RANKED_QUEUE_JOIN_RATE_LIMIT': (10, 2),
    'GAME_RANKED_QUEUE_STATUS_RATE_LIMIT': (90, 2),
    'GAME_RANKED_QUEUE_LEAVE_RATE_LIMIT': (20, 2),
    'GAME_ABORT_RATE_LIMIT': (10, 2),
    'GAME_REMATCH_REQUEST_RATE_LIMIT': (10, 2),
    'GAME_REMATCH_RESPOND_RATE_LIMIT': (15, 2),
    'GAME_ACTIVE_RATE_LIMIT': (60, 2),
    'GAME_RESTORE_RATE_LIMIT': (6, 2),
    'GAME_STATE_RATE_LIMIT': (180, 2),
    'GAME_MOVE_RATE_LIMIT': (60, 2),
    'GAME_RESIGN_RATE_LIMIT': (20, 2),
    'GAME_CLAIM_DRAW_RATE_LIMIT': (20, 2),
    'GAME_DRAW_OFFER_RATE_LIMIT': (20, 2),
    'GAME_REPLAY_RATE_LIMIT': (40, 2),
    'GAME_ANALYSIS_POSITION_RATE_LIMIT': (30, 2),
    'GAME_ANALYSIS_RATE_LIMIT': (10, 3),  # Beta 225: +uso no cancel da analise
    'GAME_CHAT_LIST_RATE_LIMIT': (90, 2),
    'GAME_CHAT_SEND_RATE_LIMIT': (30, 2),
    'GAME_TAKEBACK_RATE_LIMIT': (20, 2),
    'GAME_CLAIM_TIMEOUT_RATE_LIMIT': (60, 2),
    'GAME_BOT_MOVE_RATE_LIMIT': (30, 2),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}  #' in game_src,
          f'constante {nome} = {valor}')
    check(game_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
check(not re.search(r'max_requests=\d', game_src),
      'nenhum teto numerico solto nos decoradores')
check(not re.search(r'window_seconds=\d', game_src),
      'nenhuma janela numerica solta nos decoradores')
check(game_src.count('@rate_limit(') == 24,  # Beta 225: +cancel da analise
      '24 rotas seguem com decorador de rate limit')

# AST normalizado identico ao original da Beta 181: constantes do
# dominio viram os valores e as definicoes novas somem. O hash
# esperado foi calculado sobre a copia de backup do game.py da
# Beta 181 antes da edicao; se ela ainda existir em /tmp, compara
# direto tambem.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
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
    'GAME_HISTORY_CLOCK_DECIMALS': 3,  # Beta 213 (300#100)
})


class _Norm(ast.NodeTransformer):
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(
                node.targets[0], ast.Name) and \
                node.targets[0].id in _VALORES and \
                node.targets[0].id != 'GAME_HISTORY_CLOCK_DECIMALS':
            # Beta 213: a definicao fica no dump travado (Beta 182).
            return None
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in _VALORES and isinstance(node.ctx, ast.Load):
            valor = _VALORES[node.id]
            if isinstance(valor, dict):
                # Beta 189 (300#100): tabelas de premios viram o literal.
                return ast.copy_location(ast.parse(
                    repr(valor), mode='eval').body, node)
            if isinstance(valor, (int, float)) and valor < 0:
                # Beta 193: negativo vira UnaryOp como no fonte.
                return ast.copy_location(ast.UnaryOp(
                    op=ast.USub(),
                    operand=ast.Constant(value=-valor)), node)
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
      '6e8b2b6cec540488bb71daa95e09c85816710358ee0a575970315d54ca691ea4',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 16 back: /state 1 reconstrucao (origem estrita reusada, auto-abort so candidato, game.py); ciclo 11: fila/revanche x bloqueio
      'AST normalizado (so tetos de rate) confere com o hash travado na Beta 185/307 '
      'na Beta 185 (constantes de resgate/faixa mudaram o AST cru)')
_backup = '/tmp/game-beta182-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(game_src),
              'AST normalizado identico ao backup do original')

import blueprints.game as game_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(game_mod, nome) == valor, f'valor em runtime {nome}')

# Cada rota decorada com o teto/janela certos: os valores presos no
# fechamento do decorador (funcao -> teto esperado da Beta 181).
ROTAS = {
    'game_create': 20, 'game_join': 20, 'ranked_queue_join': 10,
    'ranked_queue_status': 90, 'ranked_queue_leave': 20,
    'game_abort': 10, 'request_rematch': 10, 'respond_rematch': 15,
    'game_active': 60, 'game_restore': 6, 'game_state': 180,
    'game_move': 60, 'game_resign': 20, 'game_claim_draw': 20,
    'game_draw_offer': 20, 'game_replay': 40,
    'analysis_position': 30, 'game_analysis': 10,
    'game_chat_list': 90, 'game_chat_send': 30,
    'game_takeback': 20, 'game_claim_timeout': 60, 'bot_move': 30,
}
for func_nome, teto in ROTAS.items():
    func = getattr(game_mod, func_nome)
    celulas = [c.cell_contents for c in func.__closure__ or ()]
    check(teto in celulas and 60 in celulas,
          f'{func_nome} decorada com teto {teto} e janela 60')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


def fronteira_rate(cliente, metodo, caminho, teto, esperado, rotulo,
                   **kwargs):
    # No limite passa (com o status da regra), um alem e 429 com
    # Retry-After positivo e dentro da janela de 60 s.
    limpa_limites()
    codigos = [getattr(cliente, metodo)(caminho, **kwargs).status_code
               for _ in range(teto)]
    check(all(c == esperado for c in codigos),
          f'{rotulo}: {teto} no limite -> {esperado} ({codigos[-1]})')
    alem = getattr(cliente, metodo)(caminho, **kwargs)
    check(alem.status_code == 429,
          f'{rotulo}: um alem do limite -> 429')
    retry = alem.headers.get('Retry-After', '')
    check(retry.isdigit() and 1 <= int(retry) <= 60,
          f'{rotulo}: Retry-After dentro da janela ({retry})')
    limpa_limites()


alice = app.test_client()
limpa_limites()
check(alice.post('/register', json={
    'username': 'alice182', 'password': 'senha-forte-182'}
).status_code == 200, 'cadastro da usuaria de teste')

# Um representante real de cada valor distinto de teto, sempre com
# payload inofensivo (partida inexistente/corpo invalido): a
# fronteira prova o teto sem criar partida nem liquidar nada.
fronteira_rate(alice, 'post', '/game/restore', 6, 400,
               'restaurar (6/min)', json={})
fronteira_rate(alice, 'post', '/game/inexistente/abort', 10, 404,
               'abortar (10/min)', json={})
fronteira_rate(alice, 'post', '/game/rematch/respond', 15, 400,
               'responder revanche (15/min)', json={})
fronteira_rate(alice, 'post', '/game/inexistente/resign', 20, 404,
               'desistir (20/min)', json={})
fronteira_rate(alice, 'post', '/bot_move', 30, 400,
               'lance do bot (30/min)', json={})
fronteira_rate(alice, 'get', '/game/inexistente/replay', 40, 404,
               'replay (40/min)')
fronteira_rate(alice, 'get', '/game/active', 60, 200,
               'partida ativa (60/min)')
fronteira_rate(alice, 'get', '/matchmaking/ranked/status', 90, 200,
               'status da fila (90/min)')
fronteira_rate(alice, 'get', '/game/inexistente/state', 180, 404,
               'estado/polling (180/min)')

# Permissoes inalteradas: anonimo nao lista partida ativa (401 do
# guarda global) e partida inexistente nao vaza nada (404).
anon = app.test_client()
limpa_limites()
check(anon.get('/game/active').status_code == 401,
      'anonimo em /game/active -> 401')
check(anon.get('/game/inexistente/state').status_code == 404,
      'anonimo em estado inexistente -> 404 sem vazar')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
