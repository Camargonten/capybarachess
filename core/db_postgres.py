"""Backend PostgreSQL para o Capybara Chess (usado quando DATABASE_URL está definida).

O código do app foi escrito com SQL no dialeto do SQLite. Em vez de reescrever ~330 consultas, esta camada
traduz o SQL na hora (com cache) e entrega objetos com a mesma interface que o app já usa:

    conn.execute(sql, params) / conn.cursor() / cursor.execute / executemany / fetchone / fetchall
    row['coluna'], row[0], row.keys(), cursor.lastrowid, cursor.rowcount

Traduções (ver `translate_sql`):
    ?                         -> %s
    datetime('now', '-N unit') / CURRENT_TIMESTAMP -> texto 'YYYY-MM-DD HH24:MI:SS' em UTC (as colunas de data
                                 continuam TEXT, igual ao SQLite, então nenhum código precisa mudar)
    INSERT OR IGNORE          -> INSERT ... ON CONFLICT DO NOTHING
    INSERT OR REPLACE         -> INSERT ... ON CONFLICT (chave) DO UPDATE (chaves em UPSERT_KEYS)
    BEGIN IMMEDIATE           -> pg_advisory_xact_lock (mesma exclusão mútua que o lock de escrita do SQLite)
    INTEGER PRIMARY KEY AUTOINCREMENT -> SERIAL PRIMARY KEY (lastrowid via RETURNING id)
    PRAGMA table_info / sqlite_master -> information_schema
    COLLATE NOCASE (em igualdade e em LIKE), MIN(a, b) / MAX(a, b) escalares,
    REAL, julianday(...) -> equivalentes do PostgreSQL
    (Beta 188: operandos CAST(col AS TEXT)/COALESCE(...) em julianday e
    datetime, julianday('now', modificador) e rowid -> ctid)

Se um dia adicionar SQL com função exclusiva do SQLite, acrescente a regra em `translate_sql`.
"""
import logging
import re
import threading
import time
from functools import lru_cache
from urllib.parse import parse_qs, urlsplit, urlunsplit, urlencode

import psycopg2
import psycopg2.extensions
import psycopg2.extras
import psycopg2.pool

logger = logging.getLogger("capybara_db")

# Datas continuam sendo TEXT 'YYYY-MM-DD HH:MM:SS' (UTC), como no SQLite.
TS_FORMAT = "'YYYY-MM-DD HH24:MI:SS'"
TS_NOW = f"to_char(timezone('utc', now()), {TS_FORMAT})"
# Chave global usada no lugar do "BEGIN IMMEDIATE" do SQLite (trava até o fim da transação).
ADVISORY_LOCK_KEY = 724001
# Chaves primárias das tabelas usadas com INSERT OR REPLACE.
UPSERT_KEYS = {
    'classic_bots': ('username', 'mode', 'bot_number'),
    'game_rating_results': ('game_id', 'username', 'kind'),
}
# Tabelas com id autoincremental; o conjunto também é preenchido ao traduzir os CREATE TABLE.
SERIAL_TABLES = {
    'users', 'direct_challenges', 'messages', 'clubs', 'club_messages',
    'club_challenges', 'rematch_requests', 'gift_requests', 'club_events',
    'club_wars', 'club_war_messages', 'club_polls', 'club_calendar_events',
    'club_invites', 'club_tournaments',
    # Beta 72: mission_awards e game_chat também têm id AUTOINCREMENT e
    # faltavam — INSERT nelas não ganhava RETURNING id no PostgreSQL.
    'mission_awards', 'game_chat',
    # Beta 341 ciclo 2 (P1): tabelas do painel/admin e de denuncia
    # tambem nascem com id AUTOINCREMENT no db.py. Sem estar aqui desde
    # o inicio, elas so entravam no conjunto quando o DDL do init_db
    # era traduzido no mesmo processo: um processo que servisse INSERT
    # sem traduzir o DDL antes (teste, script, worker futuro) gravava
    # presente/banimento/bug SEM RETURNING id e devolvia id nulo.
    'bug_reports', 'admin_audit_log', 'admin_users',
    'online_tournaments', 'online_tournament_fixtures',  # Beta 352
    'bot_tournaments', 'bot_tournament_fixtures',  # Beta 356 (juiz 1)
    'player_bans', 'player_gifts', 'security_events', 'message_reports',
    'legal_acceptances', 'guardian_consents',  # rodada 354/355
    'moderation_reports', 'moderation_sanctions', 'moderation_appeals',
    'wallet_ledger', 'shop_purchases', 'payment_orders', 'payment_events',
}

# O SQLite grava True como 1; o PostgreSQL recusaria boolean em coluna INTEGER.
psycopg2.extensions.register_adapter(bool, lambda value: psycopg2.extensions.AsIs('1' if value else '0'))

_QUOTED = re.compile(r"('(?:[^']|'')*')")
_DATETIME_OFFSET = re.compile(
    r"datetime\(\s*'now'\s*,\s*'([+-]?)(\d+)\s+(second|minute|hour|day)s?'\s*\)", re.IGNORECASE)
