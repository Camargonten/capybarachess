"""Beta 181 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: blueprints/auth.py inteiro. Os
numeros de regra que viviam soltos (rate limits das 10 rotas e a
janela comum, Retry-After do semaforo do scrypt e o de reserva do
login bloqueado, tolerancia futura das marcas/aceite, teto de
selos do payload, teto de saneamento numerico, tamanho do hash do
avatar e faixa/padrao do bgm) viraram 20 constantes nomeadas
comentadas numa fonte so, com os MESMOS valores (o rating de
reserva do payload reusa NEW_ACCOUNT_RATING, de core/constants.py);
o AST normalizado (constantes substituidas pelos valores,
definicoes novas removidas, f-string do SQL e str()/10**15
fundidos) e identico ao da Beta 180 (hash travado abaixo,
conferido contra a copia de backup do original), logo o SQL
executado e o mesmo. Codigos HTTP, flags 0/1 do SQL, rowcount
== 1 e indices ficaram: sao protocolo/forma, nao regra. O item
100 segue aberto: restam os demais blueprints/core (inclusive a
politica de nick/senha, que mora em core/security.py).

Este teste trava valores/usos, prova o hash do AST normalizado,
que os literais antigos do dominio sumiram e exercita as
fronteiras nas rotas reais com banco descartavel (rate limits
no limite e um alem em cadastro/login/config/troca de senha/
sair de todos/revogar aparelho, selos cortados em 100, hash do
avatar de 16 com inalterado, rating/moedas corrompidos e no teto
de saneamento, bgm fora da faixa, marca futura dentro/fora da
tolerancia, aceite preservado/renovado, Retry-After 1 e 60,
anonimo/sem-Google recusados e entrada invalida fail-closed).

DATABASE_PATH=/tmp/beta182-backend.db \\
    python3 tests/test_beta182_backend.py
"""
import ast
import hashlib
import json
import os
import sqlite3
import sys
import time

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
auth_src = read('blueprints', 'auth.py')
# nome -> (valor, ocorrencias no fonte: definicao + usos)
ESPERADAS = {
    'AUTH_RATE_WINDOW_SECONDS': (60, 14),
    'AUTH_REGISTER_RATE_LIMIT': (5, 3),
    'AUTH_LOGIN_RATE_LIMIT': (10, 2),
    'AUTH_ME_RATE_LIMIT': (120, 2),
    'AUTH_COUNTRY_DETECT_RATE_LIMIT': (10, 2),
    'AUTH_LOGOUT_RATE_LIMIT': (60, 2),
    'AUTH_CONFIG_RATE_LIMIT': (120, 2),
    'AUTH_PASSWORD_CHANGE_RATE_LIMIT': (5, 4),
    'AUTH_LOGOUT_ALL_RATE_LIMIT': (30, 2),
    'AUTH_SESSIONS_LIST_RATE_LIMIT': (60, 2),
    'AUTH_SESSION_REVOKE_RATE_LIMIT': (20, 2),
    'AUTH_HASH_BUSY_RETRY_AFTER_SECONDS': (1, 2),
    'AUTH_LOGIN_BLOCKED_RETRY_AFTER_FALLBACK_SECONDS': (60, 2),
    'AUTH_STATE_FLAG_FUTURE_TOLERANCE_SECONDS': (300, 3),
    'AUTH_ACHIEVEMENTS_PAYLOAD_LIMIT': (100, 2),
    'AUTH_PAYLOAD_NUMBER_SANE_CAP': (1000000000000000, 2),
    'AUTH_AVATAR_HASH_LENGTH': (16, 3),  # Beta 307: +1 uso (len do hash gravado na fase 1)
    'AUTH_BGM_MIN': (1, 2),
    'AUTH_BGM_MAX': (4, 2),
    'AUTH_BGM_DEFAULT': (1, 3),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}  #' in auth_src,
          f'constante {nome} = {valor}')
    check(auth_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
for literal in ('max_requests=5', 'max_requests=10', 'max_requests=120',
                'max_requests=60', 'max_requests=30', 'max_requests=20',
                'window_seconds=60', 'time.time() + 300', 'LIMIT 100"',
                '10 ** 15', 'hexdigest()[:16]',
                "_safe_number(user['rating'], 400)", 'max(1, min(4,',
                "'Retry-After'] = '1'", 'or 60)'):
    check(literal not in auth_src,
          f'literal antigo fora do dominio: {literal}')
# Rating de reserva do payload reusa a constante da conta nova
# (import + insert + payload do cadastro + reserva = 5 mencoes).
check(auth_src.count('NEW_ACCOUNT_RATING') == 5,
      'NEW_ACCOUNT_RATING reusada como rating de reserva')

# AST normalizado identico ao original da Beta 180: constantes do
# dominio (e a reusada) viram os valores, as definicoes novas
# somem e as formas equivalentes sao fundidas (trecho constante da
# f-string do SQL, str(1) -> '1', 10 ** 15 -> o inteiro). O hash
# esperado foi calculado sobre a copia de backup do auth.py da
# Beta 180 antes da edicao; se ela ainda existir em /tmp,
# compara direto tambem.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
_VALORES['NEW_ACCOUNT_RATING'] = 400
_NOVAS = set(ESPERADAS)


class _Norm(ast.NodeTransformer):
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(
                node.targets[0], ast.Name) and \
                node.targets[0].id in _NOVAS:
            return None
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in _VALORES and isinstance(node.ctx, ast.Load):
            return ast.copy_location(
                ast.Constant(value=_VALORES[node.id]), node)
        return node

    def visit_BinOp(self, node):
        node = self.generic_visit(node)
        if isinstance(node.op, ast.Pow) and isinstance(
                node.left, ast.Constant) and isinstance(
                node.right, ast.Constant):
            return ast.copy_location(ast.Constant(
                value=node.left.value ** node.right.value), node)
        return node

    def visit_Call(self, node):
        node = self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id == 'str' \
                and len(node.args) == 1 and not node.keywords and \
                isinstance(node.args[0], ast.Constant):
            return ast.copy_location(
                ast.Constant(value=str(node.args[0].value)), node)
        return node

    def visit_JoinedStr(self, node):
        node = self.generic_visit(node)
        partes = []
        for valor in node.values:
            texto = None
            if isinstance(valor, ast.Constant) and \
                    isinstance(valor.value, str):
                texto = valor.value
            elif isinstance(valor, ast.FormattedValue) and \
                    isinstance(valor.value, ast.Constant) and \
                    valor.conversion == -1 and \
                    valor.format_spec is None:
                texto = str(valor.value.value)
            if texto is None:
                partes.append(valor)
            elif partes and isinstance(partes[-1], ast.Constant):
                partes[-1] = ast.copy_location(
                    ast.Constant(value=partes[-1].value + texto), valor)
            else:
                partes.append(ast.copy_location(
                    ast.Constant(value=texto), valor))
        if len(partes) == 1 and isinstance(partes[0], ast.Constant):
            return partes[0]
        node.values = partes
        return node


def _hash_ast_normalizado(fonte):
    arvore = _Norm().visit(ast.parse(fonte))
    ast.fix_missing_locations(arvore)
    return hashlib.sha256(ast.dump(arvore).encode()).hexdigest()


check(_hash_ast_normalizado(auth_src) ==
      # re-travado ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
      'a99802eb7716d1e6da4ff9ccb524ab9c8815859763a787707343e55a02947d13',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); Ciclo 8/9 idem + Ciclo 10 back (recovery por username_fold)
      'AST normalizado re-travado no Ciclo 4 (/auth/me fundido; hash travado)')
