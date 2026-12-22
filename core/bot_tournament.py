"""Torneio contra bots (modo competição): lógica pura + banco.

Desenho: reports/desenho-torneio-20-funcoes.md Parte 1. O torneio é
orquestração sobre o que já existe: a partida do jogador é uma partida
contra bot comum (blueprints/game.py cria, liquida rating Bermuda,
moedas, missões e selo pelas regras de sempre) e os confrontos bot x
bot são placar simulado no servidor, sorteado uma única vez com RNG
semeado por semente secreta + chave do confronto, gravado oculto e
revelado ao fim da rodada do jogador. A API nunca envia resultado
oculto nem a semente.

Invariantes:
- tamanhos fechados por formato (sem bye, sem grupo desigual);
- identidade canônica única por bot ('classic:N' ou 'official:12/13'),
  snapshot de nome/rating/país/selo congelado na criação;
- avanço idempotente (advance_tournament_for_game) chamado na
  liquidação (after_request do blueprint de partida) e reconciliado
  ao abrir a central — crash entre fim da partida e avanço se cura;
- prêmio de colocação com fator de força do campo e teto diário,
  pago uma única vez com livro próprio (bot_tournament_prizes);
- dica/voltar lance/análise em andamento recusados nas rotas de
  partida quando o jogo está vinculado a torneio ativo.
"""
import hashlib
import hmac
import math
import re
import secrets
import time

from core.bot_identity import OFFICIAL_BOT_COUNTRIES, classic_bot_country, classic_bot_identity
from core.constants import (
    CLASSIC_BONUS_BOTS, CLASSIC_BOT_NUMBER_MAX, CLASSIC_LEGENDS,
    CLASSIC_OFFICIAL_BOTS, CLASSIC_SEAL_BY_NUMBER, OFFICIAL_BOTS,
)
from core.daily_missions import add_daily_progress, server_today
from core.sanitize import as_text as _as_text, safe_int as _safe_int

# Formatos e tamanhos válidos (desenho 1.2): fora da tabela cria bye,
# grupo desigual ou rodada sem o jogador.
TOURNAMENT_FORMATS = {
    'knockout': (4, 8, 16),
    'groups': (8, 16),
    'league': (6, 8, 10),
}
ACTIVE_STATUSES = ('ativo', 'partida_em_andamento')
FINISHED_GAME_STATUSES = frozenset({
    'checkmate', 'dead_position', 'draw', 'draw_agreed', 'fifty_moves',
    'finished', 'fivefold_repetition', 'insufficient_material',
    'resigned', 'stalemate', 'seventy_five_moves', 'threefold_repetition',
    'timeout',
})
KNOCKOUT_STAGES = ('oitavas', 'quartas', 'semi', 'final', 'terceiro')
# Prêmio base do campeão por formato/tamanho (desenho 1.12) e fração
# por colocação. Liga premia 1º/2º/3º; mata-mata e grupos, 1º-4º.
PRIZE_BASE = {
    ('knockout', 4): 8, ('knockout', 8): 14, ('knockout', 16): 22,
    ('groups', 8): 16, ('groups', 16): 24,
    ('league', 6): 14, ('league', 8): 18, ('league', 10): 22,
}
PRIZE_SHARES = {
    'knockout': {1: 1.0, 2: 0.4, 3: 0.2, 4: 0.1},
    'groups': {1: 1.0, 2: 0.4, 3: 0.2, 4: 0.1},
    'league': {1: 1.0, 2: 0.4, 3: 0.2},
}
DAILY_PRIZE_CAP = 25
EXPIRY_SECONDS = 30 * 24 * 3600
MAX_ABORTS_PER_FIXTURE = 3  # 2 abortos recriam igual; o 3º é WO
NAME_SUGGESTIONS = (
    'Copa Capivara', 'Brasileirão de Bots', 'Taça Pantanal',
    'Copa Caramelo', 'Torneio do Rio', 'Taça da Lagoa',
)
RANDOM_UNIVERSES = ('perto', 'qualquer', 'oficiais', 'lendas', 'especiais')

TOURNAMENT_DDL = (
    """CREATE TABLE IF NOT EXISTS bot_tournaments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner TEXT NOT NULL,
        name TEXT NOT NULL,
        format TEXT NOT NULL,
        size INTEGER NOT NULL,
        time_control TEXT NOT NULL,
        category TEXT NOT NULL,
        legs INTEGER NOT NULL DEFAULT 1,
        status TEXT NOT NULL DEFAULT 'ativo',
        current_round INTEGER NOT NULL DEFAULT 1,
        secret TEXT NOT NULL,
        player_rating INTEGER NOT NULL,
        field_average INTEGER NOT NULL DEFAULT 0,
        prize_factor REAL NOT NULL DEFAULT 1,
        champion_slot INTEGER,
        player_placement INTEGER,
        placement_label TEXT DEFAULT '',
        prize_due INTEGER NOT NULL DEFAULT 0,
        prize_paid INTEGER NOT NULL DEFAULT 0,
        prize_note TEXT DEFAULT '',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        last_activity_at REAL NOT NULL DEFAULT 0,
        finished_at TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS bot_tournament_players (
        tournament_id INTEGER NOT NULL,
        slot INTEGER NOT NULL,
        kind TEXT NOT NULL,
        identity TEXT NOT NULL DEFAULT '',
        bot_number INTEGER NOT NULL DEFAULT 0,
        name TEXT NOT NULL,
        rating INTEGER NOT NULL,
        country TEXT DEFAULT '',
        seal TEXT DEFAULT '',
        seed INTEGER NOT NULL,
        group_no INTEGER NOT NULL DEFAULT 0,
        placement INTEGER,
        eliminated_stage TEXT DEFAULT '',
        PRIMARY KEY (tournament_id, slot)
    )""",
    """CREATE TABLE IF NOT EXISTS bot_tournament_fixtures (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tournament_id INTEGER NOT NULL,
        fixture_key TEXT NOT NULL,
        stage TEXT NOT NULL,
        round_no INTEGER NOT NULL,
        group_no INTEGER NOT NULL DEFAULT 0,
        bracket_index INTEGER NOT NULL DEFAULT 0,
        leg_no INTEGER NOT NULL DEFAULT 1,
        white_slot INTEGER NOT NULL,
        black_slot INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'pendente',
        game_id TEXT,
        result TEXT DEFAULT '',
        white_points REAL,
        winner_slot INTEGER,
        simulated INTEGER NOT NULL DEFAULT 0,
        walkover INTEGER NOT NULL DEFAULT 0,
        attempt_no INTEGER NOT NULL DEFAULT 1,
        parent_fixture_id INTEGER,
        armagedom INTEGER NOT NULL DEFAULT 0,
        aborts INTEGER NOT NULL DEFAULT 0,
        claim_at REAL NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (tournament_id, fixture_key)
    )""",
    """CREATE TABLE IF NOT EXISTS bot_tournament_prizes (
        tournament_id INTEGER PRIMARY KEY,
        username TEXT NOT NULL,
        day TEXT NOT NULL,
        amount_due INTEGER NOT NULL,
        amount_paid INTEGER NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""",
    "CREATE INDEX IF NOT EXISTS bot_tournaments_owner_status_idx "
    "ON bot_tournaments (CAST(owner AS TEXT), CAST(status AS TEXT))",
    # Um torneio ativo por conta, também no banco (a rota serializa
    # pela trava de escopo; o índice é a segunda trava).
    "CREATE UNIQUE INDEX IF NOT EXISTS bot_tournaments_one_active_idx "
    "ON bot_tournaments (owner) WHERE status IN ('ativo', 'partida_em_andamento')",
    "CREATE INDEX IF NOT EXISTS bot_tournament_fixtures_game_idx "
    "ON bot_tournament_fixtures (CAST(game_id AS TEXT))",
    "CREATE INDEX IF NOT EXISTS bot_tournament_fixtures_tournament_idx "
    "ON bot_tournament_fixtures (tournament_id, round_no, bracket_index)",
    "CREATE INDEX IF NOT EXISTS bot_tournament_prizes_user_day_idx "
    "ON bot_tournament_prizes (CAST(username AS TEXT), CAST(day AS TEXT))",
)


# ---------------------------------------------------------------------------
# Lógica pura (testável sem banco)
# ---------------------------------------------------------------------------

def parse_identity(value):
    """'classic:N' (1..711) ou 'official:12/13' -> (tipo, número) ou None.

    Oficial 1-11 só entra pela identidade Bermuda (classic:31-41, o
    mesmo bot desde a Beta 349): 'official:1' é recusado para o mesmo
    bot não entrar duas vezes com dois números.
    """
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r'(classic|official):(\d{1,3})', value.strip())
    if not match:
        return None
    kind, number = match.group(1), int(match.group(2))
    if kind == 'classic' and 1 <= number <= CLASSIC_BOT_NUMBER_MAX:
        return kind, number
    if kind == 'official' and number in (12, 13):
        return kind, number
    return None


def identity_tab(identity):
    """Aba do seletor da identidade canônica."""
    parsed = parse_identity(identity)
    if not parsed:
        return ''
    kind, number = parsed
    if kind == 'official':
        return 'oficiais'
    if number <= len(CLASSIC_LEGENDS):
        return 'lendas'
    if number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
        return 'oficiais'
    if number > 700:
        return 'especiais'
    return 'bermuda'


def official_snapshot(number):
    """Snapshot de catálogo do oficial 12/13 (sem selo, amistoso)."""
    for num, name, rating, _seal in OFFICIAL_BOTS:
        if num == number:
            return {
                'identity': f'official:{number}', 'kind': 'bot',
                'bot_number': number, 'name': name, 'rating': rating,
                'country': OFFICIAL_BOT_COUNTRIES.get(number, ''),
                'seal': '', 'amistoso': True,
            }
    return None


def classic_snapshot(number, rating):
    """Snapshot do bot clássico/Bermuda com o rating da conta."""
    name, country = classic_bot_identity(number)
    return {
        'identity': f'classic:{number}', 'kind': 'bot',
        'bot_number': number, 'name': name,
        'rating': max(200, min(3000, _safe_int(rating, 500) or 500)),
        'country': country or classic_bot_country(number),
        'seal': CLASSIC_SEAL_BY_NUMBER.get(number, ''),
        'amistoso': False,
    }


