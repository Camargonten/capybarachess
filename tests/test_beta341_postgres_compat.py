"""Beta 341: compatibilidade PostgreSQL/Neon do que admin/painel tocam.

Sem Neon ao vivo e sem segredo real: tradutor SQLite->PostgreSQL e
funcao pura (simulacao da query gerada), o boot e exercitado no
SQLite descartavel e a semantica de transacao abortada do
PostgreSQL e simulada com cursor falso fiel (erro aborta a
transacao ate ROLLBACK TO SAVEPOINT).

Correcoes provadas aqui (todas em core/db.py):
- passo opcional de boot tem savepoint de verdade: erro em passo
  que usa a conexao crua (revoke_unearned_seals) nao envenena a
  transacao de boot inteira no PostgreSQL;
- _BootCursor.rowcount/lastrowid sao do statement, nao do RELEASE;
- marcador de migracao nao e consumido quando o statement isolado
  falhou (resultado vazio por falha nao e "nada a fazer");
- sequencia SERIAL das tabelas do painel atras do MAX(id) em base
  existente e avancada no boot (so PostgreSQL, nunca volta).

Tambem trava o contrato do tradutor para o SQL das rotas admin:
placeholders, RETURNING id, upsert, LIKE ESCAPE, CURRENT_TIMESTAMP
em UTC texto, PRAGMA table_info e DDL das tabelas do painel.

Ciclo 2 (propostas P1/P2/P4/P6/P7 do relatorio postgres.md):
- P1 tabelas admin/denuncia ja nascem em SERIAL_TABLES (RETURNING
  id sem depender de traduzir o DDL antes no mesmo processo);
- P6 normalize_dsn nao rebaixa sslmode verify-ca/verify-full;
- P7 banimento le as partidas ativas ORDER BY id ASC (ordem
  deterministica de trava, sem deadlock entre dois banimentos);
- P2 resgate credita com CAST AS BIGINT + guarda atomica de teto
  int4 (migracao BIGINT completa exige db.py e os demais CAST de
  saldo, fora do escopo: teto devolve 409 e mantem o presente
  pendente em vez de 500 de overflow so no PostgreSQL);
- P4 paginacao desenhada (frente C) substitui a recusa antiga:
  total/top-200 do contrato com o painel.

Roda como script e como pytest:
    python3 tests/test_beta341_postgres_compat.py
"""
import ast
import os
import sqlite3
import sys
import tempfile
import types
from urllib.parse import parse_qs, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

_TMP = tempfile.mkdtemp(prefix='capy341_')
os.environ['APP_ENV'] = 'test'
os.environ['DATABASE_PATH'] = os.path.join(_TMP, 't.db')
os.environ.pop('DATABASE_URL', None)


def _stub_se_faltar(nome, **atributos):
    """Dependencia ausente na VM vira stub minimo so p/ importar.

    No CI/Render as dependencias reais existem e nada e stubado.
    O stub nunca executa SQL nem rede: so satisfaz o import.
    """
    try:
        __import__(nome)
        return
    except ImportError:
        modulo = types.ModuleType(nome)
        for chave, valor in atributos.items():
            setattr(modulo, chave, valor)
        sys.modules[nome] = modulo


_stub_se_faltar('dotenv', load_dotenv=lambda *a, **k: False)
# core.security (importado pelo init_db p/ PASSWORD_HASH_METHOD)
# puxa flask/chess no import; nenhum teste chama rota nem engine.
_stub_se_faltar('flask', request=None, jsonify=lambda *a, **k: None,
                session={})
_stub_se_faltar('chess')
_stub_se_faltar('werkzeug')
_stub_se_faltar('werkzeug.security',
                generate_password_hash=lambda *a, **k: 'pbkdf2:stub',
                check_password_hash=lambda *a, **k: False)
# psycopg2 so e necessario para importar o tradutor (funcao pura);
# nenhum teste abre conexao PostgreSQL de verdade.
_stub_se_faltar('psycopg2')
_stub_se_faltar('psycopg2.extensions',
                register_adapter=lambda *a, **k: None,
                AsIs=object, STATUS_READY=1)
_stub_se_faltar('psycopg2.extras')
_stub_se_faltar('psycopg2.pool')
if 'psycopg2' in sys.modules:
    _pg = sys.modules['psycopg2']
    for _sub in ('extensions', 'extras', 'pool'):
        if not hasattr(_pg, _sub) and f'psycopg2.{_sub}' in sys.modules:
            setattr(_pg, _sub, sys.modules[f'psycopg2.{_sub}'])

