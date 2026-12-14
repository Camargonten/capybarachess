"""Beta 140: diminishing anti-farm, clube, promocao, infra.

Fecha 500#123/125/132/155/266/286/295/296/298/417/455 e 300#245/256.
Parciais: 500#76/92/145/225/282/499/500 e 300#237/292/295/300.
DATABASE_PATH=/tmp/beta140.db python3 tests/test_beta140_audit.py
"""
import datetime
import json
import os
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/beta140.db')
for suf in ('', '-wal', '-shm'):
    try:
        os.remove(os.environ['DATABASE_PATH'] + suf)
    except FileNotFoundError:
        pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
check("'0.9.0-beta.296'" in read('core', 'config.py'), 'APP_VERSION beta.204')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v296' in sw and '?v=beta296' in sw
      and '?v=beta296' in tpl, 'SW/assets beta140')
check(read('BETA_CHANGELOG.md').startswith(
    '# Capybara Chess Beta 0.9.0-beta.296'), 'changelog beta140')
check('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }'
      in tpl, 'regra CSS do Gabriel preservada')
import re
ids = re.findall(r' id="([^"]+)"', tpl)
check(len(ids) == len(set(ids)), f'IDs sem duplicar ({len(ids)})')

# 500#455: peek removido (obsoleto), lastBoardFen so em setBoardPosition
check('peek' not in tpl.lower() and 'peek' not in read(
    'static', 'capybara-beta.js').lower(), 'peek inexistente (500#455)')
# 300#245/256: promocao escolhida em premove e exploracao, cancelar
check('cancelPromotion' in tpl and 'pendingPromotionMove' in tpl
      and 'premove' in tpl and 'explore' in tpl,
      'promocao premove/exploracao/cancelar (300#245/256)')
# 500#417 robots + rate static; 500#92 scanner; 300#300 testes node
check('Disallow: /ranking/' in read('xadrez.py')
      and 'Disallow: /api/' in read('xadrez.py'), 'robots (500#417)')
check(os.path.exists(os.path.join(ROOT, 'scripts', 'check_secrets.py'))
      and 'check_secrets' in read('.github', 'workflows', 'deploy.yml'),
      'scanner segredos no CI (500#92 parcial)')
r = subprocess.run([sys.executable, 'scripts/check_secrets.py'],
                   cwd=ROOT, capture_output=True, text=True)
check(r.returncode == 0, 'scanner arvore limpa')
for js in ('tests/promotion_premove_test.js', 'tests/frontend_dom_test.js',
           'tests/sw_test.js'):
    r = subprocess.run(['node', js], cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f'node {js}')
# i18n das mensagens novas
for msg in ('Você já fundou o limite de 5 clubes.',
            'A meta semanal não pode ser reduzida',
            'Entre de novo com sua conta para transferir'):
    check(msg in tpl, f'i18n: {msg[:30]}')

sys.path.insert(0, os.path.join(ROOT, 'tests'))
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from blueprints.game import award_bot_coins, award_pvp_coins  # noqa: E402
from core.db import get_db  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
c = app.test_client()
check(c.post('/register', json={'username': 'alice140',
                                'password': 'senha-forte-140'}).status_code == 200,
      'registro alice')
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def q(sql, params=()):
    return db.execute(sql, params).fetchall()


for user in ('bob140', 'carol140'):
    ex("INSERT INTO users (username,password,coins,rating,calibrated,google_sub) "
       "VALUES (?,?,1000,1200,1,?)", (user, 'x', 'sub-' + user))
ex("UPDATE users SET rating=1200, coins=10000 WHERE username='alice140'")
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
fmt = '%Y-%m-%d %H:%M:%S'
import chess as _chess
_board = _chess.Board()
_moves = ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6',
          'b5a4', 'g8f6', 'e1g1', 'f8e7', 'f1e1', 'b7b5']
for _m in _moves:
    _board.push_uci(_m)
