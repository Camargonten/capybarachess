"""Beta 151 (backend): ADMIN_USERS nao concede admin retroativo
(500#81) e promos escassas sem texto puro no fonte (500#134).

Antes (81): estar em ADMIN_USERS concedia admin a qualquer conta
existente com o nick, para sempre — nick registrado por outra
pessoa herdava admin ao entrar na lista, excluir/recadastrar o
nick devolvia admin e is_admin=0 no banco nao revogava. Agora a
migracao de boot grava is_admin=1 em quem ja era admin pela lista
(uma unica vez) e a coluna passa a mandar sozinha.

Antes (134): os codigos escassos (40 e 4 usos globais) estavam em
texto puro em core/constants.py e promo_redemptions guardava o
codigo em claro. Agora o fonte tem so o SHA-256, o resgate grava
hash, linha legada migra no boot e env rotaciona o codigo aceito
sem rearmar limites. Nenhum codigo real aparece neste teste.
DATABASE_PATH=/tmp/b151back.db python3 tests/test_beta152_backend.py
"""
import os
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b151back.db')
# Lista do ambiente ANTES de importar o app (config le no import).
os.environ['ADMIN_USERS'] = 'chefao151,segundo151,reservado151'
os.environ.pop('ADM_PROMO_CODE', None)
os.environ.pop('PROMO_CODE_BONUS_CAPIVARA', None)
os.environ.pop('PROMO_CODE_NATAL', None)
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


from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.security import hash_password  # noqa: E402
from core import constants as C  # noqa: E402
from blueprints.auth import is_user_admin  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-151'
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def insert_user(name, is_admin=0):
    db.execute(
        "INSERT INTO users (username, display_name, password, coins, "
        "rating, calibrated, is_admin) VALUES (?, ?, ?, 100, 400, 1, ?)",
        (name, name, hash_password(PW), is_admin))
    db.commit()


def flag(name):
    row = db.execute(
        "SELECT is_admin FROM users WHERE username = ?",
        (name,)).fetchone()
    return row['is_admin'] if row else None


def login(name):
    client = app.test_client()
    resp = client.post('/login', json={'username': name, 'password': PW})
    return client, resp


# --- 500#81: migracao unica preserva quem ja era admin pela lista --
# Simula o upgrade: contas existem, marcador ainda nao gravado.
insert_user('chefao151')   # na lista, is_admin=0 (admin so pelo env)
insert_user('comum151')    # fora da lista
db.execute("DELETE FROM schema_migrations "
           "WHERE version = 'admin_users_env_to_flag_v1'")
db.commit()
init_db()
check(flag('chefao151') == 1,
      'migracao grava is_admin=1 em quem era admin pela lista (500#81)')
check(flag('comum151') == 0,
      'migracao nao da admin a quem esta fora da lista (500#81)')
check(db.execute("SELECT 1 FROM schema_migrations WHERE version = "
                 "'admin_users_env_to_flag_v1'").fetchone() is not None,
      'marcador da migracao gravado (uma unica vez) (500#81)')

# Conta com nick da lista criada DEPOIS da migracao nao herda admin.
insert_user('segundo151')
init_db()  # boot seguinte nao re-concede
check(flag('segundo151') == 0 and is_user_admin('segundo151') is False,
      'nick da lista apos a migracao nao vira admin (500#81)')
check(is_user_admin('chefao151') is True,
      'admin migrado segue admin pela coluna (500#81)')

chefao, resp = login('chefao151')
check(resp.status_code == 200
      and (chefao.get('/auth/me').get_json() or {}).get('is_admin') is True,
      'payload /auth/me do admin migrado diz admin (500#81)')
segundo, resp = login('segundo151')
check(resp.status_code == 200
      and (segundo.get('/auth/me').get_json() or {}).get('is_admin') is False,
      'payload /auth/me de nick da lista sem flag diz nao-admin (500#81)')

# Revogar no banco agora revoga de verdade (env nao ressuscita).
db.execute("UPDATE users SET is_admin = 0 WHERE username = 'chefao151'")
db.commit()
check(is_user_admin('chefao151') is False,
      'is_admin=0 revoga mesmo com nick em ADMIN_USERS (500#81)')
