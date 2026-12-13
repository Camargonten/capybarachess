"""Beta 72: correções de backend (usuário/auth/banco).

Cobre, com banco descartável:
- boot duplo não apaga a calibração de conta nova nem resetada;
- reset de líder de clube transfere a liderança e não volta no boot;
- delete não deixa referência ao username em nenhuma tabela;
- mode/language em lista no matchmake clássico é 400 (não 500);
- promo unlock_all nunca deixa saldo negativo;
- avatar com dimensão gigante é recusado e EXIF do JPEG é removido;
- nome de ADMIN_USERS é reservado no cadastro e no nick gerado do Google;
- vínculo Google exige autenticação recente;
- Estudos: fast_ids subconjunto e teto de 300 IDs novos;
- invite_code de clube antigo é preenchido no boot;
- dados corrompidos (coins NULL, rating texto) não dão 500;
- limitadores em memória têm teto de chaves;
- pool PostgreSQL espera por conexão em vez de falhar na hora;
- APP_ENV=prod é produção e PORT inválido cai no padrão.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta72.db python3 tests/test_beta72_user.py
"""
import base64
import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ['ADMIN_USERS'] = 'chefao72'

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.constants import PROMO_CODES  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.security import InMemoryRateLimiter, LoginThrottle, limiter  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Teste#1234'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def make_user(name):
    limiter._requests.clear()
    client = app.test_client()
    response = client.post('/register', json={'username': name, 'password': PASSWORD})
    assert response.status_code == 200, (name, response.get_json())
    return client


def row(sql, params=()):
    with get_db() as conn:
        return conn.execute(sql, params).fetchone()


def scalar(sql, params=()):
    found = row(sql, params)
    return found[0] if found else None


# --- 1) Boot duplo não apaga calibração de conta nova/resetada -----------
nova = make_user('nova72')
check(scalar("SELECT calib2_games FROM users WHERE username = 'nova72'") == 0,
      'conta nova nasce com calib2_games = 0')
init_db()
init_db()
check(scalar("SELECT calib2_games FROM users WHERE username = 'nova72'") == 0
      and scalar("SELECT calib_base_rating FROM users WHERE username = 'nova72'") == 0,
      'boot duplo não pula a 2a calibração da conta nova')
limiter._requests.clear()
check(nova.post('/account/reset', json={
    'confirmation': 'RESET_ACCOUNT', 'password': PASSWORD}).status_code == 200,
    'reset da conta nova funciona')
init_db()
check(scalar("SELECT calib2_games FROM users WHERE username = 'nova72'") == 0,
      'boot após reset também não pula a calibração')

# --- 3) Reset de líder transfere liderança e não volta no boot -----------
lider = make_user('lider72')
with get_db() as conn:  # criar clube custa 600 moedas
    conn.execute("UPDATE users SET coins = 5000 WHERE username = 'lider72'")
vice = make_user('vice72')
membro = make_user('membro72')
limiter._requests.clear()
club_id = lider.post('/clubs/create', json={'name': 'Clube Beta 72'}).get_json()['club_id']
assert vice.post('/clubs/join', json={'club_id': club_id}).status_code == 200
assert membro.post('/clubs/join', json={'club_id': club_id}).status_code == 200
limiter._requests.clear()
assert lider.post(f'/clubs/{club_id}/members/role',
                  json={'username': 'vice72', 'role': 'vice'}).status_code == 200
limiter._requests.clear()
check(lider.post('/account/reset', json={
    'confirmation': 'RESET_ACCOUNT', 'password': PASSWORD}).status_code == 200,
    'reset do líder funciona')
check(scalar("SELECT leader FROM clubs WHERE id = ?", (club_id,)) == 'vice72',
      'liderança passou para o vice no reset')
check(scalar("SELECT COUNT(*) FROM club_members WHERE club_id = ? AND username = 'lider72'",
             (club_id,)) == 0, 'líder resetado saiu dos membros')
check(scalar("SELECT member_count FROM clubs WHERE id = ?", (club_id,)) == 2,
      'member_count recalculado após o reset do líder')
init_db()
check(scalar("SELECT leader FROM clubs WHERE id = ?", (club_id,)) == 'vice72'
      and scalar("SELECT COUNT(*) FROM club_members WHERE club_id = ? AND username = 'lider72'",
                 (club_id,)) == 0,
      'boot não reinsere o líder resetado no clube')