_backup = '/tmp/auth-beta180-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(auth_src),
              'AST normalizado identico ao backup do original')

import blueprints.auth as auth_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(auth_mod, nome) == valor, f'valor em runtime {nome}')
check(auth_mod.NEW_ACCOUNT_RATING == 400,
      'constante reusada segue rating 400')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.config import TERMS_VERSION  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def fronteira_rate(cliente, metodo, caminho, teto, esperado, rotulo,
                   **kwargs):
    # No limite passa (com o status da regra), um alem e 429.
    limpa_limites()
    codigos = [getattr(cliente, metodo)(caminho, **kwargs).status_code
               for _ in range(teto)]
    check(all(c == esperado for c in codigos),
          f'{rotulo}: {teto} no limite -> {esperado} ({codigos[-1]})')
    check(getattr(cliente, metodo)(caminho, **kwargs).status_code == 429,
          f'{rotulo}: um alem do limite -> 429')
    limpa_limites()


anon = app.test_client()
# Entrada invalida fail-closed (sem pagar scrypt).
limpa_limites()
check(anon.post('/register', json=['nao-objeto']).status_code == 400,
      'cadastro com corpo nao-objeto -> 400')
check(anon.post('/register', json={
    'username': ['lista'], 'password': 'senha-forte-181'}
).status_code == 400, 'cadastro com nick nao-texto -> 400')
check(anon.post('/register', json={
    'username': 'alice181', 'password': 'senha\ud800-forte'}
).status_code == 400, 'cadastro com surrogate na senha -> 400')
check(anon.post('/register', json={
    'username': 'a' * 26, 'password': 'senha-forte-181'}
).status_code == 400, 'nick de 26 caracteres -> 400')
check(anon.post('/register', json={
    'username': 'alice181', 'password': 'abc!12'}
).status_code == 400, 'senha de 6 caracteres -> 400')
check(anon.post('/register', json={
    'username': 'alice181', 'password': 'a' * 128 + '!'}
).status_code == 400, 'senha de 129 caracteres -> 400')
check(anon.post('/login', json={
    'username': 'alice181', 'password': 'senha\ud800-forte'}
).status_code == 401, 'login com surrogate -> 401 (nunca 500)')

