import datetime
"""Banco SQLite (padrão) e fachada de conexão/travas.

init_db cria schema e aplica migrações/curas idempotentes no boot.
get_db entrega conexão com commit/rollback automático; no PostgreSQL
a mesma interface é servida por core/db_postgres.py, que traduz o SQL.
Travas: BEGIN IMMEDIATE (global) e begin_scoped_transaction (por
usuário/partida) — ordem fixa global -> escopo para não dar deadlock.
"""
import atexit
import hashlib
import logging
import math
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from core.config import ADMIN_USERS, DATABASE_PATH, DATABASE_URL, USING_POSTGRES  # Beta 151 (500#81)
from core.constants import INITIAL_FEN  # Beta 158 (300#41/#95): DEFAULT de games.fen sem literal copiado
from core.metrics import record_counter  # Beta 227 (500#220): contador db_busy no funil get_db

# Exceções de violação de unicidade, em qualquer um dos dois bancos.
if USING_POSTGRES:
    import psycopg2
    IntegrityError = (sqlite3.IntegrityError, psycopg2.IntegrityError)
else:
    IntegrityError = (sqlite3.IntegrityError,)

logger = logging.getLogger('capybara_db')  # Beta 112 (#218): boot avisa índice pulado

# Ciclo 9 (latencia cadastro/nome/canonical/login): backfill das
# colunas de esqueleto/fold em lotes com orcamento por boot — o boot
# roda sob pg_advisory_xact_lock e nao pode segurar os outros
# workers varrendo a tabela inteira; o que faltar fica NULL e a
# leitura cai no fallback das linhas NULL (correto em qualquer
# estagio, custo O(restante)). Lote de 5.000 medido em 38-63 ms.
NAME_SKELETON_BACKFILL_BATCH = 5000
NAME_SKELETON_BACKFILL_BUDGET_SECONDS = 0.5
# Ciclo 11 (latencia clube): mesmo molde p/ clubs.name_skeleton/
# tag_skeleton (criacao/troca de tag varriam todos os clubes dentro
# do BEGIN IMMEDIATE). Contrato de escrita externa (reconciliacao
# com o painel separado / SQL manual): quem renomear clube ou trocar
# tag fora deste codigo grava name_skeleton/tag_skeleton junto OU
# anula a coluna p/ NULL (o fallback NULL da leitura e o backfill
# do boot curam); esqueleto velho nao-NULL nao e detectado.
CLUB_SKELETON_BACKFILL_BATCH = 5000
CLUB_SKELETON_BACKFILL_BUDGET_SECONDS = 0.5

_pg_pool = None
_pg_pool_lock = threading.Lock()
_wal_checked_paths = set()  # Beta 136 (500#203)
_heartbeat_started = False  # Beta 136 (300#57): singleton
_heartbeat_lock = threading.Lock()
# Beta 289 (500#203/#388): atividade real no banco (qualquer conexao
# fora do proprio heartbeat) e estado ocioso. Sem atividade e sem
# partida/desafio/revanche p/ congelar, o heartbeat para de tocar o
# banco: no Postgres isso permite scale-to-zero e nao gasta cota; no
# SQLite some a escrita a cada 15 s a toa. A primeira atividade apos
# o ocioso grava o heartbeat na hora (sincrono, 1x), entao o carimbo
# nunca fica velho com partida nova em andamento.
_last_db_activity_monotonic = time.monotonic()
_heartbeat_idle = False
_heartbeat_activity_lock = threading.Lock()
_heartbeat_suppress = threading.local()


def _postgres_pool():
    global _pg_pool
    if _pg_pool is None:
        with _pg_pool_lock:
            if _pg_pool is None:
                from core.db_postgres import PostgresPool
                # Beta 72: DB_POOL_SIZE inválido cai no padrão (10) em vez
                # de derrubar o boot com ValueError; fora do intervalo, limita.
                try:
                    pool_size = int(os.environ.get('DB_POOL_SIZE', 20))  # Beta 294: menos espera no pool
                except (TypeError, ValueError):
                    pool_size = 20
                pool_size = max(1, min(50, pool_size))
                _pg_pool = PostgresPool(DATABASE_URL, max_connections=pool_size)
    return _pg_pool


def _note_db_activity() -> None:
    """Beta 289 (500#203/#388): marca uso real do banco.

    Chamado por get_db_connection (funil unico). O proprio heartbeat
    roda com suppress ligado e nao se auto-sustenta. Ao sair do
    ocioso, grava o heartbeat sincronamente uma vez: se o processo
    cair logo depois da primeira requisicao, o congelamento usa um
    carimbo fresco, nao o de horas atras. Falha aqui nunca derruba
    a requisicao que so queria uma conexao.
    """
    global _last_db_activity_monotonic, _heartbeat_idle
    if getattr(_heartbeat_suppress, 'active', False):
        return
    with _heartbeat_activity_lock:
        _last_db_activity_monotonic = time.monotonic()
        _wake = _heartbeat_idle
        if _wake:
            _heartbeat_idle = False
    if _wake:
        try:
            record_heartbeat()
        except Exception:
            logger.exception("Falha ao gravar heartbeat ao sair do ocioso.")


# Beta 348 (latencia): escrita detectada p/ nao commitar leitura pura.
# Conservador de proposito: na duvida conta como escrita (commita como
# antes). So SELECT/VALUES/EXPLAIN/WITH sem palavra de escrita e sem
# funcao com efeito colateral (advisory lock/setval/nextval) e leitura;
# BEGIN/SAVEPOINT contam como escrita p/ a trava sair no fim do
# contexto, como sempre saiu. Falso positivo (palavra dentro de
# literal) so custa o commit antigo; falso negativo perderia escrita
# no rollback da leitura -- por isso a lista e larga.
# Volta do juiz 348: pg_try_advisory_* (o \b antes de advisory nao
# casava dentro de pg_try_...), set_config, SELECT ... INTO (cria
# tabela no Postgres) e SELECT ... FOR SHARE/UPDATE/NO KEY UPDATE/
# KEY SHARE (trava de linha so sai no fim da transacao) tambem sao
# escrita p/ este fim -- nenhum aparece no codigo hoje, e trava
# futura nao pode virar "leitura pura" segurada ate o teardown.
_SQL_WRITE_WORDS = re.compile(
    r'\b(insert|update|delete|replace|create|drop|alter|vacuum|'
    r'reindex|attach|detach|truncate|grant|revoke|merge|call|do|'
    r'setval|nextval|set_config|into)\b'
    r'|\w*advisory\w*'
    r'|\bfor\s+(?:share|update|no\s+key\s+update|key\s+share)\b',
    re.IGNORECASE)
_SQL_FIRST_WORD = re.compile(r'[A-Za-z]+')


def _sql_is_write(sql) -> bool:
    text = sql if isinstance(sql, str) else ''
    # Comentarios de linha/bloco e parenteses iniciais nao escondem o
    # verbo: pula ate a primeira palavra de verdade.
    while True:
        text = text.lstrip(' \t\r\n(')
        if text.startswith('--'):
            newline = text.find('\n')
            if newline < 0:
                return True
            text = text[newline + 1:]
        elif text.startswith('/*'):
            end = text.find('*/')
            if end < 0:
                return True
            text = text[end + 2:]
        else:
            break
    match = _SQL_FIRST_WORD.match(text)
    if not match:
        return True
    if match.group(0).upper() not in ('SELECT', 'VALUES', 'EXPLAIN', 'WITH'):
        return True
    return bool(_SQL_WRITE_WORDS.search(text))


class _TrackedCursor:
    """Cursor que marca a conexao dona como suja ao escrever."""

    def __init__(self, raw, owner):
        object.__setattr__(self, '_raw', raw)
        object.__setattr__(self, '_owner', owner)

    def execute(self, sql, params=()):
        if _sql_is_write(sql):
            self._owner._dirty = True
        return self._raw.execute(sql, params)

    def executemany(self, sql, seq_of_params):
        if _sql_is_write(sql):
            self._owner._dirty = True
        return self._raw.executemany(sql, seq_of_params)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, '_raw'), name)

    def __setattr__(self, name, value):
        if name.startswith('_'):
            object.__setattr__(self, name, value)
        else:
            setattr(object.__getattribute__(self, '_raw'), name, value)

    def __iter__(self):
        return iter(self._raw)


class _TrackedConnection:
    """Conexao (SQLite ou PG) com rastro de escrita/fechamento.

    Beta 348 (latencia): get_db usa _dirty p/ nao commitar leitura
    pura e _closed p/ nao reusar conexao fechada na mao (/move fecha
    a sua enquanto o bot pensa). Todo o resto delega p/ a conexao
    crua, inclusive row_factory/in_transaction/total_changes.
    """

    def __init__(self, raw):
        object.__setattr__(self, '_raw', raw)
        object.__setattr__(self, '_dirty', False)
        object.__setattr__(self, '_closed', False)
        object.__setattr__(self, '_request_state', None)

    def execute(self, sql, params=()):
        if _sql_is_write(sql):
            self._dirty = True
        return self._raw.execute(sql, params)

    def executemany(self, sql, seq_of_params):
        if _sql_is_write(sql):
            self._dirty = True
        return self._raw.executemany(sql, seq_of_params)

    def executescript(self, script):
        self._dirty = True
        return self._raw.executescript(script)

    def cursor(self, *args, **kwargs):
        return _TrackedCursor(self._raw.cursor(*args, **kwargs), self)

    def commit(self):
        result = self._raw.commit()
        self._dirty = False
        return result

    def rollback(self):
        result = self._raw.rollback()
        self._dirty = False
        return result

    def close(self):
        if self._closed:
            return
        self._closed = True
        state = self._request_state
        if state is not None and state.get('conn') is self:
            state['conn'] = None
        return self._raw.close()

    def __enter__(self):
        self._raw.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        result = self._raw.__exit__(exc_type, exc, tb)
        self._dirty = False
        return result

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, '_raw'), name)

    def __setattr__(self, name, value):
        if name.startswith('_'):
            object.__setattr__(self, name, value)
        else:
            setattr(object.__getattribute__(self, '_raw'), name, value)


def get_db_connection():
    _note_db_activity()  # Beta 289 (500#203/#388)
    if USING_POSTGRES:
        return _TrackedConnection(_postgres_pool().acquire())
    database_directory = os.path.dirname(DATABASE_PATH) or '.'
    os.makedirs(database_directory, exist_ok=True)
    if not os.access(database_directory, os.W_OK):
        raise PermissionError(f"O diretório do banco SQLite não permite escrita: {database_directory}")
    # Beta 129 (500#385): arquivo do banco so do dono (0600) — antes
    # nascia com a permissao padrao do processo, legivel p/ outros
    # usuarios da maquina. Cria vazio com modo restrito se nao existe;
    # existente e apertado uma vez (best-effort, FS pode nao suportar).
    if DATABASE_PATH != ':memory:':
        try:
            fd = os.open(DATABASE_PATH, os.O_CREAT | os.O_RDWR, 0o600)
            os.close(fd)
            os.chmod(DATABASE_PATH, 0o600)
        except OSError:
            pass
    conn = sqlite3.connect(DATABASE_PATH, timeout=10.0)
    conn.row_factory = sqlite3.Row
    # Beta 136 (500#203): journal_mode=WAL e persistente no arquivo;
    # repetir a cada conexao custava escrita/lock. Uma vez por
    # caminho por processo (com a conferencia da Beta 129).
    if DATABASE_PATH not in _wal_checked_paths:
        _mode = conn.execute("PRAGMA journal_mode = WAL").fetchone()
        if not _mode or str(_mode[0]).lower() != 'wal':
            logger.warning("SQLite journal_mode=%s (esperado wal) em %s",
                           _mode[0] if _mode else None, DATABASE_PATH)
        else:
            _wal_checked_paths.add(DATABASE_PATH)
            # Beta 137 (500#387): checkpoint passivo 1x por processo no
            # boot (nao bloqueia leitor/escritor; busy so adia p/ proximo
            # boot) — sem isto o -wal so encolhia no fechamento limpo.
            try:
                conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
            except Exception:
                pass
    # Beta 137 (500#387): teto do -wal apos checkpoint (8 MiB); pragma
    # por conexao, barato e sem IO, por isso fora do bloco 1x acima.
    conn.execute("PRAGMA journal_size_limit = 8388608")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA foreign_keys = ON")
    # Beta 136 (500#211, parcial): cache maior + temp em memoria
    # (seguros). Beta 228 (500#211 fechado): synchronous=NORMAL em
    # WAL — padrao seguro consagrado (Postgres-like): o banco segue
    # consistente mesmo sem energia; no pior caso perde a ultima
    # transacao nao checkpointada, nunca corrompe. FULL so atrasava
    # cada escrita do jogo (heartbeat, lances) sem ganho pratico.
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA cache_size = -8000")
    conn.execute("PRAGMA temp_store = MEMORY")
    return _TrackedConnection(conn)

def sql_placeholders(count: int) -> str:
    """Beta 142 (300#102): placeholders de IN (...) numa fonte so.

    Antes cada rota montava ','.join(['?'] * n) na mao (6+ copias);
    lista vazia devolve '' e quem chama decide o fallback (IN ('')
    ou nao consultar), como ja fazia."""
    return ','.join(['?'] * max(0, int(count)))


def insert_game(conn, *, game_id, white_user, black_user, creator_user,
                creator_color='random', game_type, time_initial,
                time_increment, white_time, black_time, last_move_time,
                fen=INITIAL_FEN, history='[]', turn='w', status,
                bot_number=0, bot_rating=500, bot_seal='',
                classic_mode='', classic_bot_number=0, rated=0,
                restored=0):
    """Beta 166 (300#41/#95): INSERT de partida numa fonte so.

    Antes os 8 caminhos que criam partida (bot, PvP aguardando, fila
    ranqueada x2, revanche, restauracao, desafio direto e desafio de
    clube) copiavam o INSERT com listas de colunas divergentes — uma
    coluna nova ou um padrao mudado precisava ser lembrado em cada
    copia. Agora as diferencas reais sao parametros nomeados e os
    padroes aqui sao exatamente os DEFAULTs do schema (bot_rating
    500, classic_mode '', rated/restored 0...), entao a linha gravada
    e identica a de cada INSERT antigo, inclusive nas colunas que
    alguns caminhos omitiam. Roda na transacao do chamador (conn ja
    aberta, com as travas dele), sem commit proprio: quem chama
    continua dono de rollback/claim depois do INSERT."""
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "creator_color, game_type, time_initial, time_increment, "
        "white_time, black_time, last_move_time, fen, history, turn, "
        "status, bot_number, bot_rating, bot_seal, classic_mode, "
        "classic_bot_number, rated, restored) VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, "
        "?, ?)",
        (game_id, white_user, black_user, creator_user, creator_color,
         game_type, time_initial, time_increment, white_time, black_time,
         last_move_time, fen, history, turn, status, bot_number,
         bot_rating, bot_seal, classic_mode, classic_bot_number, rated,
         restored))


def begin_scoped_transaction(conn, scope: str) -> None:
    """Trava só o recurso necessário no Postgres; SQLite usa sua trava de escrita."""
    if USING_POSTGRES:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (str(scope),))  # Beta 135 (500#212)
    elif not conn.in_transaction:
        # Beta 72: quem já abriu a transação de escrita (BEGIN IMMEDIATE,
        # ex.: reset/delete) pode pedir a trava de escopo em seguida sem
        # "cannot start a transaction within a transaction" no SQLite.
        conn.execute("BEGIN IMMEDIATE")


def lock_user_games_pair(conn, first_username, second_username) -> None:
    """Beta 68: trava COMUM dos dois jogadores para criar partida PvP ativa.

    Cada caminho que ativa uma partida entre jogadores conferia "ninguém
    tem partida ativa" sob a sua própria trava (jogo, par de revanche,
    trava global...) — e o poll da fila, sob nenhuma. No PostgreSQL
    (READ COMMITTED) dois caminhos diferentes liam "sem ativa" ao mesmo
    tempo e criavam duas partidas ativas para o mesmo jogador. Agora
    todos tomam as travas `user-games:{a}` e `user-games:{b}` (em ordem
    de nome, para não travar em ciclo) ANTES da conferência: quem chega
    depois espera e relê o estado já commitado. No SQLite a transação
    já segura a trava de escrita (BEGIN IMMEDIATE inicial ou a escrita
    implícita do poll), então não há nada a pedir de novo.
    """
    pair = sorted({str(first_username or ''), str(second_username or '')} - {''})
    if USING_POSTGRES:
        for name in pair:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(?, 0))", (f"user-games:{name}",))  # Beta 135 (500#212)
    elif pair and not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")


def _is_own_closed_error(error) -> bool:
    """Beta 135 (500#386): so o fechamento PROPRIO e engolido.

    O /move fecha/devolve a conexao enquanto o bot pensa e o contexto
    depois tenta commit/rollback nela: no SQLite isso e exatamente
    ProgrammingError 'Cannot operate on a closed database.' (no PG o
    wrapper ja e no-op apos close). Erro generico contendo 'closed'
    (ex.: 'connection closed by server' num commit real) NAO e
    fechamento proprio e precisa subir, nao sumir em silencio.
    """
    return (type(error).__name__ == 'ProgrammingError'
            and str(error).strip() == 'Cannot operate on a closed database.')


def _record_db_busy(error) -> None:
    """Beta 227 (500#220): conta busy/deadlock do banco 1 vez.

    Ponto unico de contagem no funil get_db: o busy_timeout (5s)
    absorve a espera, entao o sinal so existe quando ela estoura
    e o erro sobe — 'database is locked'/'busy' do SQLite,
    'deadlock detected'/lock timeout do PostgreSQL. A
    classificacao e pela mensagem em minusculas (o nome do tipo
    varia entre os drivers); qualquer outro erro — inclusive o
    fechamento proprio da Beta 135 — nao conta. Nunca levanta:
    metrica nao pode virar o erro que ela mede (record_counter
    ja garante isso; aqui so o texto vira entrada)."""
    try:
        text = str(error).lower()
    except Exception:
        return
    if ('locked' in text or 'busy' in text or 'deadlock' in text
            or 'lock timeout' in text or 'could not obtain lock' in text):
        record_counter('db_busy')


def _request_db_state():
    """Estado da conexao unica da requisicao (flask.g), ou None.

    Beta 348 (latencia): fora de appcontext (boot, heartbeat, script)
    nao ha reuso -- cada get_db abre e fecha a sua, como antes.
    """
    try:
        from flask import g, has_app_context
        if not has_app_context():
            return None
        state = getattr(g, '_capybara_db_state', None)
        if state is None:
            state = {'conn': None, 'active': 0}
            g._capybara_db_state = state
        return state
    except Exception:
        return None


def close_request_db() -> None:
    """Fecha a conexao da requisicao no teardown do appcontext.

    Leitura pura pendente sai com rollback (1 fim de transacao no
    lugar dos commits de hook+rota); escrita pendente -- nao deveria
    existir, get_db commita na saida -- commita p/ nao perder nada.
    Nunca levanta: teardown nao pode derrubar a resposta pronta.
    """
    state = _request_db_state()
    if not state:
        return
    conn = state.get('conn')
    state['conn'] = None
    if conn is None or conn._closed:
        return
    try:
        if conn._dirty:
            conn.commit()
        else:
            conn.rollback()
    except Exception:
        logger.exception("Falha ao encerrar a conexao da requisicao.")
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        conn.close()


def release_request_db() -> bool:
    """Devolve a conexao da requisicao ao pool antes de esperar/pensar.

    Volta do juiz 348 (J1): com a conexao unica, quem esperava a
    trava da analise (ate 50 s) ou pensava com o motor fora de
    contexto de banco (analise, analysis/position, dica, restore e
    criacao com bot de brancas) segurava 1 vaga do pool e uma
    transacao de leitura aberta sem fazer nada -- antes da 348 a
    conexao voltava ao pool ao sair do contexto de leitura. Chamar
    FORA de contexto get_db ativo, logo antes da espera/calculo: o
    proximo get_db abre conexao nova, como antes, e grava igual
    (cache da analise, assisted, INSERT da partida).

    Leitura pura sai com rollback; escrita pendente (_dirty) commita
    p/ nunca perder escrita. Dentro de contexto ativo e no-op
    (False): quem esta usando a conexao nao pode perde-la no meio.
    Falha de commit/rollback sobe (nada de seguir p/ o motor com
    escrita perdida em silencio), mas a conexao fecha e sai do
    estado de qualquer jeito. Devolve True se devolveu uma conexao.
    """
    state = _request_db_state()
    if not state or state.get('active'):
        return False
    conn = state.get('conn')
    state['conn'] = None
    if conn is None or conn._closed:
        return False
    try:
        if conn._dirty:
            conn.commit()
        else:
            conn.rollback()
    finally:
        conn.close()
    return True


@contextmanager
def get_db():
    # Beta 348 (latencia): contextos SEQUENCIAIS da mesma requisicao
    # (hook de identidade -> rota; peek -> escrita -> diaria em
    # /missions) reusam 1 conexao em vez de abrir/fechar 2-4. Escrita
    # commita na saida do contexto, no mesmo ponto de antes; leitura
    # pura nao commita -- a transacao segue aberta p/ o proximo
    # contexto e fecha 1 vez no teardown (close_request_db).
    # Contexto ANINHADO (get_db dentro de get_db) abre conexao
    # propria, como antes: transacao/rollback do de dentro nao
    # encosta na do de fora. Conexao fechada na mao (/move) sai do
    # estado e o proximo contexto abre outra.
    state = _request_db_state()
    conn = None
    reused = False
    if state is not None and state['active'] == 0:
        candidate = state.get('conn')
        if candidate is not None and not candidate._closed:
            conn = candidate
            reused = True
    if conn is None:
        conn = get_db_connection()
        if state is not None and state['active'] == 0:
            state['conn'] = conn
            conn._request_state = state
            reused = True
    if state is not None:
        state['active'] += 1
    try:
        yield conn
        if not conn._closed and conn._dirty:
            try:
                conn.commit()
            except Exception as error:
                if not _is_own_closed_error(error):
                    raise
    except Exception as error:
        # Beta 227 (500#220): ponto unico — o erro do corpo e o do
        # commit passam os dois por este except (o do commit e
        # re-lancado pelo except interno), entao conta 1 por erro.
        _record_db_busy(error)
        if not conn._closed:
            try:
                conn.rollback()
            except Exception as rollback_error:
                if not _is_own_closed_error(rollback_error):
                    # Conexao quebrada nao volta p/ o reuso da
                    # requisicao: fecha e o proximo contexto abre
                    # outra, como acontecia sem reuso.
                    if reused:
                        conn.close()
                    raise
        raise
    finally:
        if state is not None:
            state['active'] -= 1
        if not reused:
            conn.close()