_DATETIME_NOW = re.compile(r"datetime\(\s*'now'\s*\)", re.IGNORECASE)
# Beta 54: o padrão antigo só traduzia `* 1440` (minutos), mas a fila
# ranqueada usa `* 86400` (segundos) — no PostgreSQL essas consultas
# quebravam com "function julianday(...) does not exist" (500 no poll da
# fila). Agora qualquer multiplicador é traduzido via EPOCH/86400*mult.
# Beta 188 (#213): operando de data/hora tambem pode ser CAST(col AS
# TEXT) ou COALESCE(CAST(...), CAST(...)) — as formas com CAST vazavam
# julianday/datetime crus para o PostgreSQL (500 latente nas rotas de
# partida assim que a DATABASE_URL for configurada).
_TS_OPERAND = (r"(?:COALESCE\(\s*CAST\(\s*[\w.]+\s+AS\s+\w+\s*\)\s*,\s*CAST\(\s*[\w.]+\s+AS\s+\w+\s*\)\s*\)"
               r"|CAST\(\s*[\w.]+\s+AS\s+\w+\s*\)|[\w.]+)")
_JULIANDAY_MINUTES = re.compile(
    r"\(\s*julianday\('now'\)\s*-\s*julianday\((" + _TS_OPERAND + r")\)\s*\)\s*\*\s*(\d+)", re.IGNORECASE)  # Beta 79: coluna qualificada; Beta 188: CAST idem
_COLLATE_NOCASE = re.compile(r"([\w.]+)\s*=\s*\?\s+COLLATE\s+NOCASE", re.IGNORECASE)
# Beta 58: a busca de jogadores usa `LIKE ? ESCAPE '\' COLLATE NOCASE`. O
# padrão de igualdade acima não casa essa forma, e o PostgreSQL não tem a
# collation "nocase": a consulta quebrava com 500 assim que a DATABASE_URL
# fosse configurada. Traduz para LOWER() dos dois lados, mantendo o ESCAPE.
_LIKE_NOCASE = re.compile(
    r"([\w.]+)\s+LIKE\s+\?\s+(?:ESCAPE\s+'\\'\s+)?COLLATE\s+NOCASE", re.IGNORECASE)
# Beta 78: coluna qualificada (q.queued_at), sem multiplicador ou com
# multiplicador direto — antes vazava julianday(...) para o PostgreSQL.
_JULIANDAY_MULT = re.compile(
    r"julianday\(\s*(" + _TS_OPERAND + r")\s*\)\s*\*\s*(\d+)", re.IGNORECASE)  # Beta 188: CAST/COALESCE idem
_JULIANDAY_BARE = re.compile(r"julianday\(\s*(" + _TS_OPERAND + r")\s*\)", re.IGNORECASE)  # Beta 188: idem
# Beta 188 (#213): julianday('now', modificador) — forma usada nas
# rotas de partida (presenca, fila, expiracao de revanche) e que
# vazava crua: nao ha padrao para julianday com segundo argumento.
_JULIANDAY_NOW_OFFSET = re.compile(
    r"julianday\(\s*'now'\s*,\s*'([+-]?)(\d+)\s+(second|minute|hour|day)s?'\s*\)", re.IGNORECASE)
_JULIANDAY_UNIT_DAYS = {'second': 1 / 86400.0, 'minute': 1 / 1440.0,
                        'hour': 1 / 24.0, 'day': 1.0}
# Beta 133: operando CAST(col AS tipo) tambem (MIN(CAST(expires_at AS
# TEXT), ?) vazava cru p/ o PG, que nao tem min() escalar de 2 args).
_SCALAR_OPERAND = r"(?:CAST\(\s*[\w.]+\s+AS\s+\w+\s*\)|[\w.]+|\?)"
_SCALAR_MIN = re.compile(r"\bMIN\(\s*(" + _SCALAR_OPERAND + r")\s*,\s*(-?\d+|" + _SCALAR_OPERAND + r")\s*\)", re.IGNORECASE)
# Beta 58: simétrico ao MIN escalar — MAX(a, b) com dois argumentos é função
# escalar no SQLite e não existe no PostgreSQL (lá MAX é agregado de um
# argumento só). Agregados MAX(coluna) não casam este padrão (sem vírgula).
_SCALAR_MAX = re.compile(r"\bMAX\(\s*(" + _SCALAR_OPERAND + r")\s*,\s*(-?\d+|" + _SCALAR_OPERAND + r")\s*\)", re.IGNORECASE)  # Beta 133: CAST idem
_JULIANDAY_NOW_MULT = re.compile(
    r"julianday\(\s*'now'\s*\)\s*\*\s*(\d+)", re.IGNORECASE)