# --- 4) Delete sem referências ao username --------------------------------
apaga = make_user('apaga72')
outro = make_user('outro72')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000 WHERE username IN ('apaga72', 'outro72')")
limiter._requests.clear()
led_club = apaga.post('/clubs/create', json={'name': 'Clube do Apaga'}).get_json()['club_id']
other_club = outro.post('/clubs/create', json={'name': 'Clube do Outro'}).get_json()['club_id']
assert outro.post('/clubs/join', json={'club_id': led_club}).status_code == 200
assert apaga.post('/clubs/join', json={'club_id': other_club}).status_code == 200
with get_db() as conn:
    conn.execute("UPDATE clubs SET founder = 'apaga72', featured_member = 'apaga72', "
                 "officer_notes = 'observar apaga72', watchlist = 'apaga72' WHERE id = ?",
                 (other_club,))
    conn.execute("INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, 'apaga72', 'role', 'x')",
                 (other_club,))
    conn.execute("INSERT INTO club_events (club_id, actor, kind, detail) VALUES (?, 'outro72', 'role', 'apaga72:vice')",
                 (other_club,))
    war = conn.execute(
        "INSERT INTO club_wars (club_a, club_b, created_by) VALUES (?, ?, 'apaga72')",
        (led_club, other_club))
    war_id = war.lastrowid
    conn.execute("INSERT INTO club_war_members (war_id, club_id, username) VALUES (?, ?, 'apaga72')",
                 (war_id, led_club))
    conn.execute("INSERT INTO club_war_games (war_id, game_id, white_user, black_user, winner) "
                 "VALUES (?, 'g72', 'apaga72', 'outro72', 'white')", (war_id,))
    conn.execute("INSERT INTO club_war_messages (war_id, club_id, sender, content) "
                 "VALUES (?, ?, 'apaga72', 'oi')", (war_id, led_club))
    poll = conn.execute("INSERT INTO club_polls (club_id, question, options, created_by) "
                        "VALUES (?, 'q?', '[]', 'apaga72')", (other_club,))
    conn.execute("INSERT INTO club_poll_votes (poll_id, username, option_index) VALUES (?, 'apaga72', 0)",
                 (poll.lastrowid,))
    event = conn.execute("INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) "
                         "VALUES (?, 'treino', '2027-01-01', 'apaga72')", (other_club,))
    conn.execute("INSERT INTO club_event_rsvps (event_id, username) VALUES (?, 'apaga72')",
                 (event.lastrowid,))
    conn.execute("INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, created_by) "
                 "VALUES (?, 'copa', '2027-01-01', '2027-01-02', 'apaga72')", (other_club,))
    conn.execute("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'apaga72', 'outro72')",
                 (other_club,))
    conn.execute("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'outro72', 'apaga72')",
                 (other_club,))
    conn.execute("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?, 'outro72', 'apaga72')",
                 (other_club,))
    conn.execute("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?, 'apaga72', 'outro72')",
                 (other_club,))
    conn.execute("INSERT INTO club_follows (club_id, username) VALUES (?, 'apaga72')", (other_club,))
    msg = conn.execute("INSERT INTO club_messages (club_id, sender, content) VALUES (?, 'apaga72', 'oi')",
                       (other_club,))
    conn.execute("INSERT INTO club_message_reactions (message_id, username) VALUES (?, 'outro72')",
                 (msg.lastrowid,))
    conn.execute("UPDATE clubs SET pinned_message_id = ? WHERE id = ?", (msg.lastrowid, other_club))
    conn.execute("INSERT INTO club_challenges (club_id, creator) VALUES (?, 'apaga72')", (other_club,))
    conn.execute("INSERT INTO games (id, white_user, black_user, creator_user, status, draw_offered_by) "
                 "VALUES ('g72hist', 'apaga72', 'outro72', 'apaga72', 'finished', 'apaga72')")
    conn.execute("INSERT INTO promo_redemptions (code, username) VALUES ('capybara123', 'apaga72')")
limiter._requests.clear()
check(apaga.post('/account/delete', json={
    'confirmation': 'apaga72', 'password': PASSWORD}).status_code == 200,
    'delete da conta funciona')