def block_between(conn, first_user, second_user):
    """Beta 147 (500#265): bloqueio social entre o par, em qualquer
    sentido. Devolve 'out' se first bloqueou second, 'in' se second
    bloqueou first, None sem bloqueio. CAST casa linha legada/corrompida
    em BLOB. Quem chama decide a resposta sem revelar o bloqueio a
    quem foi bloqueado (erro generico igual ao de nao-amigo/offline)."""
    row = conn.execute(
        "SELECT CAST(blocker AS TEXT) AS blocker FROM user_blocks "
        "WHERE (CAST(blocker AS TEXT) = CAST(? AS TEXT) "
        "AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) "
        "OR (CAST(blocker AS TEXT) = CAST(? AS TEXT) "
        "AND CAST(blocked AS TEXT) = CAST(? AS TEXT)) LIMIT 2",
        (first_user, second_user, second_user, first_user)).fetchall()
    directions = {str(r['blocker']) for r in row}
    if str(first_user) in directions:
        return 'out'
    if str(second_user) in directions:
        return 'in'
    return None


def _privacy_flag_value(raw) -> bool:
    """Leitura saneada de preferencia de privacidade (0/1 gravado).

    So zero legivel (NULL legado, 0, '0', vazio) conta como desligado.
    Valor ligado em qualquer tipo (1, texto/BLOB '1'/'true', float
    nao-zero) e lixo nao-vazio contam como ligado: fail-closed de
    privacidade, mesmo padrao do contador de trocas de nome (Beta
    141) — corrupcao nao desfaz a vontade gravada, e ligar/desligar
    pela rota regrava 0/1 limpo. Beta 148 (500#244, opt-out de
    desafio); Beta 149 (500#263, presenca invisivel) reusa a mesma
    leitura para as duas preferencias nao divergirem.
    """
    if raw is None or raw is False:
        return False
    if isinstance(raw, bool):
        return True
    if isinstance(raw, (int, float)):
        return raw != 0
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', 'replace')
    if isinstance(raw, str):
        text = raw.strip().casefold()
        if text in ('', '0', 'false', 'nao', 'não', 'no'):
            return False
        return True
    return True


def direct_challenges_opted_out_value(raw) -> bool:
    """Beta 148 (500#244): opt-out de desafio direto (ver
    _privacy_flag_value)."""
    return _privacy_flag_value(raw)


def presence_invisible_value(raw) -> bool:
    """Beta 149 (500#263): presenca invisivel (ver
    _privacy_flag_value)."""
    return _privacy_flag_value(raw)


def user_presence_invisible(conn, username) -> bool:
    """Beta 149 (500#263): a conta escolheu aparecer offline?

    Sem conta devolve False: quem chama ja responde o 404 generico
    de offline pelo caminho normal, sem criar oraculo novo (mesmo
    desenho do opt-out de desafio da Beta 148).
    """
    row = conn.execute(
        "SELECT presence_invisible FROM users "
        "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (username,)).fetchone()
    return bool(row) and presence_invisible_value(
        row['presence_invisible'])


def revoke_unearned_seals(conn) -> None:
    """Selos antigos dados com 1 vitória: mantém só os de quem venceu aquele bot pelo menos 3 vezes (partidas encerradas)."""
    from core.constants import (BOT_SEALS, CLASSIC_MODES,
                                CLASSIC_SEAL_BY_NUMBER, REMOVED_BOT_SEALS,
                                SEAL_WINS_REQUIRED)
    # Beta 346 (pedido do Gabriel): selos MD/RF removidos de vez.
    # Quem ja tinha perde a linha (sem converter em outra
    # premiacao) e o nicho da vitrine volta vazio; perfil,
    # ranking e diplomas leem filtrado mesmo antes desta limpeza.
    # Idempotente: roda a cada boot e nao acha nada na segunda vez.
    for _seal in sorted(REMOVED_BOT_SEALS):
        conn.execute(
            "DELETE FROM achievements WHERE CAST(seal AS TEXT) = ?",
            (_seal,))
        conn.execute(
            "DELETE FROM user_showcase "
            "WHERE CAST(item_key AS TEXT) = ?",
            (f"seal:{_seal}",))
    # Beta 116: mesma whitelist fail-closed do selo em blueprints/game
    # (FINISHED sem 'aborted') e CAST em tudo: status desconhecido não
    # mantém selo, e vitória gravada em BLOB não revoga selo legítimo.
    seal_statuses = (
        'checkmate', 'stalemate', 'insufficient_material', 'dead_position',
        'seventy_five_moves', 'fivefold_repetition', 'threefold_repetition',
        'fifty_moves', 'draw_agreed', 'draw', 'resigned', 'timeout', 'finished')
    placeholders = ', '.join('?' for _status in seal_statuses)
    # Beta 145 (500#214): antes era um COUNT(*) correlacionado por
    # linha de achievements a cada boot. Agora uma consulta agregada
    # conta as vitórias por (vencedor, selo) e só os selos sem mérito
    # são apagados — mesmo critério (whitelist, CASTs, restored e
    # assisted fora), sem varrer games uma vez por selo.
    # Beta 289 (500#202): sem nenhum selo gravado nao ha o que
    # revogar — a agregacao sobre todas as partidas contra bot nao
    # roda a cada boot a toa. Com selos, a consulta abaixo so conta
    # vitorias de quem tem selo e do selo que a pessoa tem (mesmo
    # criterio, varredura menor; indice de bot_seal/status ajuda).
    if not conn.execute("SELECT 1 FROM achievements LIMIT 1").fetchone():
        return
    # Beta 349: vitoria Bermuda antiga (bot_seal='' + classico 31-41)
    # conta no merito igual a aba Bots -- sem isto o boot seguinte ao
    # backfill revogava o titulo reparado. Schema minimo de teste sem
    # as colunas classicas segue na expressao antiga.
    try:
        _game_cols = {row['name'] for row in conn.execute(
            "PRAGMA table_info(games)").fetchall()}
    except Exception:
        _game_cols = set()
    if {'classic_bot_number', 'classic_mode'} <= _game_cols:
        _classic_case = ' '.join(
            f"WHEN {number} THEN '{seal}'"
            for number, seal in sorted(CLASSIC_SEAL_BY_NUMBER.items()))
        _seal_list = ', '.join(f"'{seal}'" for seal in BOT_SEALS)
        _mode_list = ', '.join(f"'{mode}'" for mode in sorted(CLASSIC_MODES))
        seal_expr = (
            f"CASE WHEN CAST(bot_seal AS TEXT) IN ({_seal_list}) "
            f"THEN CAST(bot_seal AS TEXT) "
            f"WHEN COALESCE(CAST(bot_seal AS TEXT), '') = '' "
            f"AND CAST(classic_mode AS TEXT) IN ({_mode_list}) "
            f"THEN CASE CAST(classic_bot_number AS INTEGER) "
            f"{_classic_case} END END")
    else:
        seal_expr = "CAST(bot_seal AS TEXT)"
    wins = {}
    for row in conn.execute(
            f"""SELECT CASE WHEN CAST(winner AS TEXT) = 'white'
                             THEN CAST(white_user AS TEXT)
                             ELSE CAST(black_user AS TEXT) END AS victor,
                        {seal_expr} AS seal, COUNT(*) AS total
                 FROM games
                 WHERE CAST(game_type AS TEXT) = 'bot'
                   AND COALESCE(CAST(restored AS INTEGER), 0) = 0
                   AND COALESCE(CAST(assisted AS INTEGER), 0) = 0
                   AND CAST(status AS TEXT) IN ({placeholders})
                   AND CAST(winner AS TEXT) IN ('white', 'black')
                   AND {seal_expr} IN (
                       SELECT DISTINCT CAST(seal AS TEXT) FROM achievements)
                   AND (CAST(white_user AS TEXT) IN (
                            SELECT CAST(username AS TEXT) FROM achievements)
                        OR CAST(black_user AS TEXT) IN (
                            SELECT CAST(username AS TEXT) FROM achievements))
                 GROUP BY victor, seal""", seal_statuses).fetchall():
        wins[(row['victor'], row['seal'])] = row['total']
    unearned = []
    for row in conn.execute(
            "SELECT CAST(username AS TEXT) AS username, "
            "CAST(seal AS TEXT) AS seal FROM achievements").fetchall():
        if wins.get((row['username'], row['seal']), 0) < SEAL_WINS_REQUIRED:
            unearned.append((row['username'], row['seal']))
    if unearned:
        conn.executemany(
            "DELETE FROM achievements WHERE CAST(username AS TEXT) = ? "
            "AND CAST(seal AS TEXT) = ?", unearned)


_last_chat_purge = 0.0


_last_queue_cleanup = 0.0


def cleanup_ephemeral_sessions(conn, current_username: str | None = None) -> None:
    global _last_chat_purge, _last_queue_cleanup
    if time.time() - _last_chat_purge > 3600:  # conversas de partidas antigas somem depois de 7 dias
        # Beta 133 (500#210): timestamp so depois do DELETE voltar;
        # marcar antes suprimia o retry por 1h se a limpeza falhasse.
        # Beta 127 (500#209): chat de partida ainda ativa/esperando nao
        # expira — partida longa perdia a conversa no meio do jogo.
        conn.execute("""
            DELETE FROM game_chat
            WHERE CAST(created_at AS TEXT) < datetime('now', '-7 days')
              AND NOT EXISTS (
                  SELECT 1 FROM games g
                  WHERE CAST(g.id AS TEXT) = CAST(game_chat.game_id AS TEXT)
                    AND CAST(g.status AS TEXT) IN ('active', 'waiting'))
        """)  # Beta 119: BLOB tambem expira
        _last_chat_purge = time.time()  # Beta 133 (500#210)
    # Beta 44: os DELETEs da fila ranqueada rodavam a cada consulta de status
    # (~2 s por pessoa esperando). Agora rodam no máximo 1× por minuto: o
    # efeito prático é o mesmo (a fila já tolera 90–120 s de folga) e o banco
    # não fica serializando escritas de limpeza com os lances das partidas.
    if time.time() - _last_queue_cleanup <= 60:
        return
    # Beta 133 (500#210): idem fila — marca so apos os DELETEs.
    # Heartbeats make abandoned queue entries cheap to identify without a scheduler.
    # Beta 116: status/identidade em BLOB casam com CAST nos três
    # DELETEs; sem isso, vaga 'matched' de jogo 'active' em BLOB era
    # apagada e vaga 'waiting' em BLOB nunca era limpa.
    # Beta 137 (500#237): sessao de conta que nao existe mais (excluida
    # por caminho antigo/manual) e orfa — expurga na limpeza de 60s.
    purge_orphan_auth_sessions(conn)
    # Beta 309: gemea BLOB legada de user_presence (username gravado em
    # tipo diferente do canonico TEXT) sai nesta varredura de 1 min, nao
    # mais a cada ping de cada conta — o ping limpa a propria gemea com
    # throttle por conta (blueprints/social.py) e esta varredura global
    # cobre quem nao pinga de novo. Mesmo predicado do ping desde a
    # Beta 119; fica antes da marca do timestamp (Beta 133: falha nao
    # marca, a proxima chamada repete).
    conn.execute("DELETE FROM user_presence WHERE username <> CAST(username AS TEXT)")
    conn.execute("""
        DELETE FROM ranked_queue
        WHERE CAST(status AS TEXT) = 'waiting' AND NOT EXISTS (
            SELECT 1 FROM user_presence p
            WHERE CAST(p.username AS TEXT) = CAST(ranked_queue.username AS TEXT)
              AND CAST(p.last_seen_at AS TEXT) >= datetime('now', '-120 seconds')
        )
    """)
    # A fila só vale enquanto a tela de busca consulta o status (a cada ~2 s): sem consulta, a pessoa sai sozinha.
    conn.execute("""
        DELETE FROM ranked_queue
        WHERE CAST(status AS TEXT) = 'waiting'
          AND COALESCE(CAST(heartbeat_at AS TEXT), CAST(queued_at AS TEXT)) < datetime('now', '-90 seconds')  -- Beta 119
    """)
    conn.execute("""
        DELETE FROM ranked_queue
        WHERE CAST(status AS TEXT) = 'matched' AND NOT EXISTS (
            SELECT 1 FROM games g
            WHERE CAST(g.id AS TEXT) = CAST(ranked_queue.game_id AS TEXT)
              AND CAST(g.status AS TEXT) = 'active'
        )
          -- Beta 129 (500#161): vaga matched recente fica — o outro
          -- jogador ainda pode nao ter feito poll e perderia o game_id.
          AND COALESCE(CAST(heartbeat_at AS TEXT), CAST(queued_at AS TEXT)) < datetime('now', '-90 seconds')
    """)
    # Beta 136 (500#141, parcial): desafio 'waiting' vencido (>1 dia,
    # mesma regra do join) aborta na limpeza — antes so expirava se
    # alguem tentasse entrar, e contava no teto do criador para
    # sempre. Bearer/destinatario do link seguem na lista.
    conn.execute("""
        UPDATE games SET status = 'aborted', winner = 'aborted',
               termination_reason = 'Desafio expirado.'
        WHERE CAST(status AS TEXT) = 'waiting'
          AND julianday(CAST(created_at AS TEXT)) < julianday('now', '-1 day')
    """)
    _last_queue_cleanup = time.time()  # Beta 133 (500#210)
    if current_username:
        conn.execute(
            "DELETE FROM user_presence WHERE CAST(last_seen_at AS TEXT) < datetime('now', '-7 days') AND CAST(username AS TEXT) != ?",
            (current_username,)
        )
    else:
        conn.execute("DELETE FROM user_presence WHERE CAST(last_seen_at AS TEXT) < datetime('now', '-7 days')")

def purge_orphan_auth_sessions(conn) -> None:
    """Beta 137 (500#237): apaga auth_sessions sem conta correspondente.

    Conta excluida por caminho antigo (ou na mao) deixava a sessao
    orfa para sempre: token morto ocupando a tabela e o indice.
    CAST casa username gravado em BLOB; NULL/vazio tambem e orfao.
    Chamado no boot (init_db) e na limpeza periodica."""
    conn.execute(
        "DELETE FROM auth_sessions WHERE username IS NULL "
        "OR CAST(username AS TEXT) = '' "
        "OR CAST(username AS TEXT) NOT IN "
        "(SELECT CAST(username AS TEXT) FROM users)")


def _club_id_sane(club_id):
    """Id de clube inteiro positivo ou None (fail-closed).

    CAST('abc' AS INTEGER) = 0 no SQLite: sem esta guarda, id
    corrompido casaria linhas filhas corrompidas com club_id 0/'abc'
    e o delete/recalculo atingiria o que nao devia."""
    if isinstance(club_id, bool):
        return None
    if isinstance(club_id, bytes):
        club_id = club_id.decode('utf-8', 'ignore')
    # Ciclo 14 (carona adversarial): isdigit()+int() sem guarda —
    # club_id sujo com digito Unicode (U+00B2) ou gigante
    # levantava ValueError; fail-closed None, como outro lixo.
    if isinstance(club_id, str) \
            and club_id.strip().isascii() \
            and club_id.strip().isdigit() \
            and len(club_id.strip()) <= 18:
        club_id = int(club_id.strip())
    if isinstance(club_id, int) and club_id > 0:
        return club_id
    return None


# --- Beta 146 (500#328): livro-razao anti-farm de XP de clube -------
# Os tetos de XP (entrada 1x, check-in/dia, enquete/evento/torneio
# 1x/dia, teto de doacao/dia e de upgrade de XP/dia) eram conferidos
# so em club_events — e a purga de reset/exclusao de conta APAGA os
# eventos do autor. Resultado: reiniciar (ou excluir e recadastrar o
# mesmo nick), voltar ao clube e farmar tudo de novo no mesmo dia.
# O livro-razao guarda a marca fora do feed, com chave SHA-256 (o
# username cru nao fica gravado nem aparece em payload nenhum; a
# chave so serve p/ reconhecer a mesma conta/clube/tipo/dia).
# Reset/exclusao NAO apagam o livro (mesmo desenho do promo de uso
# limitado e do study_solved); apagar o clube inteiro apaga junto,
# p/ um clube novo que reusar o id nao herdar marcas alheias.
def _ledger_text(value) -> str:
    if isinstance(value, bytes):
        return value.decode('utf-8', 'ignore')
    return '' if value is None else str(value)


def club_xp_ledger_key(*parts) -> str:
    """Chave opaca do livro-razao (nunca o username em texto puro)."""
    joined = '|'.join(_ledger_text(part) for part in parts)
    return hashlib.sha256(joined.encode('utf-8')).hexdigest()


def club_xp_ledger_seen(conn, key) -> bool:
    return conn.execute(
        "SELECT 1 FROM club_xp_ledger WHERE CAST(ledger_key AS TEXT) = ?",
        (key,)).fetchone() is not None


def _prune_club_xp_ledger(conn) -> None:
    # Comparacao de texto YYYY-MM-DD (sem datetime(col), que o
    # tradutor do PostgreSQL nao cobre e vazaria cru p/ o PG).
    conn.execute(
        "DELETE FROM club_xp_ledger WHERE CAST(day AS TEXT) != '' "
        "AND CAST(day AS TEXT) < substr(datetime('now', '-180 days'), 1, 10)")


def club_xp_ledger_record(conn, key, club_id, kind, day, xp,
                          prune=True) -> None:
    """Grava a marca (idempotente) e poda marcas diarias velhas.

    A chave primaria e a reivindicacao: duas gravacoes da mesma marca
    (corrida/retry) viram uma so. Marcas de entrada (day='') sao
    permanentes, como o evento 'join' isento da retencao do feed;
    as diarias so importam no proprio dia e saem apos 180 dias.
    """
    conn.execute(
        "INSERT OR IGNORE INTO club_xp_ledger "
        "(ledger_key, club_id, kind, day, xp) VALUES (?, ?, ?, ?, ?)",
        (key, club_id, kind, day or '', int(xp)))
    if prune:
        _prune_club_xp_ledger(conn)


def club_xp_ledger_day_totals(conn, club_id, kind, day):
    """(quantidade, soma de XP) das marcas do clube/tipo/dia."""
    row = conn.execute(
        "SELECT COUNT(*) AS n, COALESCE(SUM(COALESCE("
        "CAST(xp AS INTEGER), 0)), 0) AS total FROM club_xp_ledger "
        "WHERE CAST(club_id AS INTEGER) = CAST(? AS INTEGER) "
        "AND CAST(kind AS TEXT) = ? AND CAST(day AS TEXT) = ?",
        (club_id, kind, day)).fetchone()
    return int(row['n'] or 0), int(row['total'] or 0)


def backfill_club_xp_ledger(conn) -> None:
    """Beta 146 (500#328): marcas dos eventos que ja existiam.

    Roda uma vez (schema_migrations), no boot em que o livro nasce:
    sem isto, quem ja tinha farmado antes da Beta 146 ganharia uma
    rodada gratis ao resetar. _ledger_text decodifica actor/kind/detail em
    BLOB; dia ilegivel nao gera marca diaria (fail-closed p/ o
    feed, que segue sendo conferido em paralelo nas rotas).
    """
    if conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            ("club_xp_ledger_v1",)).fetchone():
        return
    # Beta 341 (compat PostgreSQL): no boot cada statement roda isolado
    # (_BootCursor) e uma falha volta como resultado vazio, nao excecao.
    # Sem conferir `failed`, um SELECT que estourou timeout/lock no
    # Neon gravava o marcador como se o retroativo tivesse rodado e ele
    # nunca mais rodava. Falhou: nao marca, o proximo boot tenta de novo
    # (as marcas ja gravadas sao idempotentes pela chave primaria).
    _eventos = conn.execute(
        "SELECT id, club_id, actor, kind, detail, created_at "
        "FROM club_events").fetchall()
    if getattr(conn, 'failed', False):
        return
    for row in _eventos:
        club_id = _club_id_sane(row['club_id'])
        kind = _ledger_text(row['kind'])
        if club_id is None or kind not in (
                'join', 'checkin', 'poll', 'event', 'tournament',
                'donate', 'upgrade'):
            continue
        actor = _ledger_text(row['actor']).casefold()
        day = _ledger_text(row['created_at'])[:10]
        day_ok = (len(day) == 10 and day[4] == '-' and day[7] == '-'
                  and day.replace('-', '').isdigit())
        if kind == 'join':
            club_xp_ledger_record(
                conn, club_xp_ledger_key('join', club_id, actor),
                club_id, kind, '', 5, prune=False)
        elif not day_ok:
            continue
        elif kind == 'checkin':
            club_xp_ledger_record(
                conn, club_xp_ledger_key('checkin', club_id, actor, day),
                club_id, kind, day, 2, prune=False)
        elif kind in ('poll', 'event', 'tournament'):
            club_xp_ledger_record(
                conn, club_xp_ledger_key('daily', club_id, kind, day),
                club_id, kind, day, 5, prune=False)
        elif kind == 'donate':
            try:
                amount = int(float(_ledger_text(row['detail'])))
            except (TypeError, ValueError, OverflowError):
                amount = 0
            club_xp_ledger_record(
                conn, club_xp_ledger_key('donate-event', row['id']),
                club_id, kind, day,
                min(max(amount, 0), 100000) // 10, prune=False)
        elif _ledger_text(row['detail']) == 'xp':
            club_xp_ledger_record(
                conn, club_xp_ledger_key('upgrade-event', row['id']),
                club_id, kind, day, 100, prune=False)
        # Beta 341: INSERT isolado que falhou nao consome o marcador.
        if getattr(conn, 'failed', False):
            return
    _prune_club_xp_ledger(conn)
    if getattr(conn, 'failed', False):
        return
    conn.execute(
        "INSERT INTO schema_migrations (version) VALUES (?)",
        ("club_xp_ledger_v1",))


def delete_club_completely(conn, club_id) -> None:
    """Beta 137 (300#88): helper unico de apagar clube e TODAS as
    tabelas filhas (guerras e filhos, votos, RSVPs, reacoes), usado
    por db (cura no boot), social (lider sai sozinho) e user
    (reset/delete) — antes eram 3 copias divergindo. CAST AS INTEGER
    em todo id: filho gravado em texto/BLOB ('3') tambem apaga."""
    club_id = _club_id_sane(club_id)
    if club_id is None:
        return
    cid = "CAST(? AS INTEGER)"
    conn.execute(
        "DELETE FROM club_message_reactions "
        "WHERE CAST(message_id AS INTEGER) IN "
        f"(SELECT CAST(id AS INTEGER) FROM club_messages "
        f"WHERE CAST(club_id AS INTEGER) = {cid})", (club_id,))
    conn.execute(
        "DELETE FROM club_poll_votes "
        "WHERE CAST(poll_id AS INTEGER) IN "
        f"(SELECT CAST(id AS INTEGER) FROM club_polls "
        f"WHERE CAST(club_id AS INTEGER) = {cid})", (club_id,))
    conn.execute(
        "DELETE FROM club_event_rsvps "
        "WHERE CAST(event_id AS INTEGER) IN "
        f"(SELECT CAST(id AS INTEGER) FROM club_calendar_events "
        f"WHERE CAST(club_id AS INTEGER) = {cid})", (club_id,))
    war_sub = ("(SELECT CAST(id AS INTEGER) FROM club_wars "
               f"WHERE CAST(club_a AS INTEGER) = {cid} "
               f"OR CAST(club_b AS INTEGER) = {cid})")
    for table in ('club_war_members', 'club_war_messages', 'club_war_games'):
        conn.execute(
            f"DELETE FROM {table} WHERE CAST(war_id AS INTEGER) IN {war_sub}",
            (club_id, club_id))
    conn.execute(
        f"DELETE FROM club_wars WHERE CAST(club_a AS INTEGER) = {cid} "
        f"OR CAST(club_b AS INTEGER) = {cid}", (club_id, club_id))
    for table in ('club_members', 'club_messages', 'club_challenges',
                  'club_join_requests', 'club_bans', 'club_events',
                  'club_polls', 'club_calendar_events', 'club_follows',
                  'club_invites', 'club_tournaments', 'club_xp_ledger'):
        conn.execute(
            f"DELETE FROM {table} WHERE CAST(club_id AS INTEGER) = {cid}",
            (club_id,))
    conn.execute(
        f"DELETE FROM clubs WHERE CAST(id AS INTEGER) = {cid}", (club_id,))


# Nome antigo mantido como alias (chamadas/testes legados).
_delete_club_completely = delete_club_completely


def recalc_club_member_count(conn, club_id) -> None:
    """Beta 137 (300#93): helper unico do recalculo de member_count
    (era o mesmo UPDATE copiado 9x em social/user). CAST casa
    club_id filho em texto/BLOB; id invalido nao toca em nada."""
    club_id = _club_id_sane(club_id)
    if club_id is None:
        return
    conn.execute(
        "UPDATE clubs SET member_count = (SELECT COUNT(*) FROM club_members "
        "WHERE CAST(club_members.club_id AS INTEGER) = CAST(? AS INTEGER)) "
        "WHERE CAST(id AS INTEGER) = CAST(? AS INTEGER)",
        (club_id, club_id))

def _migrate_promo_redemption_codes(conn) -> None:
    """Beta 151 (500#134): resgate legado em texto puro vira hash.

    Antes promo_redemptions guardava o codigo escasso/ADM em claro:
    vazamento do banco entregava codigo vivo (o ADM de uso unico,
    se ainda nao resgatado, e as promos de 4/40 usos). Agora a linha
    guarda so a chave-hash de core/constants. Roda a cada boot
    (idempotente, tabela pequena; so linhas fora do formato hash) —
    cobre linha gravada por versao antiga durante deploy. Gemea
    texto+BLOB do mesmo resgate: a legada sai, a hash fica, sem
    violar UNIQUE(code, username) nem rearmar o premio.
    """
    from core.constants import promo_storage_hashes, promo_storage_key
    known = promo_storage_hashes()
    if not known:
        return
    for row in conn.execute(
            "SELECT CAST(code AS TEXT) AS code, "
            "CAST(username AS TEXT) AS username FROM promo_redemptions "
            "WHERE substr(CAST(code AS TEXT), 1, 7) != 'sha256:'").fetchall():
        code = row['code'] or ''
        key = promo_storage_key(code)
        if key not in known:
            continue  # codigo desconhecido/injetado: nao e nosso p/ mexer
        # Username NULL/corrompido tambem migra: CAST(NULL) = ?
        # nunca casa e o texto puro ficaria no banco para sempre.
        if row['username'] is None:
            conn.execute(
                "UPDATE promo_redemptions SET code = ? "
                "WHERE CAST(code AS TEXT) = ? AND username IS NULL",
                (key, code))
            continue
        twin = conn.execute(
            "SELECT 1 FROM promo_redemptions "
            "WHERE CAST(code AS TEXT) = ? AND CAST(username AS TEXT) = ?",
            (key, row['username'])).fetchone()
        if twin:
            conn.execute(
                "DELETE FROM promo_redemptions "
                "WHERE CAST(code AS TEXT) = ? "
                "AND CAST(username AS TEXT) = ?",
                (code, row['username']))
        else:
            conn.execute(
                "UPDATE promo_redemptions SET code = ? "
                "WHERE CAST(code AS TEXT) = ? "
                "AND CAST(username AS TEXT) = ?",
                (key, code, row['username']))


def _migrate_admin_users_env(conn) -> None:
    """Beta 151 (500#81): ADMIN_USERS vira is_admin=1 uma unica vez.

    Antes, estar na lista do ambiente concedia admin a qualquer
    conta existente com aquele nick, para sempre: nick registrado
    por outra pessoa antes de entrar na lista herdava admin ao
    entrar, excluir e recadastrar o nick devolvia admin, e revogar
    no banco (is_admin=0) nao revogava nada. Agora a fonte unica e
    a coluna is_admin (blueprints/auth.is_user_admin); esta migracao
    de boot, uma vez so (schema_migrations), grava is_admin=1 nas
    contas que HOJE ja sao admin pela lista — ninguem perde admin
    no upgrade. Depois dela, nome novo em ADMIN_USERS nao concede
    nada (a lista segue so como nome reservado no cadastro); dar
    admin novo e gravar is_admin=1 na conta, revogar e is_admin=0.
    Sem ADMIN_USERS no ambiente a migracao espera (nao consome o
    marcador): quem configurar a lista depois ainda migra no boot
    seguinte. Nomes nao vao ao log, so contagens.
    """
    if not ADMIN_USERS:
        return
    if conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            ("admin_users_env_to_flag_v1",)).fetchone():
        missing = 0
        for row in conn.execute(
                "SELECT username, is_admin FROM users").fetchall():
            name = row['username']
            if isinstance(name, bytes):
                name = name.decode('utf-8', 'replace')
            if str(name or '').lower() in ADMIN_USERS:
                # Mesmo saneamento de is_user_admin (float 1.9 nao e 1).
                _flag = row['is_admin']
                if isinstance(_flag, float):
                    is_flag = _flag == 1.0
                else:
                    try:
                        is_flag = int(_flag) == 1
                    except (TypeError, ValueError, OverflowError):
                        is_flag = False
                if not is_flag:
                    missing += 1
        if missing:
            logger.warning(
                "ADMIN_USERS tem %d conta(s) sem is_admin=1: desde a "
                "Beta 151 a lista do ambiente nao concede admin; "
                "grave is_admin=1 na conta para conceder.", missing)
        return
    granted = 0
    # Beta 341 (compat PostgreSQL): statement de boot que falha volta
    # vazio (_BootCursor), sem excecao. Sem conferir `failed`, um
    # SELECT/UPDATE que estourou no Neon consumia o marcador com
    # is_admin nao gravado e o admin perdia o acesso para sempre.
    # Falhou: nao marca; o proximo boot repete (UPDATE idempotente).
    _contas = conn.execute("SELECT username FROM users").fetchall()
    if getattr(conn, 'failed', False):
        return
    for row in _contas:
        name = row['username']
        if isinstance(name, bytes):
            name = name.decode('utf-8', 'replace')
        name = str(name or '')
        # Mesmo criterio que is_user_admin usava (lower exato).
        if name.lower() in ADMIN_USERS:
            granted += conn.execute(
                "UPDATE users SET is_admin = 1 "
                "WHERE CAST(username AS TEXT) = ?", (name,)).rowcount
            if getattr(conn, 'failed', False):
                return
    conn.execute(
        "INSERT INTO schema_migrations (version) VALUES (?)",
        ("admin_users_env_to_flag_v1",))
    logger.warning(
        "Migracao ADMIN_USERS -> is_admin concluida: %d conta(s) "
        "mantiveram admin pela coluna; a lista do ambiente nao "
        "concede mais admin sozinha.", granted)



