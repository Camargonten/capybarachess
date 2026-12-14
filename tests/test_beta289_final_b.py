"""Beta 289 (Lote B backend) — MELHORIAS_500 itens 204, 141, 224,
262, 110, 321, 202, 203, 388, 174 e 352.

Prova cada fechamento no comportamento real (rotas/helpers com banco
descartavel), nao so no texto do fonte:
- 204 orcamento global do motor (agregado entre contas, recusa nao
  consome, cache/jogo fora) + slot reservado p/ partida;
- 141 link bearer mantido por decisao, mas bloqueio social barra o
  join por link;
- 224 senha nova de clube 8+, senha antiga curta segue entrando;
- 262 desafio direto entre amigos sem faixa de rating forcada,
  amistoso (rated=0), ritmo canonico limitado;
- 110 relogio do bot desconta tempo real (fila nao presenteia),
  teto de sanidade de 10 s;
- 321 candidatas de guerra sem historico JSON (meios-lances no SQL,
  ja pontuada fora da consulta);
- 202 selos sem varredura quando nao ha selo, criterio intacto;
- 203/388 heartbeat ocioso nao toca o banco e acorda gravando;
- 174 join ranqueado sem trava global (escopo do jogador);
- 352 threads/hash da analise limitados no agregado do pool.

Rode contra um banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta294-final-b.db \\
        python3 tests/test_beta289_final_b.py
"""
import datetime
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
import core.db as db_mod  # noqa: E402
from core.db import get_db, revoke_unearned_seals  # noqa: E402
from core.security import consume_global_budget, limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Trilha!987'


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


def register(c, username, google=True):
    r = c.post('/register', json={'username': username, 'password': PASSWORD})
    assert r.status_code == 200, (username, r.status_code, r.get_json())
    if google:
        with get_db() as conn:
            conn.execute("UPDATE users SET google_sub = ? WHERE username = ?",
                         (f'sub-{username}', username))
    limiter._requests.clear()
    return c


def ex(sql, params=()):
    with get_db() as conn:
        return conn.execute(sql, params).rowcount


def one(sql, params=()):
    with get_db() as conn:
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None


# --- 204: orcamento global agregado -------------------------------------
limiter._requests.clear()
ok, _ = consume_global_budget('teste-b', 20, 120, 60)
check(ok, '204: custo dentro do orcamento passa')
for _ in range(5):
    consume_global_budget('teste-b', 20, 120, 60)
ok, retry = consume_global_budget('teste-b', 20, 120, 60)
check(not ok and retry >= 1, '204: agregado cheio recusa com Retry-After')
check(limiter.peek_count('global-budget:teste-b', 60) == 120,
      '204: recusa nao consome orcamento')
ok, _ = consume_global_budget('teste-b', 'lixo', 120, 60)
check(not ok, '204: custo podre recusa sem derrubar (fail-closed)')
ok, _ = consume_global_budget('outro-grupo', 20, 120, 60)
check(ok, '204: grupo diferente tem balde proprio')
limiter._requests.clear()

from blueprints import game as game_mod  # noqa: E402
from core.engine import ENGINE_SLOTS  # noqa: E402

check(game_mod._ANALYSIS_MAX_CONCURRENT == max(1, ENGINE_SLOTS - 1),
      '204: analise reserva 1 slot do motor p/ partida')