def clean_tournament_name(raw, fallback_index=0):
    """Nome 3-40, espaços colapsados, sem controle; vazio sugere.

    Devolve (nome, erro). Nome é privado (só o dono vê): sem
    moderação, só escape na exibição.
    """
    if raw is None:
        raw = ''
    if not isinstance(raw, str):
        return '', 'Nome do torneio inválido.'
    name = ''.join(ch for ch in raw if ch == ' ' or not _is_control(ch))
    name = ' '.join(name.split())
    if not name:
        return NAME_SUGGESTIONS[fallback_index % len(NAME_SUGGESTIONS)], ''
    if len(name) < 3:
        return '', 'O nome do torneio precisa de pelo menos 3 caracteres.'
    if len(name) > 40:
        return '', 'O nome do torneio pode ter no máximo 40 caracteres.'
    return name, ''


def _is_control(ch):
    return ord(ch) < 32 or ord(ch) == 127


def berger_rounds(slots):
    """Tabela de Berger (método do círculo) para n par.

    Rodadas de pares (brancas, pretas). Invariantes conferidos em
    teste para 4/6/8/10: todo mundo joga toda rodada, cada par se
    enfrenta 1x, diferença de brancas de no máximo 1 e ninguém tem 3
    partidas seguidas da mesma cor.
    """
    n = len(slots)
    if n < 2 or n % 2:
        raise ValueError('Berger exige número par de participantes')
    rounds = []
    for r in range(n - 1):
        pairs = []
        fixed, rotating = slots[n - 1], slots[r]
        pairs.append((rotating, fixed) if r % 2 == 0 else (fixed, rotating))
        for i in range(1, n // 2):
            x = slots[(r + i) % (n - 1)]
            y = slots[(r - i) % (n - 1)]
            pairs.append((x, y) if i % 2 == 1 else (y, x))
        rounds.append(pairs)
    return rounds


def bracket_seed_order(size):
    """Ordem de seeds da chave: pares adjacentes se enfrentam.

    16 -> 1x16, 8x9, 5x12, 4x13, 6x11, 3x14, 7x10, 2x15 (a ordem do
    desenho; favoritos só se cruzam no fim).
    """
    if size not in (4, 8, 16):
        raise ValueError('chave só para 4, 8 ou 16')
    order = [1, 2]
    current = 2
    while current < size:
        nxt = current * 2
        expanded = []
        for index, seed in enumerate(order):
            pair = (seed, nxt + 1 - seed)
            expanded.extend(pair if index % 2 == 0 else pair[::-1])
        order = expanded
        current = nxt
    return order


def knockout_stage(size, phase_round):
    """Nome da fase do mata-mata: rodada 1..log2(size)."""
    total = int(math.log2(size))
    remaining = total - phase_round
    return {0: 'final', 1: 'semi', 2: 'quartas', 3: 'oitavas'}[remaining]


def simulate_probabilities(rating_white, rating_black):
    """(p_brancas, p_empate, p_pretas) do confronto bot x bot.

    Fórmula do desenho 1.10. Não usa elo_expected de core/engine.py
    porque ele limita a diferença a ±400 (proteção contra rating
    corrompido): Capivarão x Fish venceria ~9% das simulações, contra
    o desenho ("praticamente nunca"). Aqui os ratings são snapshot
    validado (200..3000), sem risco de overflow.
    """
    rw = max(200.0, min(3000.0, float(rating_white)))
    rb = max(200.0, min(3000.0, float(rating_black)))
    expected = 1.0 / (1.0 + 10.0 ** (-(rw + 30.0 - rb) / 400.0))
    mean = (rw + rb) / 2.0
    p_draw = min(0.30, 0.08 + 0.00007 * mean) * math.exp(-abs(rw - rb) / 500.0)
    # Nunca probabilidade negativa: empate limitado pela expectativa.
    p_draw = min(p_draw, 2.0 * min(expected, 1.0 - expected))
    p_white = expected - p_draw / 2.0
    p_black = 1.0 - expected - p_draw / 2.0
    return p_white, p_draw, p_black


def simulate_result(rating_white, rating_black, uniform):
    """Placar simulado a partir de um uniforme [0,1) determinístico."""
    p_white, p_draw, _p_black = simulate_probabilities(rating_white, rating_black)
    if uniform < p_white:
        return 'white'
    if uniform < p_white + p_draw:
        return 'draw'
    return 'black'


def prize_factor(field_average, player_rating):
    """Fator de força do campo: clamp(0,5..1,5; 1+(média-jogador)/800)."""
    factor = 1.0 + (float(field_average) - float(player_rating)) / 800.0
    return max(0.5, min(1.5, factor))


def prize_amounts(fmt, size, factor):
    """Prêmio por colocação: piso, mínimo 1 se a colocação premia."""
    base = PRIZE_BASE.get((fmt, size), 0)
    amounts = {}
    for placement, share in PRIZE_SHARES.get(fmt, {}).items():
        amounts[placement] = max(1, int(math.floor(base * factor * share)))
    return amounts


def armagedom_clocks(time_initial):
    """Armagedom: brancas tempo cheio, pretas 60%, sem incremento."""
    return float(time_initial), round(float(time_initial) * 0.6, 1)


def standings_order(slots, seeds, fixtures):
    """Classificação de liga/grupo pelos critérios do desenho 1.9.

    slots: participantes do escopo; seeds: slot->seed; fixtures:
    confrontos encerrados/revelados do escopo (dicts com white_slot,
    black_slot, white_points). Devolve (ordem, stats por slot).
    Critérios: pontos, confronto direto (mini-liga entre empatados),
    Sonneborn-Berger, vitórias, vitórias de pretas, seed.
    """
    stats = {slot: {'points': 0.0, 'wins': 0, 'black_wins': 0,
                    'draws': 0, 'losses': 0,
                    'sb': 0.0, 'played': 0} for slot in slots}
    closed = [f for f in fixtures
              if f['white_slot'] in stats and f['black_slot'] in stats
              and f.get('white_points') is not None]
    def _bp(f):
        # WO duplo online grava 0-0 (black_points explicito); nos
        # bots a soma e sempre 1 e o campo nem existe.
        raw = f.get('black_points')
        return 1.0 - float(f['white_points']) if raw is None else float(raw)
    for f in closed:
        wp = float(f['white_points'])
        bp = _bp(f)
        stats[f['white_slot']]['points'] += wp
        stats[f['black_slot']]['points'] += bp
        stats[f['white_slot']]['played'] += 1
        stats[f['black_slot']]['played'] += 1
        if wp == 1.0:
            stats[f['white_slot']]['wins'] += 1
            stats[f['black_slot']]['losses'] += 1
        elif bp == 1.0:
            stats[f['black_slot']]['wins'] += 1
            stats[f['black_slot']]['black_wins'] += 1
            stats[f['white_slot']]['losses'] += 1
        elif wp == 0.5 and bp == 0.5:
            stats[f['white_slot']]['draws'] += 1
            stats[f['black_slot']]['draws'] += 1
        else:  # WO duplo 0-0: derrota para os dois, sem empate
            stats[f['white_slot']]['losses'] += 1
            stats[f['black_slot']]['losses'] += 1
    for f in closed:
        wp = float(f['white_points'])
        bp = _bp(f)
        if wp == 1.0:
            stats[f['white_slot']]['sb'] += stats[f['black_slot']]['points']
        elif wp == 0.5 and bp == 0.5:
            stats[f['white_slot']]['sb'] += stats[f['black_slot']]['points'] / 2.0
            stats[f['black_slot']]['sb'] += stats[f['white_slot']]['points'] / 2.0
        elif bp == 1.0:
            stats[f['black_slot']]['sb'] += stats[f['white_slot']]['points']

    def head_to_head(group):
        points = {slot: 0.0 for slot in group}
        members = set(group)
        for f in closed:
            if f['white_slot'] in members and f['black_slot'] in members:
                points[f['white_slot']] += float(f['white_points'])
                points[f['black_slot']] += _bp(f)
        return points

    def refine(groups, key_fn):
        refined = []
        for group in groups:
            if len(group) == 1:
                refined.append(group)
                continue
            keys = {slot: key_fn(slot, group) for slot in group}
            ordered = sorted(group, key=lambda s: -keys[s])
            current = [ordered[0]]
            for slot in ordered[1:]:
                if keys[slot] == keys[current[0]]:
                    current.append(slot)
                else:
                    refined.append(current)
                    current = [slot]
            refined.append(current)
        return refined

    groups = [sorted(slots, key=lambda s: seeds[s])]
    groups = refine(groups, lambda s, _g: stats[s]['points'])
    h2h_cache = {}

    def h2h_key(slot, group):
        cache_key = frozenset(group)
        if cache_key not in h2h_cache:
            h2h_cache[cache_key] = head_to_head(group)
        return h2h_cache[cache_key][slot]

    groups = refine(groups, h2h_key)
    for stat in ('sb', 'wins', 'black_wins'):
        groups = refine(groups, lambda s, _g, stat=stat: stats[s][stat])
    order = []
    for group in groups:
        order.extend(sorted(group, key=lambda s: seeds[s]))
    # Tuple de critérios (sem seed) p/ detectar empate exato.
    for slot in slots:
        group = [s for s in slots if stats[s]['points'] == stats[slot]['points']]
        stats[slot]['criteria'] = (
            stats[slot]['points'], head_to_head(group)[slot],
            round(stats[slot]['sb'], 6), stats[slot]['wins'],
            stats[slot]['black_wins'])
    return order, stats


def exact_tie_at_boundary(order, stats, boundary_index):
    """Empate exato disputando a fronteira (título ou última vaga).

    boundary_index é a última posição dentro (0 = título da liga,
    1 = última vaga do grupo). Devolve (slot_dentro, slot_fora) se
    exatamente dois empatam em todos os critérios até vitórias de
    pretas disputando a fronteira; senão None (decide o seed).
    """
    if boundary_index + 1 >= len(order):
        return None
    inside = order[boundary_index]
    criteria = stats[inside]['criteria']
    cluster = [s for s in order if stats[s]['criteria'] == criteria]
    if len(cluster) != 2:
        return None
    positions = sorted(order.index(s) for s in cluster)
    if positions != [boundary_index, boundary_index + 1]:
        return None
    return cluster[0] if order.index(cluster[0]) == boundary_index else cluster[1], \
        cluster[1] if order.index(cluster[0]) == boundary_index else cluster[0]


def _hmac_uniform(secret, label):
    digest = hmac.new(str(secret).encode(), str(label).encode(),
                      hashlib.sha256).digest()
    return int.from_bytes(digest[:8], 'big') / float(1 << 64)


def _hmac_key(secret, label):
    return hmac.new(str(secret).encode(), str(label).encode(),
                    hashlib.sha256).hexdigest()


# ---------------------------------------------------------------------------
# Banco: leitura de estado
# ---------------------------------------------------------------------------

def _row_dict(row):
    return dict(row) if row is not None else None


def load_tournament(conn, tournament_id):
    return _row_dict(conn.execute(
        "SELECT * FROM bot_tournaments WHERE id = ?",
        (tournament_id,)).fetchone())


def load_players(conn, tournament_id):
    rows = conn.execute(
        "SELECT * FROM bot_tournament_players WHERE tournament_id = ? "
        "ORDER BY slot", (tournament_id,)).fetchall()
    return [_row_dict(r) for r in rows]


def load_fixtures(conn, tournament_id):
    rows = conn.execute(
        "SELECT * FROM bot_tournament_fixtures WHERE tournament_id = ? "
        "ORDER BY round_no, bracket_index, attempt_no, id",
        (tournament_id,)).fetchall()
    return [_row_dict(r) for r in rows]


def active_tournament_for(conn, owner):
    return _row_dict(conn.execute(
        "SELECT * FROM bot_tournaments WHERE CAST(owner AS TEXT) = ? "
        "AND CAST(status AS TEXT) IN ('ativo', 'partida_em_andamento') "
        "ORDER BY id DESC LIMIT 1", (owner,)).fetchone())


def tournament_for_game(conn, game_id):
    """Torneio/confronto vinculados a uma partida, ou None."""
    if not game_id:
        return None
    row = conn.execute(
        "SELECT t.id AS tournament_id, t.owner, t.status AS tournament_status, "
        "f.id AS fixture_id, f.status AS fixture_status, f.stage "
        "FROM bot_tournament_fixtures f "
        "JOIN bot_tournaments t ON t.id = f.tournament_id "
        "WHERE CAST(f.game_id AS TEXT) = ? LIMIT 1", (game_id,)).fetchone()
    return _row_dict(row)


def is_active_tournament_game(conn, game_id):
    """Partida vinculada a torneio ativo (trava dica/voltar lance)."""
    info = tournament_for_game(conn, game_id)
    return bool(info and _as_text(info['tournament_status']) in ACTIVE_STATUSES)


def prize_paid_today(conn, username, day=None):
    day = (day or server_today()).isoformat()
    row = conn.execute(
        "SELECT COALESCE(SUM(amount_paid), 0) AS total "
        "FROM bot_tournament_prizes WHERE CAST(username AS TEXT) = ? "
        "AND CAST(day AS TEXT) = ?", (username, day)).fetchone()
    return max(0, _safe_int(row['total'], 0)) if row else 0


# ---------------------------------------------------------------------------
# Criação (atômica: participantes, seeds, confrontos e simulações
# ocultas nascem na mesma transação do chamador)
# ---------------------------------------------------------------------------

def create_tournament(conn, owner, name, fmt, size, time_control, category,
                      player_name, player_rating, bots, legs=1):
    """Cria o torneio com snapshots já resolvidos/validados pela rota.

    bots: lista de snapshots (classic_snapshot/official_snapshot) com
    exatamente size-1 itens, sem duplicata. Devolve o id.
    """
    if fmt not in TOURNAMENT_FORMATS or size not in TOURNAMENT_FORMATS[fmt]:
        raise ValueError('formato/tamanho inválido')
    if legs not in (1, 2):
        raise ValueError('ida/volta inválido')
    if len(bots) != size - 1:
        raise ValueError('número de bots inválido')
    identities = [b['identity'] for b in bots]
    if len(set(identities)) != len(identities):
        raise ValueError('bot duplicado')
    secret = secrets.token_hex(32)
    player_rating = max(200, min(3000, _safe_int(player_rating, 400) or 400))
    field_average = round(sum(b['rating'] for b in bots) / len(bots))
    factor = prize_factor(field_average, player_rating)
    now = time.time()
    cursor = conn.execute(
        "INSERT INTO bot_tournaments (owner, name, format, size, "
        "time_control, category, legs, status, current_round, secret, "
        "player_rating, field_average, prize_factor, last_activity_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, 'ativo', 1, ?, ?, ?, ?, ?)",
        (owner, name, fmt, size, time_control, category, legs, secret,
         player_rating, field_average, factor, now))
    tournament_id = cursor.lastrowid

    participants = [{
        'slot': 0, 'kind': 'player', 'identity': '', 'bot_number': 0,
        'name': player_name, 'rating': player_rating, 'country': '',
        'seal': '',
    }]
    for index, bot in enumerate(bots, start=1):
        participants.append(dict(bot, slot=index))
    # Seed pelo rating do snapshot; empate pela semente secreta.
    seeded = sorted(
        participants,
        key=lambda p: (-p['rating'],
                       _hmac_key(secret, f"seed:{p['identity'] or 'player'}")))
    for seed, participant in enumerate(seeded, start=1):
        participant['seed'] = seed
    # Grupos: potes por seed, um de cada pote por grupo, sorteado
    # dentro do pote pela semente do servidor.
    if fmt == 'groups':
        group_count = size // 4
        by_seed = sorted(participants, key=lambda p: p['seed'])
        pots = [by_seed[i * group_count:(i + 1) * group_count]
                for i in range(4)]
        groups = [[] for _ in range(group_count)]
        for pot in pots:
            shuffled = sorted(
                pot, key=lambda p: _hmac_key(
                    secret, f"pot:{p['identity'] or 'player'}"))
            for group_no, participant in enumerate(shuffled):
                participant['group_no'] = group_no + 1
                groups[group_no].append(participant)
    else:
        for participant in participants:
            participant['group_no'] = 0
    for p in participants:
        conn.execute(
            "INSERT INTO bot_tournament_players (tournament_id, slot, "
            "kind, identity, bot_number, name, rating, country, seal, "
            "seed, group_no) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (tournament_id, p['slot'], p['kind'], p['identity'],
             p['bot_number'], p['name'], p['rating'], p['country'],
             p['seal'], p['seed'], p['group_no']))
    _create_initial_fixtures(conn, tournament_id)
    return tournament_id


