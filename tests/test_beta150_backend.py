"""Beta 150 (backend): reuso de token antigo revoga a familia
(500#28) e trilha de auditoria persistente sem PII (500#76).

Antes: predecessor rotacionado apresentado depois da graca so gerava
log (a familia seguia viva, inclusive o token atual roubado junto);
e os eventos de seguranca viviam so no log do processo, sem trilha
persistente consultavel depois de um incidente.
DATABASE_PATH=/tmp/b150back.db python3 tests/test_beta150_backend.py
"""
import hashlib
import os
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
import core.auth_sessions as A  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
alice = app.test_client()
bob = app.test_client()
for client, name in ((alice, 'alice150'), (bob, 'bob150')):
    check(client.post('/register', json={
        'username': name, 'password': 'senha-forte-150'}).status_code == 200,
        f'registro {name}')

db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def stamp(delta):
    return (datetime.now(timezone.utc).replace(tzinfo=None)
            + delta).strftime('%Y-%m-%d %H:%M:%S')


def family_rows(username, family):
    return db.execute(
        'SELECT COUNT(*) AS n FROM auth_sessions WHERE username = ? '
        'AND family_id = ?', (username, family)).fetchone()['n']


def events(name):
    try:
        return db.execute(
            'SELECT event, subject_hash, created_at FROM security_events '
            'WHERE event = ? ORDER BY id', (name,)).fetchall()
    except sqlite3.Error:
        return []


# --- 500#76: cadastro/login ja deixam trilha persistente, sem PII ---
check(len(events('register')) >= 2,
      'register persistido na trilha de auditoria (500#76)')
check(all('alice150' not in (r['subject_hash'] or '')
          and 'bob150' not in (r['subject_hash'] or '')
          for r in events('register')),
      'trilha sem nick em claro (so hash do sujeito) (500#76)')
check(alice.post('/login', json={'username': 'alice150',
                                 'password': 'errada-150'}).status_code == 401
      and len(events('login_failed')) >= 1,
      'login_failed persistido (500#76)')

# Evento fora da lista conhecida nao entra (sem texto livre/PII).
from core.audit import record_security_event  # noqa: E402
check(record_security_event('evento_inventado alice150') is False
      and not events('evento_inventado alice150'),
      'evento fora da allowlist recusado (500#76)')
check(record_security_event('login_success', username=b'\xff\xfe') is True
      and record_security_event('login_success', username=None) is True,
      'sujeito BLOB/ausente nao quebra a trilha (500#76)')

# Retencao: evento velho (>180 dias) sai na proxima gravacao.
db.execute("INSERT INTO security_events (event, subject_hash, created_at) "
           "VALUES ('logout', '', ?)", (stamp(timedelta(days=-200)),))
db.commit()
record_security_event('logout', username='alice150')
check(all(r['created_at'] > stamp(timedelta(days=-181))
          for r in events('logout')),
      'retencao de 180 dias poda evento velho (500#76)')

# --- 500#28: reuso recente (aba suspensa) nao derruba a familia ---
tok_old = A.issue_remember_token('alice150')
fam = db.execute(
    'SELECT family_id FROM auth_sessions WHERE token_hash = ?',
    (hashlib.sha256(tok_old.encode()).hexdigest(),)).fetchone()['family_id']
tok_new = A.issue_remember_token('alice150', family_id=fam)
A.rotate_remember_token(tok_old)
# Graca vencida ha 2 horas: possivel aba suspensa, so alerta.
db.execute("UPDATE auth_sessions SET expires_at = ?, rotated_at = ? "
           "WHERE token_hash = ?",
           (stamp(timedelta(hours=-2)), stamp(timedelta(hours=-2)),
            hashlib.sha256(tok_old.encode()).hexdigest()))
db.commit()
check(A.authenticate_remember_token(tok_old) is None,
      'predecessor vencido nao autentica (500#28)')
check(family_rows('alice150', fam) == 1
      and A.authenticate_remember_token(tok_new) == 'alice150',
      'reuso recente nao revoga a familia (aba suspensa) (500#28)')
check(len(events('token_reuse_suspected')) >= 1,
      'reuso recente gera alerta persistente (500#28/#76)')