_JULIANDAY_NOW = re.compile(r"julianday\(\s*'now'\s*\)", re.IGNORECASE)
# Beta 80 (lacunas latentes do tradutor, zero usos hoje — armadilha para
# quem adicionar SQL amanhã): datetime(col, modificador), julianday com
# literal de data, LIKE com literal e igualdade invertida com COLLATE.
_DATETIME_COL = re.compile(
    r"datetime\(\s*(" + _TS_OPERAND + r")\s*,\s*'([+-]?)(\d+)\s+(second|minute|hour|day)s?'\s*\)", re.IGNORECASE)  # Beta 188: CAST/COALESCE idem
# Beta 188 (#213): datetime(operando) sem modificador tambem vazava
# com CAST(...) (limpeza de club_events em social.py). A traducao usa
# o CASE seguro (_SAFE_TS): texto corrompido vira NULL como no SQLite.
_DATETIME_BARE = re.compile(
    r"datetime\(\s*(" + _TS_OPERAND + r")\s*\)", re.IGNORECASE)
_JULIANDAY_LITERAL = re.compile(
    r"julianday\(\s*'(\d{4}-\d{2}-\d{2}[^']*)'\s*\)(?:\s*\*\s*(\d+))?", re.IGNORECASE)
_LIKE_LITERAL_NOCASE = re.compile(
    r"([\w.]+)\s+LIKE\s+('(?:[^']|'')*')\s+(?:ESCAPE\s+'\\'\s+)?COLLATE\s+NOCASE", re.IGNORECASE)
_COLLATE_NOCASE_REV = re.compile(r"\?\s*=\s*([\w.]+)\s+COLLATE\s+NOCASE", re.IGNORECASE)
# Beta 100: COLLATE residual fora de igualdade/LIKE (ex.: ORDER BY friend
# COLLATE NOCASE do /friends) vazava cru e o PostgreSQL respondia
# 'collation "nocase" does not exist' (500) assim que a DATABASE_URL fosse
# configurada. Qualquer COLLATE NOCASE restante vira LOWER() da expressão.
_COLLATE_NOCASE_ANY = re.compile(r"([\w.]+)\s+COLLATE\s+NOCASE", re.IGNORECASE)
# Beta 100: julianday(col) com texto corrompido ('lixo') explodia no cast
# ::timestamp do PostgreSQL (500 permanente e a cura IS NULL nunca rodava);
# no SQLite julianday('lixo') é NULL. O CASE só converte o que parece data
# ISO plausível e devolve NULL no resto, espelhando o SQLite.
# Ciclo 10 (P0 PG): a regex antiga so conferia o prefixo — data com cara
# de ISO mas impossivel ('2026-02-31', '2026-01-01 25:00:00',
# '2026-01-01lixo') passava e o ::timestamp levantava
# DatetimeFieldOverflow/InvalidDatetimeFormat (500 permanente nas 38
# rotas com datetime/julianday de coluna). Agora a regex e ancorada e
# valida o calendario inteiro: ano 0001-9999 (0000 nao existe no PG),
# dia por mes (31/30/28) e 29/02 so em ano bissexto (divisivel por 4,
# seculo so se divisivel por 400), hora 00-23, min/seg 00-59, fracao e
# fuso opcionais (deslocamento ate 15:59, teto do PG). Data impossivel
# vira NULL como o lixo; no SQLite ela normalizaria (31/02 -> 03/03) —
# divergencia so em data impossivel, sem 500 (decisao do ciclo 10).
_SAFE_TS_YEAR = r"(\d{3}[1-9]|\d{2}[1-9]\d|\d[1-9]\d\d|[1-9]\d{3})"
_SAFE_TS_LEAP = r"(0[48]|[2468][048]|[13579][26])"  # %4==0 e != 00
# {0,1} em vez de ? de proposito: o SQL traduzido nao pode conter
# '?' (invariante das suites do tradutor: ? vazado = placeholder
# nao traduzido).
_SAFE_TS_RE = (
    r"^(" + _SAFE_TS_YEAR + r"-((0[13578]|1[02])-(0[1-9]|[12]\d|3[01])"
    r"|(0[469]|11)-(0[1-9]|[12]\d|30)|02-(0[1-9]|1\d|2[0-8]))"
    r"|(\d\d" + _SAFE_TS_LEAP + r"|" + _SAFE_TS_LEAP + r"00)-02-29)"
    r"((T| +)([01]\d|2[0-3]):[0-5]\d(:[0-5]\d(\.\d+){0,1}){0,1}"
    r"(Z|z|[+-](0\d|1[0-5]):[0-5]\d){0,1}){0,1} *$")
_SAFE_TS_RE_PY = re.compile(_SAFE_TS_RE)


def _safe_ts(column):
    return ("(CASE WHEN %s::text ~ '%s' THEN %s::timestamp END)"
            % (column, _SAFE_TS_RE, column))


