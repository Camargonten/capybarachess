"""Beta 158 (backend): FEN inicial unico (MELHORIAS_300 #41/#95, parcial).

Antes: o literal da posicao inicial estava copiado em 6 INSERTs de
partida (4 em blueprints/game.py, 2 em blueprints/social.py) e no
DEFAULT da coluna games.fen (core/db.py) -- 7 copias que podiam
divergir em silencio. Agora existe INITIAL_FEN em core/constants.py:
os 6 INSERTs passam a constante como parametro na posicao exata da
coluna fen e o DDL interpola a mesma constante (texto gerado igual).
Valor gravado identico; nenhuma coluna/SQL/semantica muda.

Parcial (honesto): os 8 INSERTs em games seguem separados -- as
colunas divergem de verdade (bot_number/bot_seal/classic_mode/
restored/rated/status), entao um helper unico de INSERT fica para
outra rodada; o que fechou aqui e a duplicacao do FEN (#41/#95 na
parte do FEN). Os 2 INSERTs contra bot/restauracao seguem gravando
board.fen() (a partida pode nascer apos o lance do bot), sem tocar.

DATABASE_PATH=/tmp/b158back.db python3 tests/test_beta158_backend.py
"""
import ast
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/b158back.db')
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


EXPECTED = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

from core.constants import INITIAL_FEN  # noqa: E402

check(INITIAL_FEN == EXPECTED, 'INITIAL_FEN e o literal historico (300#41/#95)')

import chess  # noqa: E402

check(chess.Board(INITIAL_FEN).fen() == INITIAL_FEN,
      'INITIAL_FEN e posicao inicial valida e canonica (300#41/#95)')

# --- estrutural: literal so existe na fonte unica --------------------
literal_hits = []
for base in ('blueprints', 'core'):
    for name in sorted(os.listdir(os.path.join(ROOT, base))):
        if not name.endswith('.py'):
            continue
        text = open(os.path.join(ROOT, base, name), encoding='utf-8').read()
        for _ in range(text.count(EXPECTED)):
            literal_hits.append(f'{base}/{name}')
check(literal_hits == ['core/constants.py'],
      f'literal do FEN inicial so em core/constants.py (antes 7 copias): {literal_hits}')

# --- estrutural via AST: cada INSERT em games ------------------------
# Para cada INSERT: placeholders == parametros da tupla; nos 6 sites
# do FEN inicial, o parametro que cai na coluna fen e INITIAL_FEN
# (posicao calculada pelas colunas/valores, nao por chute); nos 2 de
# bot/restauracao, segue board.fen().
def split_top(text):
    parts, depth, current = [], 0, ''
    for char in text:
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        if char == ',' and depth == 0:
            parts.append(current.strip())
            current = ''
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


sites = []
for base in ('blueprints', 'core'):
    for name in sorted(os.listdir(os.path.join(ROOT, base))):
        if not name.endswith('.py'):
            continue
        path = os.path.join(ROOT, base, name)
        tree = ast.parse(open(path, encoding='utf-8').read())
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or len(node.args) < 2:
                continue
            sql_node, params_node = node.args[0], node.args[1]
            if not (isinstance(sql_node, ast.Constant)
                    and isinstance(sql_node.value, str)
                    and 'INSERT INTO games' in sql_node.value):
                continue
            sites.append((f'{base}/{name}:{node.lineno}',
                          sql_node.value, params_node))

# Beta 166: os 8 INSERTs viraram o helper unico insert_game
# (core/db.py); resta 1 INSERT, com fen vindo do parametro fen
# (padrao INITIAL_FEN). Chamadas: 8 (6 game.py + 2 social.py),
# 2 com fen=board.fen() (bot/restauracao), 6 sem fen (inicial).
check(len(sites) == 1 and sites[0][0].startswith('core/db.py'),
      f'1 INSERT em games, no helper core/db.py (achei {len(sites)})')
