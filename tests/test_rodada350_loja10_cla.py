"""Rodada 350 frente extra: 12 utilidades + cla unico.

Prova compra/uso/expiracao/presente/painel das utilidades, tetos
anti-empilhar, e a regra de um clube so em todos os caminhos
(fundar, direto, codigo, convite, pedido/aprovacao), com legado
em varios clubes mantido e transicao registrada.
"""
import json
import os
import re
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_tmp = tempfile.mkdtemp()
os.environ['DATABASE_PATH'] = f'{_tmp}/t350loja.db'
os.environ.pop('DATABASE_URL', None)
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.constants import SHOP_ITEMS  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import limiter  # noqa: E402
from core.utilities import UTILITY_DEFS, UTILITY_NAMES  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!350xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


# --- Catalogo ------------------------------------------------------
check((len(SHOP_ITEMS), len(PENTACOIN_ITEMS)) == (104, 57),
      'back: 104 camarcoin + 57 pentacoin')
check(len(UTILITY_DEFS) == 12
      and sum(1 for i in UTILITY_DEFS if i in SHOP_ITEMS) == 7
      and sum(1 for i in UTILITY_DEFS if i in PENTACOIN_ITEMS) == 5,
      '12 utilidades: 7 camarcoin + 5 pentacoin')
HTML = read('templates', 'index.html', 'index.html')
catalogo = HTML.split('const shopCatalog = [')[1].split('\n        ];')[0]
front = {i: (n, int(p)) for i, n, p in re.findall(
    r"\['([a-z0-9_]+)', '([^']+)', (\d+)\]", catalogo)}
check(len(front) == 153, f'front: shopCatalog 153 ({len(front)})')
check(all(front.get(i) == (UTILITY_NAMES[i],
                           SHOP_ITEMS.get(i, PENTACOIN_ITEMS.get(i)))
          for i in UTILITY_DEFS),
      'front = back nas 12 (nome PT e preco)')
check('tab-shop-utilities' in HTML and 'utilities-panel' in HTML
      and 'UTILITY_DESCRIPTIONS' in HTML,
      'aba Utilidades + painel de uso no front')
for lang in ('en', 'es', 'fr', 'de', 'ru', 'hi', 'zh', 'uk', 'tr', 'ar'):
    data = json.loads(re.search(
        r'=(\{.*\});?\s*$', read('static', 'i18n', f'{lang}.js'),
        re.S).group(1))
    uniao = set().union(*[set(s) for s in data.values()])
    check(len(uniao) == 2397
          and all(UTILITY_NAMES[i] in data['additional']
                  for i in UTILITY_DEFS)
          and 'Você já está em um clube. Saia do clube atual para '
              'entrar em outro.' in data['additional'],
          f'i18n {lang}: uniao 2397, nomes e cla unico traduzidos')


def make_user(nome, coins=100000, penta=100):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': nome, 'password': PW, 'birthdate': '1990-01-01', 'terms_accepted': True,
        'terms_version': TERMS_VERSION, 'privacy_accepted': True,
        'privacy_version': PRIVACY_VERSION})
    assert r.status_code == 200, (nome, r.get_json())
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET coins = ?, pentacoins = ?, "
            "country_code = 'BR', country_locked = 1 "
            "WHERE username = ?", (coins, penta, nome))
        # Conta "antiga": sem trava das moedas iniciais de 24h.
        conn.execute(
            "DELETE FROM server_state WHERE key = ?",
            (f'welcome_coins:{nome.casefold()}',))
    return c


def post(c, path, body=None):
    # Loja 355: compra/presente exigem quote do servidor antes
    # (confirmacao); cota e injeta o token, resto igual.
    body = dict(body or {})
    if path in ('/purchase', '/gifts') and 'quote_token' not in body:
        limiter._requests.clear()
        qpath = '/shop/quote' if path == '/purchase' else '/gifts/quote'
        qr = c.post(qpath, json=body)
        token = ((qr.get_json() or {}).get('quote') or {}).get(
            'quote_token')
        if token:
            body['quote_token'] = token
    limiter._requests.clear()
    return c.post(path, json=body)


def get(c, path):
    limiter._requests.clear()
    return c.get(path)


def coins_of(nome):
    with get_db() as conn:
        r = conn.execute(
            "SELECT coins, pentacoins, inventory FROM users "
            "WHERE username = ?", (nome,)).fetchone()
    return r['coins'], r['pentacoins'], json.loads(r['inventory'])


