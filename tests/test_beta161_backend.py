"""Beta 161 (backend): colider sem poder estrutural/interno nas
settings do clube (MELHORIAS_500 #277) e antifarm de par na
liquidacao online (MELHORIAS_500 #140).

Decisoes de UX (regra do Gabriel 2026-12-11 23:06):
- #277: colider e moderacao do dia a dia (textos publicos, sigla,
  brasao, cor, destaque, meta semanal). Notas internas, lista de
  observacao, rating minimo, teto de membros e recrutamento so
  lider/vice muda (privacidade/senha ja eram assim). Reenviar o
  valor atual, como o cliente faz, nao trava o salvar.
- #140: revanche legitima nao e punida de cara — 3 liquidacoes
  do par em 24h valem integral, 4a-6a metade, 7a+ um quarto,
  para os dois lados (espelha as moedas da Beta 140). A partida
  segue contando na calibracao 2.
DATABASE_PATH=/tmp/b161back.db python3 tests/test_beta162_backend.py
"""
import datetime
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b161back.db')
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
from core import rating as rating_mod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row

# --- #140 helper puro: bordas ---------------------------------------
check(rating_mod._pair_rating_factor(0) == 1.0, 'par novo integral')
check(rating_mod._pair_rating_factor(2) == 1.0, '3a do par integral')
check(rating_mod._pair_rating_factor(3) == 0.5, '4a do par metade')
check(rating_mod._pair_rating_factor(5) == 0.5, '6a do par metade')
check(rating_mod._pair_rating_factor(6) == 0.25, '7a do par um quarto')
check(rating_mod._pair_rating_factor(99) == 0.25, 'farm longo um quarto')
check(rating_mod._pair_rating_factor(-3) == 1.0, 'contagem negativa saneada')
check(rating_mod._pair_rating_factor('lixo') == 1.0, 'contagem podre saneada')
check(rating_mod._pair_rating_factor(None) == 1.0, 'contagem None saneada')

# --- usuarios ---------------------------------------------------------
clients = {}
for name in ('lider161', 'vice161', 'colider161', 'membro161',
             'ana161', 'bia161', 'caio161', 'duda161'):
    limiter._requests.clear()
    c = app.test_client()
    check(c.post('/register', json={
        'username': name, 'password': 'senha-forte-161'}).status_code == 200,
        f'registro {name}')
    clients[name] = c
limiter._requests.clear()


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


# --- #277: settings do clube ------------------------------------------
cur = db.execute(
    "INSERT INTO clubs (name, leader, privacy, member_count, founder, "
    "officer_notes, watchlist, min_rating, max_members, recruiting_open) "
    "VALUES ('Clube161', 'lider161', 'public', 4, 'lider161', "
    "'nota interna', 'vigia161', 800, 50, 1)")
cid = cur.lastrowid
for user, role in (('lider161', 'leader'), ('vice161', 'vice'),
                   ('colider161', 'coleader'), ('membro161', 'member')):
    db.execute("INSERT INTO club_members (club_id, username, role) "
               "VALUES (?, ?, ?)", (cid, user, role))
db.commit()
colider = clients['colider161']
vice = clients['vice161']
lider = clients['lider161']


def club_field(field):
    return db.execute(
        f'SELECT {field} FROM clubs WHERE id = ?', (cid,)).fetchone()[0]


# colider: dia a dia segue livre
r = colider.post(f'/clubs/{cid}/settings',
                 json={'announcement': 'Treino sabado', 'tag': 'C161',
                       'weekly_goal': 5})
check(r.status_code == 200, f'colider edita dia a dia ({r.status_code})')
check(club_field('announcement') == 'Treino sabado', 'anuncio gravado')

# colider: interno/estrutural barrado, nada grava (nem o anuncio junto)
for payload, label in (
        ({'officer_notes': ''}, 'apagar notas internas'),
        ({'officer_notes': 'outra nota'}, 'reescrever notas internas'),
        ({'watchlist': ''}, 'apagar lista de observacao'),
        ({'min_rating': 0}, 'baixar rating minimo'),
        ({'max_members': 10}, 'reduzir teto de membros'),
        ({'recruiting_open': False}, 'fechar recrutamento'),
        ({'announcement': 'Nao grava', 'min_rating': 0},
         'pacote misto nao grava nada')):
    limiter._requests.clear()
    r = colider.post(f'/clubs/{cid}/settings', json=payload)
    check(r.status_code == 403, f'colider nao pode {label} ({r.status_code})')
check(club_field('officer_notes') == 'nota interna', 'notas intactas')
check(club_field('watchlist') == 'vigia161', 'watchlist intacta')
check(club_field('min_rating') == 800, 'rating minimo intacto')
check(club_field('max_members') == 50, 'teto intacto')
check(club_field('recruiting_open') == 1, 'recrutamento intacto')
check(club_field('announcement') == 'Treino sabado',
      'anuncio do pacote misto nao gravou')

