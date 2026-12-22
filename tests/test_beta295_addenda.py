"""Beta 295: adendos do Gabriel (loja premium, diplomas, bot/Rei da Lagoa,
relogio, coordenadas, analise, voltar ao menu, login, ABC, Kids,
problemas resolvidos, i18n dinamico e musica).

Rodar com banco descartavel:
    DATABASE_PATH=/tmp/beta296_addenda.db python tests/test_beta296_addenda.py
"""
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')
os.environ.setdefault('DATABASE_PATH', '/tmp/beta296_addenda.db')
if os.path.exists(os.environ['DATABASE_PATH']):
    os.unlink(os.environ['DATABASE_PATH'])

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8',
              errors='ignore') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')
beta_js = read('static', 'capybara-beta.js')
studies_js = read('static', 'capybara-studies.js')
kids_js = read('static', 'capybara-kids.js')
abc_js = read('static', 'capybara-abc.js')

# --- Loja premium: sem aba separada, aba certa, previa real --------
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402

check('tab-shop-premium' not in tpl and 'renderPentacoinShop' not in tpl,
      'sem aba Pentacoin Premium separada')
check("currentShopCategory === 'banners' ? id.startsWith('banner_')" in tpl
      and "PENTA_UTILITIES.includes(id)" in tpl,
      'premium filtrado pela aba da categoria (utilidades em Molduras)')
# Ciclo 4 (c): captura tambem os 12 dual-price brasileiros (front em
# camarcoins = 90 x pentacoins); penta puro segue preco igual em P.
catalog = dict(re.findall(r"\['((?:banner|skin|frame)_penta_\w+|"
                          r"(?:name_effect|aura|showcase_slot|stickers)_penta|"
                          r"(?:banner|skin|frame)_(?:rio|pantanal|cafe|carnaval|junina|sakura))',"
                          r" '[^']+', (\d+)\]", tpl))
_brasileiros = {k for k in PENTACOIN_ITEMS if 'penta' not in k}
check(set(catalog) == set(PENTACOIN_ITEMS) and len(catalog) == 52
      and len(_brasileiros) == 18  # Ciclo 9: +3 Sakura dual; Ciclo 8: +3 Junina dual
      and all(int(catalog[k]) == (90 * v if k in _brasileiros else v)
              for k, v in PENTACOIN_ITEMS.items()),
      'catalogo da loja = PENTACOIN_ITEMS (52; rodada 350: -2 musica; Ciclo 9: +3 Sakura; Ciclo 8: +3 Junina; brasileiros camar=90xP)')
for item in PENTACOIN_ITEMS:
    if item.startswith('banner_penta_'):
        path = os.path.join(ROOT, 'static', 'banners', item + '.svg')
        check(os.path.isfile(path) and os.path.getsize(path) > 800,
              f'capa premium com arte propria: {item}')
        check('>P<' not in read('static', 'banners', item + '.svg'),
              f'capa premium sem P generico: {item}')
    elif item.startswith('skin_penta_'):
        folder = item[len('skin_'):]
        pieces = [f'{c}{p}.svg' for c in 'wb' for p in 'PNBRQK']
        check(all(os.path.isfile(os.path.join(
            ROOT, 'static', 'skins', folder, piece)) for piece in pieces),
            f'skin premium com 12 pecas reais: {item}')
        check(f"'{folder}'" in tpl, f'skin premium conhecida do cliente: {item}')
    elif item.startswith('frame_penta_'):
        check(f'.frame-{item}' in css, f'moldura premium com estilo: {item}')
check('penta-name-effect' in tpl and 'penta-aura' in tpl
      and 'pentaUtilityPreview' in tpl,
      'nome brilhante/aura com previa e efeito visivel')

# --- Diplomas: resgatar + fixar acessiveis --------------------------
check("fetch('/achievements/diplomas/claim'" in tpl
      and "fetch('/achievements/showcase'" in tpl
      and 'toggleShowcaseItem' in tpl,
      'diploma resgata e fixa na vitrine pelo cliente')

# --- Forca do bot separada + Rei da Lagoa ---------------------------------
check('btn-start-stockfish' in tpl and 'startStockfishMatch' in tpl
      and 'customEngineRating = null' in tpl,
      'barrinha so cria partida contra Stockfish generico')
