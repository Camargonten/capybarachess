"""Rodada 350: catalogo 48 novos, remocao musica/playlist, nome.

Prova: (1) 48 itens so camarcoins com precos exatos back=front,
nomes nos 10 idiomas, mapas do front/CSS/SW e assets no disco;
(2) migracao de remocao: reembolso integral 6/10/16P uma vez so
(init_db 2x nao paga em dobro), presente entre jogadores pendente
estornado em pentacoins, presente do painel convertido, inventario
corrompido intacto, backfill do name_effect_penta; (3) slot de
nome: equipar/desequipar cor e brilho, sem posse recusado, payload
/auth/me e perfil publico, compra/presente do nome colorido,
bgm_choice (Beta 358: grava de novo, 1..7).
"""
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_tmp = tempfile.mkdtemp()
os.environ['DATABASE_PATH'] = f'{_tmp}/t350.db'
os.environ.pop('DATABASE_URL', None)
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.constants import NAME_EFFECT_ITEMS, SHOP_ITEMS  # noqa: E402
from core.db import get_db, init_db  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!350xyz'

TEMAS = [
    ('jardim', 'Jardim das Abelhas', 120),
    ('biblioteca', 'Biblioteca do Clube', 180),
    ('farol', 'Farol da Costa', 240),
    ('varzea', 'Futebol de Várzea', 300),
    ('cerrado', 'Cerrado em Flor', 360),
    ('serra', 'Serra da Neblina', 420),
    ('sertao', 'Sertão do Sol', 480),
    ('capoeira', 'Roda de Capoeira', 540),
    ('maria_fumaca', 'Maria Fumaça', 600),
    ('lencois', 'Lençóis de Areia', 660),
    ('frevo', 'Frevo Colorido', 720),
    ('boi_bumba', 'Boi Bumbá', 780),
    ('egito', 'Areias do Egito', 840),
    ('estrelada', 'Noite Estrelada', 900),
    ('amazonia', 'Amazônia Viva', 960),
]
NOMES = [('name_color_mata', 'Nome Verde-Mata', 300),
         ('name_color_atlantico', 'Nome Azul-Atlântico', 450),
         ('name_color_ipe', 'Nome Roxo Ipê', 600)]
NOVOS = {}
for _slug, _tema, _base in TEMAS:
    NOVOS[f'frame_{_slug}'] = (f'Moldura {_tema}', _base)
    NOVOS[f'banner_{_slug}'] = (f'Capa {_tema}', _base + 60)
    NOVOS[f'skin_{_slug}'] = (f'Peças {_tema}', _base + 120)
for _id, _nome, _preco in NOMES:
    NOVOS[_id] = (_nome, _preco)


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


HTML = read('templates', 'index.html', 'index.html')
CSS = read('static', 'capybara-beta.css')
SW = read('static', 'sw.js')

# --- 1) Catalogo ---------------------------------------------------
check(len(NOVOS) == 48 and sum(p for _n, p in NOVOS.values()) == 28350,
      '48 itens, total 28.350 camarcoins')
check((len(SHOP_ITEMS), len(PENTACOIN_ITEMS)) == (104, 57),
      'back: 104 camarcoin + 57 pentacoin (com 12 utilidades)')
check(all(SHOP_ITEMS[i] == p and i not in PENTACOIN_ITEMS
          for i, (_n, p) in NOVOS.items()),
      '48 puros em camarcoins, precos exatos, fora do penta')
check('music_match_penta' not in SHOP_ITEMS
      and 'music_match_penta' not in PENTACOIN_ITEMS
      and 'playlist_penta' not in SHOP_ITEMS
      and 'playlist_penta' not in PENTACOIN_ITEMS,
      'musica/playlist fora dos catalogos do servidor')
catalogo = HTML.split('const shopCatalog = [')[1].split('\n        ];')[0]
front = {i: (n, int(p)) for i, n, p in re.findall(
    r"\['([a-z0-9_]+)', '([^']+)', (\d+)\]", catalogo)}
check(len(front) == 153, f'front: shopCatalog com 153 itens ({len(front)})')
check(all(front.get(i) == (n, p) for i, (n, p) in NOVOS.items()),
      'front = back nos 48 (nome PT e preco)')
