"""Beta 167 (frente backend) — 300#98: docstring de contrato/permissao
em TODAS as rotas Flask.

A auditoria achou 102 de 138 handlers de rota sem docstring (o item
falava em ~28, numero de quando a lista foi escrita; as rotas novas
das betas seguintes nasceram sem). Todas ganharam docstring curta em
portugues: contrato (o que faz/devolve) + marcador "Acesso:" com a
permissao conferida no gate real do handler. As 36 que ja tinham
docstring ganharam so a linha "Acesso:" ao final, para o marcador ser
uniforme e este teste poder exigi-lo de todas, sem lista de excecoes.

So docstrings: nenhum comportamento muda (provado na rodada comparando
a AST dos 5 arquivos com e sem docstrings). Este teste trava a regra:
rota nova sem docstring de contrato/permissao quebra a suite. Tambem
amostra respostas reais batendo com o acesso declarado (publico
responde anonimo; logado/admin recusa anonimo).

DATABASE_PATH=/tmp/beta167_backend.db python3 tests/test_beta167_backend.py
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta167_backend.db')
if os.environ['DATABASE_PATH'].startswith('/tmp/'):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(os.environ['DATABASE_PATH'] + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


# --- auditoria AST: toda rota com docstring + marcador Acesso: -------
# Varre o app principal e os blueprints (e core/, p/ rota futura nao
# nascer fora da regra). Handler de rota = funcao com decorador
# .route(...) (o projeto nao usa .get/.post nem add_url_rule; se um dia
# usar, o teste de contagem minima abaixo acusa a queda).
ROUTE_FILES = ['app.py', 'xadrez.py'] + [
    f'{base}/{name}'
    for base in ('blueprints', 'core')
    for name in sorted(os.listdir(os.path.join(ROOT, base)))
    if name.endswith('.py')
]
# Minimo por arquivo na Beta 167: rota apagada/movida sem atualizar o
# teste aparece aqui em vez de sumir da auditoria em silencio.
MIN_ROUTES = {
    'xadrez.py': 11,
    'blueprints/auth.py': 10,
    'blueprints/game.py': 23,
    'blueprints/social.py': 75,
    'blueprints/user.py': 19,
}
routes = []
for rel in ROUTE_FILES:
    tree = ast.parse(open(os.path.join(ROOT, rel), encoding='utf-8').read())
    found = 0
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        paths = [
            dec.args[0].value
            for dec in node.decorator_list
            if isinstance(dec, ast.Call)
            and isinstance(dec.func, ast.Attribute)
            and dec.func.attr == 'route'
            and dec.args and isinstance(dec.args[0], ast.Constant)
        ]
        if not paths:
            continue
        found += 1
        routes.append((rel, node.name, paths, ast.get_docstring(node) or ''))
    if rel in MIN_ROUTES:
        check(found >= MIN_ROUTES[rel],
              f'{rel}: {found} rotas (minimo {MIN_ROUTES[rel]})')

check(len(routes) >= 138, f'total de rotas auditadas: {len(routes)} (>= 138)')
sem_doc = [f'{rel}:{name}' for rel, name, _p, doc in routes if not doc.strip()]
check(not sem_doc, f'toda rota tem docstring nao vazia (sem: {sem_doc})')
sem_acesso = [f'{rel}:{name}' for rel, name, _p, doc in routes
              if 'Acesso:' not in doc]
check(not sem_acesso,
      f'toda docstring declara a permissao com "Acesso:" (sem: {sem_acesso})')
# Contrato alem do marcador: docstring so com "Acesso: ..." nao diz o
# que a rota faz. Exige texto antes do marcador.
sem_contrato = [f'{rel}:{name}' for rel, name, _p, doc in routes
                if len(doc.split('Acesso:')[0].strip()) < 10]
check(not sem_contrato,
      f'toda docstring tem contrato antes do Acesso: (sem: {sem_contrato})')
nomes = [name for _rel, name, _p, _d in routes]
check(len(nomes) == len(set(nomes)),
      'nomes de handler de rota unicos (endpoint Flask nao colide)')

# Cruzamento com a guarda global (xadrez.enforce_account_security):
# fora de PUBLIC_ENDPOINTS, anonimo recebe 401 antes do handler, entao
# nenhuma dessas rotas pode se declarar "Acesso: publico" (foi o erro
# que a primeira versao deste teste pegou em /shop/catalog e afins).
_xadrez = ast.parse(open(os.path.join(ROOT, 'xadrez.py'),
                         encoding='utf-8').read())
public_endpoints = set()
for node in _xadrez.body:
    if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == 'PUBLIC_ENDPOINTS'
            for t in node.targets):
        public_endpoints = {elt.value for elt in node.value.elts
                            if isinstance(elt, ast.Constant)}
check(len(public_endpoints) >= 20,
      f'PUBLIC_ENDPOINTS lido do xadrez.py: {len(public_endpoints)} endpoints')
_BP_PREFIX = {'blueprints/auth.py': 'auth.', 'blueprints/game.py': 'game.',
              'blueprints/social.py': 'social.',
              'blueprints/user.py': 'user.', 'xadrez.py': ''}
falso_publico = [
    f'{rel}:{name}' for rel, name, _p, doc in routes
    if _BP_PREFIX.get(rel, '') + name not in public_endpoints
    and 'acesso: publico' in doc.lower()
]
check(not falso_publico,
      f'rota fora de PUBLIC_ENDPOINTS nao se declara publica ({falso_publico})')

# --- amostra viva: o acesso declarado bate com a resposta ------------
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
client = app.test_client()

r = client.get('/health')
check(r.status_code == 200 and r.get_json().get('online') is True,
      f'/health publico responde 200 anonimo ({r.status_code})')
r = client.get('/auth/config')
check(r.status_code == 200 and 'google_enabled' in r.get_json(),
      f'/auth/config publico responde 200 anonimo ({r.status_code})')
r = client.get('/shop/catalog')
check(r.status_code == 401,
      f'/shop/catalog exige logado (guarda global): anonimo 401 ({r.status_code})')
r = client.get('/clubs/list')
check(r.status_code == 401,
      f'/clubs/list exige logado (guarda global): anonimo 401 ({r.status_code})')
r = client.get('/ranking/online')
check(r.status_code == 200,
      f'/ranking/online publico responde 200 anonimo ({r.status_code})')
r = client.get('/auth/me')
check(r.status_code == 401,
      f'/auth/me exige logado: anonimo recebe 401 ({r.status_code})')
r = client.get('/friends')
check(r.status_code == 401,
      f'/friends exige logado: anonimo recebe 401 ({r.status_code})')
r = client.get('/admin/message-reports')
check(r.status_code == 401,
      f'/admin/message-reports so admin: anonimo recebe 401 ({r.status_code})')
# Logado comum: catalogo abre, fila admin segue 404 (sem oraculo).
r = client.post('/register', json={'username': 'beta167doc',
                                   'password': 'Senha167!x'})
check(r.status_code in (200, 201),
      f'cadastro p/ amostra logada ({r.status_code})')
r = client.get('/shop/catalog')
check(r.status_code == 200 and 'items' in r.get_json(),
      f'/shop/catalog logado responde 200 ({r.status_code})')
r = client.get('/admin/message-reports')
check(r.status_code == 404,
      f'/admin/message-reports logado nao-admin recebe 404 ({r.status_code})')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