def _player_slot(players):
    for p in players:
        if p['kind'] == 'player':
            return p['slot']
    return 0


def _insert_fixture(conn, tournament, players_by_slot, *, stage, round_no,
                    white_slot, black_slot, group_no=0, bracket_index=0,
                    attempt_no=1, parent_fixture_id=None, armagedom=0,
                    leg_no=1):
    """Insere confronto; bot x bot já nasce simulado e oculto.

    O sorteio usa HMAC(semente secreta, chave do confronto): uma
    única vez, sem reroll ao sair/abandonar/recarregar.
    """
    key = (f"{stage}:{round_no}:{group_no}:{bracket_index}:"
           f"{white_slot}x{black_slot}:a{attempt_no}:l{leg_no}")
    existing = conn.execute(
        "SELECT id FROM bot_tournament_fixtures WHERE tournament_id = ? "
        "AND CAST(fixture_key AS TEXT) = ?",
        (tournament['id'], key)).fetchone()
    if existing:
        return existing['id']
    player_slot = _player_slot(list(players_by_slot.values()))
    is_player_fixture = player_slot in (white_slot, black_slot)
    status = 'pendente'
    result = ''
    white_points = None
    winner_slot = None
    simulated = 0
    if not is_player_fixture:
        simulated = 1
        status = 'simulado_oculto'
        uniform = _hmac_uniform(tournament['secret'],
                                f"sim:{tournament['id']}:{key}")
        result = simulate_result(players_by_slot[white_slot]['rating'],
                                 players_by_slot[black_slot]['rating'],
                                 uniform)
        white_points = {'white': 1.0, 'draw': 0.5, 'black': 0.0}[result]
        if result == 'white':
            winner_slot = white_slot
        elif result == 'black':
            winner_slot = black_slot
        elif armagedom:
            # Empate no Armagedom classifica as pretas; o placar
            # continua empate (white_points 0,5).
            winner_slot = black_slot
    cursor = conn.execute(
        "INSERT INTO bot_tournament_fixtures (tournament_id, "
        "fixture_key, stage, round_no, group_no, bracket_index, leg_no, "
        "white_slot, black_slot, status, result, white_points, "
        "winner_slot, simulated, attempt_no, parent_fixture_id, "
        "armagedom) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (tournament['id'], key, stage, round_no, group_no, bracket_index,
         leg_no, white_slot, black_slot, status, result, white_points,
         winner_slot, simulated, attempt_no, parent_fixture_id, armagedom))
    return cursor.lastrowid


def _whites_count(fixtures, slot):
    return sum(1 for f in fixtures
               if f['status'] == 'encerrado' and f['white_slot'] == slot)


def _color_history(fixtures, slot):
    """Cores já jogadas pelo slot, em ordem de rodada/tentativa."""
    played = [f for f in fixtures
              if f['status'] == 'encerrado'
              and slot in (f['white_slot'], f['black_slot'])]
    played.sort(key=lambda f: (f['round_no'], f['attempt_no'], f['id']))
    return ['white' if f['white_slot'] == slot else 'black'
            for f in played]