from core import db as core_db  # noqa: E402
from core.db_postgres import (  # noqa: E402
    SERIAL_TABLES, normalize_dsn, translate_sql)


def check(nome, ok):
    print('ok   ' if ok else 'FALHA', nome)
    assert ok, nome


class _CursorPgSimulado:
    """PostgreSQL em miniatura: erro aborta a transacao.

    Depois de um erro, todo statement levanta ate ROLLBACK TO
    SAVEPOINT (semantica real do PG, diferente do SQLite). E o que
    derrubava o boot quando um passo opcional falhava na conexao
    crua: o try/except engolia, mas a transacao seguia abortada.
    """

    def __init__(self):
        self.abortada = False
        self.executados = []
        self.description = None
        self.rowcount = -1
        self.lastrowid = None

    def fetchall(self):
        return []

    def execute(self, sql, params=()):
        texto = ' '.join(str(sql).split()).upper()
        self.executados.append(texto)
        if texto.startswith('ROLLBACK TO SAVEPOINT'):
            self.abortada = False
            return self
        if self.abortada:
            raise RuntimeError('InFailedSqlTransaction (simulado)')
        if 'ERRO_SIMULADO' in texto:
            self.abortada = True
            raise RuntimeError('statement_timeout (simulado)')
        return self


def test_passo_opcional_nao_envenena_transacao_pg():
    # Passo que usa a conexao crua (como revoke_unearned_seals) e
    # falha no meio: o boot segue e o statement seguinte roda.
    bruto = _CursorPgSimulado()
    cursor = core_db._BootCursor(bruto)

    def passo_que_falha():
        bruto.execute('SELECT ERRO_SIMULADO')

    core_db._optional_boot_step(cursor, 'passo simulado', passo_que_falha)
    check('passo opcional falho nao aborta a transacao',
          not bruto.abortada)
    check('rollback foi so ate o savepoint do passo',
          'ROLLBACK TO SAVEPOINT BETA341_OPTIONAL' in bruto.executados)
    cursor.execute('SELECT 1')
    check('statement seguinte ao passo falho roda', not cursor.failed)

    # Passo que da certo nao sofre rollback.
    bruto2 = _CursorPgSimulado()
    cursor2 = core_db._BootCursor(bruto2)
    core_db._optional_boot_step(
        cursor2, 'passo bom', lambda: bruto2.execute('SELECT 1'))
    check('passo opcional bom sem rollback',
          not any(e.startswith('ROLLBACK') for e in bruto2.executados))


def test_boot_cursor_rowcount_e_lastrowid_do_statement():
    conn = sqlite3.connect(':memory:')
    conn.row_factory = sqlite3.Row
    bruto = conn.cursor()
    bruto.execute(
        'CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, v TEXT)')
    cursor = core_db._BootCursor(bruto)
    cursor.execute("INSERT INTO t (v) VALUES ('a')")
    # Antes da Beta 341 rowcount vinha do RELEASE SAVEPOINT (-1).
    check('rowcount do INSERT isolado e 1', cursor.rowcount == 1)
    check('lastrowid do INSERT isolado preservado', cursor.lastrowid == 1)
    cursor.execute("UPDATE t SET v = 'b'")
    check('rowcount do UPDATE isolado e 1', cursor.rowcount == 1)
    cursor.execute('SELECT v FROM t')
    check('SELECT isolado bufferiza linha',
          cursor.fetchone()['v'] == 'b' and not cursor.failed)
    cursor.execute('SELECT * FROM tabela_que_nao_existe')
    check('statement falho marca failed e volta vazio',
          cursor.failed and cursor.fetchall() == []
          and cursor.rowcount == 0)
    cursor.execute("INSERT INTO t (v) VALUES ('c')")
    check('boot segue apos statement falho', not cursor.failed)


