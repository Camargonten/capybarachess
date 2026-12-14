"""Beta 143 frente jogo/social/economia.

Fecha: 500#128 (piso de vitoria da calibracao 2 encolhe contra
adversario muito mais fraco), 500#315 (teto de guerra por jogador
nao bloqueia o adversario), 500#316 (rendicao/abandono na guerra
exige 20 meios-lances) e 500#320 (perdedor de guerra sem ponto nao
ganha XP de participacao).
DATABASE_PATH=/tmp/beta143.db python3 tests/test_beta143_game.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- 500#128: piso de vitoria proporcional a forca do adversario ---
from core.rating import compute_update  # noqa: E402

# Fim da calibracao (9 partidas): fator 40. Contra forca igual o
# piso +20 segue; contra 400 abaixo rende so o raw pequeno (4),
# nao +20 garantidos farmando fraco.
igual = compute_update(1200, 400, 2, 1200, 1.0)['delta']
fraco = compute_update(1200, 400, 2, 800, 1.0)['delta']
forte = compute_update(1200, 400, 2, 1600, 1.0)['delta']
check(igual == 80, f'vitoria vs igual no fim da calibracao rende +80 ({igual})')  # Beta 294 calibracao 3
check(fraco == 15, f'vitoria vs 400 abaixo rende +15, sem piso fixo ({fraco})')
check(forte > igual, f'vitoria vs mais forte rende mais ({forte} > {igual})')
# Inicio da calibracao segue ganhando muito (decisao de Gabriel):
# primeira partida vs igual rende +100; vs fraco, o raw (18).
check(compute_update(400, 400, 0, 400, 1.0)['delta'] == 100,
      'primeira partida vs igual rende +100')
check(compute_update(1200, 400, 0, 800, 1.0)['delta'] == 18,
      'primeira partida vs 400 abaixo rende o raw +18')
# Monotonico em toda a faixa: adversario mais forte nunca rende menos.
deltas = [compute_update(1200, 400, 2, opp, 1.0)['delta']
          for opp in range(400, 2401, 100)]
check(deltas == sorted(deltas) and min(deltas) > 0,
      f'delta de vitoria monotonico e positivo ({deltas})')
# Derrota/empate intactos.
check(compute_update(1200, 400, 2, 800, 0.0)['delta'] < 0,
      'derrota vs fraco segue perdendo')
check('min_win' in read('core', 'rating.py'), 'piso proporcional no codigo')

# --- guerra de clubes: 500#315/#316/#320 ---
os.environ.setdefault('DATABASE_PATH', '/tmp/beta143.db')
from xadrez import create_app  # noqa: E402

app = create_app()
app.config['TESTING'] = True
from core.db import get_db  # noqa: E402
from blueprints.social import (  # noqa: E402
    _club_finish_war, _club_sync_war, _club_war_countable_points,
    _club_war_has_unscored, _club_war_min_plies)
import datetime  # noqa: E402

check(_club_war_min_plies('resigned') == 20
      and _club_war_min_plies('aborted') == 20
      and _club_war_min_plies('checkmate') == 10
      and _club_war_min_plies(b'resigned') == 20,
      'minimo por desfecho: rendicao 20, mate 10 (500#316)')

# Unidade do teto por jogador (500#315).
cap = {'ana143': 10, 'bia143': 3}
pts, counted = _club_war_countable_points(
    'ana143', 'bia143', 1, 2, 'black', cap)
check(pts == {2: 1.0} and counted == ['bia143'],
      'quem esta sob o teto pontua vencendo quem esta no teto (500#315)')
check(_club_war_countable_points('ana143', 'bia143', 1, 2, 'white', cap) is None,
      'vitoria de quem esta no teto nao registra nada (500#315)')
pts, counted = _club_war_countable_points(
    'ana143', 'bia143', 1, 2, 'draw', cap)
check(pts == {2: 0.5} and counted == ['bia143'],
      'empate rende 0,5 so a quem esta sob o teto (500#315)')
check(_club_war_countable_points(
    'ana143', 'bia143', 1, 2, 'draw', {'ana143': 10, 'bia143': 10}) is None,
    'os dois no teto: nada pontua (500#315)')
check(_club_war_countable_points('ana143', 'bia143', 1, 2, 'xyz', {}) is None
      and _club_war_countable_points('ana143', 'bia143', 1, 1, 'draw', {}) is None,
      'winner lixo/mesmo clube nao pontua (500#315)')


def hist(plies):
    return json.dumps([{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'}] * plies)


with get_db() as conn:
    conn.execute("INSERT INTO clubs (id, name, leader) VALUES "
                 "(14301, 'Clube A143', 'ana143'), (14302, 'Clube B143', 'bia143')")
    conn.execute(
        "INSERT INTO club_wars (id, club_a, club_b, status, friendly, created_by,"
        " starts_at, ends_at) VALUES (14301, 14301, 14302, 'active', 0, 'ana143',"
        " datetime('now', '-1 hour'), datetime('now', '+1 day'))")
    for club_id, user in ((14301, 'ana143'), (14302, 'bia143')):
        conn.execute("INSERT INTO club_war_members (war_id, club_id, username) "
                     "VALUES (14301, ?, ?)", (club_id, user))
        conn.execute("INSERT INTO club_members (club_id, username, role) "
                     "VALUES (?, ?, 'member')", (club_id, user))
    # ana143 ja tem 10 pontuadas (no teto); bia143, nenhuma.
    for i in range(10):
        conn.execute(
            "INSERT INTO club_war_games (war_id, game_id, points_a, points_b,"
            " white_user, black_user, winner) VALUES (14301, ?, 1, 0,"
            " 'ana143', 'outro143', 'white')", (f'cap143-{i}',))
    # bia vence ana por rendicao com 20 meios-lances: pontua mesmo
    # com ana no teto. Rendicao com 10 nao pontua (500#316).
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
        " status, winner, updated_at, history) VALUES ('war143-ok', 'ana143',"
        " 'bia143', 'ana143', 'pvp', 'resigned', 'black', CURRENT_TIMESTAMP, ?)",
        (hist(20),))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
        " status, winner, updated_at, history) VALUES ('war143-curta', 'bia143',"
        " 'ana143', 'bia143', 'pvp', 'resigned', 'white', CURRENT_TIMESTAMP, ?)",
        (hist(10),))
    war = conn.execute("SELECT * FROM club_wars WHERE id = 14301").fetchone()
    # Pre-checagem de leitura concorda: ha candidato pontuavel.
    check(_club_war_has_unscored(
        conn, war, datetime.datetime.utcnow() + datetime.timedelta(days=1)),
        'pre-checagem ve a partida pontuavel (500#315)')
    _club_sync_war(conn, war)
    rows = {r['game_id']: (r['points_a'], r['points_b']) for r in conn.execute(
        "SELECT game_id, points_a, points_b FROM club_war_games "
        "WHERE war_id = 14301 AND game_id LIKE 'war143-%'").fetchall()}
check(rows.get('war143-ok') == (0.0, 1.0),
      f'vitoria sob o teto pontua contra quem esta no teto ({rows})')
check('war143-curta' not in rows,
      'rendicao com 10 meios-lances nao pontua na guerra (500#316)')

# --- 500#320: XP do perdedor so com ponto ---
with get_db() as conn:
    conn.execute("INSERT INTO clubs (id, name, leader, xp) VALUES "
                 "(14303, 'Clube C143', 'caio143', 0), "
                 "(14304, 'Clube D143', 'duda143', 0), "
                 "(14305, 'Clube E143', 'enzo143', 0), "
                 "(14306, 'Clube F143', 'fabi143', 0)")
    # Guerra 1: C vence D por 2x0 (D zerado, sem XP).
    conn.execute(
        "INSERT INTO club_wars (id, club_a, club_b, status, friendly, created_by)"
        " VALUES (14302, 14303, 14304, 'active', 0, 'caio143')")
    # Guerra 2: E vence F por 1,5x0,5 (F pontuou, ganha 20).
    conn.execute(
        "INSERT INTO club_wars (id, club_a, club_b, status, friendly, created_by)"
        " VALUES (14303, 14305, 14306, 'active', 0, 'enzo143')")
    for war_id, pa, pb in ((14302, 1, 0), (14302, 1, 0),
                           (14303, 1, 0), (14303, 0.5, 0.5)):
        conn.execute(
            "INSERT INTO club_war_games (war_id, game_id, points_a, points_b,"
            " white_user, black_user, winner) VALUES (?, ?, ?, ?, 'x143',"
            " 'y143', 'white')",
            (war_id, f'xp{war_id}-{pa}-{pb}-{os.urandom(2).hex()}', pa, pb))
    for war_id, winner in ((14302, 14303), (14303, 14305)):
        war = conn.execute(
            "SELECT * FROM club_wars WHERE id = ?", (war_id,)).fetchone()
        _club_finish_war(conn, war, winner)
    xp = {r['id']: r['xp'] for r in conn.execute(
        "SELECT id, xp FROM clubs WHERE id BETWEEN 14303 AND 14306").fetchall()}
check(xp.get(14303) == 50 and xp.get(14304) == 0,
      f'vencedor 50 XP, perdedor zerado sem XP ({xp})')
check(xp.get(14305) == 50 and xp.get(14306) == 20,
      f'perdedor que pontuou segue ganhando 20 XP ({xp})')
# Encerrar de novo nao paga outra vez.
with get_db() as conn:
    war = conn.execute("SELECT * FROM club_wars WHERE id = 14302").fetchone()
    check(_club_finish_war(conn, war, 14303) is False,
          'guerra ja encerrada nao paga de novo (500#320)')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('Beta 143 jogo/social/economia: todas as verificacoes passaram.')