# colider reenviando tudo atual (formulario inteiro) salva o resto
limiter._requests.clear()
r = colider.post(f'/clubs/{cid}/settings', json={
    'announcement': 'Treino domingo', 'officer_notes': 'nota interna',
    'watchlist': 'vigia161', 'min_rating': 800, 'max_members': 50,
    'recruiting_open': True, 'privacy': 'public'})
check(r.status_code == 200,
      f'colider reenviando atuais salva ({r.status_code})')
check(club_field('announcement') == 'Treino domingo', 'anuncio novo gravado')

# vice e lider mudam o sensivel normalmente
limiter._requests.clear()
r = vice.post(f'/clubs/{cid}/settings',
              json={'officer_notes': 'nota do vice', 'min_rating': 900,
                    'recruiting_open': False})
check(r.status_code == 200, f'vice muda sensivel ({r.status_code})')
check(club_field('officer_notes') == 'nota do vice'
      and club_field('min_rating') == 900
      and club_field('recruiting_open') == 0, 'sensivel do vice gravado')
limiter._requests.clear()
r = lider.post(f'/clubs/{cid}/settings', json={'max_members': 40})
check(r.status_code == 200 and club_field('max_members') == 40,
      'lider reduz teto')

# membro comum segue fora; terceiro nao-membro idem (sem oraculo novo)
limiter._requests.clear()
r = clients['membro161'].post(f'/clubs/{cid}/settings',
                              json={'announcement': 'oi'})
check(r.status_code == 403, 'membro comum nao edita settings')
limiter._requests.clear()
r = clients['ana161'].post(f'/clubs/{cid}/settings',
                           json={'announcement': 'oi'})
check(r.status_code == 403, 'nao-membro nao edita settings')

# --- #140: liquidacao online com antifarm de par -----------------------
# FIDE (calib2 completo), ratings iguais: delta cheio seria +-10.
ex("UPDATE users SET rating = 1000, calib2_games = 10 "
   "WHERE username IN ('ana161', 'bia161', 'caio161', 'duda161')")


def make_game(gid, white, black):
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner) VALUES (?, ?, ?, ?, 'pvp', "
       "'resigned', 'white')", (gid, white, black, white))


def prior_settlement(gid, white, black, created_at):
    make_game(gid, white, black)
    for user in (white, black):
        ex("INSERT INTO game_rating_results (game_id, username, kind, "
           "old_rating, new_rating, delta, phase, created_at) "
           "VALUES (?, ?, 'online', 1000, 1010, 10, 'fide', ?)",
           (gid, user, created_at))


def settle(gid, white, black, winner='white'):
    make_game(gid, white, black)
    with get_db() as conn:
        conn.execute('BEGIN IMMEDIATE')
        rating_mod.settle_pvp_ratings(conn, gid, white, black, winner)


def user_rating(name):
    return db.execute('SELECT rating FROM users WHERE username = ?',
                      (name,)).fetchone()[0]


_now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def stamp(**delta):
    return (_now + datetime.timedelta(**delta)).strftime('%Y-%m-%d %H:%M:%S')


# par sem historico: integral
settle('g161a', 'ana161', 'bia161')
check(user_rating('ana161') == 1010 and user_rating('bia161') == 990,
      'par novo liquida integral (+-10)')

# 3 anteriores em 24h (cor trocada conta): 4a vale metade, simetrico.
# ana/bia ja tem 1 (g161a); soma mais 2 com cores trocadas.
ex("UPDATE users SET rating = 1000 WHERE username IN ('ana161', 'bia161')"); ex("UPDATE online_profiles SET rating = 1000, calib2_games = 99 WHERE username IN ('ana161', 'bia161')")
prior_settlement('g161p1', 'bia161', 'ana161', stamp(hours=-2))
prior_settlement('g161p2', 'ana161', 'bia161', stamp(hours=-1))
settle('g161b', 'ana161', 'bia161')
check(user_rating('ana161') == 1005 and user_rating('bia161') == 995,
      '4a do par em 24h vale metade (+-5)')

# 6+ anteriores: um quarto (delta 10 -> 3 pelo arredondamento)
ex("UPDATE users SET rating = 1000 WHERE username IN ('ana161', 'bia161')"); ex("UPDATE online_profiles SET rating = 1000, calib2_games = 99 WHERE username IN ('ana161', 'bia161')")
for i in range(3):
    prior_settlement(f'g161q{i}', 'ana161', 'bia161', stamp(minutes=-30))
settle('g161c', 'bia161', 'ana161')  # bia de brancas vence
check(user_rating('bia161') == 1003 and user_rating('ana161') == 997,
      '7a+ do par vale um quarto (+-3)')

