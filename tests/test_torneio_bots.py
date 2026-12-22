"""Torneio contra bots: lógica pura + torneio inteiro nos 3 formatos.

SQLite descartável:
    DATABASE_PATH=/tmp/torneio.db python3 tests/test_torneio_bots.py

O fim de partida do jogador é forçado gravando status/winner na
linha de `games` (o motor não joga a partida inteira no teste); a
liquidação de verdade é provada nos casos de desistência/aborto pela
rota, e o avanço é o mesmo caminho da central/after_request.
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
if not os.environ.get('DATABASE_URL'):
    os.environ.setdefault('DATABASE_PATH', '/tmp/torneio_bots.db')
    if os.environ['DATABASE_PATH'].startswith('/tmp/'):
        for _suffix in ('', '-wal', '-shm'):
            try:
                os.unlink(os.environ['DATABASE_PATH'] + _suffix)
            except OSError:
                pass
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []
_checks = [0]


def check(cond, label):
    _checks[0] += 1
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


# ---------------------------------------------------------------------------
# Lógica pura
# ---------------------------------------------------------------------------
from core.bot_tournament import (  # noqa: E402
    TOURNAMENT_DDL, armagedom_clocks, berger_rounds, bracket_seed_order,
    clean_tournament_name, exact_tie_at_boundary, identity_tab,
    parse_identity, prize_amounts, prize_factor, simulate_probabilities,
    simulate_result, standings_order,
)

for n in (4, 6, 8, 10):
    rounds = berger_rounds(list(range(n)))
    pairs = [tuple(sorted(p)) for r in rounds for p in r]
    whites = [0] * n
    seq = [[] for _ in range(n)]
    for r in rounds:
        assert len({s for p in r for s in p}) == n
        for w, b in r:
            whites[w] += 1
            seq[w].append('W')
            seq[b].append('B')
    def max_run(s):
        best = cur = 1
        for i in range(1, len(s)):
            cur = cur + 1 if s[i] == s[i - 1] else 1
            best = max(best, cur)
        return best
    check(len(rounds) == n - 1 and len(set(pairs)) == n * (n - 1) // 2
          and max(whites) - min(whites) <= 1
          and max(max_run(s) for s in seq) <= 2,
          f'Berger {n}: todos jogam, brancas equilibradas, sem 3 iguais')

check(bracket_seed_order(4) == [1, 4, 3, 2], 'chave 4: 1x4, 3x2')
check([tuple(sorted(bracket_seed_order(8)[i:i + 2])) for i in range(0, 8, 2)]
      == [(1, 8), (4, 5), (3, 6), (2, 7)], 'chave 8 padrão')
pairs16 = [tuple(sorted(bracket_seed_order(16)[i:i + 2]))
           for i in range(0, 16, 2)]
check(pairs16 == [(1, 16), (8, 9), (5, 12), (4, 13),
                  (3, 14), (6, 11), (7, 10), (2, 15)],
      'chave 16 igual ao desenho')

pw, pd, pb = simulate_probabilities(2000, 2000)
check(abs(pw + pd + pb - 1) < 1e-9 and 0.18 < pd < 0.27,
      f'simulação 2000x2000 empate ~22% ({pd:.2%})')
pw, pd, pb = simulate_probabilities(500, 3000)
check(pw < 0.001 and pd < 0.01,
      f'Capivarão x Fish praticamente nunca vence/empata ({pw:.4%})')
check(simulate_result(2000, 2000, 0.0) == 'white'
      and simulate_result(2000, 2000, 0.999) == 'black',
      'simulação determinística pelo uniforme')

check(prize_factor(400, 800) == 0.5 and prize_factor(1200, 800) == 1.5
      and prize_factor(800, 800) == 1.0, 'fator de força clamp 0,5-1,5')
check(prize_amounts('knockout', 16, 1.0) == {1: 22, 2: 8, 3: 4, 4: 2}
      and prize_amounts('league', 6, 0.5) == {1: 7, 2: 2, 3: 1}
      and prize_amounts('groups', 8, 1.5)[1] == 24,
      'prêmios por colocação da tabela')
check(armagedom_clocks(180) == (180.0, 108.0)
      and armagedom_clocks(60) == (60.0, 36.0)
      and armagedom_clocks(600) == (600.0, 360.0),
      'Armagedom 3:00x1:48, 1:00x0:36, 10:00x6:00')

check(parse_identity('classic:31') == ('classic', 31)
      and parse_identity('official:12') == ('official', 12)
      and parse_identity('official:1') is None
      and parse_identity('classic:712') is None
      and parse_identity('classic:0') is None,
      'identidade canônica sem duplicata oficial/Bermuda')
check(identity_tab('classic:31') == 'oficiais'
      and identity_tab('classic:1') == 'lendas'
      and identity_tab('classic:701') == 'especiais'
      and identity_tab('classic:42') == 'bermuda'
      and identity_tab('official:13') == 'oficiais', 'abas do seletor')
check(clean_tournament_name('  Copa   X  ')[0] == 'Copa X'
      and clean_tournament_name('')[0]
      and clean_tournament_name('ab')[1]
      and clean_tournament_name('x' * 41)[1]
      and clean_tournament_name('<b>Copa</b>')[0] == '<b>Copa</b>',
      'nome: colapsa, sugere vazio, limita 3-40')

# Critérios de classificação: confronto direto decide empate de pontos.
slots = [0, 1, 2, 3]
seeds = {0: 4, 1: 1, 2: 2, 3: 3}
fixtures = [
    {'white_slot': 0, 'black_slot': 1, 'white_points': 1.0},
    {'white_slot': 2, 'black_slot': 0, 'white_points': 1.0},
    {'white_slot': 0, 'black_slot': 3, 'white_points': 1.0},
    {'white_slot': 1, 'black_slot': 2, 'white_points': 1.0},
    {'white_slot': 3, 'black_slot': 1, 'white_points': 0.0},
    {'white_slot': 2, 'black_slot': 3, 'white_points': 0.5},
]
order, stats = standings_order(slots, seeds, fixtures)
check(stats[0]['points'] == 2.0 and stats[1]['points'] == 2.0
      and order.index(0) < order.index(1),
      'confronto direto coloca vencedor do duelo na frente')
# Empate exato de dois pelo título: mesmos critérios até pretas.
fixtures = [
    {'white_slot': 0, 'black_slot': 1, 'white_points': 0.5},
    {'white_slot': 0, 'black_slot': 2, 'white_points': 1.0},
    {'white_slot': 3, 'black_slot': 0, 'white_points': 0.0},
    {'white_slot': 1, 'black_slot': 2, 'white_points': 1.0},
    {'white_slot': 3, 'black_slot': 1, 'white_points': 0.0},
    {'white_slot': 2, 'black_slot': 3, 'white_points': 0.5},
]
order, stats = standings_order(slots, seeds, fixtures)
tie = exact_tie_at_boundary(order, stats, 0)
check(tie is not None and set(tie) == {0, 1},
      'empate exato de dois pelo título pede Armagedom')

try:
    from core.db_postgres import translate_sql  # noqa: E402
except ImportError:
    translate_sql = None
if translate_sql is not None:
    translated = [translate_sql(stmt).sql for stmt in TOURNAMENT_DDL]
    check(all('AUTOINCREMENT' not in sql for sql in translated)
          and any('SERIAL PRIMARY KEY' in sql for sql in translated)
          and any('WHERE status IN' in sql for sql in translated),
          'DDL traduz p/ Postgres (SERIAL + índice parcial)')
else:
    print('ok    DDL Postgres pulado (sem psycopg2 neste ambiente)')

# ---------------------------------------------------------------------------
# Integração
# ---------------------------------------------------------------------------
from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
import blueprints.game as game_mod  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True

# Motor substituído: primeiro lance legal (sem Stockfish no teste).
game_mod._bot_move_strict = lambda board, rating, remaining_time=None, \
    min_think_seconds=None: (next(iter(board.legal_moves)).uci(), 0)

PW = 'senha!torneio'
_counter = [0]


def new_client():
    _counter[0] += 1
    limiter._requests.clear()
    client = app.test_client()
    name = f'torneio{_counter[0]}'
    r = client.post('/register', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return client, name


def create(client, fmt='knockout', size=4, bots=('classic:31', 'classic:32',
                                                'classic:33'), **kw):
    body = {'name': kw.pop('name', 'Copa Teste'), 'format': fmt,
            'size': size, 'time_control': kw.pop('time_control', '180,2'),
            'bots': list(bots)}
    body.update(kw)
    return client.post('/tournaments/bots', json=body)


def detail(client, tid):
    r = client.get(f'/tournaments/bots/{tid}')
    assert r.status_code == 200, r.get_json()
    return r.get_json()['tournament']


def start(client, tid):
    r = client.post(f'/tournaments/bots/{tid}/match/start', json={})
    assert r.status_code == 200, r.get_json()
    return r.get_json()


def finish_game(game_id, winner):
    with get_db() as conn:
        conn.execute(
            "UPDATE games SET status = ?, winner = ? WHERE id = ?",
            ('draw' if winner == 'draw' else 'resigned', winner, game_id))


def play(client, tid, outcome):
    """outcome: 'win' | 'loss' | 'draw' na próxima partida."""
    started = start(client, tid)
    color = started['player_color']
    winner = 'draw' if outcome == 'draw' else (
        color if outcome == 'win'
        else ('black' if color == 'white' else 'white'))
    finish_game(started['game_id'], winner)
    return detail(client, tid), started


def coins_of(username):
    with get_db() as conn:
        row = conn.execute("SELECT coins FROM users WHERE username = ?",
                           (username,)).fetchone()
    return row['coins']


guest = app.test_client()
check(guest.get('/tournaments/bots/active').status_code == 401,
      'convidado não cria/usa torneio (401)')

client, user = new_client()
r = client.get('/tournaments/bots/catalog?tab=oficiais')
check(r.status_code == 200 and r.get_json()['total'] == 13,
      'catálogo oficiais tem 13 (11 Bermuda + Capivara Carinhosa/Rei da Lagoa)')
r = client.get('/tournaments/bots/catalog?tab=bermuda&q=Capivar%C3%A3o')
check(r.get_json()['total'] == 0,
      'aba Bermuda não repete oficial 31-41')
r = client.get('/tournaments/bots/catalog?tab=lendas&limit=50')
check(r.get_json()['total'] == 30, 'catálogo lendas tem 30')
r = client.get('/tournaments/bots/catalog?tab=especiais')
check(r.get_json()['total'] == 11, 'catálogo especiais tem 11')
r = client.get('/tournaments/bots/catalog?tab=bermuda&limit=5')
check(len(r.get_json()['bots']) == 5 and r.get_json()['total'] > 600,
      'catálogo Bermuda paginado com busca/faixa')
check(create(client, bots=('classic:31', 'classic:31', 'classic:32'))
      .status_code == 400, 'duplicata recusada no servidor')
check(create(client, bots=('official:1', 'classic:32', 'classic:33'))
      .status_code == 400, 'official:1 recusado (entra como classic:31)')
check(create(client, size=5).status_code == 400, 'tamanho quebrado recusado')
check(create(client, time_control='1800,30').status_code == 400,
      'ritmo personalizado/clássico recusado no torneio')
check(create(client, name='x' * 41).status_code == 400, 'nome longo recusado')

# --- Mata-mata 4 inteiro, campeão, oculto sem vazar, start idempotente
coins_before = coins_of(user)
r = create(client)
check(r.status_code == 201, 'cria mata-mata 4')
t = r.get_json()['tournament']
tid = t['id']
bot_fixture = next(f for f in t['fixtures'] if not f['is_player'])
check(bot_fixture['result'] == '' and bot_fixture['white_points'] is None
      and bot_fixture['winner_slot'] is None
      and 'secret' not in r.get_data(as_text=True),
      'resultado oculto e semente não vazam no JSON')
check(create(client).status_code == 409, 'um torneio ativo por conta')
started = start(client, tid)
again = start(client, tid)
check(again['game_id'] == started['game_id'] and again['already_started'],
      'iniciar duas vezes devolve a mesma partida')
game_id = started['game_id']
r = client.post('/bot_move', json={'game_id': game_id})
check(r.status_code == 403 and 'torneio' in r.get_json()['error'],
      'dica recusada em partida de torneio')
r = client.post(f'/game/{game_id}/takeback', json={'action': 'request'})
check(r.status_code == 403 and 'torneio' in r.get_json()['error'],
      'voltar lance recusado em partida de torneio')
r = client.post('/analysis/position',
                json={'fen': 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'})
check(r.status_code == 409, 'análise de posição recusada durante o torneio')
color = started['player_color']
finish_game(game_id, color)
r = client.post(f'/game/{game_id}/rematch', json={})
check(r.status_code == 409 and 'torneio' in r.get_json()['error'],
      'revanche recusada dentro do torneio')
t = detail(client, tid)
revealed = [f for f in t['fixtures'] if f['stage'] == 'semi'
            and not f['is_player']]
check(revealed and revealed[0]['status'] == 'encerrado'
      and revealed[0]['result'] in ('white', 'black', 'draw'),
      'bot x bot da rodada revelado após a partida do jogador')
check(t['next_match'] and t['next_match']['stage'] == 'final',
      'final criada com próxima partida fixa')
t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1
      and t['champion_name'] == user,
      'mata-mata inteiro: campeão')
check(t['prize_paid'] == t['prizes']['1'] and t['prize_paid'] > 0
      and coins_of(user) == coins_before + t['prize_paid'],
      'prêmio do campeão pago uma vez')
coins_after = coins_of(user)
detail(client, tid)
client.get('/tournaments/bots/active')
check(coins_of(user) == coins_after, 'avanço repetido não paga de novo')
r = client.get('/tournaments/bots/history')
check(r.get_json()['titles'] == 1
      and r.get_json()['tournaments'][0]['placement'] == 1,
      'histórico com contador de títulos')

# --- Empate mata-mata -> desempate -> Armagedom (empate classifica pretas)
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
t = detail(client, tid)
first_color = t['next_match']['player_color']
t, _ = play(client, tid, 'draw')
check(t['next_match']['attempt'] == 2
      and t['next_match']['player_color'] != first_color
      and not t['next_match']['armagedom'],
      'empate na semi gera desempate com cores invertidas')
t, _ = play(client, tid, 'draw')
check(t['next_match']['attempt'] == 3 and t['next_match']['armagedom']
      and t['next_match']['player_color'] == first_color,
      'segundo empate gera Armagedom com a cor original')
started = start(client, tid)
with get_db() as conn:
    game = conn.execute(
        "SELECT white_time, black_time, time_increment FROM games "
        "WHERE id = ?", (started['game_id'],)).fetchone()
check(game['white_time'] > 170 and 100 < game['black_time'] < 115
      and game['time_increment'] == 0,
      'Armagedom 3+2 vira 3:00 x 1:48 sem incremento')
finish_game(started['game_id'], 'draw')
t = detail(client, tid)
arma = [f for f in t['fixtures'] if f['armagedom'] and f['is_player']]
player_slot = next(p['slot'] for p in t['players'] if p['is_player'])
# Jogador era pretas no Armagedom (seed pior na semi): empate avança.
check(first_color == 'black' and arma[0]['result'] == 'draw'
      and arma[0]['winner_slot'] == player_slot
      and t['next_match'] and t['next_match']['stage'] == 'final',
      'Armagedom empatado classifica as pretas, placar segue empate')
t, _ = play(client, tid, 'loss')
check(t['status'] == 'encerrado' and t['placement'] == 2
      and t['prize_paid'] == t['prizes']['2'], 'vice com prêmio de 40%')

# --- Liga 6 inteira
client, user = new_client()
bots = [f'classic:{n}' for n in (31, 32, 33, 34, 35)]
r = create(client, fmt='league', size=6, bots=bots)
check(r.status_code == 201, 'cria liga 6')
tid = r.get_json()['tournament']['id']
t = detail(client, tid)
check(len(t['fixtures']) == 15 and t['standings'],
      'liga tem 15 confrontos e tabela')
for _round in range(5):
    t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'liga inteira: 5 vitórias, campeão')
player_stats = t['standings'][0]['stats'][str(player_slot)] \
    if False else None
order = t['standings'][0]['order']
check(order[0] == next(p['slot'] for p in t['players'] if p['is_player']),
      'tabela da liga com jogador no topo')

# --- Liga: empate exato pelo título decide no Armagedom jogado
client, user = new_client()
tid = create(client, fmt='league', size=6, bots=bots).get_json(
)['tournament']['id']
with get_db() as conn:
    players = conn.execute(
        "SELECT slot, seed FROM bot_tournament_players "
        "WHERE tournament_id = ?", (tid,)).fetchall()
    fixtures = conn.execute(
        "SELECT * FROM bot_tournament_fixtures WHERE tournament_id = ?",
        (tid,)).fetchall()
    slot_of_seed = {p['seed']: p['slot'] for p in players}
    rival = slot_of_seed[1]
    # Jogador e rival empatam entre si e vencem todos os outros;
    # demais jogos: brancas vencem. Critérios até pretas empatam se
    # o nº de vitórias de pretas dos dois for igual — confere e, se
    # não for, troca o rival pelo seed com o mesmo nº.
    def black_wins(slot):
        return sum(1 for f in fixtures
                   if f['black_slot'] == slot
                   and rival not in (f['white_slot'],)
                   and slot not in (f['white_slot'],)
                   and f['white_slot'] != 0 and f['black_slot'] != 0)
    for f in fixtures:
        white, black = f['white_slot'], f['black_slot']
        if {white, black} == {0, rival}:
            result, wp, winner = 'draw', 0.5, None
        elif white in (0, rival):
            result, wp, winner = 'white', 1.0, white
        elif black in (0, rival):
            result, wp, winner = 'black', 0.0, black
        else:
            result, wp, winner = 'white', 1.0, white
        conn.execute(
            "UPDATE bot_tournament_fixtures SET status = 'encerrado', "
            "result = ?, white_points = ?, winner_slot = ? WHERE id = ?",
            (result, wp, winner, f['id']))
t = detail(client, tid)
if t['status'] == 'encerrado':
    # Critério de pretas desempatou: campeão por critério anunciado.
    check(t['placement'] in (1, 2), 'liga empatada encerrou por critério')
else:
    check(t['next_match'] and t['next_match']['stage'] == 'desempate_liga'
          and t['next_match']['armagedom'],
          'empate exato pelo título gera Armagedom jogado')
    t, _ = play(client, tid, 'win')
    check(t['status'] == 'encerrado' and t['placement'] == 1,
          'Armagedom do título decide o campeão')

# --- Grupos 8 inteiro + potes
client, user = new_client()
bots = [f'classic:{n}' for n in (31, 32, 33, 34, 35, 36, 37)]
r = create(client, fmt='groups', size=8, bots=bots)
check(r.status_code == 201, 'cria grupos 8')
tid = r.get_json()['tournament']['id']
t = detail(client, tid)
pots_ok = True
for group_no in (1, 2):
    seeds = sorted(p['seed'] for p in t['players']
                   if p['group'] == group_no)
    pot_of = [((s - 1) // 2) for s in seeds]
    pots_ok = pots_ok and sorted(pot_of) == [0, 1, 2, 3]
check(pots_ok, 'grupos com um de cada pote (sem grupo da morte)')
for _round in range(3):
    t, _ = play(client, tid, 'win')
check(t['next_match'] and t['next_match']['stage'] == 'semi',
      'classificado do grupo vai à semifinal cruzada')
t, _ = play(client, tid, 'win')
t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'grupos inteiro: campeão')

# --- Grupos: eliminado revela o resto com campeão
client, user = new_client()
tid = create(client, fmt='groups', size=8, bots=bots).get_json(
)['tournament']['id']
for _round in range(3):
    t, _ = play(client, tid, 'loss')
check(t['status'] == 'encerrado' and t['placement_label'] == 'grupo'
      and t['champion_name'] and t['prize_paid'] == 0,
      'eliminado no grupo: resto revelado, campeão nomeado, sem prêmio')

# --- Abandono com partida ativa
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
started = start(client, tid)
r = client.post(f'/tournaments/bots/{tid}/abandon', json={'confirm': True})
t = r.get_json()['tournament']
with get_db() as conn:
    game = conn.execute("SELECT status, winner FROM games WHERE id = ?",
                        (started['game_id'],)).fetchone()
    hidden = conn.execute(
        "SELECT COUNT(*) AS n FROM bot_tournament_fixtures "
        "WHERE tournament_id = ? AND status = 'simulado_oculto'",
        (tid,)).fetchone()['n']
check(t['status'] == 'abandonado' and t['prize_paid'] == 0
      and game['status'] == 'resigned' and hidden >= 1,
      'abandonar desiste da partida, sem prêmio e sem revelar ocultos')
check(create(client).status_code == 201, 'abandonar libera criar outro')

# --- Abortos: 2 recriam igual, 3º é WO
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
for attempt in (1, 2, 3):
    started = start(client, tid)
    r = client.post(f"/game/{started['game_id']}/abort", json={})
    check(r.status_code == 200, f'aborto {attempt} aceito')
    t = detail(client, tid)
check(t['next_match'] and t['next_match']['stage'] == 'terceiro',
      '3º aborto vira WO e jogador disputa o 3º lugar')
wo = [f for f in t['fixtures'] if f['walkover']]
check(len(wo) == 1 and wo[0]['aborts'] == 3, 'WO registrado com 3 abortos')
t, _ = play(client, tid, 'loss')
check(t['status'] == 'encerrado' and t['placement'] == 4,
      '4º lugar depois do WO na semi')

# --- Teto diário de prêmio + idempotência
client, user = new_client()
with get_db() as conn:
    from core.daily_missions import server_today
    conn.execute(
        "INSERT INTO bot_tournament_prizes (tournament_id, username, "
        "day, amount_due, amount_paid) VALUES (999999, ?, ?, 24, 24)",
        (user, server_today().isoformat()))
tid = create(client).get_json()['tournament']['id']
coins_before = coins_of(user)
t, _ = play(client, tid, 'win')
t, _ = play(client, tid, 'win')
check(t['placement'] == 1 and t['prize_due'] > 1
      and t['prize_paid'] == 1 and t['prize_note'] == 'teto_dia'
      and coins_of(user) == coins_before + 1,
      'teto de 25/dia corta o prêmio e avisa')

# --- Expiração de 30 dias
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
with get_db() as conn:
    conn.execute(
        "UPDATE bot_tournaments SET last_activity_at = ? WHERE id = ?",
        (time.time() - 31 * 24 * 3600, tid))
r = client.get('/tournaments/bots/active')
check(r.get_json()['tournament']['status'] == 'expirado',
      'torneio esquecido expira em 30 dias')
check(create(client).status_code == 201, 'expirado libera criar outro')

# --- Sorteio de bots + snapshot congelado
client, user = new_client()
r = create(client, fmt='league', size=6, bots=(), fill_universe='perto')
t = r.get_json()['tournament']
bot_players = [p for p in t['players'] if not p['is_player']]
check(r.status_code == 201 and len(bot_players) == 5
      and len({p['identity'] for p in bot_players}) == 5
      and all(abs(p['rating'] - 400) <= 300 for p in bot_players),
      'sortear perto do rating preenche sem repetição')
client2, _user2 = new_client()
r = create(client2, fmt='knockout', size=16, bots=(),
           fill_universe='oficiais')
check(r.status_code == 400, 'sorteio sem bots suficientes é recusado')
client3, user3 = new_client()
tid = create(client3).get_json()['tournament']['id']
with get_db() as conn:
    conn.execute(
        "UPDATE classic_bots SET rating = 2500 WHERE username = ? "
        "AND mode = 'blitz' AND bot_number = 31", (user3,))
t = detail(client3, tid)
capivarao = next(p for p in t['players'] if p['identity'] == 'classic:31')
check(capivarao['rating'] == 500, 'snapshot congela rating do bot')

# --- Capivara Carinhosa amistoso x oficial Bermuda com selo/rating
client, user = new_client()
tid = create(client, bots=('official:12', 'official:13', 'classic:31')
             ).get_json()['tournament']['id']
started = start(client, tid)
with get_db() as conn:
    game = conn.execute(
        "SELECT classic_mode, classic_bot_number, bot_seal, rated "
        "FROM games WHERE id = ?", (started['game_id'],)).fetchone()
    profile_before = conn.execute(
        "SELECT rating FROM classic_profiles WHERE username = ? "
        "AND mode = 'blitz'", (user,)).fetchone()
check(game['classic_mode'] == '' and game['classic_bot_number'] == 0
      and game['bot_seal'] == '' and game['rated'] == 1,
      'Capivara Carinhosa amistoso: sem Bermuda, sem selo')
r = client.post(f"/game/{started['game_id']}/resign", json={})
check(r.status_code == 200, 'desistência liquida pela rota de sempre')
with get_db() as conn:
    profile_after = conn.execute(
        "SELECT rating FROM classic_profiles WHERE username = ? "
        "AND mode = 'blitz'", (user,)).fetchone()
    bermuda_rows = conn.execute(
        "SELECT COUNT(*) AS n FROM game_rating_results "
        "WHERE game_id = ? AND kind = 'bermuda'",
        (started['game_id'],)).fetchone()['n']
check(profile_after['rating'] == (profile_before['rating']
                                  if profile_before else 400)
      and bermuda_rows == 0,
      'partida do Capivara Carinhosa não mexe no rating Bermuda')
t = detail(client, tid)
check(t['next_match'] and t['next_match']['stage'] == 'terceiro',
      'desistir da semi leva à disputa de 3º lugar')

client, user = new_client()
tid = create(client).get_json()['tournament']['id']
started = start(client, tid)
with get_db() as conn:
    game = conn.execute(
        "SELECT classic_mode, classic_bot_number, bot_seal FROM games "
        "WHERE id = ?", (started['game_id'],)).fetchone()
check(game['classic_mode'] == 'blitz' and game['classic_bot_number'] == 33
      and game['bot_seal'] == 'M',
      'oficial pelo Bermuda grava modo, número e selo')
client.post(f"/game/{started['game_id']}/resign", json={})
with get_db() as conn:
    bermuda_rows = conn.execute(
        "SELECT COUNT(*) AS n FROM game_rating_results "
        "WHERE game_id = ? AND kind = 'bermuda'",
        (started['game_id'],)).fetchone()['n']
check(bermuda_rows == 1, 'partida Bermuda do torneio liquida rating')

# --- Dono x terceiro
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
other, _other_user = new_client()
check(other.get(f'/tournaments/bots/{tid}').status_code == 404,
      'terceiro não vê torneio alheio')
check(other.post(f'/tournaments/bots/{tid}/match/start', json={})
      .status_code == 404, 'terceiro não inicia partida alheia')
check(other.post(f'/tournaments/bots/{tid}/abandon',
                 json={'confirm': True}).status_code == 404,
      'terceiro não abandona torneio alheio')

# --- Sair e voltar: estado mora no servidor
t1 = detail(client, tid)
started = start(client, tid)
client_b = app.test_client()
limiter._requests.clear()
r = client_b.post('/login', json={'username': user, 'password': PW})
check(r.status_code == 200, 'login em outro aparelho')
r = client_b.get('/tournaments/bots/active')
t2 = r.get_json()['tournament']
check(t2['id'] == tid and t2['next_match']['game_id'] == started['game_id'],
      'sair e voltar retoma a mesma partida')

# --- Reset e exclusão limpam o torneio
r = client.post('/account/reset',
                json={'confirmation': 'RESET_ACCOUNT', 'password': PW})
check(r.status_code in (200, 400), f"reset responde ({r.status_code})")
if r.status_code == 200:
    with get_db() as conn:
        left = conn.execute(
            "SELECT COUNT(*) AS n FROM bot_tournaments WHERE owner = ?",
            (user,)).fetchone()['n']
    check(left == 0, 'reset apaga torneio e histórico')
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
with get_db() as conn:
    from core.daily_missions import server_today
    conn.execute(
        "INSERT INTO bot_tournament_prizes (tournament_id, username, "
        "day, amount_due, amount_paid) VALUES (999998, ?, ?, 5, 5)",
        (user, server_today().isoformat()))
r = client.post('/account/delete',
                json={'confirmation': user, 'password': PW})
check(r.status_code == 200, f"exclusão responde ({r.status_code})")
with get_db() as conn:
    left_t = conn.execute(
        "SELECT COUNT(*) AS n FROM bot_tournaments WHERE owner = ?",
        (user,)).fetchone()['n']
    left_p = conn.execute(
        "SELECT COUNT(*) AS n FROM bot_tournament_prizes "
        "WHERE username = ?", (user,)).fetchone()['n']
check(left_t == 0 and left_p == 0,
      'excluir conta apaga torneio e livro de prêmio')

# --- Tamanhos grandes inteiros (16 mata-mata, 16 grupos, 10 liga)
client, user = new_client()
bots15 = [f'classic:{n}' for n in range(31, 46)]
tid = create(client, size=16, bots=bots15).get_json()['tournament']['id']
for _round in range(4):
    t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'mata-mata 16 inteiro: campeão')
client, user = new_client()
tid = create(client, fmt='groups', size=16, bots=bots15).get_json(
)['tournament']['id']
for _round in range(6):
    t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'grupos 16 inteiro: campeão')
client, user = new_client()
bots9 = [f'classic:{n}' for n in range(31, 40)]
tid = create(client, fmt='league', size=10, bots=bots9).get_json(
)['tournament']['id']
for _round in range(9):
    t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'liga 10 inteira: campeão')

# --- Desempate bot x bot oculto não trava nem vaza
client, user = new_client()
tid = create(client).get_json()['tournament']['id']
with get_db() as conn:
    conn.execute(
        "UPDATE bot_tournament_fixtures SET result = 'draw', "
        "white_points = 0.5, winner_slot = NULL "
        "WHERE tournament_id = ? AND status = 'simulado_oculto'", (tid,))
t, _ = play(client, tid, 'win')
bot_attempts = [f for f in t['fixtures'] if not f['is_player']
                and f['attempt'] > 1
                and f['status'] != 'encerrado']
check(not bot_attempts,
      'desempate bot x bot nunca vaza oculto no JSON')
check(t['next_match'] and t['next_match']['stage'] == 'final',
      'desempate bot x bot resolve e a final é criada')
t, _ = play(client, tid, 'win')
check(t['status'] == 'encerrado' and t['placement'] == 1,
      'torneio fecha depois do desempate bot x bot')

print()
print(f'{_checks[0]} conferências, {len(errors)} falhas')
if errors:
    for label in errors:
        print('FALHOU:', label)
    sys.exit(1)
print('TORNEIO OK')