# Beta 141 (500#326): delete de líder com sucessor transfere o clube
# (outro72 era o único outro membro), como já fazia o reset; só apaga
# clube sem sucessor. A guerra entre os dois clubes sobrevive, sem
# referência a quem excluiu (conferido na varredura abaixo).
check(scalar("SELECT leader FROM clubs WHERE id = ?", (led_club,)) == 'outro72',
      'clube liderado foi transferido ao sucessor no delete')
check(scalar("SELECT role FROM club_members WHERE club_id = ? AND username = 'outro72'",
             (led_club,)) == 'leader',
      'sucessor virou leader em club_members no delete')
check(scalar("SELECT member_count FROM clubs WHERE id = ?", (led_club,)) == 1,
      'member_count recalculado após o delete do líder')
check(scalar("SELECT COUNT(*) FROM club_wars WHERE id = ?", (war_id,)) == 1,
      'guerra do clube transferido sobrevive ao delete')
leftover = []
with get_db() as conn:
    tables = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")]
    for table in tables:
        for column in conn.execute(f'PRAGMA table_info("{table}")').fetchall():
            found = conn.execute(
                f'SELECT COUNT(*) FROM "{table}" WHERE CAST("{column[1]}" AS TEXT) LIKE ?',
                ('%apaga72%',)).fetchone()[0]
            if found:
                leftover.append(f'{table}.{column[1]}')
check(not leftover, f'nenhuma tabela referencia o username excluído (sobrou: {leftover})')

# --- 8) Matchmake com tipo errado é 400 -----------------------------------
jogador = make_user('jogador72')
limiter._requests.clear()
check(jogador.post('/classic/matchmake', json={'mode': ['blitz']}).status_code == 400,
      'mode em lista no matchmake é 400')
check(jogador.post('/classic/matchmake', json={'language': ['pt']}).status_code == 400,
      'language em lista no matchmake é 400')

# --- 9) Promo unlock_all nunca negativa -----------------------------------
PROMO_CODES['beta72neg'] = {'type': 'unlock_all', 'set_coins': -500,
                            'description': 'teste'}
try:
    limiter._requests.clear()
    response = jogador.post('/redeem_promo', json={'code': 'beta72neg'})
    check(response.status_code == 200 and response.get_json().get('coins') == 0,
          'promo unlock_all com alvo negativo para em 0')
    check(scalar("SELECT coins FROM users WHERE username = 'jogador72'") == 0,
          'saldo gravado não ficou negativo')
finally:
    del PROMO_CODES['beta72neg']

# --- 14) Avatar: dimensão gigante recusada, EXIF removido -----------------
giant_png = (b'\x89PNG\r\n\x1a\n' + (13).to_bytes(4, 'big') + b'IHDR'
             + (5000).to_bytes(4, 'big') + (10).to_bytes(4, 'big')
             + b'\x08\x06\x00\x00\x00' + b'\x00\x00\x00\x00')
limiter._requests.clear()
check(jogador.post('/profile/avatar', json={
    'avatar': 'data:image/png;base64,' + base64.b64encode(giant_png).decode()
}).status_code == 400, 'avatar PNG 5000px é recusado')
exif_segment = b'Exif\x00\x00' + b'GPSDATA'
# Beta 228: JPEG de verdade (Pillow) com o APP1 EXIF costurado — a
# fixture sintetica antiga so passava na validacao estrutural e a
# decodificacao real da Beta 228 a recusaria (scan de lixo).
from PIL import Image as _PILImage72
import io as _io72
_buf72 = _io72.BytesIO()
_PILImage72.new('RGB', (2, 2), (200, 30, 30)).save(_buf72, 'JPEG')
_jpeg_real72 = _buf72.getvalue()
jpeg = (_jpeg_real72[:2]
        + b'\xff\xe1' + (len(exif_segment) + 2).to_bytes(2, 'big') + exif_segment
        + _jpeg_real72[2:])
limiter._requests.clear()
response = jogador.post('/profile/avatar', json={
    'avatar': 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode()})
saved = base64.b64decode(response.get_json()['avatar'].split(',', 1)[1]) \
    if response.status_code == 200 else b''
