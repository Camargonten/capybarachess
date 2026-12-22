"""Ciclo 16 back: latencia provada + P3 adversarial (back).

1. /game/<id>/state reconstruia o tabuleiro 3x por poll (auto-
   abort + terminal + relogio/claimable) e 1x a toa em partida
   encerrada. Agora: auto-abort so constroi com candidato real e
   o tabuleiro terminal de origem ESTRITA e reusado no relogio/
   claimable se FEN+UCIs nao mudaram (resgate/releitura invalida;
   fallback divergente segue o caminho atual, draw_claimable
   identico em tripla/50 lances/mate/afogamento/divergente).
2. Indices club_challenges (status, created_at, club_id, id) e
   club_invites (club_id, status, invitee, created_at) em
   expressao CAST, mesmo loop/savepoint do ciclo 15.
3. Immutable 7 dias so em 200 de estatico versionado ate o ciclo
   atual: erro/redirect/206/304 e sufixo futuro/forjado (c17+,
   c999, c0) ficam no cache curto.
4. Invisivel mongol U+180B-180F nao clona display (nome e
   mensagem, mesma lista unica dos invisiveis nao-Cf).
5. Reservado no plural (Moderadores/Suportes/Oficiais/Equipe
   Capybaras etc.) barrado em cadastro/display/clube/tag/
   apelido, sem quebrar nome livre nem conta antiga (reenvio do
   nome atual segue isento onde a rota ja isentava).
6. Chat da guerra esconde mensagem de quem o viewer bloqueou,
   igual ao chat do clube (detalhe slim/legado e patch de acao);
   terceiro membro segue vendo.
7. Diploma/badge: study_solved lido 1x via CTE materializada de
   distintos (antes 3x na mesma consulta), metricas/payload
   identicos aos da consulta antiga em fixture suja.

SQLite descartavel:
    DATABASE_PATH=/tmp/ciclo16back.db python3 tests/test_ciclo16_back.py
Bateria Postgres: mesmas expectativas semanticas; checks de
EXPLAIN/trace/BLOB so SQLite (contagem PG declarada no relatorio).
Compra real desligada, sem producao/segredos.
"""
import datetime
import json
import os
import random
import sys
import time
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/ciclo16back.db')
    if os.environ['DATABASE_PATH'].startswith('/tmp/'):
        for _suffix in ('', '-wal', '-shm'):
            try:
                os.unlink(os.environ['DATABASE_PATH'] + _suffix)
            except OSError:
                pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []
_checks = [0]


def check(cond, label):
    _checks[0] += 1
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import chess  # noqa: E402
import xadrez  # noqa: E402
import blueprints.game as game_bp  # noqa: E402
from core.config import APP_VERSION, USING_POSTGRES  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.diplomas import DIPLOMAS, diploma_metrics, diplomas_payload  # noqa: E402
from core.packs import PAYMENTS_ENABLED  # noqa: E402
from core.security import (  # noqa: E402
    is_reserved_name, limiter, message_has_unsafe_chars,
    name_has_unsafe_chars)

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'senha!ciclo16'
B = lambda text: text.encode('utf-8')  # noqa: E731

check(PAYMENTS_ENABLED is False, 'compra real desligada')
check(APP_VERSION == '0.9.0-beta.349',
      f'versao Beta 349 ({APP_VERSION})')


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name, expect=200):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PW})
    check(r.status_code == expect,
          f'cadastro {name} -> {expect} (veio {r.status_code})')
    return c


def sql(statement, params=()):
    with get_db() as conn:
        cur = conn.execute(statement, params)
        rows = cur.fetchall() if cur.description else []
        conn.commit()
        return rows


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


def val(row, key):
    return row[key] if row is not None else None


def get(c, url, **kw):
    limiter._requests.clear()
    return c.get(url, **kw)


def post(c, url, payload=None):
    limiter._requests.clear()
    return c.post(url, json=payload or {})


ana = register('ana16')
bia = register('bia16')
caio = register('caio16')
duda = register('duda16')
for _name in ('ana16', 'bia16', 'caio16', 'duda16'):
    sql("UPDATE users SET coins = 100000, google_sub = ? "
        "WHERE username = ?", (f'g-{_name}', _name))

NOW = time.time()
UTC_NOW = datetime.datetime.now(datetime.timezone.utc).replace(
    tzinfo=None)


def utc_text(**delta):
    return (UTC_NOW + datetime.timedelta(**delta)).strftime(
        '%Y-%m-%d %H:%M:%S')


# --- 1. /state: 1 reconstrucao, payload identico -------------------
def history_of(ucis):
    board = chess.Board()
    hist = []
    for i, uci in enumerate(ucis):
        move = chess.Move.from_uci(uci)
        hist.append({'uci': uci, 'san': board.san(move),
                     'turn': 'w' if i % 2 == 0 else 'b'})
        board.push(move)
    return board, hist


def random_ucis(seed, plies, quiet=False):
    """Playout deterministico sem fim de jogo (fixture longa)."""
    rng = random.Random(seed)
    board = chess.Board()
    ucis = []
    for _ in range(plies):
        moves = list(board.legal_moves)
        if quiet:  # sem peao/captura: halfmove sobe ate 50 lances
            moves = [m for m in moves
                     if board.piece_at(m.from_square).piece_type
                     != chess.PAWN and not board.is_capture(m)]
        rng.shuffle(moves)
        for move in moves:
            board.push(move)
            over = board.is_game_over(claim_draw=False)
            board.pop()
            if not over:
                break
        ucis.append(move.uci())
        board.push(move)
    return ucis


def insert_game(gid, fen, hist, status='active', time_initial=300,
                white='ana16', black='bia16', game_type='pvp',
                last_move_time=None, winner=None, white_time=300,
                black_time=300, turn=None, bot_rating=0):
    if turn is None:
        turn = fen.split()[1] if len(fen.split()) > 1 else 'w'
    sql("INSERT INTO games (id, creator_user, white_user, black_user, "
        "game_type, status, fen, history, turn, time_initial, "
        "time_increment, white_time, black_time, last_move_time, "
        "rated, winner, bot_rating) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, 0, ?, ?)",
        (gid, white, white, black, game_type, status, fen,
         json.dumps(hist), turn, time_initial, white_time, black_time,
         NOW if last_move_time is None else last_move_time, winner,
         bot_rating))


_counts = {'safe': 0, 'origin': 0, 'from': 0}
_orig_safe = game_bp._safe_board
_orig_origin = game_bp._safe_board_origin
_orig_from = game_bp.board_from_game_state


def _safe_spy(fen, history):
    _counts['safe'] += 1
    return _orig_safe(fen, history)


def _origin_spy(fen, history):
    _counts['origin'] += 1
    return _orig_origin(fen, history)


def _from_spy(fen, history):
    _counts['from'] += 1
    return _orig_from(fen, history)


def poll(c, gid):
    _counts.update(safe=0, origin=0, **{'from': 0})
    game_bp._safe_board = _safe_spy
    game_bp._safe_board_origin = _origin_spy
    game_bp.board_from_game_state = _from_spy
    try:
        r = get(c, f'/game/{gid}/state')
    finally:
        game_bp._safe_board = _orig_safe
        game_bp._safe_board_origin = _orig_origin
        game_bp.board_from_game_state = _orig_from
    return r, dict(_counts)


