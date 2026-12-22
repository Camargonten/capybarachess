"""Beta 349: titulos sem teto diario + badges vermelhos.

Prova em banco descartavel:
- 3 vitorias limpas no mesmo dia liberam o titulo (mate no /move,
  timeout no /claim_timeout e bandeira antiga do bot no /move);
- 2 limpas seguem 2/3; assistida/curta/adulterada/ativa/abortada/
  bot_number divergente nao contam (progresso = concessao);
- Bermuda classico 31-41 grava bot_seal e conta; lenda/bonus nao;
- backfill idempotente (2x), sem duplicar selo/pentacoin, sem
  conceder p/ excluida/reiniciada/MD/RF;
- badge separado missao/diaria/diploma/presente/titulo, diploma
  fora de Missoes, claimable = Coletar tudo, visto no servidor;
- contrato do front (desktop/abas/sino/Mais/folha, poll 12 s,
  logout/troca zerando) e frases i18n nos 10 idiomas.

DATABASE_PATH=/tmp/beta349titulos.db python3 tests/test_beta349_titulos_badges.py
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.constants import MISSION_DEFINITIONS  # noqa: E402
from core.daily_missions import daily_definitions, server_today  # noqa: E402
from core.db import get_db  # noqa: E402
from core.seals import award_bot_seal_if_earned, backfill_earned_seals  # noqa: E402
from core.security import limiter  # noqa: E402
import blueprints.game as game_module  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-teste-349'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


def register(username):
    c = client()
    r = c.post('/register', json={'username': username, 'password': PASSWORD})
    assert r.status_code == 200, (username, r.status_code, r.get_json())
    limiter._requests.clear()
    return c


def sql(statement, params=()):
    with get_db() as conn:
        return conn.execute(statement, params).fetchall()


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


MOVES = ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6', 'b5a4', 'g8f6',
         'e1g1', 'f8e7']
_board = chess.Board()
for _uci in MOVES:
    _board.push_uci(_uci)
HISTORY = json.dumps([{'uci': u} for u in MOVES])
FEN = _board.fen()
_seq = [0]


def win(username, seal='C', bot_number=1, **extra):
    _seq[0] += 1
    cols = {
        'id': f't349-{_seq[0]}', 'white_user': username,
        'black_user': 'Bot: Teste', 'creator_user': username,
        'game_type': 'bot', 'status': 'resigned', 'winner': 'white',
        'history': HISTORY, 'fen': FEN, 'bot_number': bot_number,
        'bot_seal': seal, 'classic_mode': '', 'classic_bot_number': 0,
        'restored': 0, 'assisted': 0,
    }
    cols.update(extra)
    names = ', '.join(cols)
    marks = ', '.join('?' for _ in cols)
    sql(f"INSERT INTO games ({names}) VALUES ({marks})", tuple(cols.values()))
    return cols['id']


def badge(c):
    limiter._requests.clear()
    r = c.get('/missions?badge=1')
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()


def progress(c):
    limiter._requests.clear()
    r = c.get('/achievements')
    assert r.status_code == 200, (r.status_code, r.get_json())
    return r.get_json()


def has_seal(username, seal):
    return one("SELECT seen_at FROM achievements WHERE username = ? AND seal = ?",
               (username, seal))


# --- 2/3 continua 2/3; 3a no mesmo dia (mate real no /move) libera ---
ana = register('ana349')
win('ana349'); win('ana349')
data = progress(ana)
check(data['seal_progress'].get('C') == 2 and 'C' not in data['seals'],
      '2 limpas hoje: progresso 2/3, sem selo')
check(badge(ana)['seals_unseen'] == 0, 'badge titulo apagado com 2/3')
script = iter(['f2f3', 'g2g4'])
game_module.get_bot_move_fide = lambda board, rating, remaining_time=None: (next(script), 1)
limiter._requests.clear()
created = ana.post('/game/create', json={
    'mode': 'bot', 'color': 'black', 'time_control': '180,2',
    'bot_number': 1, 'bot_rating': 500, 'rated': False}).get_json()
ana.post(f"/game/{created['game_id']}/move", json={'move': 'e7e5'})
result = ana.post(f"/game/{created['game_id']}/move", json={'move': 'd8h4'}).get_json()
check(result.get('status') == 'checkmate' and result.get('winner') == 'black',
      'mate real curto no /move encerra a partida')
row = has_seal('ana349', 'C')
check(row is not None and row['seen_at'] is None,
      '3a limpa no mesmo dia concede selo nao visto')
check(badge(ana)['seals_unseen'] == 1, 'badge titulo acende (1)')
data = progress(ana)
check('C' in data['seals'], 'aba Titulos mostra o selo')
limiter._requests.clear()
r = ana.post('/achievements/titles/seen', json={})
check(r.status_code == 200 and badge(ana)['seals_unseen'] == 0,
      'abrir Titulos marca visto no servidor e badge apaga')
limiter._requests.clear()
ana.post('/achievements/titles/seen', json={})
check(badge(ana)['seals_unseen'] == 0, 'marcar visto de novo e idempotente')

# --- anti-farm intacto: progresso nao infla ---
bia = register('bia349')
win('bia349'); win('bia349')
win('bia349', assisted=1)
win('bia349', restored=1)
win('bia349', status='active')
win('bia349', status='aborted')
win('bia349', bot_number=7)
win('bia349', history=json.dumps([{'uci': 'e2e4'}]),
    fen='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1',
    status='timeout')
win('bia349', fen='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2')
win('bia349', winner='draw')
data = progress(bia)
check(data['seal_progress'].get('C') == 2 and 'C' not in data['seals'],
      'assistida/restaurada/ativa/abortada/curta/adulterada/divergente/empate fora: 2/3')
with get_db() as conn:
    check(award_bot_seal_if_earned(conn, 'bia349', 'C') is False,
          'concessao concorda com progresso (sem selo)')
    check(award_bot_seal_if_earned(conn, 'bia349', 'MD') is False
          and award_bot_seal_if_earned(conn, 'bia349', 'RF') is False,
          'MD/RF sem premiacao')

# --- timeout no /claim_timeout como 3a vitoria ---
caio = register('caio349')
win('caio349'); win('caio349')
gid = win('caio349', status='active', winner='', black_time=0,
          white_time=180, time_initial=180, time_increment=2, turn='w',
          last_move_time=time.time())
limiter._requests.clear()
r = caio.post(f'/game/{gid}/claim_timeout', json={})
check(r.status_code == 200 and r.get_json().get('winner') == 'white',
      f"claim_timeout liquida vitoria ({r.status_code} {r.get_json()})")
check(has_seal('caio349', 'C') is not None,
      '3a limpa por timeout no mesmo dia concede')

# --- buraco /move: bandeira antiga do bot como 3a vitoria ---
duda = register('duda349')
win('duda349'); win('duda349')
gid = win('duda349', status='active', winner='', black_time=0,
          white_time=180, time_initial=180, time_increment=2, turn='w',
          last_move_time=time.time())
limiter._requests.clear()
r = duda.post(f'/game/{gid}/move', json={'move': 'd2d4'})
check(r.status_code == 200 and r.get_json().get('winner') == 'white',
      f"/move com bandeira antiga do bot liquida ({r.status_code} {r.get_json()})")
check(has_seal('duda349', 'C') is not None,
      'buraco fechado: selo concede no /move da bandeira antiga')

# --- Bermuda conta (criacao + antigo sem bot_seal) ---
from blueprints.user import ensure_classic_profile  # noqa: E402
eva = register('eva349')
ensure_classic_profile('eva349')
limiter._requests.clear()
r = eva.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 31, 'bot_rating': 500, 'classic_mode': 'blitz',
    'rated': False})
check(r.status_code == 200, f"Bermuda oficial cria ({r.status_code} {r.get_json()})")
row = one("SELECT bot_seal, bot_number, classic_bot_number, classic_mode "
          "FROM games WHERE id = ?", (r.get_json()['game_id'],))
check(row['bot_seal'] == 'C' and row['bot_number'] == 31
      and row['classic_bot_number'] == 31 and row['classic_mode'] == 'blitz',
      'Bermuda 31 grava bot_seal C mantendo numero classico')
limiter._requests.clear()
r = eva.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 5, 'bot_rating': 500, 'classic_mode': 'blitz',
    'rated': False})
if r.status_code == 200:
    row = one("SELECT bot_seal FROM games WHERE id = ?",
              (r.get_json()['game_id'],))
    check(row['bot_seal'] == '', 'lenda Bermuda segue sem selo')
win('eva349', seal='', bot_number=31, classic_mode='blitz', classic_bot_number=31)
win('eva349', seal='', bot_number=31, classic_mode='rapid', classic_bot_number=31)
win('eva349', seal='C', bot_number=31, classic_mode='blitz', classic_bot_number=31)
data = progress(eva)
check(data['seal_progress'].get('C') == 3,
      'Bermuda antigo sem bot_seal conta no progresso (3/3)')

# --- backfill: antigo 3+, idempotente, sem duplicar pentacoin ---
fabi = register('fabi349')
for _ in range(3):
    win('fabi349', seal='ST', bot_number=11)
gabi = register('gabi349')
for _ in range(3):
    win('gabi349', seal='SP', bot_number=10)
sql("INSERT INTO achievements (username, seal, seen_at) "
    "VALUES ('gabi349', 'SP', CURRENT_TIMESTAMP)")
sql("INSERT INTO pentacoin_grants (username, grant_key, amount) "
    "VALUES ('gabi349', 'seal_super_gm', 2)")
sql("UPDATE users SET pentacoins = 2 WHERE username = 'gabi349'")
for _ in range(3):
    win('excluida349', seal='C', bot_number=1)
helo = register('helo349')
for _ in range(3):
    win('helo349', seal='C', bot_number=1)
sql("INSERT INTO server_state (key, value) VALUES ('seal_reset:helo349', "
    "strftime('%Y-%m-%d %H:%M:%S', 'now') || '.000001')")
for _ in range(3):
    win('bia349', seal='MD', bot_number=0)
with get_db() as conn:
    granted = backfill_earned_seals(conn)
check(granted >= 2, f'backfill repara antigos ({granted} selos)')
row = has_seal('fabi349', 'ST')
check(row is not None and row['seen_at'] is None,
      'antigo 3+ mesmo dia recebe selo nao visto no backfill')
check(one("SELECT pentacoins FROM users WHERE username = 'fabi349'")['pentacoins'] == 3,
      'pentacoin ST +3 uma vez')
check(badge(fabi)['seals_unseen'] == 1, 'badge do reparado acende')
check(has_seal('eva349', 'C') is not None, 'backfill concede Bermuda antigo')
check(has_seal('excluida349', 'C') is None, 'conta excluida nao recebe')
check(has_seal('helo349', 'C') is None, 'conta reiniciada nao ressuscita titulo')
check(has_seal('bia349', 'MD') is None, 'MD nao entra no backfill')
with get_db() as conn:
    granted2 = backfill_earned_seals(conn)
check(granted2 == 0, f'backfill 2a vez idempotente ({granted2} novos)')
check(one("SELECT pentacoins FROM users WHERE username = 'fabi349'")['pentacoins'] == 3
      and one("SELECT pentacoins FROM users WHERE username = 'gabi349'")['pentacoins'] == 2
      and len(sql("SELECT 1 FROM achievements WHERE username = 'gabi349' AND seal = 'SP'")) == 1,
      'ja tinha selo/pentacoin: nada duplica')
# boot seguinte nao revoga o reparado (Bermuda incluso)
from core.db import revoke_unearned_seals  # noqa: E402
with get_db() as conn:
    revoke_unearned_seals(conn)
check(has_seal('eva349', 'C') is not None and has_seal('fabi349', 'ST') is not None,
      'revoke do boot nao derruba selo reparado/Bermuda')

# --- boot: marcador + backfill uma vez so ---
leo = register('leo349')
for _ in range(4):
    win('leo349', seal='P', bot_number=2)
sql("DELETE FROM schema_migrations WHERE version = 'beta350_seal_backfill_v1'")
from core.db import init_db  # noqa: E402
init_db()
check(has_seal('leo349', 'P') is not None
      and one("SELECT 1 FROM schema_migrations "
              "WHERE version = 'beta350_seal_backfill_v1'") is not None,
      'boot repara antigo e grava marcador')
init_db()
check(len(sql("SELECT 1 FROM achievements WHERE username = 'leo349'")) == 1,
      'boot seguinte nao duplica nem revoga')

# --- badge separado: missao/diaria/diploma/presente/titulo ---
ivan = register('ivan349')
sql("UPDATE users SET rating = 1500 WHERE username = 'ivan349'")
for mission in MISSION_DEFINITIONS:
    sql("INSERT OR REPLACE INTO missions (username, mission_id, progress, completed, claimed) "
        "VALUES ('ivan349', ?, ?, 1, 1)", (mission.id, mission.target))
ready = MISSION_DEFINITIONS[0]
sql("UPDATE missions SET claimed = 0 WHERE username = 'ivan349' AND mission_id = ?",
    (ready.id,))
key, _event, target, _reward = daily_definitions()[0]
sql("INSERT OR REPLACE INTO daily_missions (username, day, mission_key, progress, claimed) "
    "VALUES ('ivan349', ?, ?, ?, 0)", (server_today().isoformat(), key, target))
sql("INSERT INTO gift_requests (sender, recipient, item_id, item_price, status) "
    "VALUES ('ana349', 'ivan349', 'banner_x', 100, 'pending')")
sql("INSERT INTO gift_requests (sender, recipient, item_id, item_price, status, created_at) "
    "VALUES ('ana349', 'ivan349', 'banner_x', 100, 'pending', datetime('now', '-8 days'))")
sql("INSERT INTO gift_requests (sender, recipient, item_id, item_price, status) "
    "VALUES ('bia349', 'ivan349', 'banner_x', 100, 'pending')")
sql("INSERT INTO user_blocks (blocker, blocked) VALUES ('ivan349', 'bia349')")
sql("INSERT INTO player_gifts (recipient, gift_type, amount, sent_by, status, expires_at) "
    "VALUES ('ivan349', 'camarcoins', 50, 'admin', 'pending', '')")
sql("INSERT INTO player_gifts (recipient, gift_type, amount, sent_by, status, expires_at) "
    "VALUES ('ivan349', 'camarcoins', 50, 'admin', 'pending', '2000-01-01 00:00:00')")
sql("INSERT INTO achievements (username, seal, seen_at) VALUES ('ivan349', 'C', NULL)")
b = badge(ivan)
check(b == {'claimable': 3, 'missions': 1, 'daily': 1, 'diplomas': 1,
            'gifts': 2, 'seals_unseen': 1},
      f'badge separado 1 de cada tipo, expirado/bloqueado fora ({b})')
juca = register('juca349')
b2 = badge(juca)
check(b2['gifts'] == 0 and b2['seals_unseen'] == 0 and b2['diplomas'] == 0,
      f'outra conta nao vaza badge ({b2})')
# resgatar diploma apaga so o diploma; de novo nao duplica
coins_before = one("SELECT coins FROM users WHERE username = 'ivan349'")['coins']
limiter._requests.clear()
r = ivan.post('/achievements/diplomas/claim', json={'key': 'rating_1500'})
check(r.status_code == 200, f"diploma resgata ({r.status_code})")
b = badge(ivan)
check(b['diplomas'] == 0 and b['claimable'] == 2 and b['missions'] == 1,
      f'badge diploma apaga, missao/diaria ficam ({b})')
limiter._requests.clear()
r = ivan.post('/achievements/diplomas/claim', json={'key': 'rating_1500'})
coins_after = one("SELECT coins FROM users WHERE username = 'ivan349'")['coins']
check(r.status_code == 409 and coins_after > coins_before
      and badge(ivan)['diplomas'] == 0,
      'diploma ja resgatado nao duplica')

# --- traducao Postgres das queries novas ---
from core.db_postgres import translate_sql  # noqa: E402
for label, query in [
    ('insert selo', "INSERT OR IGNORE INTO achievements (username, seal, seen_at) VALUES (?, ?, NULL)"),
    ('visto', "UPDATE achievements SET seen_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND seen_at IS NULL"),
    ('presente amigo', "SELECT COUNT(*) FROM gift_requests WHERE CAST(recipient AS TEXT) = ? AND CAST(created_at AS TEXT) >= datetime('now', '-7 days')"),
    ('presente admin', "SELECT COUNT(*) FROM player_gifts WHERE CAST(expires_at AS TEXT) >= strftime('%Y-%m-%d %H:%M:%S', 'now')"),
    ('pragma seen_at', "PRAGMA table_info(achievements)"),
]:
    translated = translate_sql(query).sql
    check('?' not in translated, f'Postgres traduz {label}')

# --- contrato do front ---
html = open(os.path.join(BASE_DIR, 'templates/index.html/index.html'),
            encoding='utf-8').read()
beta_js = open(os.path.join(BASE_DIR, 'static/capybara-beta.js'),
               encoding='utf-8').read()
for badge_id in ['menu-missions-badge', 'menu-achievements-badge',
                 'achievements-tab-titles-badge',
                 'achievements-tab-diplomas-badge',
                 'notifications-count', 'notifications-gifts-badge']:
    check(f'id="{badge_id}"' in html or f'id=\\"{badge_id}\\"' in html
          or badge_id in html, f'badge no HTML: {badge_id}')
for badge_id in ['beta-more-badge', 'beta-more-missions-badge',
                 'beta-more-achievements-badge']:
    check(badge_id in beta_js, f'badge mobile: {badge_id}')
check('function paintBadges' in html
      and "paintBadge('beta-more-badge', missions + achievementsCount" in html,
      'Mais soma missoes+conquistas numa pintura so')
check('capybara-seen-achievements' not in html.split('clearUserLocalData')[0]
      or 'loadSeenAchievements' not in html,
      'visto nao mora mais no localStorage')
check(html.count('setInterval(() => { if (document.hidden) return; '
                 'refreshNotifications(); refreshMenuBadges(); }, 12000)') == 1,
      'poll segue 12 s, sem request novo de polling')
check('badgeState = { missions: 0, daily: 0, diplomas: 0, gifts: 0, seals_unseen: 0 }' in html
      and 'lastMissionsClaimable = null' in html,
      'logout/troca zera badge e cache')
check('.menu-badge { position: absolute;' in html,
      'badge absoluto nao empurra layout')
note = ('Vitória limpa: sem dica, sem voltar lance e em partida de verdade. '
        'Três vitórias limpas contra o mesmo bot, em qualquer dia, liberam o título.')
check(note in html, 'regra do titulo explicada na aba')
for lang in ['en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar']:
    text = open(os.path.join(BASE_DIR, f'static/i18n/{lang}.js'),
                encoding='utf-8').read()
    check(note in text and '{n} pendentes' in text and '"Presentes"' in text,
          f'frases novas em {lang}')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 349 (titulos/badges) verde.')