ana = make_user('ana350')
bia = make_user('bia350')
caio = make_user('caio350')
with get_db() as conn:
    conn.execute(
        "INSERT INTO friend_requests (sender, recipient, status) "
        "VALUES ('ana350', 'bia350', 'accepted'), "
        "('ana350', 'caio350', 'accepted')")

# --- Vale troca de nome ---------------------------------------------
r = post(ana, '/purchase', {'item': 'util_name_voucher'})
check(r.status_code == 200
      and r.get_json()['utility']['charges'] == 1
      and 'util_name_voucher' not in r.get_json()['inventory'],
      'comprar vale nome: carga 1, fora do inventario')
r = post(ana, '/profile/name', {'display_name': 'Ana Um'})
check(r.get_json()['charged'] == 0
      and not r.get_json()['used_name_voucher'],
      'primeira troca gratis nao gasta o vale')
r = post(ana, '/profile/name', {'display_name': 'Ana Dois'})
check(r.get_json()['charged'] == 0
      and r.get_json()['used_name_voucher'],
      'segunda troca consome o vale, sem cobrar 100')
antes = coins_of('ana350')[0]
r = post(ana, '/profile/name', {'display_name': 'Ana Tres'})
check(r.get_json()['charged'] == 100
      and coins_of('ana350')[0] == antes - 100,
      'sem vale, troca cobra 100 de novo')
for _ in range(3):
    post(ana, '/purchase', {'item': 'util_name_voucher'})
antes = coins_of('ana350')[0]
r = post(ana, '/purchase', {'item': 'util_name_voucher'})
check(r.status_code == 409 and coins_of('ana350')[0] == antes,
      'vale nome no teto (3): compra recusada sem debitar')

# --- Vale presente sem taxa + estorno sem cunhar ---------------------
post(ana, '/purchase', {'item': 'util_gift_fee_voucher'})
antes = coins_of('ana350')[0]
r = post(ana, '/gifts', {'recipient': 'bia350',
                         'item_id': 'frame_oak', 'currency': 'camarcoins'})
check(r.status_code == 200 and r.get_json()['fee'] == 0
      and r.get_json()['total_charged'] == 90
      and coins_of('ana350')[0] == antes - 90,
      'presente com vale: taxa 0, cobra so o item')
gift_id = r.get_json()['gift_id']
r = post(bia, '/gifts/respond', {'gift_id': gift_id, 'accept': False})
check(r.status_code == 200 and coins_of('ana350')[0] == antes,
      'recusa estorna 90 (taxa isenta nao vira moeda)')
r = post(ana, '/gifts', {'recipient': 'bia350',
                         'item_id': 'frame_oak', 'currency': 'camarcoins'})
check(r.get_json()['fee'] == 0, 'volta 1: recusa devolveu a carga, vale vale de novo')
post(bia, '/gifts/respond',
     {'gift_id': r.get_json()['gift_id'], 'accept': True})
check('frame_oak' in coins_of('bia350')[2], 'presente aceito entrega')

# --- Bio estendida ----------------------------------------------------
r = post(bia, '/profile/bio', {'bio': 'x' * 60})
check(r.status_code == 400, 'bio 60 sem utilidade recusada')
post(ana, '/purchase', {'item': 'util_bio_long'})
r = post(ana, '/profile/bio', {'bio': 'Capivara enxadrista. ' * 5})
check(r.status_code == 200 and len(r.get_json()['bio']) > 30,
      'bio longa com utilidade salva')
antes = coins_of('ana350')[0]
r = post(ana, '/purchase', {'item': 'util_bio_long'})
check(r.status_code == 409 and coins_of('ana350')[0] == antes,
      'permanente ja possuida: quote recusa, nao cobra de novo')

# --- Status temporario: usar, expirar, renovar, teto ------------------
r = post(bia, '/utilities/profile', {'status_text': 'oi'})
check(r.status_code == 403, 'status sem comprar recusado')
for _ in range(3):
    r = post(ana, '/purchase', {'item': 'util_status_30d'})
check(r.status_code == 200 and r.get_json()['utility']['active'],
      'status comprado 3x (90 dias guardados)')
antes = coins_of('ana350')[0]
r = post(ana, '/purchase', {'item': 'util_status_30d'})
check(r.status_code == 409 and coins_of('ana350')[0] == antes,
      'status alem de 90 dias: recusado sem debitar')
