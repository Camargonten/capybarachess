#!/usr/bin/env python3
"""Copia os dados de um banco SQLite do Capybara Chess para o PostgreSQL (Neon, Supabase, Render...).

    DATABASE_URL='postgresql://usuario:senha@host/banco' python3 tools/migrate_sqlite_to_postgres.py [capybara.db]

- Cria o esquema no PostgreSQL se ainda não existir (mesmo código do app).
- Copia todas as tabelas preservando ids; pode ser rodado de novo (linhas já existentes são ignoradas).
- Ajusta as sequências dos ids autoincrementais.
- Tabela/coluna da origem sem correspondente no PostgreSQL aborta ANTES
  de copiar (Beta 137, 500#401), listando o que seria perdido; só
  server_state/auth_sessions são puladas de propósito (sessões e estado
  efêmero não migram).
- Depois de copiar, confere contagem origem x destino e se toda PK da
  origem existe no destino (Beta 137, 500#404); divergência sai com
  código != 0 sem aplicar as migrações finais.
- schema_migrations só é apagada depois de cópia+verificação+sequências
  (Beta 137, 500#400): falha no meio não deixa o destino sem registro
  de migração nem força reaplicar tudo sobre cópia parcial.
- NÃO altera o arquivo SQLite (aberto somente para leitura).
"""
import os
import sqlite3
import sys
import urllib.parse  # Beta 132 (500#403)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Beta 229 (500#402 fechado): a exigencia de DATABASE_URL saiu do
# nivel do modulo — o --dry-run nunca conecta no PostgreSQL, entao
# nao precisa da variavel; ela e cobrada dentro de main() so nos
# caminhos que escrevem no destino.

from core.config import BASE_DIR  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
import psycopg2.extras  # noqa: E402

BATCH = 1000
# Beta 137 (500#401): unicas tabelas puladas de proposito — estado
# efemero/sessoes nao migram. Qualquer outra tabela/coluna da origem
# sem correspondente no PostgreSQL e perda de dado: aborta listando.
INTENTIONAL_SKIPS = ('server_state', 'auth_sessions')


def _quoted(identifier):
    # Identificador vindo do sqlite_master/PRAGMA: aspas duplas com
    # escape, nunca interpolacao crua no SQL do destino.
    return '"' + str(identifier).replace('"', '""') + '"'


def _pk_key(row):
    # Normaliza PK p/ comparar origem x destino: BLOB de texto no
    # SQLite volta str no PostgreSQL; bool vira int (1/0).
    key = []
    for value in row:
        if isinstance(value, bytes):
            value = value.decode('utf-8', 'replace')
        elif isinstance(value, bool):
            value = int(value)
        key.append(value)
    return tuple(key)