check(response.status_code == 200 and b'Exif' not in saved and b'GPSDATA' not in saved,
      'avatar JPEG aceito sem o segmento EXIF')

# --- 15) ADMIN_USERS reservado ---------------------------------------------
limiter._requests.clear()
check(app.test_client().post('/register', json={
    'username': 'chefao72', 'password': PASSWORD}).status_code == 400,
    'cadastro com nome de ADMIN_USERS é recusado')
google = xadrez.oauth.google


def google_callback(client):
    # Beta 137 (500#66): semeia a intencao que /auth/google grava
    # antes de sair p/ o Google (login deslogado / link logado).
    with client.session_transaction() as sess:
        current = sess.get('username')
        sess['google_intent'] = {
            'intent': 'link' if current else 'login',
            'username': current or None,
            'issued_at': time.time(),
        }
    return client.get('/auth/google/callback')
google.authorize_access_token = lambda: {"userinfo": {
    "sub": "g-72-admin", "email": "chefao@example.com",
    "email_verified": True, "name": "Chefao72"}}
limiter._requests.clear()
google_callback(app.test_client())
generated = scalar("SELECT username FROM users WHERE google_sub = 'g-72-admin'")
check(generated and generated.lower() != 'chefao72',
      f'nick gerado do Google respeita reservado (veio {generated})')

google.authorize_access_token = lambda: {"userinfo": {
    "sub": "g-72-guest", "email": "convidado@example.com",
    "email_verified": True, "name": "Convidado_teste"}}
limiter._requests.clear()
google_callback(app.test_client())
generated = scalar("SELECT username FROM users WHERE google_sub = 'g-72-guest'")
check(generated and not generated.lower().startswith('convidado_'),
      f'nick gerado do Google evita prefixo reservado (veio {generated})')

# --- 7) Vínculo Google exige autenticação recente --------------------------
vinculo = make_user('vinculo72')
with vinculo.session_transaction() as flask_session:
    flask_session['auth_time'] = time.time() - 3600
    # Beta 137 (500#71): metodo valido p/ isolar a recencia (o 403
    # aqui tem de vir da sessao antiga, nao do metodo).
    flask_session['auth_method'] = 'password'
google.authorize_access_token = lambda: {"userinfo": {
    "sub": "g-72-link", "email": "vinculo@example.com",
    "email_verified": True, "name": "Vinculo"}}
limiter._requests.clear()
response = google_callback(vinculo)
check(response.status_code == 403
      and not scalar("SELECT google_sub FROM users WHERE username = 'vinculo72'"),
      'vincular Google com sessão antiga é 403')
limiter._requests.clear()
vinculo.post('/logout')
limiter._requests.clear()
assert vinculo.post('/login', json={
    'username': 'vinculo72', 'password': PASSWORD}).status_code == 200
limiter._requests.clear()
response = google_callback(vinculo)
check(response.status_code == 302
      and scalar("SELECT google_sub FROM users WHERE username = 'vinculo72'") == 'g-72-link',
      'vincular Google logo após entrar funciona')

# --- 20) Estudos: fast subconjunto e teto de novos -------------------------
estudos = make_user('estudos72')
from blueprints.user import _study_puzzle_themes  # noqa: E402
all_ids = sorted(_study_puzzle_themes())
limiter._requests.clear()
response = estudos.post('/studies/progress', json={
    'solved_ids': [], 'fast_ids': all_ids[:5]})
check(response.status_code == 200
      and scalar("SELECT COUNT(*) FROM study_solved WHERE username = 'estudos72'") == 0,
      'fast_ids sem solved correspondente não conta')
limiter._requests.clear()
check(estudos.post('/studies/progress', json={
    'solved_ids': all_ids[:301]}).status_code == 400,
    'mais de 300 IDs novos numa sincronização é 400')
limiter._requests.clear()
response = estudos.post('/studies/progress', json={
    'solved_ids': all_ids[:10], 'fast_ids': all_ids[:3]})
check(response.status_code == 200
      and scalar("SELECT COUNT(*) FROM study_solved WHERE username = 'estudos72' "
                 "AND theme = 'study_fast'") == 3,
      'fast_ids subconjunto dos solved conta normalmente')
limiter._requests.clear()
check(estudos.post('/studies/progress', json={
    'solved_ids': all_ids[:10]}).status_code == 200,
    'ressincronizar já gravados segue permitido')