check('music_match_penta' not in front and 'playlist_penta' not in front,
      'musica/playlist fora do shopCatalog')
for slug, _tema, _base in TEMAS:
    check(f"banner_{slug}: 'banners/banner_{slug}.svg'" in HTML
          and f"'frame_{slug}'" in HTML.split('FRAME_IDS')[1].split(']);')[0]
          and f"'{slug}'" in HTML.split('PIECE_SKIN_FOLDERS')[1].split(']);')[0]
          and CSS.count(f'.frame-frame_{slug}::after') == 2
          and f"'banner_{slug}'" in SW and f"'frame_{slug}'" in SW
          and f"'{slug}'" in SW,
          f'conjunto {slug} nos mapas/CSS(2 blocos)/precache')
check(all(f'.name-color-{c} {{' in CSS
          for c in ('mata', 'atlantico', 'ipe'))
      and 'NAME_COLOR_ITEMS' in HTML
      and 'active_name_effect' in HTML,
      'classes de nome colorido + slot no front')
# Beta 358: BGM gratis de volta (7 faixas novas); playlist fora.
check('playlist-box' not in HTML and 'playlistAudio' not in HTML
      and 'id="toggle-music"' in HTML and 'select-bgm-track' in HTML
      and 'id="music-volume"' in HTML
      and 'function sfxMove' in HTML and 'function sfxCapture' in HTML
      and 'function sfxCheck' in HTML and 'id="toggle-sound"' in HTML,
      'front com BGM gratis, sem playlist, sons do jogo intactos')
check(all(k in HTML for k in ('capybara-music', 'capybara-music-volume',
                              'capybara-playlist-names')),
      'limpeza das chaves antigas no boot')

# Assets dos 48 no disco (arte da rodada; faltante reprova nomeado).
faltando = []
for slug, _tema, _base in TEMAS:
    for rel in (f'static/frames/frame_{slug}.svg',
                f'static/banners/banner_{slug}.svg'):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            faltando.append(rel)
    for peca in ('wK', 'wQ', 'wR', 'wB', 'wN', 'wP',
                 'bK', 'bQ', 'bR', 'bB', 'bN', 'bP'):
        rel = f'static/skins/{slug}/{peca}.svg'
        if not os.path.isfile(os.path.join(ROOT, rel)):
            faltando.append(rel)
check(not faltando,
      f'210 SVG novos no disco (faltando {len(faltando)}: {faltando[:5]})')

# i18n: 48 nomes + frases novas nos 10; chaves de musica fora.
for lang in ('en', 'es', 'fr', 'de', 'ru', 'hi', 'zh', 'uk', 'tr', 'ar'):
    data = json.loads(re.search(r'=(\{.*\});?\s*$',
                                read('static', 'i18n', f'{lang}.js'),
                                re.S).group(1))
    uniao = set()
    for secao in data.values():
        uniao |= set(secao)
    # Beta 358: trilha gratis de volta (chaves de BGM presentes);
    # itens de musica/playlist seguem fora. Uniao 2397.
    check(len(uniao) == 2397
          and all(nome in data['additional']
                  and data['additional'][nome].strip()
                  for nome, _p in NOVOS.values())
          and all(frase in data['additional'] for frase in
                  ('Áudio', 'Efeitos Sonoros', 'Nome colorido'))
          and all(frase in uniao for frase in
                  ('Áudio & BGM', 'Volume da música', 'Testar Trilha'))
          and not any(frase in uniao for frase in
                      ('Música durante a partida',
                       'Playlist do aparelho')),
          f'i18n {lang}: uniao 2397, 48 nomes, BGM de volta sem item')

# --- 2) Migracao ----------------------------------------------------
def seed_user(nome, inventory, pentacoins=0, active=''):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO users (username, password, coins, pentacoins,"
            " inventory, active_name_effect) VALUES (?, 'x', 100, ?, ?, ?)",
            (nome, pentacoins,
             inventory if isinstance(inventory, str)
             else json.dumps(inventory), active))


seed_user('dono350', ['music_match_penta', 'playlist_penta', 'frame_oak',
                      'name_effect_penta'], pentacoins=5)