_TABLE_INFO = re.compile(r"^\s*PRAGMA\s+table_info\(\s*(\w+)\s*\)\s*;?\s*$", re.IGNORECASE)
# Beta 356: o padrao antigo so cobria "SELECT 1 ... AND name='x'".
# A forma "SELECT name FROM sqlite_master WHERE type='table'" (boot
# da migracao de nomes ficticios em core/db.py e purge_child_social
# em core/age_gate.py) vazava crua pro PostgreSQL: no boot era
# pulada com ERROR no log do Render e a migracao gravava o marcador
# sem renomear; no age_gate viraria 500. Agora toda forma usada no
# codigo traduz: SELECT name|1, type='table'|'index', name='x' ou
# name=? opcionais, name NOT LIKE 'sqlite_%' opcional, ORDER BY name.
_SQLITE_MASTER = re.compile(
    r"^\s*SELECT\s+(name|1)\s+FROM\s+sqlite_master\s+WHERE\s+"
    r"type\s*=\s*'(table|index)'"
    r"(?:\s+AND\s+name\s*=\s*(?:'(\w+)'|(\?)))?"
    r"(?:\s+AND\s+name\s+NOT\s+LIKE\s+'sqlite_%')?"
    r"(?:\s+ORDER\s+BY\s+name)?\s*;?\s*$",
    re.IGNORECASE)
_INSERT_TABLE = re.compile(r"^\s*INSERT\s+INTO\s+(\w+)", re.IGNORECASE)
_INSERT_OR_REPLACE = re.compile(
    r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s*\(([^)]*)\)(.*)$", re.IGNORECASE | re.DOTALL)
_CREATE_TABLE = re.compile(r"^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)", re.IGNORECASE)


class Translated:
    __slots__ = ('sql', 'params_override', 'returning')

    def __init__(self, sql, params_override=None, returning=False):
        self.sql = sql
        self.params_override = params_override
        self.returning = returning


def _strip_sql_comments(sql):
    """Beta 112 (#219): remove comentários -- e /* */ fora de literais.

    Sem isto, o tradutor reescrevia dentro do comentário ('?' virava
    %s e o psycopg2 esperava parâmetro a mais; CURRENT_TIMESTAMP
    expandia e quebrava as aspas do texto). Literal com '--' dentro
    é preservado (o scanner respeita aspas simples/duplas e o escape
    por duplicação)."""
    out, i, n = [], 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch in "'\"":
            j = i + 1
            while j < n:
                if sql[j] == ch:
                    if j + 1 < n and sql[j + 1] == ch:
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append(sql[i:j])
            i = j
        elif sql.startswith('--', i):
            end = sql.find('\n', i)
            i = n if end < 0 else end
            out.append(' ')
        elif sql.startswith('/*', i):
            end = sql.find('*/', i + 2)
            i = n if end < 0 else end + 2
            out.append(' ')
        else:
            out.append(ch)
            i += 1
    return ''.join(out)


def _mask_sql_literals(sql):
    """Beta 112 (#219): troca literais '...' e "..." por marcadores.

    As regras gerais do tradutor (CURRENT_TIMESTAMP, MIN/MAX escalar,
    COLLATE NOCASE, REAL/BLOB...) só podem valer para CÓDIGO SQL, não
    para texto gravado/comparado. Mascara, traduz, restaura verbatim.
    O prefixo do marcador é escolhido fora do SQL para não colidir."""
    prefix = '__capy_lit_'
    while prefix in sql:
        prefix += 'x'
    literals, out, i, n = [], [], 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch in "'\"":
            j = i + 1
            while j < n:
                if sql[j] == ch:
                    if j + 1 < n and sql[j + 1] == ch:
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append(f'{prefix}{len(literals)}__')
            literals.append(sql[i:j])
            i = j
        else:
            out.append(ch)
            i += 1
    return ''.join(out), prefix, literals


def _restore_sql_literals(sql, prefix, literals):
    for index, literal in enumerate(literals):
        sql = sql.replace(f'{prefix}{index}__', literal)
    return sql


def _julianday_now_offset_repl(match):
    # Beta 188: julianday('now', '-7 days') em dias julianday do PG:
    # epoca de agora (mesma base das demais regras) +/- o offset.
    days = int(match.group(2)) * _JULIANDAY_UNIT_DAYS[match.group(3).lower()]
    sign = '-' if match.group(1) == '-' else '+'
    return ("((EXTRACT(EPOCH FROM timezone('utc', now())) / 86400.0 + 2440587.5)"
            f" {sign} {days!r})")


def _julianday_literal_repl(match):
    # Ciclo 10 (P0 PG): literal de data impossivel no SQL
    # (julianday('2026-02-31')) virava timestamp '...' cru e o PG
    # levantava na execucao; a mesma regex do cast seguro decide
    # aqui, em Python: impossivel vira NULL, valido traduz igual.
    if not _SAFE_TS_RE_PY.match(match.group(1)):
        return "((NULL::double precision)%s)" % (
            (" * " + match.group(2)) if match.group(2) else "")
    return ("((EXTRACT(EPOCH FROM (timestamp '%s' AT TIME ZONE 'utc'))"
            " / 86400.0 + 2440587.5)%s)" % (
                match.group(1),
                (" * " + match.group(2)) if match.group(2) else ""))


def _outside_quotes(sql, transform):
    parts = _QUOTED.split(sql)
    return ''.join(part if index % 2 else transform(part) for index, part in enumerate(parts))


