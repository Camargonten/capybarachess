"""Beta 160 (backend): codigo de convite de clube expira e tem
teto de usos (MELHORIAS_500 #225, fecha o item).

Decisao de UX (regra do Gabriel 2026-12-11 23:06, decidir pelo
mais logico): validade de 30 dias (mesmo prazo do convite direto
pendente) e 50 usos (= max_members padrao); clube maior gira o
codigo e recomeca o ciclo. Codigo legado ganha carencia: carimbo
no boot (migracao) ou no 1o uso, nunca expira de surpresa.
Expirado/esgotado/corrompido responde igual a codigo inexistente
(404 generico ja traduzido, sem oraculo novo); uso so e consumido
na entrada que deu certo, na mesma transacao da insercao.
DATABASE_PATH=/tmp/b160back.db python3 tests/test_beta162_backend.py
"""
import datetime
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b160back.db')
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
from blueprints.social import (  # noqa: E402
    CLUB_INVITE_CODE_MAX_USES, CLUB_INVITE_CODE_TTL_DAYS,
    _CLUB_ROW_COLUMNS, _club_invite_code_state,
    _club_invite_code_uses_remaining)

app = install(create_app())
app.config['TESTING'] = True
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row

check(CLUB_INVITE_CODE_TTL_DAYS == 30, 'validade de 30 dias (500#225)')
check(CLUB_INVITE_CODE_MAX_USES == 50, 'teto de 50 usos (500#225)')
_cols = {r['name'] for r in db.execute('PRAGMA table_info(clubs)')}
check({'invite_code_created_at', 'invite_code_uses'} <= _cols,
      'colunas de validade/usos migradas (500#225)')
check('invite_code_created_at' in _CLUB_ROW_COLUMNS
      and 'invite_code_uses' in _CLUB_ROW_COLUMNS,
      'lista explicita de colunas acompanha o schema (300#101)')

# --- helper puro: bordas e dados corrompidos -------------------------
NOW = datetime.datetime(2026, 12, 11, 12, 0, 0)


def stamp(days_ago):
    return (NOW - datetime.timedelta(days=days_ago)).strftime(
        '%Y-%m-%d %H:%M:%S')


def state(created, uses):
    return _club_invite_code_state(
        {'invite_code_created_at': created, 'invite_code_uses': uses},
        now=NOW)


check(state(stamp(0), 0)[0], 'codigo novo vale')
check(state(stamp(29), 49)[0], '29 dias e 49 usos ainda vale')
check(not state(stamp(30), 0)[0], 'exatamente 30 dias expira')
check(not state(stamp(31), 0)[0], '31 dias expira')
check(not state(stamp(0), 50)[0], '50 usos esgota')
check(state(None, None)[0], 'legado sem carimbo/contador vale (carencia)')
check(state('', 0)[0], 'carimbo vazio legado vale (carencia)')
check(not state('lixo', 0)[0], 'carimbo podre nao vale (fail-closed)')
check(state(stamp(1).encode(), 0)[0], 'carimbo BLOB valido vale')
check(not state(b'\xff\xfe', 0)[0], 'carimbo BLOB podre nao vale')
check(not state(stamp(-2), 0)[0], 'carimbo futuro alem da folga nao vale')
check(state(stamp(-0.5), 0)[0], 'folga de relogio de ate 1 dia vale')
check(not state(stamp(0), 'abc')[0], 'contador podre nao vale')
check(not state(stamp(0), -1)[0], 'contador negativo nao vale')
check(not state(stamp(0), float('nan'))[0], 'contador NaN nao vale')
check(state(stamp(0), '49')[0], 'contador texto numerico legado vale')
check(_club_invite_code_uses_remaining(
    {'invite_code_uses': 'abc'}) == 0, 'restantes de contador podre = 0')
check(_club_invite_code_uses_remaining(
    {'invite_code_uses': None}) == 50, 'restantes legado = 50')

# --- rota: entrada, consumo, expiracao, teto, rotacao ----------------
clients = {}
for name in ('alice160', 'bob160', 'carol160', 'dave160', 'erin160'):
    c = app.test_client()
    check(c.post('/register', json={
        'username': name, 'password': 'senha-forte-160'}).status_code == 200,
        f'registro {name}')
    clients[name] = c
alice, bob, carol, dave, erin = (
    clients[n] for n in ('alice160', 'bob160', 'carol160',
                         'dave160', 'erin160'))


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def club_row(cid):
    return db.execute(
        'SELECT invite_code, invite_code_created_at, invite_code_uses '
        'FROM clubs WHERE id = ?', (cid,)).fetchone()


