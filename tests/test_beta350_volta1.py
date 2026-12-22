"""Volta 1 da rodada 350/351: regressao da lista fechada dos juizes.

J1 arte: frame_egito/frame_biblioteca dentro do viewBox; icone SVG
proprio nas 12 utilidades. J2 logica: serie vs oficial liquida
Bermuda (1-11 -> 31-41, 12/13 amistoso), rivalidade canonica nos
tres caminhos, cores do torneio sem 3 seguidas, vale bandeira
recusa pais invalido sem queimar, vale presente sem taxa volta em
recusa/cancelamento/expiracao, relatorio semanal na janela e
grafico de rating com registros recentes/atual correto.
"""
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_tmp = tempfile.mkdtemp()
os.environ['DATABASE_PATH'] = f'{_tmp}/volta1.db'
os.environ.pop('DATABASE_URL', None)
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


# ---------------------------------------------------------------- J1 arte
def svg_bbox(rel):
    """BBox aproximada com transform translate/scale aplicado."""
    root = ET.fromstring(read(*rel).split('-->', 1)[1])
    ns = '{http://www.w3.org/2000/svg}'
    points = []

    def walk(el, tx, ty, sx, sy):
        transform = el.get('transform') or ''
        m = re.search(r'translate\(([-\d.]+)[ ,]+([-\d.]+)\)', transform)
        if m:
            tx, ty = tx + float(m.group(1)) * sx, ty + float(m.group(2)) * sy
        m = re.search(r'scale\(([-\d.]+)(?:[ ,]+([-\d.]+))?\)', transform)
        if m:
            sx *= float(m.group(1))
            sy *= float(m.group(2) or m.group(1))
        tag = el.tag.replace(ns, '')
        stroke = float(el.get('stroke-width') or 0) * max(abs(sx), abs(sy)) / 2
        raw = []
        if tag == 'circle':
            cx = float(el.get('cx') or 0)
            cy = float(el.get('cy') or 0)
            r = float(el.get('r') or 0)
            raw = [(cx - r, cy - r), (cx + r, cy + r)]
        elif tag == 'rect':
            x = float(el.get('x') or 0)
            y = float(el.get('y') or 0)
            w = float(el.get('width') or 0)
            h = float(el.get('height') or 0)
            raw = [(x, y), (x + w, y + h)]
        elif tag == 'path':
            # Parser minimo M/L/H/V/Q/C/Z (absoluto e relativo),
            # incluindo pontos de controle no bbox conservador.
            tokens = re.findall(r'[MLHVQCZmlhvqcz]|-?\d+\.?\d*',
                                el.get('d') or '')
            raw = []
            cx = cy = 0.0
            cmd = ''
            i = 0
            arity = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'Q': 4, 'C': 6}
            while i < len(tokens):
                if tokens[i].isalpha():
                    cmd = tokens[i]
                    i += 1
                    if cmd in 'Zz':
                        continue
                if not cmd:
                    break
                n = arity[cmd.upper()]
                vals = [float(v) for v in tokens[i:i + n]]
                i += n
                rel = cmd.islower()
                upper = cmd.upper()
                if upper == 'H':
                    cx = cx + vals[0] if rel else vals[0]
                    raw.append((cx, cy))
                elif upper == 'V':
                    cy = cy + vals[0] if rel else vals[0]
                    raw.append((cx, cy))
                else:
                    for j in range(0, n, 2):
                        x = cx + vals[j] if rel else vals[j]
                        y = cy + vals[j + 1] if rel else vals[j + 1]
                        raw.append((x, y))
                    cx, cy = raw[-1]
                if upper == 'M':
                    cmd = 'l' if rel else 'L'
        for x, y in raw:
            points.append((tx + x * sx - stroke, ty + y * sy - stroke))
            points.append((tx + x * sx + stroke, ty + y * sy + stroke))
        for child in el:
            walk(child, tx, ty, sx, sy)

    walk(root, 0, 0, 1, 1)
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


for frame in ('frame_egito.svg', 'frame_biblioteca.svg'):
    x0, y0, x1, y1 = svg_bbox(('static', 'frames', frame))
    check(x0 >= 0 and y0 >= 0 and x1 <= 100 and y1 <= 100,
          f'J1 {frame} inteiro no viewBox '
          f'({x0:.1f},{y0:.1f})-({x1:.1f},{y1:.1f})')

HTML = read('templates', 'index.html', 'index.html')
icons_block = HTML.split('const UTILITY_ICONS = {')[1].split(
    '\n        };')[0]