post(ana, '/utilities/profile', {'status_text': 'Procurando blitz'})
perfil = get(bia, '/players/ana350?fields=modal').get_json()
check(perfil['status_text'] == 'Procurando blitz',
      'status vigente aparece no perfil publico')
with get_db() as conn:
    conn.execute(
        "UPDATE shop_utilities SET expires_at = ? "
        "WHERE username = 'ana350' AND item_id = 'util_status_30d'",
        (time.time() - 10,))
perfil = get(bia, '/players/ana350?fields=modal').get_json()
check(perfil['status_text'] == '', 'status expirado some do perfil')
r = post(ana, '/utilities/profile', {'status_text': 'de novo'})
check(r.status_code == 403, 'status expirado nao salva texto novo')
post(ana, '/purchase', {'item': 'util_status_30d'})
r = post(ana, '/utilities/profile', {'status_text': 'Voltei'})
check(r.status_code == 200 and r.get_json()['status_active'],
      'renovar reativa e salva (texto antigo preservado ate trocar)')

# --- Caderno, cofre, favoritas ---------------------------------------
r = post(bia, '/utilities/notebook', {'notebook': 'segredo'})
check(r.status_code == 403, 'caderno sem comprar recusado')
post(ana, '/purchase', {'item': 'util_notebook'})
post(ana, '/utilities/notebook', {'notebook': 'Siciliana: plano c5'})
estado = get(ana, '/utilities/state').get_json()
check(estado['notebook'] == 'Siciliana: plano c5',
      'caderno salva e volta so p/ o dono')
perfil = get(bia, '/players/ana350?fields=modal').get_json()
check('notebook' not in perfil and 'Siciliana' not in json.dumps(perfil),
      'caderno nao vaza no perfil publico')

post(ana, '/purchase', {'item': 'util_vault'})
antes = coins_of('ana350')[0]
r = post(ana, '/utilities/vault', {'direction': 'in', 'amount': 500})
check(r.get_json()['vault_coins'] == 500
      and coins_of('ana350')[0] == antes - 500,
      'cofre guarda fora do saldo')
r = post(ana, '/utilities/vault', {'direction': 'out', 'amount': 999999})
check(r.status_code == 400, 'retirar mais que o cofre recusado')
r = post(ana, '/utilities/vault', {'direction': 'out', 'amount': 500})
check(r.get_json()['vault_coins'] == 0
      and coins_of('ana350')[0] == antes, 'cofre devolve integral')

with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, winner) VALUES ('g350a', 'ana350', 'bia350', 'ana350', "
        "'finished', 'white'), ('g350b', 'bia350', 'caio350', 'bia350', "
        "'finished', 'black')")
r = post(ana, '/utilities/favorites', {'game_id': 'g350a'})
check(r.status_code == 403, 'favoritar sem comprar recusado')
post(ana, '/purchase', {'item': 'util_favorite_games'})
r = post(ana, '/utilities/favorites', {'game_id': 'g350b'})
check(r.status_code == 404, 'favoritar partida alheia recusado')
r = post(ana, '/utilities/favorites', {'game_id': 'g350a'})
check(r.get_json()['favorites'] == ['g350a'], 'favoritar partida propria')
r = post(ana, '/utilities/favorites', {'game_id': 'g350a'})
check(r.get_json()['favorites'] == [], 'desfavoritar alterna')

# --- Penta: titulo, fundo, vitrine, bandeira --------------------------
post(ana, '/purchase', {'item': 'util_title_custom'})
post(ana, '/utilities/profile', {'title_text': 'Rei da Varzea'})
post(ana, '/purchase', {'item': 'util_profile_bg'})
r = post(ana, '/utilities/profile', {'profile_bg': 'invalido'})
check(r.status_code == 400, 'fundo fora da lista recusado')
post(ana, '/utilities/profile', {'profile_bg': 'mata'})
perfil = get(bia, '/players/ana350?fields=modal').get_json()
check(perfil['title_text'] == 'Rei da Varzea'
      and perfil['profile_bg'] == 'mata',
      'titulo e fundo aparecem no perfil publico')
r = post(ana, '/utilities/profile', {'title_text': 'Suporte Oficial'})
check(r.status_code == 400, 'titulo reservado recusado')

with get_db() as conn:
    conn.execute(
        "UPDATE users SET inventory = ? WHERE username = 'ana350'",
        (json.dumps(sorted(set(coins_of('ana350')[2])
                           | {'showcase_slot_penta'})),))
    for seal in ('C', 'P', 'M', 'G', 'I'):
        conn.execute(
            "INSERT OR IGNORE INTO achievements (username, seal) "
            "VALUES ('ana350', ?)", (seal,))
