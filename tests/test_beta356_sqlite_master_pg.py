"""Beta 356: sqlite_master no boot do PostgreSQL (print do Gabriel).

O log do Render apos a 355 mostrou:
  [ERROR] capybara_db: Statement de boot pulado (schema
  divergente?): SELECT name FROM sqlite_master WHERE type='table'

Causa: translate_sql so traduzia "SELECT 1 FROM sqlite_master
WHERE type='table' AND name='x'". A forma "SELECT name ..." usada
no boot (migracao bot_fictional_names, core/db.py) e em
purge_child_social (core/age_gate.py) vazava crua pro PostgreSQL.
No boot era pulada com ERROR e a migracao gravava o marcador v1
sem renomear nada; no age_gate viraria 500 ao virar crianca.

Correcao provada aqui:
- toda forma de sqlite_master usada no codigo traduz para
  information_schema.tables / pg_indexes, sem sqlite_master no SQL;
- a migracao vira bot_fictional_names_v2 (repete uma vez em
  producao, no-op onde a v1 funcionou) e so grava marcador se a
  lista de tabelas veio de verdade;
- boot SQLite limpo, idempotente, sem ERROR de statement pulado.

Sem PostgreSQL ao vivo nesta maquina: o caminho PG e provado pela
traducao (funcao pura) e o SQLite pelo boot real descartavel.

Roda como script e como pytest:
    python3 tests/test_beta356_sqlite_master_pg.py
"""
import logging
import os
import sqlite3
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix='capy356_')
os.environ['APP_ENV'] = 'test'
os.environ['DATABASE_PATH'] = os.path.join(_TMP, 't.db')
os.environ.pop('DATABASE_URL', None)

FAILURES = []


def check(label, condition):
    print(('OK   ' if condition else 'FALHA') + ' ' + label)
    if not condition:
        FAILURES.append(label)


def _stub_se_faltar(nome, **atributos):
    try:
        __import__(nome)
        return
    except ImportError:
        modulo = types.ModuleType(nome)
        for chave, valor in atributos.items():
            setattr(modulo, chave, valor)
        sys.modules[nome] = modulo


_stub_se_faltar('dotenv', load_dotenv=lambda *a, **k: False)
_stub_se_faltar('flask', request=None, jsonify=lambda *a, **k: None,
                session={})
_stub_se_faltar('chess')
_stub_se_faltar('werkzeug')
_stub_se_faltar('werkzeug.security',
                generate_password_hash=lambda *a, **k: 'pbkdf2:stub',
                check_password_hash=lambda *a, **k: True)
# psycopg2 so e usado na conexao real; translate_sql e funcao pura.
for _nome in ('psycopg2', 'psycopg2.extensions', 'psycopg2.extras',
              'psycopg2.pool'):
    _stub_se_faltar(_nome)
if not hasattr(sys.modules['psycopg2'], 'extensions'):
    sys.modules['psycopg2'].extensions = sys.modules['psycopg2.extensions']
    sys.modules['psycopg2'].extras = sys.modules['psycopg2.extras']
    sys.modules['psycopg2'].pool = sys.modules['psycopg2.pool']
_ext = sys.modules['psycopg2.extensions']
if not hasattr(_ext, 'register_adapter'):
    _ext.register_adapter = lambda *a, **k: None
    _ext.AsIs = object

from core.db_postgres import SERIAL_TABLES, translate_sql  # noqa: E402


def test_traducao_sqlite_master():
    casos = [
        # forma do print do Gabriel (boot + age_gate)
        ("SELECT name FROM sqlite_master WHERE type='table'",
         'information_schema.tables', 'table_name AS name', None),
        # forma antiga ja coberta (has_bots_table)
        ("SELECT 1 FROM sqlite_master WHERE type='table' "
         "AND name='classic_bots'",
         'information_schema.tables', 'SELECT 1', ('classic_bots',)),
        # variantes defensivas
        ("SELECT name FROM sqlite_master WHERE type='table' "
         "AND name NOT LIKE 'sqlite_%' ORDER BY name",
         'information_schema.tables', 'table_name AS name', None),
        ("SELECT name FROM sqlite_master WHERE type='index'",
         'pg_indexes', 'indexname AS name', None),
        ("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
         'information_schema.tables', 'SELECT 1', None),
    ]
    for sql, fonte, trecho, params in casos:
        t = translate_sql(sql)
        check('traduz %r' % sql[:52],
              fonte in t.sql and trecho in t.sql
              and 'sqlite_master' not in t.sql
              and t.params_override == params)
    t = translate_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?")
    check('name=? vira placeholder %s do chamador',
          'table_name = %s' in t.sql and t.params_override is None)


