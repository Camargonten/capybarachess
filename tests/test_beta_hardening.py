"""Regressões da beta: sessão persistente, CSRF, self-join, convidado e clubes.

Rode contra um banco VAZIO/descartável:

    DATABASE_PATH=/tmp/beta.db python3 tests/test_beta_hardening.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client
from core.db import get_db  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'Teste#1234'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def register(name):
    client = app.test_client()
    response = client.post('/register', json={'username': name, 'password': PASSWORD})
    check(response.status_code == 200, f'registra {name}')
    return client, response


alice, register_response = register('beta_alice')
bob, _ = register('beta_bob')
carol, _ = register('beta_carol')

# Sessão persistente: cookie de sessão com Max-Age + remember-me revogável.
set_cookies = register_response.headers.getlist('Set-Cookie')
check(any(cookie.startswith('session=') and ('Max-Age=' in cookie or 'Expires=' in cookie) for cookie in set_cookies),
      'cookie de sessão é permanente (Max-Age/Expires)')
check(any(cookie.startswith('capybara_remember=') and 'Max-Age=' in cookie and 'HttpOnly' in cookie
          for cookie in set_cookies),
      'cookie remember-me HttpOnly com Max-Age')
check(bool(register_response.headers.get('X-CSRF-Token')), 'login/cadastro devolve X-CSRF-Token')

# Sem o token CSRF, escrita autenticada é recusada (cliente cru, sem o helper).
raw = app.test_client()
raw.post('/login', json={'username': 'beta_alice', 'password': PASSWORD})
# O helper injeta o token; remove-o manualmente para simular um site malicioso.
raw._csrf_token = None
check(raw.post('/presence/ping', json={}).status_code == 403, 'POST autenticado sem CSRF é recusado')

# Restauração pelo remember-me mesmo sem o cookie de sessão Flask.
remember_cookie = next(cookie.split(';', 1)[0] for cookie in set_cookies
                       if cookie.startswith('capybara_remember='))
restored = app.test_client()
restored.set_cookie('capybara_remember', remember_cookie.split('=', 1)[1])
me = restored.get('/auth/me')
check(me.status_code == 200 and me.get_json().get('username') == 'beta_alice',
      'remember-me restaura a conta sem cookie de sessão')

# Logout revoga o token: o mesmo cookie não restaura mais.
alice.post('/logout', json={})
revoked = app.test_client()
revoked.set_cookie('capybara_remember', remember_cookie.split('=', 1)[1])
check(revoked.get('/auth/me').status_code == 401, 'logout revoga o remember-me')
alice.post('/login', json={'username': 'beta_alice', 'password': PASSWORD})
with get_db() as conn:
    conn.execute(
        "UPDATE users SET google_sub = 'sub-' || username, google_email = username || '@example.com', calibrated = 1 "
        "WHERE username IN ('beta_alice', 'beta_bob', 'beta_carol')"
    )

# Self-join: criador de PvP como brancas não ocupa as pretas da própria partida.
created = alice.post('/game/create', json={
    'mode': 'pvp', 'color': 'white', 'time_control': '180,2', 'rated': False,
}).get_json()
game_id = created.get('game_id')
check(bool(game_id), 'cria partida PvP por link')
self_join = alice.post(f'/game/{game_id}/join', json={}).get_json()
check(self_join.get('waiting') is True,
      'criador não entra no outro lado da própria partida')
with get_db() as conn:
    row = conn.execute('SELECT white_user, black_user, creator_color FROM games WHERE id = ?', (game_id,)).fetchone()
check(row['creator_color'] == 'random' and row['white_user'] in (None, '') and row['black_user'] in (None, ''),
      'online ignora cor escolhida e sorteia na entrada do adversário')

# Convidado não cria partida em nome de conta registrada.
guest = app.test_client()
guest_game = guest.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 1, 'bot_rating': 500, 'username': 'beta_alice',
}).get_json()
with get_db() as conn:
    row = conn.execute('SELECT white_user, creator_user FROM games WHERE id = ?',
                       (guest_game.get('game_id'),)).fetchone()
check(row is not None and row['creator_user'] != 'beta_alice' and row['white_user'] != 'beta_alice',
      'convidado não cria partida em nome de conta registrada')

# Clube com aprovação: pedido pendente, detalhe privado e aprovação do líder.
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000 WHERE username = 'beta_alice'")
club = alice.post('/clubs/create', json={
    'name': 'Clube Beta', 'description': 'teste', 'badge_id': 1,
    'privacy': 'private_approval', 'min_rating': 0,
}).get_json()
club_id = club.get('club_id')
check(bool(club_id), 'cria clube com aprovação')
join = bob.post('/clubs/join', json={'club_id': club_id}).get_json()
check(join.get('pending_approval') is True, 'entrada em clube com aprovação fica pendente')
check(bob.get(f'/clubs/{club_id}').status_code == 403, 'não membro não vê detalhe de clube privado')
detail = alice.get(f'/clubs/{club_id}').get_json()
check(any(req['username'] == 'beta_bob' for req in detail.get('join_requests', [])),
      'líder vê o pedido de entrada')
check(carol.post(f'/clubs/{club_id}/join_requests/respond',
                 json={'username': 'beta_bob', 'accept': True}).status_code == 403,
      'só o líder aprova pedidos')
approved = alice.post(f'/clubs/{club_id}/join_requests/respond',
                      json={'username': 'beta_bob', 'accept': True})
check(approved.status_code == 200, 'líder aprova o pedido')
check(bob.get(f'/clubs/{club_id}').status_code == 200, 'aprovado acessa o clube')

# Clube com senha exige senha de verdade.
weak = alice.post('/clubs/create', json={
    'name': 'Clube Senha Fraca', 'description': 'x', 'badge_id': 1,
    'privacy': 'private_password', 'password': '', 'min_rating': 0,
})
check(weak.status_code == 400, 'clube com senha vazia é recusado')

# Ranking público não expõe moedas.
ranking = alice.get('/ranking/online').get_json()
check(all('coins' not in player for player in ranking.get('ranking', [])),
      'ranking online não expõe moedas')

# Nome reservado e duplicado ignorando caixa.
check(app.test_client().post('/register', json={'username': 'admin', 'password': PASSWORD}).status_code == 400,
      'nome reservado é recusado')
check(app.test_client().post('/register', json={'username': 'BETA_ALICE', 'password': PASSWORD}).status_code == 409,
      'username duplicado ignorando caixa é recusado')

# Regras: tripla repetição/50 lances são reivindicáveis, nunca automáticos antes da hora.
import chess
from core.engine import check_fide_end_conditions, claimable_draw_reason, mate_possible
board = chess.Board()
for uci in ['g1f3', 'g8f6', 'f3g1', 'f6g8', 'g1f3', 'g8f6', 'f3g1']:
    board.push_uci(uci)
check(board.can_claim_threefold_repetition() and not board.is_repetition(3),
      'cenário reproduz o bug: can_claim verdadeiro sem terceira repetição')
check(not check_fide_end_conditions(board)[0] and claimable_draw_reason(board) is None,
      'posição repetida só duas vezes não empata')
board.push_uci('f6g8')
check(board.is_repetition(3) and not check_fide_end_conditions(board)[0]
      and claimable_draw_reason(board)[0] == 'threefold_repetition',
      'terceira repetição vira empate reivindicável, não automático')
fifty = chess.Board('8/8/8/4k3/8/8/8/4K2R w - - 99 60')
check(claimable_draw_reason(fifty) is None, '99 meios-lances não é regra dos 50')
fifty.halfmove_clock = 100
check(claimable_draw_reason(fifty)[0] == 'fifty_moves', '100 meios-lances é reivindicável')
check(mate_possible(chess.Board('8/8/8/4k3/4p3/8/8/4K1N1 w - - 0 1'), chess.WHITE),
      'rei+cavalo pode dar mate com peão adversário bloqueando fuga')
check(not mate_possible(chess.Board('8/8/8/4k3/8/8/8/4K1N1 w - - 0 1'), chess.WHITE),
      'rei+cavalo contra rei pelado não dá mate')

print()
sys.exit(1 if errors else 0)