# Partida longa valida (200 meios-lances), com e sem relogio.
_long_board, _long_hist = history_of(random_ucis(0, 200))
check(len(_long_hist) == 200 and not _long_board.is_game_over(),
      'fixture longa: 200 meios-lances, nao terminal')
insert_game('c16long', _long_board.fen(), _long_hist)
r, n = poll(ana, 'c16long')
d = r.get_json() or {}
check(r.status_code == 200 and d.get('status') == 'active'
      and d.get('history_len') == 200
      and d.get('fen') == _long_board.fen()
      and d.get('draw_claimable') is False,
      f"state longo com relogio: payload ativo ({r.status_code})")
check(n == {'safe': 0, 'origin': 1, 'from': 1},
      f'state longo com relogio: 1 reconstrucao (veio {n})')
insert_game('c16noclock', _long_board.fen(), _long_hist,
            time_initial=0, white_time=0, black_time=0)
r, n = poll(ana, 'c16noclock')
d = r.get_json() or {}
check(r.status_code == 200 and d.get('status') == 'active'
      and d.get('draw_claimable') is False,
      'state longo sem relogio: payload ativo')
check(n == {'safe': 0, 'origin': 1, 'from': 1},
      f'state longo sem relogio: 1 reconstrucao (veio {n})')
insert_game('c16fin', _long_board.fen(), _long_hist,
            status='finished', winner='draw')
r, n = poll(ana, 'c16fin')
d = r.get_json() or {}
check(r.status_code == 200 and d.get('status') == 'finished',
      'state encerrado: payload finished')
check(n == {'safe': 0, 'origin': 0, 'from': 0},
      f'state encerrado: 0 reconstrucoes (veio {n})')

# Tripla repeticao reivindicavel (8 meios-lances de cavalo).
_shuffle = ['g1f3', 'g8f6', 'f3g1', 'f6g8'] * 2
_tri_board, _tri_hist = history_of(_shuffle)
check(_tri_board.is_repetition(3), 'fixture tripla: repeticao x3')
for _gid, _clock in (('c16tri', 300), ('c16tri0', 0)):
    insert_game(_gid, _tri_board.fen(), _tri_hist,
                time_initial=_clock,
                white_time=_clock, black_time=_clock)
    r, n = poll(ana, _gid)
    d = r.get_json() or {}
    check(d.get('status') == 'active'
          and d.get('draw_claimable') is True
          and 'tripla' in (d.get('draw_claim_reason') or ''),
          f'tripla {_gid}: draw_claimable identico ({d.get("draw_claim_reason")})')
    check(n['from'] == 1 and n['origin'] == 1,
          f'tripla {_gid}: 1 reconstrucao (veio {n})')

# 50 lances reivindicavel (100 meios-lances sem peao/captura).
_fifty_board, _fifty_hist = history_of(random_ucis(20, 100, quiet=True))
check(_fifty_board.halfmove_clock == 100
      and not _fifty_board.is_game_over(),
      'fixture 50 lances: halfmove 100, nao terminal')
insert_game('c16fifty', _fifty_board.fen(), _fifty_hist)
r, n = poll(ana, 'c16fifty')
d = r.get_json() or {}
check(d.get('status') == 'active'
      and d.get('draw_claimable') is True
      and '50 lances' in (d.get('draw_claim_reason') or ''),
      f"50 lances: draw_claimable identico ({d.get('draw_claim_reason')})")
check(n['from'] == 1, f'50 lances: 1 reconstrucao (veio {n})')

# Mate e afogamento terminais ainda 'active': liquida no poll.
_mate_board, _mate_hist = history_of(
    ['f2f3', 'e7e5', 'g2g4', 'd8h4'])
insert_game('c16mate', _mate_board.fen(), _mate_hist)
r, n = poll(ana, 'c16mate')
d = r.get_json() or {}
check(d.get('status') == 'checkmate' and d.get('winner') == 'black'
      and d.get('draw_claimable') is False,
      f"mate terminal active liquida ({d.get('status')})")
check(n['from'] == 1, f'mate: 1 reconstrucao (veio {n})')
_stale_board, _stale_hist = history_of(
    'e2e3 a7a5 d1h5 a8a6 h5a5 h7h5 a5c7 a6h6 h2h4 f7f6 c7d7 '
    'e8f7 d7b7 d8d3 b7b8 d3h7 b8c8 f7g6 c8e6'.split())
check(_stale_board.is_stalemate(), 'fixture afogamento')
insert_game('c16stale', _stale_board.fen(), _stale_hist)
r, n = poll(ana, 'c16stale')
d = r.get_json() or {}
check(d.get('status') == 'stalemate' and d.get('winner') == 'draw'
      and d.get('draw_claimable') is False,
      f"afogamento terminal active liquida ({d.get('status')})")

# Divergente material: historico tripla, FEN de outra posicao.
# Fallback NAO reusa: claimable segue None e o caminho atual
# tenta a reconstrucao estrita nas 3 secoes.
_e4_board, _e4_hist = history_of(['e2e4'])
insert_game('c16div', _e4_board.fen(), _tri_hist, turn='b')
r, n = poll(ana, 'c16div')
d = r.get_json() or {}
check(r.status_code == 200 and d.get('status') == 'active'
      and d.get('draw_claimable') is False,
      'divergente material: claimable None como antes')
check(n == {'safe': 0, 'origin': 1, 'from': 3},
      f'divergente material: caminho atual (veio {n})')
# Divergente so nos contadores: tabuleiro do historico e tripla,
# mas claimable de hoje e None (estrito falha) — reusar o
# 'counters' mudaria p/ True.
_counter_fen = _tri_board.fen().rsplit(' ', 2)[0] + ' 0 1'
insert_game('c16counter', _counter_fen, _tri_hist)
r, n = poll(ana, 'c16counter')
d = r.get_json() or {}
check(r.status_code == 200 and d.get('status') == 'active'
      and d.get('draw_claimable') is False,
      'divergente contadores: claimable None como antes')
check(n['from'] == 3,
      f'divergente contadores: sem reuso de fallback (veio {n})')
# Origens do helper, direto.
check(_orig_origin(_tri_board.fen(), _tri_hist)[1] == 'strict',
      'origem strict na reconstrucao que fecha')
check(_orig_origin(_counter_fen, _tri_hist)[1] == 'counters',
      'origem counters na divergencia de contadores')
check(_orig_origin(_e4_board.fen(), _tri_hist)[1] == 'fen',
      'origem fen no fallback material')
check(_orig_origin('lixo', []) == (None, None),
      'origem None com FEN podre')
check(_orig_safe(_tri_board.fen(), _tri_hist).fen()
      == _tri_board.fen(), '_safe_board wrapper identico')

# Auto-abort: candidato nao terminal aborta; terminal nao
# preempta; relogio zerado liquida por timeout, nao aborto.
insert_game('c16abort', chess.STARTING_FEN, [],
            last_move_time=NOW - 60)
r, n = poll(ana, 'c16abort')
d = r.get_json() or {}
check(d.get('status') == 'aborted' and d.get('winner') == 'aborted',
      f"candidato a auto-abort aborta ({d.get('status')})")
check(n['safe'] == 1 and n['from'] == 1,
      f'auto-abort candidato: constroi 1x p/ terminal (veio {n})')
