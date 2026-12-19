"""Beta 154 (backend): fim do SELECT * no backend (MELHORIAS_300 #101).

Antes restavam 19 `SELECT *` em social.py (clubes x7, guerras x7,
enquetes x2, eventos, torneios, convites) e 1 `rr.*` no aceite de
revanche: toda coluna nova no schema entrava na linha lida sem
ninguem decidir. Agora cada tabela tem lista explicita unica
conferida contra o schema real (base + migracoes), como a de
partidas da Beta 153. Com isto nao sobra SELECT * nem alias.* em
blueprints/ ou core/.
DATABASE_PATH=/tmp/b154back.db python3 tests/test_beta154_backend.py
"""
import datetime
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b154back.db')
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
from core.security import hash_password  # noqa: E402
from blueprints.social import (  # noqa: E402
    _CLUB_ROW_COLUMNS, _CLUB_WAR_ROW_COLUMNS, _CLUB_POLL_ROW_COLUMNS,
    _CLUB_EVENT_ROW_COLUMNS, _CLUB_TOURNAMENT_ROW_COLUMNS,
    _CLUB_INVITE_ROW_COLUMNS)

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-154'
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row

# --- estatico: nenhum SELECT * / alias.* sobrou no backend ----------
for _dir in ('blueprints', 'core'):
    for _name in sorted(os.listdir(os.path.join(ROOT, _dir))):
        if not _name.endswith('.py'):
            continue
        _src = open(os.path.join(ROOT, _dir, _name),
                    encoding='utf-8').read()
        # Comentarios citando SELECT * nao sao consulta.
        _code = '\n'.join(
            line for line in _src.splitlines()
            if not line.lstrip().startswith('#'))
        check(not re.search(r'SELECT\s+(\*|[a-z_]+\.\*)', _code)
              and not re.search(r',\s*[a-z_]+\.\*\s*(,|FROM)', _code),
              f'nenhum SELECT * em {_dir}/{_name} (300#101)')

social_src = open(os.path.join(ROOT, 'blueprints', 'social.py'),
                  encoding='utf-8').read()
# Ciclo 4 (b) exato: sitios cresceram reusando as listas (bom).
for _const, _n in (('_CLUB_ROW_COLUMNS', 8), ('_CLUB_WAR_ROW_COLUMNS', 8),
                   ('_CLUB_POLL_ROW_COLUMNS', 3),
                   ('_CLUB_EVENT_ROW_COLUMNS', 2),
                   ('_CLUB_TOURNAMENT_ROW_COLUMNS', 2),
                   ('_CLUB_INVITE_ROW_COLUMNS', 1)):
    check(social_src.count('SELECT {%s} FROM' % _const) == _n,
          f'{_const} usado nos {_n} sitios (300#101)')

# --- cada lista e exatamente o schema (nem falta, nem sobra) --------
for _table, _cols in (
        ('clubs', _CLUB_ROW_COLUMNS), ('club_wars', _CLUB_WAR_ROW_COLUMNS),
        ('club_polls', _CLUB_POLL_ROW_COLUMNS),
        ('club_calendar_events', _CLUB_EVENT_ROW_COLUMNS),
        ('club_tournaments', _CLUB_TOURNAMENT_ROW_COLUMNS),
        ('club_invites', _CLUB_INVITE_ROW_COLUMNS)):
    cols = [c.strip() for c in _cols.split(',')]
    schema = [r['name'] for r in db.execute(
        'PRAGMA table_info(%s)' % _table)]
    check(sorted(cols) == sorted(schema) and len(cols) == len(set(cols)),
          f'lista == schema real de {_table} ({len(cols)} colunas) '
          '(300#101)')

# --- funcional: clube com enquete/evento/torneio/guerra -------------
for name in ('alice154', 'bob154', 'carol154', 'dave154'):
    db.execute(
        "INSERT INTO users (username, display_name, password, coins, "
        "rating, calibrated, is_admin) VALUES (?, ?, ?, 1000, 400, 1, 0)",
        (name, name, hash_password(PW)))
cur = db.execute(
    "INSERT INTO clubs (name, description, leader, privacy, "
    "password_hash, founder, invite_code, officer_notes, watchlist) "
    "VALUES ('Clube154', 'desc', 'alice154', 'public', 'hash-segredo', "
    "'alice154', 'CODIGO154X', 'nota-oficial', 'vigia154')")
club_id = cur.lastrowid
cur = db.execute(
    "INSERT INTO clubs (name, leader, privacy, founder) "
    "VALUES ('Rival154', 'dave154', 'public', 'dave154')")
rival_id = cur.lastrowid
for cid, user, role in ((club_id, 'alice154', 'leader'),
                        (rival_id, 'dave154', 'leader')):
    db.execute("INSERT INTO club_members (club_id, username, role) "
               "VALUES (?, ?, ?)", (cid, user, role))