seed_user('so_playlist350', ['playlist_penta'])
seed_user('sem_item350', ['frame_oak'])
seed_user('corrompido350', 'lixo-nao-json', pentacoins=3)
seed_user('remetente350', [])
seed_user('brilho350', ['name_effect_penta'])
with get_db() as conn:
    conn.execute(
        "INSERT INTO gift_requests (sender, recipient, item_id,"
        " item_price, fee, status) VALUES"
        " ('remetente350', 'dono350', 'playlist_penta', 10, 1, 'pending'),"
        " ('remetente350', 'sem_item350', 'music_match_penta', 6, 1,"
        "  'pending'),"
        " ('remetente350', 'dono350', 'frame_oak', 90, 50, 'pending'),"
        " ('remetente350', 'dono350', 'playlist_penta', 10, 1, 'accepted')")
    conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, item_id, amount,"
        " sent_by, status, expires_at) VALUES"
        " ('dono350', 'item', 'playlist_penta', 1, 'painel', 'pending',"
        "  '2999-01-01'),"
        " ('sem_item350', 'item', 'music_match_penta', 1, 'painel',"
        "  'pending', '2999-01-01'),"
        " ('dono350', 'item', 'music_match_penta', 1, 'painel', 'claimed',"
        "  '2999-01-01')")
    # Simula base anterior a rodada: marcador ainda nao aplicado.
    conn.execute("DELETE FROM schema_migrations WHERE version = ?",
                 ('beta350_removed_music_refund_v1',))


def estado():
    with get_db() as conn:
        users = {r['username']: (r['pentacoins'], r['inventory'],
                                 r['active_name_effect'])
                 for r in conn.execute(
                     "SELECT username, pentacoins, inventory,"
                     " active_name_effect FROM users WHERE username"
                     " LIKE '%350'").fetchall()}
        gifts = [tuple(r) for r in conn.execute(
            "SELECT item_id, status FROM gift_requests ORDER BY id")]
        panel = [tuple(r) for r in conn.execute(
            "SELECT item_id, status FROM player_gifts ORDER BY id")]
    return users, gifts, panel


init_db()
users, gifts, panel = estado()
check(users['dono350'][0] == 5 + 16 + 10,
      f"dono350: 5+16 reembolso+10 painel = 31 (veio {users['dono350'][0]})")
check(json.loads(users['dono350'][1]) == ['frame_oak', 'name_effect_penta']
      and users['dono350'][2] == 'name_effect_penta',
      'dono350: ids removidos, resto intacto, backfill do brilho')
check(users['so_playlist350'][0] == 10
      and json.loads(users['so_playlist350'][1]) == [],
      'so_playlist350: +10P, inventario limpo')
check(users['sem_item350'][0] == 6
      and json.loads(users['sem_item350'][1]) == ['frame_oak'],
      'sem_item350: so o presente do painel convertido (+6P)')
check(users['corrompido350'][:2] == (3, 'lixo-nao-json'),
      'inventario corrompido intacto, sem reembolso nem quebra')
check(users['remetente350'][0] == 11 + 7,
      'remetente350: estorno preco+taxa em pentacoins (11+7)')
check(users['brilho350'][2] == 'name_effect_penta',
      'brilho350: backfill do slot sem mudar o visual')
check(gifts == [('playlist_penta', 'declined'),
                ('music_match_penta', 'declined'),
                ('frame_oak', 'pending'),
                ('playlist_penta', 'accepted')],
      f'presentes entre jogadores encerrados so os pendentes de musica {gifts}')
check(panel == [('playlist_penta', 'claimed'),
                ('music_match_penta', 'claimed'),
                ('music_match_penta', 'claimed')],
      f'presentes do painel convertidos (sem irresgatavel) {panel}')
init_db()
check(estado() == (users, gifts, panel),
      'migracao 2x: sem pagar em dobro (estado identico)')

# --- 3) Slot de nome / compra / presente / settings -----------------
limiter._requests.clear()
c = app.test_client()
r = c.post('/register', json={'username': 'nome350', 'password': PW, 'birthdate': '1990-01-01', 'terms_accepted': True,
        'terms_version': TERMS_VERSION, 'privacy_accepted': True,
        'privacy_version': PRIVACY_VERSION})