class _CursorMigracaoFalso:
    """Cursor de boot falso: SELECT pode falhar como no Neon."""

    def __init__(self, falhar_select=False, usuarios=()):
        self.falhar_select = falhar_select
        self.usuarios = list(usuarios)
        self.failed = False
        self.rowcount = 0
        self.executados = []
        self._linhas = []

    def execute(self, sql, params=()):
        texto = ' '.join(str(sql).split())
        self.executados.append(texto)
        self.failed = False
        self._linhas = []
        if 'FROM schema_migrations' in texto:
            self._linhas = []  # marcador ainda nao existe
        elif texto.startswith('SELECT username FROM users'):
            if self.falhar_select:
                self.failed = True  # timeout/lock no PG: volta vazio
            else:
                self._linhas = [{'username': u} for u in self.usuarios]
        elif texto.startswith('UPDATE users SET is_admin'):
            self.rowcount = 1
        return self

    def fetchone(self):
        return self._linhas.pop(0) if self._linhas else None

    def fetchall(self):
        linhas, self._linhas = self._linhas, []
        return linhas


def test_marcador_admin_users_nao_consumido_em_falha():
    original = core_db.ADMIN_USERS
    core_db.ADMIN_USERS = {'gabriel'}
    try:
        falho = _CursorMigracaoFalso(falhar_select=True)
        core_db._migrate_admin_users_env(falho)
        check('SELECT falho nao consome marcador ADMIN_USERS',
              not any('INSERT INTO schema_migrations' in e
                      for e in falho.executados))
        bom = _CursorMigracaoFalso(usuarios=['Gabriel', 'outra'])
        core_db._migrate_admin_users_env(bom)
        check('migracao boa concede e marca uma vez',
              sum('UPDATE users SET is_admin' in e
                  for e in bom.executados) == 1
              and any('INSERT INTO schema_migrations' in e
                      for e in bom.executados))
    finally:
        core_db.ADMIN_USERS = original


class _CursorSequenciaFalso:
    """Respostas de pg_get_serial_sequence/last_value simuladas."""

    def __init__(self, max_id, seq='public.player_gifts_id_seq',
                 last_value=1, is_called=True):
        self.max_id = max_id
        self.seq = seq
        self.last_value = last_value
        self.is_called = is_called
        self.failed = False
        self.setvals = []
        self._linha = None

    def execute(self, sql, params=()):
        texto = ' '.join(str(sql).split())
        self.failed = False
        if 'pg_get_serial_sequence' in texto:
            self._linha = {'max_id': self.max_id, 'seq': self.seq}
        elif 'last_value' in texto:
            self._linha = {'last_value': self.last_value,
                           'is_called': self.is_called}
        elif 'setval' in texto:
            self.setvals.append(params)
            self._linha = None
        return self

    def fetchone(self):
        return self._linha


def test_resync_sequencia_serial_admin():
    original = core_db.USING_POSTGRES
    try:
        core_db.USING_POSTGRES = False
        sqlite_cursor = _CursorSequenciaFalso(max_id=50, last_value=1)
        core_db._resync_admin_serial_sequences(sqlite_cursor)
        check('SQLite nao toca sequencia (nao existe)',
              sqlite_cursor.setvals == [])

        core_db.USING_POSTGRES = True
        atras = _CursorSequenciaFalso(max_id=50, last_value=1)
        core_db._resync_admin_serial_sequences(atras)
        check('sequencia atras do MAX(id) avanca nas 5 tabelas admin',
              len(atras.setvals) == len(core_db._ADMIN_SERIAL_TABLES)
              and all(p[1] == 50 for p in atras.setvals))

        frente = _CursorSequenciaFalso(max_id=50, last_value=80)
        core_db._resync_admin_serial_sequences(frente)
        check('sequencia na frente nao volta para tras',
              frente.setvals == [])

        vazia = _CursorSequenciaFalso(max_id=0, last_value=1)
        core_db._resync_admin_serial_sequences(vazia)
        check('tabela vazia nao mexe na sequencia', vazia.setvals == [])

        nunca_chamada = _CursorSequenciaFalso(
            max_id=1, last_value=1, is_called=False)
        core_db._resync_admin_serial_sequences(nunca_chamada)
        check('sequencia nunca chamada com id importado avanca',
              len(nunca_chamada.setvals) == len(core_db._ADMIN_SERIAL_TABLES))

        sem_seq = _CursorSequenciaFalso(max_id=50, seq=None)
        core_db._resync_admin_serial_sequences(sem_seq)
        check('sem sequencia (schema divergente) pula sem erro',
              sem_seq.setvals == [])
    finally:
        core_db.USING_POSTGRES = original