insert_game('c16abortterm', '7k/5Q2/7K/8/8/8/8/8 b - - 0 1', [],
            last_move_time=NOW - 60)
r, n = poll(ana, 'c16abortterm')
d = r.get_json() or {}
check(d.get('status') == 'stalemate' and d.get('winner') == 'draw',
      f"candidato terminal liquida pelo tabuleiro ({d.get('status')})")
insert_game('c16abortclock', chess.STARTING_FEN, [],
            last_move_time=NOW - 60, white_time=10)
r, n = poll(ana, 'c16abortclock')
d = r.get_json() or {}
check(d.get('status') == 'timeout',
      f"relogio zerado: timeout, nao aborto ({d.get('status')})")
# Primeiro lance dentro do limite: sem reconstrucao do auto-abort.
insert_game('c16first', chess.STARTING_FEN, [],
            last_move_time=NOW - 5)
r, n = poll(ana, 'c16first')
d = r.get_json() or {}
check(d.get('status') == 'active'
      and d.get('first_move_seconds_left') is not None,
      'primeiro lance no limite: ativa com contagem')
check(n == {'safe': 0, 'origin': 1, 'from': 1},
      f'primeiro lance: so o terminal constroi (veio {n})')

# Resgate do bot aplicado: FEN/historico trocam no meio do poll,
# o tabuleiro velho nao reusa (claimable e o da posicao nova).
def bot_game(color):
    sql("UPDATE games SET status = 'aborted', winner = 'aborted' "
        "WHERE status = 'active' AND (white_user = 'ana16' "
        "OR black_user = 'ana16')")
    r = post(ana, '/game/create', {
        'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
        'time_control': '300,0', 'color': color})
    check(r.status_code == 200,
          f'cria partida bot {color} ({r.status_code})')
    return (r.get_json() or {}).get('game_id')


_seven_board, _seven_hist = history_of(_shuffle[:7])
_gid = bot_game('white')
sql("UPDATE games SET fen = ?, history = ?, turn = 'b', "
    "last_move_time = ? WHERE id = ?",
    (_seven_board.fen(), json.dumps(_seven_hist), NOW - 30, _gid))
_orig_bot_move = game_bp.get_bot_move_fide
game_bp.get_bot_move_fide = (
    lambda board, rating, remaining_time=None: ('f6g8', 100))
try:
    r, n = poll(ana, _gid)
finally:
    game_bp.get_bot_move_fide = _orig_bot_move
d = r.get_json() or {}
check(d.get('status') == 'active' and d.get('history_len') == 8
      and d.get('draw_claimable') is True,
      'resgate aplicado: claimable da posicao nova (tripla)')
check(n['from'] == 2,
      f'resgate aplicado: reconstroi pos-resgate (veio {n})')

# Resgate falho (motor fora, bot forte, sem fallback): nada
# muda, reuso segue valido.
_gid = bot_game('black')
sql("UPDATE games SET fen = ?, history = ?, turn = 'w', "
    "bot_rating = 2500, last_move_time = ? WHERE id = ?",
    (_tri_board.fen(), json.dumps(_tri_hist), NOW - 10, _gid))


def _engine_down(board, rating, remaining_time=None):
    raise RuntimeError('engine unavailable')


game_bp.get_bot_move_fide = _engine_down
try:
    r, n = poll(ana, _gid)
finally:
    game_bp.get_bot_move_fide = _orig_bot_move
d = r.get_json() or {}
check(d.get('status') == 'active' and d.get('history_len') == 8
      and d.get('draw_claimable') is True,
      'resgate falho: posicao intacta, claimable tripla')
check(n['from'] == 1,
      f'resgate falho: 1 reconstrucao (veio {n})')

# Corrida terminal: outro poll moveu entre a leitura e a
# liquidacao (guarda last_move_time nao casa) — releitura fresh
# manda no payload e o tabuleiro velho nao reusa.
insert_game('c16termrace', _mate_board.fen(), _mate_hist)
_orig_fide = game_bp.check_fide_end_conditions


def _fide_race(board):
    sql("UPDATE games SET fen = ?, history = ?, turn = 'w', "
        "last_move_time = ? WHERE id = 'c16termrace'",
        (_tri_board.fen(), json.dumps(_tri_hist), NOW + 5))
    return _orig_fide(board)


game_bp.check_fide_end_conditions = _fide_race
try:
    r, n = poll(ana, 'c16termrace')
finally:
    game_bp.check_fide_end_conditions = _orig_fide
d = r.get_json() or {}
check(d.get('status') == 'active'
      and d.get('fen') == _tri_board.fen()
      and d.get('draw_claimable') is True,
      'corrida terminal: payload fresh, claimable fresh')
check(n['from'] == 2,
      f'corrida terminal: reconstroi pos-fresh (veio {n})')

# Corrida timeout: liquidacao nao casa (lance concorrente),
# releitura fresh manda em FEN/historico/status; draw_claimable
# segue o comportamento atual (tabuleiro da secao de relogio).
insert_game('c16torace', _long_board.fen(), _long_hist,
            last_move_time=NOW - 400, white_time=300)
_orig_settle = game_bp._settle_flag_timeout


def _settle_race(conn, **kw):
    conn.execute(
        "UPDATE games SET fen = ?, history = ?, turn = 'w', "
        "white_time = 300, last_move_time = ? WHERE id = 'c16torace'",
        (_tri_board.fen(), json.dumps(_tri_hist), NOW + 5))
    return {'claimed': False, 'winner': 'black', 'reason': 'tempo',
            'rating_change': 0, 'new_user_rating': None,
            'missions_completed': [], 'classic_rating_change': 0}


game_bp._settle_flag_timeout = _settle_race
try:
    r, n = poll(ana, 'c16torace')
finally:
    game_bp._settle_flag_timeout = _orig_settle
d = r.get_json() or {}
check(d.get('status') == 'active'
      and d.get('fen') == _tri_board.fen()
      and d.get('history_len') == 8,
      'corrida timeout: payload fresh ativo')
check(d.get('draw_claimable') is False,
      'corrida timeout: claimable atual preservado (sem mudanca)')
sql("UPDATE games SET status = 'aborted', winner = 'aborted' "
    "WHERE status = 'active'")

# --- 2. Indices club_challenges / club_invites ---------------------
_INDEXES16 = ('club_challenges_status_created_club_cast_idx',
              'club_invites_club_status_invitee_created_cast_idx')
init_db()  # boot em base existente: IF NOT EXISTS nao quebra
if USING_POSTGRES:
    _found = {row[0] for row in sql(
        "SELECT indexname FROM pg_indexes WHERE indexname IN (?, ?)",
        _INDEXES16)}
else:
    _found = {row[0] for row in sql(
        "SELECT name FROM sqlite_master WHERE type = 'index' "
        "AND name IN (?, ?)", _INDEXES16)}
check(_found == set(_INDEXES16),
      f'indices ciclo 16 existem ({sorted(_found)})')

