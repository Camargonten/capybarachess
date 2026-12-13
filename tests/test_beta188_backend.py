"""Beta 188 (frente backend) — MELHORIAS_500 #213 FECHADO.

Contrato de traducao PostgreSQL das rotas de partida
(blueprints/game.py): todo template SQL montado do arquivo
(constantes, concatenacoes e f-strings com interpolacao virando
?) traduz sem residuo SQLite fora de literais (julianday,
datetime(, COLLATE, INSERT OR, PRAGMA, AUTOINCREMENT, rowid,
strftime, ? solto), e as formas nomeadas no item — substr,
CAST, datetime, julianday, upsert — tem traducao conferida.

A varredura achou vazamentos latentes reais (mesma classe das
Betas 54/58), corrigidos no tradutor nesta rodada: operandos
CAST(col AS TEXT) e COALESCE(CAST(...), CAST(...)) em
julianday/datetime, julianday('now', modificador) das rotas de
presenca/fila/expiracao e rowid -> ctid no desempate do
/auth/me (achievements nunca sofre UPDATE). No SQLite nada
muda: o tradutor so roda no caminho PostgreSQL.

DATABASE_PATH=<descartavel> python3 tests/test_beta189_backend.py
"""
import ast
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta189-backend.db'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from core.db_postgres import _QUOTED, translate_sql  # noqa: E402

RESIDUE = ('julianday', 'datetime(', 'collate', 'insert or',
           'pragma', 'autoincrement', 'strftime', 'group_concat')


def code_parts(sql):
    """SQL fora dos literais: onde residuo SQLite quebraria o PG."""
    return ''.join(part for index, part in enumerate(_QUOTED.split(sql))
                   if index % 2 == 0).lower()


def residue_of(sql):
    code = code_parts(sql)
    hits = [token for token in RESIDUE if token in code]
    if re.search(r'\browid\b', code):
        hits.append('rowid')
    if '?' in code:
        hits.append('?')
    return hits


def translated(sql):
    return translate_sql(sql).sql


# --- Formas vazadas corrigidas (Beta 188) -----------------------------------
shapes = [
    ("julianday CAST *86400 (fila ranqueada)",
     "SELECT CAST((julianday('now') - julianday(CAST(q.queued_at AS TEXT)))"
     " * 86400 AS INTEGER) AS s FROM ranked_queue q"),
    ("julianday CAST < julianday('now','-7 days') (revanche)",
     "SELECT id, julianday(CAST(created_at AS TEXT))"
     " < julianday('now', '-7 days') AS expired FROM rematch_requests"),
    ("julianday COALESCE CAST (presenca)",
     "SELECT 1 FROM user_presence WHERE julianday(COALESCE("
     "CAST(q.heartbeat_at AS TEXT), CAST(q.queued_at AS TEXT)))"
     " >= julianday('now', '-90 seconds')"),
    ("rowid -> ctid (conquistas)",
     "SELECT seal FROM achievements WHERE CAST(username AS TEXT) = ?"
     " ORDER BY earned_at DESC, rowid DESC LIMIT 100"),
    ("datetime CAST sem modificador (club_events)",
     "DELETE FROM club_events WHERE datetime(CAST(created_at AS TEXT))"
     " IS NULL"),
    ("julianday('now','-120 seconds') (presenca)",
     "SELECT 1 FROM user_presence WHERE julianday(CAST(p.last_seen_at AS TEXT))"
     " >= julianday('now', '-120 seconds')"),
]
for label, sql in shapes:
    out = translated(sql)
    check(not residue_of(out), f'sem residuo: {label}')

out = translated(shapes[3][1])
check('ctid DESC' in out, 'rowid vira ctid no desempate')
out = translated(shapes[1][1])
check('2440587.5) - 7.0' in out, "julianday('now','-7 days') vira epoca - 7")
out = translated(shapes[5][1])
check(f"2440587.5) - {120 * (1 / 86400.0)!r}" in out,
      "julianday('now','-120 seconds') vira epoca - 120/86400")