def test_tradutor_sql_admin():
    # DDL do boot primeiro, como no init_db: e ele que registra as
    # tabelas SERIAL novas no tradutor (ver relatorio postgres.md).
    ddl = translate_sql(
        "CREATE TABLE IF NOT EXISTS player_gifts ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, recipient TEXT NOT NULL, "
        "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)").sql
    check('DDL admin vira SERIAL + default UTC em texto',
          'SERIAL PRIMARY KEY' in ddl and 'AUTOINCREMENT' not in ddl
          and "to_char(timezone('utc', now())" in ddl
          and 'CURRENT_TIMESTAMP' not in ddl)

    presente = translate_sql(
        'INSERT INTO player_gifts (recipient, gift_type, amount) '
        'VALUES (?, ?, ?)')
    check('INSERT presente ganha RETURNING id (lastrowid/gift_id)',
          presente.returning
          and presente.sql.endswith('RETURNING id')
          and presente.sql.count('%s') == 3 and '?' not in presente.sql)

    translate_sql(
        'CREATE TABLE IF NOT EXISTS admin_users ('
        'id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE)')
    equipe = translate_sql(
        'INSERT INTO admin_users (username, role) VALUES (?, ?) '
        'ON CONFLICT (username) DO UPDATE SET role = excluded.role')
    check('upsert equipe: ON CONFLICT + RETURNING no fim',
          'ON CONFLICT (username) DO UPDATE' in equipe.sql
          and equipe.sql.endswith('RETURNING id'))

    idem = translate_sql(
        'INSERT INTO admin_idempotency (idempotency_key, endpoint) '
        'VALUES (?, ?) ON CONFLICT (idempotency_key) DO NOTHING')
    check('idempotencia sem RETURNING (PK texto, nao serial)',
          not idem.returning and 'RETURNING' not in idem.sql)

    auditoria = translate_sql(
        "SELECT id FROM admin_audit_log "
        "WHERE LOWER(CAST(target_user AS TEXT)) LIKE ? ESCAPE '\\' "
        'ORDER BY id DESC LIMIT 200').sql
    check('busca auditoria LIKE ESCAPE traduz placeholder',
          'LIKE %s' in auditoria and '?' not in auditoria)

    resgate = translate_sql(
        'UPDATE player_gifts SET status = \'claimed\', '
        'claimed_at = CURRENT_TIMESTAMP WHERE id = ?').sql
    check('CURRENT_TIMESTAMP do resgate vira texto UTC',
          "to_char(timezone('utc', now())" in resgate
          and 'CURRENT_TIMESTAMP' not in resgate)

    pragma = translate_sql('PRAGMA table_info(admin_users)')
    check('PRAGMA table_info vira information_schema',
          'information_schema.columns' in pragma.sql
          and pragma.params_override == ('admin_users',))

    alter = translate_sql(
        'ALTER TABLE admin_users ADD COLUMN '
        'totp_last_counter INTEGER NOT NULL DEFAULT -1').sql
    check('ALTER coluna nova passa verbatim p/ PG',
          alter.startswith('ALTER TABLE admin_users ADD COLUMN'))

    indice = translate_sql(
        'CREATE INDEX IF NOT EXISTS player_gifts_recip_status_idx '
        'ON player_gifts (CAST(recipient AS TEXT), '
        'CAST(status AS TEXT))').sql
    check('indice de expressao CAST passa verbatim p/ PG',
          'CAST(recipient AS TEXT)' in indice)


