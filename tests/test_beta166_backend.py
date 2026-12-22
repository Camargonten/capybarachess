"""Beta 166 (frente backend) — 300#41/#95: helper unico dos INSERTs
em games, fechando o que a Beta 158 deixou parcial (FEN unico).

Antes os 8 caminhos que criam partida (bot, PvP aguardando, fila
ranqueada no join e no poll, revanche, restauracao, desafio direto e
desafio de clube) copiavam o INSERT com listas de colunas divergentes.
Agora todos chamam core.db.insert_game com parametros nomeados; os
padroes do helper sao os DEFAULTs do schema. Este teste prova a
equivalencia: para cada um dos 8 formatos antigos, grava uma linha
com o SQL antigo (copiado aqui) e outra com o helper e compara TODAS
as colunas (menos id/created_at/updated_at). Tambem: estrutural (1
INSERT so, 8 chamadas), BLOB/NULL passam iguais aos de antes, id
duplicado levanta integridade sem gravar parcial (padrao claim/
rollback dos aceites) e as rotas de criar bot/PvP seguem gravando a
linha esperada.

DATABASE_PATH=/tmp/beta166_backend.db python3 tests/test_beta166_backend.py
"""
import ast
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta166_backend.db')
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


# --- estrutural: um INSERT so, oito chamadas -------------------------
insert_sites = []
call_sites = {'blueprints/game.py': 0, 'blueprints/social.py': 0}
for base in ('blueprints', 'core'):
    for name in sorted(os.listdir(os.path.join(ROOT, base))):
        if not name.endswith('.py'):
            continue
        rel = f'{base}/{name}'
        tree = ast.parse(open(os.path.join(ROOT, rel), encoding='utf-8').read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                    and 'INSERT INTO games' in node.value:
                insert_sites.append((rel, node.value))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                    and node.func.id == 'insert_game' and rel in call_sites:
                call_sites[rel] += 1
check(len(insert_sites) == 1 and insert_sites[0][0] == 'core/db.py',
      f'1 INSERT em games, no helper (achei {[s[0] for s in insert_sites]})')
check(call_sites == {'blueprints/game.py': 6, 'blueprints/social.py': 2},
      f'8 chamadas insert_game (6 game + 2 social): {call_sites}')
_sql = insert_sites[0][1]
_cols = _sql[_sql.index('(') + 1:_sql.index(')')].split(',')
check(len(_cols) == _sql.count('?') == 22,
      f'helper: 22 colunas == 22 placeholders ({len(_cols)}/{_sql.count("?")})')

from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.constants import INITIAL_FEN  # noqa: E402
from core.db import insert_game  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row
ALL_COLS = [r['name'] for r in db.execute('PRAGMA table_info(games)')]
COMPARE = [c for c in ALL_COLS if c not in ('id', 'created_at', 'updated_at')]


def row(game_id):
    r = db.execute(f"SELECT {','.join(COMPARE)} FROM games WHERE id = ?",
                   (game_id,)).fetchone()
    return tuple(r) if r else None


# --- equivalencia: SQL antigo x helper, nos 8 formatos ---------------
# Cada caso: (rotulo, SQL antigo, params antigos, kwargs do helper).
# Os valores espelham o que cada caminho passava antes da Beta 166.
FEN_BOT = 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
HIST_BOT = '[{"uci": "e2e4", "san": "e4", "turn": "w"}]'
CASES = [
    ('bot',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, bot_number, bot_rating, bot_seal,"
     " classic_mode, classic_bot_number, rated)"
     " VALUES (?, ?, ?, ?, ?, 'bot', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
     ('OLD', 'alice166', 'Bot: Pirata', 'alice166', 'white', 180, 2, 176.5, 180.0,
      1234.5, FEN_BOT, HIST_BOT, 'b', 'active', 2, 1000, 'P', '', 0, 0),
     dict(white_user='alice166', black_user='Bot: Pirata', creator_user='alice166',
          creator_color='white', game_type='bot', time_initial=180, time_increment=2,
          white_time=176.5, black_time=180.0, last_move_time=1234.5, fen=FEN_BOT,
          history=HIST_BOT, turn='b', status='active', bot_number=2,
          bot_rating=1000, bot_seal='P', classic_mode='', classic_bot_number=0,
          rated=0)),
    ('pvp aguardando',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated, classic_mode)"
     " VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, NULL, ?, '[]', 'w', 'waiting', ?, ?)",
     ('OLD', 'alice166', None, 'alice166', 'random', 300, 0, 300.0, 300.0,
      INITIAL_FEN, 1, 'blitz'),
     dict(white_user='alice166', black_user=None, creator_user='alice166',
          creator_color='random', game_type='pvp', time_initial=300,
          time_increment=0, white_time=300.0, black_time=300.0,
          last_move_time=None, status='waiting', rated=1, classic_mode='blitz')),
    ('fila join',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated)"
     " VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?, ?, '[]', 'w', 'active', 1)",
     ('OLD', 'alice166', 'bob166', 'alice166', 'white', 180, 2, 180.0, 180.0,
      2000.0, INITIAL_FEN),
     dict(white_user='alice166', black_user='bob166', creator_user='alice166',
          creator_color='white', game_type='pvp', time_initial=180,
          time_increment=2, white_time=180.0, black_time=180.0,
          last_move_time=2000.0, status='active', rated=1)),
    ('fila poll',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated)"
     " VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?, ?, '[]', 'w', 'active', 1)",
     ('OLD', 'bob166', 'alice166', 'alice166', 'black', 60, 1, 60.0, 60.0,
      2001.0, INITIAL_FEN),
     dict(white_user='bob166', black_user='alice166', creator_user='alice166',
          creator_color='black', game_type='pvp', time_initial=60,
          time_increment=1, white_time=60.0, black_time=60.0,
          last_move_time=2001.0, status='active', rated=1)),
    ('revanche',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated, classic_mode)"
     " VALUES (?, ?, ?, ?, ?, 'pvp', ?, ?, ?, ?, ?, ?, '[]', 'w', 'active', 0, ?)",
     ('OLD', 'bob166', 'alice166', 'alice166', 'random', 600, 5, 600.0, 600.0,
      2002.0, INITIAL_FEN, 'rapid'),
     dict(white_user='bob166', black_user='alice166', creator_user='alice166',
          creator_color='random', game_type='pvp', time_initial=600,
          time_increment=5, white_time=600.0, black_time=600.0,
          last_move_time=2002.0, status='active', rated=0, classic_mode='rapid')),
    ('restauracao',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, bot_number, bot_rating, bot_seal,"
     " classic_mode, classic_bot_number, rated, restored)"
     " VALUES (?, ?, ?, ?, ?, 'bot', ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, '', 0, 0, 1)",
     ('OLD', 'alice166', 'Bot: Fish', 'alice166', 'white', 180, 2, 150.25, 170.0,
      2003.0, FEN_BOT, HIST_BOT, 'b', 11, 3000, ''),
     dict(white_user='alice166', black_user='Bot: Fish', creator_user='alice166',
          creator_color='white', game_type='bot', time_initial=180,
          time_increment=2, white_time=150.25, black_time=170.0,
          last_move_time=2003.0, fen=FEN_BOT, history=HIST_BOT, turn='b',
          status='active', bot_number=11, bot_rating=3000, bot_seal='',
          restored=1)),
    ('desafio direto',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated)"
     " VALUES (?, ?, ?, ?, 'random', 'pvp', ?, ?, ?, ?, ?, ?, '[]', 'w', 'active', 0)",
     ('OLD', 'alice166', 'bob166', 'alice166', 180, 2, 180.0, 180.0, 2004.0,
      INITIAL_FEN),
     dict(white_user='alice166', black_user='bob166', creator_user='alice166',
          creator_color='random', game_type='pvp', time_initial=180,
          time_increment=2, white_time=180.0, black_time=180.0,
          last_move_time=2004.0, status='active', rated=0)),
    ('desafio de clube',
     "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type,"
     " time_initial, time_increment, white_time, black_time, last_move_time,"
     " fen, history, turn, status, rated, classic_mode)"
     " VALUES (?, ?, ?, ?, 'random', 'pvp', ?, ?, ?, ?, ?, ?, '[]', 'w', 'active', ?, ?)",
     ('OLD', 'alice166', 'bob166', 'alice166', 300, 0, 300.0, 300.0, 2005.0,
      INITIAL_FEN, 0, 'blitz'),
     dict(white_user='alice166', black_user='bob166', creator_user='alice166',
          creator_color='random', game_type='pvp', time_initial=300,
          time_increment=0, white_time=300.0, black_time=300.0,
          last_move_time=2005.0, status='active', rated=0, classic_mode='blitz')),
]
for i, (label, old_sql, old_params, kwargs) in enumerate(CASES):
    db.execute(old_sql, (f'b166old{i}',) + old_params[1:])
    insert_game(db, game_id=f'b166new{i}', **kwargs)
    db.commit()
    check(row(f'b166old{i}') == row(f'b166new{i}') and row(f'b166new{i}') is not None,
          f'{label}: linha do helper identica a do INSERT antigo (todas as colunas)')