class _BootCursor:
    """Beta 296 (prioridade zero, 503 em producao): cada statement
    do init_db roda isolado num savepoint. No PostgreSQL um erro
    aborta a transacao inteira; sem isolamento, um ALTER/migracao
    que falha (coluna ja existe, schema divergente, indice com
    dado duplicado) envenena todos os statements seguintes com
    InFailedSqlTransaction e o worker morre em loop — foi o que
    derrubou a 295 E o rollback pra 294 (o ALTER da pentacoin
    nasceu na 294: primeiro boot criou a coluna, todos os
    seguintes abortavam). Aqui: falhou, rollback so daquele
    statement, loga o erro original e o boot segue."""

    def __init__(self, cursor):
        self._cursor = cursor
        self._failed = False
        self._rows = []
        # Beta 341: rowcount/lastrowid capturados ANTES do RELEASE.
        # Depois dele o cursor cru reporta o RELEASE (rowcount -1 no
        # SQLite e no psycopg2), nao o statement: a migracao
        # ADMIN_USERS somava -1 por conta concedida no log.
        self._rowcount = -1
        self._lastrowid = None

    @property
    def failed(self):
        """Beta 341: o ultimo statement isolado falhou e foi pulado.

        Quem grava marcador de migracao (schema_migrations) confere
        isto antes de marcar: resultado vazio por falha nao pode
        passar por "nada a fazer" (ver _migrate_admin_users_env)."""
        return self._failed

    def execute(self, sql, params=()):
        self._failed = False
        self._rows = []
        # Controle de savepoint do proprio boot passa direto
        # (aninhar quebraria o RELEASE interno).
        if str(sql).strip().upper().startswith(
                ('SAVEPOINT', 'RELEASE', 'ROLLBACK TO')):
            self._cursor.execute(sql, params)
            return self
        self._cursor.execute("SAVEPOINT beta296_stmt")
        try:
            self._cursor.execute(sql, params)
            # Bufferiza antes do RELEASE (ele invalida o cursor).
            if self._cursor.description:
                self._rows = self._cursor.fetchall()
            self._rowcount = self._cursor.rowcount
            self._lastrowid = getattr(self._cursor, 'lastrowid', None)
        except Exception:
            self._cursor.execute("ROLLBACK TO SAVEPOINT beta296_stmt")
            self._failed = True
            self._rowcount = 0
            logger.exception(
                "Statement de boot pulado (schema divergente?): %s",
                ' '.join(str(sql).split())[:160])
        self._cursor.execute("RELEASE SAVEPOINT beta296_stmt")
        return self

    def executemany(self, sql, seq):
        self._failed = False
        self._rows = []  # Beta 341: sem linha velha de SELECT anterior
        self._cursor.execute("SAVEPOINT beta296_stmt")
        try:
            self._cursor.executemany(sql, seq)
            self._rowcount = self._cursor.rowcount
            self._lastrowid = getattr(self._cursor, 'lastrowid', None)
        except Exception:
            self._cursor.execute("ROLLBACK TO SAVEPOINT beta296_stmt")
            self._failed = True
            self._rowcount = 0
            logger.exception(
                "Executemany de boot pulado: %s",
                ' '.join(str(sql).split())[:160])
        self._cursor.execute("RELEASE SAVEPOINT beta296_stmt")
        return self

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    @property
    def rowcount(self):
        return 0 if self._failed else self._rowcount

    @property
    def lastrowid(self):
        return self._lastrowid


def _optional_boot_step(cursor, label, step) -> None:
    """Beta 296: passo opcional de boot com savepoint proprio.

    No PostgreSQL, qualquer erro aborta a transacao inteira: um
    try/except sem ROLLBACK TO SAVEPOINT deixa o proximo statement
    levantar InFailedSqlTransaction e derruba o worker (foi o 503
    da Beta 295 em producao). Saneamento/retroativo opcional nunca
    derruba o boot: falha, desfaz so o passo, loga o erro original
    e segue. No SQLite o savepoint tem a mesma semantica.

    Beta 341 (compat PostgreSQL): o savepoint agora existe de
    verdade. Antes era so try/except, mas nem todo passo usa o
    _BootCursor: revoke_unearned_seals recebe a CONEXAO crua, entao
    um erro dela no PostgreSQL (timeout, coluna divergente) abortava
    a transacao de boot inteira e o proximo statement -- inclusive
    o SAVEPOINT do _BootCursor, que roda fora do try dele --
    levantava InFailedSqlTransaction e derrubava o worker em loop,
    com rollback de todo o DDL/migracao daquele boot (inclusive as
    tabelas do painel criadas minutos antes na mesma transacao).
    O savepoint externo cobre os dois desenhos: statement via
    _BootCursor ja se isola no savepoint interno dele, e o que roda
    na conexao crua desfaz so ate aqui."""
    cursor.execute("SAVEPOINT beta341_optional")
    try:
        step()
    except Exception:
        cursor.execute("ROLLBACK TO SAVEPOINT beta341_optional")
        logger.exception("Passo opcional de boot pulado: %s", label)
    cursor.execute("RELEASE SAVEPOINT beta341_optional")


# Beta 341 (compat PostgreSQL): tabelas do painel/admin com id
# SERIAL que recebem INSERT das rotas (presente, banimento,
# auditoria, equipe, bug). Ver _resync_admin_serial_sequences.
_ADMIN_SERIAL_TABLES = (
    'bug_reports', 'admin_audit_log', 'admin_users',
    'player_bans', 'player_gifts',
)


def _resync_admin_serial_sequences(cursor) -> None:
    """Beta 341: sequencia SERIAL atras do MAX(id) em base existente.

    No SQLite o AUTOINCREMENT deriva o proximo id da propria tabela;
    no PostgreSQL quem manda e a sequencia separada. Base Neon com
    dados importados/restaurados com id explicito (COPY, dump de
    outro banco, migracao manual do SQLite) fica com a sequencia no
    inicio: todo INSERT novo do painel (presente, banimento, membro
    da equipe, bug, auditoria) bate em chave duplicada e volta 500
    ate a sequencia alcancar o maior id na marra, um erro por
    tentativa. Aqui, so no PostgreSQL e so para avancar: se a
    sequencia ja esta na frente (uso normal), nada muda -- nunca
    volta para tras, entao INSERT concorrente de outra instancia
    durante o deploy nao ganha id repetido por causa do resync.
    Tabela vazia ou sem sequencia (schema divergente) e pulada; cada
    statement ja roda isolado pelo _BootCursor no boot."""
    if not USING_POSTGRES:
        return
    for table in _ADMIN_SERIAL_TABLES:
        # Nome de tabela vem da tupla fixa acima, nunca de entrada.
        row = cursor.execute(
            f"SELECT COALESCE(MAX(id), 0) AS max_id, "
            f"pg_get_serial_sequence('{table}', 'id') AS seq "
            f"FROM {table}").fetchone()
        if not row or getattr(cursor, 'failed', False):
            continue
        max_id, seq = row['max_id'], row['seq']
        if not seq or not max_id or int(max_id) < 1:
            continue
        # A sequencia e uma relacao consultavel; o nome vem do
        # proprio PostgreSQL (pg_get_serial_sequence), mas so entra
        # no SQL se tiver formato de identificador qualificado.
        if not all(part.isidentifier() for part in str(seq).split('.')):
            continue
        state = cursor.execute(
            f"SELECT last_value, is_called FROM {seq}").fetchone()
        if not state or getattr(cursor, 'failed', False):
            continue
        if state['is_called'] and int(state['last_value']) >= int(max_id):
            continue  # ja na frente: uso normal, nao mexe
        cursor.execute(
            "SELECT setval(CAST(? AS regclass), ?, true)",
            (str(seq), int(max_id)))


# Rodada 350: musica/playlist removidos do catalogo. Precos legados
# fixos so p/ reembolso/estorno da migracao (item nao vende mais).
REMOVED_MUSIC_ITEMS = {'music_match_penta': 6, 'playlist_penta': 10}
_MUSIC_REMOVAL_MARKER = 'beta350_removed_music_refund_v1'


def _boot_exec(cursor, sql, params=()):
    """Statement da migracao: falha nao passa em silencio.

    O _BootCursor isola cada statement e marca cursor.failed; sem
    conferir, marcador gravaria com reembolso pela metade. Levantar
    aqui desfaz o passo inteiro no savepoint do _optional_boot_step
    e o proximo boot tenta de novo, sem pagar em dobro."""
    cursor.execute(sql, params)
    if getattr(cursor, 'failed', False):
        raise RuntimeError('migracao musica/nome: statement falhou')
    return cursor


def _credit_pentacoins_boot(cursor, username, amount):
    if not amount:
        return 0
    _boot_exec(
        cursor,
        "UPDATE users SET pentacoins = CASE WHEN "
        "COALESCE(CAST(pentacoins AS INTEGER), 0) > 2147483647 - ? "
        "THEN 2147483647 ELSE "
        "COALESCE(CAST(pentacoins AS INTEGER), 0) + ? END "
        "WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (amount, amount, username))
    return cursor.rowcount


def _migrate_removed_music_and_name_effect(cursor):
    """Reembolso integral + presentes pendentes + backfill do nome.

    Uma vez so (schema_migrations): quem tinha music_match_penta
    (6P) e/ou playlist_penta (10P) recebe os pentacoins de volta e
    os ids saem do inventario; presente entre jogadores pendente
    desses itens encerra com estorno preco+taxa EM PENTACOINS ao
    remetente (sem isto o estorno pos-remocao cairia em camarcoins);
    presente do painel pendente converte em credito de 6/10P ao
    destinatario (sem presente irresgatavel). Na mesma varredura,
    dono do name_effect_penta sem slot ganha
    active_name_effect='name_effect_penta' (nada muda visualmente;
    depois ele pode trocar pela cor solida). Inventario corrompido/
    nao-lista e pulado intacto (id ilegivel, nada a reembolsar).
    Rodar de novo nao paga em dobro: marcador + ids ja removidos."""
    import json as _json
    from core.sanitize import as_text as _as_text
    from core.sanitize import gift_refund_amount as _refund_amount
    counts = {'users_refunded': 0, 'pentacoins_refunded': 0,
              'gifts_refunded': 0, 'panel_gifts_converted': 0,
              'name_backfilled': 0, 'corrupt_inventories': 0}
    if _boot_exec(cursor,
                  "SELECT 1 FROM schema_migrations WHERE version = ?",
                  (_MUSIC_REMOVAL_MARKER,)).fetchone():
        return counts
    # 1) Presente entre jogadores pendente: encerra + estorna em P.
    for gift in _boot_exec(
            cursor,
            "SELECT id, sender, item_id, item_price, fee "
            "FROM gift_requests WHERE CAST(status AS TEXT) = 'pending' "
            "AND CAST(item_id AS TEXT) IN (?, ?)",
            tuple(REMOVED_MUSIC_ITEMS)).fetchall():
        _boot_exec(
            cursor,
            "UPDATE gift_requests SET status = 'declined', "
            "responded_at = CURRENT_TIMESTAMP WHERE id = ? "
            "AND CAST(status AS TEXT) = 'pending'", (gift['id'],))
        if cursor.rowcount != 1:
            continue
        sender = _as_text(gift['sender'])
        if sender and sender != 'Capybara Chess':
            refund = _refund_amount(gift['item_id'], gift['item_price'],
                                    gift['fee'], REMOVED_MUSIC_ITEMS,
                                    fee_cap=1)
            _credit_pentacoins_boot(cursor, sender, refund)
        counts['gifts_refunded'] += 1
    # 2) Presente do painel pendente: converte em pentacoins.
    for gift in _boot_exec(
            cursor,
            "SELECT id, recipient, item_id FROM player_gifts "
            "WHERE CAST(status AS TEXT) = 'pending' "
            "AND CAST(gift_type AS TEXT) = 'item' "
            "AND CAST(item_id AS TEXT) IN (?, ?)",
            tuple(REMOVED_MUSIC_ITEMS)).fetchall():
        _boot_exec(
            cursor,
            "UPDATE player_gifts SET status = 'claimed', "
            "claimed_at = CURRENT_TIMESTAMP WHERE id = ? "
            "AND CAST(status AS TEXT) = 'pending'", (gift['id'],))
        if cursor.rowcount != 1:
            continue
        recipient = _as_text(gift['recipient'])
        if recipient:
            _credit_pentacoins_boot(
                cursor, recipient,
                REMOVED_MUSIC_ITEMS[_as_text(gift['item_id'])])
        counts['panel_gifts_converted'] += 1
    # 3) Inventario: reembolso + remocao + backfill do nome.
    for row in _boot_exec(
            cursor,
            "SELECT username, inventory, active_name_effect "
            "FROM users").fetchall():
        raw = row['inventory']
        raw_text = (raw.decode('utf-8', 'replace')
                    if isinstance(raw, bytes) else raw)
        try:
            inventory = _json.loads(raw_text or '[]')
        except (TypeError, ValueError):
            inventory = None
        if not isinstance(inventory, list):
            counts['corrupt_inventories'] += 1
            continue
        owned = [item for item in inventory if isinstance(item, str)]
        refund = sum(price for item, price in REMOVED_MUSIC_ITEMS.items()
                     if item in owned)
        active = _as_text(row['active_name_effect'])
        backfill = ('name_effect_penta' in owned
                    and active not in ('name_effect_penta',
                                       'name_color_mata',
                                       'name_color_atlantico',
                                       'name_color_ipe'))
        if not refund and not backfill:
            continue
        username = _as_text(row['username'])
        kept = [item for item in inventory
                if item not in REMOVED_MUSIC_ITEMS]
        _boot_exec(
            cursor,
            "UPDATE users SET inventory = ?, active_name_effect = ? "
            "WHERE CAST(username AS TEXT) = CAST(? AS TEXT) "
            "AND COALESCE(CAST(inventory AS TEXT), '') = "
            "COALESCE(?, '')",
            (_json.dumps(kept),
             'name_effect_penta' if backfill else active,
             username, raw_text))
        if cursor.rowcount != 1:
            raise RuntimeError(
                'migracao musica/nome: inventario mudou no boot')
        if refund:
            if _credit_pentacoins_boot(cursor, username, refund) != 1:
                raise RuntimeError(
                    'migracao musica/nome: conta sumiu no boot')
            counts['users_refunded'] += 1
            counts['pentacoins_refunded'] += refund
        if backfill:
            counts['name_backfilled'] += 1
    _boot_exec(cursor,
               "INSERT INTO schema_migrations (version) VALUES (?)",
               (_MUSIC_REMOVAL_MARKER,))
    return counts


_CLUB_SINGLE_MARKER = 'beta350_club_single_transition_v1'


def _migrate_club_single_transition(cursor):
    """Cla unico (pedido do Gabriel 2026-12-22): transicao segura.

    Quem ja esta em mais de um clube NAO e expulso de nenhum
    (perfil/guerra/eventos intactos); so nao entra/funda outro ate
    sair de todos menos um -- a trava vive em _club_can_join e na
    fundacao. Aqui, uma vez so: convite/pedido pendente de quem ja
    esta em algum clube expira (aceitar depois nao fura a regra
    nem fica acionavel esquecido) e a contagem de legados em
    varios clubes fica registrada em server_state p/ auditoria.
    """
    if _boot_exec(cursor,
                  "SELECT 1 FROM schema_migrations WHERE version = ?",
                  (_CLUB_SINGLE_MARKER,)).fetchone():
        return {}
    multi = _boot_exec(
        cursor,
        "SELECT COUNT(*) AS n FROM (SELECT CAST(username AS TEXT) AS u "
        "FROM club_members GROUP BY CAST(username AS TEXT) "
        "HAVING COUNT(DISTINCT CAST(club_id AS TEXT)) > 1) AS multi"
    ).fetchone()['n']
    _boot_exec(
        cursor,
        "UPDATE club_invites SET status = 'expired' "
        "WHERE CAST(status AS TEXT) = 'pending' AND EXISTS ("
        "SELECT 1 FROM club_members cm "
        "WHERE CAST(cm.username AS TEXT) = "
        "CAST(club_invites.invitee AS TEXT))")
    invites = cursor.rowcount
    _boot_exec(
        cursor,
        "UPDATE club_join_requests SET status = 'expired' "
        "WHERE CAST(status AS TEXT) = 'pending' AND EXISTS ("
        "SELECT 1 FROM club_members cm "
        "WHERE CAST(cm.username AS TEXT) = "
        "CAST(club_join_requests.username AS TEXT))")
    requests = cursor.rowcount
    _boot_exec(
        cursor,
        "INSERT INTO server_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        ('club_single_transition_v1',
         f'multi_club_users={int(multi)};invites_expired={int(invites)};'
         f'join_requests_expired={int(requests)}'))
    _boot_exec(cursor,
               "INSERT INTO schema_migrations (version) VALUES (?)",
               (_CLUB_SINGLE_MARKER,))
    return {'multi_club_users': int(multi),
            'invites_expired': int(invites),
            'join_requests_expired': int(requests)}