def _knockout_colors(fixtures, players_by_slot, slot_a, slot_b, phase_round):
    """Cores do mata-mata sem 3 seguidas da mesma cor (volta 1).

    Ordem de justiça: (1) o jogador nunca faz a 3ª seguida — a
    promessa da tela; (2) ninguém faz a 3ª seguida quando dá para
    evitar; (3) alternar a cor da partida anterior; (4) menos
    brancas joga de brancas; (5) desempate antigo por paridade de
    rodada/seed. Antes só (4)+(5) valiam e mata-mata 16 / grupos
    16 entregavam P-B-B-B / P-B-P-B-B-B vencendo tudo.
    """
    history = {slot: _color_history(fixtures, slot)
               for slot in (slot_a, slot_b)}
    whites = {slot: _whites_count(fixtures, slot)
              for slot in (slot_a, slot_b)}
    seed_a = players_by_slot[slot_a]['seed']
    seed_b = players_by_slot[slot_b]['seed']
    better, worse = (slot_a, slot_b) if seed_a < seed_b else (slot_b, slot_a)
    preferred_white = better if phase_round % 2 == 1 else worse
    player_slot = _player_slot(list(players_by_slot.values()))

    def penalty(white, black):
        colors = {white: 'white', black: 'black'}
        player_third = 0
        thirds = repeats = 0
        for slot, color in colors.items():
            hist = history[slot]
            if len(hist) >= 2 and hist[-1] == hist[-2] == color:
                thirds += 1
                if slot == player_slot:
                    player_third = 1
            if hist and hist[-1] == color:
                repeats += 1
        return (player_third, thirds, repeats,
                whites[white] - whites[black],
                0 if white == preferred_white else 1)

    orientations = [(slot_a, slot_b), (slot_b, slot_a)]
    return min(orientations, key=lambda pair: penalty(*pair))


def _avoid_player_third(fixtures, players_by_slot, white, black):
    """Armagedom de desempate (grupo/liga): melhor seed de pretas
    pelo empate, mas o jogador não faz a 3ª seguida da mesma cor;
    nesse caso as cores trocam e a vantagem do empate segue com
    as pretas, como em todo Armagedom."""
    player_slot = _player_slot(list(players_by_slot.values()))
    if player_slot not in (white, black):
        return white, black
    color = 'white' if player_slot == white else 'black'
    hist = _color_history(fixtures, player_slot)
    if len(hist) >= 2 and hist[-1] == hist[-2] == color:
        return black, white
    return white, black


def _legs_of(tournament):
    try:
        return 2 if int(tournament.get('legs') or 1) == 2 else 1
    except (TypeError, ValueError, AttributeError):
        return 1


def _insert_tie(conn, tournament, by_slot, *, stage, round_no, slot_a,
                slot_b, group_no=0, bracket_index=0, phase_round=1,
                fixtures=()):
    """Confronto de mata-mata: 1 partida ou ida/volta (cores
    invertidas na volta, agregado decide; empate no agregado vai
    para o Armagedom, ver _create_tiebreak_if_needed)."""
    white, black = _knockout_colors(
        list(fixtures), by_slot, slot_a, slot_b, phase_round)
    _insert_fixture(
        conn, tournament, by_slot, stage=stage, round_no=round_no,
        white_slot=white, black_slot=black, group_no=group_no,
        bracket_index=bracket_index, leg_no=1)
    if _legs_of(tournament) == 2:
        _insert_fixture(
            conn, tournament, by_slot, stage=stage, round_no=round_no,
            white_slot=black, black_slot=white, group_no=group_no,
            bracket_index=bracket_index, leg_no=2)