# --- borda: BLOB/NULL/lixo passam como passavam ----------------------
# O helper nao saneia (quem saneia e o chamador, como antes): valor
# corrompido gravado e o mesmo nos dois caminhos, sem excecao nova.
db.execute("INSERT INTO games (id, white_user, black_user, creator_user,"
           " creator_color, game_type, time_initial, time_increment,"
           " white_time, black_time, last_move_time, fen, history, turn,"
           " status, rated) VALUES ('b166blobold', ?, NULL, ?, 'random',"
           " 'pvp', 180, 2, 180.0, 180.0, NULL, ?, ?, 'w', 'waiting', 0)",
           (sqlite3.Binary(b'alice\xff'), sqlite3.Binary(b'alice\xff'),
            sqlite3.Binary(b'fen\xff'), sqlite3.Binary(b'[]\xff')))
insert_game(db, game_id='b166blobnew',
            white_user=sqlite3.Binary(b'alice\xff'), black_user=None,
            creator_user=sqlite3.Binary(b'alice\xff'), creator_color='random',
            game_type='pvp', time_initial=180, time_increment=2,
            white_time=180.0, black_time=180.0, last_move_time=None,
            fen=sqlite3.Binary(b'fen\xff'), history=sqlite3.Binary(b'[]\xff'),
            status='waiting', rated=0)