def init_db():
    with get_db() as conn:
        cursor = _BootCursor(conn.cursor())  # Beta 296: boot resiliente
        if USING_POSTGRES:
            # Vários workers podem iniciar juntos: só um cria/migra o esquema por vez.
            cursor.execute("SELECT pg_advisory_xact_lock(724002)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                display_name TEXT DEFAULT '',
                display_name_changes INTEGER DEFAULT 0,
                bio TEXT DEFAULT '',
                password TEXT NOT NULL,
                coins INTEGER DEFAULT 100,
                rating INTEGER DEFAULT 400,
                promo_count INTEGER DEFAULT 0,
                inventory TEXT DEFAULT '[]',
                last_login TEXT DEFAULT CURRENT_TIMESTAMP,
                calibrated INTEGER DEFAULT 0,
                calibration_games INTEGER DEFAULT 0,
                colorblind_mode INTEGER DEFAULT 0,
                skip_animation INTEGER DEFAULT 0,
                bgm_choice INTEGER DEFAULT 1,  -- Beta 358: faixa da trilha gratis (1..7), lida/gravada de novo
                confirm_moves INTEGER DEFAULT 0,
                show_seal INTEGER DEFAULT 0,
                show_opponent_piece_skin INTEGER DEFAULT 1,
                recovery_code_hash TEXT,
                recovery_code_created_at INTEGER DEFAULT 0,
                avatar TEXT DEFAULT '',
                avatar_hash TEXT DEFAULT '',
                google_sub TEXT UNIQUE,
                google_email TEXT,
                country_code TEXT NOT NULL DEFAULT '',
                country_locked INTEGER NOT NULL DEFAULT 0,
                is_admin INTEGER DEFAULT 0,
                auth_version INTEGER NOT NULL DEFAULT 1,
                active_frame TEXT DEFAULT '',
                active_banner TEXT DEFAULT '',
                active_piece_skin TEXT DEFAULT '',
                active_name_effect TEXT DEFAULT '',
                direct_challenges_opt_out INTEGER DEFAULT 0,
                presence_invisible INTEGER DEFAULT 0,
                age_band TEXT NOT NULL DEFAULT 'unknown',
                account_kind TEXT NOT NULL DEFAULT 'standard',
                guardian_user_id INTEGER,
                profile_visibility TEXT NOT NULL DEFAULT 'public',
                kids_lock_enabled INTEGER NOT NULL DEFAULT 0,
                kids_pin_hash TEXT DEFAULT '',
                kids_pin_failures INTEGER NOT NULL DEFAULT 0,
                kids_pin_locked_until INTEGER NOT NULL DEFAULT 0,
                kids_sync_consent INTEGER NOT NULL DEFAULT 0,
                legal_grace_until INTEGER NOT NULL DEFAULT 0,
                age_declared_at INTEGER NOT NULL DEFAULT 0,
                country_free_change_at INTEGER NOT NULL DEFAULT 0,
                password_set_by_user INTEGER NOT NULL DEFAULT 1,
                account_created_at INTEGER NOT NULL DEFAULT 0
            )
        ''')
        cursor.execute("PRAGMA table_info(users)")
        existing_columns = {row['name'] for row in cursor.fetchall()}
        
        columns_to_add = {
            'display_name': "TEXT DEFAULT ''",
            'display_name_changes': "INTEGER DEFAULT 0",
            'bio': "TEXT DEFAULT ''",
            'inventory': "TEXT DEFAULT '[]'",
            'last_login': "TEXT",
            'calibrated': "INTEGER DEFAULT 0",
            'calibration_games': "INTEGER DEFAULT 0",
            'colorblind_mode': "INTEGER DEFAULT 0",
            'skip_animation': "INTEGER DEFAULT 0",
            'bgm_choice': "INTEGER DEFAULT 1",
            'confirm_moves': "INTEGER DEFAULT 0",
            'show_seal': "INTEGER DEFAULT 0",
            'show_opponent_piece_skin': "INTEGER DEFAULT 1",  # Ciclo 2: skin do adversario ligada por padrao
            'recovery_code_hash': "TEXT",
            'recovery_code_created_at': "INTEGER DEFAULT 0",
            'avatar': "TEXT DEFAULT ''",
            # Beta 305: sha256[:16] da foto saneada (mesmo digest do
            # _avatar_fields); gravado em toda troca de foto e reparado
            # no ranking quando vazio/velho ('0' = sem foto confirmado).
            # Base antiga nasce '' e a foto volta integral ate o reparo.
            'avatar_hash': "TEXT DEFAULT ''",
            'google_sub': "TEXT",
            'google_email': "TEXT",
            'country_code': "TEXT NOT NULL DEFAULT ''",
            'country_locked': "INTEGER NOT NULL DEFAULT 0",
            'is_admin': "INTEGER DEFAULT 0",
            'auth_version': "INTEGER NOT NULL DEFAULT 1",
            'active_frame': "TEXT DEFAULT ''",
            'active_banner': "TEXT DEFAULT ''",
            'active_piece_skin': "TEXT DEFAULT ''",
            'active_name_effect': "TEXT DEFAULT ''",  # Rodada 350: slot de nome colorido/brilhante
            # Beta 148 (500#244): opt-out de desafio direto (0 aceita,
            # 1 nao recebe); base antiga nasce aceitando, como antes.
            'direct_challenges_opt_out': "INTEGER DEFAULT 0",
            # Beta 149 (500#263): presenca invisivel (0 aparece
            # online, 1 aparece offline); base antiga nasce visivel,
            # como antes.
            'presence_invisible': "INTEGER DEFAULT 0",
            'is_banned': "INTEGER DEFAULT 0",
            'ban_reason': "TEXT DEFAULT ''",
            'ban_expires_at': "TEXT DEFAULT ''",
            # Ciclo 9 (latencia): esqueleto confusavel/fold gravados
            # p/ leitura por candidatos indexados em vez de varrer
            # users calculando esqueleto de todos. Sem DEFAULT:
            # '' e esqueleto legitimo (display vazio/espacos) e
            # NULL e o sentinela de "nao preenchido" (fallback +
            # backfill em lotes no fim do boot). Sem UNIQUE:
            # gemeas legadas de esqueleto/fold continuam existindo.
            'username_skeleton': "TEXT",
            'display_skeleton': "TEXT",
            'username_fold': "TEXT",
            # Rodada 350 (frente extra): utilidades da loja
            # (core/utilities.py). Texto so vale com a posse/validade
            # conferida na leitura; cofre e saldo separado sem juros.
            'util_status_text': "TEXT DEFAULT ''",
            'util_title_text': "TEXT DEFAULT ''",
            'util_profile_bg': "TEXT DEFAULT ''",
            'util_notebook': "TEXT DEFAULT ''",
            'util_vault_coins': "INTEGER DEFAULT 0",
            # Rodada 354/355 (Kids/LGPD): faixa de idade sem guardar
            # data de nascimento; legado nasce unknown com carencia
            # registrada no primeiro uso (core/age_gate.py).
            'age_band': "TEXT NOT NULL DEFAULT 'unknown'",
            'account_kind': "TEXT NOT NULL DEFAULT 'standard'",
            'guardian_user_id': "INTEGER",
            'profile_visibility': "TEXT NOT NULL DEFAULT 'public'",
            'kids_lock_enabled': "INTEGER NOT NULL DEFAULT 0",
            'kids_pin_hash': "TEXT DEFAULT ''",
            'kids_pin_failures': "INTEGER NOT NULL DEFAULT 0",
            'kids_pin_locked_until': "INTEGER NOT NULL DEFAULT 0",
            'kids_sync_consent': "INTEGER NOT NULL DEFAULT 0",
            'legal_grace_until': "INTEGER NOT NULL DEFAULT 0",
            'age_declared_at': "INTEGER NOT NULL DEFAULT 0",
            'country_free_change_at': "INTEGER NOT NULL DEFAULT 0",
            # Conta Google nova nasce 0 (senha aleatoria); legado 1.
            'password_set_by_user': "INTEGER NOT NULL DEFAULT 1",
            # Juiz 2: carencia legal so p/ conta anterior ao corte;
            # 0 = legado anterior a coluna, conta nova grava epoch.
            'account_created_at': "INTEGER NOT NULL DEFAULT 0",
        }
        for col, col_def in columns_to_add.items():
            if col not in existing_columns:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col} {col_def}")
                if col == 'last_login':
                    cursor.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE last_login IS NULL")
        # Ciclo 9: cura que muda display_name em SQL puro anula o
        # display_skeleton junto (o WHERE ja so atinge quem muda);
        # fallback/backfill recomputam. Sem isto a linha ficaria com
        # esqueleto velho nao-NULL e a leitura indexada nao a veria.
        cursor.execute("UPDATE users SET display_name = username, display_skeleton = NULL WHERE display_name IS NULL OR display_name = ''")
        # Beta 294: saneamento da identidade exibida (idempotente,
        # SQLite e PostgreSQL): nome com espaco nas pontas apara e
        # capa fora do formato de item da loja (legado/corrompido)
        # limpa em vez de virar imagem errada nas listas.
        cursor.execute(
            "UPDATE users SET display_name = TRIM(CAST(display_name AS TEXT)), display_skeleton = NULL "
            "WHERE CAST(display_name AS TEXT) <> TRIM(CAST(display_name AS TEXT))")
        cursor.execute(
            "UPDATE users SET display_name = username, display_skeleton = NULL "
            "WHERE TRIM(CAST(display_name AS TEXT)) = ''")
        cursor.execute(
            "UPDATE users SET active_banner = '' WHERE active_banner IS NOT NULL "
            "AND CAST(active_banner AS TEXT) <> '' "
            "AND CAST(active_banner AS TEXT) NOT LIKE 'banner_%'")
        # Rodada 350: efeito de nome fora da allowlist limpa no boot
        # (legado/corrompido nao vira classe CSS inventada no front).
        cursor.execute(
            "UPDATE users SET active_name_effect = '' "
            "WHERE active_name_effect IS NOT NULL "
            "AND CAST(active_name_effect AS TEXT) <> '' "
            "AND CAST(active_name_effect AS TEXT) NOT IN "
            "('name_effect_penta', 'name_color_mata', "
            "'name_color_atlantico', 'name_color_ipe')")
        # Beta 72: coins/auth_version NULL (dado corrompido) são curados no
        # boot para nenhum fluxo precisar tratar NULL em coluna inteira.
        cursor.execute("UPDATE users SET coins = 0 WHERE coins IS NULL")
        cursor.execute("UPDATE users SET auth_version = 1 WHERE auth_version IS NULL")
        # Beta 79: rating NULL (dado corrompido) quebrava a fila ranqueada
        # com 500; cura no boot como coins/auth_version.
        cursor.execute("UPDATE users SET rating = 400 WHERE rating IS NULL")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        country_migration = cursor.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?",
            ("google_region_profile_flag_v1",)
        ).fetchone()
        if not country_migration:
            cursor.execute("UPDATE users SET country_code = '', country_locked = 0")
            cursor.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                ("google_region_profile_flag_v1",)
            )

        has_bots_table = cursor.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='classic_bots'").fetchone()
        if has_bots_table and not cursor.execute("SELECT 1 FROM schema_migrations WHERE version = ?", ("legends_parody_names_v1",)).fetchone():
            # Rodada 354/355 (A+B): nomes reais antigos nao ficam
            # literais; a troca reconhece a linha legada pelo hash
            # (classic_legend_replacement em core/constants.py).
            from core.constants import classic_legend_replacement
            for _bot_number, _old_name in cursor.execute(
                    "SELECT bot_number, name_pt FROM classic_bots").fetchall():
                _new_name = classic_legend_replacement(_old_name)
                if _new_name:
                    cursor.execute(
                        "UPDATE classic_bots SET name_pt=?, name_en=?, name_es=?, name_fr=? WHERE bot_number=?",
                        (_new_name, _new_name, _new_name, _new_name, _bot_number))
            cursor.execute("INSERT INTO schema_migrations (version) VALUES (?)", ("legends_parody_names_v1",))

        # Beta 356: v2 repete a v1 de proposito. Em producao (PG) a
        # v1 rodou com a consulta de tabelas quebrada: lista vazia,
        # nada renomeado e marcador gravado. A v2 roda uma vez com a
        # consulta corrigida; onde a v1 ja tinha funcionado (SQLite)
        # e no-op, porque nome ja ficticio nao tem substituicao.
        # Beta 357: v3 repete a troca p/ o nome completo do bot 10
        # ("Super GM Camargo"); onde a v2 ja rodou, so o nome curto
        # antigo casa e migra, sem tocar numero/selo/progresso.
        if not cursor.execute("SELECT 1 FROM schema_migrations WHERE version = ?", ("bot_fictional_names_v3",)).fetchone():
            # Juiz 1: oficiais/bonus identificaveis viram personagens
            # ficticios; reconhecimento pelo hash (sem literal antigo),
            # numero/forca/selo/progresso intactos. Tabelas podem nao
            # existir em base minima: confere antes de tocar.
            from core.constants import bot_name_replacement
            _tables = {r[0] for r in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            _tables_failed = getattr(cursor, 'failed', False)
            if 'classic_bots' in _tables:
                for _num, _old in cursor.execute(
                        "SELECT DISTINCT bot_number, name_pt FROM classic_bots").fetchall():
                    _new = bot_name_replacement(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE classic_bots SET name_pt=?, name_en=?, name_es=?, name_fr=? WHERE bot_number=? AND name_pt=?",
                            (_new, _new, _new, _new, _num, _old))
            if 'games' in _tables:
                for _col in ('white_user', 'black_user', 'creator_user'):
                    for (_old,) in cursor.execute(
                            f"SELECT DISTINCT {_col} FROM games WHERE CAST({_col} AS TEXT) LIKE 'Bot: %'").fetchall():
                        _txt = _old.decode('utf-8', 'replace') if isinstance(_old, bytes) else str(_old)
                        _new = bot_name_replacement(_txt[5:])
                        if _new:
                            cursor.execute(
                                f"UPDATE games SET {_col}=? WHERE CAST({_col} AS TEXT)=?",
                                (f"Bot: {_new}", _txt))
            if 'bot_tournament_players' in _tables:
                for (_old,) in cursor.execute(
                        "SELECT DISTINCT name FROM bot_tournament_players").fetchall():
                    _new = bot_name_replacement(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE bot_tournament_players SET name=? WHERE CAST(name AS TEXT)=?",
                            (_new, _old))
            if 'immersao_serie' in _tables:
                for (_old,) in cursor.execute(
                        "SELECT DISTINCT oponente FROM immersao_serie").fetchall():
                    _new = bot_name_replacement(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE immersao_serie SET oponente=? WHERE CAST(oponente AS TEXT)=?",
                            (_new, _old))
            # Marcador so se a lista de tabelas veio de verdade:
            # falha nao pode passar por "nada a fazer" de novo.
            if not _tables_failed:
                cursor.execute("INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)", ("bot_fictional_names_v2",))
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (?)", ("bot_fictional_names_v3",))

        # Beta 358 (pedido do Gabriel): nomes originais dos bots
        # de volta. Quem conquistou selo/progresso com o nome
        # ficticio (354-357) nao perde nada: progresso e por
        # numero/selo; aqui so o nome gravado volta ao original,
        # nas mesmas tabelas da troca. Idempotente pelo marcador;
        # nome ja original nao casa e nada muda.
        if not cursor.execute("SELECT 1 FROM schema_migrations WHERE version = ?", ("bot_original_names_v1",)).fetchone():
            from core.constants import bot_name_restoration
            _tables = {r[0] for r in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            _tables_failed = getattr(cursor, 'failed', False)
            if 'classic_bots' in _tables:
                for _num, _old in cursor.execute(
                        "SELECT DISTINCT bot_number, name_pt FROM classic_bots").fetchall():
                    _new = bot_name_restoration(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE classic_bots SET name_pt=?, name_en=?, name_es=?, name_fr=? WHERE bot_number=? AND name_pt=?",
                            (_new, _new, _new, _new, _num, _old))
            if 'games' in _tables:
                for _col in ('white_user', 'black_user', 'creator_user'):
                    for (_old,) in cursor.execute(
                            f"SELECT DISTINCT {_col} FROM games WHERE CAST({_col} AS TEXT) LIKE 'Bot: %'").fetchall():
                        _txt = _old.decode('utf-8', 'replace') if isinstance(_old, bytes) else str(_old)
                        _new = bot_name_restoration(_txt[5:])
                        if _new:
                            cursor.execute(
                                f"UPDATE games SET {_col}=? WHERE CAST({_col} AS TEXT)=?",
                                (f"Bot: {_new}", _txt))
            if 'bot_tournament_players' in _tables:
                for (_old,) in cursor.execute(
                        "SELECT DISTINCT name FROM bot_tournament_players").fetchall():
                    _new = bot_name_restoration(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE bot_tournament_players SET name=? WHERE CAST(name AS TEXT)=?",
                            (_new, _old))
            if 'immersao_serie' in _tables:
                for (_old,) in cursor.execute(
                        "SELECT DISTINCT oponente FROM immersao_serie").fetchall():
                    _new = bot_name_restoration(_old)
                    if _new:
                        cursor.execute(
                            "UPDATE immersao_serie SET oponente=? WHERE CAST(oponente AS TEXT)=?",
                            (_new, _old))
            if not _tables_failed:
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (?)", ("bot_original_names_v1",))

        if has_bots_table and not cursor.execute("SELECT 1 FROM schema_migrations WHERE version = ?", ("classic_bot_identities_v1",)).fetchone():
            # Bots comuns (42-700) ganham nome multicultural; rating, estilo e número não mudam.
            from core.bot_identity import classic_bot_identity, CLASSIC_COMMON_FIRST_NUMBER, CLASSIC_COMMON_LAST_NUMBER
            identities = [(name, name, name, name, number)
                          for number in range(CLASSIC_COMMON_FIRST_NUMBER, CLASSIC_COMMON_LAST_NUMBER + 1)
                          for name in [classic_bot_identity(number)[0]]]
            cursor.executemany(
                "UPDATE classic_bots SET name_pt=?, name_en=?, name_es=?, name_fr=? WHERE bot_number=?", identities)
            cursor.execute("INSERT INTO schema_migrations (version) VALUES (?)", ("classic_bot_identities_v1",))

        # Beta 72: mesmo padrão do índice de nick abaixo — se uma base
        # legada tiver google_sub duplicado, criar o índice único derrubava
        # o boot inteiro. Só cria sem duplicados (a duplicidade legada é
        # resolvida na mão; o login usa a primeira conta vinculada).
        # Beta 135 (500#69): GROUP BY CAST — gemea TEXT+BLOB do mesmo
        # sub nao casava no GROUP BY cru e o indice unico derrubava o
        # boot (ou passava duplicado). O aviso lista os USERNAMES dos
        # grupos duplicados (nunca o sub) p/ resolver na mao.
        duplicate_google_rows = cursor.execute(
            "SELECT CAST(username AS TEXT) AS username, "
            "CAST(google_sub AS TEXT) AS sub FROM users "
            "WHERE google_sub IS NOT NULL AND CAST(google_sub AS TEXT) IN ("
            "SELECT CAST(google_sub AS TEXT) FROM users "
            "WHERE google_sub IS NOT NULL "
            "GROUP BY CAST(google_sub AS TEXT) HAVING COUNT(*) > 1) "
            "ORDER BY CAST(google_sub AS TEXT), CAST(username AS TEXT) LIMIT 100"
        ).fetchall()
        if not duplicate_google_rows:
            cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_google_sub_unique ON users (google_sub)")
        else:
            _dup_groups = {}
            for _row in duplicate_google_rows:
                _dup_groups.setdefault(_row['sub'], []).append(_row['username'])
            logger.warning(
                "Índice único users_google_sub_unique NÃO criado: "
                "google_sub duplicado legado entre as contas %s; "
                "resolver na mão.",
                '; '.join(', '.join(names) for names in _dup_groups.values()))
        # Nick é identidade: Gabriel/gabriel não podem virar duas contas. Só cria
        # o índice se uma base antiga ainda não tiver duplicados por caixa.
        duplicate_nicks = cursor.execute(
            "SELECT LOWER(username) AS nick FROM users GROUP BY LOWER(username) HAVING COUNT(*) > 1 LIMIT 1"
        ).fetchone()
        if not duplicate_nicks:
            cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_username_lower_unique ON users (LOWER(username))")
        else:
            logger.warning("Índice único users_username_lower_unique NÃO criado: "
                           "há nick duplicado por caixa legado para resolver na mão.")  # Beta 112 (#218)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS auth_sessions (
                token_hash TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                expires_at TEXT NOT NULL,
                last_used_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                rotated_at TEXT
            )
        ''')
        # Beta 112 (#215): base antiga ganha a marca de predecessor.
        cursor.execute("PRAGMA table_info(auth_sessions)")
        _auth_cols = {row['name'] for row in cursor.fetchall()}
        if 'rotated_at' not in _auth_cols:
            cursor.execute("ALTER TABLE auth_sessions ADD COLUMN rotated_at TEXT")
        # Beta 139 (500#35): familia do token (um login/aparelho e suas
        # rotacoes). Logout revoga predecessores so da propria familia.
        if 'family_id' not in _auth_cols:
            cursor.execute("ALTER TABLE auth_sessions ADD COLUMN family_id TEXT")
        # Beta 149 (500#29): rotulo grosseiro do aparelho (sistema +
        # navegador, nunca o User-Agent cru) e IP mascarado, para o
        # dono reconhecer e revogar a sessao de cada aparelho. Linha
        # antiga fica NULL e a lista mostra rotulo vazio.
        if 'device_label' not in _auth_cols:
            cursor.execute("ALTER TABLE auth_sessions ADD COLUMN device_label TEXT")
        if 'ip_hint' not in _auth_cols:
            cursor.execute("ALTER TABLE auth_sessions ADD COLUMN ip_hint TEXT")
        # Beta 150 (500#76): trilha persistente de eventos de
        # seguranca, sem PII (tipo + instante + hash do sujeito).
        # CREATE IF NOT EXISTS idempotente nos dois bancos; a
        # retencao de 180 dias e podada em core/audit.py.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS security_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event TEXT NOT NULL,
                subject_hash TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS security_events_created_idx ON security_events (created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS auth_sessions_username_idx ON auth_sessions (username, expires_at)")
        # Beta 137 (500#237): sessao orfa (conta ja excluida) sai no boot.
        purge_orphan_auth_sessions(cursor)

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS promo_redemptions (
                code TEXT NOT NULL,
                username TEXT NOT NULL,
                redeemed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(code, username)
            )
        ''')
        # Beta 151 (500#134/#81): migracoes de boot idempotentes —
        # resgate promo legado vira hash; ADMIN_USERS vira is_admin.
        _migrate_promo_redemption_codes(cursor)
        _migrate_admin_users_env(cursor)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS achievements (
                username TEXT NOT NULL,
                seal TEXT NOT NULL,
                earned_at TEXT DEFAULT CURRENT_TIMESTAMP,
                seen_at TEXT,
                PRIMARY KEY (username, seal)
            )
        ''')
        # Beta 349: "visto" do titulo no servidor (badge vermelho).
        # Coluna nova: selo que ja existia nasce visto (seen_at =
        # earned_at), sem enxurrada de badge p/ todo mundo; concessao
        # nova e backfill gravam NULL (nao visto) e acendem.
        cursor.execute("PRAGMA table_info(achievements)")
        if 'seen_at' not in {row['name'] for row in cursor.fetchall()}:
            cursor.execute(
                "ALTER TABLE achievements ADD COLUMN seen_at TEXT")
            cursor.execute(
                "UPDATE achievements SET seen_at = "
                "COALESCE(earned_at, CURRENT_TIMESTAMP) "
                "WHERE seen_at IS NULL")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS friend_requests (
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (sender, recipient)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_presence (
                username TEXT PRIMARY KEY,
                last_seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS user_presence_last_seen_idx ON user_presence (last_seen_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_rating ON users (rating DESC, id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_username_lower ON users (LOWER(username))")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS direct_challenges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                time_control TEXT NOT NULL DEFAULT '180,2',
                status TEXT NOT NULL DEFAULT 'pending',
                game_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                responded_at TEXT
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS direct_challenges_recipient_status_idx ON direct_challenges (recipient, status)")
        cursor.execute("CREATE INDEX IF NOT EXISTS direct_challenges_sender_status_idx ON direct_challenges (sender, status)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ranked_queue (
                username TEXT PRIMARY KEY,
                rating INTEGER NOT NULL,
                min_rating INTEGER NOT NULL DEFAULT 0,
                max_rating INTEGER NOT NULL DEFAULT 2147483647,
                time_control TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'waiting',
                game_id TEXT,
                queued_at TEXT DEFAULT CURRENT_TIMESTAMP,
                heartbeat_at TEXT,
                allow_other_time_control INTEGER NOT NULL DEFAULT 0
            )
        ''')
        cursor.execute("PRAGMA table_info(ranked_queue)")
        ranked_queue_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'min_rating': "INTEGER NOT NULL DEFAULT 0",
            'max_rating': "INTEGER NOT NULL DEFAULT 2147483647",
            'heartbeat_at': "TEXT",
            # Beta 164 (300#11): consentimento explicito p/ parear com
            # outro ritmo; vaga antiga nasce 0 (so o ritmo escolhido).
            'allow_other_time_control': "INTEGER NOT NULL DEFAULT 0",
        }.items():
            if column not in ranked_queue_columns:
                cursor.execute(f"ALTER TABLE ranked_queue ADD COLUMN {column} {definition}")
        cursor.execute("CREATE INDEX IF NOT EXISTS ranked_queue_status_time_idx ON ranked_queue (status, time_control, queued_at)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                content TEXT NOT NULL,
                sent_at TEXT DEFAULT CURRENT_TIMESTAMP,
                edited_at TEXT
            )
        ''')
        # Beta 146 (500#258): base antiga ganha edited_at (mensagem
        # editada se anuncia; sem a coluna a edicao reescrevia a
        # conversa em silencio) e a tabela de denuncias, com snapshot
        # do conteudo (apagar/editar depois nao apaga a prova).
        cursor.execute("PRAGMA table_info(messages)")
        if 'edited_at' not in {row['name'] for row in cursor.fetchall()}:
            cursor.execute("ALTER TABLE messages ADD COLUMN edited_at TEXT")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS message_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id INTEGER NOT NULL,
                reporter TEXT NOT NULL,
                reported_user TEXT NOT NULL,
                content_snapshot TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(message_id, reporter)
            )
        ''')
        # Beta 147 (500#265): bloqueio social (quem bloqueou, quem foi
        # bloqueado). Sem FK, como o resto do esquema; a purga de conta
        # limpa os dois lados (reset preserva bloqueio alheio).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_blocks (
                blocker TEXT NOT NULL,
                blocked TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (blocker, blocked)
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_user_blocks_blocked
            ON user_blocks(blocked)
        ''')
        # Beta 148 (500#147): mute do chat da partida (quem silenciou,
        # quem foi silenciado). Diferente do bloqueio, nao desfaz
        # amizade nem barra DM/desafio: so esconde as mensagens do
        # silenciado no chat da partida p/ quem silenciou. Sem FK,
        # como user_blocks; a purga de conta limpa os dois lados.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_mutes (
                muter TEXT NOT NULL,
                muted TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (muter, muted)
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_user_mutes_muted
            ON user_mutes(muted)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS clubs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                description TEXT DEFAULT '',
                leader TEXT NOT NULL,
                badge_id INTEGER DEFAULT 1,
                privacy TEXT DEFAULT 'public',
                password_hash TEXT,
                min_rating INTEGER DEFAULT 0,
                member_count INTEGER DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS club_members (
                club_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                role TEXT DEFAULT 'member',
                joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (club_id, username)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS club_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                content TEXT NOT NULL,
                sent_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS club_challenges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                club_id INTEGER NOT NULL,
                creator TEXT NOT NULL,
                time_control TEXT NOT NULL DEFAULT '180,2',
                mode TEXT NOT NULL DEFAULT 'blitz',
                status TEXT NOT NULL DEFAULT 'open',
                game_id TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Beta 158 (300#41/#95): f-string so para o DEFAULT de fen vir
        # de INITIAL_FEN; o texto do DDL gerado e o mesmo de antes.
        cursor.execute(f'''
            CREATE TABLE IF NOT EXISTS games (
                id TEXT PRIMARY KEY,
                white_user TEXT,
                black_user TEXT,
                creator_user TEXT NOT NULL,
                creator_color TEXT NOT NULL DEFAULT 'random',
                game_type TEXT NOT NULL DEFAULT 'bot',
                time_initial INTEGER NOT NULL DEFAULT 180,
                time_increment INTEGER NOT NULL DEFAULT 2,
                white_time REAL NOT NULL DEFAULT 180,
                black_time REAL NOT NULL DEFAULT 180,
                last_move_time REAL,
                fen TEXT NOT NULL DEFAULT '{INITIAL_FEN}',
                history TEXT DEFAULT '[]',
                turn TEXT NOT NULL DEFAULT 'w',
                status TEXT NOT NULL DEFAULT 'waiting',
                winner TEXT,
                termination_reason TEXT,
                bot_number INTEGER DEFAULT 0,
                bot_rating INTEGER DEFAULT 500,
                bot_seal TEXT DEFAULT '',
                classic_mode TEXT DEFAULT '',
                classic_bot_number INTEGER DEFAULT 0,
                rated INTEGER DEFAULT 0,
                draw_offered_by TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("PRAGMA table_info(games)")
        game_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'classic_mode': "TEXT DEFAULT ''",
            'classic_bot_number': "INTEGER DEFAULT 0",
            'takeback_requested_by': "TEXT",
            'restored': "INTEGER DEFAULT 0",
            'assisted': "INTEGER DEFAULT 0",
            'draw_offer_count': "INTEGER NOT NULL DEFAULT 0",
            'draw_offer_history_len': "INTEGER NOT NULL DEFAULT -1",
            # Beta 147 (500#105): credito de lag ja concedido a cada
            # lado nesta partida; o orcamento acumulado vive na linha
            # e e gravado no mesmo UPDATE guardado do lance.
            'lag_credit_white': "REAL NOT NULL DEFAULT 0",
            'lag_credit_black': "REAL NOT NULL DEFAULT 0"
        }.items():
            if column not in game_columns:
                cursor.execute(f"ALTER TABLE games ADD COLUMN {column} {definition}")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS server_state (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_aborts (
                game_id TEXT NOT NULL UNIQUE,
                username TEXT NOT NULL,
                aborted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_game_aborts_user_time
            ON game_aborts(username, aborted_at)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS rematch_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT NOT NULL,
                requester TEXT NOT NULL,
                opponent TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                new_game_id TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                responded_at TEXT,
                UNIQUE(game_id, requester)
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_rematch_inbox
            ON rematch_requests(opponent, status, created_at)
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_rematch_expiry
            ON rematch_requests(status, created_at)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS gift_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender TEXT NOT NULL,
                recipient TEXT NOT NULL,
                item_id TEXT NOT NULL,
                message TEXT NOT NULL DEFAULT '',
                item_price INTEGER NOT NULL,
                fee INTEGER NOT NULL DEFAULT 50,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                responded_at TEXT
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_gift_inbox
            ON gift_requests(recipient, status, created_at)
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_gift_expiry
            ON gift_requests(status, created_at)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS mission_awards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                mission_id INTEGER NOT NULL,
                game_id TEXT,
                awarded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_mission_awards_user
            ON mission_awards(username, mission_id)
        ''')
        # Beta 134 (500#167): segunda barreira contra award duplicado da
        # mesma partida. Primeiro dedupe dos legados (mantem o menor id
        # por username/mission_id/game_id, so onde game_id nao e NULL);
        # depois o indice unico PARCIAL. Awards sem partida (game_id
        # NULL) ficam fora do indice e intactos. Indice parcial e nativo
        # no SQLite e no PostgreSQL, e o tradutor (core/db_postgres.py)
        # nao reescreve CREATE INDEX: a clausula WHERE passa verbatim.
        cursor.execute('''
            DELETE FROM mission_awards
            WHERE game_id IS NOT NULL
              AND id NOT IN (
                  SELECT MIN(id) FROM mission_awards
                  WHERE game_id IS NOT NULL
                  GROUP BY username, mission_id, game_id
              )
        ''')
        cursor.execute('''
            CREATE UNIQUE INDEX IF NOT EXISTS idx_mission_awards_game_unique
            ON mission_awards(username, mission_id, game_id)
            WHERE game_id IS NOT NULL
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_chat (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_game_chat_game
            ON game_chat(game_id, id)
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS online_profiles (
                username TEXT NOT NULL, mode TEXT NOT NULL,
                rating INTEGER NOT NULL DEFAULT 400,
                games_played INTEGER NOT NULL DEFAULT 0,
                calib_base_rating INTEGER DEFAULT 0,
                calib2_games INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (username, mode)
            )''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS classic_profiles (
                username TEXT NOT NULL,
                mode TEXT NOT NULL DEFAULT 'blitz',
                rating INTEGER NOT NULL DEFAULT 400,
                games_played INTEGER NOT NULL DEFAULT 0,
                last_simulation TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, mode)
            )
        ''')
        cursor.execute("PRAGMA table_info(classic_profiles)")
        classic_profile_columns = {row['name'] for row in cursor.fetchall()}
        if 'games_played' not in classic_profile_columns:
            cursor.execute("ALTER TABLE classic_profiles ADD COLUMN games_played INTEGER NOT NULL DEFAULT 0")
        # --- Sistema de rating (calibrações) ---
        cursor.execute("PRAGMA table_info(users)")
        rating_user_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'calib1_results': "TEXT DEFAULT '[]'",
            'calib_base_rating': "INTEGER DEFAULT 0",
            'calib2_games': "INTEGER DEFAULT 0"
        }.items():
            if column not in rating_user_columns:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        cursor.execute("PRAGMA table_info(classic_profiles)")
        rating_profile_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'calib_base_rating': "INTEGER DEFAULT 0",
            'calib2_games': "INTEGER DEFAULT 0"
        }.items():
            if column not in rating_profile_columns:
                cursor.execute(f"ALTER TABLE classic_profiles ADD COLUMN {column} {definition}")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_analysis (
                game_id TEXT PRIMARY KEY,
                history_len INTEGER NOT NULL,
                payload TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_rating_results (
                game_id TEXT NOT NULL,
                username TEXT NOT NULL,
                kind TEXT NOT NULL,
                mode TEXT DEFAULT '',
                old_rating INTEGER NOT NULL,
                new_rating INTEGER NOT NULL,
                delta INTEGER NOT NULL,
                phase TEXT NOT NULL,
                step INTEGER DEFAULT 0,
                total INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (game_id, username, kind)
            )
        ''')
        # Senhas antigas gravadas em texto puro são trocadas pelo hash na inicialização (uma única vez).
        from werkzeug.security import generate_password_hash as _hash_password
        from core.security import PASSWORD_HASH_METHOD  # Beta 99: hash pinado
        # Beta 44: o SELECT filtra só as senhas legadas em texto puro. Antes lia
        # a tabela inteira a cada boot (todas as contas, hashes inclusive).
        cursor.execute("SELECT username, password FROM users WHERE password IS NOT NULL AND password <> '' AND password NOT LIKE 'pbkdf2:%' AND password NOT LIKE 'scrypt:%'")
        for legacy_row in cursor.fetchall():
            stored_password = legacy_row['password']
            if isinstance(stored_password, bytes):  # Beta 92: BLOB não derruba o boot
                stored_password = stored_password.decode('utf-8', 'replace')
            if not stored_password.startswith(('pbkdf2:', 'scrypt:')):
                cursor.execute("UPDATE users SET password = ? WHERE username = ?", (_hash_password(stored_password, method=PASSWORD_HASH_METHOD), legacy_row['username']))
        # Beta 112 (#217): as curas LEGADAS de calibração abaixo são
        # migração de uma vez (schema_migrations), não varredura em todo
        # boot. O marcador mora no próprio banco: base antiga restaurada
        # (sem marcador) roda uma vez; base atual pula. Curas de dado
        # corrompido que pode recorrer (NULLs, clubes, senhas legadas)
        # seguem em todo boot de propósito.
        if not cursor.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?",
                ("beta112_calibration_curas_v1",)).fetchone():
            # Beta 52: a calibração obrigatória foi excluída, mas contas antigas
            # ficaram com calibrated=0 e o rating ranqueado nunca liquidava.
            # Marca todos como calibrated e fixa a base no rating atual ANTES da
            # migração abaixo (que pula a 2ª calibração de quem já calibrou):
            # quem nunca calibrou começa a 2ª calibração do zero, com a base no
            # rating que tem hoje. Idempotente e não atinge conta nova/resetada
            # (nascem calibrated=1).
            cursor.execute("UPDATE users SET calibrated = 1, calib_base_rating = rating WHERE calibrated = 0 AND calib_base_rating = 0")
            cursor.execute("UPDATE users SET calibrated = 1 WHERE calibrated = 0")
            # Beta 72: o UPDATE que pula a 2ª calibração rodava em TODO boot e
            # apagava a calibração de conta nova/resetada (calibrated=1,
            # calib_base_rating=0, calib2_games=0 casava com ele: calib2_games
            # virava 5 no primeiro reinício). Agora é migração ÚNICA
            # (schema_migrations) e só atinge quem já jogou calibração
            # (calibration_games > 0, resultados guardados ou rating já mexido —
            # conta nova/resetada tem rating 400 e nenhum dos sinais).
            if not cursor.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?",
                    ("beta72_calibration_boot_migration_v1",)).fetchone():
                # Contas que já terminaram a calibração antes deste sistema não refazem a 2ª calibração.
                cursor.execute(
                    "UPDATE users SET calib_base_rating = rating, calib2_games = 5 "
                    "WHERE calibrated = 1 AND calib_base_rating = 0 AND calib2_games = 0 "
                    "AND (COALESCE(calibration_games, 0) > 0 "
                    "     OR (calib1_results IS NOT NULL AND calib1_results NOT IN ('', '[]')) "
                    "     OR COALESCE(rating, 400) <> 400)")
                cursor.execute(
                    "INSERT INTO schema_migrations (version) VALUES (?)",
                    ("beta72_calibration_boot_migration_v1",))
            # Beta 104 (300#27): teto da migração clássica = CALIB2_GAMES (10), não 5.
            cursor.execute("UPDATE classic_profiles SET calib2_games = MIN(games_played, 10) WHERE games_played > 0 AND calib2_games = 0 AND calib_base_rating = 0")
            # Calibração inicial que estava no meio, sem o resultado das partidas guardado: recomeça.
            cursor.execute("UPDATE users SET calibration_games = 0 WHERE calibrated = 1 AND calibration_games > 0 AND (calib1_results IS NULL OR calib1_results = '[]')")
            cursor.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                ("beta112_calibration_curas_v1",))
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS classic_bots (
                username TEXT NOT NULL,
                bot_number INTEGER NOT NULL,
                mode TEXT NOT NULL DEFAULT 'blitz',
                name_pt TEXT NOT NULL,
                name_en TEXT NOT NULL,
                name_es TEXT NOT NULL,
                name_fr TEXT NOT NULL,
                rating INTEGER NOT NULL,
                style TEXT NOT NULL,
                PRIMARY KEY (username, mode, bot_number)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS missions (
                username TEXT NOT NULL,
                mission_id INTEGER NOT NULL,
                progress INTEGER DEFAULT 0,
                completed INTEGER DEFAULT 0,
                claimed INTEGER DEFAULT 0,
                PRIMARY KEY (username, mission_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_missions (
                username TEXT NOT NULL,
                day TEXT NOT NULL,
                mission_key TEXT NOT NULL,
                progress INTEGER DEFAULT 0,
                claimed INTEGER DEFAULT 0,
                PRIMARY KEY (username, day, mission_key)
            )
        ''')
        # Beta 294: diplomas resgatados (uma vez) e vitrine do perfil
        # (ate 3 selos/diplomas fixados, parte da identidade).
        # Beta 294: pentacoin (moeda rara) + concessoes uma-vez.
        # Beta 296 (503 em producao): o ALTER em try/except derrubava
        # o boot no PostgreSQL a partir do SEGUNDO deploy — a coluna
        # ja existia, o ALTER falhava, o except engolia, mas a
        # transacao ficava abortada e o proximo statement levantava
        # InFailedSqlTransaction (worker exited code 3 em loop).
        # Coluna nova se confere antes (PRAGMA traduzido), nunca
        # try/except em volta de SQL dentro da transacao de boot.
        cursor.execute("PRAGMA table_info(users)")
        if 'pentacoins' not in {row['name'] for row in cursor.fetchall()}:
            cursor.execute(
                "ALTER TABLE users ADD COLUMN pentacoins INTEGER DEFAULT 0")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pentacoin_grants (
                username TEXT NOT NULL,
                grant_key TEXT NOT NULL,
                amount INTEGER NOT NULL DEFAULT 0,
                granted_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, grant_key)
            )
        ''')
        # Rodada 350 (frente extra): cargas/validade das utilidades
        # consumiveis/temporarias + partidas favoritas.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS shop_utilities (
                username TEXT NOT NULL,
                item_id TEXT NOT NULL,
                charges INTEGER NOT NULL DEFAULT 0,
                expires_at REAL NOT NULL DEFAULT 0,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, item_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_favorite_games (
                username TEXT NOT NULL,
                game_id TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, game_id)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS diploma_claims (
                username TEXT NOT NULL,
                diploma_key TEXT NOT NULL,
                claimed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, diploma_key)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_showcase (
                username TEXT NOT NULL,
                item_key TEXT NOT NULL,
                position INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (username, item_key)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS study_solved (
                username TEXT NOT NULL,
                puzzle_id TEXT NOT NULL,
                theme TEXT NOT NULL,
                solved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (username, puzzle_id)
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS study_solved_user_theme_idx ON study_solved (username, theme)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_result_settlements (
                game_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (game_id, kind)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS game_coin_awards (
                game_id TEXT NOT NULL,
                username TEXT NOT NULL,
                amount INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (game_id, username)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS club_join_requests (
                club_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (club_id, username)
            )
        ''')
        # Beta 334: fila de relatorios de bugs para o painel administrativo.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bug_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'bug',
                severity TEXT NOT NULL DEFAULT 'medium',
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                page_context TEXT DEFAULT '',
                app_version TEXT DEFAULT '',
                user_agent TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open',
                admin_notes TEXT DEFAULT '',
                resolved_by TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS bug_reports_status_created_idx ON bug_reports (status, created_at)")
        cursor.execute("CREATE INDEX IF NOT EXISTS bug_reports_user_idx ON bug_reports (CAST(username AS TEXT))")
        # Rodada 354/355: aceite legal append-only por user_id
        # (nunca sobrescreve; login nao regrava em silencio) e
        # consentimento do responsavel idem (revogar = linha nova).
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS legal_acceptances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT NOT NULL DEFAULT '',
                document TEXT NOT NULL,
                version TEXT NOT NULL,
                via TEXT NOT NULL DEFAULT '',
                accepted_at INTEGER NOT NULL
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS legal_acceptances_user_idx ON legal_acceptances (user_id, document, version)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS guardian_consents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                child_user_id INTEGER NOT NULL,
                guardian_user_id INTEGER,
                scope TEXT NOT NULL DEFAULT 'kids_account_and_sync',
                version TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                via TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS guardian_consents_child_idx ON guardian_consents (child_user_id, id)")
        # Beta 335: log de auditoria das acoes do painel administrativo separado.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operator_name TEXT NOT NULL DEFAULT 'admin',
                action TEXT NOT NULL,
                target_user TEXT DEFAULT '',
                detail TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("PRAGMA table_info(admin_audit_log)")
        audit_cols = {row['name'] for row in cursor.fetchall()}
        for col, col_def in {
            'before_val': "TEXT DEFAULT ''",
            'after_val': "TEXT DEFAULT ''",
            'reason': "TEXT DEFAULT ''",
            'ip_address': "TEXT DEFAULT ''",
            'idempotency_key': "TEXT DEFAULT ''",
        }.items():
            if col not in audit_cols:
                cursor.execute(f"ALTER TABLE admin_audit_log ADD COLUMN {col} {col_def}")
        cursor.execute("CREATE INDEX IF NOT EXISTS admin_audit_target_idx ON admin_audit_log (CAST(target_user AS TEXT), created_at)")

        # Beta 336 (Capybara Admin Fase 1): equipe, banimentos, presentes e idempotencia.
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'readonly',
                totp_secret TEXT DEFAULT '',
                totp_enabled INTEGER NOT NULL DEFAULT 0,
                is_active INTEGER NOT NULL DEFAULT 1,
                daily_gift_limit INTEGER NOT NULL DEFAULT 500,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                last_login_at TEXT DEFAULT ''
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS player_bans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                reason TEXT NOT NULL,
                banned_by TEXT NOT NULL,
                duration_hours INTEGER DEFAULT 0,
                expires_at TEXT DEFAULT '',
                is_active INTEGER NOT NULL DEFAULT 1,
                unbanned_by TEXT DEFAULT '',
                unbanned_at TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS player_bans_user_active_idx ON player_bans (CAST(username AS TEXT), is_active)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS player_gifts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipient TEXT NOT NULL,
                gift_type TEXT NOT NULL DEFAULT 'camarcoins',
                item_id TEXT DEFAULT '',
                amount INTEGER NOT NULL DEFAULT 0,
                message TEXT DEFAULT '',
                sent_by TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                expires_at TEXT NOT NULL DEFAULT '',
                claimed_at TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS player_gifts_recip_status_idx ON player_gifts (CAST(recipient AS TEXT), CAST(status AS TEXT))")
        # Beta 340: anti-replay do 2FA da equipe (ultimo passo TOTP aceito)
        # e nonces das chamadas assinadas do painel. Sem guardar o ultimo
        # passo, o mesmo codigo valia varias vezes dentro da janela de 90s;
        # sem nonce, uma chamada capturada podia ser repetida.
        cursor.execute("PRAGMA table_info(admin_users)")
        admin_user_cols = {row['name'] for row in cursor.fetchall()}
        if 'totp_last_counter' not in admin_user_cols:
            cursor.execute("ALTER TABLE admin_users ADD COLUMN totp_last_counter INTEGER NOT NULL DEFAULT -1")
        if 'cred_version' not in admin_user_cols:
            # Trocar senha/2FA do funcionario derruba a sessao aberta dele.
            cursor.execute("ALTER TABLE admin_users ADD COLUMN cred_version INTEGER NOT NULL DEFAULT 1")
        cursor.execute("CREATE INDEX IF NOT EXISTS admin_audit_operator_idx ON admin_audit_log (CAST(operator_name AS TEXT), created_at)")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_api_nonces (
                nonce TEXT PRIMARY KEY,
                expires_at TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute("PRAGMA table_info(player_gifts)")
        gift_cols = {row['name'] for row in cursor.fetchall()}
        for col in ('resent_by', 'resent_at'):
            if col not in gift_cols:
                cursor.execute(f"ALTER TABLE player_gifts ADD COLUMN {col} TEXT DEFAULT ''")
        cursor.execute("CREATE INDEX IF NOT EXISTS admin_api_nonces_expires_idx ON admin_api_nonces (CAST(expires_at AS TEXT))")
        cursor.execute("CREATE INDEX IF NOT EXISTS player_gifts_sent_created_idx ON player_gifts (CAST(sent_by AS TEXT), CAST(created_at AS TEXT))")
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS admin_idempotency (
                idempotency_key TEXT PRIMARY KEY,
                endpoint TEXT NOT NULL,
                response_json TEXT NOT NULL,
                status_code INTEGER NOT NULL DEFAULT 200,
                payload_hash TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        # Beta 342: hash do payload da idempotencia (mesma chave com
        # corpo diferente = 409). Coluna nova em base existente.
        cursor.execute("PRAGMA table_info(admin_idempotency)")
        idem_cols = {row['name'] for row in cursor.fetchall()}
        if 'payload_hash' not in idem_cols:
            cursor.execute("ALTER TABLE admin_idempotency ADD COLUMN payload_hash TEXT DEFAULT ''")
        cursor.execute("CREATE INDEX IF NOT EXISTS admin_idempotency_created_idx ON admin_idempotency (CAST(created_at AS TEXT))")
        # Beta 341 (compat PostgreSQL): base existente com dados
        # importados pode estar com a sequencia SERIAL das tabelas
        # do painel atras do MAX(id); sem isto o primeiro presente/
        # banimento/membro/bug/auditoria pos-deploy bate em chave
        # duplicada. So avanca sequencia atrasada, nunca volta.
        _resync_admin_serial_sequences(cursor)
        # Beta 71: upgrade de clubes. Colunas novas entram por migração
        # idempotente (clubes antigos continuam válidos; o dono atual segue
        # líder) e as tabelas novas guardam guerras/utilidades sem tocar nas
        # tabelas que já existiam.
        cursor.execute("PRAGMA table_info(clubs)")
        club_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'announcement': "TEXT DEFAULT ''", 'pinned_message_id': "INTEGER",
            'xp': "INTEGER NOT NULL DEFAULT 0", 'trophies': "INTEGER NOT NULL DEFAULT 0",
            'invite_code': "TEXT", 'max_members': "INTEGER NOT NULL DEFAULT 50",
            # Beta 160 (500#225): validade/usos do codigo de convite.
            'invite_code_created_at': "TEXT",
            'invite_code_uses': "INTEGER NOT NULL DEFAULT 0",
            'recruiting_open': "INTEGER NOT NULL DEFAULT 1",
            'welcome_message': "TEXT DEFAULT ''", 'rules': "TEXT DEFAULT ''",
            'slogan': "TEXT DEFAULT ''", 'tag': "TEXT DEFAULT ''",
            'accent': "TEXT DEFAULT 'amber'", 'treasury': "INTEGER NOT NULL DEFAULT 0",
            'weekly_goal': "INTEGER NOT NULL DEFAULT 10", 'goal_claimed_week': "TEXT DEFAULT ''",
            'founder': "TEXT DEFAULT ''", 'featured_member': "TEXT DEFAULT ''",
            'officer_notes': "TEXT DEFAULT ''", 'watchlist': "TEXT DEFAULT ''",
            # Ciclo 11: esqueleto confusavel gravado, SEM default
            # ('' e esqueleto legitimo de tag vazia/nome so de
            # espacos; NULL = nao preenchido, fallback da leitura)
            # e sem UNIQUE (gemeas legadas de esqueleto existem).
            'name_skeleton': "TEXT", 'tag_skeleton': "TEXT",
        }.items():
            if column not in club_columns:
                cursor.execute(f"ALTER TABLE clubs ADD COLUMN {column} {definition}")
        cursor.execute("PRAGMA table_info(club_members)")
        club_member_columns = {row['name'] for row in cursor.fetchall()}
        for column, definition in {
            'nickname': "TEXT DEFAULT ''", 'title': "TEXT DEFAULT ''",
            'muted_until': "TEXT", 'last_checkin': "TEXT DEFAULT ''",
            'checkins': "INTEGER NOT NULL DEFAULT 0", 'donated': "INTEGER NOT NULL DEFAULT 0",
        }.items():
            if column not in club_member_columns:
                cursor.execute(f"ALTER TABLE club_members ADD COLUMN {column} {definition}")
        # Beta 72: a cura de liderança/fundador roda DEPOIS de criar as
        # tabelas novas de clube (abaixo), para poder apagar clube órfão
        # com todas as tabelas filhas sem quebrar base pré-Beta 71.
        for statement in (
            """CREATE TABLE IF NOT EXISTS club_bans (
                club_id INTEGER NOT NULL, username TEXT NOT NULL, banned_by TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (club_id, username))""",
            """CREATE TABLE IF NOT EXISTS club_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL, actor TEXT NOT NULL,
                kind TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS club_wars (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_a INTEGER NOT NULL, club_b INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending', friendly INTEGER NOT NULL DEFAULT 0,
                duration_hours INTEGER NOT NULL DEFAULT 24, starts_at TEXT, ends_at TEXT,
                winner_club_id INTEGER, score_a REAL NOT NULL DEFAULT 0, score_b REAL NOT NULL DEFAULT 0,
                created_by TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, finished_at TEXT)""",
            """CREATE TABLE IF NOT EXISTS club_war_members (
                war_id INTEGER NOT NULL, club_id INTEGER NOT NULL, username TEXT NOT NULL,
                PRIMARY KEY (war_id, username))""",
            # Uma linha por partida contada: a chave primária é a guarda contra
            # placar duplicado quando dois polls sincronizam a guerra juntos.
            """CREATE TABLE IF NOT EXISTS club_war_games (
                war_id INTEGER NOT NULL, game_id TEXT NOT NULL,
                points_a REAL NOT NULL DEFAULT 0, points_b REAL NOT NULL DEFAULT 0,
                white_user TEXT NOT NULL, black_user TEXT NOT NULL, winner TEXT NOT NULL,
                counted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (war_id, game_id))""",
            """CREATE TABLE IF NOT EXISTS club_war_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, war_id INTEGER NOT NULL, club_id INTEGER NOT NULL,
                sender TEXT NOT NULL, content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS club_polls (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL, question TEXT NOT NULL,
                options TEXT NOT NULL, created_by TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS club_poll_votes (
                poll_id INTEGER NOT NULL, username TEXT NOT NULL, option_index INTEGER NOT NULL,
                PRIMARY KEY (poll_id, username))""",
            """CREATE TABLE IF NOT EXISTS club_calendar_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL, title TEXT NOT NULL,
                starts_at TEXT NOT NULL, created_by TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS club_event_rsvps (
                event_id INTEGER NOT NULL, username TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'going',
                PRIMARY KEY (event_id, username))""",
            """CREATE TABLE IF NOT EXISTS club_follows (
                club_id INTEGER NOT NULL, username TEXT NOT NULL, PRIMARY KEY (club_id, username))""",
            """CREATE TABLE IF NOT EXISTS club_invites (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL, inviter TEXT NOT NULL,
                invitee TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            """CREATE TABLE IF NOT EXISTS club_message_reactions (
                message_id INTEGER NOT NULL, username TEXT NOT NULL,
                PRIMARY KEY (message_id, username))""",
            """CREATE TABLE IF NOT EXISTS club_tournaments (
                id INTEGER PRIMARY KEY AUTOINCREMENT, club_id INTEGER NOT NULL, name TEXT NOT NULL,
                starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open',
                created_by TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            # Beta 146 (500#328): livro-razao anti-farm de XP (ver
            # helpers acima); chave opaca, sem username em texto puro.
            """CREATE TABLE IF NOT EXISTS club_xp_ledger (
                ledger_key TEXT PRIMARY KEY, club_id INTEGER NOT NULL,
                kind TEXT NOT NULL, day TEXT NOT NULL DEFAULT '',
                xp INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""",
            "CREATE INDEX IF NOT EXISTS club_xp_ledger_club_idx ON club_xp_ledger (club_id, kind, day)",
            "CREATE INDEX IF NOT EXISTS club_events_club_idx ON club_events (club_id, id)",
            # Beta 142 (500#306): retencao do feed por clube+data.
            "CREATE INDEX IF NOT EXISTS club_events_club_created_idx ON club_events (club_id, created_at)",
            # Beta 142 (500#23): validacao da familia da sessao por
            # requisicao (username+family_id) sem varrer auth_sessions.
            "CREATE INDEX IF NOT EXISTS auth_sessions_family_idx ON auth_sessions (username, family_id)",
            "CREATE INDEX IF NOT EXISTS club_wars_clubs_idx ON club_wars (club_a, club_b, status)",
            "CREATE INDEX IF NOT EXISTS club_war_games_war_idx ON club_war_games (war_id)",
            "CREATE INDEX IF NOT EXISTS club_invites_invitee_idx ON club_invites (invitee, status)",
            # Ciclo 15 (latencia): club_messages/club_polls/
            # club_tournaments/club_calendar_events nao tinham
            # indice nenhum — contagem/pagina/utilidades por
            # club_id varriam a tabela de todos os clubes (28 ms
            # a 200 mil mensagens no SQLite). (club_id, id) e a
            # ordem das consultas reais (WHERE club_id = ?
            # ORDER BY id). Nao e indice de games/club_war
            # (decisao do Gabriel intacta); tabelas pequenas,
            # construcao no boot proporcional — ressalva de
            # sempre: CREATE INDEX trava escrita na construcao
            # em base grande (PG sem CONCURRENTLY no tradutor).
            "CREATE INDEX IF NOT EXISTS club_messages_club_idx ON club_messages (club_id, id)",
            "CREATE INDEX IF NOT EXISTS club_polls_club_idx ON club_polls (club_id, id)",
            "CREATE INDEX IF NOT EXISTS club_tournaments_club_idx ON club_tournaments (club_id, id)",
            "CREATE INDEX IF NOT EXISTS club_calendar_events_club_idx ON club_calendar_events (club_id, id)",
            # Beta 72: o índice único de invite_code é criado após o
            # backfill abaixo (clubes antigos com '' duplicado derrubavam
            # a criação do índice e, com ela, o boot).
        ):
            cursor.execute(statement)
        # Beta 146 (500#328): marcas anti-farm dos eventos antigos
        # (uma vez, via schema_migrations) antes de qualquer rota.
        # Rodada 354/355 (C): moderacao, carteira e pagamentos
        # inertes. Tabelas novas aditivas; message_reports migra
        # para moderation_reports uma vez (protocolo legado) e a
        # rota antiga segue como alias gravando nas duas.
        for _stmt in (
            """CREATE TABLE IF NOT EXISTS moderation_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                protocol TEXT UNIQUE NOT NULL,
                reporter TEXT NOT NULL DEFAULT '',
                reported_user TEXT NOT NULL DEFAULT '',
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL DEFAULT '',
                field TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT 'other',
                detail TEXT NOT NULL DEFAULT '',
                snapshot TEXT NOT NULL DEFAULT '',
                context_snapshot TEXT NOT NULL DEFAULT '',
                priority TEXT NOT NULL DEFAULT 'p2',
                status TEXT NOT NULL DEFAULT 'pending',
                decision TEXT NOT NULL DEFAULT '',
                decision_reason TEXT NOT NULL DEFAULT '',
                decided_by TEXT NOT NULL DEFAULT '',
                decided_at INTEGER NOT NULL DEFAULT 0,
                due_at INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS moderation_sanctions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                kind TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                report_id INTEGER,
                created_by TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'active',
                expires_at INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS moderation_appeals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sanction_id INTEGER,
                report_id INTEGER,
                username TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                decision TEXT NOT NULL DEFAULT '',
                decision_reason TEXT NOT NULL DEFAULT '',
                decided_by TEXT NOT NULL DEFAULT '',
                decided_at INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS wallet_ledger (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                currency TEXT NOT NULL,
                delta INTEGER NOT NULL DEFAULT 0,
                balance_after INTEGER NOT NULL DEFAULT 0,
                kind TEXT NOT NULL DEFAULT '',
                ref_type TEXT NOT NULL DEFAULT '',
                ref_id TEXT NOT NULL DEFAULT '',
                idempotency_key TEXT,
                detail TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS shop_quotes (
                token_hash TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                kind TEXT NOT NULL,
                item_id TEXT NOT NULL,
                currency TEXT NOT NULL,
                price INTEGER NOT NULL DEFAULT 0,
                fee INTEGER NOT NULL DEFAULT 0,
                total INTEGER NOT NULL DEFAULT 0,
                recipient TEXT NOT NULL DEFAULT '',
                nature TEXT NOT NULL DEFAULT 'permanent',
                balance_before INTEGER NOT NULL DEFAULT 0,
                balance_after INTEGER NOT NULL DEFAULT 0,
                expires_at INTEGER NOT NULL DEFAULT 0,
                used_at INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS shop_purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                item_id TEXT NOT NULL,
                currency TEXT NOT NULL,
                price INTEGER NOT NULL DEFAULT 0,
                nature TEXT NOT NULL DEFAULT 'permanent',
                idempotency_key TEXT,
                status TEXT NOT NULL DEFAULT 'completed',
                utility_before TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL DEFAULT 0,
                undo_until INTEGER NOT NULL DEFAULT 0,
                undone_at INTEGER NOT NULL DEFAULT 0)""",
            # Pagamento real DESLIGADO: tabelas inertes p/ o futuro
            # (docs/PAGAMENTOS_FUTURO.md); nenhum caminho grava aqui.
            """CREATE TABLE IF NOT EXISTS payment_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL DEFAULT '',
                pack_id TEXT NOT NULL DEFAULT '',
                amount_cents INTEGER NOT NULL DEFAULT 0,
                currency TEXT NOT NULL DEFAULT 'BRL',
                status TEXT NOT NULL DEFAULT 'inert',
                provider TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL DEFAULT 0,
                updated_at INTEGER NOT NULL DEFAULT 0)""",
            """CREATE TABLE IF NOT EXISTS payment_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                event_type TEXT NOT NULL DEFAULT '',
                payload TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL DEFAULT 0)""",
            "CREATE INDEX IF NOT EXISTS moderation_reports_queue_idx ON moderation_reports (status, priority, due_at)",
            "CREATE INDEX IF NOT EXISTS moderation_reports_reporter_idx ON moderation_reports (CAST(reporter AS TEXT), id)",
            "CREATE INDEX IF NOT EXISTS moderation_sanctions_user_idx ON moderation_sanctions (CAST(username AS TEXT), status, expires_at)",
            "CREATE UNIQUE INDEX IF NOT EXISTS moderation_appeals_sanction_idx ON moderation_appeals (sanction_id) WHERE sanction_id IS NOT NULL",
            "CREATE INDEX IF NOT EXISTS wallet_ledger_user_idx ON wallet_ledger (CAST(username AS TEXT), id)",
            "CREATE UNIQUE INDEX IF NOT EXISTS wallet_ledger_idem_idx ON wallet_ledger (CAST(username AS TEXT), idempotency_key) WHERE idempotency_key IS NOT NULL",
            "CREATE UNIQUE INDEX IF NOT EXISTS shop_purchases_idem_idx ON shop_purchases (CAST(username AS TEXT), idempotency_key) WHERE idempotency_key IS NOT NULL",
            "CREATE INDEX IF NOT EXISTS shop_purchases_user_idx ON shop_purchases (CAST(username AS TEXT), id)",
        ):
            cursor.execute(_stmt)
        # Ocultacao reversivel por canal ('' visivel, hidden, removed).
        for _table in ('messages', 'club_messages', 'game_chat',
                       'club_war_messages', 'gift_requests'):
            cursor.execute(f"PRAGMA table_info({_table})")
            if 'moderation_state' not in {r['name'] for r in cursor.fetchall()}:
                cursor.execute(
                    f"ALTER TABLE {_table} ADD COLUMN moderation_state TEXT NOT NULL DEFAULT ''")
        if not cursor.execute(
                "SELECT 1 FROM schema_migrations WHERE version = ?",
                ("moderation_reports_v1",)).fetchone():
            _now = int(time.time())
            for _old in cursor.execute(
                    "SELECT id, message_id, reporter, reported_user, "
                    "content_snapshot, reason FROM message_reports").fetchall():
                cursor.execute(
                    "INSERT OR IGNORE INTO moderation_reports "
                    "(protocol, reporter, reported_user, target_type, "
                    "target_id, category, detail, snapshot, priority, "
                    "status, due_at, created_at) VALUES "
                    "(?, ?, ?, 'dm', ?, 'other', ?, ?, 'p1', 'pending', ?, ?)",
                    (f"MOD-LEGADO-{_old['id']}", _old['reporter'],
                     _old['reported_user'], str(_old['message_id']),
                     _old['reason'] or '', _old['content_snapshot'] or '',
                     _now + 72 * 3600, _now))
            cursor.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                ("moderation_reports_v1",))
        backfill_club_xp_ledger(cursor)
        # --- Beta 72: cura de clubes legados --------------------------------
        # Antes, o boot REINSERIA o líder em club_members sem olhar nada:
        # líder que reiniciou a conta (reset removia a participação mas não
        # a liderança) voltava ao clube no reinício seguinte. Agora:
        # - membro fantasma (conta já excluída) sai;
        # - líder que não é membro mas o clube tem gente: sucessão
        #   (vice -> colíder -> mais antigo), sem reinserir quem saiu;
        # - líder único sem linha de membro e conta existente: legado
        #   consistente, reinsere (dono antigo pré-cargos);
        # - líder sem conta e sem sucessor: clube órfão é apagado inteiro.
        cursor.execute(
            "DELETE FROM club_members WHERE CAST(username AS TEXT) NOT IN (SELECT CAST(username AS TEXT) FROM users)")  # Beta 117: BLOB nao apaga membro
        # Beta 145 (500#214): só clubes cujo líder não é membro entram
        # no loop de cura — antes todo boot fazia 1-3 consultas por
        # clube, mesmo saudável (N+1). O corpo da cura é o mesmo.
        for club_row in cursor.execute(
                "SELECT id, leader FROM clubs WHERE NOT EXISTS ("
                "SELECT 1 FROM club_members WHERE club_id = clubs.id "
                "AND CAST(username AS TEXT) = CAST(clubs.leader AS TEXT))").fetchall():
            club_id, leader = club_row['id'], club_row['leader']
            successor = cursor.execute(
                "SELECT cm.username AS username FROM club_members cm "
                "JOIN users u ON CAST(u.username AS TEXT) = CAST(cm.username AS TEXT) "
                "WHERE cm.club_id = ? AND CAST(cm.username AS TEXT) <> CAST(? AS TEXT) "
                "ORDER BY CASE CAST(cm.role AS TEXT) WHEN 'vice' THEN 0 WHEN 'coleader' THEN 1 ELSE 2 END, "
                "CASE WHEN cm.joined_at IS NULL THEN 1 ELSE 0 END, "  # Ciclo 10: sucessor igual ao user.py (NULL por ultimo)
                "CAST(cm.joined_at AS TEXT) ASC, CAST(cm.username AS TEXT) ASC LIMIT 1",
                (club_id, leader)).fetchone()
            if successor:
                cursor.execute("UPDATE clubs SET leader = ? WHERE id = ?",
                               (successor['username'], club_id))
                cursor.execute(
                    "UPDATE club_members SET role = 'leader' WHERE club_id = ? AND CAST(username AS TEXT) = CAST(? AS TEXT)",
                    (club_id, successor['username']))
            elif cursor.execute("SELECT 1 FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
                                (leader,)).fetchone():
                cursor.execute(
                    "INSERT OR IGNORE INTO club_members (club_id, username, role) "
                    "VALUES (?, ?, 'leader')", (club_id, leader))
            else:
                _delete_club_completely(cursor, club_id)
        # Dono antigo vira fundador registrado; fundador/destaque de conta
        # que não existe mais (ou destaque que não é membro) é limpo.
        cursor.execute("UPDATE clubs SET founder = leader WHERE founder IS NULL OR founder = ''")
        cursor.execute(
            "UPDATE clubs SET founder = '' WHERE CAST(founder AS TEXT) <> '' "
            "AND CAST(founder AS TEXT) NOT IN (SELECT CAST(username AS TEXT) FROM users)")
        cursor.execute(
            "UPDATE clubs SET featured_member = '' WHERE CAST(featured_member AS TEXT) <> '' AND NOT EXISTS "
            "(SELECT 1 FROM club_members cm WHERE cm.club_id = clubs.id "
            " AND CAST(cm.username AS TEXT) = CAST(clubs.featured_member AS TEXT))")
        # Beta 294: apelido de clube igual ao username ou ao nome
        # atual e copia redundante do nome — limpa para o nome atual
        # da conta ser o que aparece (apelido de verdade, diferente,
        # fica). Sem isto, renomear deixava o nome velho como
        # "apelido" fantasma no clube.
        cursor.execute(
            "UPDATE club_members SET nickname = '' "
            "WHERE COALESCE(CAST(nickname AS TEXT), '') <> '' AND EXISTS ("
            "SELECT 1 FROM users u WHERE CAST(u.username AS TEXT) = CAST(club_members.username AS TEXT) "
            "AND (LOWER(CAST(club_members.nickname AS TEXT)) = LOWER(CAST(u.username AS TEXT)) "
            "OR LOWER(CAST(club_members.nickname AS TEXT)) = LOWER(CAST(u.display_name AS TEXT))))")
        # Cargo 'leader' só de quem é o líder; cargos desconhecidos voltam
        # para membro (dados antigos).
        # Beta 289 (500#202): so grava quem diverge — antes todo boot
        # reescrevia a linha de cada lider de clube, mesmo correta.
        cursor.execute(
            "UPDATE club_members SET role = 'leader' WHERE CAST(username AS TEXT) = CAST("
            "(SELECT leader FROM clubs WHERE clubs.id = club_members.club_id) AS TEXT) "
            "AND COALESCE(CAST(role AS TEXT), '') <> 'leader'")
        cursor.execute(
            "UPDATE club_members SET role = 'member' WHERE CAST(role AS TEXT) = 'leader' AND CAST(username AS TEXT) <> CAST("
            "(SELECT leader FROM clubs WHERE clubs.id = club_members.club_id) AS TEXT)")
        cursor.execute("UPDATE club_members SET role = 'member' WHERE CAST(role AS TEXT) NOT IN ('leader', 'vice', 'coleader', 'member')")  # Beta 117
        # Beta 72: clubes pré-Beta 71 ficaram com invite_code NULL/'' e o
        # convite por código nunca funcionava para eles. Backfill com
        # código único de 10 hex (gerado aqui, sem importar social.py,
        # para não criar ciclo de import).
        for club_row in cursor.execute(
                "SELECT id FROM clubs WHERE invite_code IS NULL OR invite_code = ''").fetchall():
            while True:
                invite_code = secrets.token_hex(5).upper()  # Beta 87 (B1): mesmo padrão dos códigos novos
                if not cursor.execute("SELECT 1 FROM clubs WHERE invite_code = ?",
                                      (invite_code,)).fetchone():
                    break
            cursor.execute("UPDATE clubs SET invite_code = ? WHERE id = ?",
                           (invite_code, club_row['id']))
        # Beta 87 (B1): códigos legados minúsculos do backfill viram
        # maiúsculos (o join compara em UPPER; sem isto o código exibido
        # ao líder nunca entrava). Feito antes do índice único.
        cursor.execute("UPDATE clubs SET invite_code = UPPER(invite_code) WHERE invite_code IS NOT NULL AND invite_code <> UPPER(invite_code)")
        # Beta 160 (500#225): codigo legado ganha carimbo no boot —
        # a carencia de 30 dias comeca na atualizacao (nunca expira
        # de surpresa no dia da entrega); contador legado nasce 0.
        cursor.execute(
            "UPDATE clubs SET invite_code_created_at = CURRENT_TIMESTAMP "
            "WHERE invite_code IS NOT NULL AND invite_code <> '' "
            "AND (invite_code_created_at IS NULL "
            "OR invite_code_created_at = '')")
        cursor.execute(
            "UPDATE clubs SET invite_code_uses = 0 "
            "WHERE invite_code_uses IS NULL")
        duplicate_invite_codes = cursor.execute(
            "SELECT invite_code FROM clubs WHERE invite_code IS NOT NULL AND invite_code <> '' "
            "GROUP BY invite_code HAVING COUNT(*) > 1 LIMIT 1").fetchone()
        if not duplicate_invite_codes:
            cursor.execute("CREATE UNIQUE INDEX IF NOT EXISTS clubs_invite_code_idx ON clubs (invite_code)")
        else:
            logger.warning("Índice único clubs_invite_code_idx NÃO criado: "
                           "há invite_code duplicado legado para resolver na mão.")  # Beta 112 (#218)
        # Beta 72: member_count recalculado no boot (a cura acima e resets
        # antigos podiam deixar a contagem divergente da participação real).
        # Beta 137 (500#387): so grava quem diverge (antes UPDATE em
        # todos os clubes a cada boot, mesmo corretos); CAST casa
        # member_count/club_id em texto/BLOB e NULL conta como divergente.
        cursor.execute(
            "UPDATE clubs SET member_count = "
            "(SELECT COUNT(*) FROM club_members "
            " WHERE CAST(club_members.club_id AS INTEGER) = CAST(clubs.id AS INTEGER)) "
            "WHERE COALESCE(CAST(member_count AS INTEGER), -1) <> "
            "(SELECT COUNT(*) FROM club_members "
            " WHERE CAST(club_members.club_id AS INTEGER) = CAST(clubs.id AS INTEGER))")
        for statement in (
            # Beta 44: índices das consultas de limpeza e de jogos por status.
            # Sem eles, o expurgo horário do chat e as buscas por partida ativa
            # faziam varredura completa da tabela.
            "CREATE INDEX IF NOT EXISTS game_chat_created_idx ON game_chat (created_at)",
            "CREATE INDEX IF NOT EXISTS auth_sessions_expires_idx ON auth_sessions (expires_at)",
            "CREATE INDEX IF NOT EXISTS games_status_type_idx ON games (status, game_type)",
            "CREATE INDEX IF NOT EXISTS games_white_status_idx ON games (white_user, status, updated_at)",
            "CREATE INDEX IF NOT EXISTS games_black_status_idx ON games (black_user, status, updated_at)",
            "CREATE INDEX IF NOT EXISTS messages_pair_idx ON messages (sender, recipient, id)",
            "CREATE INDEX IF NOT EXISTS friend_requests_recipient_idx ON friend_requests (recipient, status)",
            "CREATE INDEX IF NOT EXISTS club_members_username_idx ON club_members (username, club_id)",
            "CREATE INDEX IF NOT EXISTS achievements_username_idx ON achievements (username, earned_at)",
            "CREATE INDEX IF NOT EXISTS club_join_requests_club_idx ON club_join_requests (club_id, status)",
            # Beta 72: ranking clássico filtra por mode e ordena por rating.
            "CREATE INDEX IF NOT EXISTS classic_profiles_mode_rating_idx ON classic_profiles (mode, rating DESC)",
            # Beta 294: indices das rotas quentes sociais.
            "CREATE INDEX IF NOT EXISTS friend_requests_sender_idx ON friend_requests (sender, status)",
            "CREATE INDEX IF NOT EXISTS gift_requests_sender_idx ON gift_requests (sender, status)",
            "CREATE INDEX IF NOT EXISTS classic_profiles_username_idx ON classic_profiles (username, mode)",
            "CREATE INDEX IF NOT EXISTS idx_users_display_lower ON users (LOWER(display_name))",
            # Ciclo 9 (latencia): candidatos por esqueleto/fold sem
            # varrer users. O de fold leva username de 2a chave p/
            # a ordem binaria do canonical sair do indice; os ramos
            # IS NULL do fallback tambem usam estes indices.
            "CREATE INDEX IF NOT EXISTS users_username_skeleton_idx ON users (username_skeleton)",
            "CREATE INDEX IF NOT EXISTS users_display_skeleton_idx ON users (display_skeleton)",
            "CREATE INDEX IF NOT EXISTS users_username_fold_idx ON users (username_fold, username)",
            # Ciclo 11: candidatos de clube por esqueleto (nome/tag)
            # sem varrer clubs dentro do BEGIN IMMEDIATE; os ramos
            # IS NULL do fallback tambem usam estes indices.
            "CREATE INDEX IF NOT EXISTS clubs_name_skeleton_idx ON clubs (name_skeleton)",
            "CREATE INDEX IF NOT EXISTS clubs_tag_skeleton_idx ON clubs (tag_skeleton)",
        ):
            cursor.execute(statement)
        # Beta 135 (500#197-201/208/200, parcial): as consultas reais
        # filtram CAST(col AS TEXT) = ? (gemea BLOB), entao indice na
        # coluna crua nao serve — indice de EXPRESSAO com o mesmo CAST.
        # Cada um sob savepoint: se o tradutor/PG recusar um, os outros
        # e o boot seguem (aviso no log, sem derrubar a transacao).
        for statement in (
            "CREATE INDEX IF NOT EXISTS games_creator_cast_status_idx "
            "ON games (CAST(creator_user AS TEXT), CAST(status AS TEXT), CAST(updated_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS games_white_cast_status_idx "
            "ON games (CAST(white_user AS TEXT), CAST(status AS TEXT), CAST(updated_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS games_black_cast_status_idx "
            "ON games (CAST(black_user AS TEXT), CAST(status AS TEXT), CAST(updated_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS games_bot_seal_cast_status_idx "
            "ON games (CAST(bot_seal AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS game_chat_cast_game_idx "
            "ON game_chat (CAST(game_id AS TEXT), id)",
            # Beta 136 (500#197): anti-oraculo por prefixo FEN fixo.
            "CREATE INDEX IF NOT EXISTS games_status_fen_prefix_idx "
            "ON games (CAST(status AS TEXT), substr(CAST(fen AS TEXT), 1, 32))",
            # Beta 136 (500#196): candidato da fila (status/ritmo/rating).
            "CREATE INDEX IF NOT EXISTS ranked_queue_cast_idx "
            "ON ranked_queue (CAST(status AS TEXT), CAST(time_control AS TEXT), CAST(rating AS INTEGER))",
            "CREATE INDEX IF NOT EXISTS ranked_queue_cast_user_idx "
            "ON ranked_queue (CAST(username AS TEXT))",
            "CREATE INDEX IF NOT EXISTS user_presence_cast_user_idx "
            "ON user_presence (CAST(username AS TEXT))",
            # Beta 140 (500#123/#125/#132): rendimento decrescente conta
            # os premios do dia por jogador; a PK (game_id, username)
            # nao serve para buscar por username.
            "CREATE INDEX IF NOT EXISTS game_coin_awards_cast_user_created_idx "
            "ON game_coin_awards (CAST(username AS TEXT), CAST(created_at AS TEXT))",
            # Beta 331 (latencia): indices de expressao para consultas quentes de ranking, notificacoes e sessoes.
            "CREATE INDEX IF NOT EXISTS users_username_cast_idx "
            "ON users (CAST(username AS TEXT))",
            # Ciclo 7 (ranking §3): indice cobrindo da varredura do
            # rating efetivo (username/id/rating) — nao atravessa a
            # foto (avatar pesado: fundido 11,2 -> 8,6 ms). id e a
            # 2a chave, entao busca por CAST(username) devolve o
            # menor id primeiro, igual ao indice cast acima: NAO
            # muda a escolha de gemea (provado na fixture suja).
            # O indice cast antigo fica (subconjunto; dropar e
            # decisao separada, sem precedente de DROP no boot).
            "CREATE INDEX IF NOT EXISTS "
            "users_username_id_rating_cast_idx "
            "ON users (CAST(username AS TEXT), id, rating)",
            "CREATE INDEX IF NOT EXISTS online_profiles_user_mode_cast_idx "
            "ON online_profiles (CAST(username AS TEXT), CAST(mode AS TEXT))",
            "CREATE INDEX IF NOT EXISTS achievements_user_earned_cast_idx "
            "ON achievements (CAST(username AS TEXT), CAST(earned_at AS TEXT))",
            # Beta 349: badge de titulo nao visto conta por conta.
            "CREATE INDEX IF NOT EXISTS achievements_user_seen_cast_idx "
            "ON achievements (CAST(username AS TEXT), seen_at)",
            "CREATE INDEX IF NOT EXISTS friend_requests_recip_status_cast_idx "
            "ON friend_requests (CAST(recipient AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS friend_requests_sender_status_cast_idx "
            "ON friend_requests (CAST(sender AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS rematch_requests_opp_status_cast_idx "
            "ON rematch_requests (CAST(opponent AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS rematch_requests_req_status_cast_idx "
            "ON rematch_requests (CAST(requester AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS gift_requests_recip_status_cast_idx "
            "ON gift_requests (CAST(recipient AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS direct_challenges_recip_status_cast_idx "
            "ON direct_challenges (CAST(recipient AS TEXT), CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS club_challenges_creator_status_cast_idx "
            "ON club_challenges (CAST(creator AS TEXT), CAST(status AS TEXT))",
            # Ciclo 16 (latencia): notificacoes/detalhe/expiracao de
            # desafios filtram CAST(status AS TEXT)='open' + janela
            # de CAST(created_at AS TEXT) (+ club_id) e varriam o
            # historico inteiro (linhas nunca apagadas; 100 mil
            # desafios: SCAN 6,8-10,8 ms no SQLite, indice fraco no
            # PG). Prefixo status/data serve os tres caminhos; o
            # status sozinho ja ajuda a expiracao com created_at
            # nulo/lixo. Nao e indice de games/club_war (decisao do
            # Gabriel intacta); sob o mesmo savepoint — recusa do
            # tradutor/PG nao derruba o boot. Ressalva de sempre:
            # CREATE INDEX trava escrita na construcao em base
            # grande (PG sem CONCURRENTLY no tradutor).
            "CREATE INDEX IF NOT EXISTS "
            "club_challenges_status_created_club_cast_idx "
            "ON club_challenges (CAST(status AS TEXT), "
            "CAST(created_at AS TEXT), club_id, id)",
            # Ciclo 16 (latencia): convidar expira pendentes velhos
            # do clube, checa duplicado e conta pendentes contra o
            # teto — os tres por club_id + CAST(status AS TEXT)
            # varriam club_invites (20 mil convites: SCAN no SQLite,
            # seq scan na contagem no PG). Um indice so, mesmo
            # padrao CAST/savepoint acima; o indice do convidado
            # (lista recebida) segue como esta.
            "CREATE INDEX IF NOT EXISTS "
            "club_invites_club_status_invitee_created_cast_idx "
            "ON club_invites (club_id, CAST(status AS TEXT), "
            "CAST(invitee AS TEXT), CAST(created_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS classic_profiles_user_mode_cast_idx "
            "ON classic_profiles (CAST(username AS TEXT), CAST(mode AS TEXT))",
            # Ciclo 6 (Bermuda): indice cobrindo do agrupamento magro
            # do poll (username/mode/rating) — o agrupamento nao le
            # mais a linha do perfil por conta. Nome novo (IF NOT
            # EXISTS nao atualiza indice existente); sob o mesmo
            # savepoint: se o tradutor/PG recusar, o boot segue e a
            # consulta continua correta, so mais lenta.
            "CREATE INDEX IF NOT EXISTS "
            "classic_profiles_user_mode_rating_cast_idx "
            "ON classic_profiles (CAST(username AS TEXT), "
            "CAST(mode AS TEXT), CAST(rating AS INTEGER))",
            "CREATE INDEX IF NOT EXISTS classic_bots_user_mode_cast_idx "
            "ON classic_bots (CAST(username AS TEXT), CAST(mode AS TEXT))",
            "CREATE INDEX IF NOT EXISTS auth_sessions_user_family_cast_idx "
            "ON auth_sessions (CAST(username AS TEXT), CAST(family_id AS TEXT))",
            "CREATE INDEX IF NOT EXISTS study_solved_user_theme_cast_idx "
            "ON study_solved (CAST(username AS TEXT), CAST(theme AS TEXT))",
            # Beta 342 (frente C, paginacao/desempenho da API interna):
            # expirar presentes e contar pendentes filtravam
            # status+expires_at sem indice (SCAN nos 200 mil do
            # historico a cada abertura do painel); auditoria do
            # support filtrava operador e ordenava por id com sort
            # extra; overview contava jogos/relatos/fila com CAST sem
            # indice; players ordena por saldo/rating com CAST BIGINT.
            "CREATE INDEX IF NOT EXISTS player_gifts_status_expires_cast_idx "
            "ON player_gifts (CAST(status AS TEXT), CAST(expires_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS admin_audit_operator_id_cast_idx "
            "ON admin_audit_log (CAST(operator_name AS TEXT), id DESC)",
            "CREATE INDEX IF NOT EXISTS games_created_cast_idx "
            "ON games (CAST(created_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS games_status_cast_idx "
            "ON games (CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS bug_reports_status_cast_idx "
            "ON bug_reports (CAST(status AS TEXT))",
            "CREATE INDEX IF NOT EXISTS ranked_queue_heartbeat_cast_idx "
            "ON ranked_queue (CAST(COALESCE(heartbeat_at, queued_at) AS TEXT))",
            "CREATE INDEX IF NOT EXISTS users_coins_bigint_idx "
            "ON users (CAST(coins AS BIGINT) DESC, id)",
            "CREATE INDEX IF NOT EXISTS users_rating_bigint_idx "
            "ON users (CAST(rating AS BIGINT) DESC, id)",
            # Ciclo 15: diploma club_voice conta por
            # CAST(sender AS TEXT) (gemea BLOB) — sem indice de
            # expressao, quem nunca falou no clube varria
            # club_messages inteira a cada poll do badge, mesmo
            # com o teto de 20 da contagem. Sob o mesmo savepoint.
            "CREATE INDEX IF NOT EXISTS club_messages_sender_cast_idx "
            "ON club_messages (CAST(sender AS TEXT))",
            # Ciclo 12 (payload/latencia): par cobrindo do perfil
            # (historico UNION duas fases + estatisticas UNION em
            # blueprints/social.py) e das stats de membro do clube
            # (_club_member_stats: winner/game_type/updated_at no
            # fim, index-only). Ordem (jogador, created, id) e a da
            # pagina do historico; status/winner/outro lado cobrem
            # estatisticas sem ler a linha (history pesado fora).
            # Custo: status/winner mudam no fim da partida e
            # updated_at a cada lance (pode impedir HOT update no
            # PG) — aceito no escopo do ciclo; indice de recentes
            # do clube (updated_at primeiro) NAO entra: numero de
            # indices novos e decisao do Gabriel. CREATE INDEX no
            # boot trava escrita na construcao em base grande
            # (ressalva do item 11 do ciclo 11, CONCURRENTLY fora
            # do tradutor).
            "CREATE INDEX IF NOT EXISTS games_profile_white_cast_idx "
            "ON games (CAST(white_user AS TEXT), "
            "CAST(created_at AS TEXT) DESC, CAST(id AS TEXT) DESC, "
            "CAST(status AS TEXT), CAST(winner AS TEXT), "
            "CAST(black_user AS TEXT), CAST(game_type AS TEXT), "
            "CAST(updated_at AS TEXT))",
            "CREATE INDEX IF NOT EXISTS games_profile_black_cast_idx "
            "ON games (CAST(black_user AS TEXT), "
            "CAST(created_at AS TEXT) DESC, CAST(id AS TEXT) DESC, "
            "CAST(status AS TEXT), CAST(winner AS TEXT), "
            "CAST(white_user AS TEXT), CAST(game_type AS TEXT), "
            "CAST(updated_at AS TEXT))",
        ):
            cursor.execute("SAVEPOINT beta135_index")
            try:
                cursor.execute(statement)
            except Exception:
                cursor.execute("ROLLBACK TO SAVEPOINT beta135_index")
                logger.warning("Indice de expressao pulado no boot: %s", statement)
            cursor.execute("RELEASE SAVEPOINT beta135_index")
        # Torneio contra bots (modo competicao): tabelas do torneio,
        # participantes com snapshot, confrontos (bot x bot simulado
        # oculto ate a revelacao) e livro de premio do dia. DDL numa
        # fonte so em core/bot_tournament.py; idempotente nos dois
        # bancos pelo tradutor (AUTOINCREMENT/indice parcial).
        from core.bot_tournament import TOURNAMENT_DDL
        for _tournament_statement in TOURNAMENT_DDL:
            cursor.execute(_tournament_statement)
        # Beta 352: ida/volta no torneio contra bots (colunas novas
        # em base antiga; torneio em andamento segue jogo unico).
        cursor.execute("PRAGMA table_info(bot_tournaments)")
        if 'legs' not in {row['name'] for row in cursor.fetchall()}:
            cursor.execute(
                "ALTER TABLE bot_tournaments ADD COLUMN legs "
                "INTEGER NOT NULL DEFAULT 1")
        cursor.execute("PRAGMA table_info(bot_tournament_fixtures)")
        if 'leg_no' not in {row['name'] for row in cursor.fetchall()}:
            cursor.execute(
                "ALTER TABLE bot_tournament_fixtures ADD COLUMN "
                "leg_no INTEGER NOT NULL DEFAULT 1")
        # Beta 352: torneio online entre pessoas (sala, convite por
        # link com hash, confrontos com prazo/WO). DDL numa fonte so.
        from core.online_tournament import ONLINE_DDL
        for _online_statement in ONLINE_DDL:
            cursor.execute(_online_statement)
        # Beta 296: saneamentos opcionais com savepoint (ver
        # _optional_boot_step) — falha aqui nao derruba o worker.
        _optional_boot_step(cursor, 'revoke_unearned_seals',
                            lambda: revoke_unearned_seals(conn))
        # Beta 294: retroativo Bermuda (uma vez, marcador proprio).
        def _retro_bermuda():
            if not cursor.execute("SELECT 1 FROM schema_migrations WHERE version = ?",
                                  ("beta294_retro_bermuda_v1",)).fetchone():
                from core.rating import retroactive_bermuda_settlement
                from core.constants import CLASSIC_MODES
                _n = retroactive_bermuda_settlement(cursor, CLASSIC_MODES)
                cursor.execute("INSERT INTO schema_migrations (version) VALUES (?)",
                               ("beta294_retro_bermuda_v1",))
                logger.info("Retroativo Bermuda Beta 294: %d partidas ingressadas.", _n)
        _optional_boot_step(cursor, 'retroativo Bermuda', _retro_bermuda)
        # Beta 349: backfill de titulos (uma vez, marcador proprio,
        # depois do revoke). Quem ja tinha 3 limpas e ficou em 2/3
        # pelo teto de 2/dia (ou venceu pelo Bermuda sem bot_seal)
        # recebe o selo agora, nao visto (badge acende). Falha no
        # meio desfaz no savepoint e o marcador nao grava: tenta no
        # proximo boot, sem derrubar o worker. Log so da quantidade.
        def _seal_backfill():
            if cursor.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?",
                    ("beta350_seal_backfill_v1",)).fetchone():
                return
            if getattr(cursor, 'failed', False):
                return
            from core.seals import backfill_earned_seals
            _granted = backfill_earned_seals(conn)
            cursor.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                ("beta350_seal_backfill_v1",))
            if getattr(cursor, 'failed', False):
                raise RuntimeError('marcador do backfill de selos falhou')
            logger.info("Backfill de titulos Beta 349: %d selos reparados.",
                        _granted)
        _optional_boot_step(cursor, 'backfill de titulos', _seal_backfill)
        # Rodada 350: reembolso musica/playlist + presentes pendentes
        # + backfill do slot de nome (uma vez, marcador proprio; ver
        # _migrate_removed_music_and_name_effect). Falha desfaz no
        # savepoint e tenta no proximo boot, sem derrubar o worker.
        def _music_removal():
            _counts = _migrate_removed_music_and_name_effect(cursor)
            if any(_counts.values()):
                logger.info(
                    "Remocao musica/playlist: %s", _counts)
        _optional_boot_step(cursor, 'remocao musica/playlist',
                            _music_removal)
        # Rodada 350 (frente extra): cla unico, transicao registrada
        # (legado em varios clubes mantem os clubes; ver funcao).
        def _club_single():
            _counts = _migrate_club_single_transition(cursor)
            if _counts:
                logger.info("Cla unico transicao: %s", _counts)
        _optional_boot_step(cursor, 'cla unico transicao', _club_single)
        # Ciclo 9 (latencia): backfill username_skeleton/
        # display_skeleton/username_fold em lotes com orcamento por
        # boot (ver constantes no topo). Escritores novos ja gravam
        # as colunas, entao NULL so diminui; o marcador
        # name_skeletons_v1 so entra com 0 NULLs e mesmo com ele o
        # boot confere EXISTS(... IS NULL) pelo indice — linha NULL
        # nova (ex.: escritor externo) volta a ser preenchida.
        # Valor sempre sobre as_text: BLOB decodifica igual a
        # varredura antiga. Falha de schema divergente nao grava
        # marcador nem derruba o boot (savepoint do _BootCursor).
        def _backfill_name_skeletons():
            from core.sanitize import as_text as _as_text
            from core.security import confusable_skeleton, username_fold
            _deadline = time.monotonic() + NAME_SKELETON_BACKFILL_BUDGET_SECONDS
            while True:
                _rows = cursor.execute(
                    "SELECT id, username, display_name FROM users "
                    "WHERE username_skeleton IS NULL "
                    "OR display_skeleton IS NULL "
                    "OR username_fold IS NULL ORDER BY id LIMIT ?",
                    (NAME_SKELETON_BACKFILL_BATCH,)).fetchall()
                if cursor.failed:
                    return
                if not _rows:
                    if not cursor.execute(
                            "SELECT 1 FROM schema_migrations WHERE version = ?",
                            ("name_skeletons_v1",)).fetchone():
                        cursor.execute(
                            "INSERT INTO schema_migrations (version) VALUES (?)",
                            ("name_skeletons_v1",))
                    return
                # Ciclo 10 (adversarial P2): COALESCE por coluna —
                # troca de nome concorrente (outro processo servindo
                # durante o boot) grava display_skeleton novo entre
                # a leitura do lote e este UPDATE; sem a guarda o
                # backfill sobrescrevia com o esqueleto do nome
                # antigo e a linha sumia da leitura indexada
                # (homoglifo do display novo cadastrava). Coluna ja
                # preenchida fica; NULL recebe o valor calculado.
                cursor.executemany(
                    "UPDATE users SET "
                    "username_skeleton = COALESCE(username_skeleton, ?), "
                    "display_skeleton = COALESCE(display_skeleton, ?), "
                    "username_fold = COALESCE(username_fold, ?) "
                    "WHERE id = ?",
                    [(confusable_skeleton(_as_text(r['username'])),
                      confusable_skeleton(_as_text(r['display_name'])),
                      username_fold(_as_text(r['username'])),
                      r['id']) for r in _rows])
                if cursor.failed or time.monotonic() >= _deadline:
                    return
        _optional_boot_step(cursor, 'backfill esqueletos de nome',
                            _backfill_name_skeletons)
        # Ciclo 11 (latencia clube): backfill name_skeleton/
        # tag_skeleton no mesmo molde do ciclo 9 — lotes com
        # orcamento por boot, marcador club_skeletons_v1 so com
        # 0 NULLs, EXISTS conferido mesmo com marcador (linha NULL
        # nova de escritor externo volta a ser preenchida) e
        # COALESCE por coluna (troca de tag concorrente durante o
        # boot nao e sobrescrita com o valor velho). Valor sobre
        # as_text: nome/tag em BLOB decodifica igual a varredura
        # antiga. Nenhuma cura de boot mexe em name/tag.
        def _backfill_club_skeletons():
            from core.sanitize import as_text as _as_text
            from core.security import confusable_skeleton
            _deadline = (time.monotonic()
                         + CLUB_SKELETON_BACKFILL_BUDGET_SECONDS)
            while True:
                _rows = cursor.execute(
                    "SELECT id, name, tag FROM clubs "
                    "WHERE name_skeleton IS NULL "
                    "OR tag_skeleton IS NULL ORDER BY id LIMIT ?",
                    (CLUB_SKELETON_BACKFILL_BATCH,)).fetchall()
                if cursor.failed:
                    return
                if not _rows:
                    if not cursor.execute(
                            "SELECT 1 FROM schema_migrations "
                            "WHERE version = ?",
                            ("club_skeletons_v1",)).fetchone():
                        cursor.execute(
                            "INSERT INTO schema_migrations (version) "
                            "VALUES (?)", ("club_skeletons_v1",))
                    return
                cursor.executemany(
                    "UPDATE clubs SET "
                    "name_skeleton = COALESCE(name_skeleton, ?), "
                    "tag_skeleton = COALESCE(tag_skeleton, ?) "
                    "WHERE id = ?",
                    [(confusable_skeleton(_as_text(r['name'])),
                      confusable_skeleton(_as_text(r['tag'])),
                      r['id']) for r in _rows])
                if cursor.failed or time.monotonic() >= _deadline:
                    return
        _optional_boot_step(cursor, 'backfill esqueletos de clube',
                            _backfill_club_skeletons)