game_py = read('blueprints', 'game.py')
check('GAME_BOT_OFFICIAL_MAX_NUMBER = 13' in game_py,
      'Rei da Lagoa (bot 13) oficial jogavel, nao cai no aviso Bermuda')

# --- Coordenadas + guia ----------------------------------------------
check('study-coords-view' in tpl and 'COORDS_TEXTS' in tpl
      and "orientation === 'white' ? 'abcdefgh' : 'hgfedcba'" in tpl,
      'coordenadas de brancas e pretas em Estudos')
check('Rei da Lagoa' in tpl and 'missões do dia' in tpl.lower()
      or 'Missões do dia' in tpl, 'guia cita funcoes atuais')

# --- Analise: descricao visivel + grade alinhada ---------------------
check('grid-cols-[minmax(0,1fr)_3.5rem_3.5rem]' in tpl,
      'tabela de minerais alinhada no celular')

# --- Voltar ao Menu em todos os caminhos -----------------------------
post = tpl[tpl.index('id="post-game-controls"'):]
check(post.index('id="btn-return-menu"') < post.index('Revisar'),
      'pos-partida: Voltar ao Menu primeiro')
check('#post-game-controls > * { flex: none; }' in css
      and '#btn-return-menu { order: -1; flex: none; }' in css,
      'folha mobile nao encolhe o Voltar ao Menu')
check(tpl.index('id="replay-return-menu"')
      < tpl.index('id="replay-exit-button"'),
      'analise/replay: Voltar ao Menu primeiro')
check('id="timeout-back-bar"' in tpl and 'leaveAfterTimeout()' in tpl,
      'timeout tem Voltar ao Menu')
check('exitSpectatorGame()' in tpl, 'espectador tem saida pro menu')

# --- Login sem flash --------------------------------------------------
check('id="auth-screen" class="hidden ' in tpl,
      'tela de login nasce escondida (sem flash logado)')
check("document.getElementById('boot-loading')?.remove();" in tpl
      and "showOnlyScreen('auth-screen')" in tpl,
      'splash ate resolver sessao; login so sem sessao/logout')

# --- ABC: posicoes legais, conceito demonstrável ----------------------
import chess  # noqa: E402

chapters = re.findall(
    r"\{ id: '(\w+)', icon: (?:'\w+'|null), demoPath: \[[^\]]+\], "
    r"pieces: \{([^}]+)\}, from: (?:'(\w+)'|null), "
    r"targets: \['(\w+)'\]([^}]*)\}", abc_js)
check(len(chapters) >= 20, f'ABC auditado: {len(chapters)} capitulos')
for cid, pieces, frm, target, extra in chapters:
    if not frm:
        continue
    board = chess.Board(fen=None)
    for square, piece in re.findall(r"(\w+): '(\w+)'", pieces):
        symbol = piece[1] if piece[0] == 'w' else piece[1].lower()
        board.set_piece_at(chess.parse_square(square),
                           chess.Piece.from_symbol(symbol))
    mover = board.piece_at(chess.parse_square(frm))
    board.turn = mover.color if mover else chess.WHITE
    opp_king = board.king(not board.turn)
    check(opp_king is None
          or not board.is_attacked_by(board.turn, opp_king),
          f'ABC {cid}: adversario nao comeca em xeque')
    if cid in ('castling', 'enpassant'):
        continue  # direitos/ep nao vem no mapa de pecas; demo trata
    move = chess.Move(chess.parse_square(frm),
                      chess.parse_square(target),
                      promotion=chess.QUEEN if 'promoteTo' in extra else None)
    legal = (move in board.legal_moves if board.king(board.turn)
             else move in board.pseudo_legal_moves)
    check(legal, f'ABC {cid}: lance pedido legal')
check("pieces: { d1: 'wR', e6: 'bK', e8: 'bQ', a1: 'wK' }" in abc_js,
      'ABC espeto: torre fora da coluna do rei (Re1+ e o espeto)')

# --- Kids: so embaralhar a memoria ------------------------------------
check('deck = MEMORY_DECK.slice()' in kids_js
      and 'Math.random() * (i + 1)' in kids_js
      and 'state.deck' in kids_js,
      'Kids memoria embaralha a cada partida/refazer')