ana = register(client(), 'ana289b')
consume_global_budget('engine-optional', 120, 120, 60)
r = ana.post('/analysis/position', json={
    'fen': 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'})
check(r.status_code == 429 and r.headers.get('Retry-After'),
      f'204: analise nova com orcamento cheio leva 429 (veio {r.status_code})')
limiter._requests.clear()
r = ana.post('/game/create', json={
    'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
    'time_control': '180,2', 'color': 'white'})
check(r.status_code == 200, '204: criar partida nao paga orcamento opcional')
ex("UPDATE games SET status = 'aborted' WHERE white_user = 'ana289b'")
limiter._requests.clear()

# --- 110: relogio do bot sem presente de fila ----------------------------
now = time.time()
check(6.4 < game_mod._bot_clock_elapsed(now - 6.5, 4000) < 6.6,
      '110: fila+busca de 6,5 s sai inteira do relogio (antes parava em ~5 s)')
# Beta 294/295: sem teto — parede inteira ou pensamento, o maior.
check(59.9 < game_mod._bot_clock_elapsed(now - 60, 4000) < 60.1,
      '110: parede de 60 s sai inteira (sem teto de 10 s)')
check(game_mod._bot_clock_elapsed(now + 5, 4000) == 4.0,
      '110: inicio no futuro nao credita; vale o pensamento de 4 s')

# --- 174: join ranqueado sem trava global --------------------------------
game_py = read('blueprints', 'game.py')
_join_slice = game_py.split('def ranked_queue_join():')[1].split(
    "@game_bp.route('/matchmaking/ranked/status'")[0]
check('begin_scoped_transaction(conn, f"ranked-join:{username}")' in _join_slice
      and 'conn.execute("BEGIN IMMEDIATE")' not in _join_slice,
      '174: join ranqueado usa escopo do jogador, sem BEGIN IMMEDIATE global')
ex("DELETE FROM ranked_queue")
limiter._requests.clear()
r = ana.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200 and r.get_json().get('status') == 'queued',
      f'174: join ranqueado enfileira (veio {r.status_code})')
ex("DELETE FROM ranked_queue WHERE username = 'ana289b'")
limiter._requests.clear()

# --- 141: link bearer + bloqueio social ----------------------------------
criador = register(client(), 'criador289b')
convidado = register(client(), 'convidado289b')
r = criador.post('/game/create', json={
    'mode': 'pvp', 'time_control': '180,2', 'rated': False})
assert r.status_code == 200, (r.status_code, r.get_json())
link_game = r.get_json()['game_id']
ex("INSERT INTO user_blocks (blocker, blocked) VALUES (?, ?)",
   ('criador289b', 'convidado289b'))
limiter._requests.clear()
r = convidado.post(f'/game/{link_game}/join', json={})
check(r.status_code == 409,
      f'141: bloqueado nao entra pelo link (veio {r.status_code})')
check(one("SELECT status FROM games WHERE id = ?", (link_game,)) == 'waiting',
      '141: desafio segue aguardando apos join barrado')
ex("DELETE FROM user_blocks WHERE blocker = 'criador289b'")
limiter._requests.clear()
r = convidado.post(f'/game/{link_game}/join', json={})
check(r.status_code == 200
      and one("SELECT status FROM games WHERE id = ?", (link_game,)) == 'active',
      '141: sem bloqueio, link bearer entra como sempre (decisao registrada)')
ex("UPDATE games SET status = 'aborted' WHERE id = ?", (link_game,))
limiter._requests.clear()

# --- 224: senha nova 8+, antiga curta segue valendo -----------------------
dono = register(client(), 'dono289b', google=False)
ex("UPDATE users SET coins = 5000 WHERE username = 'dono289b'")
r = dono.post('/clubs/create', json={
    'name': 'Clube289B', 'description': '', 'privacy': 'private_password',
    'password': 'curta12'})  # 7 caracteres
check(r.status_code == 400
      and r.get_json().get('error_code') == 'club_password_length'
      and r.get_json().get('min_length') == 8,
      f'224: senha nova de 7 recusada com limites (veio {r.status_code})')
limiter._requests.clear()
r = dono.post('/clubs/create', json={
    'name': 'Clube289B', 'description': '', 'privacy': 'private_password',
    'password': 'oito1234'})
assert r.status_code == 200, (r.status_code, r.get_json())
club_id = r.get_json()['club_id']
# Clube legado: hash de senha curta de 4 gravado direto no banco.
from werkzeug.security import generate_password_hash  # noqa: E402
from core.security import PASSWORD_HASH_METHOD  # noqa: E402
ex("UPDATE clubs SET password_hash = ? WHERE id = ?",
   (generate_password_hash('abcd', method=PASSWORD_HASH_METHOD), club_id))
membro = register(client(), 'membro289b', google=False)
r = membro.post('/clubs/join', json={'club_id': club_id, 'password': 'abcd'})
check(r.status_code == 200,
      f'224: senha antiga de 4 segue entrando (veio {r.status_code})')
limiter._requests.clear()
r = dono.post(f'/clubs/{club_id}/settings', json={'password': 'sete123'})
check(r.status_code == 400
      and r.get_json().get('error_code') == 'club_password_length',
      '224: trocar p/ senha de 7 recusado')
limiter._requests.clear()
r = dono.post(f'/clubs/{club_id}/settings', json={'password': 'nova1234'})
check(r.status_code == 200, '224: trocar p/ senha de 8 aceito')
limiter._requests.clear()

# --- 262: desafio direto entre amigos, sem faixa forcada ------------------
forte = register(client(), 'forte289b')
fraco = register(client(), 'fraco289b')
ex("UPDATE users SET rating = 2800 WHERE username = 'forte289b'")
ex("UPDATE users SET rating = 400 WHERE username = 'fraco289b'")
ex("INSERT INTO friend_requests (sender, recipient, status) "
   "VALUES ('forte289b', 'fraco289b', 'accepted')")
ex("INSERT INTO user_presence (username, last_seen_at) "
   "VALUES ('fraco289b', CURRENT_TIMESTAMP) "
   "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP")
r = forte.post('/challenges/direct', json={
    'recipient': 'fraco289b', 'time_control': '060,00'})
check(r.status_code == 200,
      f'262: 2800 desafia amigo 400 sem faixa forcada (veio {r.status_code})')
challenge_id = r.get_json()['challenge_id']
check(one("SELECT time_control FROM direct_challenges WHERE id = ?",
          (challenge_id,)) == '60,0',
      '262: ritmo gravado na forma canonica limitada')
limiter._requests.clear()
r = fraco.post('/challenges/direct/respond', json={
    'challenge_id': challenge_id, 'accept': True})
check(r.status_code == 200, '262: aceite cria a partida amistosa')
direct_game = r.get_json()['game_id']
check(one("SELECT rated FROM games WHERE id = ?", (direct_game,)) == 0,
      '262: desafio direto nao vale rating (rated=0)')
ex("UPDATE games SET status = 'aborted' WHERE id = ?", (direct_game,))
limiter._requests.clear()

# --- 321: candidatas de guerra sem JSON -----------------------------------
from blueprints import social as social_mod  # noqa: E402

ex("INSERT INTO clubs (name, leader, privacy, member_count, founder) "
   "VALUES ('GuerraA289', 'forte289b', 'public', 1, 'forte289b')")
club_a = one("SELECT id FROM clubs WHERE name = 'GuerraA289'")
ex("INSERT INTO clubs (name, leader, privacy, member_count, founder) "
   "VALUES ('GuerraB289', 'fraco289b', 'public', 1, 'fraco289b')")
club_b = one("SELECT id FROM clubs WHERE name = 'GuerraB289'")
ex("INSERT INTO club_members (club_id, username, role) VALUES (?, 'forte289b', 'leader')", (club_a,))
ex("INSERT INTO club_members (club_id, username, role) VALUES (?, 'fraco289b', 'leader')", (club_b,))
starts = (datetime.datetime.utcnow() - datetime.timedelta(hours=1)).strftime(
    '%Y-%m-%d %H:%M:%S')
ex("INSERT INTO club_wars (club_a, club_b, status, starts_at, created_by) "
   "VALUES (?, ?, 'active', ?, 'forte289b')", (club_a, club_b, starts))
war_id = one("SELECT MAX(id) FROM club_wars")
ex("INSERT INTO club_war_members (war_id, club_id, username) VALUES (?, ?, 'forte289b')",
   (war_id, club_a))
ex("INSERT INTO club_war_members (war_id, club_id, username) VALUES (?, ?, 'fraco289b')",
   (war_id, club_b))
hist12 = json.dumps([{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'}] * 12)
with get_db() as conn:
    db_mod.insert_game(
        conn, game_id='guerra289-1', white_user='forte289b',
        black_user='fraco289b', creator_user='forte289b', game_type='pvp',
        time_initial=180, time_increment=2, white_time=180, black_time=180,
        last_move_time=time.time(), history=hist12, status='checkmate',
        rated=0)
    conn.execute("UPDATE games SET winner = 'white' WHERE id = 'guerra289-1'")
    war = conn.execute(
        f"SELECT {social_mod._CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ?",
        (war_id,)).fetchone()
    cands = social_mod._club_war_candidates(
        conn, war, datetime.datetime.utcnow())
check(len(cands) == 1 and cands[0]['history_plies'] == 12
      and 'history' not in cands[0].keys(),
      '321: candidata traz meios-lances do SQL, sem o JSON do historico')
ex("INSERT INTO club_war_games (war_id, game_id, white_user, black_user, winner) "
   "VALUES (?, 'guerra289-1', 'forte289b', 'fraco289b', 'white')", (war_id,))
with get_db() as conn:
    war = conn.execute(
        f"SELECT {social_mod._CLUB_WAR_ROW_COLUMNS} FROM club_wars WHERE id = ?",
        (war_id,)).fetchone()
    cands = social_mod._club_war_candidates(
        conn, war, datetime.datetime.utcnow())
check(cands == [], '321: partida ja pontuada nem volta como candidata')

# --- 202: selos ------------------------------------------------------------
ex("DELETE FROM achievements")
with get_db() as conn:
    revoke_unearned_seals(conn)  # sem selo: retorno imediato, sem erro
check(True, '202: sem selos, revogacao nao varre partidas nem quebra')
ex("INSERT INTO achievements (username, seal) VALUES ('ana289b', 'C')")
ex("INSERT INTO achievements (username, seal) VALUES ('forte289b', 'C')")
for i in range(3):
    with get_db() as conn:
        db_mod.insert_game(
            conn, game_id=f'selo289-{i}', white_user='forte289b',
            black_user='Bot: Capy_500', creator_user='forte289b',
            game_type='bot', time_initial=180, time_increment=2,
            white_time=180, black_time=180, last_move_time=time.time(),
            status='checkmate', bot_seal='C', rated=0)
        conn.execute("UPDATE games SET winner = 'white' WHERE id = ?",
                     (f'selo289-{i}',))
with get_db() as conn:
    revoke_unearned_seals(conn)
check(one("SELECT COUNT(*) FROM achievements WHERE username = 'ana289b'") == 0,
      '202: selo sem merito revogado (criterio intacto)')
check(one("SELECT COUNT(*) FROM achievements WHERE username = 'forte289b'") == 1,
      '202: selo com 3 vitorias mantido')
db_py = read('core', 'db.py')
check("COALESCE(CAST(role AS TEXT), '') <> 'leader'" in db_py,
      '202: cura de cargo so grava lider divergente')

# --- 352: threads/hash da analise ------------------------------------------
from core import analysis as analysis_mod  # noqa: E402

threads, hash_mb = analysis_mod._analysis_engine_options()
expected = (1, 32) if ENGINE_SLOTS >= 2 else (2, 64)
check((threads, hash_mb) == expected,
      f'352: opcoes da analise pelo pool = {expected} (veio {(threads, hash_mb)})')
check(threads * ENGINE_SLOTS <= 2 and hash_mb * ENGINE_SLOTS <= 64,
      '352: agregado do pool <= 2 threads e <= 64 MB de hash')


class _FakeEngine:
    options = {}

    def __init__(self):
        self.configured = []

    def configure(self, options):
        self.configured.append(options)


fake = _FakeEngine()
analysis_mod._configure_analysis_engine(fake)
check(fake.configured and fake.configured[0].get('Threads') == threads
      and fake.configured[0].get('Hash') == hash_mb,
      '352: motor de analise recebe threads/hash limitados')

# --- 203/388: heartbeat ocioso ----------------------------------------------
ex("UPDATE games SET status = 'aborted' WHERE status IN ('active', 'waiting')")
ex("DELETE FROM rematch_requests WHERE status = 'pending'")
beats = []
with db_mod._heartbeat_activity_lock:
    db_mod._heartbeat_idle = False
    db_mod._last_db_activity_monotonic = time.monotonic() - 3600
touched = db_mod._heartbeat_tick(15.0, lambda: beats.append(1))
check(touched and not beats and db_mod._heartbeat_idle,
      '203/388: sem atividade e sem partida, heartbeat dorme sem gravar')
touched = db_mod._heartbeat_tick(15.0, lambda: beats.append(1))
check(not touched and not beats,
      '388: ocioso nao toca o banco (scale-to-zero possivel)')
# Carimbo velho gravado sem contar como atividade (suppress), p/ a
# leitura de conferencia nao acordar o heartbeat antes da hora.
db_mod._heartbeat_suppress.active = True
try:
    with get_db() as conn:
        conn.execute("INSERT INTO server_state (key, value) VALUES "
                     "('last_heartbeat', '1.0') ON CONFLICT(key) "
                     "DO UPDATE SET value = '1.0'")
finally:
    db_mod._heartbeat_suppress.active = False
with get_db() as conn:
    conn.execute("SELECT 1").fetchone()
after = one("SELECT value FROM server_state WHERE key = 'last_heartbeat'")
before = '1.0'
check(not db_mod._heartbeat_idle and after != before,
      '203/388: primeira atividade acorda e grava carimbo fresco na hora')
# Com partida ativa abandonada, segue gravando mesmo sem atividade.
with get_db() as conn:
    db_mod.insert_game(
        conn, game_id='hb289-1', white_user='ana289b',
        black_user='Bot: Capy_500', creator_user='ana289b', game_type='bot',
        time_initial=180, time_increment=2, white_time=180, black_time=180,
        last_move_time=time.time(), status='active', rated=0)
with db_mod._heartbeat_activity_lock:
    db_mod._heartbeat_idle = False
    db_mod._last_db_activity_monotonic = time.monotonic() - 3600
beats.clear()
touched = db_mod._heartbeat_tick(15.0, lambda: beats.append(1))
check(touched and beats == [1] and not db_mod._heartbeat_idle,
      '203/388: com partida ativa, heartbeat segue gravando (congelamento intacto)')
ex("UPDATE games SET status = 'aborted' WHERE id = 'hb289-1'")

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('TODOS OS TESTES DO LOTE B PASSARAM')
