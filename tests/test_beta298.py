"""Beta 298: fluidez e partida que funciona.

1. Bot que para: resgate mais cedo, backoff curto e fallback de
   lance legal heuristico apos falhas repetidas (bot forte tambem).
2. Relogio sem pulo: /state desconta o tempo do bot pensando e o
   cliente nunca sobe o relogio na mesma assinatura.
3. Desistir congela o relogio na hora e retenta.
4. Desafio chega: amigo offline/invisivel recebe convite de 30 min,
   sino mostra, Google do destinatario conferido no envio, botao
   Desafiar na lista de Amigos e so p/ amigo.
5. Link entra: ?join= so sai apos sucesso, retry persistente,
   retoma apos tutorial, error_code acionavel.
6. Latencia: travas de escopo nos POSTs sociais quentes e
   consultas fundidas (desafio/identidade).
7. Largura mobile: casas Kids/ABC sem min-height que force
   416/358px em tela de 360px.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import blueprints.game as game_bp  # noqa: E402
import blueprints.social as social_bp  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!298xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def client(name, google=True):
    limiter._requests.clear()
    c = app.test_client()
    assert c.post('/register', json={'username': name, 'password': PW}).status_code == 200
    if google:
        with get_db() as conn:
            conn.execute("UPDATE users SET google_sub=?, google_email=? WHERE username=?",
                         (f'sub-{name}', f'{name}@ex.com', name))
    return c


# --- 1. fallback do bot: mate em 1 e captura gratis ---
board = chess.Board('6k1/5ppp/8/8/8/8/8/R6K w - - 0 1')
check(game_bp._fallback_bot_move(board) == 'a1a8', 'fallback acha mate em 1')
board = chess.Board('4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1')
check(game_bp._fallback_bot_move(board) == 'e4d5', 'fallback captura dama gratis')
check(game_bp.GAME_BOT_RESCUE_IDLE_SECONDS <= 4.0, 'resgate do bot em ate 4s')
check(game_bp._BOT_RESCUE_BACKOFF_MAX_SECONDS <= 6.0, 'backoff do resgate curto')

# --- 4. desafio p/ amigo offline (sem ping nenhum) ---
alice = client('alice298')
bob = client('bob298')
carol = client('carol298', google=False)
dave = client('dave298')
alice.post('/friends/request', json={'recipient': 'bob298'})
bob.post('/friends/respond', json={'sender': 'alice298', 'accept': True})
alice.post('/friends/request', json={'recipient': 'carol298'})
carol.post('/friends/respond', json={'sender': 'alice298', 'accept': True})

r = alice.post('/challenges/direct', json={'recipient': 'bob298', 'time_control': '180,2'})
check(r.status_code == 200, f'desafio p/ amigo offline aceito ({r.status_code})')
cid = (r.get_json() or {}).get('challenge_id')
check(social_bp.DIRECT_CHALLENGE_TTL_MINUTES == 30, 'TTL do desafio 30 min')
r = bob.get('/notifications?username=bob298')
direct = (r.get_json() or {}).get('direct_challenges') or []
check(any(d.get('id') == cid for d in direct), 'desafio aparece no sino')
r = alice.post('/challenges/direct', json={'recipient': 'carol298', 'time_control': '180,2'})
check(r.status_code == 403 and 'Google' in (r.get_json() or {}).get('error', ''),
      'Google do destinatario conferido no envio')
r = alice.post('/challenges/direct', json={'recipient': 'dave298', 'time_control': '180,2'})
check(r.status_code == 403, 'nao-amigo segue barrado')
# opt-out segue 404 indistinto
bob.post('/challenges/direct/opt-out', json={'opt_out': True})
r = alice.post('/challenges/direct', json={'recipient': 'bob298', 'time_control': '180,2'})
check(r.status_code == 404, 'opt-out barra com 404 indistinto')
bob.post('/challenges/direct/opt-out', json={'opt_out': False})

# aceite pelo sino cria partida e desistir encerra
r = bob.post('/challenges/direct/respond', json={'challenge_id': cid, 'accept': True})
# convite pode ter expirado pelo opt-out; nesse caso reenvia
if r.status_code != 200:
    r = alice.post('/challenges/direct', json={'recipient': 'bob298', 'time_control': '180,2'})
    cid = (r.get_json() or {}).get('challenge_id')
    r = bob.post('/challenges/direct/respond', json={'challenge_id': cid, 'accept': True})
check(r.status_code == 200, 'aceite do desafio cria partida')
gid = (r.get_json() or {}).get('game_id')
r = alice.get(f'/game/{gid}/state?username=alice298')
check(r.status_code == 200 and (r.get_json() or {}).get('status') == 'active', 'state da partida ativa')
r = alice.post(f'/game/{gid}/resign', json={})
check(r.status_code == 200, 'desistir responde 200')
r = alice.get(f'/game/{gid}/state?username=alice298')
check((r.get_json() or {}).get('status') != 'active', 'partida encerrada apos desistir')

# --- 5. link: error_code google/active ---
r = alice.post('/game/create', json={'username': 'alice298', 'mode': 'pvp',
                                     'time_control': '180,2', 'color': 'white'})
link_gid = (r.get_json() or {}).get('game_id')
check(bool(link_gid), 'link de desafio criado')
r = carol.post(f'/game/{link_gid}/join', json={'username': 'carol298'})
check((r.get_json() or {}).get('error_code') == 'google_required',
      f'join sem Google devolve error_code ({r.status_code})')

# --- guardas de cliente/CSS ---
tpl = read('templates', 'index.html', 'index.html')
check("sendDirectChallenge('${inlineArg(friend)}')" in tpl, 'botao Desafiar na lista de Amigos')
check("challenge: data.friend_status === 'friends'" in tpl, 'perfil so desafia amigo')
check('direct_challenges' in tpl and 'Desafio de {name}' in tpl, 'sino renderiza desafio direto')
check('pendingJoinGameId' in tpl and 'join-retry-banner' in tpl, 'link com retry persistente')
check('localTerminalFreeze = true' in tpl, 'desistir congela relogio na hora')
check('move-notation-wrap' in tpl and 'notationWrap.scrollTop' in tpl, 'notacao rola no wrap')
learn = read('static', 'capybara-learning.css')
check('min-height: 52px' not in learn and 'min-height: 44px; border: 0' not in learn,
      'casas Kids/ABC sem min-height que estoura 360px')
check('repeat(8, minmax(0, 1fr))' in learn, 'grade 8 colunas encolhe em tela estreita')
social_src = read('blueprints', 'social.py')
check('_lock_social_pair' in social_src and 'direct-challenge-recipient:' in social_src,
      'travas de escopo nos POSTs sociais')
check('pair_pending' in social_src, 'checagens do desafio fundidas numa consulta')
auth_src = read('core', 'auth_sessions.py')
check('family_born' in auth_src, 'identidade de sessao numa consulta')

game_src = read('blueprints', 'game.py')
check('segunda reivindicacao so' in game_src, 'desistir apos lance do bot encerra (corrida last_move_time)')
check("'server_time': time.time()" in game_src and 'lastStateServerTime' in tpl,
      'contrato de relogio com server_time; cliente ignora estado velho')
check("typeof chess[name] !== 'function'" in tpl, 'instrumentGameClock tolera chess.js parcial')
check("console.error('createBotGameSession'" in tpl, 'erro real ao criar partida, nao mascarado')
check('data.bot_pending' in tpl, 'vigia da vez do bot no cliente')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