# --- Problemas resolvidos nao repetem ---------------------------------
check('function firstUnsolvedIndex' in studies_js
      and 'firstUnsolvedIndex(list, index, state.solved)' in studies_js
      and 'state.gambitSolved' in studies_js,
      'Estudos pula problema/exercicio ja resolvido ao voltar')

# --- I18N dinamico/options/residuo -------------------------------------
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    raw = read('static', 'i18n', lang + '.js')
    data = json.loads(raw.split('=', 2)[-1].strip().rstrip(';'))
    phrases = {}
    for bucket in data.values():
        if isinstance(bucket, dict):
            phrases.update(bucket)
    for phrase in ('Qualquer Elo para cima', 'Bot Oficial:', 'Mesmo Elo',
                   'Estudos', 'Mais', 'Online', 'Offline'):
        check(phrase in phrases, f'i18n {lang}: {phrase!r} traduzido')
check('function translateSelectOptions' in tpl
      and 'translateSelectOptions(rootEl)' in tpl,
      'options traduzem mesmo em painel oculto')
check(all(f"\n    {lang}: {{ play:" in beta_js
          for lang in ('zh', 'uk', 'tr', 'ar')),
      'barra inferior traduzida em zh/uk/tr/ar')
check('loadFriends().catch' in tpl and 'currentLanguage + ' in tpl,
      'troca de idioma remonta Amigos/partidas ao vivo sem residuo')

# --- Musica removida (rodada 350); sons do jogo ficam ------------------
check('function pauseMusicForBackground' not in tpl
      and 'musicEnabled' not in tpl and 'playlist-box' not in tpl
      and 'function sfxMove' in tpl and 'function testSound' in tpl
      and 'id="toggle-sound"' in tpl,
      'sem musica/playlist; sons de lance/captura/xeque intactos')

# --- Relogio: bateria servidor, dois lados, todos os ritmos -----------
import xadrez  # noqa: E402
from _csrf_client import install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register',
                       json={'username': name, 'password': 'Capy!295xyz'})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    limiter._requests.clear()
    return client


white = register('clock295w')
black = register('clock295b')

for initial, increment in [(60, 0), (60, 1), (120, 1), (180, 2),
                           (300, 0), (600, 5), (900, 10), (1800, 30),
                           (45, 3)]:
    gid = f'clock295-{initial}-{increment}'
    with get_db() as conn:
        conn.execute(
            "INSERT INTO games (id,white_user,black_user,creator_user,"
            "creator_color,game_type,time_initial,time_increment,"
            "white_time,black_time,last_move_time,fen,history,turn,"
            "status,bot_number,bot_rating,bot_seal,classic_mode,"
            "classic_bot_number,rated) VALUES (?,?,?,?,?,'pvp',?,?,?,?,?,"
            "?,'[]','w','active',0,0,'','',0,0)",
            (gid, 'clock295w', 'clock295b', 'clock295w', 'white',
             initial, increment, initial, initial,
             time.time() - 0.3, START))
    limiter._requests.clear()
    resp = white.post(f'/game/{gid}/move',
                      json={'move': 'e2e4', 'client_elapsed_ms': 300})
    data = resp.get_json() or {}
    expected = initial - 0.3 + increment
    check(resp.status_code == 200
          and abs(float(data.get('white_time', -999)) - expected) < 0.08,
          f'relogio {initial}+{increment} brancas pensou 0,3s: '
          f'{data.get("white_time")} ~= {expected:.2f}')
    with get_db() as conn:
        conn.execute("UPDATE games SET last_move_time = ? WHERE id = ?",
                     (time.time() - 0.4, gid))
    limiter._requests.clear()
    resp = black.post(f'/game/{gid}/move',
                      json={'move': 'e7e5', 'client_elapsed_ms': 400})
    data = resp.get_json() or {}
    expected = initial - 0.4 + increment
    check(resp.status_code == 200
          and abs(float(data.get('black_time', -999)) - expected) < 0.08,
          f'relogio {initial}+{increment} pretas pensou 0,4s: '
          f'{data.get("black_time")} ~= {expected:.2f}')

