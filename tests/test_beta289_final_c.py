"""Beta 289 FINAL (Lote C + fila Kids/ABC + MELHORIAS_300 seguros).

Prova, em banco descartavel:
- 500#120 fila ranqueada so aceita ritmo pronto (custom obscuro nao
  e canal privado de contas combinadas); vaga legada custom nao pareia.
- 500#127 selo: no maximo 2 vitorias contadas por dia (analise
  externa e indetectavel; o farm nao fecha o selo numa sessao).
- 500#275 desafio de clube: ranqueado so em ritmo pronto e ate 3
  partidas do par/dia; depois nasce amistoso, sem recusar o jogo.
- 500#312 guerra amistosa nao paga XP nem trofeu (e nao consome a
  janela da guerra valendo).
- 500#335 Estudos: teto diario de IDs novos (400) e de ':fast' (150).
- 500#339 Bermuda: bot sorteado nunca mais de 400 abaixo do jogador.
- 500#500 fatias: precache de ensino no SW, manifest lang/dir/
  orientation, alvos >= 44px no CSS de ensino, IDs de contrato
  Kids/ABC no template.
- Fila Kids/ABC: alinhamento igual ao online (100% + offset por
  peca), narracao no ABC nos 11 idiomas com voz/ritmo do Kids,
  progresso sincronizado na conta com whitelist, auditoria de
  rolagem (carga assincrona e proposta de empate nao rolam a tela).
- 300#137 parcial (leitura de Estudos escopada), 300#182 (porque da
  copia do motor documentado), 300#300 parcial (estrutural Kids/ABC).

DATABASE_PATH=/tmp/beta294c.db python3 tests/test_beta289_final_c.py
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.constants import OFFICIAL_BOTS  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-forte-289c'


def read(*parts):
    return open(os.path.join(BASE_DIR, *parts), encoding='utf-8').read()


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


def register(c, username, google=False):
    r = c.post('/register', json={'username': username, 'password': PASSWORD})
    assert r.status_code == 200, (username, r.status_code, r.get_json())
    if google:
        with get_db() as conn:
            conn.execute("UPDATE users SET google_sub = ? WHERE username = ?",
                         (f'google-{username}', username))
    limiter._requests.clear()
    return c


def sql(statement, params=()):
    with get_db() as conn:
        return conn.execute(statement, params).fetchall()


def one(statement, params=()):
    rows = sql(statement, params)
    return rows[0] if rows else None


# --- 500#120: fila ranqueada so ritmo pronto -------------------------------
ana = register(client(), 'ana289c', google=True)
r = ana.post('/matchmaking/ranked/join', json={'time_control': '173,7'})
check(r.status_code == 400, f'120: ritmo custom obscuro recusado na fila ({r.status_code})')
r = ana.post('/matchmaking/ranked/join', json={'time_control': '180,2'})
check(r.status_code == 200, f'120: ritmo pronto entra na fila ({r.status_code})')
ana.post('/matchmaking/ranked/leave', json={})
# Vaga legada custom nao e candidata (helper unico de pareamento).
from blueprints.game import _find_ranked_queue_candidate  # noqa: E402
with get_db() as conn:
    conn.execute("INSERT INTO user_presence (username, last_seen_at) "
                 "VALUES ('ana289c', CURRENT_TIMESTAMP) "
                 "ON CONFLICT(username) DO UPDATE SET last_seen_at = CURRENT_TIMESTAMP")
    conn.execute("DELETE FROM ranked_queue WHERE username = 'ana289c'")
    conn.execute(
        "INSERT INTO ranked_queue (username, rating, min_rating, max_rating, "
        "time_control, status, queued_at, heartbeat_at, allow_other_time_control) "
        "VALUES ('ana289c', 400, 0, 2147483647, '173,7', 'waiting', "
        "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 1)")
    cand = _find_ranked_queue_candidate(
        conn, 'outro289c', '180,2', 0, 2147483647, 400,
        allow_cross_time_control=True)
check(cand is None, '120: vaga legada custom nao pareia nem pelo cruzado')
sql("DELETE FROM ranked_queue WHERE username = 'ana289c'")

# --- 500#127: selo max 2 vitorias contadas/dia -----------------------------
from blueprints.game import award_bot_seal_if_earned  # noqa: E402
bot_number, _name, _rating, seal = OFFICIAL_BOTS[0]
moves = ['e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6', 'b5a4', 'g8f6',
         'e1g1', 'f8e7']
board = chess.Board()
for uci in moves:
    board.push_uci(uci)
history = json.dumps([{'uci': u} for u in moves])
for i in range(3):
    sql("INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, history, fen, bot_number, bot_seal) "
        "VALUES (?, 'ana289c', 'Bot:289', 'ana289c', 'bot', 'resigned', "
        "'white', ?, ?, ?, ?)",
        (f'seal289-{i}', history, board.fen(), bot_number, seal))
with get_db() as conn:
    earned = award_bot_seal_if_earned(conn, 'ana289c', seal)
check(earned is False, '127: 3 vitorias no mesmo dia nao fecham o selo (teto 2/dia)')
sql("UPDATE games SET updated_at = datetime('now', '-1 day') WHERE id = 'seal289-2'")
with get_db() as conn:
    earned = award_bot_seal_if_earned(conn, 'ana289c', seal)
check(earned is True, '127: vitoria em outro dia completa o selo')

# --- 500#275: desafio de clube ranqueado com teto do par -------------------
bia = register(client(), 'bia289c', google=True)
sql("INSERT INTO clubs (id, name, leader) VALUES (28901, 'Clube289C', 'ana289c')")
sql("INSERT INTO club_members (club_id, username, role) VALUES "
    "(28901, 'ana289c', 'leader'), (28901, 'bia289c', 'member')")


def club_game(creator_client, accepter_client, time_control, mode):
    limiter._requests.clear()
    r = creator_client.post('/clubs/28901/challenge',
                            json={'time_control': time_control, 'mode': mode})
    assert r.status_code == 200, (r.status_code, r.get_json())
    cid = r.get_json()['challenge_id']
    limiter._requests.clear()
    r = accepter_client.post('/clubs/28901/accept_challenge',
                             json={'challenge_id': cid})
    assert r.status_code == 200, (r.status_code, r.get_json())
    gid = r.get_json()['game_id']
    row = one("SELECT rated FROM games WHERE id = ?", (gid,))
    sql("UPDATE games SET status = 'resigned', winner = 'white' WHERE id = ?",
        (gid,))
    return row['rated']


rated_flags = [club_game(ana, bia, '180,2', 'blitz') for _ in range(4)]
check(rated_flags == [1, 1, 1, 0],
      f'275: 3 ranqueadas do par/dia, 4a amistosa ({rated_flags})')
# Beta 292 (regra do Gabriel): personalizado so em convite direto/link;
# clube recusa criar com ritmo custom (antes nascia amistoso).
limiter._requests.clear()
r = ana.post('/clubs/28901/challenge',
             json={'time_control': '173,7', 'mode': 'blitz'})
check(r.status_code == 400,
      f'292: ritmo custom no clube recusado ({r.status_code})')

# --- 500#312: amistoso sem XP/trofeu ---------------------------------------
from blueprints.social import _club_finish_war  # noqa: E402
sql("INSERT INTO clubs (id, name, leader, xp, trophies) VALUES "
    "(28902, 'Clube289A', 'ana289c', 0, 0), (28903, 'Clube289B', 'bia289c', 0, 0)")


def finish_war(war_id, friendly):
    sql("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
        "created_by, starts_at, ends_at) VALUES (?, 28902, 28903, 'active', "
        "?, 'ana289c', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        (war_id, friendly))
    sql("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, "
        "white_user, black_user, winner) VALUES (?, ?, 1, 0, 'ana289c', "
        "'bia289c', 'white'), (?, ?, 0, 1, 'bia289c', 'ana289c', 'white'), "
        "(?, ?, 1, 0, 'ana289c', 'bia289c', 'white')",
        (war_id, f'w{war_id}a', war_id, f'w{war_id}b', war_id, f'w{war_id}c'))
    with get_db() as conn:
        war = conn.execute("SELECT * FROM club_wars WHERE id = ?",
                           (war_id,)).fetchone()
        assert _club_finish_war(conn, war, 28902)


finish_war(28911, friendly=1)
row = one("SELECT xp, trophies FROM clubs WHERE id = 28902")
check(row['xp'] == 0 and row['trophies'] == 0,
      f"312: amistoso nao paga XP nem trofeu (xp={row['xp']})")
finish_war(28912, friendly=0)
row_a = one("SELECT xp, trophies FROM clubs WHERE id = 28902")
row_b = one("SELECT xp FROM clubs WHERE id = 28903")
check(row_a['xp'] == 50 and row_a['trophies'] == 1 and row_b['xp'] == 20,
      '312: guerra valendo paga XP/trofeu e amistoso nao consome a janela')

# --- 500#335 + 300#137: teto diario de Estudos ------------------------------
from blueprints.user import _study_puzzle_themes  # noqa: E402
puzzle_ids = sorted(_study_puzzle_themes())
check(len(puzzle_ids) > 400, f'335: catalogo de Estudos lido ({len(puzzle_ids)})')
caio = register(client(), 'caio289c')
batch = puzzle_ids[:150]
r = caio.post('/studies/progress',
              json={'solved_ids': batch, 'fast_ids': batch})
check(r.status_code == 200, f'335: 150 resolvidos+fast no dia ok ({r.status_code})')
r = caio.post('/studies/progress',
              json={'solved_ids': [puzzle_ids[150]],
                    'fast_ids': [puzzle_ids[150]]})
check(r.status_code == 400, f'335: 151o fast do dia recusado ({r.status_code})')
r = caio.post('/studies/progress', json={'solved_ids': batch, 'fast_ids': batch})
check(r.status_code == 200, '335/137: ressincronizar o ja gravado nao consome teto')
duda = register(client(), 'duda289c')
with get_db() as conn:
    conn.executemany(
        "INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) "
        "VALUES ('duda289c', ?, 'mate1')",
        [(f'fake289-{i}',) for i in range(399)])
r = duda.post('/studies/progress',
              json={'solved_ids': puzzle_ids[:2]})
check(r.status_code == 400, f'335: passar de 400 novos/dia recusado ({r.status_code})')
r = duda.post('/studies/progress', json={'solved_ids': puzzle_ids[:1]})
check(r.status_code == 200, '335: ate o teto diario entra')

# --- 500#339: Bermuda piso de 400 abaixo ------------------------------------
edu = register(client(), 'edu289c')
r = edu.post('/classic/matchmake', json={'mode': 'blitz'})
check(r.status_code == 200, f'339: matchmake inicial ok ({r.status_code})')
sql("UPDATE classic_profiles SET rating = 2000 WHERE username = 'edu289c'")
for _ in range(5):
    limiter._requests.clear()
    r = edu.post('/classic/matchmake', json={
        'mode': 'blitz', 'min_offset': -100000, 'max_offset': 0})
    bot_rating = r.get_json()['bot']['rating']
    check(r.status_code == 200 and bot_rating >= 1600,
          f'339: rerrolar nao desce de 1600 p/ jogador 2000 (bot {bot_rating})')

# --- Fila Kids/ABC: progresso na conta ---------------------------------------
fabi = register(client(), 'fabi289c')
r = fabi.post('/studies/learning-progress', json={
    'kids': {'done': ['pawn', 'knight', 'hacker', 'memory'],
             'stars': {'pawn': 3, 'knight': 9, 'rook': True, 'bishop': 2}},
    'abc': {'done': ['board', 'pawn', 'invalido']}})
data = r.get_json()
check(r.status_code == 200
      and data['kids']['done'] == ['bishop', 'knight', 'memory', 'pawn']  # estrela implica fase feita
      and data['kids']['stars'] == {'pawn': 3, 'bishop': 2}
      and data['abc']['done'] == ['board', 'pawn'],
      f'Kids/ABC: whitelist + estrelas validas ({data})')
r = fabi.post('/studies/learning-progress', json={
    'kids': {'done': [], 'stars': {'pawn': 1}}, 'abc': {'done': ['rook']}})
data = r.get_json()
check(data['kids']['stars'].get('pawn') == 3
      and 'rook' in data['abc']['done'],
      'Kids/ABC: fusao uniao/maximo, progresso nao regride')
r = fabi.get('/studies/progress')
check(not any(pid.startswith(('kids:', 'abc:'))
              for pid in r.get_json()['solved_ids']),
      'Kids/ABC: progresso de ensino nao polui o sync de Estudos')
r = client().get('/studies/learning-progress')
check(r.status_code == 401, 'Kids/ABC: sem conta, 401')

# --- Estrutural: alinhamento, narracao, SW, rolagem, 500/300 -----------------
learning_css = read('static', 'capybara-learning.css')
beta_css = read('static', 'capybara-beta.css')
kids_js = read('static', 'capybara-kids.js')
abc_js = read('static', 'capybara-abc.js')
sw_js = read('static', 'sw.js')
html = read('templates', 'index.html', 'index.html')

# Offsets do ensino == offsets base do tabuleiro online, peca a peca.
def offsets(css, pattern):
    out = {}
    for m in re.finditer(pattern, css):
        for piece in re.findall(r'data-piece="(\w)"', m.group(1)):
            out[piece] = m.group(2)
    return out


online = offsets(beta_css, r'(?m)^(\.board-piece\[data-piece="\w"\][^{]*)\{ translate: ([^;]+);')
learning = offsets(learning_css,
                   r'(\.(?:kids|abc)-sq img\[data-piece="\w"\][^{]*)\{ translate: ([^;]+);')
check(online and online == learning,
      f'Kids/ABC: offsets por peca iguais ao online ({learning})')
check('.kids-sq img, .abc-sq img' in learning_css
      and 'width: 100%; height: 100%' in learning_css
      and 'width: 88%' not in learning_css and 'width: 92%' not in learning_css,
      'Kids/ABC: peca ocupa a casa inteira, sem 88%/92% generico')
check('data-piece' in kids_js and 'data-piece' in abc_js,
      'Kids/ABC: pieceImg emite data-piece')
check(len(re.findall(r"\blisten: '", abc_js)) == 11
      and 'data-action="listen"' in abc_js and 'function speak(' in abc_js,
      'ABC: botao Ouvir + narracao nos 11 idiomas')
rates_kids = re.search(r'var SPEECH_RATES = \{([^}]*)\}', kids_js).group(1)
rates_abc = re.search(r'var SPEECH_RATES = \{([^}]*)\}', abc_js).group(1)
langs_kids = re.search(r'var SPEECH_LANGS = \{([^}]*)\}', kids_js).group(1)
langs_abc = re.search(r'var SPEECH_LANGS = \{([^}]*)\}', abc_js).group(1)
check(rates_kids == rates_abc and langs_kids == langs_abc,
      'ABC: voz/ritmo identicos aos do Kids')
check('direction: ltr' in learning_css,
      'Kids/ABC: tabuleiro LTR (arabe RTL nao espelha)')
for asset in ('capybara-learning.css', 'capybara-kids.js', 'capybara-abc.js'):
    check(f'/static/{asset}?v={ASSET_V}' in sw_js,
          f'500: precache offline de {asset}')
check("classic-player-entry')?.scrollIntoView" not in html
      and 'bar.scrollIntoView' not in html,
      'rolagem: ranking e proposta de empate nao rolam a tela sozinhos')
check(html.count('scrollIntoView') == 5,  # re-travado ciclo 3  # Beta 321: +2 guardados do fim de partida/timeout (nearest, try/catch)
      f"rolagem: restam 5 scrollIntoView, todos por acao do usuario "
      f"({html.count('scrollIntoView')})")
manifest = json.loads(read('static', 'manifest.webmanifest'))
check(manifest.get('lang') == 'pt-BR' and manifest.get('dir') == 'ltr'
      and manifest.get('orientation') == 'any',
      '500: manifest lang/dir/orientation conferidos')
min_heights = [int(v) for v in re.findall(r'min-height: (\d+)px', learning_css)]
check(min_heights and min(min_heights) >= 44,
      f'500: alvos do ensino >= 44px (menor {min(min_heights)}px)')
for element_id in ('kids-root', 'abc-root', 'kids-title', 'abc-title',
                   'kids-entry-title', 'abc-entry-studies-title'):
    check(f'id="{element_id}"' in html, f'500: ID de contrato {element_id}')
check('body.beta-focus #connection-toast' in html,
      'toast em modo foco: regra preservada')
check('/studies/learning-progress' in kids_js
      and '/studies/learning-progress' in abc_js,
      'Kids/ABC: clientes sincronizam progresso na conta')
check('300#182' in read('core', 'engine.py'),
      '300#182: porque da copia do motor documentado')
check('_candidate_ids' in read('blueprints', 'user.py'),
      '300#137: leitura de Estudos escopada aos candidatos')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('TODOS OS CHECKS PASSARAM')