# retry da mesma partida nao liquida de novo
settle_retry_before = (user_rating('ana161'), user_rating('bia161'))
with get_db() as conn:
    conn.execute('BEGIN IMMEDIATE')
    rating_mod.settle_pvp_ratings(conn, 'g161c', 'bia161', 'ana161', 'white')
check((user_rating('ana161'), user_rating('bia161')) == settle_retry_before,
      'retry nao liquida duplicado')

# historico velho (>24h) nao conta: par volta ao integral
for i in range(6):
    prior_settlement(f'g161old{i}', 'caio161', 'duda161', stamp(days=-2))
settle('g161d', 'caio161', 'duda161')
check(user_rating('caio161') == 1010 and user_rating('duda161') == 990,
      'par com historico velho volta ao integral')

# carimbo podre/futuro conta como recente (fail-closed)
ex("UPDATE users SET rating = 1000 WHERE username IN ('caio161', 'duda161')"); ex("UPDATE online_profiles SET rating = 1000, calib2_games = 99 WHERE username IN ('caio161', 'duda161')")
for i, when in enumerate(('lixo', stamp(days=3), None)):
    prior_settlement(f'g161bad{i}', 'caio161', 'duda161', when)
settle('g161e', 'caio161', 'duda161')
check(user_rating('caio161') == 1005 and user_rating('duda161') == 995,
      'carimbo podre/futuro/NULL conta no antifarm (metade)')

# outro adversario nao herda o historico do par
ex("UPDATE users SET rating = 1000 WHERE username IN ('ana161', 'caio161')"); ex("UPDATE online_profiles SET rating = 1000, calib2_games = 99 WHERE username IN ('ana161', 'caio161')")
settle('g161f', 'ana161', 'caio161')
check(user_rating('ana161') == 1010 and user_rating('caio161') == 990,
      'adversario diferente liquida integral')

# registro em BLOB conta igual (farm nao escapa pelo BLOB):
# ana/caio tem 1 liquidacao em texto (g161f); +2 em BLOB = 3,
# entao a proxima vale metade.
for i in range(2):
    gid = f'g161blob{i}'
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner) VALUES (?, ?, ?, ?, 'pvp', "
       "'resigned', 'white')",
       (gid.encode(), b'ana161', b'caio161', b'ana161'))
    for user in (b'ana161', b'caio161'):
        ex("INSERT INTO game_rating_results (game_id, username, kind, "
           "old_rating, new_rating, delta, phase, created_at) "
           "VALUES (?, ?, ?, 1000, 1010, 10, 'fide', ?)",
           (gid.encode(), user, b'online', stamp(hours=-1).encode()))
ex("UPDATE users SET rating = 1000 WHERE username IN ('ana161', 'caio161')"); ex("UPDATE online_profiles SET rating = 1000, calib2_games = 99 WHERE username IN ('ana161', 'caio161')")
settle('g161g', 'ana161', 'caio161')
check(user_rating('ana161') == 1005 and user_rating('caio161') == 995,
      'historico em BLOB conta no antifarm (metade)')

# calibracao 2 avanca igual sob diminishing (so a variacao encolhe)
for i in range(3):
    prior_settlement(f'g161cal{i}', 'lider161', 'membro161',
                     stamp(hours=-1))
settle('g161h', 'lider161', 'membro161')
_row = db.execute("SELECT rating, calib2_games FROM users "
                  "WHERE username = 'lider161'").fetchone()
check(_row['rating'] == 450 and _row['calib2_games'] == 1,
      f"calib2 sob diminishing: +50 e passo avanca ({tuple(_row)})")

# --- #277 com campos corrompidos: reenviar saneado passa, mudar barra --
cur = db.execute(
    "INSERT INTO clubs (name, leader, privacy, member_count, founder, "
    "officer_notes, watchlist, min_rating, max_members, recruiting_open) "
    "VALUES ('Clube161Podre', 'lider161', 'public', 2, 'lider161', "
    "?, ?, 'oitocentos', 'cinquenta', 'sim')",
    ('nota blob'.encode(), 'vigia blob'.encode()))
cid2 = cur.lastrowid
for user, role in (('lider161', 'leader'), ('colider161', 'coleader')):
    db.execute("INSERT INTO club_members (club_id, username, role) "
               "VALUES (?, ?, ?)", (cid2, user, role))
db.commit()
limiter._requests.clear()
r = colider.post(f'/clubs/{cid2}/settings', json={
    'announcement': 'ok', 'officer_notes': 'nota blob',
    'watchlist': 'vigia blob', 'min_rating': 0, 'max_members': 50,
    'recruiting_open': False})
check(r.status_code == 200,
      f'colider reenviando saneado de clube podre salva ({r.status_code})')
limiter._requests.clear()
r = colider.post(f'/clubs/{cid2}/settings',
                 json={'officer_notes': 'apaguei'})
check(r.status_code == 403, 'colider nao apaga nota BLOB')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('tudo ok')