def _create_initial_fixtures(conn, tournament_id):
    tournament = load_tournament(conn, tournament_id)
    players = load_players(conn, tournament_id)
    by_slot = {p['slot']: p for p in players}
    by_seed = {p['seed']: p['slot'] for p in players}
    fmt, size = tournament['format'], tournament['size']
    legs = _legs_of(tournament)
    if fmt == 'knockout':
        order = bracket_seed_order(size)
        for index in range(size // 2):
            slot_a = by_seed[order[2 * index]]
            slot_b = by_seed[order[2 * index + 1]]
            _insert_tie(
                conn, tournament, by_slot,
                stage=knockout_stage(size, 1), round_no=1,
                slot_a=slot_a, slot_b=slot_b, bracket_index=index,
                phase_round=1)
    elif fmt == 'league':
        ordered = [by_seed[seed] for seed in range(1, size + 1)]
        rounds = berger_rounds(ordered)
        for leg in range(legs):
            for round_no, pairs in enumerate(rounds, start=1):
                for index, (white, black) in enumerate(pairs):
                    if leg:
                        white, black = black, white
                    _insert_fixture(
                        conn, tournament, by_slot, stage='liga',
                        round_no=leg * len(rounds) + round_no,
                        white_slot=white, black_slot=black,
                        bracket_index=index, leg_no=leg + 1)
    else:  # groups
        for group_no in range(1, size // 4 + 1):
            members = sorted(
                (p for p in players if p['group_no'] == group_no),
                key=lambda p: p['seed'])
            ordered = [p['slot'] for p in members]
            rounds = berger_rounds(ordered)
            for leg in range(legs):
                for round_no, pairs in enumerate(rounds, start=1):
                    for index, (white, black) in enumerate(pairs):
                        if leg:
                            white, black = black, white
                        _insert_fixture(
                            conn, tournament, by_slot, stage='grupo',
                            round_no=leg * len(rounds) + round_no,
                            group_no=group_no,
                            white_slot=white, black_slot=black,
                            bracket_index=(group_no - 1) * 2 + index,
                            leg_no=leg + 1)


# ---------------------------------------------------------------------------
# Progresso: revelação, próximos confrontos, fim e prêmio
# ---------------------------------------------------------------------------

def _fixture_children(fixtures):
    children = {}
    for f in fixtures:
        if f['parent_fixture_id']:
            children[f['parent_fixture_id']] = f
    return children


def _tie_fixtures(fixture, fixtures):
    """Partidas do mesmo confronto (ida, volta e Armagedom)."""
    return [f for f in fixtures
            if f['stage'] == fixture['stage']
            and f['round_no'] == fixture['round_no']
            and f['group_no'] == fixture['group_no']
            and f['bracket_index'] == fixture['bracket_index']]


def tie_aggregate(fixture, fixtures):
    """(pontos do slot A, pontos do slot B, slots) das pernas
    encerradas de um confronto ida/volta; None sem ida/volta."""
    legs = [f for f in _tie_fixtures(fixture, fixtures)
            if _safe_int(f.get('leg_no'), 1) in (1, 2)]
    if len(legs) < 2:
        return None
    slot_a, slot_b = legs[0]['white_slot'], legs[0]['black_slot']
    points = {slot_a: 0.0, slot_b: 0.0}
    for f in legs:
        if f['status'] != 'encerrado' or f['white_points'] is None:
            continue
        wp = float(f['white_points'])
        points[f['white_slot']] += wp
        points[f['black_slot']] += 1.0 - wp
    return points[slot_a], points[slot_b], (slot_a, slot_b)


def _decided_winner(fixture, children, fixtures=None):
    """Quem avança do confronto.

    Ida/volta: agregado das duas pernas; empate no agregado só
    decide no Armagedom (leg_no 3). Jogo único: segue a cadeia de
    desempate (attempt_no) como antes.
    """
    if fixtures is not None and any(
            _safe_int(f.get('leg_no'), 1) in (2, 3)
            for f in _tie_fixtures(fixture, fixtures)):
        # So ida/volta decide por agregado; jogo unico segue a
        # cadeia de desempate abaixo.
        aggregate = tie_aggregate(fixture, fixtures)
        if aggregate is not None:
            legs = [f for f in _tie_fixtures(fixture, fixtures)
                    if _safe_int(f.get('leg_no'), 1) in (1, 2)]
            if not all(f['status'] == 'encerrado' for f in legs):
                return None
            points_a, points_b, (slot_a, slot_b) = aggregate
            if points_a != points_b:
                return slot_a if points_a > points_b else slot_b
            decider = next(
                (f for f in _tie_fixtures(fixture, fixtures)
                 if _safe_int(f.get('leg_no'), 1) == 3), None)
            if decider is not None and decider['status'] == 'encerrado':
                return decider['winner_slot']
            return None
    current = fixture
    while current is not None:
        if current['winner_slot'] is not None:
            return current['winner_slot']
        if current['status'] != 'encerrado':
            return None
        current = children.get(current['id'])
    return None


def _chain_closed(fixture, children, fixtures=None):
    """Confronto e desempates encerrados com vencedor definido."""
    return _decided_winner(fixture, children, fixtures) is not None


def _reveal_due_fixtures(conn, tournament, players, fixtures, reveal_all):
    """Revela bot x bot cuja rodada do jogador já terminou."""
    player_slot = _player_slot(players)
    changed = False
    for f in fixtures:
        if f['status'] != 'simulado_oculto':
            continue
        if reveal_all:
            due = True
        else:
            same_round_player = [
                pf for pf in fixtures
                if player_slot in (pf['white_slot'], pf['black_slot'])
                and pf['round_no'] == f['round_no']]
            if same_round_player:
                due = all(pf['status'] == 'encerrado'
                          for pf in same_round_player)
            else:
                due = all(
                    pf['status'] == 'encerrado' for pf in fixtures
                    if player_slot in (pf['white_slot'], pf['black_slot'])
                    and pf['round_no'] < f['round_no'])
        if due:
            updated = conn.execute(
                "UPDATE bot_tournament_fixtures SET status = 'encerrado', "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
                "AND CAST(status AS TEXT) = 'simulado_oculto'",
                (f['id'],))
            changed = changed or updated.rowcount >= 1
    return changed


def _player_is_done(tournament, players, fixtures):
    """Jogador sem mais partidas: eliminado, campeão ou colocado."""
    player_slot = _player_slot(players)
    children = _fixture_children(fixtures)
    fmt = tournament['format']
    if fmt == 'league':
        league = [f for f in fixtures if f['stage'] == 'liga']
        if not league or not all(f['status'] == 'encerrado' for f in league):
            return False
        tiebreaks = [f for f in fixtures if f['stage'] == 'desempate_liga']
        return all(f['status'] == 'encerrado' for f in tiebreaks) and \
            _league_tiebreak_resolved(tournament, players, fixtures)
    if fmt == 'groups':
        group_fixtures = [f for f in fixtures if f['stage'] == 'grupo']
        if not all(f['status'] == 'encerrado' for f in group_fixtures):
            return False
        qualifiers = _group_qualifiers(tournament, players, fixtures)
        if qualifiers is None:
            return False  # desempate de vaga do jogador pendente
        if player_slot not in qualifiers:
            return True
    # Mata-mata (formato próprio ou fase final dos grupos).
    for f in fixtures:
        if f['stage'] not in KNOCKOUT_STAGES or f['attempt_no'] != 1 \
                or _safe_int(f.get('leg_no'), 1) != 1:
            continue
        if player_slot not in (f['white_slot'], f['black_slot']):
            continue
        winner = _decided_winner(f, children, fixtures)
        if winner is None:
            return False
        if f['stage'] in ('final', 'terceiro'):
            return True
        if winner != player_slot and f['stage'] != 'semi':
            return True  # eliminado antes da semifinal
        # Venceu a fase (segue) ou perdeu a semi (disputa o 3º lugar).
    return False


def _league_standings(players, fixtures):
    slots = [p['slot'] for p in players]
    seeds = {p['slot']: p['seed'] for p in players}
    closed = [f for f in fixtures
              if f['stage'] == 'liga' and f['status'] == 'encerrado']
    return standings_order(slots, seeds, closed)


def _league_tiebreak_resolved(tournament, players, fixtures):
    order, stats = _league_standings(players, fixtures)
    tie = exact_tie_at_boundary(order, stats, 0)
    if not tie:
        return True
    tiebreaks = [f for f in fixtures if f['stage'] == 'desempate_liga']
    return bool(tiebreaks) and all(
        f['status'] == 'encerrado' and f['winner_slot'] is not None
        for f in tiebreaks)


def _group_standings(players, fixtures, group_no):
    members = [p for p in players if p['group_no'] == group_no]
    slots = [p['slot'] for p in members]
    seeds = {p['slot']: p['seed'] for p in members}
    closed = [f for f in fixtures
              if f['stage'] == 'grupo' and f['group_no'] == group_no
              and f['status'] == 'encerrado']
    return standings_order(slots, seeds, closed)


def _group_qualifiers(tournament, players, fixtures):
    """Classificados por grupo (lista de slots) ou None se falta
    desempate de vaga ainda não jogado/encerrado."""
    size = tournament['size']
    qualifiers = []
    for group_no in range(1, size // 4 + 1):
        order, stats = _group_standings(players, fixtures, group_no)
        tie = exact_tie_at_boundary(order, stats, 1)
        if tie:
            tiebreaks = [f for f in fixtures
                         if f['stage'] == 'desempate_grupo'
                         and f['group_no'] == group_no]
            decided = [f for f in tiebreaks
                       if f['status'] == 'encerrado'
                       and f['winner_slot'] is not None]
            if not decided:
                return None
            winner = decided[0]['winner_slot']
            loser = tie[0] if tie[1] == winner else tie[1]
            # Vencedor fica com a vaga (2º); perdedor cai para 3º.
            order = [s for s in order if s not in (winner, loser)]
            order = order[:1] + [winner, loser] + order[1:]
        qualifiers.extend(order[:2])
    return qualifiers


def _create_tiebreak_if_needed(conn, tournament, players, fixtures):
    """Desempate do mata-mata.

    Jogo único: empate tem desempate de cores invertidas e depois
    Armagedom (máximo de 3 partidas). Ida/volta: empate numa perna
    não desempata nada; empate no AGREGADO vai direto ao Armagedom
    (melhor seed de pretas, empate classifica as pretas, salvo a
    3ª seguida do jogador).
    """
    by_slot = {p['slot']: p for p in players}
    children = _fixture_children(fixtures)
    changed = False
    if _legs_of(tournament) == 2:
        seen = set()
        for f in fixtures:
            if f['stage'] not in KNOCKOUT_STAGES or \
                    _safe_int(f.get('leg_no'), 1) != 1:
                continue
            key = (f['stage'], f['round_no'], f['group_no'],
                   f['bracket_index'])
            if key in seen:
                continue
            seen.add(key)
            aggregate = tie_aggregate(f, fixtures)
            if aggregate is None:
                continue
            legs = [x for x in _tie_fixtures(f, fixtures)
                    if _safe_int(x.get('leg_no'), 1) in (1, 2)]
            if not all(x['status'] == 'encerrado' for x in legs):
                continue
            points_a, points_b, (slot_a, slot_b) = aggregate
            if points_a != points_b:
                continue
            if any(_safe_int(x.get('leg_no'), 1) == 3
                   for x in _tie_fixtures(f, fixtures)):
                continue
            better = min((slot_a, slot_b),
                         key=lambda slot: by_slot[slot]['seed'])
            worse = slot_b if better == slot_a else slot_a
            white, black = _avoid_player_third(
                fixtures, by_slot, worse, better)
            _insert_fixture(
                conn, tournament, by_slot, stage=f['stage'],
                round_no=f['round_no'], group_no=f['group_no'],
                bracket_index=f['bracket_index'],
                white_slot=white, black_slot=black,
                attempt_no=1, parent_fixture_id=legs[-1]['id'],
                armagedom=1, leg_no=3)
            changed = True
        return changed
    for f in fixtures:
        if f['stage'] not in KNOCKOUT_STAGES:
            continue
        if f['status'] != 'encerrado' or f['result'] != 'draw':
            continue
        if f['winner_slot'] is not None or f['id'] in children:
            continue
        if f['attempt_no'] >= 3:
            continue
        attempt = f['attempt_no'] + 1
        _insert_fixture(
            conn, tournament, by_slot, stage=f['stage'],
            round_no=f['round_no'], group_no=f['group_no'],
            bracket_index=f['bracket_index'],
            white_slot=f['black_slot'], black_slot=f['white_slot'],
            attempt_no=attempt, parent_fixture_id=f['id'],
            armagedom=1 if attempt == 3 else 0)
        changed = True
    return changed


def _knockout_bracket_size(tournament):
    return tournament['size'] if tournament['format'] == 'knockout' \
        else tournament['size'] // 2


def _knockout_start_round(tournament, fixtures):
    if tournament['format'] == 'knockout':
        return 1
    base = 3 * _legs_of(tournament)  # rodadas da fase de grupos
    has_group_tiebreak = any(f['stage'] == 'desempate_grupo'
                             for f in fixtures)
    return base + 2 if has_group_tiebreak else base + 1


def _create_next_knockout_fixtures(conn, tournament, players, fixtures):
    """Cria a próxima rodada do mata-mata e a disputa de 3º lugar
    quando os confrontos alimentadores estão encerrados (revelados)
    e decididos — criar antes vazaria vencedor oculto."""
    by_slot = {p['slot']: p for p in players}
    children = _fixture_children(fixtures)
    bracket_size = _knockout_bracket_size(tournament)
    total_rounds = int(math.log2(bracket_size))
    start_round = _knockout_start_round(tournament, fixtures)
    changed = False
    for phase_round in range(2, total_rounds + 1):
        round_no = start_round + phase_round - 1
        previous = sorted(
            (f for f in fixtures
             if f['stage'] in KNOCKOUT_STAGES and f['stage'] != 'terceiro'
             and f['round_no'] == round_no - 1 and f['attempt_no'] == 1
             and _safe_int(f.get('leg_no'), 1) == 1),
            key=lambda f: f['bracket_index'])
        expected_previous = bracket_size // (2 ** (phase_round - 1))
        if len(previous) != expected_previous:
            continue
        if not all(f['status'] == 'encerrado'
                   and _chain_closed(f, children, fixtures)
                   for f in previous):
            continue
        existing = [f for f in fixtures
                    if f['round_no'] == round_no and f['attempt_no'] == 1
                    and f['stage'] != 'terceiro']
        if existing:
            continue
        for index in range(expected_previous // 2):
            slot_a = _decided_winner(previous[2 * index], children,
                                     fixtures)
            slot_b = _decided_winner(previous[2 * index + 1], children,
                                     fixtures)
            _insert_tie(
                conn, tournament, by_slot,
                stage=knockout_stage(bracket_size, phase_round),
                round_no=round_no, slot_a=slot_a, slot_b=slot_b,
                bracket_index=index, phase_round=phase_round,
                fixtures=fixtures)
            changed = True
    # Disputa de 3º lugar: perdedores das semifinais.
    semi_round = start_round + total_rounds - 2
    final_round = start_round + total_rounds - 1
    semis = sorted(
        (f for f in fixtures if f['stage'] == 'semi'
         and f['round_no'] == semi_round and f['attempt_no'] == 1
         and _safe_int(f.get('leg_no'), 1) == 1),
        key=lambda f: f['bracket_index'])
    if len(semis) == 2 and all(
            f['status'] == 'encerrado'
            and _chain_closed(f, children, fixtures)
            for f in semis):
        if not any(f['stage'] == 'terceiro' for f in fixtures):
            losers = []
            for f in semis:
                winner = _decided_winner(f, children, fixtures)
                # Perdedor do confronto: o outro slot do par (na
                # ida/volta as cores trocam, o par é o mesmo).
                pair = (f['white_slot'], f['black_slot'])
                losers.append(pair[1] if winner == pair[0] else pair[0])
            _insert_tie(
                conn, tournament, by_slot, stage='terceiro',
                round_no=final_round, slot_a=losers[0], slot_b=losers[1],
                bracket_index=1, phase_round=total_rounds,
                fixtures=fixtures)
            changed = True
    return changed


def _create_groups_knockout(conn, tournament, players, fixtures):
    """Cruzamento dos grupos depois da fase de grupos encerrada."""
    if any(f['stage'] in KNOCKOUT_STAGES for f in fixtures):
        return False
    group_fixtures = [f for f in fixtures if f['stage'] == 'grupo']
    if not group_fixtures or not all(
            f['status'] == 'encerrado' for f in group_fixtures):
        return False
    qualifiers = _group_qualifiers(tournament, players, fixtures)
    if qualifiers is None:
        return False
    by_slot = {p['slot']: p for p in players}
    size = tournament['size']
    start_round = _knockout_start_round(tournament, fixtures)
    # qualifiers vem em ordem: 1A,2A,1B,2B,... (2 por grupo)
    def q(group_index, position):
        return qualifiers[group_index * 2 + position]
    if size == 8:
        pairings = [(q(0, 0), q(1, 1)), (q(1, 0), q(0, 1))]
        stage = 'semi'
    else:
        # Quartas 1A x 2B, 1B x 2A, 1C x 2D, 1D x 2C; ordem de chave
        # [Q1,Q3,Q2,Q4] p/ semis cruzadas (mesmo grupo só na final).
        pairings = [(q(0, 0), q(1, 1)), (q(2, 0), q(3, 1)),
                    (q(1, 0), q(0, 1)), (q(3, 0), q(2, 1))]
        stage = 'quartas'
    for index, (slot_a, slot_b) in enumerate(pairings):
        _insert_tie(
            conn, tournament, by_slot, stage=stage, round_no=start_round,
            slot_a=slot_a, slot_b=slot_b, bracket_index=index,
            phase_round=1, fixtures=fixtures)
    return True


def _create_group_tiebreaks(conn, tournament, players, fixtures):
    """Armagedom pela última vaga do grupo em empate exato de dois."""
    group_fixtures = [f for f in fixtures if f['stage'] == 'grupo']
    if not group_fixtures or not all(
            f['status'] == 'encerrado' for f in group_fixtures):
        return False
    by_slot = {p['slot']: p for p in players}
    changed = False
    for group_no in range(1, tournament['size'] // 4 + 1):
        if any(f['stage'] == 'desempate_grupo' and f['group_no'] == group_no
               for f in fixtures):
            continue
        order, stats = _group_standings(players, fixtures, group_no)
        tie = exact_tie_at_boundary(order, stats, 1)
        if not tie:
            continue
        # Melhor seed de pretas: empate classifica ele (salvo a
        # 3ª seguida do jogador, ver _avoid_player_third).
        better = min(tie, key=lambda s: by_slot[s]['seed'])
        worse = tie[0] if tie[1] == better else tie[1]
        white, black = _avoid_player_third(fixtures, by_slot,
                                           worse, better)
        _insert_fixture(
            conn, tournament, by_slot, stage='desempate_grupo',
            round_no=3 * _legs_of(tournament) + 1, group_no=group_no,
            bracket_index=group_no - 1,
            white_slot=white, black_slot=black, armagedom=1)
        changed = True
    return changed


def _create_league_tiebreak(conn, tournament, players, fixtures):
    """Armagedom pelo título da liga em empate exato de dois."""
    league = [f for f in fixtures if f['stage'] == 'liga']
    if not league or not all(f['status'] == 'encerrado' for f in league):
        return False
    if any(f['stage'] == 'desempate_liga' for f in fixtures):
        return False
    order, stats = _league_standings(players, fixtures)
    tie = exact_tie_at_boundary(order, stats, 0)
    if not tie:
        return False
    by_slot = {p['slot']: p for p in players}
    better = min(tie, key=lambda s: by_slot[s]['seed'])
    worse = tie[0] if tie[1] == better else tie[1]
    white, black = _avoid_player_third(fixtures, by_slot, worse, better)
    _insert_fixture(
        conn, tournament, by_slot, stage='desempate_liga',
        round_no=(tournament['size'] - 1) * _legs_of(tournament) + 1,
        white_slot=white, black_slot=black, armagedom=1)
    return True


def _final_placements(tournament, players, fixtures):
    """(campeão, {slot: colocação}, {slot: fase_eliminação}) ou None
    se o torneio ainda não pode encerrar."""
    children = _fixture_children(fixtures)
    fmt = tournament['format']
    if fmt == 'league':
        league = [f for f in fixtures if f['stage'] == 'liga']
        if not league or not all(f['status'] == 'encerrado' for f in league):
            return None
        if not _league_tiebreak_resolved(tournament, players, fixtures):
            return None
        order, _stats = _league_standings(players, fixtures)
        tiebreaks = [f for f in fixtures if f['stage'] == 'desempate_liga'
                     and f['status'] == 'encerrado']
        if tiebreaks:
            winner = tiebreaks[0]['winner_slot']
            loser = (tiebreaks[0]['white_slot']
                     if winner == tiebreaks[0]['black_slot']
                     else tiebreaks[0]['black_slot'])
            order = [winner, loser] + [s for s in order
                                       if s not in (winner, loser)]
        placements = {slot: index + 1 for index, slot in enumerate(order)}
        return order[0], placements, {}
    # Mata-mata / grupos: final + 3º lugar decididos e tudo revelado.
    finals = [f for f in fixtures if f['stage'] == 'final'
              and f['attempt_no'] == 1
              and _safe_int(f.get('leg_no'), 1) == 1]
    thirds = [f for f in fixtures if f['stage'] == 'terceiro'
              and f['attempt_no'] == 1
              and _safe_int(f.get('leg_no'), 1) == 1]
    if len(finals) != 1 or len(thirds) != 1:
        return None
    if not all(f['status'] == 'encerrado' for f in fixtures):
        return None
    champion = _decided_winner(finals[0], children, fixtures)
    third_winner = _decided_winner(thirds[0], children, fixtures)
    if champion is None or third_winner is None:
        return None
    placements = {champion: 1, third_winner: 3}
    placements[finals[0]['black_slot'] if champion == finals[0]['white_slot']
               else finals[0]['white_slot']] = 2
    placements[thirds[0]['black_slot']
               if third_winner == thirds[0]['white_slot']
               else thirds[0]['white_slot']] = 4
    eliminated = {}
    for f in fixtures:
        if f['stage'] in KNOCKOUT_STAGES and f['attempt_no'] == 1 \
                and _safe_int(f.get('leg_no'), 1) == 1:
            winner = _decided_winner(f, children, fixtures)
            if winner is not None:
                loser = (f['black_slot'] if winner == f['white_slot']
                         else f['white_slot'])
                if loser not in placements:
                    eliminated[loser] = f['stage']
    if fmt == 'groups':
        qualifiers = _group_qualifiers(tournament, players, fixtures) or []
        for p in players:
            if p['slot'] not in qualifiers and p['slot'] not in placements:
                eliminated[p['slot']] = 'grupo'
    return champion, placements, eliminated


def _pay_prize(conn, tournament, placement):
    """Paga o prêmio de colocação uma única vez, com teto do dia.

    Devolve (devido, pago, nota). Livro próprio com PK no torneio:
    chamada dupla não paga de novo; teto estourado grava pago menor
    (ou zero) e o excedente não acumula para amanhã.
    """
    amounts = prize_amounts(tournament['format'], tournament['size'],
                            float(tournament['prize_factor'] or 1.0))
    due = amounts.get(placement, 0) if placement else 0
    if due <= 0:
        return 0, 0, 'sem_premio'
    existing = conn.execute(
        "SELECT amount_due, amount_paid FROM bot_tournament_prizes "
        "WHERE tournament_id = ?", (tournament['id'],)).fetchone()
    if existing:
        paid = _safe_int(existing['amount_paid'], 0)
        return _safe_int(existing['amount_due'], due), paid, \
            'teto_dia' if paid < due else ''
    day = server_today()
    used = prize_paid_today(conn, tournament['owner'], day)
    paid = max(0, min(due, DAILY_PRIZE_CAP - used))
    inserted = conn.execute(
        "INSERT OR IGNORE INTO bot_tournament_prizes (tournament_id, "
        "username, day, amount_due, amount_paid) VALUES (?, ?, ?, ?, ?)",
        (tournament['id'], tournament['owner'], day.isoformat(), due, paid))
    if inserted.rowcount < 1:
        existing = conn.execute(
            "SELECT amount_due, amount_paid FROM bot_tournament_prizes "
            "WHERE tournament_id = ?", (tournament['id'],)).fetchone()
        if existing:
            paid = _safe_int(existing['amount_paid'], 0)
            return _safe_int(existing['amount_due'], due), paid, \
                'teto_dia' if paid < due else ''
        return due, 0, 'teto_dia'
    if paid > 0:
        credited = conn.execute(
            "UPDATE users SET coins = CASE WHEN "
            "COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? "
            "THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? "
            "END WHERE CAST(username AS TEXT) = ?",
            (paid, paid, tournament['owner']))
        if credited.rowcount < 1:
            conn.execute(
                "DELETE FROM bot_tournament_prizes WHERE tournament_id = ?",
                (tournament['id'],))
            return due, 0, 'sem_conta'
    return due, paid, 'teto_dia' if paid < due else ''


def _finish_tournament(conn, tournament, players, fixtures):
    final = _final_placements(tournament, players, fixtures)
    if final is None:
        return False
    champion, placements, eliminated = final
    player_slot = _player_slot(players)
    placement = placements.get(player_slot)
    label = ''
    if placement is None:
        label = eliminated.get(player_slot, '')
    # Transição guardada: quem gravar primeiro encerra e paga; o
    # outro caminho (abandonar x terminar) recebe o estado final.
    claimed = conn.execute(
        "UPDATE bot_tournaments SET status = 'encerrado', "
        "champion_slot = ?, player_placement = ?, placement_label = ?, "
        "finished_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND CAST(status AS TEXT) IN "
        "('ativo', 'partida_em_andamento')",
        (champion, placement, label, tournament['id']))
    if claimed.rowcount < 1:
        return False
    for slot, place in placements.items():
        conn.execute(
            "UPDATE bot_tournament_players SET placement = ? "
            "WHERE tournament_id = ? AND slot = ?",
            (place, tournament['id'], slot))
    for slot, stage in eliminated.items():
        conn.execute(
            "UPDATE bot_tournament_players SET eliminated_stage = ? "
            "WHERE tournament_id = ? AND slot = ?",
            (stage, tournament['id'], slot))
    due, paid, note = _pay_prize(conn, tournament, placement)
    conn.execute(
        "UPDATE bot_tournaments SET prize_due = ?, prize_paid = ?, "
        "prize_note = ? WHERE id = ?", (due, paid, note, tournament['id']))
    return True


def progress_tournament(conn, tournament_id):
    """Revela rodadas, cria próximos confrontos e encerra se for a hora.

    Idempotente e seguro para chamar a qualquer abertura da central:
    confronto existente não duplica (fixture_key única), resultado
    oculto não sorteia de novo e prêmio não paga duas vezes.
    """
    for _iteration in range(80):
        tournament = load_tournament(conn, tournament_id)
        if not tournament or tournament['status'] not in ACTIVE_STATUSES:
            return tournament
        players = load_players(conn, tournament_id)
        fixtures = load_fixtures(conn, tournament_id)
        player_done = _player_is_done(tournament, players, fixtures)
        changed = False
        changed |= _reveal_due_fixtures(
            conn, tournament, players, fixtures, reveal_all=player_done)
        fixtures = load_fixtures(conn, tournament_id)
        changed |= _create_tiebreak_if_needed(
            conn, tournament, players, fixtures)
        fixtures = load_fixtures(conn, tournament_id)
        if tournament['format'] == 'groups':
            changed |= _create_group_tiebreaks(
                conn, tournament, players, fixtures)
            fixtures = load_fixtures(conn, tournament_id)
            # Desempate bot x bot de vaga revela na hora (fase de
            # grupos já revelada); o do jogador espera a partida dele.
            changed |= _reveal_due_fixtures(
                conn, tournament, players, fixtures,
                reveal_all=player_done)
            fixtures = load_fixtures(conn, tournament_id)
            changed |= _create_groups_knockout(
                conn, tournament, players, fixtures)
            fixtures = load_fixtures(conn, tournament_id)
        if tournament['format'] == 'league':
            changed |= _create_league_tiebreak(
                conn, tournament, players, fixtures)
            fixtures = load_fixtures(conn, tournament_id)
            changed |= _reveal_due_fixtures(
                conn, tournament, players, fixtures,
                reveal_all=player_done)
            fixtures = load_fixtures(conn, tournament_id)
        if tournament['format'] in ('knockout', 'groups'):
            changed |= _create_next_knockout_fixtures(
                conn, tournament, players, fixtures)
        if _finish_tournament(conn, tournament, players,
                              load_fixtures(conn, tournament_id)):
            return load_tournament(conn, tournament_id)
        if not changed:
            break
    _refresh_tournament_status(conn, tournament_id)
    return load_tournament(conn, tournament_id)


def _refresh_tournament_status(conn, tournament_id):
    tournament = load_tournament(conn, tournament_id)
    if not tournament or tournament['status'] not in ACTIVE_STATUSES:
        return
    players = load_players(conn, tournament_id)
    fixtures = load_fixtures(conn, tournament_id)
    player_slot = _player_slot(players)
    playing = any(
        f['status'] == 'jogando'
        and player_slot in (f['white_slot'], f['black_slot'])
        for f in fixtures)
    pending_rounds = [
        f['round_no'] for f in fixtures
        if player_slot in (f['white_slot'], f['black_slot'])
        and f['status'] in ('pendente', 'jogando')]
    current_round = min(pending_rounds) if pending_rounds else \
        max([f['round_no'] for f in fixtures], default=1)
    conn.execute(
        "UPDATE bot_tournaments SET status = ?, current_round = ?, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? AND "
        "CAST(status AS TEXT) IN ('ativo', 'partida_em_andamento')",
        ('partida_em_andamento' if playing else 'ativo', current_round,
         tournament_id))


def maybe_expire_tournament(conn, tournament, now=None):
    """30 dias sem jogar partida do torneio: encerra como expirado,
    sem prêmio, liberando a conta para criar outro."""
    if not tournament or tournament['status'] not in ACTIVE_STATUSES:
        return tournament
    now = time.time() if now is None else now
    last = tournament['last_activity_at']
    try:
        last = float(last)
    except (TypeError, ValueError):
        last = 0.0
    if last and now - last <= EXPIRY_SECONDS:
        return tournament
    claimed = conn.execute(
        "UPDATE bot_tournaments SET status = 'expirado', "
        "finished_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND CAST(status AS TEXT) IN "
        "('ativo', 'partida_em_andamento')", (tournament['id'],))
    if claimed.rowcount >= 1:
        return load_tournament(conn, tournament['id'])
    return tournament


def reconcile_tournament(conn, tournament_id):
    """Avança partidas vinculadas já encerradas e expira se for a hora.

    É a reconciliação preguiçosa ao abrir a central (mesmo padrão do
    retry de liquidação incompleta): crash entre 'partida terminou' e
    'torneio avançou' se cura aqui, sem duplicar nada.
    """
    fixtures = load_fixtures(conn, tournament_id)
    for f in fixtures:
        if f['status'] == 'jogando' and f['game_id']:
            advance_tournament_for_game(conn, f['game_id'])
        elif f['status'] == 'jogando' and not f['game_id']:
            # Claim de início sem partida (crash entre reivindicar e
            # criar): depois de 2 min volta a pendente p/ tentar de novo.
            claim_at = f['claim_at'] or 0
            try:
                claim_at = float(claim_at)
            except (TypeError, ValueError):
                claim_at = 0.0
            if claim_at and time.time() - claim_at > 120:
                conn.execute(
                    "UPDATE bot_tournament_fixtures SET status = 'pendente', "
                    "claim_at = 0, updated_at = CURRENT_TIMESTAMP "
                    "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
                    "AND game_id IS NULL", (f['id'],))
    tournament = progress_tournament(conn, tournament_id)
    return maybe_expire_tournament(conn, tournament)


# ---------------------------------------------------------------------------
# Avanço ao fim da partida do jogador
# ---------------------------------------------------------------------------

def advance_tournament_for_game(conn, game_id):
    """Fecha o confronto da partida encerrada e progride o torneio.

    Idempotente: chamada dupla (liquidação + central) não duplica
    rodada, classificação nem prêmio. Devolve resumo p/ pós-partida
    ou None se a partida não é de torneio.
    """
    info = tournament_for_game(conn, game_id)
    if not info:
        return None
    tournament_id = info['tournament_id']
    tournament = load_tournament(conn, tournament_id)
    if not tournament:
        return None
    fixture = _row_dict(conn.execute(
        "SELECT * FROM bot_tournament_fixtures WHERE id = ?",
        (info['fixture_id'],)).fetchone())
    if fixture['status'] == 'encerrado':
        return _advance_summary(conn, tournament)
    if tournament['status'] not in ACTIVE_STATUSES:
        return _advance_summary(conn, tournament)
    game = conn.execute(
        "SELECT status, winner, white_user, black_user FROM games "
        "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
    if not game:
        return _advance_summary(conn, tournament)
    status = _as_text(game['status'])
    if status in ('active', 'waiting'):
        return _advance_summary(conn, tournament)
    players = load_players(conn, tournament_id)
    player_slot = _player_slot(players)
    now = time.time()
    if status == 'aborted':
        aborts = _safe_int(fixture['aborts'], 0) + 1
        if aborts >= MAX_ABORTS_PER_FIXTURE:
            # 3º aborto: WO, derrota no confronto.
            player_is_white = fixture['white_slot'] == player_slot
            result = 'black' if player_is_white else 'white'
            winner_slot = fixture['black_slot'] if player_is_white \
                else fixture['white_slot']
            claimed = conn.execute(
                "UPDATE bot_tournament_fixtures SET status = 'encerrado', "
                "result = ?, white_points = ?, winner_slot = ?, "
                "walkover = 1, aborts = ?, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND CAST(status AS TEXT) = 'jogando' "
                "AND CAST(game_id AS TEXT) = ?",
                (result, 0.0 if player_is_white else 1.0, winner_slot,
                 aborts, fixture['id'], game_id))
        else:
            # Recria a mesma partida depois (mesmo bot/cor/ritmo).
            claimed = conn.execute(
                "UPDATE bot_tournament_fixtures SET status = 'pendente', "
                "game_id = NULL, claim_at = 0, aborts = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
                "AND CAST(status AS TEXT) = 'jogando' "
                "AND CAST(game_id AS TEXT) = ?",
                (aborts, fixture['id'], game_id))
        if claimed.rowcount >= 1:
            conn.execute(
                "UPDATE bot_tournaments SET last_activity_at = ? "
                "WHERE id = ?", (now, tournament_id))
            progress_tournament(conn, tournament_id)
        return _advance_summary(conn, load_tournament(conn, tournament_id))
    winner = _as_text(game['winner'])
    if status not in FINISHED_GAME_STATUSES or \
            winner not in ('white', 'black', 'draw'):
        return _advance_summary(conn, tournament)
    white_points = {'white': 1.0, 'draw': 0.5, 'black': 0.0}[winner]
    winner_slot = None
    if winner == 'white':
        winner_slot = fixture['white_slot']
    elif winner == 'black':
        winner_slot = fixture['black_slot']
    elif fixture['armagedom']:
        # Empate no tabuleiro liquida como empate; só a classificação
        # trata como vitória das pretas.
        winner_slot = fixture['black_slot']
    claimed = conn.execute(
        "UPDATE bot_tournament_fixtures SET status = 'encerrado', "
        "result = ?, white_points = ?, winner_slot = ?, "
        "updated_at = CURRENT_TIMESTAMP WHERE id = ? "
        "AND CAST(status AS TEXT) = 'jogando' "
        "AND CAST(game_id AS TEXT) = ?",
        (winner, white_points, winner_slot, fixture['id'], game_id))
    if claimed.rowcount >= 1:
        conn.execute(
            "UPDATE bot_tournaments SET last_activity_at = ? WHERE id = ?",
            (now, tournament_id))
        # Beta 352: missao do dia de torneio (so na transicao real).
        add_daily_progress(conn, tournament['owner'],
                           {'tournament_games': 1})
        progress_tournament(conn, tournament_id)
    return _advance_summary(conn, load_tournament(conn, tournament_id))


def _advance_summary(conn, tournament):
    if not tournament:
        return None
    summary = {
        'tournament_id': tournament['id'],
        'name': tournament['name'],
        'status': tournament['status'],
        'placement': tournament['player_placement'],
        'placement_label': tournament['placement_label'] or '',
        'prize_paid': _safe_int(tournament['prize_paid'], 0),
        'prize_due': _safe_int(tournament['prize_due'], 0),
        'prize_note': tournament['prize_note'] or '',
    }
    if tournament['status'] == 'encerrado' and \
            tournament['champion_slot'] is not None:
        champion = conn.execute(
            "SELECT name FROM bot_tournament_players "
            "WHERE tournament_id = ? AND slot = ?",
            (tournament['id'], tournament['champion_slot'])).fetchone()
        summary['champion_name'] = _as_text(champion['name']) if champion else ''
    return summary


# ---------------------------------------------------------------------------
# Abandono, limpeza de conta e payload público
# ---------------------------------------------------------------------------

def abandon_tournament(conn, tournament_id, owner):
    """Encerra como abandonado, sem prêmio e sem revelar ocultos.

    Quem gravar primeiro vence: se o torneio já encerrou (partida
    terminou ao mesmo tempo), devolve o estado final sem mudar.
    """
    claimed = conn.execute(
        "UPDATE bot_tournaments SET status = 'abandonado', "
        "finished_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
        "WHERE id = ? AND CAST(owner AS TEXT) = ? AND "
        "CAST(status AS TEXT) IN ('ativo', 'partida_em_andamento')",
        (tournament_id, owner))
    if claimed.rowcount < 1:
        return load_tournament(conn, tournament_id), False
    # Confronto em andamento fecha com o resultado gravado da partida
    # (a rota desiste dela antes); os ocultos continuam ocultos.
    fixtures = load_fixtures(conn, tournament_id)
    for f in fixtures:
        if f['status'] in ('pendente', 'jogando'):
            result = ''
            white_points = None
            winner_slot = None
            if f['game_id']:
                game = conn.execute(
                    "SELECT status, winner FROM games "
                    "WHERE CAST(id AS TEXT) = ?", (f['game_id'],)).fetchone()
                if game and _as_text(game['status']) in FINISHED_GAME_STATUSES:
                    result = _as_text(game['winner'])
                    if result in ('white', 'black', 'draw'):
                        white_points = {'white': 1.0, 'draw': 0.5,
                                        'black': 0.0}[result]
                        if result == 'white':
                            winner_slot = f['white_slot']
                        elif result == 'black':
                            winner_slot = f['black_slot']
                        elif f['armagedom']:
                            winner_slot = f['black_slot']
            conn.execute(
                "UPDATE bot_tournament_fixtures SET status = 'encerrado', "
                "result = ?, white_points = ?, winner_slot = ?, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (result, white_points, winner_slot, f['id']))
    return load_tournament(conn, tournament_id), True


def purge_user_tournaments(conn, username):
    """Reset/exclusão de conta: apaga torneios, histórico e troféus.

    O livro de prêmio do dia fica no reset (anti-farm, como as
    missões do dia) e sai só na exclusão (lista DELETE_ONLY do
    blueprint de usuário).
    """
    conn.execute(
        "DELETE FROM bot_tournament_fixtures WHERE tournament_id IN "
        "(SELECT id FROM bot_tournaments WHERE CAST(owner AS TEXT) = ?)",
        (username,))
    conn.execute(
        "DELETE FROM bot_tournament_players WHERE tournament_id IN "
        "(SELECT id FROM bot_tournaments WHERE CAST(owner AS TEXT) = ?)",
        (username,))
    conn.execute(
        "DELETE FROM bot_tournaments WHERE CAST(owner AS TEXT) = ?",
        (username,))


def _fixture_visible(fixture, player_slot, tournament_status):
    """Confronto pode ir no JSON sem vazar resultado oculto?

    Desempate bot x bot oculto nem aparece: a existência dele já
    contaria que a primeira partida empatou.
    """
    if fixture['status'] == 'encerrado':
        return True
    if player_slot in (fixture['white_slot'], fixture['black_slot']):
        return True
    if tournament_status not in ACTIVE_STATUSES:
        return False
    # Armagedom de agregado (leg 3) bot x bot oculto nem aparece:
    # a existência dele contaria que o agregado empatou.
    if _safe_int(fixture.get('leg_no'), 1) == 3:
        return False
    return fixture['attempt_no'] == 1 and \
        fixture['stage'] not in ('desempate_grupo', 'desempate_liga')


def tournament_payload(conn, tournament):
    """Estado público do torneio p/ a central (sem semente/oculto)."""
    tournament_id = tournament['id']
    players = load_players(conn, tournament_id)
    fixtures = load_fixtures(conn, tournament_id)
    player_slot = _player_slot(players)
    by_slot = {p['slot']: p for p in players}
    amounts = prize_amounts(tournament['format'], tournament['size'],
                            float(tournament['prize_factor'] or 1.0))
    last_activity = tournament['last_activity_at']
    try:
        last_activity = float(last_activity)
    except (TypeError, ValueError):
        last_activity = 0.0
    expires_at = last_activity + EXPIRY_SECONDS if last_activity else None

    def player_payload(p):
        return {
            'slot': p['slot'], 'kind': p['kind'],
            'identity': p['identity'], 'name': p['name'],
            'rating': p['rating'], 'country': p['country'] or '',
            'seal': p['seal'] or '', 'seed': p['seed'],
            'group': p['group_no'], 'placement': p['placement'],
            'eliminated_stage': p['eliminated_stage'] or '',
            'is_player': p['slot'] == player_slot,
            'amistoso': p['identity'] in ('official:12', 'official:13'),
        }

    def fixture_payload(f):
        closed = f['status'] == 'encerrado'
        is_player = player_slot in (f['white_slot'], f['black_slot'])
        return {
            'id': f['id'], 'stage': f['stage'], 'round': f['round_no'],
            'group': f['group_no'], 'bracket_index': f['bracket_index'],
            'white_slot': f['white_slot'], 'black_slot': f['black_slot'],
            'status': f['status'],
            'result': f['result'] if closed else '',
            'white_points': f['white_points'] if closed else None,
            'winner_slot': f['winner_slot'] if closed else None,
            'simulated': bool(f['simulated']),
            'walkover': bool(f['walkover']) if closed else False,
            'attempt': f['attempt_no'],
            'leg': _safe_int(f.get('leg_no'), 1),
            'armagedom': bool(f['armagedom']),
            'is_player': is_player,
            'game_id': f['game_id'] if is_player else None,
            'aborts': _safe_int(f['aborts'], 0) if is_player else 0,
        }

    visible = [fixture_payload(f) for f in fixtures
               if _fixture_visible(f, player_slot, tournament['status'])]
    next_match = None
    for f in fixtures:
        if player_slot in (f['white_slot'], f['black_slot']) and \
                f['status'] in ('pendente', 'jogando'):
            opponent_slot = f['black_slot'] \
                if f['white_slot'] == player_slot else f['white_slot']
            opponent = by_slot.get(opponent_slot, {})
            next_match = {
                'fixture_id': f['id'], 'stage': f['stage'],
                'round': f['round_no'], 'group': f['group_no'],
                'attempt': f['attempt_no'],
                'leg': _safe_int(f.get('leg_no'), 1),
                'armagedom': bool(f['armagedom']),
                'status': f['status'], 'game_id': f['game_id'],
                'player_color': 'white' if f['white_slot'] == player_slot
                else 'black',
                'opponent_slot': opponent_slot,
                'opponent_name': opponent.get('name', ''),
                'opponent_rating': opponent.get('rating'),
                'opponent_country': opponent.get('country') or '',
                'opponent_seal': opponent.get('seal') or '',
                'opponent_seed': opponent.get('seed'),
                'aborts': _safe_int(f['aborts'], 0),
            }
            break
    standings = []
    if tournament['format'] == 'league':
        order, stats = _league_standings(players, fixtures)
        standings = [{'group': 0, 'order': order,
                      'stats': {str(slot): _stats_payload(stats[slot])
                                for slot in order}}]
    elif tournament['format'] == 'groups':
        for group_no in range(1, tournament['size'] // 4 + 1):
            order, stats = _group_standings(players, fixtures, group_no)
            standings.append({
                'group': group_no, 'order': order,
                'stats': {str(slot): _stats_payload(stats[slot])
                          for slot in order}})
    champion_name = ''
    if tournament['status'] == 'encerrado' and \
            tournament['champion_slot'] is not None:
        champion = by_slot.get(tournament['champion_slot'])
        champion_name = champion['name'] if champion else ''
    used_today = prize_paid_today(conn, tournament['owner'])
    return {
        'id': tournament_id, 'name': tournament['name'],
        'format': tournament['format'], 'size': tournament['size'],
        'legs': _legs_of(tournament),
        'time_control': tournament['time_control'],
        'category': tournament['category'],
        'status': tournament['status'],
        'current_round': tournament['current_round'],
        'player_rating': tournament['player_rating'],
        'field_average': tournament['field_average'],
        'prize_factor': round(float(tournament['prize_factor'] or 1.0), 3),
        'prizes': {str(place): amount for place, amount in amounts.items()},
        'prize_due': _safe_int(tournament['prize_due'], 0),
        'prize_paid': _safe_int(tournament['prize_paid'], 0),
        'prize_note': tournament['prize_note'] or '',
        'prize_today_used': used_today,
        'prize_daily_cap': DAILY_PRIZE_CAP,
        'placement': tournament['player_placement'],
        'placement_label': tournament['placement_label'] or '',
        'champion_name': champion_name,
        'created_at': tournament['created_at'],
        'finished_at': tournament['finished_at'],
        'expires_at': expires_at,
        'players': [player_payload(p) for p in players],
        'fixtures': visible,
        'standings': standings,
        'next_match': next_match,
    }


def _stats_payload(stats):
    # draws/losses/sonneborn: nomes que a tela sempre leu (antes
    # vinham undefined e a tabela mostrava 0 em E/D/SB).
    return {
        'points': stats['points'], 'wins': stats['wins'],
        'draws': stats.get('draws', 0), 'losses': stats.get('losses', 0),
        'black_wins': stats['black_wins'], 'sb': round(stats['sb'], 2),
        'sonneborn': round(stats['sb'], 2),
        'played': stats['played'],
    }