HEARTBEAT_KEY = 'last_heartbeat'
# Abaixo disso consideramos que foi só uma reinicialização rápida e não congelamos os relógios.
MIN_DOWNTIME_TO_FREEZE_SECONDS = 20.0


def record_heartbeat() -> None:
    """Marca "o servidor estava vivo agora". Chamado periodicamente e no desligamento."""
    # Beta 289 (500#203/#388): a conexao do heartbeat nao conta como
    # atividade (senao ele nunca ficaria ocioso).
    _heartbeat_suppress.active = True
    try:
        _record_heartbeat_inner()
    finally:
        _heartbeat_suppress.active = False


def _record_heartbeat_inner() -> None:
    with get_db() as conn:
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (HEARTBEAT_KEY, repr(time.time())))


def freeze_clocks_after_downtime() -> float:
    """Ao iniciar, devolve às partidas ativas o tempo em que o servidor ficou desligado.

    Os relógios contam desde `last_move_time`; empurrar esse instante para frente pelo tempo de
    inatividade faz a partida voltar exatamente ao estado em que o último jogador a deixou.
    Retorna os segundos de inatividade aplicados (0 se não houve).
    """
    with get_db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT value FROM server_state WHERE key = ?", (HEARTBEAT_KEY,)).fetchone()
        if not row:
            return 0.0
        applied = conn.execute("SELECT value FROM server_state WHERE key = ?", ('downtime_applied_for',)).fetchone()
        if applied and applied['value'] == row['value']:
            return 0.0
        try:
            heartbeat = float(row['value'])
        except (TypeError, ValueError, OverflowError):  # Beta 84: inteiro gigante não impede o boot
            return 0.0
        # Beta 84: heartbeat '1e999' vira inf sem exceção — downtime infinito
        # corromperia o last_move_time de TODAS as partidas ativas no boot.
        # Fora da faixa plausível (passado distante/futuro), não congela nada.
        if not math.isfinite(heartbeat):
            return 0.0
        downtime = time.time() - heartbeat
        if downtime < MIN_DOWNTIME_TO_FREEZE_SECONDS or downtime > 30 * 24 * 3600:
            return 0.0
        # Beta 89: last_move_time em texto corrompido ('abc') somava como 0
        # no SQLite e virava ~downtime (1970) — o poll seguinte liquidava
        # timeout espúrio. Só congela instante plausível (epoch 1973–2100);
        # texto numérico de epoch passa pelo CAST normalmente.
        conn.execute(
            "UPDATE games SET last_move_time = last_move_time + ? WHERE status = 'active' "
            "AND CAST(last_move_time AS REAL) BETWEEN 100000000 AND 4102444800",
            (downtime,))
        # Beta 135 (500#175): desafio 'waiting' e revanche 'pending'
        # tambem nao expiram pelo tempo desligado — created_at empurra
        # o mesmo downtime. Fila ranqueada NAO empurra (heartbeat dela
        # e presenca, nao prazo de espera legitimo). O modificador vai
        # literal (int) porque o tradutor PG so traduz datetime(col,
        # '+N seconds') nessa forma; data ilegivel fica intacta
        # (julianday(...) IS NULL fora do UPDATE; o tradutor PG
        # converte julianday com cast seguro, sem explodir no lixo).
        _downtime_seconds = int(downtime)
        if _downtime_seconds > 0:
            conn.execute(
                "UPDATE games SET created_at = "
                f"datetime(created_at, '+{_downtime_seconds} seconds') "
                "WHERE CAST(status AS TEXT) = 'waiting' "
                "AND julianday(created_at) IS NOT NULL "
                "AND CAST(created_at AS TEXT) <= datetime('now', '+1 day')")
            conn.execute(
                "UPDATE rematch_requests SET created_at = "
                f"datetime(created_at, '+{_downtime_seconds} seconds') "
                "WHERE CAST(status AS TEXT) = 'pending' "
                "AND julianday(created_at) IS NOT NULL "
                "AND CAST(created_at AS TEXT) <= datetime('now', '+1 day')")
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            ('downtime_applied_for', row['value']))
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (HEARTBEAT_KEY, repr(time.time())))
        return downtime


