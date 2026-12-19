import sqlite3
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import diplomas


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


# 1) Teste de core.diplomas.diploma_metrics: equivalencia exata e latencia/linhas reduzidas
conn = sqlite3.connect(':memory:')
conn.row_factory = sqlite3.Row
conn.executescript("""
    CREATE TABLE users (username TEXT PRIMARY KEY, rating INTEGER);
    CREATE TABLE classic_profiles (username TEXT, mode TEXT, rating INTEGER);
    CREATE TABLE study_solved (username TEXT, puzzle_id TEXT, theme TEXT);
    CREATE TABLE games (
        id TEXT PRIMARY KEY, white_user TEXT, black_user TEXT,
        winner TEXT, termination_reason TEXT
    );
    CREATE TABLE friend_requests (sender TEXT, recipient TEXT, status TEXT);
    CREATE TABLE club_members (username TEXT);
    CREATE TABLE club_messages (sender TEXT);
    CREATE TABLE game_analysis (game_id TEXT);
    CREATE TABLE achievements (username TEXT, seal TEXT);
    CREATE TABLE daily_missions (username TEXT, claimed INTEGER);
""")
conn.execute("INSERT INTO users VALUES ('biel', 1250)")
conn.execute("INSERT INTO classic_profiles VALUES ('biel', 'blitz', 1310)")

themes = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king']
rows = []
for t in themes:
    for i in range(250):
        rows.append(('biel', f'{t}:{i}', t))
for g in range(1, 11):
    for i in range(50):
        rows.append(('biel', f'gambit_{g}:{i}', f'gambit_{g}'))
for i in range(30):
    rows.append(('biel', f'abc:{i}', 'abc'))
for i in range(40):
    rows.append(('biel', f'kids:{i}', 'kids:3'))
# Duplicata intencional para garantir COUNT(DISTINCT)
rows.append(('biel', 'attack:0', 'attack'))
conn.executemany("INSERT INTO study_solved VALUES (?, ?, ?)", rows)

t0 = time.perf_counter()
metrics = diplomas.diploma_metrics(conn, 'biel')
dt_ms = (time.perf_counter() - t0) * 1000.0

check(metrics['study'] == 2500, f"Esperado 2500 estudos, obtido {metrics['study']}")
check(metrics['study_mate'] == 750, f"Esperado 750 mates, obtido {metrics['study_mate']}")
check(metrics['study_each'] == 250, f"Esperado 250 por tema, obtido {metrics['study_each']}")
check(metrics['gambit'] == 500, f"Esperado 500 gambitos, obtido {metrics['gambit']}")
check(metrics['gambit_each'] == 50, f"Esperado 50 por gambito, obtido {metrics['gambit_each']}")
check(metrics['abc'] == 30, f"Esperado 30 abc, obtido {metrics['abc']}")
check(metrics['kids'] == 40, f"Esperado 40 kids, obtido {metrics['kids']}")
check(metrics['kids_stars'] == 120, f"Esperado 120 estrelas kids, obtido {metrics['kids_stars']}")
check(metrics['rating'] == 1250, "rating deve ser 1250")
check(metrics['classic_rating'] == 1310, "classic_rating deve ser 1310")

# 2) Validacao isolada de apply_lag_compensation em blueprints/game.py (sem precisar de Flask)
game_src = (ROOT / 'blueprints' / 'game.py').read_text(encoding='utf-8')
start = game_src.index('def lag_compensation_budget(')
end = game_src.index('def clock_expired(')
ns = {
    'LAG_COMPENSATION_MAX_SECONDS': 0.25,
    'GAME_LAG_BUDGET_MIN_SECONDS': 1.0,
    'GAME_LAG_BUDGET_MAX_SECONDS': 10.0,
    'GAME_LAG_PLAUSIBILITY_WINDOW_SECONDS': 2.0,
    'GAME_LAG_SECONDS_PER_MINUTE': 60.0,
    'GAME_MS_PER_SECOND': 1000.0,
    'GAME_MOVE_CLIENT_ELAPSED_MAX_MS': 86400000,
    'GAME_LAG_ALLOWANCE_SECONDS': 0.90,
    'GAME_LAG_NET_ALLOWANCE_SECONDS': 0.35,
    'GAME_ANIM_CREDIT_MAX_SECONDS': 0.275,
    '_safe_float': lambda v, d=0.0: float(v) if isinstance(v, (int, float)) else d,
    'parse_bounded_integer': lambda v, lo, hi: int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= int(v) <= hi else None,
}
exec(game_src[start:end], ns)
apply_lag = ns['apply_lag_compensation']

# Retrocompatibilidade com testes existentes
check(abs(apply_lag(1.0, 0) - 0.75) < 1e-9, "Compatibilidade apply_lag_compensation(1.0, 0) == 0.75")
# Premove instantaneo: server_elapsed=0.80 (poll + animacao + rede) -> 0.0 descontado!
check(abs(apply_lag(0.80, 0, budget_remaining=1.0, is_premove=True) - 0.0) < 1e-9,
      "Premove nao pode descontar tempo do jogador")
# Lance normal apos animacao de 275ms: server=0.85, client=400ms, anim=275ms -> cobra exatamente 0.40s!
check(abs(apply_lag(0.85, 400, budget_remaining=1.0, is_premove=False, anim_delay_ms=275) - 0.40) < 1e-9,
      "Animacao da peca adversaria (275ms) nao pode ser cobrada do jogador")
# Forja acima de 2s continua bloqueada
check(abs(apply_lag(5.0, 0, budget_remaining=1.0, is_premove=True) - 5.0) < 1e-9,
      "Forja acima da janela de 2s continua bloqueada")

# 3) Verificar idempotencia em claim_diploma e indice study_solved
user_src = (ROOT / 'blueprints' / 'user.py').read_text(encoding='utf-8')
check('ON CONFLICT (username, diploma_key) DO NOTHING' in user_src,
      "claim_diploma deve ser idempotente com ON CONFLICT DO NOTHING")
db_src = (ROOT / 'core' / 'db.py').read_text(encoding='utf-8')
check('study_solved_user_theme_cast_idx' in db_src,
      "core/db.py deve criar indice study_solved_user_theme_cast_idx")

print(f"test_beta332_audit: OK (3071 linhas study_solved agregadas em {dt_ms:.2f}ms)")