db.execute("INSERT INTO club_polls (club_id, question, options, "
           "created_by) VALUES (?, 'Pergunta154?', '[\"Sim\", \"Nao\"]', "
           "'alice154')", (club_id,))
_soon = (datetime.datetime.now(datetime.timezone.utc)
         + datetime.timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S')
db.execute("INSERT INTO club_calendar_events (club_id, title, "
           "starts_at, created_by) VALUES (?, 'Evento154', ?, "
           "'alice154')", (club_id, _soon))
db.execute("INSERT INTO club_tournaments (club_id, name, starts_at, "
           "ends_at, created_by) VALUES (?, 'Torneio154', ?, ?, "
           "'alice154')", (club_id, _soon, _soon))
cur = db.execute("INSERT INTO club_wars (club_a, club_b, created_by) "
                 "VALUES (?, ?, 'dave154')", (rival_id, club_id))
war_id = cur.lastrowid
db.commit()


def login(name):
    client = app.test_client()
    resp = client.post('/login', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code)
    return client


alice, bob, carol = login('alice154'), login('bob154'), login('carol154')
r = alice.get(f'/clubs/{club_id}')
body = r.get_data(as_text=True)
check(r.status_code == 200 and 'Pergunta154?' in body
      and 'Evento154' in body and 'Torneio154' in body,
      f'detalhe traz enquete/evento/torneio ({r.status_code}) (300#101)')
check('hash-segredo' not in body and 'password_hash' not in body,
      'password_hash nao vaza no detalhe (300#101)')
check('nota-oficial' in body,
      'officer_notes segue visivel para a lideranca (300#101)')

# Coluna nova no schema NAO entra na linha sozinha (o ponto do #101):
# com SELECT * ela seria lida; com a lista, o detalhe nem a ve.
db.execute("ALTER TABLE clubs ADD COLUMN segredo154 TEXT DEFAULT 'x154'")
db.execute("ALTER TABLE club_wars ADD COLUMN segredo154 TEXT "
           "DEFAULT 'y154'")
db.commit()
r = alice.get(f'/clubs/{club_id}')
body = r.get_data(as_text=True)
check(r.status_code == 200 and 'x154' not in body
      and 'y154' not in body and 'segredo154' not in body,
      'coluna nova nao vaza no detalhe sem entrar na lista (300#101)')

# --- guerra: aceitar le a linha pela lista e ativa ------------------
r = alice.post(f'/clubs/{club_id}/wars/{war_id}/respond',
               json={'accept': True})
check(r.status_code == 200
      and db.execute("SELECT status FROM club_wars WHERE id = ?",
                     (war_id,)).fetchone()['status'] == 'active',
      f'aceitar guerra ativa ({r.status_code}) (300#101)')
r = bob.post(f'/clubs/{club_id}/wars/{war_id}/respond',
             json={'accept': True})
check(r.status_code in (403, 404),
      f'nao-oficial nao responde guerra ({r.status_code}) (300#101)')

# --- convite: aceitar entra; repetido e de terceiro caem no 404 -----
cur = db.execute("INSERT INTO club_invites (club_id, inviter, invitee) "
                 "VALUES (?, 'alice154', 'bob154')", (club_id,))
invite_id = cur.lastrowid
db.commit()
r = carol.post(f'/clubs/invites/{invite_id}/respond',
               json={'accept': True})
check(r.status_code == 404,
      f'terceiro nao aceita convite alheio ({r.status_code}) (300#101)')
r = bob.post(f'/clubs/invites/{invite_id}/respond', json={'accept': True})
check(r.status_code == 200 and db.execute(
    "SELECT 1 FROM club_members WHERE club_id = ? AND username = "
    "'bob154'", (club_id,)).fetchone(),
    f'aceitar convite entra no clube ({r.status_code}) (300#101)')
r = bob.post(f'/clubs/invites/{invite_id}/respond', json={'accept': True})
check(r.status_code == 404,
      f'convite repetido e 404 ({r.status_code}) (300#101)')

# --- entrar pelo codigo (le clubs pela lista) -----------------------
r = carol.post('/clubs/join-by-code', json={'code': 'codigo154x'})
check(r.status_code == 200 and db.execute(
    "SELECT 1 FROM club_members WHERE club_id = ? AND username = "
    "'carol154'", (club_id,)).fetchone(),
    f'join-by-code entra ({r.status_code}) (300#101)')
r = carol.post('/clubs/join-by-code', json={'code': 'NAOEXISTE154'})
check(r.status_code == 404,
      f'codigo invalido e 404 ({r.status_code}) (300#101)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