def _run_sqlite_integrity_check() -> bool:
    """Beta 138 (500#383): quick_check periodico do SQLite.

    Roda na thread do heartbeat (nunca numa requisicao); com WAL o
    leitor nao bloqueia jogador. Resultado != 'ok' vai ao log com o
    primeiro erro — corrupcao silenciosa vira alerta visivel em vez
    de descoberta so no backup. No PostgreSQL nao ha o que checar
    aqui (o provedor cuida da integridade fisica)."""
    if USING_POSTGRES:
        return True
    conn = get_db_connection()
    try:
        rows = conn.execute("PRAGMA quick_check(5)").fetchall()
        results = [str(row[0]) for row in rows]
    finally:
        conn.close()
    if results == ['ok']:
        return True
    logger.error("SQLite quick_check falhou: %s", '; '.join(results)[:500])
    return False


def _heartbeat_still_needed() -> bool:
    """Beta 289 (500#203/#388): ha algo que o congelamento protege?

    Partida ativa/aguardando ou revanche pendente: sim. Sem nada, o
    carimbo nao protege relogio nenhum e o heartbeat pode dormir.
    A consulta roda com suppress (nao conta como atividade)."""
    _heartbeat_suppress.active = True
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT 1 FROM games WHERE CAST(status AS TEXT) "
                "IN ('active', 'waiting') LIMIT 1").fetchone()
            if row:
                return True
            row = conn.execute(
                "SELECT 1 FROM rematch_requests "
                "WHERE CAST(status AS TEXT) = 'pending' LIMIT 1").fetchone()
            return bool(row)
    finally:
        _heartbeat_suppress.active = False