icon_ids = re.findall(r"(util_[a-z0-9_]+): \[", icons_block)
icon_bodies = re.findall(r"util_[a-z0-9_]+: \['#[0-9a-f]+', "
                         r"'#[0-9a-f]+', '([^']+)'\]", icons_block)
from core.utilities import UTILITY_DEFS  # noqa: E402
check(sorted(icon_ids) == sorted(UTILITY_DEFS)
      and len(set(icon_bodies)) == 12,
      'J1 12 utilidades com icone SVG proprio e distinto')
check('utilityIconPreview(id)' in HTML
      and "bg-emerald-700 px-1 text-center" not in HTML,
      'J1 previa generica removida da grade')
check(not any(ord(ch) > 0x2500 for ch in icons_block),
      'J1 icones sem emoji')

# ------------------------------------------------------- cores do torneio
from core.bot_tournament import (  # noqa: E402
    _avoid_player_third, _knockout_colors, berger_rounds)

PLAYERS = {slot: {'slot': slot, 'seed': slot,
                  'kind': 'player' if slot == 0 else 'bot'}
           for slot in range(16)}


def fixture(fid, rnd, white, black, attempt=1):
    return {'id': fid, 'round_no': rnd, 'attempt_no': attempt,
            'white_slot': white, 'black_slot': black,
            'status': 'encerrado'}


def no_three(colors):
    return all(colors[i] != colors[i + 1] or colors[i] != colors[i + 2]
               for i in range(len(colors) - 2))


# Mata-mata 16 e grupos 16: jogador vencendo tudo, adversarios com
# historicos variados (inclusive os que geravam P-B-B-B). Em toda
# rodada a cor do jogador sai de _knockout_colors com o historico
# real acumulado; o adversario entra com historico forcado pior.
for label, prefix in (('mata-mata 16', []),
                      ('grupos 16', ['black', 'white', 'black'])):
    for opp_pattern in (['white'], ['black'], ['white', 'white'],
                        ['black', 'black'], ['white', 'black', 'white'],
                        ['black', 'white', 'black']):
        fixtures = []
        fid = 0
        colors = list(prefix)
        for rnd, color in enumerate(prefix, start=1):
            fid += 1
            fixtures.append(fixture(
                fid, rnd, 0 if color == 'white' else 9,
                9 if color == 'white' else 0))
        rounds = 4 if not prefix else 3
        for phase in range(1, rounds + 1):
            opp = phase  # adversario novo a cada rodada
            for j, color in enumerate(opp_pattern):
                fid += 1
                fixtures.append(fixture(
                    fid, max(1, len(prefix) + phase - len(opp_pattern) + j),
                    opp if color == 'white' else 8,
                    8 if color == 'white' else opp))
            white, black = _knockout_colors(
                fixtures, PLAYERS, 0, opp, phase)
            mine = 'white' if white == 0 else 'black'
            colors.append(mine)
            fid += 1
            fixtures.append(fixture(
                fid, len(prefix) + phase, white, black))
        check(no_three(colors),
              f'J2 cores {label} sem 3 seguidas '
              f'(adv {opp_pattern}): {colors}')

# Conflito: os dois com BB; o jogador ganha a branca.
fixtures = [fixture(1, 1, 9, 0), fixture(2, 2, 9, 0),
            fixture(3, 1, 8, 1), fixture(4, 2, 8, 1)]
white, _black = _knockout_colors(fixtures, PLAYERS, 0, 1, 3)
check(white == 0, 'J2 cores: conflito BBxBB prioriza o jogador')
# Justica: sem risco de 3a, menos brancas joga de brancas.
fixtures = [fixture(1, 1, 0, 9), fixture(2, 1, 8, 1)]
white, _black = _knockout_colors(fixtures, PLAYERS, 0, 1, 2)
check(white == 1, 'J2 cores: menos brancas de brancas (justica)')
# Berger (grupo 4, liga 6/8/10) segue sem 3 seguidas.
for size in (4, 6, 8, 10):
    seq = {slot: [] for slot in range(size)}
    for pairs in berger_rounds(list(range(size))):
        for w, b in pairs:
            seq[w].append('white')
            seq[b].append('black')
    check(all(no_three(seq[s]) for s in seq),
          f'J2 Berger {size} sem 3 seguidas')
# Armagedom de desempate nao vira a 3a do jogador.
fixtures = [fixture(1, 1, 9, 0), fixture(2, 2, 9, 0)]
check(_avoid_player_third(fixtures, PLAYERS, 1, 0) == (0, 1),
      'J2 armagedom de desempate evita 3a seguida do jogador')