def test_init_db_base_existente_com_dados():
    # Base "antiga": schema atual, dados gravados, colunas novas do
    # painel removidas para simular o banco anterior a elas.
    core_db.init_db()
    conn = sqlite3.connect(os.environ['DATABASE_PATH'])
    conn.execute(
        "INSERT INTO users (username, password, coins) "
        "VALUES ('alvo341', 'x', 123)")
    conn.execute(
        "INSERT INTO player_gifts (id, recipient, gift_type, amount, "
        "sent_by, status, expires_at) VALUES "
        "(41, 'alvo341', 'camarcoins', 10, 'Gabriel', 'pending', '')")
    conn.execute(
        "INSERT INTO admin_users (username, password_hash, role) "
        "VALUES ('maria341', 'x', 'admin')")
    conn.commit()
    for tabela, coluna in (
            ('player_gifts', 'resent_by'), ('player_gifts', 'resent_at'),
            ('admin_users', 'totp_last_counter'),
            ('admin_users', 'cred_version'),
            ('admin_audit_log', 'before_val')):
        conn.execute(f'ALTER TABLE {tabela} DROP COLUMN {coluna}')
    conn.commit()
    conn.close()

    core_db.init_db()  # migracao em base existente com dados
    core_db.init_db()  # segundo boot: idempotente, sem erro

    conn = sqlite3.connect(os.environ['DATABASE_PATH'])
    conn.row_factory = sqlite3.Row
    colunas = {r['name'] for r in conn.execute(
        'PRAGMA table_info(player_gifts)')}
    check('migracao devolve resent_by/resent_at',
          {'resent_by', 'resent_at'} <= colunas)
    colunas = {r['name'] for r in conn.execute(
        'PRAGMA table_info(admin_users)')}
    check('migracao devolve totp_last_counter/cred_version',
          {'totp_last_counter', 'cred_version'} <= colunas)
    presente = conn.execute(
        'SELECT recipient, amount, status FROM player_gifts '
        'WHERE id = 41').fetchone()
    check('dado existente preservado na migracao',
          presente is not None and presente['recipient'] == 'alvo341'
          and presente['amount'] == 10
          and presente['status'] == 'pending')
    membro = conn.execute(
        'SELECT role, totp_last_counter, cred_version FROM admin_users '
        "WHERE username = 'maria341'").fetchone()
    check('membro existente ganha padroes seguros',
          membro is not None and membro['role'] == 'admin'
          and membro['totp_last_counter'] == -1
          and membro['cred_version'] == 1)
    conn.close()


def _sqls_do_admin_api():
    """Strings SQL reais do admin_api.py, extraidas por AST.

    Prova sobre o SQL que a rota executa, nao sobre copia digitada
    no teste (copia divergiria em silencio na proxima edicao).
    """
    caminho = os.path.join(ROOT, 'blueprints', 'admin_api.py')
    with open(caminho, encoding='utf-8') as arquivo:
        arvore = ast.parse(arquivo.read())
    return [no.value for no in ast.walk(arvore)
            if isinstance(no, ast.Constant)
            and isinstance(no.value, str)]


def _um_sql(sqls, trecho):
    achados = [s for s in sqls if trecho in ' '.join(s.split())]
    assert len(achados) == 1, (trecho, len(achados))
    return achados[0]


def test_ciclo2_p1_serial_tables_admin_sem_ddl():
    tabelas = ('bug_reports', 'admin_audit_log', 'admin_users',
               'player_bans', 'player_gifts', 'security_events',
               'message_reports')
    check('P1 tabelas admin/denuncia ja nascem em SERIAL_TABLES',
          all(t in SERIAL_TABLES for t in tabelas))
    # INSERT traduzido direto, sem traduzir CREATE TABLE antes: e o
    # cenario do processo que serve rota sem ter rodado o boot.
    for tabela in tabelas:
        traduzido = translate_sql(
            f'INSERT INTO {tabela} (coluna_ficticia) VALUES (?)')
        check(f'P1 INSERT em {tabela} ganha RETURNING id sem DDL',
              traduzido.returning
              and traduzido.sql.endswith('RETURNING id')
              and traduzido.sql.count('%s') == 1)


def test_ciclo2_p6_sslmode_verify_nao_rebaixa():
    def sslmode(url):
        return parse_qs(urlsplit(normalize_dsn(url)).query).get(
            'sslmode', [None])[0]

    base = 'postgresql://usuario@banco.exemplo:5432/jogo'
    check('P6 verify-full remoto e preservado',
          sslmode(base + '?sslmode=verify-full') == 'verify-full')
    check('P6 verify-ca remoto e preservado',
          sslmode(base + '?sslmode=verify-ca') == 'verify-ca')
    check('P6 VERIFY-FULL maiusculo normaliza sem rebaixar',
          sslmode(base + '?sslmode=VERIFY-FULL') == 'verify-full')
    check('P6 require remoto continua require',
          sslmode(base + '?sslmode=require') == 'require')
    check('P6 disable remoto continua subindo para require',
          sslmode(base + '?sslmode=disable') == 'require')
    check('P6 prefer remoto continua subindo para require',
          sslmode(base + '?sslmode=prefer') == 'require')
    check('P6 sem sslmode remoto ganha require',
          sslmode(base) == 'require')
    com_raiz = normalize_dsn(
        base + '?sslmode=verify-full&sslrootcert=/tmp/ca-ficticia.pem')
    check('P6 sslrootcert acompanha o verify-full preservado',
          parse_qs(urlsplit(com_raiz).query).get('sslrootcert')
          == ['/tmp/ca-ficticia.pem'])
    check('P6 host remoto via ?host= tambem preserva verify-full',
          sslmode('postgresql://usuario@localhost/jogo'
                  '?host=banco.exemplo&sslmode=verify-full')
          == 'verify-full')
    check('P6 postgres:// vira postgresql:// sem perder verify-full',
          normalize_dsn(
              'postgres://usuario@banco.exemplo/jogo'
              '?sslmode=verify-full').startswith('postgresql://')
          and sslmode('postgres://usuario@banco.exemplo/jogo'
                      '?sslmode=verify-full') == 'verify-full')
    check('P6 local sem sslmode nao ganha TLS forcado',
          sslmode('postgresql://usuario@localhost/jogo') is None)
    check('P6 local com verify-full fica como veio',
          sslmode('postgresql://usuario@localhost/jogo'
                  '?sslmode=verify-full') == 'verify-full')