def _heartbeat_tick(interval_seconds, beat) -> bool:
    """Beta 289 (500#203/#388): um ciclo do heartbeat.

    Devolve True se tocou o banco (gravou ou conferiu necessidade).
    Com atividade recente, grava como sempre. Sem atividade ha mais
    de um intervalo, confere uma vez se ha o que congelar: havendo,
    segue gravando (partida abandonada com relogio andando continua
    protegida); nao havendo, entra em ocioso e os proximos ciclos
    nao tocam o banco ate a proxima atividade real. Erro na
    conferencia conta como "precisa" (fail-safe: grava)."""
    global _heartbeat_idle
    with _heartbeat_activity_lock:
        if _heartbeat_idle:
            return False
        _idle_for = time.monotonic() - _last_db_activity_monotonic
    if _idle_for > interval_seconds:
        try:
            _needed = _heartbeat_still_needed()
        except Exception:
            logger.exception("Falha ao conferir necessidade do heartbeat.")
            _needed = True
        if not _needed:
            with _heartbeat_activity_lock:
                # Atividade pode ter chegado durante a conferencia:
                # so dorme se continua sem uso real.
                if time.monotonic() - _last_db_activity_monotonic > interval_seconds:
                    _heartbeat_idle = True
                    return True
            beat()
            return True
    beat()
    return True