# Clube da fixture (desafios/convites/guerra/reservado/tag).
r = post(ana, '/clubs/create', {
    'name': 'Clube Dezesseis', 'description': 'clube de teste',
    'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Dezesseis ({r.status_code})')
club_id = (r.get_json() or {}).get('club_id')
r = post(bia, '/clubs/create', {
    'name': 'Clube Rival16', 'description': 'rival',
    'badge_id': 1, 'privacy': 'public'})
check(r.status_code == 200, f'cria Clube Rival16 ({r.status_code})')
rival_id = (r.get_json() or {}).get('club_id')
for _name in ('caio16', 'duda16'):
    sql("INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, ?, 'member')", (club_id, _name))

# Desafios: recente aberto aparece; vencido/futuro fora da janela
# nao; criar expira o velho do proprio clube, nao o do rival.
sql("INSERT INTO club_challenges (club_id, creator, time_control, "
    "mode, status, created_at) VALUES (?, 'caio16', '180,2', "
    "'blitz', 'open', ?)", (club_id, utc_text(hours=-1)))
sql("INSERT INTO club_challenges (club_id, creator, time_control, "
    "mode, status, created_at) VALUES (?, 'duda16', '180,2', "
    "'blitz', 'open', ?)", (club_id, utc_text(days=-3)))
sql("INSERT INTO club_challenges (club_id, creator, time_control, "
    "mode, status, created_at) VALUES (?, 'duda16', '180,2', "
    "'blitz', 'open', ?)", (club_id, utc_text(days=3)))
sql("INSERT INTO club_challenges (club_id, creator, time_control, "
    "mode, status, created_at) VALUES (?, 'bia16', '180,2', "
    "'blitz', 'open', ?)", (rival_id, utc_text(days=-3)))
r = get(ana, f'/clubs/{club_id}?members_limit=50')
_creators = [ch['creator'] for ch in (r.get_json() or {}).get(
    'challenges', [])]
check(_creators == ['caio16'],
      f'detalhe: so desafio aberto na janela ({_creators})')
r = post(ana, f'/clubs/{club_id}/challenge',
         {'time_control': '180,2', 'mode': 'blitz'})
check(r.status_code == 200, f'ana cria desafio ({r.status_code})')
check(val(one("SELECT status FROM club_challenges WHERE club_id = ? "
              "AND creator = 'duda16' AND created_at < ?",
              (club_id, utc_text(days=-1))), 'status') == 'expired',
      'criar expira desafio velho do proprio clube')
check(val(one("SELECT status FROM club_challenges WHERE club_id = ? "
              "AND creator = 'bia16'", (rival_id,)),
          'status') == 'open',
      'expiracao nao toca desafio de outro clube')
r = get(caio, '/notifications')
check(any(ch['creator'] == 'ana16' for ch in (r.get_json() or {}).get(
    'club_challenges', [])),
    'notificacoes: desafio recente do clube aparece')

# Convites: duplicado 409, velho expira so no proprio clube,
# lista do convidado e aceite intactos.
register('eva16')
register('fabio16')
sql("INSERT INTO club_invites (club_id, inviter, invitee, status, "
    "created_at) VALUES (?, 'ana16', 'eva16', 'pending', ?)",
    (club_id, utc_text(days=-40)))
sql("INSERT INTO club_invites (club_id, inviter, invitee, status, "
    "created_at) VALUES (?, 'bia16', 'eva16', 'pending', ?)",
    (rival_id, utc_text(days=-40)))
r = post(ana, f'/clubs/{club_id}/invite', {'username': 'fabio16'})
check(r.status_code == 200, f'ana convida fabio ({r.status_code})')
check(val(one("SELECT status FROM club_invites WHERE club_id = ? "
              "AND invitee = 'eva16'", (club_id,)),
          'status') == 'expired',
      'convidar expira pendente velho do proprio clube')
check(val(one("SELECT status FROM club_invites WHERE club_id = ? "
              "AND invitee = 'eva16'", (rival_id,)),
          'status') == 'pending',
      'expiracao de convite nao toca outro clube')
r = post(ana, f'/clubs/{club_id}/invite', {'username': 'fabio16'})
check(r.status_code == 409,
      f'convite pendente duplicado 409 ({r.status_code})')
fabio = client()
r = fabio.post('/login', json={'username': 'fabio16', 'password': PW})
check(r.status_code == 200, 'login fabio16')
r = get(fabio, '/clubs/invites/me')
_invites = (r.get_json() or {}).get('invites', [])
check(len(_invites) == 1
      and _invites[0]['club_id'] == club_id,
      f'lista de convites recebidos intacta ({_invites})')
r = post(fabio, f"/clubs/invites/{_invites[0]['id']}/respond",
         {'accept': True})
check(r.status_code == 200, f'aceitar convite ({r.status_code})')
check(one("SELECT 1 AS x FROM club_members WHERE club_id = ? "
          "AND CAST(username AS TEXT) = 'fabio16'",
          (club_id,)) is not None,
      'fabio entrou no clube pelo convite')

if not USING_POSTGRES:
    # Historico grande p/ o planejador + EXPLAIN das 6 consultas.
    with get_db() as conn:
        conn.executemany(
            "INSERT INTO club_challenges (club_id, creator, "
            "time_control, mode, status, created_at) VALUES "
            "(999001, 'ninguem16', '180,2', 'blitz', 'expired', "
            "'2020-01-01 00:00:00')", [()] * 20000)
        conn.executemany(
            "INSERT INTO club_invites (club_id, inviter, invitee, "
            "status, created_at) VALUES (999001, 'a16', 'b16', "
            "'accepted', '2020-01-01 00:00:00')", [()] * 20000)
        conn.commit()
    _plans = {
        'notificacoes desafio': (
            "SELECT id FROM club_challenges cc "
            "WHERE CAST(cc.status AS TEXT) = 'open' "
            "AND CAST(cc.created_at AS TEXT) BETWEEN "
            "datetime('now', '-1 day') AND datetime('now', '+1 day') "
            "LIMIT 5", (),
            'club_challenges_status_created_club_cast_idx'),
        'detalhe desafios': (
            "SELECT id, creator FROM club_challenges "
            "WHERE club_id = ? AND CAST(status AS TEXT) = 'open' "
            "AND CAST(created_at AS TEXT) BETWEEN "
            "datetime('now', '-1 day') AND datetime('now', '+1 day') "
            "ORDER BY id DESC LIMIT 10", (club_id,),
            'club_challenges_status_created_club_cast_idx'),
        'expira desafios': (
            "UPDATE club_challenges SET status = 'expired' "
            "WHERE club_id = ? AND CAST(status AS TEXT) = 'open' "
            "AND (created_at IS NULL OR CAST(created_at AS TEXT) "
            "NOT BETWEEN datetime('now', '-1 day') "
            "AND datetime('now', '+1 day'))", (club_id,),
            'club_challenges_status_created_club_cast_idx'),
        'expira convites': (
            "UPDATE club_invites SET status = 'expired' "
            "WHERE club_id = ? AND CAST(status AS TEXT) = 'pending' "
            "AND (created_at < datetime('now', '-30 days') "
            "OR CAST(created_at AS TEXT) > datetime('now', '+1 day') "
            "OR datetime(CAST(created_at AS TEXT)) IS NULL)",
            (club_id,),
            'club_invites_club_status_invitee_created_cast_idx'),
        'duplicado convite': (
            "SELECT 1 FROM club_invites WHERE club_id = ? "
            "AND CAST(invitee AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'pending'",
            (club_id, 'fabio16'),
            'club_invites_club_status_invitee_created_cast_idx'),
        'conta pendentes': (
            "SELECT COUNT(*) FROM club_invites WHERE club_id = ? "
            "AND CAST(status AS TEXT) = 'pending'", (club_id,),
            'club_invites_club_status_invitee_created_cast_idx'),
    }
    for _label, (_query, _params, _index) in _plans.items():
        _plan = ' '.join(str(row[-1]) for row in sql(
            'EXPLAIN QUERY PLAN ' + _query, _params))
        check(_index in _plan,
              f'EXPLAIN {_label} usa {_index}')

# --- 3. Immutable so em 200 versionado ate o ciclo atual ----------
_IMMUTABLE = 'public, max-age=604800, immutable'
_SHORT = 'public, max-age=3600'
for _v in ('beta350',):  # Beta 350: so o uniforme ganha immutable
    r = get(client(), f'/static/capybara-beta.css?v={_v}')
    check(r.status_code == 200
          and r.headers.get('Cache-Control') == _IMMUTABLE,
          f'estatico 200 ?v={_v} immutable')
for _v in ('beta344c1', 'beta344c15', 'beta344c99',
           'beta344c0', 'beta344c016', 'beta339',
           'beta338', 'beta340', 'beta344x', 'beta344c',
           'qualquer'):
    r = get(client(), '/static/capybara-beta.css?v='
            + urllib.parse.quote(_v))
    check(r.status_code == 200
          and r.headers.get('Cache-Control') == _SHORT,
          f'estatico 200 ?v={_v} cache curto (futuro/forjado)')
r = get(client(), '/static/capybara-beta.css?v=beta346c'
        + '9' * 5000)
check(r.status_code == 200
      and r.headers.get('Cache-Control') == _SHORT,
      'sufixo gigante nao da 500 nem immutable')
r = get(client(), '/static/naoexiste16.css?v=beta346')
check(r.status_code == 302
      and r.headers.get('Cache-Control') == _SHORT,
      f"inexistente versionado: redirect cache curto ({r.status_code})")
r = post(client(), '/static/sw.js?v=beta346')
check(r.status_code == 405
      and r.headers.get('Cache-Control') == _SHORT,
      f"POST estatico versionado: 405 cache curto ({r.status_code})")
r = get(client(), '/static/capybara-beta.css?v=beta346',
        headers={'Range': 'bytes=0-99'})
check(r.status_code == 206
      and r.headers.get('Cache-Control') == _SHORT,
      f"206 versionado: cache curto ({r.status_code})")
r = get(client(), '/static/capybara-beta.css?v=beta346')
_etag = r.headers.get('ETag')
r = get(client(), '/static/capybara-beta.css?v=beta346',
        headers={'If-None-Match': _etag})
check(r.status_code == 304
      and r.headers.get('Cache-Control') == _SHORT,
      f"304 versionado: cache curto ({r.status_code})")
r = get(client(), '/static/capybara-beta.css')
check(r.headers.get('Cache-Control') == _SHORT,
      'estatico sem ?v= segue cache curto')

# --- 4. Invisivel mongol U+180B-180F nao clona ---------------------
for _cp in (0x180B, 0x180C, 0x180D, 0x180E, 0x180F):
    _ch = chr(_cp)
    check(name_has_unsafe_chars('Beto Rei' + _ch)
          and message_has_unsafe_chars('oi' + _ch),
          f'U+{_cp:04X} barrado em nome e mensagem')
check(not name_has_unsafe_chars('Mariaé')
      and not message_has_unsafe_chars('oi, tudo bem?'),
      'nome/mensagem legitimos seguem livres')
r = post(ana, '/profile/name', {'display_name': 'Beto Rei'})
check(r.status_code == 200, f'display Beto Rei ({r.status_code})')
for _cp in (0x180B, 0x180C, 0x180D, 0x180F):
    r = post(bia, '/profile/name',
             {'display_name': 'Beto Rei' + chr(_cp)})
    check(r.status_code == 400,
          f'clone display U+{_cp:04X} -> 400 ({r.status_code})')
r = post(bia, '/profile/name', {'display_name': 'Beto Rei'})
check(r.status_code == 400,
      f'clone exato segue 400 ({r.status_code})')
r = post(bia, '/profile/name', {'display_name': 'Bia Rainha'})
check(r.status_code == 200,
      f'display legitimo segue 200 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/message',
         {'content': 'oi clube\u180b'})
check(r.status_code == 400,
      f'mensagem clube com U+180B -> 400 ({r.status_code})')

# --- 5. Reservado no plural ----------------------------------------
for _name in ('Moderadores', 'Suportes', 'Oficiais',
              'Administradores', 'Equipe Capybaras', 'moderadores',
              'suportes', 'oficiais', 'Equipes', 'Capybaras',
              'Capivaras', 'Mods', 'Sistemas', 'Admins',
              'Moderações', 'Capivarões', 'Contas Excluídas',
              'equipesoficial', 'moderadoresoficiais',
              'equipecapybaras', 'sup0rtes', 'moderadores1',
              'Ajudas Capybara', 'Moderador', 'Suporte Oficial'):
    check(is_reserved_name(_name), f'reservado plural: {_name}')
for _name in ('Equipe do Bairro', 'Equipes do Bairro',
              'Ajuda no Xadrez', 'Ajudas no Xadrez', 'suportefan',
              'moderno', 'Clube dos Reis', 'Pais do Xadrez',
              'ana16', 'sup'):
    check(not is_reserved_name(_name), f'nome livre segue: {_name}')
check(is_reserved_name('SUPS', ('sup',))
      and is_reserved_name('MODS', ('sup',)),
      'tag plural reservada (SUPS/MODS)')
for _user in ('moderadores', 'suportes', 'oficiais'):
    register(_user, expect=400)
for _display in ('Moderadores', 'Suportes', 'Oficiais',
                 'Equipe Capybaras'):
    r = post(caio, '/profile/name', {'display_name': _display})
    check(r.status_code == 400,
          f'display plural {_display} -> 400 ({r.status_code})')
r = post(caio, '/profile/name', {'display_name': 'Equipes do Bairro'})
check(r.status_code == 200,
      f'display livre plural -> 200 ({r.status_code})')
for _club_name in ('Moderadores', 'Clube dos Oficiais',
                   'Equipe Capybaras'):
    r = post(caio, '/clubs/create', {
        'name': _club_name, 'description': 'x', 'badge_id': 1,
        'privacy': 'public'})
    check(r.status_code == 400,
          f'clube plural {_club_name} -> 400 ({r.status_code})')
for _tag in ('MODS', 'SUPS', 'OFICIAIS'):
    r = post(ana, f'/clubs/{club_id}/settings', {'tag': _tag})
    check(r.status_code == 400,
          f'tag plural {_tag} -> 400 ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'DEZ16'})
check(r.status_code == 200, f'tag livre -> 200 ({r.status_code})')
r = post(caio, f'/clubs/{club_id}/members/profile',
         {'username': 'caio16', 'nickname': 'Moderadores'})
check(r.status_code == 400,
      f'apelido plural -> 400 ({r.status_code})')
# Conta antiga: display ja gravado no plural reenviado nao quebra
# (isencao de reenvio da rota); trocar PARA plural segue 400.
sql("UPDATE users SET display_name = 'Moderadores', "
    "display_skeleton = 'moderadores' WHERE username = 'duda16'")
r = post(duda, '/profile/name', {'display_name': 'Moderadores'})
check(r.status_code == 200,
      f'conta antiga reenvia display plural ({r.status_code})')
r = post(duda, '/profile/name', {'display_name': 'Suportes'})
check(r.status_code == 400,
      f'conta antiga trocar p/ plural -> 400 ({r.status_code})')
sql("UPDATE clubs SET tag = 'MODS', tag_skeleton = 'mods' "
    "WHERE id = ?", (club_id,))
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'MODS'})
check(r.status_code == 200,
      f'tag antiga reenviada nao quebra ({r.status_code})')