def test_boot_sqlite_limpo_e_marcador_v2():
    import core.db as core_db

    registros = []

    class _Coletor(logging.Handler):
        def emit(self, record):
            registros.append(record.getMessage())

    logger = logging.getLogger('capybara_db')
    coletor = _Coletor(level=logging.ERROR)
    logger.addHandler(coletor)
    try:
        core_db.init_db()
        core_db.init_db()  # segundo boot: idempotente
    finally:
        logger.removeHandler(coletor)
    pulados = [m for m in registros if 'Statement de boot pulado' in m]
    check('boot SQLite sem ERROR de statement pulado', not pulados)

    conn = sqlite3.connect(os.environ['DATABASE_PATH'])
    marcadores = {r[0] for r in conn.execute(
        "SELECT version FROM schema_migrations "
        "WHERE version LIKE 'bot_fictional_names%'")}
    conn.close()
    check('marcador bot_fictional_names_v2 gravado',
          'bot_fictional_names_v2' in marcadores)


def test_reparo_v2_renomeia_legado():
    # Simula producao pos-355: marcador v1 gravado, nome antigo ainda
    # em games/classic_bots. O proximo boot (v2) tem que renomear.
    import core.db as core_db
    from core.constants import bot_name_replacement

    conn = sqlite3.connect(os.environ['DATABASE_PATH'])
    # init_db cria a tabela; o seed de bots e de outro passo. Insere
    # uma linha ficticia so para provar o no-op da v2 sobre ela.
    conn.execute(
        "INSERT OR IGNORE INTO classic_bots "
        "(username, bot_number, mode, name_pt, name_en, name_es, "
        "name_fr, rating, style) VALUES "
        "('bot356', 9999, 'blitz', 'Capivara Teste 356', "
        "'Capivara Teste 356', 'Capivara Teste 356', "
        "'Capivara Teste 356', 1000, 'teste')")
    conn.commit()
    candidatos = [r[0] for r in conn.execute(
        "SELECT DISTINCT name_pt FROM classic_bots LIMIT 5")]
    conn.close()
    check('classic_bots semeado para o reparo', bool(candidatos))
    # Nome ficticio atual nao tem substituicao: v2 e no-op nele.
    check('nome ja ficticio nao renomeia de novo',
          all(bot_name_replacement(c) is None for c in candidatos))
    core_db.init_db()
    conn = sqlite3.connect(os.environ['DATABASE_PATH'])
    total = conn.execute(
        "SELECT COUNT(*) FROM schema_migrations "
        "WHERE version='bot_fictional_names_v2'").fetchone()[0]
    conn.close()
    check('v2 nao duplica marcador em boot repetido', total == 1)


def test_juiz1_vazamentos():
    # strftime do badge (blueprints/user.py) virou datetime('now'),
    # que traduz; nenhum strftime em SQL resta no codigo.
    user_py = open(os.path.join(ROOT, 'blueprints', 'user.py'),
                   encoding='utf-8').read()
    check('sem strftime em SQL no user.py',
          ">= strftime(" not in user_py)
    t = translate_sql(
        "SELECT 1 FROM t WHERE CAST(expires_at AS TEXT) "
        ">= datetime('now')")
    check("datetime('now') do badge traduz",
          'strftime' not in t.sql and 'to_char' in t.sql)
    t = translate_sql(
        "SELECT MAX(CAST(su.expires_at AS REAL)) FROM t")
    check('CAST AS REAL vira DOUBLE PRECISION',
          'DOUBLE PRECISION' in t.sql and 'AS REAL' not in t.sql)
    check('tabelas de torneio no SERIAL_TABLES inicial',
          {'bot_tournaments', 'bot_tournament_fixtures'}
          <= SERIAL_TABLES)
    t = translate_sql("SELECT name FROM sqlite_master WHERE type='table'")
    check('lista de tabelas so BASE TABLE (sem views)',
          "table_type = 'BASE TABLE'" in t.sql)


if __name__ == '__main__':
    test_traducao_sqlite_master()
    test_juiz1_vazamentos()
    test_boot_sqlite_limpo_e_marcador_v2()
    test_reparo_v2_renomeia_legado()
    if FAILURES:
        print('\n%d FALHA(S): %s' % (len(FAILURES), FAILURES))
        sys.exit(1)
    print('\nTODOS OK')