post(ana, '/purchase', {'item': 'util_showcase_slot2'})
area = get(ana, '/achievements').get_json()
check(area['showcase_limit'] == 5, 'vitrine: 3 + premium + slot II = 5')
r = post(ana, '/achievements/showcase',
         {'items': [f'seal:{s}' for s in ('C', 'P', 'M', 'G', 'I')]})
check(r.status_code == 200 and len(r.get_json()['showcase']) == 5,
      'vitrine salva 5 itens com os dois slots')

antes_p = coins_of('ana350')[1]
r = post(ana, '/purchase', {'item': 'util_country_change'})
check(r.get_json()['utility']['charges'] == 1
      and coins_of('ana350')[1] == antes_p - 2,
      'vale bandeira custa 2 pentacoins')
r = post(ana, '/purchase', {'item': 'util_country_change'})
check(r.status_code == 409, 'vale bandeira teto 1')
r = post(ana, '/utilities/country', {'country_code': 'BR'})
check(r.status_code == 400, 'mesma bandeira nao gasta o vale')
r = post(ana, '/utilities/country', {'country_code': 'PT'})
check(r.status_code == 200 and r.get_json()['country_code'] == 'PT',
      'trocar bandeira consome o vale')
r = post(ana, '/utilities/country', {'country_code': 'ES'})
check(r.status_code == 403, 'sem vale nao troca de novo')

# --- Presente de consumivel/temporario + painel -----------------------
r = post(ana, '/gifts', {'recipient': 'bia350',
                         'item_id': 'util_status_30d',
                         'currency': 'camarcoins'})
check(r.status_code == 200, 'presentear status temporario')
r = post(bia, '/gifts/respond',
         {'gift_id': r.get_json()['gift_id'], 'accept': True})
estado_bia = get(bia, '/utilities/state').get_json()
check(r.status_code == 200
      and estado_bia['utilities']['util_status_30d']['active']
      and 'util_status_30d' not in coins_of('bia350')[2],
      'aceite concede validade, sem entrar no inventario')
with get_db() as conn:
    cur = conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, item_id, "
        "amount, sent_by, status, expires_at) VALUES "
        "('bia350', 'item', 'util_name_voucher', 1, 'painel', "
        "'pending', '2999-01-01')")
    painel_id = cur.lastrowid
r = post(bia, f'/player-gifts/{painel_id}/claim')
estado_bia = get(bia, '/utilities/state').get_json()
check(r.status_code == 200
      and estado_bia['utilities']['util_name_voucher']['charges'] == 1,
      'presente do painel concede carga no resgate')
# Destinatario no teto: envio recusado sem debitar.
for _ in range(3):
    post(caio, '/purchase', {'item': 'util_gift_fee_voucher'})
antes = coins_of('ana350')[0]
r = post(ana, '/gifts', {'recipient': 'caio350',
                         'item_id': 'util_gift_fee_voucher',
                         'currency': 'camarcoins'})
check(r.status_code == 409 and coins_of('ana350')[0] == antes,
      'presente p/ quem esta no teto recusado sem debitar')

# --- Cla unico ---------------------------------------------------------
r = post(ana, '/clubs/create',
         {'name': 'Clube Alfa 350', 'description': '', 'privacy': 'public'})
clube_a = r.get_json()['club_id']
check(r.status_code == 200, 'ana funda clube A')
r = post(bia, '/clubs/join', {'club_id': clube_a})
check(r.status_code == 200, 'bia sem clube entra no A')
r = post(caio, '/clubs/create',
         {'name': 'Clube Beta 350', 'description': '',
          'privacy': 'private_approval'})
clube_b = r.get_json()['club_id']
check(r.status_code == 200, 'caio funda clube B (aprovacao)')
MSG = 'Você já está em um clube. Saia do clube atual para entrar em outro.'
r = post(bia, '/clubs/create',
         {'name': 'Clube Gama 350', 'description': '', 'privacy': 'public'})
check(r.status_code == 409 and r.get_json()['error'] == MSG,
      'quem esta num clube nao funda outro')
r = post(bia, '/clubs/join', {'club_id': clube_b})
check(r.status_code == 409 and r.get_json()['error'] == MSG,
      'pedido de entrada em outro clube recusado')