def main():
    # Beta 136 (500#402): --dry-run so conta a origem (sem conectar
    # no PostgreSQL); sem --yes, mostra host/banco alvo (mascarado)
    # e pede confirmacao digitada antes de escrever qualquer coisa.
    args = [a for a in sys.argv[1:] if a not in ('--dry-run', '--yes')]
    dry_run = '--dry-run' in sys.argv
    # Beta 229 (500#402): sem DATABASE_URL so o --dry-run roda; todo
    # caminho que escreve no destino cobra a variavel aqui, antes de
    # qualquer conexao.
    if not dry_run and not os.environ.get('DATABASE_URL'):
        sys.exit("Defina DATABASE_URL (postgresql://...) antes de rodar.")
    source_path = os.path.abspath(args[0]) if args else os.path.join(BASE_DIR, 'capybara.db')
    if not os.path.exists(source_path):
        sys.exit(f"Arquivo SQLite não encontrado: {source_path}")
    if dry_run:
        source = sqlite3.connect("file:" + urllib.parse.quote(source_path) + "?mode=ro", uri=True)
        total = 0
        for (table,) in source.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            n = source.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            total += n
            print(f"   - {table}: {n} linhas")
        print(f"Dry-run: {total} linhas na origem; nada foi escrito.")
        return
    if '--yes' not in sys.argv:
        parsed = urllib.parse.urlparse(os.environ.get('DATABASE_URL', ''))
        print(f"Destino PostgreSQL: host={parsed.hostname} banco={parsed.path.lstrip('/')}")
        # Beta 229 (500#402): stdin fechado/sem tty (EOFError) cancela
        # do mesmo jeito que digitar outra coisa — nunca quebra com
        # traceback nem segue sem confirmacao.
        try:
            resposta = input("Digite MIGRAR para confirmar: ")
        except EOFError:
            resposta = ''
        if resposta.strip() != 'MIGRAR':
            sys.exit("Cancelado; nada foi escrito.")

    print("1/5 Criando o esquema no PostgreSQL...")
    init_db()
    # Beta 137 (500#400): schema_migrations NAO e apagada aqui. Antes
    # o DELETE rodava antes da copia: se a copia falhasse no meio, o
    # destino ficava sem registro de migracao e a proxima subida do
    # app reaplicava tudo sobre dados parciais. O DELETE mudou para
    # depois de copia+verificacao+sequencias, antes do init_db final.

    source = sqlite3.connect("file:" + urllib.parse.quote(source_path) + "?mode=ro", uri=True)  # Beta 132 (500#403): ?/#/%/espaco no caminho
    source.row_factory = sqlite3.Row
    tables = [row['name'] for row in source.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    # Beta 137 (500#401): pre-checagem ANTES de copiar qualquer linha.
    # Tabela da origem sem correspondente no destino (fora as puladas
    # de proposito) ou coluna sem correspondente seria perda
    # silenciosa — acumula tudo, lista e sai != 0 sem copiar nada.
    # O esquema ja foi criado (passo 1), mas nenhum dado foi escrito
    # nem schema_migrations tocada: corrigir e rodar de novo e seguro.
    with get_db() as conn:
        pg_tables = {row['table_name'] for row in conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()").fetchall()}
        pg_columns_by_table = {}
        for row in conn.execute(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = current_schema()").fetchall():
            pg_columns_by_table.setdefault(row['table_name'], set()).add(row['column_name'])

    plan = []       # (tabela, colunas_a_copiar, colunas_pk)
    skipped = []    # perdas que abortam a migracao
    for table in tables:
        if table in INTENTIONAL_SKIPS:
            print(f"   - {table}: ignorada de propósito (estado efêmero/sessões não migram)")
            continue
        if table not in pg_tables:
            skipped.append(f"tabela {table} (não existe no PostgreSQL)")
            continue
        info = source.execute(f'PRAGMA table_info({_quoted(table)})').fetchall()
        pg_columns = pg_columns_by_table.get(table, set())
        columns = [row['name'] for row in info if row['name'] in pg_columns]
        for row in info:
            if row['name'] not in pg_columns:
                skipped.append(f"coluna {table}.{row['name']} (não existe no PostgreSQL)")
        if not columns:
            skipped.append(f"tabela {table} (nenhuma coluna em comum com o PostgreSQL)")
            continue
        # PK da origem na ordem declarada (pk = posicao na chave).
        pk_columns = [row['name'] for row in sorted(
            (r for r in info if r['pk']), key=lambda r: r['pk'])]
        plan.append((table, columns, pk_columns))
    if skipped:
        print("Migração abortada antes de copiar: dado da origem sem destino seria perdido:")
        for item in skipped:
            print(f"   - {item}")
        print("Nada foi copiado. Corrija o esquema do destino (ou a origem) e rode de novo.")
        sys.exit(1)

    print("2/5 Copiando dados...")
    with get_db() as conn:
        raw = conn._raw
        cursor = raw.cursor()
        for table, columns, _pk_columns in plan:
            total = source.execute(f'SELECT COUNT(*) FROM {_quoted(table)}').fetchone()[0]
            if not total:
                print(f"   - {table}: 0 linhas")
                continue
            column_list = ", ".join(_quoted(c) for c in columns)
            insert = f'INSERT INTO {_quoted(table)} ({column_list}) VALUES %s ON CONFLICT DO NOTHING'
            before = conn.execute(f'SELECT COUNT(*) AS n FROM {_quoted(table)}').fetchone()['n']
            rows_cursor = source.execute(f'SELECT {column_list} FROM {_quoted(table)}')
            while True:
                batch = rows_cursor.fetchmany(BATCH)
                if not batch:
                    break
                psycopg2.extras.execute_values(cursor, insert, [tuple(row) for row in batch], page_size=BATCH)
            after = conn.execute(f'SELECT COUNT(*) AS n FROM {_quoted(table)}').fetchone()['n']
            copied = max(0, after - before)
            skipped_rows = total - copied
            print(f"   - {table}: {copied}/{total} linhas novas ({skipped_rows} já existiam/conflitaram; total no Postgres: {after})")

    # Beta 137 (500#404): verificacao pos-copia antes de mexer em
    # sequencia/migracao. Contagem: destino tem de ter AO MENOS as
    # linhas da origem (destino com linhas extras legitimas de uma
    # rodada anterior nao e divergencia; menos linhas e). PK: toda
    # PK da origem tem de existir no destino — pega linha pulada por
    # conflito em chave unica que nao e a PK, que a contagem sozinha
    # nao veria. Divergencia sai != 0 listando, sem apagar
    # schema_migrations nem rodar o init_db final: rodar de novo
    # depois de corrigir continua seguro (copia e idempotente).
    print("3/5 Verificando a cópia (contagem e PKs)...")
    divergences = []
    with get_db() as conn:
        raw = conn._raw
        cursor = raw.cursor()
        for table, _columns, pk_columns in plan:
            origin_total = source.execute(
                f'SELECT COUNT(*) FROM {_quoted(table)}').fetchone()[0]
            dest_total = conn.execute(
                f'SELECT COUNT(*) AS n FROM {_quoted(table)}').fetchone()['n']
            if dest_total < origin_total:
                divergences.append(
                    f"{table}: origem tem {origin_total} linhas, destino tem {dest_total}")
            if not pk_columns or not origin_total:
                if origin_total and not pk_columns:
                    print(f"   - {table}: sem PK na origem, só contagem conferida "
                          f"({origin_total} origem / {dest_total} destino)")
                continue
            pk_list = ", ".join(_quoted(c) for c in pk_columns)
            missing = []
            rows_cursor = source.execute(f'SELECT {pk_list} FROM {_quoted(table)}')
            while True:
                batch = rows_cursor.fetchmany(BATCH)
                if not batch:
                    break
                wanted = [_pk_key(tuple(row)) for row in batch]
                if len(pk_columns) == 1:
                    cursor.execute(
                        f'SELECT {_quoted(pk_columns[0])} FROM {_quoted(table)} '
                        f'WHERE {_quoted(pk_columns[0])} IN %s',
                        (tuple(key[0] for key in wanted),))
                else:
                    cursor.execute(
                        f'SELECT {pk_list} FROM {_quoted(table)} '
                        f'WHERE ({pk_list}) IN %s',
                        (tuple(wanted),))
                found = {_pk_key(tuple(row)) for row in cursor.fetchall()}
                missing.extend(key for key in wanted if key not in found)
            if missing:
                examples = ", ".join(repr(key) for key in missing[:5])
                divergences.append(
                    f"{table}: {len(missing)} PK(s) da origem ausentes no destino "
                    f"(ex.: {examples})")
            else:
                print(f"   - {table}: {origin_total} linhas na origem, "
                      f"{dest_total} no destino, PKs conferidas")
    if divergences:
        print("Verificação pós-cópia falhou; migrações finais NÃO foram aplicadas:")
        for item in divergences:
            print(f"   - {item}")
        print("Corrija a causa e rode de novo (a cópia ignora linhas já existentes).")
        sys.exit(1)

    print("4/5 Ajustando sequências de ids...")
    with get_db() as conn:
        sequence_tables = [row['table_name'] for row in conn.execute(
            """SELECT table_name FROM information_schema.columns
               WHERE table_schema = current_schema() AND column_name = 'id'
               ORDER BY table_name""").fetchall()]
        for table in sequence_tables:
            sequence = conn.execute(
                "SELECT pg_get_serial_sequence(?, 'id') AS seq", (table,)
            ).fetchone()['seq']
            if sequence:
                conn.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 0) + 1, false)")

    print("5/5 Aplicando migrações pendentes sobre os dados copiados...")
    # Beta 137 (500#400): so agora, com copia verificada e sequencias
    # ajustadas, apaga o registro p/ as migracoes rodarem sobre os
    # dados copiados no init_db final.
    with get_db() as conn:
        conn.execute("DELETE FROM schema_migrations")
    init_db()
    print("Pronto. Defina DATABASE_URL no servidor e reinicie o app.")


if __name__ == '__main__':
    main()
