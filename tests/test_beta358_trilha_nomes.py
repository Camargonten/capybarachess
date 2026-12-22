"""Beta 358: trilha sonora nova gratis (7 faixas) + nomes originais.

Prova: (1) BGM presente (7 trilhas novas, controles, padrao
ligada ao entrar desde a 359, sem gate premium,
pausa/logout no codigo); playlist
ausente (sem item, sem file input de audio, sem codigo de
playlist) e catalogo 153 IDs sem music_match/playlist; reembolso
da Beta 350 nao repete; bgm_choice 1..7 persiste no perfil;
(2) nomes originais dos bots (oficiais/bonus) em toda superficie,
Super GM Camargo completo, aviso de parodia visivel, migracao de
volta idempotente preservando selo/progresso.

Banco descartavel novo:
    DATABASE_PATH=/tmp/beta358.db python3 tests/test_beta358_trilha_nomes.py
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
os.environ['DATABASE_PATH'] = f'{_tmp}/t358.db'
os.environ.pop('DATABASE_URL', None)
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from core.config import APP_NAME, PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.constants import (  # noqa: E402
    CLASSIC_BONUS_BOTS, CLASSIC_LEGENDS, MISSION_ITEMS, OFFICIAL_BOTS,
    SHOP_ITEMS, bot_name_restoration)
from core.db import get_db, init_db  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!358xyz'


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')

# --- 1) Trilha presente: 7 faixas novas + controles ---
TRILHAS = ['1. Capivara no Tabuleiro (tema do jogo)',
           '2. Funk da Lagoa (funk dançante)',
           '3. Rock do Cavalo Louco (rock animado)',
           '4. Brisa do Pantanal (relaxante)',
           '5. Neon do Xeque-Mate (eletrônica)',
           '6. Samba do Peão (samba brasileiro)',
           '7. Arena dos Reis (épica de torneio)']
for nome in TRILHAS:
    check(f'>{nome}</option>' in tpl, f'selecao tem {nome}')
check('Escolha a Trilha Sonora (7 opções):' in tpl
      and 'id="toggle-music"' in tpl
      and 'Música de Fundo (grátis, também durante a partida)' in tpl
      and 'id="select-bgm-track"' in tpl
      and 'id="music-volume"' in tpl
      and 'onclick="testMusic()"' in tpl and '>Testar Trilha</button>' in tpl,
      'controles Audio & BGM completos')
motor = tpl.split('const MUSIC_TRACKS = {')[1].split('function musicTone')[0]
check(all(re.search(rf'^\s+{n}: \{{ bpm:', motor, re.M) for n in range(1, 8)),
      'MUSIC_TRACKS com 7 faixas (bpm proprio)')
check(len({int(b) for b in re.findall(r'bpm: (\d+)', motor)}) == 7,
      '7 andamentos diferentes')
for antiga in ('Capivara Serena', 'Café & Xadrez', 'Batalha Medieval',
               'Sintetizador 8-Bit'):
    check(antiga not in tpl, f'trilha antiga fora: {antiga}')
check("let musicEnabled = safeStorageGet('capybara-music') !== 'false';"
      in tpl, 'Beta 359: padrao ligada ao entrar; desligada so '
              'se o jogador desligou (false salvo)')
check('function musicAllowedNow()' in tpl
      and "ownsPremium('music_match_penta')" not in tpl
      and 'matchActive && !force' not in tpl,
      'sem gate premium; gratis tambem em partida')
check("document.addEventListener('visibilitychange'" in tpl
      and 'pauseMusicForBackground' in tpl
      and 'resumeMusicOnReturn' in tpl
      and 'stopBackgroundMusic();\n            currentGameId = null;' in tpl,
      'pausa aba oculta/retoma; para no logout')
check('id="toggle-sound"' in tpl and 'function toggleSoundPref' in tpl
      and 'function sfxMove' in tpl and 'function sfxCapture' in tpl
      and 'function sfxCheck' in tpl,
      'sons de lance/captura/xeque independentes')
check('capybara-music-volume' in tpl and 'postProfileSettings({ bgm_choice:'
      in tpl, 'volume persiste no aparelho; faixa no perfil')

# --- playlist fora + catalogo 153 ---
for proibido in ('playlistAudio', 'renderPlaylist', 'playlist-box',
                 'playlist-input', 'addPlaylistFiles', 'music_match_penta',
                 'playlist_penta'):
    check(proibido not in tpl, f'playlist fora do front: {proibido}')
check('accept="audio/*"' not in tpl, 'sem file input de audio')
check('music_match_penta' not in SHOP_ITEMS
      and 'music_match_penta' not in PENTACOIN_ITEMS
      and 'playlist_penta' not in SHOP_ITEMS
      and 'playlist_penta' not in PENTACOIN_ITEMS,
      'itens de musica fora da loja (nao voltam)')
check(len(SHOP_ITEMS) + len(PENTACOIN_ITEMS) + len(MISSION_ITEMS) == 171
      and len(set(SHOP_ITEMS) | set(PENTACOIN_ITEMS)
              | set(MISSION_ITEMS)) == 153,
      'catalogo 171 entradas/153 IDs')

# --- i18n das frases da trilha nos 10 idiomas ---
frases = TRILHAS + ['Áudio',
                    'Efeitos Sonoros & Trilha Sonora',
                    'Música de Fundo (grátis, também durante a partida)',
                    'Escolha a Trilha Sonora (7 opções):',
                    'Volume da música', 'Testar Trilha',
                    'Vale só para a trilha do jogo. '
                    'Não altera os efeitos sonoros.',
                    'Cavanhaque e óculos']
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    data = json.loads(re.search(
        r'__capybaraI18n\.\w+=(\{.*\});?\s*$',
        read('static', 'i18n', f'{lang}.js'), re.S).group(1))
    merged = {}
    for bucket in data.values():
        merged.update(bucket)
    missing = [f for f in frases if f not in merged]
    check(not missing, f'i18n {lang} trilha ({missing})')
    # Juiz 2: chave morta da parodia fora dos 10 i18n (o aviso
    # mora so em /creditos) e sem 'Beta' no compartilhar.
    check(not any('paródias fictícias' in k for k in merged)
          and not any('Capybara Chess Beta' in k
                      or 'Capybara Chess Beta' in str(v)
                      for k, v in merged.items()),
          f'i18n {lang} sem chave morta/Beta visivel')
    check(all(merged[f] != f for f in frases),
          f'i18n {lang} sem portugues vazando')

# --- 2) Nomes originais dos bots ---
check([n for _i, n, _r, _s in OFFICIAL_BOTS] == [
    'Capivarão', 'Pirata', 'Marinheiro', 'Governador', 'Imperador',
    'Pedro', 'Dill', 'Erick', 'Anonimus', 'Super GM Camargo', 'Fish',
    'Rafachess', 'Mendes, rei deles'], 'oficiais com nomes originais')
check([n for n, _r in CLASSIC_BONUS_BOTS] == [
    'Guilhermão do Grau', 'Kri-Kri do Tabuleiro', 'Supi Supimpa',
    'Leitão de Ataque', 'Fier Relâmpago', 'Molina Veloz',
    'Lucas Mitológico', 'Alien de Gotham', 'Júlia Alvoredo',
    'Dama Safira', 'Rainha do Brasil'], 'bonus com nomes originais')
check(CLASSIC_LEGENDS[0] == 'Mágnus Carlão'
      and len(CLASSIC_LEGENDS) == 30,
      'lendas nos nomes-parodia de antes da 354')
for nome in ('Pedro', 'Dill', 'Erick', 'Rafachess', 'Mendes, rei deles',
             'Super GM Camargo'):
    check(f'data-name="{nome}"' in tpl, f'grade: {nome}')
check(all(x not in tpl for x in (
          'paródias fictícias', 'personagens fictícios',
          'Mestre Nacional (título', 'selo interno',
          'conquistas internas do jogo')),
      'sem juridiquês na tela do jogo (pedido do Gabriel)')
check('paródias fictícias' in read('templates', 'index.html', 'legal',
                                  'credits.html'),
      'aviso de parodia em /creditos')
for ficticio in ('Capitão Pedra', 'Mestre do Rio', 'Cavalo Elétrico',
                 'Capivara Carinhosa', 'Rei da Lagoa'):
    check(ficticio not in tpl, f'nome ficticio fora da tela: {ficticio}')
check(bot_name_restoration('Capitão Pedra') == 'Pedro'
      and bot_name_restoration('Rei da Lagoa') == 'Mendes, rei deles'
      and bot_name_restoration('Camargo') == 'Super GM Camargo'
      and bot_name_restoration('Pedro') is None,
      'mapa de restauracao (idempotente)')

# --- back: bgm_choice persiste 1..7 ---
c = app.test_client()
c.environ_base['REMOTE_ADDR'] = '10.8.0.1'
r = c.post('/register', json={
    'username': 'trilha358', 'password': PW,
    'birthdate_parts': {'day': 7, 'month': 5, 'year': 1990},
    'terms_accepted': True, 'terms_version': TERMS_VERSION,
    'privacy_accepted': True, 'privacy_version': PRIVACY_VERSION})
check(r.status_code == 200, f'cadastro ({r.status_code})')
r = c.post('/profile/settings', json={'bgm_choice': 7})
check(r.status_code == 200 and r.get_json().get('bgm_choice') == 7,
      'bgm_choice 7 grava e volta')
r = c.get('/auth/me')
check(r.get_json().get('bgm_choice') == 7, '/auth/me devolve bgm_choice 7')
r = c.post('/profile/settings', json={'bgm_choice': 3})
check(r.status_code == 200 and r.get_json().get('bgm_choice') == 3,
      'valor antigo 1..4 segue valido')
r = c.post('/profile/settings', json={'bgm_choice': 8})
check(r.status_code == 400, 'bgm_choice 8 recusado')

# --- migracao de volta + reembolso nao repete ---
# Simula base 354-357: nome ficticio gravado, selo/progresso ganhos,
# pentacoins do reembolso ja no saldo e marcador da 350 aplicado.
with get_db() as conn:
    conn.execute(
        "INSERT INTO users (username, password, coins, pentacoins,"
        " inventory) VALUES ('volta358', 'x', 100, 21, '[\"frame_oak\"]')")
    conn.execute(
        "INSERT INTO classic_bots (username, bot_number, mode, name_pt,"
        " name_en, name_es, name_fr, rating, style) VALUES"
        " ('volta358', 36, 'blitz', 'Capitão Pedra', 'Capitão Pedra',"
        " 'Capitão Pedra', 'Capitão Pedra', 2300, 'Tático'),"
        " ('volta358', 701, 'blitz', 'Capivara do Grau',"
        " 'Capivara do Grau', 'Capivara do Grau', 'Capivara do Grau',"
        " 1750, 'Criativo')")
    conn.execute(
        "INSERT INTO games (white_user, black_user, creator_user)"
        " VALUES ('volta358', 'Bot: Capitão Pedra', 'volta358'),"
        " ('volta358', 'Bot: Rei da Lagoa', 'volta358')")
    # progresso por numero: linha do classic_bots (rating/estilo)
    # e participante de torneio com nome ficticio gravado.
    conn.execute(
        "INSERT INTO bot_tournament_players (tournament_id, slot, kind,"
        " bot_number, name, rating, seed) VALUES (1, 1, 'bot', 13,"
        " 'Rei da Lagoa', 1967, 1)")
    conn.execute("DELETE FROM schema_migrations WHERE version = ?",
                 ('bot_original_names_v1',))
init_db()
init_db()  # 2x: idempotente, sem pagar de novo nem renomear errado
with get_db() as conn:
    nomes = [r[0] for r in conn.execute(
        "SELECT name_pt FROM classic_bots WHERE username='volta358'"
        " ORDER BY bot_number")]
    jogos = [r[0] for r in conn.execute(
        "SELECT black_user FROM games WHERE white_user='volta358'"
        " ORDER BY id")]
    saldo, inv = conn.execute(
        "SELECT pentacoins, inventory FROM users"
        " WHERE username='volta358'").fetchone()
    progresso = [tuple(r) for r in conn.execute(
        "SELECT bot_number, rating, style FROM classic_bots"
        " WHERE username='volta358' ORDER BY bot_number")]
    torneio = [r[0] for r in conn.execute(
        "SELECT name FROM bot_tournament_players WHERE tournament_id=1")]
check(nomes == ['Pedro', 'Guilhermão do Grau'],
      f'classic_bots renomeado de volta ({nomes})')
check(jogos == ['Bot: Pedro', 'Bot: Mendes, rei deles'],
      f'games renomeado de volta ({jogos})')
check(saldo == 21 and json.loads(inv) == ['frame_oak'],
      'reembolso antigo nao repete; saldo/inventario intactos')
check(progresso == [(36, 2300, 'Tático'), (701, 1750, 'Criativo')],
      f'progresso por numero preservado ({progresso})')
check(torneio == ['Mendes, rei deles'],
      f'torneio renomeado de volta ({torneio})')

# --- 6) Nome colorido em toda superficie + adesivo premium ---
check(tpl.count('nameEffectClassOf(') >= 5
      and 'identity.nameEffect' in tpl
      and 'state.black_name_effect' in tpl,
      'front aplica cor: ranking/Bermuda/busca/clube/partida')
css = read('static', 'capybara-beta.css')
# Beta 359: Gabriel mandou voltar ao design original (357);
# sublinhado/sombra da 358 sairam, cores claro/escuro ficam.
check('text-underline-offset' not in css
      and '[data-theme="light"] .name-color-mata' in css,
      'nome colorido design original 357 (sem sublinhado 358)')
with get_db() as conn:
    conn.execute(
        "UPDATE users SET active_name_effect='name_color_ipe',"
        " inventory=? WHERE username='volta358'",
        (json.dumps(['name_color_ipe', 'stickers_penta']),))
    conn.commit()
rank = c.get('/ranking/online?mode=blitz').get_json()['ranking']
me = [r for r in rank if r['username'] == 'volta358']
check(me and me[0].get('active_name_effect') == 'name_color_ipe',
      f"ranking online traz nome colorido ({me})")
busca = c.get('/ranking/search?q=volta358&kind=online&mode=blitz'
              ).get_json()['results']
check(busca and busca[0].get('active_name_effect')
      == 'name_color_ipe', 'busca no ranking traz nome colorido')
bermuda = c.get('/classic/ranking?mode=blitz').get_json()
jogadores = [r for r in bermuda.get('players', [])
             if r['username'] == 'volta358']
check(jogadores and jogadores[0].get('active_name_effect')
      == 'name_color_ipe',
      f"Bermuda traz nome colorido ({jogadores})")
from core.pentacoin import (  # noqa: E402
    STICKER_IDS, parse_sticker_token, resolve_sticker)
check('premium_ouro' in STICKER_IDS and 'dama' not in STICKER_IDS
      and parse_sticker_token('[sticker:dama]') == 'dama',
      'adesivo premium entra, antigo sai (historico legivel)')
with get_db() as conn:
    token, erro = resolve_sticker(
        conn, 'volta358', {'sticker': 'premium_ouro'})
    token_velho, erro_velho = resolve_sticker(
        conn, 'volta358', {'sticker': 'dama'})
check(token == '[sticker:premium_ouro]' and erro is None
      and token_velho is None and erro_velho is not None,
      'quem tinha o pacote usa o premium sem pagar de novo')
svg = read('static', 'stickers', 'premium_ouro.svg')
check('PREMIUM' in svg and 'prefers-reduced-motion' in svg
      and 'shineSweep' in svg,
      'adesivo dourado animado respeita reducao de movimento')
check('premium_ouro' in tpl and "match[1] === 'dama'" in tpl
      and not os.path.exists(os.path.join(
          ROOT, 'static', 'stickers', 'dama.svg')),
      'front: painel novo, historico migra, arquivo velho fora')
check(all(x not in tpl for x in (
        'cburnett', 'Do mais barato ao mais caro',
        'credenciais OAuth', 'conforme os termos')),
      'sem informacao beta/tecnica nas telas (Gabriel)')

# --- Juiz 2 volta: Beta visivel, Molina, nome colorido social ---
check(APP_NAME == 'Capybara Chess'
      and '>Beta<' not in tpl and 'Chess Beta' not in tpl
      and '<h1 class="sr-only">Capybara Chess</h1>' in tpl
      and 'Capybara Chess Beta' not in read(
          'static', 'capybara-beta.js'),
      'sem selo/texto Beta na tela, title (APP_NAME) e compartilhar')
from core.bot_identity import CLASSIC_COUNTRY_NAMES  # noqa: E402
check(CLASSIC_COUNTRY_NAMES['ES'][1][1] == 'Molina'
      and 'Serrano' not in CLASSIC_COUNTRY_NAMES['ES'][1],
      'sobrenome espanhol restaurado: Molina (era Serrano na 358)')
check('nameEffectClassOf(detail.active_name_effect)' in tpl
      and 'nameEffectClassOf(m.sender_name_effect)' in tpl
      and 'nameEffectClassOf(item.sender_name_effect)' in tpl,
      'front aplica cor: amigos/pedidos e chats clube/guerra/partida')
with get_db() as conn:
    conn.execute(
        "INSERT INTO users (username, password, active_name_effect)"
        " VALUES ('pedido358', 'x', 'name_color_mata'),"
        " ('corrupto358', 'x', 'efeito_lixo')")
    conn.execute(
        "INSERT INTO friend_requests (sender, recipient, status)"
        " VALUES ('volta358', 'trilha358', 'accepted'),"
        " ('pedido358', 'trilha358', 'pending'),"
        " ('corrupto358', 'trilha358', 'pending')")
    conn.commit()
amigos = c.get('/friends').get_json()
det = {d['username']: d for d in amigos['friend_details']}
ped = {d['username']: d for d in amigos['incoming_details']}
check(det.get('volta358', {}).get('active_name_effect')
      == 'name_color_ipe',
      f"lista de amigos traz nome colorido ({det.get('volta358')})")
check(ped.get('pedido358', {}).get('active_name_effect')
      == 'name_color_mata'
      and ped.get('corrupto358', {}).get('active_name_effect') == '',
      f'pedidos trazem nome colorido validado ({ped})')
with get_db() as conn:
    cur = conn.execute(
        "INSERT INTO clubs (name, leader) VALUES ('Clube 358',"
        " 'trilha358')")
    clube_id = cur.lastrowid
    cur = conn.execute(
        "INSERT INTO clubs (name, leader) VALUES ('Rival 358',"
        " 'volta358')")
    rival_id = cur.lastrowid
    conn.execute(
        "INSERT INTO club_members (club_id, username, role) VALUES"
        " (?, 'trilha358', 'leader'), (?, 'volta358', 'member')",
        (clube_id, clube_id))
    conn.execute(
        "INSERT INTO club_messages (club_id, sender, content)"
        " VALUES (?, 'volta358', 'oi clube')", (clube_id,))
    cur = conn.execute(
        "INSERT INTO club_wars (club_a, club_b, status, created_by,"
        " ends_at) VALUES (?, ?, 'active', 'trilha358',"
        " '2999-01-01 00:00:00')", (clube_id, rival_id))
    guerra_id = cur.lastrowid
    conn.execute(
        "INSERT INTO club_war_messages (war_id, club_id, sender,"
        " content) VALUES (?, ?, 'volta358', 'oi guerra')",
        (guerra_id, clube_id))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user,"
        " creator_user, game_type, status) VALUES ('g358chat',"
        " 'trilha358', 'volta358', 'trilha358', 'pvp', 'active')")
    conn.execute(
        "INSERT INTO game_chat (game_id, sender, message) VALUES"
        " ('g358chat', 'volta358', 'oi partida')")
    conn.commit()
detalhe = c.get(f'/clubs/{clube_id}').get_json()
msgs_clube = [m for m in detalhe.get('messages', [])
              if m.get('sender') == 'volta358']
check(msgs_clube and msgs_clube[0].get('sender_name_effect')
      == 'name_color_ipe',
      f'chat do clube traz nome colorido ({msgs_clube})')
membros = {m['username']: m for m in detalhe.get('members', [])}
check(membros.get('volta358', {}).get('active_name_effect')
      == 'name_color_ipe',
      'lista de membros do clube traz nome colorido')
guerra = (detalhe.get('extra') or {}).get('current_war') or {}
msgs_guerra = [m for m in guerra.get('messages', [])
               if m.get('sender') == 'volta358']
check(msgs_guerra and msgs_guerra[0].get('sender_name_effect')
      == 'name_color_ipe',
      f'chat da guerra traz nome colorido ({msgs_guerra})')
chat = c.get('/game/g358chat/chat').get_json()
msgs_partida = [m for m in chat.get('messages', [])
                if m.get('sender') == 'volta358']
check(msgs_partida and msgs_partida[0].get('sender_name_effect')
      == 'name_color_ipe',
      f'chat da partida traz nome colorido ({msgs_partida})')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Beta 358 trilha/nomes: tudo ok')