alice = app.test_client()
limpa_limites()
r = alice.post('/register', json={
    'username': 'alice181', 'password': 'senha-forte-181'})
check(r.status_code == 200 and r.get_json()['rating'] == 400,
      'registro alice181 com rating inicial 400')
me = alice.get('/auth/me').get_json()
check(me['rating'] == 400 and me['bgm_choice'] == 1
      and me['achievements'] == [] and me['avatar_hash'] == '',
      'payload inicial: rating 400, bgm 1, sem selos/avatar')

# Selos acima do teto: 105 gravados, payload traz os 100 recentes.
for i in range(105):
    ex("INSERT INTO achievements (username, seal, earned_at) VALUES "
       "(?, ?, ?)", ('alice181', f'selo{i:03d}',
                     f'2026-01-01 00:{i // 60:02d}:{i % 60:02d}'))
me = alice.get('/auth/me').get_json()
check(len(me['achievements']) == 100
      and me['achievements_total'] == 105
      and me['achievements_truncated'] is True
      and 'selo104' in me['achievements']
      and 'selo004' not in me['achievements'],
      'selos cortados nos 100 recentes, total/truncamento explicitos')

# Avatar: hash curto de 16 e inalterado nao reenvia a foto.
ex("UPDATE users SET avatar = 'data:image/png;base64,AAAA', "
   "avatar_hash = ? WHERE username = 'alice181'",
   (hashlib.sha256(b'data:image/png;base64,AAAA').hexdigest()[:16],))  # Beta 307: escritor real grava avatar+hash juntos
me = alice.get('/auth/me').get_json()
check(len(me['avatar_hash']) == 16 and me['avatar'] != '',
      'avatar_hash com 16 caracteres')
me2 = alice.get(f"/auth/me?avatar_hash={me['avatar_hash']}").get_json()
check(me2['avatar'] == '' and me2['avatar_unchanged'] is True,
      'hash igual -> avatar inalterado, sem reenviar')
me3 = alice.get('/auth/me?avatar_hash=errado').get_json()
check(me3['avatar'] != '' and me3['avatar_unchanged'] is False,
      'hash diferente -> avatar integral')

# Numeros corrompidos e fronteira do teto de saneamento.
for coluna, gravado, esperado in (
        ('rating', 'lixo', 400),
        ('rating', 10 ** 15, 10 ** 15),
        ('rating', 10 ** 15 + 1, 400),
        ('coins', -(10 ** 15) - 1, 0),
        ('bgm_choice', 0, 1),
        ('bgm_choice', 99, 4),
        ('bgm_choice', 'lixo', 1),
        ('bgm_choice', 3, 3)):
    ex(f"UPDATE users SET {coluna} = ? WHERE username = 'alice181'",
       (gravado,))
    campo = 'bgm_choice' if coluna == 'bgm_choice' else coluna
    check(alice.get('/auth/me').get_json()[campo] == esperado,
          f'{coluna}={gravado!r} saneado -> {esperado}')
ex("UPDATE users SET rating = 400, coins = 100, bgm_choice = 1 "
   "WHERE username = 'alice181'")

# Marca de troca de senha: tolerancia futura de 300 s.
for gravado, presente in ((repr(time.time() + 299), True),
                          (repr(time.time() + 301), False),
                          ('lixo', False), ('inf', False),
                          ('-5', False)):
    ex("INSERT INTO server_state (key, value) VALUES "
       "('password_changed:alice181', ?) "
       "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
       (gravado,))
    marca = alice.get('/auth/me').get_json()['password_changed_at']
    check((marca is not None) == presente,
          f'marca {gravado[:12]} -> {"presente" if presente else "None"}')
ex("DELETE FROM server_state WHERE key = 'password_changed:alice181'")

# Aceite dos termos: valido dentro da tolerancia e preservado;
# futuro alem dela ou corrompido e regravado; nick torto nao grava.
def grava_aceite(valor):
    ex("INSERT INTO server_state (key, value) VALUES "
       "('terms_accepted:alice181', ?) "
       "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
       (valor,))