def start_heartbeat_thread(interval_seconds: float | None = None) -> None:
    """Thread leve que grava o heartbeat; também grava um último ao encerrar o processo."""

    logger = logging.getLogger("capybara_db")
    # Beta 136 (300#57): singleton — 2a chamada nao cria outra
    # thread nem outro atexit gravando o mesmo heartbeat.
    global _heartbeat_started
    with _heartbeat_lock:
        if _heartbeat_started:
            return
        _heartbeat_started = True

    def safe_beat():
        try:
            record_heartbeat()
        except Exception:
            logger.exception("Falha ao gravar o heartbeat do servidor.")

    # Beta 138 (500#388, parcial): no PostgreSQL o heartbeat grava
    # a cada 60 s (antes 15 s): 4x menos escrita/cota no provedor.
    # O preco e a precisao do congelamento pos-queda (ate 60 s de
    # incerteza em vez de 15 s). Beta 289 (500#388 fechado): ocioso
    # sem partida/desafio/revanche nao toca o banco (scale-to-zero
    # possivel), sem mudar a semantica do congelamento — ver
    # _heartbeat_tick. SQLite local segue 15 s quando ativo.
    if interval_seconds is None:
        interval_seconds = 60.0 if USING_POSTGRES else 15.0
    interval_seconds = max(5.0, float(interval_seconds))

    def loop():
        # Beta 138 (500#383): quick_check 1x a cada 6 h de processo
        # (a primeira so depois de 1 h, p/ nao pesar no boot).
        next_integrity = time.time() + 3600
        while True:
            time.sleep(interval_seconds)
            # Beta 289 (500#203/#388): ocioso nao toca o banco (nem
            # p/ quick_check); atividade nova acorda via
            # _note_db_activity, que ja grava o carimbo fresco.
            if not _heartbeat_tick(interval_seconds, safe_beat):
                continue
            if time.time() >= next_integrity:
                next_integrity = time.time() + 6 * 3600
                try:
                    _run_sqlite_integrity_check()
                except Exception:
                    logger.exception("Falha no quick_check periodico.")

    safe_beat()
    threading.Thread(target=loop, name="capybara-heartbeat", daemon=True).start()
    atexit.register(safe_beat)


def resolve_user_ban_status(conn, user_row):
    """Verifica se o banimento está ativo; desbane automaticamente se expirou."""
    if not user_row:
        return False, '', ''
    keys = user_row.keys() if hasattr(user_row, 'keys') else ()
    raw_banned = user_row['is_banned'] if 'is_banned' in keys else 0
    if str(raw_banned).strip() != '1':
        return False, '', ''
    raw_uname = user_row['username'] if 'username' in keys else ''
    uname = raw_uname.decode('utf-8', 'replace') if isinstance(raw_uname, bytes) else str(raw_uname or '')
    raw_reason = user_row['ban_reason'] if 'ban_reason' in keys else ''
    reason = (raw_reason.decode('utf-8', 'replace') if isinstance(raw_reason, bytes) else str(raw_reason or '')).strip()
    raw_exp = user_row['ban_expires_at'] if 'ban_expires_at' in keys else ''
    expires_at = (raw_exp.decode('utf-8', 'replace') if isinstance(raw_exp, bytes) else str(raw_exp or '')).strip()
    if expires_at:
        try:
            exp_dt = datetime.datetime.fromisoformat(expires_at.replace('Z', '+00:00'))
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=datetime.timezone.utc)
            if datetime.datetime.now(datetime.timezone.utc) >= exp_dt:
                if uname:
                    conn.execute(
                        "UPDATE users SET is_banned = 0, ban_reason = '', ban_expires_at = '' WHERE CAST(username AS TEXT) = ?",
                        (uname,),
                    )
                    conn.execute(
                        "UPDATE player_bans SET is_active = 0, unbanned_by = 'sistema:expirado', unbanned_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND is_active = 1",
                        (uname,),
                    )
                return False, '', ''
        except Exception:
            pass
    return True, reason, expires_at
