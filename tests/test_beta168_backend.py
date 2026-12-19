"""Beta 168 (frente backend) — MELHORIAS_300 #51: fechar de vez.

O item pedia o fim dos SELECT * e das checagens de coluna garantida
pelo schema. As Betas 153/154 zeraram o SELECT * (listas explicitas
conferidas contra o schema); restavam 13 checagens `'coluna' in
row.keys()` espalhadas (game.py: classic_mode, draw_offered_by,
takeback_requested_by, lag_credit_*, draw_offer_count,
draw_offer_history_len; user.py: progress/completed/claimed de
missions). Todas eram mortas: as colunas nascem no CREATE TABLE ou na
migracao de core/db.py (init_db roda na subida, antes de qualquer
rota) e toda consulta que alimenta aqueles trechos seleciona as
colunas (_GAME_ROW_COLUMNS e as consultas explicitas de missions e de
resolve_game_actor). Removidas sem mudar semantica: valor NULL/BLOB/
texto continua saneado pelos mesmos _as_text/_safe_int/_safe_float.

Este teste trava a regra (nenhuma checagem de coluna volta, nenhum
SELECT * volta), prova a garantia do schema inclusive migrando uma
base antiga sem as colunas migradas, e exercita as rotas tocadas com
valores corrompidos (BLOB/NULL/texto/negativo), permissao de terceiro
e resgate de missao sem duplicar.

DATABASE_PATH=/tmp/beta168_backend.db python3 tests/test_beta168_backend.py
"""
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta168_backend.db')
DB_PATH = os.environ['DATABASE_PATH']
if DB_PATH.startswith('/tmp/'):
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


# --- auditoria estatica: sem checagem de coluna, sem SELECT * --------
BACKEND = ['app.py', 'xadrez.py'] + [
    f'{base}/{name}'
    for base in ('blueprints', 'core')
    for name in sorted(os.listdir(os.path.join(ROOT, base)))
    if name.endswith('.py')
]
# Checagem de presenca de coluna numa linha do banco: 'x' in row.keys(),
# column not in row.keys(), k in row.keys(). dict comum (SHOP_ITEMS)
# nao casa: o receptor precisa ser linha (row/fresh/game_row).
COL_CHECK = re.compile(
    r"\bin\s+(?:row|fresh|game_row|_keys)\.keys\(\)"
    r"|\bnot\s+in\s+(?:row|fresh|game_row)\.keys\(\)"
    r"|\bin\s+_keys\b")
SELECT_STAR = re.compile(r"SELECT\s+\*\s+FROM", re.IGNORECASE)
col_checks, select_star = [], []
for rel in BACKEND:
    for num, line in enumerate(
            open(os.path.join(ROOT, rel), encoding='utf-8'), 1):
        code = line.split('#', 1)[0]
        # Ciclo 4: linha previa do /state pode nao trazer a coluna do
        # perfil da classe (legado/pos-liquidacao) — checagem necessaria,
        # nao coluna garantida pelo schema. So este sitio, por nome.
        if "'online_profile_present' in row.keys()" in code:
            continue
        # Ciclo 13: falso positivo — _keys e a tupla de chaves da
        # parte do extra (defer/section), nao row.keys() de linha
        # do banco. So este sitio, por nome (precedente ciclo 4).
        if 'for key in _keys if key in _extra' in code:
            continue
        if COL_CHECK.search(code):
            col_checks.append(f'{rel}:{num}')
        if SELECT_STAR.search(code):
            select_star.append(f'{rel}:{num}')
check(not col_checks,
      f'nenhuma checagem de coluna garantida resta ({col_checks})')
check(not select_star, f'nenhum SELECT * no backend ({select_star})')