def make_club(name, code, created, uses):
    cur = db.execute(
        "INSERT INTO clubs (name, leader, privacy, member_count, founder, "
        "invite_code, invite_code_created_at, invite_code_uses) "
        "VALUES (?, 'alice160', 'public', 1, 'alice160', ?, ?, ?)",
        (name, code, created, uses))
    cid = cur.lastrowid
    db.execute("INSERT INTO club_members (club_id, username, role) "
               "VALUES (?, 'alice160', 'leader')", (cid,))
    db.commit()
    return cid


_now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def ago(days):
    return (_now - datetime.timedelta(days=days)).strftime(
        '%Y-%m-%d %H:%M:%S')


cid = make_club('Clube160', 'CODIGO160A', ago(1), 0)
r = bob.post('/clubs/join-by-code', json={'code': 'codigo160a'})
check(r.status_code == 200, f'entrada com codigo valido ({r.status_code})')
check(club_row(cid)['invite_code_uses'] == 1, 'uso consumido na entrada')
check(club_row(cid)['invite_code_created_at'] == ago(1),
      'carimbo original preservado no uso')
r = bob.post('/clubs/join-by-code', json={'code': 'CODIGO160A'})
check(r.status_code == 400, 'ja-membro nao entra de novo')
check(club_row(cid)['invite_code_uses'] == 1,
      'entrada recusada nao consome uso')

r_none = carol.post('/clubs/join-by-code', json={'code': 'NAOEXISTE160'})
cid_exp = make_club('Clube160Exp', 'CODIGO160B', ago(31), 0)
r_exp = carol.post('/clubs/join-by-code', json={'code': 'CODIGO160B'})
check(r_exp.status_code == 404
      and r_exp.get_json() == r_none.get_json(),
      'expirado responde igual a inexistente (sem oraculo)')
check(not db.execute("SELECT 1 FROM club_members WHERE club_id = ? "
                     "AND username = 'carol160'", (cid_exp,)).fetchone(),
      'expirado nao cria membro')

cid_full = make_club('Clube160Full', 'CODIGO160C', ago(1), 50)
r_full = dave.post('/clubs/join-by-code', json={'code': 'CODIGO160C'})
check(r_full.status_code == 404
      and r_full.get_json() == r_none.get_json(),
      'esgotado responde igual a inexistente (sem oraculo)')

cid_leg = make_club('Clube160Leg', 'CODIGO160D', None, 0)
r = erin.post('/clubs/join-by-code', json={'code': 'CODIGO160D'})
check(r.status_code == 200, 'legado sem carimbo entra (carencia)')
_row = club_row(cid_leg)
check(_row['invite_code_created_at'] and _row['invite_code_uses'] == 1,
      '1o uso legado carimba e conta')

# oficial ve vencimento/restantes; nao-membro nao ve nada
r = alice.get(f'/clubs/{cid}')
_extra = r.get_json()['extra']
check(_extra['invite_code'] == 'CODIGO160A'
      and _extra['invite_code_expires_at']
      and _extra['invite_code_uses_remaining'] == 49,
      'oficial ve vencimento e usos restantes')
r = carol.get(f'/clubs/{cid}')
_extra = r.get_json()['extra']
check(_extra['invite_code'] is None
      and _extra['invite_code_expires_at'] is None
      and _extra['invite_code_uses_remaining'] is None,
      'nao-oficial nao ve codigo nem validade')

# girar recomeca o ciclo; codigo velho morre
ex("UPDATE clubs SET invite_code_uses = 50 WHERE id = ?", (cid,))
r = alice.post(f'/clubs/{cid}/invite-code/rotate', json={})
_body = r.get_json()
check(r.status_code == 200 and _body['invite_code'] != 'CODIGO160A'
      and _body['invite_code_expires_at']
      and _body['invite_code_max_uses'] == 50,
      'rotacao devolve codigo novo com validade/teto')
_row = club_row(cid)
check(_row['invite_code_uses'] == 0 and _row['invite_code_created_at'],
      'rotacao zera usos e recarimba')
r = carol.post('/clubs/join-by-code', json={'code': 'CODIGO160A'})
check(r.status_code == 404, 'codigo velho nao entra apos rotacao')
r = carol.post('/clubs/join-by-code', json={'code': _body['invite_code']})
check(r.status_code == 200, 'codigo novo entra apos rotacao')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('tudo ok')