r = post(ana, f'/clubs/{club_id}/settings', {'tag': 'DEZ16'})
check(r.status_code == 200, f'tag volta p/ livre ({r.status_code})')

# --- 6. Chat da guerra x bloqueio ----------------------------------
sql("INSERT INTO club_wars (club_a, club_b, status, created_by, "
    "starts_at, ends_at) VALUES (?, ?, 'active', 'ana16', ?, ?)",
    (club_id, rival_id, utc_text(hours=-1), utc_text(days=1)))
war_id = val(one("SELECT id FROM club_wars WHERE club_a = ? "
                 "AND club_b = ? ORDER BY id DESC",
                 (club_id, rival_id)), 'id')
sql("INSERT INTO club_war_members (war_id, club_id, username) "
    "VALUES (?, ?, 'ana16')", (war_id, club_id))
sql("INSERT INTO club_war_members (war_id, club_id, username) "
    "VALUES (?, ?, 'caio16')", (war_id, club_id))
sql("INSERT INTO club_war_members (war_id, club_id, username) "
    "VALUES (?, ?, 'bia16')", (war_id, rival_id))
sql("INSERT INTO club_war_messages (war_id, club_id, sender, "
    "content) VALUES (?, ?, 'bia16', 'oi guerra 16')",
    (war_id, rival_id))