hist = json.dumps([{'uci': m} for m in _moves])
fen = _board.fen()


def game(gid, white, black, gtype='pvp', winner='white', bot_rating=None,
         status='resigned'):
    ex("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
       "status,winner,history,fen,bot_rating,updated_at,created_at) "
       "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
       (gid, white, black, white, gtype, status, winner, hist, fen,
        bot_rating, now.strftime(fmt), now.strftime(fmt)))


# 500#123/132: diminishing PvP por par/dia (vitoria blitz 30)
amounts = []
with get_db() as conn:
    for i in range(8):
        gid = f'pvp{i}'
        w, b = 'alice140', 'bob140'
        game(gid, w, b)
        amounts.append(award_pvp_coins(conn, gid, w, b, 'white', 180, 2, current_user=w))
        conn.commit()
check(amounts == [30, 30, 30, 15, 15, 15, 0, 0],
      f'diminishing PvP par/dia {amounts} (500#123/132)')
check(q("SELECT amount FROM game_coin_awards WHERE game_id='pvp7'")[0][0] == 0,
      'burn amount=0 impede retry')
# helper nao confia em cores trocadas nem winner divergente
game('pvp-swap', 'alice140', 'carol140')
with get_db() as conn:
    got = award_pvp_coins(conn, 'pvp-swap', 'carol140', 'alice140',
                          'white', 180, 2, current_user='alice140')
    conn.commit()
check(got == 30 and q("SELECT username FROM game_coin_awards "
                      "WHERE game_id='pvp-swap'")[0][0] == 'alice140',
      'moedas PvP pela linha, nao pelos argumentos')
game('pvp-div', 'alice140', 'carol140', winner='black')
with get_db() as conn:
    got = award_pvp_coins(conn, 'pvp-div', 'alice140', 'carol140',
                          'white', 180, 2)
    conn.commit()
check(got == 0 and not q("SELECT 1 FROM game_coin_awards "
                         "WHERE game_id='pvp-div'"),
      'winner divergente nao paga nem queima')

# 500#125: bot muito fraco repetido diminui; bot na faixa integral
amounts = []
with get_db() as conn:
    for i in range(8):
        gid = f'bot{i}'
        game(gid, 'alice140', 'Bot: Fraco', gtype='bot', bot_rating=200)
        amounts.append(award_bot_coins(conn, gid, 'alice140', 'white',
                                       True, 180, 2))
        conn.commit()
check(amounts == [5, 5, 5, 2, 2, 2, 0, 0],
      f'diminishing bot fraco {amounts} (500#125)')
game('bot-forte', 'alice140', 'Bot: Forte', gtype='bot', bot_rating=1200)
with get_db() as conn:
    got = award_bot_coins(conn, 'bot-forte', 'alice140', 'white',
                          True, 180, 2)
    conn.commit()
check(got == 5, 'bot na faixa paga integral')

# 500#145 parcial + 500#155: join sem oraculo; sessao fantasma nao cria
game('bot-live', 'bob140', 'Bot: X', gtype='bot', status='active',
     winner=None, bot_rating=800)
game('pvp-done', 'bob140', 'carol140')
for gid in ('inexistente140', 'pvp-done'):
    r = c.post(f'/game/{gid}/join', json={})
    check(r.status_code == 404, f'join terceiro {gid} = 404 (500#145)')
# Beta 159 (500#142/#145): bot ativa e espectador livre p/ logado.
r = c.post('/game/bot-live/join', json={})
check(r.status_code == 200
      and (r.get_json() or {}).get('player_color') == 'spectator',
      'join terceiro bot-live = espectador livre (Beta 159)')
ghost = app.test_client()
with ghost.session_transaction() as sess:
    sess['username'] = 'fantasma140'
r = ghost.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                     'time_initial': 180,
                                     'time_increment': 2})
check(not q("SELECT 1 FROM games WHERE white_user='fantasma140' "
            "OR black_user='fantasma140'"),
      'sessao sem conta nao cria em nome fantasma (500#155)')