with get_db() as conn:
    check(conn.execute(
        "SELECT COUNT(*) AS n FROM club_join_requests "
        "WHERE username = 'bia350' AND status = 'pending'"
    ).fetchone()['n'] == 0, 'pedido recusado nao nasce pendente')
    code_b = conn.execute(
        "SELECT invite_code FROM clubs WHERE id = ?",
        (clube_b,)).fetchone()['invite_code']
r = post(bia, '/clubs/join-by-code', {'code': code_b})
check(r.status_code == 409 and r.get_json()['error'] == MSG,
      'codigo/link nao fura o cla unico')
r = post(caio, f'/clubs/{clube_b}/invite', {'username': 'bia350'})
check(r.status_code == 409, 'convite p/ quem ja esta num clube recusado')
# Destaque no clube (ana no A).
post(ana, '/purchase', {'item': 'util_club_highlight_30d'})
detalhe = get(ana, f'/clubs/{clube_a}').get_json()
membros = {m['username']: m for m in detalhe['members']}
check(membros['ana350'].get('club_highlight') is True
      and membros['bia350'].get('club_highlight') is False,
      'destaque vigente so p/ quem comprou')
# Lider sai (sucessao), entra em outro via pedido aprovado, volta.
r = post(ana, f'/clubs/{clube_a}/leave')
check(r.status_code == 200, 'lider sai do clube A (sucessao p/ bia)')
r = post(ana, '/clubs/join', {'club_id': clube_b})
check(r.status_code == 200
      and r.get_json().get('pending_approval') is True,
      'sem clube, pedido de entrada funciona')
r = post(caio, f'/clubs/{clube_b}/join_requests/respond',
         {'username': 'ana350', 'accept': True})
check(r.status_code == 200, 'aprovacao entra no B')
r = post(ana, '/clubs/join', {'club_id': clube_a})
check(r.status_code == 409 and r.get_json()['error'] == MSG,
      'ja no B, nao volta direto p/ A')
post(ana, f'/clubs/{clube_b}/leave')
r = post(ana, '/clubs/join', {'club_id': clube_a})
check(r.status_code == 200, 'saiu do B, entra no A de novo')

# Legado em varios clubes: mantem, transicao registrada.
with get_db() as conn:
    conn.execute(
        "INSERT INTO club_members (club_id, username, role) "
        "VALUES (?, 'bia350', 'member')", (clube_b,))
    conn.execute(
        "INSERT INTO club_invites (club_id, inviter, invitee) "
        "VALUES (?, 'caio350', 'bia350')", (clube_b,))
    conn.execute(
        "DELETE FROM schema_migrations WHERE version = ?",
        ('beta350_club_single_transition_v1',))
init_db()
with get_db() as conn:
    n = conn.execute(
        "SELECT COUNT(DISTINCT club_id) AS n FROM club_members "
        "WHERE username = 'bia350'").fetchone()['n']
    convite = conn.execute(
        "SELECT status FROM club_invites WHERE invitee = 'bia350'"
    ).fetchone()['status']
    registro = conn.execute(
        "SELECT value FROM server_state "
        "WHERE key = 'club_single_transition_v1'").fetchone()
check(n == 2, 'legado em 2 clubes mantem os dois (sem expulsao)')
check(convite == 'expired' and registro
      and 'multi_club_users=1' in registro['value'],
      'transicao expira convite pendente e registra contagem')
init_db()
with get_db() as conn:
    n2 = conn.execute(
        "SELECT COUNT(DISTINCT club_id) AS n FROM club_members "
        "WHERE username = 'bia350'").fetchone()['n']
check(n2 == 2, 'transicao 2x nao mexe de novo')
detalhe_b = get(bia, f'/clubs/{clube_b}').get_json()
check(any(m['username'] == 'bia350' for m in detalhe_b['members']),
      'legado segue membro visivel no segundo clube')
r = post(bia, f'/clubs/{clube_b}/leave')
check(r.status_code == 200, 'legado sai de um clube')
r = post(bia, '/clubs/create',
         {'name': 'Clube Delta 350', 'description': '', 'privacy': 'public'})
check(r.status_code == 409,
      'ainda em 1 clube, nao funda outro (precisa sair de todos)')
post(bia, f'/clubs/{clube_a}/leave')
r = post(bia, '/clubs/create',
         {'name': 'Clube Delta 350', 'description': '', 'privacy': 'public'})
check(r.status_code == 200, 'sem clube, funda de novo')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