# --- 18) invite_code de clube antigo ---------------------------------------
with get_db() as conn:
    old_club = conn.execute(
        "INSERT INTO clubs (name, leader, member_count, invite_code) "
        "VALUES ('Clube Antigo 72', 'outro72', 1, NULL)").lastrowid
init_db()
invite_code = scalar("SELECT invite_code FROM clubs WHERE id = ?", (old_club,))
check(invite_code and len(invite_code) == 10
      and all(c in '0123456789ABCDEF' for c in invite_code),  # Beta 87 (B1): backfill agora gera maiúsculo, como os códigos novos
      f'clube antigo ganhou invite_code de 10 hex (veio {invite_code})')

# --- 13) Dados corrompidos não dão 500 --------------------------------------
corrompido = make_user('corrompido72')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = NULL, rating = 'abc', auth_version = 'xyz' "
                 "WHERE username = 'corrompido72'")
limiter._requests.clear()
check(corrompido.post('/purchase', json={'item': 'banner_pawn'}).status_code == 400,
      'compra com coins NULL é 400, não 500')
check(corrompido.get('/missions').status_code == 200,
      'missões com rating texto respondem 200')
check(corrompido.get('/auth/me').status_code in (200, 401),
      'auth/me com auth_version texto não é 500')

# --- 11) Limitadores com teto de chaves -------------------------------------
small_limiter = InMemoryRateLimiter()
small_limiter.MAX_KEYS = 10
for index in range(50):
    small_limiter.is_allowed(f'chave-{index}', 5, 60)
check(len(small_limiter._requests) <= 10,
      f'rate limiter respeita o teto de chaves ({len(small_limiter._requests)})')
small_throttle = LoginThrottle()
small_throttle.MAX_KEYS = 10
for index in range(50):
    small_throttle.record_failure('127.0.0.1', f'usuario-{index}')
check(len(small_throttle._failures) <= 10,
      f'login throttle respeita o teto de chaves ({len(small_throttle._failures)})')

# --- 6) Pool PG espera por conexão ------------------------------------------
import psycopg2.extensions  # noqa: E402
from core.db_postgres import PostgresPool  # noqa: E402


class _FakeRaw:
    closed = False
    status = psycopg2.extensions.STATUS_READY


class _FakePool:
    def __init__(self, raw):
        self.raw = raw

    def getconn(self):
        return self.raw

    def putconn(self, raw, close=False):
        pass


pool = object.__new__(PostgresPool)
raw = _FakeRaw()
pool._pool = _FakePool(raw)
pool._last_used = {id(raw): time.time()}
pool._max_connections = 1
pool._slots = threading.BoundedSemaphore(1)
first = pool.acquire()
acquired = []
waiter = threading.Thread(target=lambda: acquired.append(pool.acquire()))
waiter.start()
time.sleep(0.3)
check(waiter.is_alive() and not acquired,
      'pool esgotado faz acquire esperar em vez de falhar na hora')
first.close()
waiter.join(timeout=5)
check(len(acquired) == 1, 'acquire em espera recebe a conexão liberada')
if acquired:
    acquired[0].close()

# --- 16) APP_ENV=prod e PORT inválido ---------------------------------------
env = {k: v for k, v in os.environ.items()
       if k not in ('DATABASE_URL', 'SECRET_KEY', 'APP_ENV', 'PORT')}
env['APP_ENV'] = 'prod'
result = subprocess.run(
    [sys.executable, '-c', 'import core.config'], cwd=BASE_DIR, env=env,
    capture_output=True, text=True)
check(result.returncode != 0 and 'SECRET_KEY' in result.stderr,
      "APP_ENV=prod ativa as guardas de produção")
env = {k: v for k, v in os.environ.items()
       if k not in ('DATABASE_URL', 'APP_ENV')}
env['PORT'] = 'nao-e-numero'
result = subprocess.run(
    [sys.executable, '-c', 'from core.config import PORT; print(PORT)'],
    cwd=BASE_DIR, env=env, capture_output=True, text=True)
check(result.returncode == 0 and result.stdout.strip() == '5000',
      'PORT inválido cai no padrão 5000')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('Beta 72: todos os checks passaram.')