# ------------------------------------------------------------------- app
import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import blueprints.immersao as immersao_module  # noqa: E402

app = _install(xadrez.app)
PW = 'Capy!350xyz'


def fake_bot_move(board, rating, remaining_time=None, raise_on_busy=False,
                  min_think_seconds=None):
    return sorted(m.uci() for m in board.legal_moves)[0], 0


immersao_module.get_bot_move_fide = fake_bot_move
import blueprints.game as game_module  # noqa: E402
if hasattr(game_module, 'get_bot_move_fide'):
    game_module.get_bot_move_fide = fake_bot_move


def make_user(nome, coins=100000, penta=100):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': nome, 'password': PW, 'birthdate': '1990-01-01', 'terms_accepted': True,
        'terms_version': TERMS_VERSION, 'privacy_accepted': True,
        'privacy_version': PRIVACY_VERSION})
    assert r.status_code == 200, (nome, r.status_code, r.get_json())
    with get_db() as conn:
        conn.execute(
            "UPDATE users SET coins = ?, pentacoins = ?, "
            "country_code = 'BR', country_locked = 1 WHERE username = ?",
            (coins, penta, nome))
        conn.execute("DELETE FROM server_state WHERE key = ?",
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


def charges(nome, item):
    with get_db() as conn:
        row = conn.execute(
            "SELECT charges FROM shop_utilities WHERE username = ? "
            "AND item_id = ?", (nome, item)).fetchone()
    return row['charges'] if row else 0


ana = make_user('volta1_ana')
bia = make_user('volta1_bia')
caio = make_user('volta1_caio')
with get_db() as conn:
    for a, b in (('volta1_ana', 'volta1_bia'),
                 ('volta1_ana', 'volta1_caio')):
        conn.execute(
            "INSERT INTO friend_requests (sender, recipient, status) "
            "VALUES (?, ?, 'accepted')", (a, b))

# J2-1 serie vs oficial 1 liquida Bermuda; 12 amistoso sem classic.
r = post(ana, '/imersao/serie',
         {'tipo': 'bot', 'alvo': 2, 'bot_number': 1,
          'time_control': '180,2'})
serie = r.get_json()['serie']
r = post(ana, f"/imersao/serie/{serie['id']}/proxima")
game_id = r.get_json()['game_id']
with get_db() as conn:
    row = conn.execute(
        "SELECT bot_number, classic_bot_number, classic_mode, rated, "
        "bot_seal, white_user FROM games WHERE id = ?",
        (game_id,)).fetchone()
check(row['bot_number'] == 1 and row['classic_bot_number'] == 31
      and row['classic_mode'] == 'blitz' and row['rated'] == 1
      and row['bot_seal'] == 'C',
      'J2 serie oficial 1: identidade canonica 31, blitz, selo')
winner = 'white' if row['white_user'] == 'volta1_ana' else 'black'
with get_db() as conn:
    conn.execute("UPDATE games SET status = 'checkmate', winner = ? "
                 "WHERE id = ?", (winner, game_id))
r = get(ana, f'/game/{game_id}/state')
with get_db() as conn:
    results = conn.execute(
        "SELECT kind, mode, delta FROM game_rating_results "
        "WHERE game_id = ? AND username = 'volta1_ana'",
        (game_id,)).fetchall()
check(any(x['kind'] == 'bermuda' and x['mode'] == 'blitz'
          for x in results),
      f'J2 serie oficial liquida rating Bermuda ({[dict(x) for x in results]})')

r = post(ana, '/imersao/serie',
         {'tipo': 'bot', 'alvo': 2, 'bot_number': 12,
          'time_control': '180,2'})
serie12 = r.get_json()['serie']
r = post(ana, f"/imersao/serie/{serie12['id']}/proxima")
with get_db() as conn:
    row = conn.execute(
        "SELECT bot_number, classic_bot_number, classic_mode, bot_seal "
        "FROM games WHERE id = ?", (r.get_json()['game_id'],)).fetchone()
check(row['bot_number'] == 12 and row['classic_bot_number'] == 0
      and row['classic_mode'] == '' and row['bot_seal'] == '',
      'J2 serie Capivara Carinhosa 12: amistoso sem classic_mode/selo')

# Aba Bots: oficial 1 canonico, 12 amistoso.
r = post(bia, '/game/create',
         {'mode': 'bot', 'bot_number': 1, 'bot_rating': 500,
          'color': 'white', 'time_control': '180,2', 'rated': True})
gid = r.get_json()['game_id']
with get_db() as conn:
    row = conn.execute(
        "SELECT classic_bot_number, classic_mode FROM games WHERE id = ?",
        (gid,)).fetchone()
check(row['classic_bot_number'] == 31 and row['classic_mode'] == 'blitz',
      'J2 aba Bots oficial 1: classico 31')
r = post(bia, '/game/create',
         {'mode': 'bot', 'bot_number': 12, 'bot_rating': 2300,
          'color': 'white', 'time_control': '180,2', 'rated': True})
gid = r.get_json()['game_id']
with get_db() as conn:
    row = conn.execute(
        "SELECT classic_bot_number, classic_mode, bot_seal FROM games "
        "WHERE id = ?", (gid,)).fetchone()
check(row['classic_bot_number'] == 0 and row['classic_mode'] == ''
      and row['bot_seal'] == '',
      'J2 aba Bots Capivara Carinhosa 12: amistoso sem Bermuda')

# J2-2 rivalidade: aba antiga (1/1 selo C), torneio (31/31) e serie
# (1/31) sao o mesmo Capivarao; lenda 1 (1/1 sem selo) e outra.
with get_db() as conn:
    for gid, bot, classic, seal, name in (
            ('v1-aba', 1, 1, 'C', 'Bot: Capivarão'),
            ('v1-torneio', 31, 31, 'C', 'Bot: Capivarão'),
            ('v1-serie', 1, 31, 'C', 'Bot: Capivarão'),
            ('v1-lenda', 1, 1, '', 'Bot: Mágnus Carlão')):
        conn.execute(
            "INSERT INTO games (id, white_user, black_user, creator_user, "
            "game_type, status, winner, bot_number, classic_bot_number, "
            "classic_mode, bot_seal, bot_rating, history, fen) VALUES "
            "(?, 'volta1_caio', ?, 'volta1_caio', 'bot', 'checkmate', "
            "'white', ?, ?, 'blitz', ?, 500, '[]', '')",
            (gid, name, bot, classic, seal))
meu = get(caio, '/imersao/meu-jogo').get_json()
rivals = {x['chave']: x for x in meu['rivalidades']}
check(rivals.get('oficial:1', {}).get('nome') == 'Capivarão'
      and rivals['oficial:1']['vitorias'] == 3
      and rivals['oficial:1']['bot_number'] == 1,
      f"J2 rivalidade placar unico oficial:1 com bot_number ({rivals})")
check(rivals.get('bermuda:1', {}).get('vitorias') == 1,
      'J2 rivalidade lenda 1 segue separada do oficial')

# J2-4 vale bandeira: ZZ recusado sem queimar; PT aceito e queima.
post(ana, '/purchase', {'item': 'util_country_change'})
check(charges('volta1_ana', 'util_country_change') == 1,
      'J2 vale bandeira comprado (1 carga)')
r = post(ana, '/utilities/country', {'country_code': 'ZZ'})
check(r.status_code == 400
      and charges('volta1_ana', 'util_country_change') == 1,
      'J2 bandeira ZZ recusada sem queimar o vale')
r = post(ana, '/utilities/country', {'country_code': 'AO'})
check(r.status_code == 400
      and charges('volta1_ana', 'util_country_change') == 1,
      'J2 bandeira sem desenho no jogo recusada sem queimar')
r = post(ana, '/utilities/country', {'country_code': 'PT'})
with get_db() as conn:
    code = conn.execute(
        "SELECT country_code FROM users WHERE username = 'volta1_ana'"
    ).fetchone()['country_code']
check(r.status_code == 200 and code == 'PT'
      and charges('volta1_ana', 'util_country_change') == 0,
      'J2 bandeira valida troca e consome a carga')

# J2-5 vale presente sem taxa volta em recusa/cancelamento/expiracao.
post(ana, '/purchase', {'item': 'util_gift_fee_voucher'})
check(charges('volta1_ana', 'util_gift_fee_voucher') == 1,
      'J2 vale sem taxa comprado')
r = post(ana, '/gifts',
         {'recipient': 'volta1_bia', 'item_id': 'frame_oak'})
gift_id = r.get_json()['gift_id']
check(r.get_json()['fee'] == 0
      and charges('volta1_ana', 'util_gift_fee_voucher') == 0,
      'J2 presente com vale: fee 0 e carga consumida')
r = post(bia, '/gifts/respond', {'gift_id': gift_id, 'accept': False})
check(r.status_code == 200
      and charges('volta1_ana', 'util_gift_fee_voucher') == 1,
      'J2 recusa devolve a carga do vale')
r = post(ana, '/gifts',
         {'recipient': 'volta1_bia', 'item_id': 'frame_oak'})
gift_id = r.get_json()['gift_id']
r = post(ana, '/gifts/cancel', {'gift_id': gift_id})
check(r.status_code == 200
      and charges('volta1_ana', 'util_gift_fee_voucher') == 1,
      'J2 cancelamento devolve a carga do vale')
r = post(ana, '/gifts',
         {'recipient': 'volta1_bia', 'item_id': 'frame_oak'})
gift_id = r.get_json()['gift_id']
with get_db() as conn:
    conn.execute(
        "UPDATE gift_requests SET created_at = "
        "datetime('now', '-8 days') WHERE id = ?", (gift_id,))
r = post(bia, '/gifts/respond', {'gift_id': gift_id, 'accept': True})
check(r.status_code == 410
      and charges('volta1_ana', 'util_gift_fee_voucher') == 1,
      'J2 expiracao devolve a carga do vale')
# Aceite nao devolve: beneficio realizado.
r = post(ana, '/gifts',
         {'recipient': 'volta1_bia', 'item_id': 'frame_oak'})
gift_id = r.get_json()['gift_id']
r = post(bia, '/gifts/respond', {'gift_id': gift_id, 'accept': True})
check(r.status_code == 200
      and charges('volta1_ana', 'util_gift_fee_voucher') == 0,
      'J2 aceite mantem a carga consumida')

# J2-6 relatorio semanal na janela + grafico recente/atual.
hoje = date.today()
with get_db() as conn:
    # Analise antiga (precisao 10) fora da janela; recente (90) dentro.
    for gid, days, acc in (('v1-analise-velha', 30, 10.0),
                           ('v1-analise-nova', 1, 90.0)):
        conn.execute(
            "INSERT INTO games (id, white_user, black_user, creator_user, "
            "game_type, status, winner, history, fen) VALUES "
            "(?, 'volta1_caio', 'Bot: Pirata', 'volta1_caio', 'bot', "
            "'checkmate', 'white', '[]', '')", (gid,))
        conn.execute(
            "INSERT INTO game_analysis (game_id, history_len, payload, "
            "created_at) VALUES (?, 2, ?, datetime('now', ?))",
            (gid, json.dumps({'accuracy': {'white': acc, 'black': 50}}),
             f'-{days} days'))
    # Tema resolvido so fora da janela (mate1) e dentro (attack x2).
    for pid, theme, days in (('v1-p1', 'mate1', 30),
                             ('v1-p2', 'attack', 1),
                             ('v1-p3', 'attack', 2)):
        conn.execute(
            "INSERT INTO study_solved (username, puzzle_id, theme, "
            "solved_at) VALUES ('volta1_caio', ?, ?, "
            "datetime('now', ?))", (pid, theme, f'-{days} days'))
    # Grafico: 3005 registros antigos + recentes; atual e o ultimo.
    for i in range(3005):
        conn.execute(
            "INSERT INTO game_rating_results (game_id, username, kind, "
            "mode, old_rating, new_rating, delta, phase, created_at) "
            "VALUES (?, 'volta1_caio', 'bermuda', 'rapid', 400, ?, 1, "
            "'normal', datetime('now', ?))",
            (f'v1-r{i}', 400 + i, f'-{3005 - i} days'))
    conn.execute(
        "INSERT INTO game_rating_results (game_id, username, kind, "
        "mode, old_rating, new_rating, delta, phase, created_at) "
        "VALUES ('v1-r-final', 'volta1_caio', 'bermuda', 'rapid', "
        "3400, 3456, 56, 'normal', datetime('now'))")
hoje_payload = get(caio, '/imersao/hoje').get_json()
rel = hoje_payload['relatorio']
check(rel['precisao_media'] == 90.0,
      f"J2 relatorio precisao so da janela ({rel['precisao_media']})")
check(rel['tema_mais_fraco'] is not None
      and rel['tema_mais_fraco']['resolvidos'] == 0
      and rel['tema_mais_fraco']['id'] != 'attack',
      f"J2 relatorio tema fraco da janela ({rel['tema_mais_fraco']})")
meu = get(caio, '/imersao/meu-jogo').get_json()
rapid = [s for s in meu['rating'] if s['chave'] == 'bermuda:rapid']
check(rapid and rapid[0]['atual'] == 3456
      and rapid[0]['pontos'][-1]['rating'] == 3456
      and rapid[0]['recorde'] == 3456,
      f"J2 grafico registros recentes e atual correto ({rapid})")

print()
if errors:
    print(f'VOLTA1 FALHOU: {len(errors)}')
    sys.exit(1)
print('VOLTA1 OK')
