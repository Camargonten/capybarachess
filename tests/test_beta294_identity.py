"""Beta 294: renomear propaga p/ tudo; capa+moldura em todo lugar.

Causa raiz do relato do Gabriel ("mudei o nome e nao mudou de
verdade"): o nome exibido mora em users.display_name, mas clube,
Bermuda, chat, amigos e cabecalho da partida exibiam o username
cru (chave imutavel gravada nas tabelas). A capa (active_banner,
id curto) nem era devolvida/desenhada nos ranks/clube/partida, e a
moldura (active_frame) nao chegava ao cabecalho da partida.

Este teste cria contas, clube, amizade, DM, desafios, partida ativa
e encerrada, equipa capa/moldura, renomeia e prova nome ATUAL +
capa + moldura nos payloads. Tambem confere o cliente (botoes de
perfil no clube/partida, capa nos ranks, refresh apos alterar).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install  # noqa: E402
from core.db import get_db  # noqa: E402

app = install(xadrez.app)
errors = []
PW = 'Capy!294xyz'
NOVO = 'Nome Novo'
CAPA = 'banner_divine'
MOLDURA = 'frame_crown'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def reg(name):
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


a = reg('velho_nome')
b = reg('parceiro')
c = reg('espectador294')
with get_db() as conn:
    conn.execute(
        "UPDATE users SET coins=5000, active_banner=?, active_frame=?, "
        "google_sub='google-sub-294-a', google_email='a@e.com' WHERE username='velho_nome'",
        (CAPA, MOLDURA))
    conn.execute(
        "UPDATE users SET google_sub='google-sub-294-b', google_email='b@e.com' "
        "WHERE username='parceiro'")
    conn.execute(
        "UPDATE users SET google_sub='google-sub-294-c', google_email='c@e.com' "
        "WHERE username='espectador294'")

club = a.post('/clubs/create', json={
    'name': 'Clube 294', 'description': 't', 'badge_id': 2,
    'privacy': 'public'}).get_json()
cid = club.get('club_id') or club.get('id')
check(bool(cid), 'clube criado')
b.post('/clubs/join', json={'club_id': cid})
a.post(f'/clubs/{cid}/message', json={'content': 'oi clube'})
assert a.post(f'/clubs/{cid}/challenge', json={'time_control': '180,2'}).get_json().get('success')
a.post('/friends/request', json={'recipient': 'parceiro'})
b.post('/friends/respond', json={'sender': 'velho_nome', 'accept': True})
assert a.post('/messages', json={'sender': 'velho_nome', 'recipient': 'parceiro', 'content': 'oi dm'}).get_json().get('success')
b.post('/presence/ping', json={})
assert a.post('/challenges/direct',
       json={'recipient': 'parceiro', 'time_control': '180,2'}).get_json().get('success')

# Partida ativa PvP + encerrada (historico/replay) + chat da partida.
now = time.time()
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, time_initial, time_increment, white_time, black_time, "
        "last_move_time, fen, history, turn, status, rated) VALUES "
        "('g294ativa','velho_nome','parceiro','velho_nome','pvp',180,2,"
        "180,180,?,"
        "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',"
        "'[]','w','active',1)", (now,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, time_initial, time_increment, fen, history, turn, "
        "status, winner, termination_reason) VALUES "
        "('g294fim','velho_nome','parceiro','velho_nome','pvp',180,2,"
        "'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',"
        "'[]','w','checkmate','white','Xeque-mate')")
    # apelido redundante (== username) deve ser saneado no boot;
    # aqui so garante que o payload separa apelido de nome atual.
    conn.execute(
        "UPDATE club_members SET nickname='velho_nome' "
        "WHERE club_id=? AND username='velho_nome'", (cid,))

rename = a.post('/profile/name', json={'display_name': NOVO}).get_json()
check(rename.get('success') and rename.get('display_name') == NOVO,
      'renomear ok: %s' % rename)


def has(data, *needles):
    text = json.dumps(data, ensure_ascii=False)
    return all(n in text for n in needles)


me = a.get('/auth/me').get_json()
check(has(me, NOVO, CAPA, MOLDURA), 'auth/me nome+capa+moldura')

rank = a.get('/ranking/online').get_json()
row = next((p for p in rank.get('ranking', [])
            if p.get('username') == 'velho_nome'), {})
check(row.get('display_name') == NOVO and row.get('active_banner') == CAPA
      and row.get('active_frame') == MOLDURA,
      'rank online nome+capa+moldura: %s' % row)

bermuda = a.get('/classic/ranking?language=pt&mode=blitz').get_json()
brow = next((p for p in bermuda.get('players', [])
             if p.get('username') == 'velho_nome'), {})
check(brow.get('name') == NOVO and brow.get('display_name') == NOVO
      and brow.get('active_banner') == CAPA
      and brow.get('active_frame') == MOLDURA,
      'rank Bermuda players nome+capa+moldura: %s' % brow)
check((bermuda.get('player') or {}).get('display_name') == NOVO,
      'rank Bermuda player nome atual')

detail = b.get(f'/clubs/{cid}').get_json()
member = next((m for m in detail.get('members', [])
               if m.get('username') == 'velho_nome'), {})
check(member.get('display_name') == NOVO
      and member.get('active_banner') == CAPA
      and member.get('active_frame') == MOLDURA,
      'clube membro nome+capa+moldura: %s' % member)
club_obj = detail.get('club') or {}
check(club_obj.get('leader_display_name') == NOVO
      and club_obj.get('leader_banner') == CAPA,
      'clube lider nome+capa')
check(has(detail.get('messages'), NOVO), 'chat do clube nome atual')
check(has(detail.get('challenges'), NOVO, CAPA),
      'desafio do clube nome+capa')
extra = detail.get('extra') or {}
check(has(extra.get('internal_ranking'), NOVO, CAPA),
      'ranking interno do clube nome+capa')

clubs = b.get('/clubs/list').get_json()
crow = next((x for x in clubs.get('clubs', []) if x.get('id') == cid), {})
check(crow.get('leader_display_name') == NOVO
      and crow.get('leader_banner') == CAPA,
      'lista de clubes lider nome+capa: %s' % crow)

friends = b.get('/friends').get_json()
fdetail = next((d for d in friends.get('friend_details', [])
                if d.get('username') == 'velho_nome'), {})
check(fdetail.get('display_name') == NOVO
      and fdetail.get('active_banner') == CAPA
      and fdetail.get('active_frame') == MOLDURA,
      'amigos nome+capa+moldura: %s' % fdetail)

dm = b.get('/messages?user=parceiro&friend=velho_nome').get_json()
check(dm.get('friend_display_name') == NOVO
      and dm.get('friend_banner') == CAPA
      and dm.get('friend_frame') == MOLDURA
      and has(dm.get('messages'), NOVO),
      'DM titulo/remetente nome+capa+moldura')

search = b.get('/users/search?query=Nome').get_json()
check(has(search, NOVO, CAPA, MOLDURA), 'busca nome+capa+moldura')

profile = b.get('/players/velho_nome').get_json()
check(profile.get('display_name') == NOVO
      and profile.get('active_banner') == CAPA
      and profile.get('active_frame') == MOLDURA,
      'perfil publico nome+capa+moldura')
hist = next((h for h in profile.get('history', [])
             if h.get('opponent') == 'parceiro'), None)
check(hist is not None, 'historico do perfil presente')

direct = b.get('/challenges/direct').get_json()
check(has(direct.get('incoming'), NOVO, CAPA),
      'desafio direto recebido nome+capa')
sent = a.get('/challenges/direct').get_json()
check(has(sent.get('outgoing'), 'parceiro'),
      'desafio direto enviado presente')

notif = b.get('/notifications').get_json()
check(has(notif, NOVO), 'notificacoes nome atual (desafio de clube)')

live = c.get('/friends/active_games').get_json()
grow = next((g for g in live.get('games', [])
             if g.get('game_id') == 'g294ativa'), {})
check(grow.get('white_display_name') == NOVO
      and grow.get('white_banner') == CAPA
      and grow.get('white_frame') == MOLDURA,
      'partidas ao vivo nome+capa+moldura: %s' % grow)

state_b = b.get('/game/g294ativa/state?username=parceiro').get_json()
check(state_b.get('white_display_name') == NOVO
      and state_b.get('white_banner') == CAPA
      and state_b.get('white_frame') == MOLDURA
      and state_b.get('opponent_display_name') == NOVO
      and state_b.get('opponent_banner') == CAPA
      and state_b.get('opponent_frame') == MOLDURA,
      'state participante nome+capa+moldura do oponente')
state_c = c.get('/game/g294ativa/state?username=espectador294').get_json()
check(state_c.get('white_display_name') == NOVO
      and state_c.get('white_banner') == CAPA
      and state_c.get('white_frame') == MOLDURA
      and state_c.get('black_display_name') == 'parceiro',
      'state espectador nome+capa+moldura dos dois lados')
state_a = a.get('/game/g294ativa/state?username=velho_nome').get_json()
check(state_a.get('white_display_name') == NOVO,
      'state proprio nome atual')

active = b.get('/game/active').get_json()
check(has(active, NOVO, CAPA, MOLDURA), 'game/active nome+capa+moldura')

replay = b.get('/game/g294fim/replay').get_json()
game = replay.get('game') or {}
check(game.get('white_display') == NOVO
      and game.get('white_banner') == CAPA
      and game.get('white_frame') == MOLDURA
      and NOVO in (replay.get('pgn') or ''),
      'replay/PGN nome+capa+moldura atuais')

# Bloqueados/silenciados com detalhes atuais.
b.post('/users/block', json={'username': 'velho_nome'})
blocked = b.get('/users/blocked').get_json()
check(has(blocked.get('blocked_details'), NOVO, CAPA),
      'bloqueados nome+capa')
b.post('/users/unblock', json={'username': 'velho_nome'})

# Cliente: capa nos ranks, perfil clicavel clube/partida, refresh.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
          encoding='utf-8') as fh:
    html = fh.read()
for needle, label in [
        ('bannerRowStyle(player.active_banner)', 'rank online desenha capa'),
        ('bermudaPlayers', 'Bermuda lista jogadores reais'),
        ('bannerRowStyle(m.active_banner)', 'membro do clube com capa'),
        ('memberLabel', 'membro do clube nome atual clicavel'),
        ('updateMatchIdentity(state)', 'partida nome+capa+moldura'),
        ('applyMatchIdentity', 'cabecalho da partida identidade'),
        ('match-opp-bar', 'barra do oponente com capa'),
        ('refreshIdentityViews()', 'refresh apos alterar identidade'),
        ('white_frame', 'cliente le moldura das brancas'),
]:
    check(needle in html, 'cliente: ' + label)
check("rowBannerStyle = ''" not in html, 'rank online sem capa vazia')

# Regressao (relato 18:29): Voltar ao Menu SEMPRE primeiro e visivel
# no pos-partida, em qualquer modo/fim (todos passam por
# handleGameOverState). Nao pode regredir de novo.
import re as _re
_post = _re.search(r'id="post-game-controls"[^>]*>(.*?)id="move-notation-wrap"',
                   html, _re.S)
_buttons = _re.findall(r'<button id="([^"]+)"', _post.group(1)) if _post else []
check(_buttons[:1] == ['btn-return-menu'],
      'pos-partida: Voltar ao Menu e o primeiro botao')
check('id="btn-return-menu" onclick="backToLobby()"' in html
      and 'min-h-[52px]' in html.split('id="btn-return-menu"')[1][:220],
      'pos-partida: Voltar grande e ligado ao menu')
check("returnMenuButton.classList.remove('hidden')" in html
      and 'postGameControls.scrollTop = 0' in html
      and 'sidePanel.scrollTop = 0' in html,
      'fim de partida revela o Voltar e zera rolagem do painel/barra')
with open(os.path.join(ROOT, 'static', 'capybara-beta.css'),
          encoding='utf-8') as fh:
    _css = fh.read()
# Beta 321: a folha deixou de ser static no PC -- o sticky so do
# botao soltava ao rolar a notacao (caixa da folha ~280px < rolagem
# ~600px, medido na replica). Agora a folha inteira e sticky no
# topo do painel e o wrapper cresce com o conteudo; o botao segue
# grudado dentro dela. O intento da 294 (visivel sem rolar de
# volta, sem sobrepor o historico alem do topo) continua.
check('#post-game-controls { position: sticky; top: 0; z-index: var(--z-return-menu); }' in _css
      and '#btn-return-menu' in _css and 'position: sticky' in _css,
      'CSS: pos-jogo grudado no topo do painel, Voltar grudado (Beta 321)')
for _lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'ar', 'uk', 'tr'):
    with open(os.path.join(ROOT, 'static', 'i18n', _lang + '.js'),
              encoding='utf-8') as fh:
        check('Voltar ao Menu' in fh.read(),
              'i18n Voltar ao Menu em ' + _lang)

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