def test_ciclo2_p7_banimento_ordem_deterministica():
    sql = _um_sql(_sqls_do_admin_api(),
                  'SELECT id, white_user, black_user, creator_user, status FROM games')
    check('P7 SELECT das partidas do banimento tem ORDER BY id ASC',
          'ORDER BY id ASC' in ' '.join(sql.split()))
    traduzido = translate_sql(sql)
    check('P7 ordem sobrevive a traducao p/ PostgreSQL',
          'ORDER BY id ASC' in traduzido.sql
          and traduzido.sql.count('%s') == 3)
    # Simulacao: partidas inseridas fora de ordem; os dois banimentos
    # (um por jogador) enxergam a MESMA sequencia crescente de ids,
    # que e a ordem em que o loop trava/atualiza as linhas. Beta 342:
    # desafio waiting do criador banido entra na mesma lista.
    conn = sqlite3.connect(':memory:')
    conn.execute(
        'CREATE TABLE games (id INTEGER PRIMARY KEY, white_user TEXT,'
        ' black_user TEXT, creator_user TEXT, status TEXT)')
    for gid, branca, preta, criador, status in (
            (30, 'alvo', 'rival', 'alvo', 'active'),
            (10, 'rival', 'alvo', 'rival', 'active'),
            (20, 'alvo', 'rival', 'alvo', 'active'),
            (40, 'alvo', 'outro', 'alvo', 'active'),
            (50, 'alvo', 'rival', 'alvo', 'finished'),
            (60, None, None, 'alvo', 'waiting')):
        conn.execute('INSERT INTO games VALUES (?, ?, ?, ?, ?)',
                     (gid, branca, preta, criador, status))
    ordem_alvo = [r[0] for r in conn.execute(sql, ('alvo', 'alvo', 'alvo'))]
    ordem_rival = [r[0] for r in conn.execute(sql, ('rival', 'rival', 'rival'))]
    check('P7 dois banimentos travam partidas na mesma ordem crescente',
          ordem_alvo == [10, 20, 30, 40, 60] and ordem_rival == [10, 20, 30])
    conn.close()


