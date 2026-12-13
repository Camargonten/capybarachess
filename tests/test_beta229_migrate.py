"""Beta 229 (500#402 fechado): migrate com dry-run sem DATABASE_URL
e confirmacao a prova de EOF.

O item pedia confirmacao do alvo e dry-run para nao migrar para o
banco errado por engano. A Beta 136 implementou os dois, mas o
dry-run ainda exigia DATABASE_URL definida (o sys.exit vivia no
nivel do modulo, antes do parse dos argumentos) e a confirmacao
com stdin fechado (EOFError) quebrava com traceback em vez de
cancelar. Esta rodada fecha o item: --dry-run roda sem a variavel
e sem conectar em nada; sem --yes, EOF na confirmacao cancela do
mesmo jeito que digitar outra coisa, sem escrever nada.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_migrate.py
"""
import os
import sqlite3
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


SCRIPT = os.path.join(ROOT, 'tools', 'migrate_sqlite_to_postgres.py')

with tempfile.TemporaryDirectory() as tmp:
    origem = os.path.join(tmp, 'origem.db')
    conn = sqlite3.connect(origem)
    conn.execute('CREATE TABLE games (id INTEGER PRIMARY KEY, fen TEXT)')
    conn.execute("INSERT INTO games VALUES (1, 'startpos')")
    conn.execute("INSERT INTO games VALUES (2, 'kiwipete')")
    conn.commit()
    conn.close()

    base_env = {k: v for k, v in os.environ.items()
                if k not in ('DATABASE_URL',)}
    base_env['DATABASE_PATH'] = os.path.join(tmp, 'descartavel.db')
    base_env['APP_ENV'] = 'development'

    # Dry-run sem DATABASE_URL: conta a origem e sai 0, sem exigir
    # variavel nem confirmacao (nunca conecta no PostgreSQL).
    r = subprocess.run([sys.executable, SCRIPT, '--dry-run', origem],
                       capture_output=True, text=True, env=base_env,
                       timeout=60)
    check(r.returncode == 0,
          'dry-run sem DATABASE_URL sai 0 (veio %s: %s)'
          % (r.returncode, (r.stderr or r.stdout).strip()[:200]))
    check('Dry-run: 2 linhas na origem' in r.stdout,
          'dry-run conta as linhas da origem (2)')

    # Sem --yes e com stdin fechado (EOF): cancela limpo, sem
    # traceback e sem chegar no passo 1/5 (nada escrito).
    env2 = dict(base_env)
    env2['DATABASE_URL'] = 'postgresql://alguem:segredo@host.invalid/banco'
    r2 = subprocess.run([sys.executable, SCRIPT, origem],
                        stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, env=env2, timeout=60)
    check(r2.returncode != 0, 'EOF na confirmacao sai != 0')
    check('Cancelado; nada foi escrito.' in (r2.stdout + r2.stderr),
          'EOF na confirmacao cancela com a mensagem padrao')
    check('Traceback' not in (r2.stdout + r2.stderr),
          'EOF na confirmacao nao quebra com traceback')
    check('1/5' not in r2.stdout,
          'cancelado nao chega no passo de escrita (1/5)')

    # Sem DATABASE_URL e sem --dry-run: cobra a variavel (exit != 0)
    # em vez de seguir para a confirmacao/conexao.
    r3 = subprocess.run([sys.executable, SCRIPT, origem],
                        stdin=subprocess.DEVNULL, capture_output=True,
                        text=True, env=base_env, timeout=60)
    check(r3.returncode != 0
          and 'Defina DATABASE_URL' in (r3.stdout + r3.stderr),
          'sem DATABASE_URL e sem dry-run cobra a variavel')

if errors:
    print('\n%d falha(s)' % len(errors))
    sys.exit(1)
print('\nbeta253 migrate ok')