# Clube: tetos, meta, XP, auditoria, transferencia com frescor
ex("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,"
   "invite_code,weekly_goal,treasury) VALUES "
   "(1,'Clube140','alice140','public',2,'alice140','CODE140AAA',100,100000)")
ex("INSERT INTO club_members (club_id,username,role) VALUES "
   "(1,'alice140','leader'),(1,'bob140','member')")
# 500#298: 6 jogos na semana; baixar meta p/ 5 barrado, p/ 7 livre
for i in range(6):
    game(f'week{i}', 'alice140', 'bob140')
r = c.post('/clubs/1/settings', json={'weekly_goal': 10})
check(r.status_code == 400, 'meta semanal retroativa barrada (500#298)')
r = c.post('/clubs/1/settings', json={'weekly_goal': 90})
check(r.status_code == 200, 'meta ainda nao atingida pode baixar')
# 500#286: apelido gera evento; reenvio igual nao; settings sem segredo
r = c.post('/clubs/1/members/profile',
           json={'username': 'bob140', 'nickname': 'Bobinho'})
n1 = q("SELECT COUNT(*) n FROM club_events WHERE kind='member_profile'")[0]['n']
c.post('/clubs/1/members/profile',
       json={'username': 'bob140', 'nickname': 'Bobinho'})
n2 = q("SELECT COUNT(*) n FROM club_events WHERE kind='member_profile'")[0]['n']
check(r.status_code == 200 and n1 == 1 and n2 == 1,
      'auditoria apelido so quando muda (500#286)')
# 500#295: XP de doacao capa em 500/dia, cofre recebe tudo
ex("UPDATE users SET coins=100000 WHERE username='alice140'")
r1 = c.post('/clubs/1/donate', json={'amount': 4000}).get_json()
r2 = c.post('/clubs/1/donate', json={'amount': 4000}).get_json()
r3 = c.post('/clubs/1/donate', json={'amount': 4000}).get_json()
check([r1.get('xp_awarded'), r2.get('xp_awarded'), r3.get('xp_awarded')]
      == [400, 100, 0], 'teto XP doacao/dia (500#295)')
# 500#296: 4o upgrade de XP no dia barrado sem debito
codes = [c.post('/clubs/1/treasury/upgrade',
                json={'kind': 'xp'}).status_code for _ in range(4)]
check(codes[:3] == [200, 200, 200] and codes[3] == 409,
      f'teto upgrade XP/dia {codes} (500#296)')
# 500#282 parcial: sessao sem auth_time fresco nao transfere
with c.session_transaction() as sess:
    sess.pop('auth_time', None)
r = c.post('/clubs/1/members/transfer', json={'username': 'bob140'})
check(r.status_code == 403, 'transferencia exige login fresco (500#282)')
# 500#266: teto de participacoes e fundados
for i in range(2, 22):
    ex("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,"
       "invite_code) VALUES (?,?, 'bob140','public',1,'bob140',?)",
       (i, f'Clube140-{i}', f'CODE140{i:03d}'))
    ex("INSERT INTO club_members (club_id,username,role) VALUES "
       "(?,'carol140','member')", (i,))
cc = app.test_client()
with cc.session_transaction() as sess:
    uid = q("SELECT id, auth_version FROM users WHERE username='carol140'")[0]
    sess['username'] = 'carol140'
    sess['user_id'] = uid['id']
    sess['auth_version'] = uid['auth_version'] or 1
ex("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,"
   "invite_code) VALUES (99,'Clube140-Z','bob140','public',1,'bob140',"
   "'CODE140ZZZ')")
cc.get('/clubs/list')  # captura token CSRF como o navegador
r = cc.post('/clubs/join', json={'club_id': 99})
check(r.status_code == 409, f'teto 20 participacoes {r.status_code} {r.get_json()} (500#266)')

print('ERROS:', errors) if errors else print('TODOS OK')
sys.exit(1 if errors else 0)