for where, sql, params_node in sites:
    sql = re.sub(r'--[^\n]*', '', sql)
    columns = split_top(re.search(r'INSERT INTO games\s*\((.*?)\)\s*VALUES',
                                  sql, re.S).group(1))
    values = split_top(re.search(r'VALUES\s*\((.*)\)\s*$', sql, re.S).group(1))
    check(len(columns) == len(values),
          f'{where}: colunas == valores ({len(columns)})')
    check(isinstance(params_node, ast.Tuple)
          and sql.count('?') == len(params_node.elts),
          f'{where}: placeholders == parametros ({sql.count("?")})')
    fen_index = columns.index('fen')
    check(values[fen_index] == '?', f'{where}: fen via placeholder')
    fen_param = params_node.elts[values[:fen_index].count('?')]
    check(isinstance(fen_param, ast.Name) and fen_param.id == 'fen',
          f'{where}: fen vem do parametro do helper')
calls = []
for base in ('blueprints', 'core'):
    for name in sorted(os.listdir(os.path.join(ROOT, base))):
        if not name.endswith('.py'):
            continue
        tree = ast.parse(open(os.path.join(ROOT, base, name),
                              encoding='utf-8').read())
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == 'insert_game'):
                calls.append(node)
board_sites = sum(1 for c in calls for kw in c.keywords
                  if kw.arg == 'fen' and isinstance(kw.value, ast.Call)
                  and isinstance(kw.value.func, ast.Attribute)
                  and kw.value.func.attr == 'fen')
initial_sites = sum(1 for c in calls
                    if all(kw.arg != 'fen' for kw in c.keywords))
check(len(calls) == 8, f'8 chamadas insert_game (achei {len(calls)})')
check(initial_sites == 6,
      f'6 chamadas sem fen gravam INITIAL_FEN (achei {initial_sites})')
check(board_sites == 2,
      f'2 chamadas de bot/restauracao seguem com board.fen() (achei {board_sites})')

# --- funcional: PvP aguardando nasce identico ------------------------
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
PW = 'senha-forte-158'
db = sqlite3.connect(os.environ['DATABASE_PATH'])
db.row_factory = sqlite3.Row


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    limiter._requests.clear()
    return client


alice = register('alice158')
# PvP exige conta Google vinculada: vinculo direto no banco descartavel.
db.execute("UPDATE users SET google_sub = 'g158-alice' WHERE username = 'alice158'")
db.commit()
resp = alice.post('/game/create', json={'mode': 'pvp', 'color': 'random',
                                        'time_control': '180,2',
                                        'rated': False})
body = resp.get_json() or {}
check(resp.status_code == 200 and body.get('game_id'),
      f'criar PvP aguardando segue 200 ({resp.status_code} {body})')
row = db.execute('SELECT fen, history, turn, status, rated, classic_mode, '
                 'last_move_time FROM games WHERE id = ?',
                 (body.get('game_id'),)).fetchone()
check(row is not None and row['fen'] == EXPECTED and row['history'] == '[]'
      and row['turn'] == 'w' and row['status'] == 'waiting'
      and row['rated'] == 0 and row['classic_mode'] == ''
      and row['last_move_time'] is None,
      'linha PvP identica a de antes (fen/history/turn/status/rated/classic)')

# --- funcional: DEFAULT do DDL vem da mesma constante ----------------
defaults = {r['name']: r['dflt_value']
            for r in db.execute('PRAGMA table_info(games)')}
check(defaults.get('fen') == f"'{EXPECTED}'",
      f"DEFAULT de games.fen intacto no schema ({defaults.get('fen')})")
db.execute("INSERT INTO games (id, creator_user) VALUES ('b158default', 'alice158')")
db.commit()
row = db.execute("SELECT fen FROM games WHERE id = 'b158default'").fetchone()
check(row['fen'] == EXPECTED, 'INSERT sem fen cai no INITIAL_FEN do DEFAULT')

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