out = translated(shapes[0][1])
check('CAST(q.queued_at AS TEXT)::timestamp' in out,
      'CAST dentro do CASE seguro do julianday')
out = translated(shapes[2][1])
check('COALESCE(CAST(q.heartbeat_at AS TEXT),'
      ' CAST(q.queued_at AS TEXT))::text' in out,
      'COALESCE de CASTs dentro do CASE seguro')
out = translated(shapes[4][1])
check('to_char((CASE WHEN CAST(created_at AS TEXT)::text' in out,
      'datetime(CAST) sem modificador usa o CASE seguro')

# --- Formas antigas seguem traduzindo igual ---------------------------------
legacy = [
    ("julianday coluna *86400",
     "SELECT CAST((julianday('now') - julianday(queued_at)) * 86400"
     " AS INTEGER) AS s FROM ranked_queue"),
    ("julianday minutos *1440",
     "SELECT CAST((julianday('now') - julianday(last_simulation)) * 1440"
     " AS INTEGER) AS e FROM classic_profiles"),
    ("datetime(col, modificador) literal",
     "UPDATE games SET created_at = datetime(created_at, '+42 seconds')"
     " WHERE julianday(created_at) IS NOT NULL"),
    ("datetime('now','-120 seconds')",
     "SELECT 1 FROM user_presence WHERE CAST(p.last_seen_at AS TEXT)"
     " >= datetime('now', '-120 seconds')"),
]
for label, sql in legacy:
    check(not residue_of(translated(sql)), f'legado sem residuo: {label}')

# --- substr / CAST / upsert das rotas de partida ----------------------------
out = translated("SELECT 1 FROM games WHERE substr(CAST(fen AS TEXT), 1, 32)"
                 " = ?")
check('substr(CAST(fen AS TEXT), 1, 32) = %s' in out,
      'substr(CAST(...)) de partida traduz para %s')
out = translated("INSERT OR IGNORE INTO achievements (username, seal)"
                 " VALUES (?, ?)")
check('ON CONFLICT DO NOTHING' in out and 'insert or' not in out.lower(),
      'upsert INSERT OR IGNORE vira ON CONFLICT DO NOTHING')
out = translated("SELECT white_user FROM games WHERE CAST(id AS TEXT) = ?")
check('CAST(id AS TEXT) = %s' in out, 'CAST AS TEXT de partida traduz')

# --- Contrato: todo template SQL de blueprints/game.py ----------------------
def template_of(node):
    """Texto de constante/concatenacao/f-string; None se nao montavel."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            else:
                parts.append('?')
        return ''.join(parts)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = template_of(node.left), template_of(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def looks_sql(text):
    stripped = text.strip()
    if len(stripped) < 12:
        return False
    head = stripped.split(None, 1)[0].upper().strip('(')
    return head in ('SELECT', 'INSERT', 'UPDATE', 'DELETE', 'WITH',
                    'PRAGMA', 'BEGIN', 'CREATE') or bool(
        re.search(r'\b(FROM|INTO)\b', stripped, re.IGNORECASE))


game_path = os.path.join(ROOT, 'blueprints', 'game.py')
with open(game_path, encoding='utf-8') as game_file:
    tree = ast.parse(game_file.read())
templates = set()
for node in ast.walk(tree):
    if isinstance(node, (ast.Constant, ast.JoinedStr, ast.BinOp)):
        text = template_of(node)
        if text is not None and looks_sql(text):
            templates.add(text)
check(len(templates) >= 100,
      f'templates SQL de partida coletados ({len(templates)})')
failures = []
for text in sorted(templates):
    try:
        out = translated(text)
    except Exception as exc:  # upsert sem chave, forma desconhecida...
        failures.append((text[:80], f'EXC {exc}'))
        continue
    hits = residue_of(out)
    if hits:
        failures.append((text[:80], ','.join(hits)))
check(not failures,
      'nenhum residuo SQLite nos templates de partida'
      + ('' if not failures else f' ({len(failures)}: {failures[:3]})'))

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 188 (backend) verde.')