# --- base antiga: init_db migra as colunas antes de qualquer rota ----
# Tabela games no formato do CREATE original, sem as colunas que so a
# migracao adiciona (takeback/lag/contadores/classic). Se a migracao
# nao rodasse, o acesso direto novo quebraria com "no such column".
legacy = sqlite3.connect(DB_PATH)
legacy.execute(
    "CREATE TABLE games (id TEXT PRIMARY KEY, white_user TEXT,"
    " black_user TEXT, creator_user TEXT NOT NULL,"
    " creator_color TEXT NOT NULL DEFAULT 'random',"
    " game_type TEXT NOT NULL DEFAULT 'bot',"
    " time_initial INTEGER NOT NULL DEFAULT 180,"
    " time_increment INTEGER NOT NULL DEFAULT 2,"
    " white_time REAL NOT NULL DEFAULT 180,"
    " black_time REAL NOT NULL DEFAULT 180, last_move_time REAL,"
    " fen TEXT NOT NULL DEFAULT '', history TEXT DEFAULT '[]',"
    " turn TEXT NOT NULL DEFAULT 'w',"
    " status TEXT NOT NULL DEFAULT 'waiting', winner TEXT,"
    " termination_reason TEXT, bot_number INTEGER DEFAULT 0,"
    " bot_rating INTEGER DEFAULT 500, bot_seal TEXT DEFAULT '',"
    " rated INTEGER DEFAULT 0, draw_offered_by TEXT,"
    " created_at TEXT DEFAULT CURRENT_TIMESTAMP,"
    " updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
legacy.commit()
legacy.close()

from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402
from blueprints.game import _GAME_ROW_COLUMNS  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True

db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row
game_cols = {r['name'] for r in db.execute('PRAGMA table_info(games)')}
mission_cols = {r['name'] for r in db.execute('PRAGMA table_info(missions)')}
check({'classic_mode', 'takeback_requested_by', 'draw_offer_count',
       'draw_offer_history_len', 'lag_credit_white',
       'lag_credit_black'} <= game_cols,
      'migracao de base antiga cria as colunas acessadas direto')
listed = {c.strip() for c in _GAME_ROW_COLUMNS.split(',')}
check(listed <= game_cols,
      '_GAME_ROW_COLUMNS so lista coluna existente no schema')
check({'draw_offered_by', 'takeback_requested_by', 'draw_offer_count',
       'draw_offer_history_len', 'lag_credit_white',
       'lag_credit_black', 'classic_mode'} <= listed,
      'colunas antes checadas estao na lista explicita da linha')
check({'progress', 'completed', 'claimed'} <= mission_cols,
      'missions garante progress/completed/claimed')

# --- rotas tocadas com valores corrompidos ---------------------------
cli = app.test_client()
r = cli.post('/register', json={'username': 'alice168',
                                'password': 'Senha168!x'})
check(r.status_code in (200, 201), f'cadastro alice ({r.status_code})')
r = cli.post('/game/create', json={'mode': 'bot', 'color': 'white',
                                   'time_control': '180,2', 'bot_number': 2,
                                   'bot_rating': 1000, 'rated': False})
gid = (r.get_json() or {}).get('game_id')
check(r.status_code == 200 and gid, f'partida contra bot ({r.status_code})')

# BLOB nas propostas + contadores/lag em texto e negativo (os
# contadores sao NOT NULL no schema migrado, NULL nem grava): o
# saneamento de valor (nao de presenca) segue valendo apos a remocao.
db.execute(
    "UPDATE games SET draw_offered_by = ?, takeback_requested_by = ?,"
    " draw_offer_count = 'lixo', draw_offer_history_len = 'lixo',"
    " lag_credit_white = 'lixo', lag_credit_black = -5,"
    " classic_mode = ? WHERE id = ?",
    (sqlite3.Binary(b'alice168'), sqlite3.Binary(b'Bot:2'),
     sqlite3.Binary(b''), gid))
db.commit()
r = cli.get(f'/game/{gid}/state')
body = r.get_json() or {}
check(r.status_code == 200 and body.get('draw_offered_by') == 'alice168'
      and body.get('takeback_requested_by') == 'Bot:2',
      f'/state decodifica proposta BLOB sem checagem ({r.status_code})')

# Lance com lag corrompido: orcamento esgotado, sem 500 e sem credito.
r = cli.post(f'/game/{gid}/move', json={'move': 'e2e4'})
body = r.get_json() or {}
# Beta 290: bot oficial (selo) sem Stockfish responde 503 tratavel
# em vez de lance aleatorio; com motor, 200. Nunca 500.
check(r.status_code in (200, 503)
      and (r.status_code == 503 or body.get('success') is True),
      f'lance com lag_credit texto/negativo nao quebra ({r.status_code})')
check(body.get('draw_offered_by') in (None, 'alice168'),
      'payload do lance mantem draw_offered_by saneado')

# Empate contra bot com contador texto: saneado p/ 0, proposta avaliada
# (nao trava no limite nem estoura) e contador gravado uma vez.
db.execute("UPDATE games SET draw_offer_count = 'lixo',"
           " draw_offer_history_len = ? WHERE id = ?",
           (sqlite3.Binary(b'x'), gid))
db.commit()
r = cli.post(f'/game/{gid}/draw_offer', json={'action': 'offer'})
check(r.status_code == 200 and (r.get_json() or {}).get('success') is True,
      f'empate com contador corrompido responde ({r.status_code})')
row = db.execute('SELECT draw_offer_count FROM games WHERE id = ?',
                 (gid,)).fetchone()
check(isinstance(row['draw_offer_count'], int)
      and 0 <= row['draw_offer_count'] <= 3,
      f"contador regravado saneado ({row['draw_offer_count']!r})")

# Takeback com requested_by BLOB: participante recebe resposta normal.
db.execute("UPDATE games SET takeback_requested_by = ? WHERE id = ?",
           (sqlite3.Binary(b'alice168'), gid))
db.commit()
r = cli.post(f'/game/{gid}/takeback', json={'action': 'cancel'})
check(r.status_code in (200, 400, 409),
      f'takeback com BLOB nao vira 500 ({r.status_code})')

# Permissao: terceiro logado nao move/propoe na partida alheia e o
# anonimo nao passa da guarda (sem oraculo novo).
other = app.test_client()
other.post('/register', json={'username': 'mallory168',
                              'password': 'Senha168!y'})
r = other.post(f'/game/{gid}/move', json={'move': 'd2d4'})
check(r.status_code in (400, 403, 409),
      f'terceiro nao move na partida alheia ({r.status_code})')
r = other.post(f'/game/{gid}/takeback', json={'action': 'request'})
check(r.status_code in (400, 403, 409),
      f'terceiro nao pede takeback alheio ({r.status_code})')
anon = app.test_client()
r = anon.post(f'/game/{gid}/draw_offer', json={'action': 'offer'})
check(r.status_code in (401, 403),
      f'anonimo nao propoe empate ({r.status_code})')

# --- missions: saneamento direto + resgate sem duplicar --------------
db.execute(
    "INSERT OR REPLACE INTO missions"
    " (username, mission_id, progress, completed, claimed)"
    " VALUES ('alice168', 1, ?, 'xyz', NULL)",
    (sqlite3.Binary(b'1'),))
db.commit()
r = cli.post('/missions/claim', json={'mission_id': 1})
first = r.status_code
coins1 = db.execute("SELECT coins FROM users WHERE username = 'alice168'"
                    ).fetchone()['coins']
r = cli.post('/missions/claim', json={'mission_id': 1})
coins2 = db.execute("SELECT coins FROM users WHERE username = 'alice168'"
                    ).fetchone()['coins']
row = db.execute("SELECT progress, completed, claimed FROM missions"
                 " WHERE username = 'alice168' AND mission_id = 1"
                 ).fetchone()
check(first in (200, 400, 409) and coins1 == coins2,
      f'resgate repetido nao duplica recompensa ({first}, {coins1}=={coins2})')
check(all(isinstance(row[k], int) for k in row.keys()),
      f"linha de missao saneada p/ inteiros ({dict(row)})")

print(f'\n{len(errors)} falhas')
sys.exit(1 if errors else 0)