# --- 500#28: reuso antigo (>24h da rotacao) revoga a familia ---
tok2_old = A.issue_remember_token('alice150')
fam2 = db.execute(
    'SELECT family_id FROM auth_sessions WHERE token_hash = ?',
    (hashlib.sha256(tok2_old.encode()).hexdigest(),)).fetchone()['family_id']
tok2_new = A.issue_remember_token('alice150', family_id=fam2)
tok_bob = A.issue_remember_token('bob150')
A.rotate_remember_token(tok2_old)
db.execute("UPDATE auth_sessions SET expires_at = ?, rotated_at = ? "
           "WHERE token_hash = ?",
           (stamp(timedelta(days=-2)), stamp(timedelta(days=-2)),
            hashlib.sha256(tok2_old.encode()).hexdigest()))
db.commit()
check(A.authenticate_remember_token(tok2_old) is None,
      'predecessor antigo nao autentica (500#28)')
check(family_rows('alice150', fam2) == 0
      and A.authenticate_remember_token(tok2_new) is None,
      'reuso antigo revoga a familia inteira (500#28)')
check(A.authenticate_remember_token(tok_bob) == 'bob150',
      'revogacao da familia nao derruba outra conta (500#28)')
check(len(events('token_reuse_family_revoked')) >= 1,
      'revogacao por reuso auditada (500#28/#76)')

# rotated_at corrompido (BLOB lixo) com predecessor vencido: fail-closed.
tok3_old = A.issue_remember_token('alice150')
fam3 = db.execute(
    'SELECT family_id FROM auth_sessions WHERE token_hash = ?',
    (hashlib.sha256(tok3_old.encode()).hexdigest(),)).fetchone()['family_id']
tok3_new = A.issue_remember_token('alice150', family_id=fam3)
A.rotate_remember_token(tok3_old)
db.execute("UPDATE auth_sessions SET expires_at = ?, rotated_at = ? "
           "WHERE token_hash = ?",
           (stamp(timedelta(hours=-1)), sqlite3.Binary(b'\xff\xfe lixo'),
            hashlib.sha256(tok3_old.encode()).hexdigest()))
db.commit()
check(A.authenticate_remember_token(tok3_old) is None
      and family_rows('alice150', fam3) == 0
      and A.authenticate_remember_token(tok3_new) is None,
      'rotated_at corrompido revoga a familia (fail-closed) (500#28)')

# Token normal vencido (sem rotacao) nao revoga familia nenhuma.
tok4 = A.issue_remember_token('bob150')
fam4 = db.execute(
    'SELECT family_id FROM auth_sessions WHERE token_hash = ?',
    (hashlib.sha256(tok4.encode()).hexdigest(),)).fetchone()['family_id']
tok4_new = A.issue_remember_token('bob150', family_id=fam4)
db.execute("UPDATE auth_sessions SET expires_at = ? WHERE token_hash = ?",
           (stamp(timedelta(days=-2)),
            hashlib.sha256(tok4.encode()).hexdigest()))
db.commit()
check(A.authenticate_remember_token(tok4) is None
      and A.authenticate_remember_token(tok4_new) == 'bob150',
      'token vencido sem rotacao nao revoga a familia (500#28)')

# Predecessor antigo com expires_at corrompido tambem revoga.
tok5_old = A.issue_remember_token('bob150')
fam5 = db.execute(
    'SELECT family_id FROM auth_sessions WHERE token_hash = ?',
    (hashlib.sha256(tok5_old.encode()).hexdigest(),)).fetchone()['family_id']
tok5_new = A.issue_remember_token('bob150', family_id=fam5)
A.rotate_remember_token(tok5_old)
db.execute("UPDATE auth_sessions SET expires_at = 'zzz', rotated_at = ? "
           "WHERE token_hash = ?",
           (stamp(timedelta(days=-2)),
            hashlib.sha256(tok5_old.encode()).hexdigest()))
db.commit()
check(A.authenticate_remember_token(tok5_old) is None
      and family_rows('bob150', fam5) == 0
      and A.authenticate_remember_token(tok5_new) is None,
      'predecessor antigo com validade corrompida revoga (500#28)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