# Ausencia: na vez do bot nao derruba a bandeira dele; na vez do
# jogador, o tempo real fora conta inteiro.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id,white_user,black_user,creator_user,"
        "creator_color,game_type,time_initial,time_increment,white_time,"
        "black_time,last_move_time,fen,history,turn,status,bot_number,"
        "bot_rating,bot_seal,classic_mode,classic_bot_number,rated) "
        "VALUES ('clock295-away-bot','clock295w','Bot: Capivara Carinhosa',"
        "'clock295w','white','bot',60,1,46,46,?,"
        "'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2',"
        "'[{\"uci\":\"e2e4\",\"san\":\"e4\",\"turn\":\"w\"}]','b','active',"
        "12,1900,'RF','',0,0)", (time.time() - 120,))
limiter._requests.clear()
resp = white.get('/game/clock295-away-bot/state?username=clock295w')
data = resp.get_json() or {}
# Beta 298: ausencia longa resgata o bot (ele joga, +incremento);
# o que nao pode e cobrar 120s do bot nem zerar o relogio dele.
check(data.get('status') == 'active'
      and float(data.get('black_time', -999)) >= 34,
      f'ausencia na vez do bot nao cobra o bot: {data.get("status")} '
      f'{data.get("black_time")}')

with get_db() as conn:
    conn.execute(
        "UPDATE games SET turn = 'w', last_move_time = ?, "
        "fen = 'rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2' "
        "WHERE id = 'clock295-away-bot'", (time.time() - 120,))
    # FEN coerente com a vez das brancas:
    conn.execute(
        "UPDATE games SET fen = 'rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/"
        "RNBQKBNR w KQkq - 0 1' WHERE id = 'clock295-away-bot'")
limiter._requests.clear()
resp = white.get('/game/clock295-away-bot/state?username=clock295w')
data = resp.get_json() or {}
check(data.get('status') == 'timeout' and data.get('winner') == 'black',
      f'ausencia na propria vez perde o tempo real: {data.get("status")} '
      f'{data.get("winner")}')

# Rei da Lagoa jogavel + slider Stockfish generico pela rota de criacao.
with get_db() as conn:
    conn.execute("UPDATE games SET status = 'aborted' "
                 "WHERE white_user = 'clock295w' OR black_user = 'clock295w'")
limiter._requests.clear()
resp = white.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 13, 'bot_rating': 1967, 'rated': False})
data = resp.get_json() or {}
check(resp.status_code == 200 and data.get('game_id'),
      f'Rei da Lagoa inicia partida pela aba Bots: {resp.status_code} {data}')
with get_db() as conn:
    conn.execute("UPDATE games SET status = 'aborted' "
                 "WHERE white_user = 'clock295w'")
limiter._requests.clear()
resp = white.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 0, 'bot_rating': 1500, 'rated': False})
data = resp.get_json() or {}
black_user = None
if data.get('game_id'):
    with get_db() as conn:
        row = conn.execute('SELECT black_user FROM games WHERE id = ?',
                           (data['game_id'],)).fetchone()
        black_user = row[0] if row else None
check(resp.status_code == 200 and black_user == 'Bot: Stockfish 1500',
      f'slider cria Stockfish generico no Elo: {black_user!r} {resp.status_code} {data}')

# --- ranks mobile: lista rola, linha nao encolhe (print 22:37) ---
css_ranks = read('static', 'capybara-beta.css')
check('#online-ranking-list > *, #classic-ranking-list > *' in css_ranks
      and 'flex: none;' in css_ranks,
      'ranks: linhas nao encolhem na lista flex (rolagem de verdade)')
check('#online-ranking-list, #classic-ranking-list {' in css_ranks
      and '100dvh - var(--beta-nav-height)' in css_ranks
      and 'overflow-y: auto' in css_ranks,
      'ranks: altura util sem barra inferior esconder o fim')
check('id="online-ranking-list"' in tpl and 'id="classic-ranking-list"' in tpl,
      'ranks: listas online e Bermuda presentes')

print()
if errors:
    print(f'{len(errors)} FALHA(S): {errors}')
    sys.exit(1)
print('TODOS OK')