sql("INSERT INTO club_war_messages (war_id, club_id, sender, "
    "content) VALUES (?, ?, 'caio16', 'oi do caio 16')",
    (war_id, club_id))
sql("INSERT INTO club_messages (club_id, sender, content) "
    "VALUES (?, 'bia16', 'oi clube 16')", (club_id,))


def war_contents(payload):
    war = ((payload or {}).get('extra') or {}).get('current_war') \
        or (payload or {}).get('current_war') or {}
    return [m['content'] for m in war.get('messages', [])]


r = get(ana, f'/clubs/{club_id}?members_limit=50'
        '&messages_limit=30&defer=utilities,management')
check('oi guerra 16' in war_contents(r.get_json()),
      'antes do bloqueio: mensagem da guerra aparece')
r = post(ana, '/users/block', {'username': 'bia16'})
check(r.status_code == 200, f'ana bloqueia bia ({r.status_code})')
r = get(ana, f'/clubs/{club_id}?members_limit=50'
        '&messages_limit=30&defer=utilities,management')
_payload = r.get_json() or {}
check('oi guerra 16' not in war_contents(_payload)
      and 'oi do caio 16' in war_contents(_payload),
      f"guerra: bloqueado some, terceiro fica ({war_contents(_payload)})")
check(all(m['content'] != 'oi clube 16'
          for m in _payload.get('messages', [])),
      'clube: bloqueado segue escondido (controle)')
r = get(ana, f'/clubs/{club_id}')
check('oi guerra 16' not in war_contents(r.get_json()),
      'guerra legado (sem slim): bloqueado some')
r = get(caio, f'/clubs/{club_id}?members_limit=50'
        '&messages_limit=30&defer=utilities,management')
check('oi guerra 16' in war_contents(r.get_json()),
      'terceiro membro segue vendo a mensagem da guerra')
# Patch de acao: encerra a 1a guerra, aceita uma pendente com
# mensagem do bloqueado ja gravada — current_war do patch tambem
# filtra p/ quem agiu.
r = post(ana, f'/clubs/{club_id}/wars/{war_id}/surrender')
check(r.status_code == 200, f'rende a guerra ({r.status_code})')
sql("INSERT INTO club_wars (club_a, club_b, status, created_by, "
    "created_at) VALUES (?, ?, 'pending', 'bia16', ?)",
    (rival_id, club_id, utc_text(hours=-1)))
war2_id = val(one("SELECT id FROM club_wars WHERE club_a = ? "
                  "AND club_b = ? ORDER BY id DESC",
                  (rival_id, club_id)), 'id')
sql("INSERT INTO club_war_messages (war_id, club_id, sender, "
    "content) VALUES (?, ?, 'bia16', 'oi guerra 16')",
    (war2_id, rival_id))
sql("INSERT INTO club_war_messages (war_id, club_id, sender, "
    "content) VALUES (?, ?, 'caio16', 'oi do caio 16')",
    (war2_id, club_id))
r = post(ana, f'/clubs/{club_id}/wars/{war2_id}/respond',
         {'accept': True})
_payload = r.get_json() or {}
check(r.status_code == 200
      and 'oi guerra 16' not in war_contents(_payload)
      and 'oi do caio 16' in war_contents(_payload),
      f"patch de acao filtra bloqueado ({r.status_code})")

# --- 7. Diploma: study_solved 1 leitura, metrica identica ----------
_STUDY_ROWS = []
for _i in range(300):
    _STUDY_ROWS.append(('ana16', f'p{_i}',
                        ('attack', 'defense', 'mate1', 'mate2',
                         'mate3', 'pawn', 'knight', 'bishop',
                         'queen', 'king')[_i % 10]))
_STUDY_ROWS += [
    ('ana16', 'abc:1', 'abc'), ('ana16', 'ABC:2', 'abc'),
    ('ana16', 'kids:1', 'kids:3'), ('ana16', 'KIDS:2', 'kids:3'),
    ('ana16', 'kids:memory', 'kids:3'),
    ('ana16', 'g1', 'gambit_italian'), ('ana16', 'g2', 'gambit_italian'),
    ('ana16', 'g3', 'gambit_sicilian'),
    ('ana16', 'solto', ''), ('bia16', 'p0', 'attack'),
]
with get_db() as conn:
    conn.executemany(
        "INSERT INTO study_solved (username, puzzle_id, theme) "
        "VALUES (?, ?, ?)", _STUDY_ROWS)
    if not USING_POSTGRES:
        # Gemea BLOB de username e de puzzle (legado SQLite):
        # CAST casa, distinto nao dobra, kids_rows soma por linha.
        conn.execute(
            "INSERT INTO study_solved (username, puzzle_id, theme) "
            "VALUES (?, 'kids:1', 'kids:3')", (B('ana16'),))
        conn.execute(
            "INSERT INTO study_solved (username, puzzle_id, theme) "
            "VALUES ('ana16', ?, 'kids:3')", (B('kids:9'),))
    conn.commit()