@lru_cache(maxsize=2048)
def translate_sql(sql: str) -> Translated:
    text = sql.strip()

    table_info = _TABLE_INFO.match(text)
    if table_info:
        return Translated(
            "SELECT column_name AS name FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s ORDER BY ordinal_position",
            params_override=(table_info.group(1).lower(),))
    if re.match(r"^\s*PRAGMA\b", text, re.IGNORECASE):
        return Translated("SELECT 1 WHERE FALSE")
    if re.match(r"^\s*BEGIN(\s+IMMEDIATE)?\s*;?\s*$", text, re.IGNORECASE):
        return Translated("SELECT pg_advisory_xact_lock(%d)" % ADVISORY_LOCK_KEY)
    master = _SQLITE_MASTER.match(text)
    if master:
        select_name = master.group(1).lower() == 'name'
        obj_type = master.group(2).lower()
        literal_name, param_name = master.group(3), master.group(4)
        if obj_type == 'table':
            column = 'table_name'
            sql = ("SELECT %s FROM information_schema.tables "
                   "WHERE table_schema = current_schema() "
                   "AND table_type = 'BASE TABLE'"
                   % ('table_name AS name' if select_name else '1'))
        else:
            column = 'indexname'
            sql = ("SELECT %s FROM pg_indexes "
                   "WHERE schemaname = current_schema()"
                   % ('indexname AS name' if select_name else '1'))
        if literal_name:
            return Translated(
                sql + " AND %s = %%s" % column,
                params_override=(literal_name.lower(),))
        if param_name:
            # name=? do chamador: placeholder traduzido, sem override.
            return Translated(sql + " AND %s = %%s" % column)
        if select_name:
            sql += " ORDER BY name"
        return Translated(sql)

    # Beta 112 (#219): comentário não é código — sai antes de traduzir.
    text = _strip_sql_comments(text)
    # Regras que atravessam um literal ('now', modificador, ESCAPE)
    # rodam antes da máscara; elas não casam dentro de literal maior
    # porque lá a aspa viria duplicada (''now'' não casa 'now').
    text = _DATETIME_OFFSET.sub(
        lambda m: "to_char(timezone('utc', now()) %s interval '%s %s', %s)" % (
            '+' if m.group(1) == '+' else '-', m.group(2), m.group(3), TS_FORMAT), text)
    text = _DATETIME_NOW.sub(TS_NOW, text)
    text = _JULIANDAY_MINUTES.sub(
        lambda m: "(EXTRACT(EPOCH FROM (timezone('utc', now()) - (%s AT TIME ZONE 'utc'))) / 86400.0) * %s" % (_safe_ts(m.group(1)), m.group(2)), text)  # Beta 80: AT TIME ZONE 'utc'; Beta 100: cast seguro
    text = _JULIANDAY_NOW_OFFSET.sub(_julianday_now_offset_repl, text)  # Beta 188 (#213)
    text = _JULIANDAY_NOW_MULT.sub(
        lambda m: "((EXTRACT(EPOCH FROM timezone('utc', now())) / 86400.0 + 2440587.5) * %s)" % m.group(1), text)
    text = _JULIANDAY_NOW.sub(
        "(EXTRACT(EPOCH FROM timezone('utc', now())) / 86400.0 + 2440587.5)", text)
    # Ciclo 10 (P0 PG): datetime(col, modificador) tambem pelo cast
    # seguro — era o unico caminho sem CASE (so protegido pelo
    # julianday da guarda, que tambem explodia na data impossivel).
    text = _DATETIME_COL.sub(
        lambda m: "to_char(%s %s interval '%s %s', %s)" % (
            _safe_ts(m.group(1)), '+' if m.group(2) == '+' else '-', m.group(3), m.group(4), TS_FORMAT), text)
    # Beta 188: datetime(operando) sem modificador, com CASE seguro
    # (corrompido vira NULL, como o datetime do SQLite).
    text = _DATETIME_BARE.sub(
        lambda m: "to_char(%s, %s)" % (_safe_ts(m.group(1)), TS_FORMAT), text)
    text = _JULIANDAY_LITERAL.sub(_julianday_literal_repl, text)
    text = _LIKE_LITERAL_NOCASE.sub(lambda m: "LOWER(%s) LIKE LOWER(%s) ESCAPE '\\'" % (m.group(1), m.group(2)), text)
    text = _LIKE_NOCASE.sub(lambda m: "LOWER(%s) LIKE LOWER(?) ESCAPE '\\'" % m.group(1), text)
    # Daqui em diante só código: literais mascarados (#219).
    text, _lit_prefix, _literals = _mask_sql_literals(text)
    text = _JULIANDAY_MULT.sub(
        lambda m: "((EXTRACT(EPOCH FROM (%s AT TIME ZONE 'utc')) / 86400.0 + 2440587.5) * %s)" % (_safe_ts(m.group(1)), m.group(2)), text)  # Beta 80; Beta 100: cast seguro
    text = _JULIANDAY_BARE.sub(
        lambda m: "(EXTRACT(EPOCH FROM (%s AT TIME ZONE 'utc')) / 86400.0 + 2440587.5)" % _safe_ts(m.group(1)), text)  # Beta 80; Beta 100: cast seguro
    text = re.sub(r"\bCURRENT_TIMESTAMP\b", TS_NOW, text, flags=re.IGNORECASE)
    text = _COLLATE_NOCASE_REV.sub(lambda m: "LOWER(?) = LOWER(%s)" % m.group(1), text)
    text = _COLLATE_NOCASE.sub(lambda m: "LOWER(%s) = LOWER(?)" % m.group(1), text)
    text = _COLLATE_NOCASE_ANY.sub(lambda m: "LOWER(%s)" % m.group(1), text)  # Beta 100: resíduo (ORDER BY etc.)
    # Beta 188 (#213): o PostgreSQL nao tem rowid; ctid e a ordem fisica
    # de insercao e, na unica tabela que usa rowid (achievements, que
    # nunca sofre UPDATE — so INSERT/DELETE), preserva o desempate de
    # ORDER BY earned_at DESC, rowid DESC do /auth/me.
    text = re.sub(r"\browid\b", "ctid", text, flags=re.IGNORECASE)
    # Ciclo 11 (latencia admin): CAST(col AS BLOB) fora de CREATE
    # TABLE vazava cru e o PG recusava. AS BYTEA nao serve: o cast
    # texto->bytea do PG usa a sintaxe de entrada do bytea e
    # quebra justamente em texto nao-ASCII (provado no PG
    # descartavel). convert_to(col::text, 'UTF8') da os mesmos
    # bytes do blob do SQLite (LENGTH = bytes; e assim que a
    # busca nao-ASCII do painel detecta linha suja). So a forma
    # CAST(coluna AS BLOB): alias "AS blob" e literal 'AS BLOB'
    # (mascarado acima) nao sao atingidos.
    text = re.sub(r"CAST\s*\(\s*([\w.]+|\?)\s+AS\s+BLOB\s*\)",
                  r"convert_to((\1)::text, 'UTF8')",
                  text, flags=re.IGNORECASE)
    # Beta 356 (juiz 1): CAST(x AS REAL) fora de CREATE TABLE: no
    # SQLite REAL e float8, no PG e float4 (epoch quantiza em
    # passos de 128s). DOUBLE PRECISION devolve a semantica.
    text = re.sub(r"CAST\s*\(\s*([\w.]+|\?)\s+AS\s+REAL\s*\)",
                  r"CAST(\1 AS DOUBLE PRECISION)",
                  text, flags=re.IGNORECASE)
    text = _SCALAR_MIN.sub(lambda m: "LEAST(%s, %s)" % (m.group(1), m.group(2)), text)
    text = _SCALAR_MAX.sub(lambda m: "GREATEST(%s, %s)" % (m.group(1), m.group(2)), text)
    text = text.rstrip().rstrip(';')

    create = _CREATE_TABLE.match(text)
    if create:
        if re.search(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", text, re.IGNORECASE):
            table_name = create.group(1).lower()
            if table_name not in SERIAL_TABLES:
                SERIAL_TABLES.add(table_name)
                # Beta 112 (#220): INSERT traduzido ANTES deste CREATE
                # ficou em cache sem RETURNING id para sempre. Tabela
                # serial nova invalida o cache de tradução.
                translate_sql.cache_clear()
        text = re.sub(r"INTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT", "SERIAL PRIMARY KEY", text, flags=re.IGNORECASE)
        text = re.sub(r"\bREAL\b", "DOUBLE PRECISION", text, flags=re.IGNORECASE)
        text = re.sub(r"\bBLOB\b", "BYTEA", text, flags=re.IGNORECASE)

    replace = _INSERT_OR_REPLACE.match(text)
    if replace:
        table, columns, rest = replace.group(1).lower(), [c.strip() for c in replace.group(2).split(',')], replace.group(3)
        keys = UPSERT_KEYS.get(table)
        if not keys:
            raise ValueError(f"INSERT OR REPLACE em '{table}' sem chave em UPSERT_KEYS (core/db_postgres.py)")
        updates = ', '.join(f"{c} = EXCLUDED.{c}" for c in columns if c not in keys)
        text = (f"INSERT INTO {table} ({', '.join(columns)}){rest} "
                f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {updates}")
    elif re.match(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO", text, re.IGNORECASE):
        text = re.sub(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", text, flags=re.IGNORECASE) + " ON CONFLICT DO NOTHING"

    returning = False
    insert = _INSERT_TABLE.match(text)
    if insert and insert.group(1).lower() in SERIAL_TABLES and 'RETURNING' not in text.upper():
        text += " RETURNING id"
        returning = True

    text = _restore_sql_literals(text, _lit_prefix, _literals)  # Beta 112 (#219)
    text = _outside_quotes(text, lambda part: part.replace('%', '%%').replace('?', '%s'))
    # '%' dentro de literais também precisa ser escapado por causa da interpolação do psycopg2.
    text = _QUOTED.sub(lambda m: m.group(1).replace('%%', '%').replace('%', '%%'), text)
    return Translated(text, returning=returning)


class PGCursor:
    """Cursor com a interface do sqlite3 (execute devolve o próprio cursor)."""

    def __init__(self, raw):
        self._raw = raw
        self.lastrowid = None

    def execute(self, sql, params=()):
        self._executemany_rowcount = None
        translated = translate_sql(sql)
        values = translated.params_override if translated.params_override is not None else tuple(params or ())
        self._raw.execute(translated.sql, values)
        if translated.returning:
            row = self._raw.fetchone()
            self.lastrowid = row[0] if row else None
        return self

    def executemany(self, sql, seq_of_params):
        translated = translate_sql(sql)
        rows = [tuple(p) for p in seq_of_params]
        psycopg2.extras.execute_batch(self._raw, translated.sql, rows, page_size=500)
        # Beta 129 (500#390): rowcount/lastrowid comparaveis ao SQLite
        # (execute_batch nao popula nenhum dos dois de forma util).
        self._executemany_rowcount = len(rows)
        self.lastrowid = None
        return self

    def fetchone(self):
        return self._raw.fetchone() if self._raw.description else None

    def fetchall(self):
        return self._raw.fetchall() if self._raw.description else []

    def fetchmany(self, size=None):
        # Beta 128 (500#389): size=0 explícito é "nenhuma linha" (como
        # no psycopg2), não o padrão do cursor; negativo idem, sem
        # consumir linhas. size=None mantém o padrão (arraysize).
        if size is None:
            return self._raw.fetchmany()
        if isinstance(size, bool):
            raise TypeError('fetchmany size deve ser inteiro')
        size = int(size)
        if size <= 0:
            return []
        return self._raw.fetchmany(size)

    def __iter__(self):
        return iter(self.fetchall())

    @property
    def rowcount(self):
        if getattr(self, '_executemany_rowcount', None) is not None:
            return self._executemany_rowcount
        return self._raw.rowcount

    @property
    def description(self):
        return self._raw.description

    def close(self):
        self._raw.close()


class PGConnection:
    """Conexão do pool com a interface do sqlite3.Connection que o app usa."""

    def __init__(self, raw, pool):
        self._raw = raw
        self._pool = pool
        self._closed = False  # Beta 72: close() repetido não libera 2x
        self._cursors = []  # Beta 129 (500#391)

    def cursor(self):
        return PGCursor(self._raw.cursor())

    def execute(self, sql, params=()):
        # Beta 129 (500#391): cursor rastreado e fechado no close() da
        # conexao — antes cada execute vazava um cursor do psycopg2.
        cursor = self.cursor()
        self._cursors.append(cursor)
        return cursor.execute(sql, params)

    def executemany(self, sql, seq_of_params):
        cursor = self.cursor()
        self._cursors.append(cursor)
        return cursor.executemany(sql, seq_of_params)

    def commit(self):
        # Beta 77: nunca commitar conexão já devolvida ao pool (poderia
        # ser a transação de outra requisição).
        # Beta 136 (500#392): pos-close nao e mais silencioso — escrita
        # perdida deixa rastro no log.
        if self._closed:
            logger.warning("commit() apos close() na conexao PostgreSQL; ignorado.")
            return
        self._raw.commit()

    def rollback(self):
        if self._closed:
            logger.warning("rollback() apos close() na conexao PostgreSQL; ignorado.")
            return
        self._raw.rollback()

    def close(self):
        if not self._closed:
            self._closed = True
            for cursor in self._cursors:  # Beta 129 (500#391)
                try:
                    cursor.close()
                except Exception:
                    pass
            self._cursors = []
            self._pool.release(self._raw)


class PostgresPool:
    """Pool de conexões (evita abrir TLS a cada requisição) com reconexão de conexões ociosas derrubadas."""

    IDLE_CHECK_SECONDS = 120
    # Beta 72: espera máxima por uma conexão livre antes de desistir.
    ACQUIRE_WAIT_SECONDS = 5.0

    def __init__(self, dsn: str, max_connections: int = 6):
        self._dsn = normalize_dsn(dsn)
        # Beta 72: tamanho inválido não derruba o boot nem cria pool vazio.
        try:
            max_connections = int(max_connections)
        except (TypeError, ValueError):
            max_connections = 6
        max_connections = max(1, min(50, max_connections))
        self._max_connections = max_connections
        # Beta 290: o pooler do Neon (PgBouncer, host com -pooler)
        # recusa startup parameters via options e o boot morria com
        # "unsupported startup parameter: statement_timeout" (foi o
        # que derrubou o primeiro deploy da 289). Na conexao pooled
        # os tetos via options saem -- o pooler ja limita a sessao --
        # e na direta seguem como na Beta 129 (500#394).
        _connect_kwargs = dict(
            cursor_factory=psycopg2.extras.DictCursor,
            keepalives=1, keepalives_idle=30, keepalives_interval=10,
            keepalives_count=3, connect_timeout=15)
        if not _is_pooled_dsn(self._dsn):
            _connect_kwargs['options'] = (
                '-c statement_timeout=30000 -c lock_timeout=10000 '
                '-c idle_in_transaction_session_timeout=60000')
        self._pool = psycopg2.pool.ThreadedConnectionPool(
            1, max_connections, self._dsn, **_connect_kwargs)
        self._last_used = {}
        self._released_ids = set()  # Beta 129 (500#393)
        # Beta 72: o getconn() do psycopg2 levanta PoolError NA HORA quando
        # o pool esgota — um pico virava 500 imediato mesmo liberando uma
        # conexão milissegundos depois. O semáforo faz acquire() ESPERAR
        # (com timeout) por uma conexão livre, como um pool de verdade.
        self._slots = threading.BoundedSemaphore(max_connections)

    def acquire(self) -> PGConnection:
        if not self._slots.acquire(timeout=self.ACQUIRE_WAIT_SECONDS):
            raise psycopg2.pool.PoolError(
                "pool de conexões esgotado após espera de "
                f"{self.ACQUIRE_WAIT_SECONDS:.0f}s")
        try:
            # Beta 112 (#220): TODA conexão entregue é checada. Antes,
            # após descartar 3 mortas, a 4ª voltava sem checagem — e
            # podia ser justamente outra morta (500 na primeira query).
            for _ in range(10):
                raw = self._pool.getconn()
                idle_for = time.time() - self._last_used.get(id(raw), 0)
                if raw.closed or (idle_for > self.IDLE_CHECK_SECONDS and not self._alive(raw)):
                    self._last_used.pop(id(raw), None)
                    self._pool.putconn(raw, close=True)
                    continue
                getattr(self, '_released_ids', set()).discard(id(raw))  # Beta 129 (500#393)
                return PGConnection(raw, self)
            raise psycopg2.pool.PoolError(
                "pool sem conexão viva após descartar conexões mortas")
        except Exception:
            self._slots.release()
            raise

    @staticmethod
    def _alive(raw) -> bool:
        try:
            with raw.cursor() as cursor:
                cursor.execute("SELECT 1")
            raw.rollback()
            return True
        except Exception:
            return False

    def release(self, raw):
        # Beta 129 (500#393): release direto repetido corrompia o pool
        # (mesma conexao entregue a dois). So libera quem esta fora:
        # o psycopg2 marca _used; sem a marca, e duplicado/estranho.
        _released = getattr(self, '_released_ids', None)
        if _released is None:
            _released = self._released_ids = set()
        if id(raw) in _released:
            return
        _released.add(id(raw))
        if len(_released) > 1000:
            self._released_ids = {id(raw)}
        self._last_used[id(raw)] = time.time()
        if len(self._last_used) > 1000:  # Beta 72: ids reciclados não acumulam
            self._last_used.clear()
            self._last_used[id(raw)] = time.time()
        try:
            if not raw.closed and raw.status != psycopg2.extensions.STATUS_READY:
                raw.rollback()
        except Exception:
            pass
        try:
            self._pool.putconn(raw, close=bool(raw.closed))
        finally:
            # Beta 72: libera a vaga do semáforo (ver acquire).
            try:
                self._slots.release()
            except ValueError:
                pass


def _is_pooled_dsn(url: str) -> bool:
    """Beta 290: host efetivo (hostname ou ?host=) de pooler.

    Neon pooled usa sufixo -pooler no endpoint; Supabase pooler usa
    host pooler.* -- nos dois, startup parameter via options e
    recusado/ignorado pelo PgBouncer em transaction pooling.
    """
    try:
        parts = urlsplit(url)
        query = parse_qs(parts.query)
        host = ((query.get('host') or [''])[0]
                or (parts.hostname or '')).lower()
    except Exception:
        return False
    return '-pooler' in host or host.startswith('pooler.')


def normalize_dsn(url: str) -> str:
    """Aceita postgres:// ou postgresql://; exige TLS em hosts remotos (Neon, Supabase, Render)."""
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    host = (parts.hostname or '').lower()
    # Beta 96: ?host= remoto nao e local; sslmode=disable remoto e downgrade.
    query_host = (query.get('host') or [''])[0].lower()
    effective = query_host or host
    is_local = effective in ('', 'localhost', '127.0.0.1', '::1') or effective.startswith('/')
    if not is_local:
        # Beta 341 ciclo 2 (P6): nunca REBAIXAR a verificacao de
        # certificado que ja veio na URL. Antes verify-ca/verify-full
        # viravam 'require' em silencio (TLS sem conferir o
        # certificado). Ausente, 'disable', 'prefer' e afins continuam
        # subindo para 'require' em host remoto; os demais parametros
        # (ex.: sslrootcert) sao preservados como vieram.
        sslmode_atual = (query.get('sslmode') or [''])[-1].strip().lower()
        query['sslmode'] = [
            sslmode_atual if sslmode_atual in ('verify-ca', 'verify-full')
            else 'require']
        url = urlunsplit(parts._replace(query=urlencode(query, doseq=True)))
    return url