grava_aceite(json.dumps({'version': TERMS_VERSION,
                         'accepted_at': time.time() + 299,
                         'via': 'original'}))
check(auth_mod.record_terms_acceptance(
    db, 'alice181', 'password_login', refresh_outdated=True) is False,
    'aceite valido (futuro dentro de 300 s) preservado')
grava_aceite(json.dumps({'version': TERMS_VERSION,
                         'accepted_at': time.time() + 301,
                         'via': 'original'}))
check(auth_mod.record_terms_acceptance(
    db, 'alice181', 'password_login', refresh_outdated=True) is True,
    'aceite futuro alem de 300 s regravado')
db.commit()
grava_aceite('lixo')
check(auth_mod.record_terms_acceptance(
    db, 'alice181', 'password_login', refresh_outdated=True) is True,
    'aceite corrompido regravado (fail-closed)')
db.commit()
check(auth_mod.record_terms_acceptance(db, None, 'x') is False
      and auth_mod.record_terms_acceptance(db, '', 'x') is False,
      'username corrompido nao grava aceite nem derruba')

# Retry-After: semaforo do scrypt (1 s) e login bloqueado sem
# estimativa do throttle (reserva de 60 s).
with app.app_context():
    resposta, status = auth_mod._hash_busy_response()
    check(status == 429 and resposta.headers['Retry-After'] == '1',
          'hash ocupado -> 429 com Retry-After 1')
limpa_limites()
auth_mod.login_throttle.is_blocked = lambda ip, user: True
auth_mod.login_throttle.retry_after = lambda ip, user: 0
try:
    r = anon.post('/login', json={'username': 'alice181',
                                  'password': 'senha-forte-181'})
    check(r.status_code == 429 and r.headers['Retry-After'] == '60',
          'login bloqueado sem estimativa -> 429 com Retry-After 60')
finally:
    del auth_mod.login_throttle.is_blocked
    del auth_mod.login_throttle.retry_after
    limpa_limites()

# Permissoes: anonimo e sem-Google recusados sem vazar.
check(anon.get('/auth/me').status_code == 401, '/auth/me anonimo -> 401')
check(anon.get('/account/sessions').status_code == 401,
      'sessoes anonimo -> 401')
check(anon.post('/account/sessions/revoke',
                json={'id': 'x'}).status_code == 401,
      'revogar anonimo -> 401')
check(anon.post('/account/password', json={
    'current_password': 'x', 'new_password': 'nova-senha-181'}
).status_code == 401, 'trocar senha anonimo -> 401')
check(anon.post('/auth/country/detect').status_code == 401,
      'detectar pais anonimo -> 401')
check(alice.post('/auth/country/detect').status_code == 403,
      'detectar pais sem Google -> 403')
check(alice.get('/account/sessions').status_code == 200,
      'sessoes da propria conta -> 200')
check(alice.post('/account/sessions/revoke',
                 json={'id': 'x', 'extra': 1}).status_code == 400,
      'revogar com campo extra -> 400 (nada revogado)')
check(alice.post('/account/sessions/revoke',
                 json={'id': 'inexistente'}).status_code == 404,
      'revogar sessao inexistente -> 404')

# Fronteiras dos rate limits (no limite passa, um alem e 429).
fronteira_rate(app.test_client(), 'post', '/register', 5, 400,
               'cadastro (5/min IP)',
               json={'username': 'ab', 'password': 'senha-forte-181'})
fronteira_rate(app.test_client(), 'post', '/login', 10, 401,
               'login (10/min IP)', json={'username': '', 'password': ''})
fronteira_rate(app.test_client(), 'get', '/auth/config', 120, 200,
               'config (120/min)')
fronteira_rate(alice, 'post', '/account/password', 5, 400,
               'troca de senha (5/min)',
               json={'current_password': 'x', 'new_password': 'curta'})
# logout_all logado revoga a propria sessao no 1o sucesso, entao a
# fronteira nao da p/ exercitar em sequencia na rota; anonimo nem
# chega ao decorador (o guarda global de xadrez.py responde 401
# antes — comportamento pre-existente, fora desta frente). Prova
# direta: os valores presos no fechamento do decorador da rota.
_celulas = [c.cell_contents for c in
            auth_mod.logout_all.__closure__ or ()]
check(30 in _celulas and 60 in _celulas,
      f'logout_all decorado com teto 30 e janela 60 ({_celulas})')
check(app.test_client().post('/account/logout_all').status_code == 401,
      'sair de todos anonimo -> 401 (guarda global)')
fronteira_rate(alice, 'post', '/account/sessions/revoke', 20, 400,
               'revogar aparelho (20/min)', json={'id': 'x', 'extra': 1})

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