def test_ciclo2_p2_resgate_teto_int4_e_cast_bigint():
    sqls = _sqls_do_admin_api()
    teto = 2_147_483_647
    for coluna in ('coins', 'pentacoins'):
        sql = _um_sql(sqls, f'UPDATE users SET {coluna} =')
        plano = ' '.join(sql.split())
        check(f'P2 credito {coluna} usa CAST AS BIGINT (nao INTEGER)',
              f'CAST({coluna} AS BIGINT)' in plano
              and f'CAST({coluna} AS INTEGER)' not in plano)
        check(f'P2 credito {coluna} tem guarda atomica de teto no UPDATE',
              f'COALESCE(CAST({coluna} AS BIGINT), 0) <= ?' in plano)
        traduzido = translate_sql(sql)
        check(f'P2 credito {coluna} traduz p/ PG com 3 placeholders',
              'CAST(' in traduzido.sql and 'AS BIGINT' in traduzido.sql
              and traduzido.sql.count('%s') == 3
              and '?' not in traduzido.sql)

    # Simulacao da semantica com o SQL real da rota (SQLite): o
    # predicado decide no mesmo UPDATE, sem janela SELECT->UPDATE.
    conn = sqlite3.connect(':memory:')
    conn.execute(
        'CREATE TABLE users (username TEXT, coins INTEGER,'
        ' pentacoins INTEGER)')
    sql_coins = _um_sql(sqls, 'UPDATE users SET coins =')
    sql_penta = _um_sql(sqls, 'UPDATE users SET pentacoins =')

    def creditar(sql, valor, quem):
        return conn.execute(sql, (valor, quem, teto - valor)).rowcount

    def saldo(coluna, quem):
        return conn.execute(
            f'SELECT {coluna} FROM users WHERE username = ?',
            (quem,)).fetchone()[0]

    conn.execute("INSERT INTO users VALUES ('perto', ?, ?)",
                 (teto - 10, teto - 5))
    check('P2 credito que encosta no teto passa',
          creditar(sql_coins, 10, 'perto') == 1
          and saldo('coins', 'perto') == teto)
    check('P2 credito que cruzaria o teto nao credita (rowcount 0)',
          creditar(sql_coins, 1, 'perto') == 0
          and saldo('coins', 'perto') == teto)
    check('P2 pentacoins idem: cruzar o teto nao credita',
          creditar(sql_penta, 6, 'perto') == 0
          and saldo('pentacoins', 'perto') == teto - 5
          and creditar(sql_penta, 5, 'perto') == 1
          and saldo('pentacoins', 'perto') == teto)
    conn.execute("INSERT INTO users VALUES ('legado', NULL, '123')")
    check('P2 saldo NULL/texto legado credita como antes',
          creditar(sql_coins, 7, 'legado') == 1
          and saldo('coins', 'legado') == 7
          and creditar(sql_penta, 7, 'legado') == 1
          and saldo('pentacoins', 'legado') == 130)
    conn.execute("INSERT INTO users VALUES ('acima', ?, 0)", (teto + 1,))
    check('P2 saldo ja acima do teto (base SQLite antiga) nao credita',
          creditar(sql_coins, 1, 'acima') == 0
          and saldo('coins', 'acima') == teto + 1)
    check('P2 conta inexistente tambem volta rowcount 0 (409, sem perda)',
          creditar(sql_coins, 1, 'fantasma') == 0)
    conn.close()


def test_ciclo2_p4_limit_overview_players_mudaria_contrato():
    # Beta 342 (frente C): a paginacao DESENHADA substitui a recusa
    # antiga do P4. Overview agrega no SQL (COUNT/SUM sobre todos,
    # sem fetchall); players pagina com LIMIT/OFFSET e total por
    # COUNT com o mesmo WHERE -- total e busca alem da 1a pagina
    # continuam corretos, que era o medo do P4 original.
    fonte = open(os.path.join(ROOT, 'blueprints', 'admin_api.py'),
                 encoding='utf-8').read()
    check('P4 overview agrega no SQL e players pagina com total',
          'COALESCE(SUM(' in fonte and 'LIMIT ? OFFSET ?' in fonte
          and 'SELECT COUNT(*) AS c' in fonte
          and "'has_next'" in fonte)
    conn = sqlite3.connect(':memory:')
    conn.execute(
        'CREATE TABLE users (id INTEGER, username TEXT, coins INTEGER)')
    for i in range(250):
        conn.execute('INSERT INTO users VALUES (?, ?, 1)',
                     (i, f'jogador{i:03d}'))
    total = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    soma = conn.execute(
        'SELECT COALESCE(SUM(coins), 0) FROM users').fetchone()[0]
    pagina2 = [r[0] for r in conn.execute(
        'SELECT username FROM users ORDER BY id ASC LIMIT ? OFFSET ?',
        (200, 200))]
    busca = [r[0] for r in conn.execute(
        "SELECT username FROM users WHERE username LIKE ? "
        'ORDER BY id ASC LIMIT ? OFFSET ?', ('%jogador249%', 200, 0))]
    check('P4 total/soma sobre todos e busca alem dos 200',
          total == 250 and soma == 250
          and pagina2[0] == 'jogador200' and len(pagina2) == 50
          and busca == ['jogador249'])
    conn.close()


if __name__ == '__main__':
    for _nome, _fn in sorted(globals().items()):
        if _nome.startswith('test_') and callable(_fn):
            _fn()
    print('test_beta341_postgres_compat: OK')