check(r.status_code == 200, 'registro nome350')
limiter._requests.clear()
c2 = app.test_client()
r = c2.post('/register', json={'username': 'amigo350', 'password': PW, 'birthdate': '1990-01-01', 'terms_accepted': True,
        'terms_version': TERMS_VERSION, 'privacy_accepted': True,
        'privacy_version': PRIVACY_VERSION})
check(r.status_code == 200, 'registro amigo350')
with get_db() as conn:
    conn.execute(
        "UPDATE users SET coins = 5000, inventory = ?"
        " WHERE username = 'nome350'",
        (json.dumps(['name_color_mata', 'name_color_ipe',
                     'name_effect_penta', 'aura_penta']),))
    conn.execute(
        "INSERT INTO friend_requests (sender, recipient, status)"
        " VALUES ('nome350', 'amigo350', 'accepted')")


def equip(body):
    limiter._requests.clear()
    return c.post('/profile/equip', json=body)


r = equip({'item': 'name_color_mata'})
check(r.status_code == 200
      and r.get_json()['active_name_effect'] == 'name_color_mata',
      'equipar nome verde-mata')
limiter._requests.clear()
me = c.get('/auth/me').get_json()
check(me['active_name_effect'] == 'name_color_mata'
      and me.get('bgm_choice') == 1,
      '/auth/me: slot equipado e bgm_choice padrao (Beta 358)')
limiter._requests.clear()
perfil = c.get('/players/nome350?fields=modal').get_json()
check(perfil['active_name_effect'] == 'name_color_mata'
      and perfil['name_effect'] is False,
      'perfil publico: id equipado, booleano do brilho falso')
r = equip({'item': 'name_effect_penta'})
check(r.status_code == 200
      and r.get_json()['active_name_effect'] == 'name_effect_penta',
      'trocar cor pelo brilho penta no mesmo slot')
limiter._requests.clear()
perfil = c.get('/players/nome350?fields=modal').get_json()
check(perfil['name_effect'] is True, 'perfil: booleano do brilho equipado')
r = equip({'item': '', 'slot': 'name'})
check(r.status_code == 200
      and r.get_json()['active_name_effect'] == '',
      'desequipar slot name')
r = equip({'item': 'name_color_atlantico'})
check(r.status_code == 400, 'equipar sem posse recusado')
r = equip({'item': 'aura_penta'})
check(r.status_code == 400, 'aura segue nao equipavel')
check(NAME_EFFECT_ITEMS == {'name_effect_penta', 'name_color_mata',
                            'name_color_atlantico', 'name_color_ipe'},
      'allowlist do slot de nome')

limiter._requests.clear()
r = c.post('/profile/settings', json={'bgm_choice': 2})
check(r.status_code == 200 and r.get_json().get('bgm_choice') == 2,
      'settings: bgm_choice grava de novo (Beta 358)')
limiter._requests.clear()
r = c.post('/purchase', json={'item': 'playlist_penta'})
check(r.status_code == 400, 'compra de item removido recusada')
limiter._requests.clear()
_q = (c.post('/shop/quote', json={'item': 'name_color_atlantico'})
      .get_json() or {}).get('quote') or {}
limiter._requests.clear()
r = c.post('/purchase', json={'item': 'name_color_atlantico',
                              'quote_token': _q.get('quote_token')})
check(r.status_code == 200, 'compra nome azul-atlantico (450 camarcoins)')
limiter._requests.clear()
_q = (c.post('/gifts/quote', json={'recipient': 'amigo350',
                                   'item_id': 'name_color_ipe',
                                   'currency': 'camarcoins'})
      .get_json() or {}).get('quote') or {}
limiter._requests.clear()
r = c.post('/gifts', json={'recipient': 'amigo350',
                           'item_id': 'name_color_ipe',
                           'currency': 'camarcoins', 'message': 'oi',
                           'quote_token': _q.get('quote_token')})
check(r.status_code == 200
      and r.get_json()['total_charged'] == 600 + 50,
      f"presente nome roxo ipe cobrado em camarcoins ({r.status_code})")
limiter._requests.clear()
r = c.post('/gifts', json={'recipient': 'amigo350',
                           'item_id': 'music_match_penta',
                           'currency': 'pentacoins', 'message': 'oi'})
check(r.status_code == 400, 'presente de item removido recusado')

print(f'\n{len(errors)} FALHA(S)' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