db.commit()
check(row('b166blobold') == row('b166blobnew'),
      'BLOB/NULL: helper grava identico ao INSERT antigo, sem sanear nem quebrar')

# --- corrida/claim: id duplicado nao grava parcial -------------------
# Padrao dos aceites (desafio/revanche/clube): INSERT + UPDATE de claim
# na mesma transacao; se o claim perde, rollback apaga a partida.
insert_game(db, game_id='b166claim', white_user='alice166',
            black_user='bob166', creator_user='alice166', game_type='pvp',
            time_initial=180, time_increment=2, white_time=180.0,
            black_time=180.0, last_move_time=2006.0, status='active')
db.rollback()
check(row('b166claim') is None,
      'rollback apos insert_game nao deixa partida orfa (claim perdido)')
try:
    insert_game(db, game_id='b166new0', white_user='alice166',
                black_user='bob166', creator_user='alice166', game_type='pvp',
                time_initial=180, time_increment=2, white_time=180.0,
                black_time=180.0, last_move_time=2007.0, status='active')
    db.commit()
    dup_raised = False
except sqlite3.IntegrityError:
    db.rollback()
    dup_raised = True
check(dup_raised and row('b166new0') is not None,
      'id duplicado levanta IntegrityError e a linha original fica intacta')

# --- funcional: rotas de criacao seguem iguais -----------------------
limiter._requests.clear()
cli = app.test_client()
r = cli.post('/register', json={'username': 'dora166', 'password': 'senha-forte-166'})
check(r.status_code == 200, f'cadastro segue 200 ({r.status_code})')
db.execute("UPDATE users SET google_sub = 'g166-alice' WHERE username = 'dora166'")
db.commit()
limiter._requests.clear()
r = cli.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                   'time_control': '180,2', 'bot_number': 2,
                                   'bot_rating': 1000, 'rated': False})
body = r.get_json() or {}
bot_row = db.execute(
    'SELECT game_type, status, turn, fen, history, bot_number, bot_rating,'
    ' bot_seal, classic_mode, classic_bot_number, rated, restored'
    ' FROM games WHERE id = ?', (body.get('game_id'),)).fetchone()
check(r.status_code == 200 and bot_row is not None
      and bot_row['game_type'] == 'bot' and bot_row['status'] == 'active'
      and bot_row['turn'] == 'w' and bot_row['fen'] == INITIAL_FEN
      and bot_row['history'] == '[]' and bot_row['bot_number'] == 2
      and bot_row['bot_rating'] == 1000 and bot_row['bot_seal'] == 'P'
      and bot_row['classic_mode'] in ('bullet','blitz','rapid') and bot_row['classic_bot_number'] == 32  # Volta 1 da 350: oficial 2 = classico 32 canonico
      and bot_row['rated'] == 0 and bot_row['restored'] == 0,
      f'criar contra bot grava a mesma linha de antes ({r.status_code})')
db.execute("UPDATE games SET status = 'aborted' WHERE id = ?", (body.get('game_id'),))
db.commit()
limiter._requests.clear()
r = cli.post('/game/create', json={'mode': 'pvp', 'color': 'random',
                                   'time_control': '180,2', 'rated': False})
body = r.get_json() or {}
pvp_row = db.execute(
    'SELECT game_type, status, turn, fen, history, last_move_time,'
    ' bot_number, bot_rating, bot_seal, classic_mode, rated, restored'
    ' FROM games WHERE id = ?', (body.get('game_id'),)).fetchone()
check(r.status_code == 200 and pvp_row is not None
      and pvp_row['game_type'] == 'pvp' and pvp_row['status'] == 'waiting'
      and pvp_row['turn'] == 'w' and pvp_row['fen'] == INITIAL_FEN
      and pvp_row['history'] == '[]' and pvp_row['last_move_time'] is None
      and pvp_row['bot_number'] == 0 and pvp_row['bot_rating'] == 500
      and pvp_row['bot_seal'] == '' and pvp_row['classic_mode'] == ''
      and pvp_row['rated'] == 0 and pvp_row['restored'] == 0,
      f'criar PvP aguardando grava a mesma linha de antes ({r.status_code})')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