_OLD_STUDY_SQL = (
    "SELECT COALESCE(CAST(theme AS TEXT), '') AS theme, "
    "COUNT(DISTINCT CAST(puzzle_id AS TEXT)) AS cnt, "
    "SUM(CASE WHEN LOWER(CAST(puzzle_id AS TEXT)) LIKE 'kids:%' "
    "AND LOWER(CAST(puzzle_id AS TEXT)) != 'kids:memory' "
    "THEN 1 ELSE 0 END) AS kids_rows, "
    "(SELECT COUNT(DISTINCT CASE WHEN "
    "LOWER(CAST(puzzle_id AS TEXT)) LIKE 'abc:%' "
    "THEN CAST(puzzle_id AS TEXT) END) FROM study_solved "
    "WHERE CAST(username AS TEXT) = ? "
    "AND puzzle_id IS NOT NULL) AS abc_n, "
    "(SELECT COUNT(DISTINCT CASE WHEN "
    "LOWER(CAST(puzzle_id AS TEXT)) LIKE 'kids:%' "
    "AND LOWER(CAST(puzzle_id AS TEXT)) != 'kids:memory' "
    "THEN CAST(puzzle_id AS TEXT) END) FROM study_solved "
    "WHERE CAST(username AS TEXT) = ? "
    "AND puzzle_id IS NOT NULL) AS kids_n "
    "FROM study_solved "
    "WHERE CAST(username AS TEXT) = ? AND puzzle_id IS NOT NULL "
    "GROUP BY COALESCE(CAST(theme AS TEXT), '')")
_STUDY_THEMES = ('attack', 'defense', 'mate1', 'mate2', 'mate3',
                 'pawn', 'knight', 'bishop', 'queen', 'king')


def _old_study_metrics(conn, username):
    """Referencia: derivacao da consulta antiga (3 leituras)."""
    theme_counts = {t: 0 for t in _STUDY_THEMES}
    gambit_counts = {}
    stars = 0
    metrics = {'abc': 0, 'kids': 0}
    for row in conn.execute(_OLD_STUDY_SQL, (username,) * 3):
        theme, cnt = row[0] or '', int(row[1] or 0)
        kids_rows = int(row[2] or 0)
        metrics['abc'] = int(row[3] or 0)
        metrics['kids'] = int(row[4] or 0)
        if theme.startswith('kids:') and kids_rows > 0:
            try:
                stars += max(0, min(3, int(theme[5:]))) * kids_rows
            except ValueError:
                pass
        if theme in theme_counts:
            theme_counts[theme] = cnt
        elif theme.startswith('gambit_'):
            gambit_counts[theme] = cnt
    metrics['kids_stars'] = stars
    metrics['study'] = sum(theme_counts.values())
    metrics['study_mate'] = (theme_counts['mate1']
                             + theme_counts['mate2']
                             + theme_counts['mate3'])
    metrics['study_each'] = min(theme_counts.values())
    metrics['gambit'] = sum(gambit_counts.values())
    metrics['gambit_each'] = (min(gambit_counts.values())
                              if len(gambit_counts) >= 10 else 0)
    return metrics


for _user in ('ana16', 'bia16', 'caio16', 'ninguem16'):
    with get_db() as conn:
        _old = _old_study_metrics(conn, _user)
        _new = diploma_metrics(conn, _user)
        _payload = diplomas_payload(conn, _user)
    check(all(_new[k] == _old[k] for k in _old),
          f'diploma estudos {_user}: metrica identica ({_old})')
    _ref = {key: (min(_old[metric], target),
                  1 if _old[metric] >= target else 0)
            for key, metric, target, _r, _w in DIPLOMAS
            if metric in _old}
    check(all((d['progress'], d['completed']) == _ref[d['key']]
              for d in _payload if d['key'] in _ref),
          f'diploma estudos {_user}: payload identico')
if not USING_POSTGRES:
    with get_db() as conn:
        _traced = []
        conn.set_trace_callback(_traced.append)
        diploma_metrics(conn, 'ana16')
        conn.set_trace_callback(None)
    check(len(_traced) == 3,
          f'diploma_metrics segue 3 SQL (veio {len(_traced)})')
    _joined = ' '.join(_traced)
    check('MATERIALIZED' in _joined
          and _joined.count('FROM study_solved') == 1,
          'estudos: 1 leitura de study_solved via CTE materializada')
    check(all('?' not in translate_sql(s).sql for s in _traced),
          'tradutor PG: nenhum ? vazado nas consultas do diploma')
r = get(ana, '/achievements')
check(r.status_code == 200, f'/achievements -> 200 ({r.status_code})')
r = get(ana, '/missions?badge=1')
check(r.status_code == 200
      and isinstance(r.get_json().get('claimable'), int),
      'badge de missoes -> 200 com claimable inteiro')

# Front P2/P3 (integracao Ciclo 16): guarda dono/geracao ANTES do
# efeito nas acoes sensiveis de conta e na criacao/entrada de
# partida (molde ciclo 15; contagem sozinha nao prova posicao).
_tpl16 = open(os.path.join(
    ROOT, 'templates', 'index.html', 'index.html'),
    encoding='utf-8').read()


def _seg16(inicio, fim):
    return _tpl16[_tpl16.index(inicio):_tpl16.index(
        fim, _tpl16.index(inicio))]


_CAP16 = 'const owner = userData.username, generation = sessionGeneration'
_G16 = 'sessionStillCurrent(owner, generation)'
_gen16 = _seg16('async function generateRecoveryCode',
                'async function revokeRecoveryCode')
check('let recoveryCodeBusyGeneration = -1;' in _tpl16
      and _CAP16 in _gen16
      and _gen16.count(_G16) == 3
      and _gen16.index('!ok || !' + _G16)
          < _gen16.index("fetch('/account/recovery-code'")
      and _gen16.index('seq !== recoveryCodeSeq || !' + _G16)
          < _gen16.index("input.value = '';")
          < _gen16.index('recovery-code-value')
      and 'if (seq === recoveryCodeSeq && '
          'recoveryCodeBusyGeneration === generation)' in _gen16,
      'front P2: gerar codigo guarda antes de mostrar/limpar, busy geracao')
_rev16 = _seg16('async function revokeRecoveryCode',
                'function copyRecoveryCode')
check(_CAP16 in _rev16
      and _rev16.count(_G16) == 2
      and '(recoveryCodeInFlight && '
          'recoveryCodeBusyGeneration === generation)' in _rev16
      and _rev16.index('seq !== recoveryCodeSeq || !' + _G16)
          < _rev16.index("input.value = '';")
          < _rev16.index('dismissRecoveryCode();')
      and 'if (seq === recoveryCodeSeq && '
          'recoveryCodeBusyGeneration === generation)' in _rev16,
      'front P2: revogar codigo guarda antes de limpar/status, busy geracao')
_up16 = _seg16('async function uploadAvatar',
               'async function advanceAccountReset')
check(_CAP16 in _up16
      and _up16.index(_CAP16) < _up16.index('createImageBitmap')
      and _up16.count(_G16) == 3
      and _up16.index('if (!' + _G16 + ') return;')
          < _up16.index('profileAvatar = avatar;')
          < _up16.index("fetch('/profile/avatar'")
      and 'username: owner' in _up16
      and _up16.index('myAvatarSeq !== avatarSeq || !' + _G16)
          < _up16.index('rememberAvatarCopy(owner'),
      'front P2: upload captura dono antes de decodificar, guarda antes previa/fetch/gravar')
_rst16 = _seg16('async function advanceAccountReset',
                'async function unlinkGoogle')
check('let resetConfirmGeneration = -1;' in _tpl16
      and 'let resetBusyGeneration = -1;' in _tpl16
      and _CAP16 in _rst16
      and 'resetConfirmGeneration !== generation' in _rst16
      and _rst16.count(_G16) == 3
      and _rst16.index('if (!' + _G16 + ') return;')
          < _rst16.index("fetch('/account/reset'")
      and _rst16.index('if (!' + _G16 + ') {')
          < _rst16.index('alert(')
          < _rst16.index('logout();')
      and 'username: owner' in _rst16
      and 'if (resetBusyGeneration === generation)' in _rst16,
      'front P2: reset passo/busy por geracao, guarda antes fetch/alerta/logout')