db.execute("UPDATE users SET is_admin = 1 WHERE username = 'chefao151'")
db.commit()

# Nick da lista segue reservado no cadastro (anti-imitacao do dono).
check(app.test_client().post('/register', json={
    'username': 'reservado151', 'password': PW}).status_code == 400,
    'cadastro com nick de ADMIN_USERS segue recusado (500#81)')

# Dado corrompido na coluna nao vira admin; BLOB '1' segue admin.
db.execute("UPDATE users SET is_admin = 'lixo' WHERE username = 'comum151'")
db.commit()
check(is_user_admin('comum151') is False,
      'is_admin corrompido nao e admin (500#81)')
db.execute("UPDATE users SET is_admin = CAST('1' AS BLOB) "
           "WHERE username = 'comum151'")
db.commit()
check(is_user_admin('comum151') is True,
      'is_admin BLOB 1 segue admin (regressao) (500#81)')
db.execute("UPDATE users SET is_admin = 0 WHERE username = 'comum151'")
db.commit()

# Reset da propria conta nao tranca o dono fora do admin.
resp = chefao.post('/account/reset', json={
    'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(resp.status_code == 200 and flag('chefao151') == 1,
      'reset preserva is_admin do dono (500#81)')

# Excluir e recadastrar o mesmo nick nao devolve admin pelo env.
db.execute("DELETE FROM users WHERE username = 'chefao151'")
db.commit()
insert_user('chefao151')
check(is_user_admin('chefao151') is False,
      'excluir/recadastrar nick da lista nao devolve admin (500#81)')

# --- 500#134: promos escassas so por hash, resgate igual ------------
check(len(C.PROMO_CODES) == 2
      and all(k.startswith('sha256:') and len(k) == 71
              for k in C.PROMO_CODES),
      'PROMO_CODES escassas chaveadas so por hash (500#134)')
check(sorted(cfg['amount'] for cfg in C.PROMO_CODES.values()) == [100, 1000]
      and sorted(cfg['max_global_uses']
                 for cfg in C.PROMO_CODES.values()) == [4, 40],
      'regras das escassas intactas (100/40 usos, 1000/4 usos) (500#134)')
check(C.find_promo_code('codigo-que-nao-existe-151') is None
      and C.find_promo_code('') is None
      and C.find_promo_code(None) is None,
      'codigo errado/vazio nao casa (500#134)')

# Fluxo completo com promo injetada no mesmo formato das escassas
# (chave de armazenamento = hash): resgate grava hash, nao o codigo.
for name in ('promoA151', 'promoB151', 'promoC151'):
    insert_user(name)
_storage = C.promo_storage_key('teste151escasso')
C.PROMO_CODES['teste151escasso'] = {
    'type': 'coins', 'amount': 7, 'max_global_uses': 2,
    'admin_only': False, '_storage_key': _storage}
# Linha legada em texto puro (pre-Beta 151) de outra conta: conta no
# limite global e migra para hash no boot.
db.execute("INSERT INTO promo_redemptions (code, username) "
           "VALUES ('teste151escasso', 'legado151')")
db.commit()
init_db()
rows = db.execute("SELECT code, username FROM promo_redemptions "
                  "WHERE username = 'legado151'").fetchall()
check(len(rows) == 1 and rows[0]['code'] == _storage,
      'resgate legado em texto puro migra para hash no boot (500#134)')

promo_a, _ = login('promoA151')
resp = promo_a.post('/redeem_promo', json={'code': 'teste151escasso'})
check(resp.status_code == 200
      and (resp.get_json() or {}).get('coins') == 107,
      'resgate legitimo credita como antes (500#134)')
stored = db.execute("SELECT code FROM promo_redemptions "
                    "WHERE username = 'promoA151'").fetchone()
check(stored is not None and stored['code'] == _storage
      and 'teste151escasso' not in stored['code'],
      'resgate grava hash, nunca o codigo em claro (500#134)')
check(promo_a.post('/redeem_promo',
                   json={'code': 'teste151escasso'}).status_code == 400,
      'segundo resgate na mesma conta recusado (500#134)')
promo_b, _ = login('promoB151')
check(promo_b.post('/redeem_promo',
                   json={'code': 'teste151escasso'}).status_code == 400,
      'limite global conta legado migrado + resgate novo (500#134)')

# Linha legada ainda nao migrada (texto puro) tambem barra re-resgate
# e conta no global, mesmo sem passar pelo boot.
C.PROMO_CODES['teste151legado'] = {
    'type': 'coins', 'amount': 3, 'max_global_uses': 1,
    'admin_only': False,
    '_storage_key': C.promo_storage_key('teste151legado')}
db.execute("INSERT INTO promo_redemptions (code, username) "
           "VALUES (CAST('teste151legado' AS BLOB), 'promoC151')")
db.commit()
promo_c, _ = login('promoC151')
check(promo_c.post('/redeem_promo',
                   json={'code': 'teste151legado'}).status_code == 400,
      'linha legada BLOB em claro barra re-resgate (500#134)')
del C.PROMO_CODES['teste151escasso'], C.PROMO_CODES['teste151legado']

# Rotacao por env (subprocesso, env propria): codigo novo vale,
# armazenamento continua na chave legada (limite nao rearma).
_bonus_storage = [k for k, cfg in C.PROMO_CODES.items()
                  if cfg['amount'] == 100][0]


def run_constants(extra_env, snippet):
    env = dict(os.environ, DATABASE_PATH='/tmp/b151-sub.db', **extra_env)
    out = subprocess.run([sys.executable, '-c', snippet],
                         capture_output=True, text=True, cwd=ROOT, env=env)
    return out.stdout.strip()


out = run_constants(
    {'PROMO_CODE_BONUS_CAPIVARA': 'rotacao-teste-151-x'},
    "from core.constants import find_promo_code; "
    "f = find_promo_code('rotacao-teste-151-x'); "
    f"print(bool(f) and f[1]['amount'] == 100 "
    f"and f[0] == {_bonus_storage!r})")
check(out == 'True',
      'env rotaciona codigo aceito mantendo a chave/limite (500#134)')
out = run_constants(
    {'PROMO_CODE_BONUS_CAPIVARA': 'curto151'},
    "from core.constants import find_promo_code, PROMO_CODES, "
    "_PROMO_BY_ACCEPTED_HASH; "
    "print(find_promo_code('curto151') is None "
    "and set(_PROMO_BY_ACCEPTED_HASH) == set(PROMO_CODES))")
check(out == 'True',
      'env de rotacao curta recusada, codigo atual segue (500#134)')
out = run_constants(
    {'ADM_PROMO_CODE': 'adm-teste-longo-151'},
    "from core.constants import find_promo_code; "
    "f = find_promo_code('adm-teste-longo-151'); "
    "print(bool(f) and f[1]['type'] == 'unlock_all' "
    "and f[0].startswith('sha256:') "
    "and 'adm-teste-longo-151' not in f[0])")
check(out == 'True',
      'ADM do ambiente resgata gravando so hash (500#134)')
out = run_constants(
    {'ADM_PROMO_CODE': 'rotacao-teste-151-x',
     'PROMO_CODE_BONUS_CAPIVARA': 'rotacao-teste-151-x'},
    "from core.constants import PROMO_CODES; "
    "print(all(cfg['type'] != 'unlock_all' "
    "for cfg in PROMO_CODES.values()))")
check(out == 'True',
      'ADM colidindo com promo rotacionada nao ativa unlock (500#134)')

# --- 500#222 (parcial): semantica da transacao documentada ---------
# Excecao dentro do with desfaz a escrita; retorno normal commita
# (expiracoes/auditoria em resposta de erro dependem disso — a
# auditoria da Beta 151 nao achou escrita parcial nova p/ corrigir).
try:
    with get_db() as conn:
        conn.execute("INSERT INTO server_state (key, value) "
                     "VALUES ('b151-rollback', 'x')")
        raise RuntimeError('falha simulada')
except RuntimeError:
    pass
check(db.execute("SELECT 1 FROM server_state "
                 "WHERE key = 'b151-rollback'").fetchone() is None,
      'excecao no with get_db desfaz escrita anterior (500#222)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