_del16 = _seg16('async function deleteMyAccount',
                'let missionsAutoReturnTimer')
check('let deletingAccountGeneration = -1;' in _tpl16
      and _CAP16 in _del16
      and _del16.count(_G16) == 5
      and _del16.index('if (!' + _G16 + ') return;')
          < _del16.index("fetch('/account/delete'")
      and _del16.index('!' + _G16, _del16.index('.then(({ ok, data })'))
          < _del16.index('clearUserLocalData(owner)')
          < _del16.index("publishAuthPing('')")
      and ('setTimeout(() => { if (' + _G16
           + ") window.location.href = '/'; }") in _del16
      and 'if (deletingAccountGeneration === generation) '
          'deletingAccount = false;' in _del16,
      'front P2: excluir guarda antes fetch/local/ping/redirect, busy geracao')
_chg16 = _seg16('async function changeMyPassword',
                'function clearRecoverySecrets')
check(_CAP16 in _chg16
      and _chg16.count(_G16) == 2
      and _chg16.index('if (!' + _G16 + ') return;')
          < _chg16.index(".value = '';")
          < _chg16.index('uiToast(')
      and ('setTimeout(() => { if (' + _G16
           + ') location.reload();') in _chg16,
      'front P2: trocar senha guarda antes limpar campos/toast/reload')
_unl16 = _seg16('async function unlinkGoogle',
                'async function deleteMyAccount')
check('let unlinkingGoogleGeneration = -1;' in _tpl16
      and _CAP16 in _unl16
      and _unl16.count(_G16) == 3
      and _unl16.index('if (!' + _G16 + ') return;')
          < _unl16.index("fetch('/account/google/unlink'")
      and _unl16.index('if (!' + _G16 + ') return;',
                       _unl16.index("fetch('/account/google/unlink'"))
          < _unl16.index('alert(')
          < _unl16.index('logout();')
      and 'if (unlinkingGoogleGeneration === generation) '
          'unlinkingGoogle = false;' in _unl16,
      'front P2: desvincular Google guarda antes fetch/alerta/logout, busy geracao')
_lad16 = _seg16('async function logoutAllDevices',
                'async function removeMyAvatar')
check(_CAP16 in _lad16
      and _lad16.count(_G16) == 3
      and _lad16.index('if (!' + _G16 + ') return;')
          < _lad16.index("fetch('/account/logout_all'")
      and _lad16.index('if (!' + _G16 + ') return;',
                       _lad16.index("fetch('/account/logout_all'"))
          < _lad16.index('clearUserLocalData(owner)')
          < _lad16.index('location.reload();'),
      'front P2: sair de todos guarda antes fetch/local/reload')
_rav16 = _seg16('async function removeMyAvatar', 'function offerDraw')
check(_CAP16 in _rav16
      and _rav16.count(_G16) == 1
      and _rav16.index('if (!' + _G16 + ') return;')
          < _rav16.index("profileAvatar = '';")
          < _rav16.index('forgetAvatarCopy(owner)'),
      'front P2: remover foto guarda antes zerar foto/copia')
_log16 = _seg16('async function logout(', 'async function switchGoogleAccount')
check('avatarSeq++; recoveryCodeSeq++;' in _log16
      and 'resetConfirmStep = 0; resetBusyGeneration = -1;' in _log16
      and 'if (_resetButton) _resetButton.disabled = false;' in _log16,
      'front P2: logout invalida upload/codigo e normaliza reset')
_bot16 = _seg16('async function createBotGameSession',
                'function createPvpChallengeSession')
check('let gameCreateInFlightGeneration = -1;' in _tpl16
      and _CAP16 in _bot16
      and _bot16.count(_G16) == 3
      and _bot16.index('!ok || !' + _G16)
          < _bot16.index("return fetch('/game/create'")
      and 'username: owner' in _bot16
      and _bot16.index('entrySeq !== gameEntrySeq || !' + _G16)
          < _bot16.index('setupActiveGame(data);')
      and 'if (gameCreateInFlightGeneration === generation) '
          'gameCreateInFlight = false;' in _bot16,
      'front P3: criar bot guarda confirm/resposta antes montar, busy geracao')
_pvp16 = _seg16('function createPvpChallengeSession',
                'async function joinRankedQueue')
check('let challengeWaitInFlightGeneration = -1;' in _tpl16
      and _CAP16 in _pvp16
      and _pvp16.count(_G16) == 4
      and 'username: owner' in _pvp16
      and _pvp16.index('entrySeq !== gameEntrySeq || !' + _G16)
          < _pvp16.index('currentGameId = data.game_id;')
          < _pvp16.index('challenge-modal')
      and _pvp16.count('if (!' + _G16
                       + ') { clearInterval(waitInterval); return; }') == 2
      and 'const waitInterval = setInterval' in _pvp16
      and 'encodeURIComponent(waitGameId)' in _pvp16
      and 'encodeURIComponent(owner)' in _pvp16
      and _pvp16.index('clearInterval(waitInterval); return;')
          < _pvp16.index('setupActiveGame(state);')
      and 'if (challengeWaitInFlightGeneration === generation) '
          'challengeWaitInFlight = false;' in _pvp16
      and 'if (gameCreateInFlightGeneration === generation) '
          'gameCreateInFlight = false;' in _pvp16,
      'front P3: desafio PvP/poll presos ao dono, guarda antes modal/montar')
_stf16 = _seg16('async function executeStartGameFlow',
                'async function createBotGameSession')
check('let startFlowInFlightGeneration = -1;' in _tpl16
      and 'const generation = sessionGeneration;' in _stf16
      and '(startFlowInFlight && '
          'startFlowInFlightGeneration === generation)' in _stf16
      and 'if (startFlowInFlightGeneration === generation) {' in _stf16
      and 'startFlowInFlightGeneration !== sessionGeneration' in _stf16,
      'front P3: fluxo de inicio busy/finally so da geracao dona')
for _fn16, _segfn16 in (
        ('direto', _seg16('function launchDirectChallengeGame',
                          'function searchUsers')),
        ('clube', _seg16('function enterClubGame',
                         'function watchFriendGame')),
        ('espectador', _seg16('function watchFriendGame',
                              'function respondToRequest')),
        ('ranqueada', _seg16('function openRankedGame',
                             'function copyChallengeLink'))):
    check(_CAP16 in _segfn16
          and _segfn16.count(_G16) == 2
          and 'encodeURIComponent(owner)' in _segfn16
          and _segfn16.index(_G16) < _segfn16.index('setupActiveGame('),
          f'front P3: entrada {_fn16} guarda antes montar partida')
check(_tpl16.count('sessionStillCurrent(') == 140  # Beta 349: badges/visto
      and _tpl16.count('escapeHtml(') == 355
      and _tpl16.count('innerHTML') == 107,
      'front P2/P3: +40 guardas (95 -> 135), sem escapeHtml/innerHTML novo')

print(f'\n{_checks[0] - len(errors)}/{_checks[0]} checks ok')
if errors:
    print('FALHAS:')
    for _error in errors:
        print(' -', _error)
    sys.exit(1)
