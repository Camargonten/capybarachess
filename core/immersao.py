"""Imersão (Beta 350): lógica pura das 19 funções da central.

Sem banco e sem Flask aqui: catálogos curados (finais, linhas de
repertório, vantagem de peça, metas), validações (FEN, PGN, solução
de problema) e contas (sequência de dias, placar de série, abertura
pelo livro). As rotas vivem em blueprints/immersao.py e só orquestram.

Regra de ouro herdada do desenho: nenhuma função daqui cria moeda,
rating, missão ou selo. Partida de treino nasce `restored=1` (a
blindagem que já existe em blueprints/game.py) e série contra bot
liquida igual à mesma partida fora da série.
"""
import io
import re
from datetime import date, timedelta

import chess
import chess.pgn

from core.opening_book import book_info

# ---------------------------------------------------------------- DDL
# Criadas por blueprints/immersao.ensure_immersao_tables() (chamada na
# montagem do app e, por segurança, na primeira rota). Tipos simples
# para SQLite e PostgreSQL lerem igual; id é texto (sem AUTOINCREMENT).
IMMERSAO_DDL = (
    """CREATE TABLE IF NOT EXISTS immersao_diario (
        username TEXT NOT NULL, day TEXT NOT NULL,
        puzzle_id TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 1,
        solved_at TEXT NOT NULL,
        PRIMARY KEY (username, day))""",
    """CREATE TABLE IF NOT EXISTS immersao_recordes (
        username TEXT NOT NULL, chave TEXT NOT NULL,
        valor INTEGER NOT NULL DEFAULT 0, atualizado_em TEXT NOT NULL,
        PRIMARY KEY (username, chave))""",
    """CREATE TABLE IF NOT EXISTS immersao_meta (
        username TEXT NOT NULL, semana TEXT NOT NULL,
        goal_key TEXT NOT NULL, baseline TEXT NOT NULL DEFAULT '{}',
        chosen_at TEXT NOT NULL,
        PRIMARY KEY (username, semana))""",
    """CREATE TABLE IF NOT EXISTS immersao_serie (
        id TEXT PRIMARY KEY, criador TEXT NOT NULL,
        oponente_tipo TEXT NOT NULL, oponente TEXT NOT NULL,
        bot_rating INTEGER NOT NULL DEFAULT 0,
        alvo INTEGER NOT NULL DEFAULT 2,
        time_control TEXT NOT NULL DEFAULT '180,2',
        status TEXT NOT NULL DEFAULT 'active', vencedor TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        expires_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS immersao_serie_partidas (
        serie_id TEXT NOT NULL, game_id TEXT NOT NULL,
        criador TEXT NOT NULL, ordem INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (serie_id, game_id))""",
    "CREATE UNIQUE INDEX IF NOT EXISTS immersao_serie_partida_unica "
    "ON immersao_serie_partidas (game_id)",
    """CREATE TABLE IF NOT EXISTS immersao_sessoes (
        id TEXT PRIMARY KEY, username TEXT NOT NULL, kind TEXT NOT NULL,
        fen TEXT NOT NULL, history TEXT NOT NULL DEFAULT '[]',
        meta TEXT NOT NULL DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'active', result TEXT,
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        expires_at TEXT NOT NULL)""",
    # Uma correspondência ativa por conta, garantida no banco
    # (duas abas criando ao mesmo tempo não duplicam).
    "CREATE UNIQUE INDEX IF NOT EXISTS immersao_correspondencia_unica "
    "ON immersao_sessoes (username) "
    "WHERE status = 'active' AND kind = 'correspondencia'",
    """CREATE TABLE IF NOT EXISTS immersao_relatorios (
        username TEXT NOT NULL, semana TEXT NOT NULL,
        payload TEXT NOT NULL, created_at TEXT NOT NULL,
        PRIMARY KEY (username, semana))""",
    """CREATE TABLE IF NOT EXISTS immersao_treinos (
        game_id TEXT PRIMARY KEY, username TEXT NOT NULL,
        kind TEXT NOT NULL, meta TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL)""",
)

# ------------------------------------------------------------- catálogos
# Finais essenciais: objetivo conferido pelo resultado real da
# partida contra o bot de força declarada. `objetivo`: 'vencer' ou
# 'segurar' (empate ou vitória cumpre). Cor do jogador é a do FEN
# quando `cor` não diz outra coisa.
FINAIS = (
    {'id': 'mate_torre', 'nome': 'Mate de torre e rei', 'cor': 'white',
     'fen': '8/8/8/8/8/2k5/8/2K1R3 w - - 0 1', 'objetivo': 'vencer',
     'bot_rating': 900,
     'dica': 'Corte o rei adversário na borda e mate com a torre.'},
    {'id': 'mate_dama', 'nome': 'Mate de dama e rei', 'cor': 'white',
     'fen': '8/8/8/8/8/2k5/8/2KQ4 w - - 0 1', 'objetivo': 'vencer',
     'bot_rating': 900,
     'dica': 'Dama a um salto de cavalo do rei adversário, sem afogar.'},
    {'id': 'rei_peao', 'nome': 'Rei e peão contra rei', 'cor': 'white',
     'fen': '8/8/3k4/8/3PK3/8/8/8 w - - 0 1', 'objetivo': 'vencer',
     'bot_rating': 1100,
     'dica': 'Rei na frente do peão: quem manda é a oposição.'},
    {'id': 'segurar_rei_peao', 'nome': 'Segure o empate: rei contra peão',
     'cor': 'black', 'fen': '8/8/3k4/8/3PK3/8/8/8 b - - 0 1',
     'objetivo': 'segurar', 'bot_rating': 1500,
     'dica': 'Fique na frente do peão e não deixe o rei dele passar.'},
    {'id': 'torre_contra_peao', 'nome': 'Torre contra peão na sétima',
     'cor': 'black', 'fen': '8/4P3/8/8/8/2k5/4r3/2K5 b - - 0 1',
     'objetivo': 'segurar', 'bot_rating': 1300,
     'dica': 'Xeques por trás e pela lateral seguram o peão.'},
    {'id': 'dama_contra_peao', 'nome': 'Dama contra peão na sétima',
     'cor': 'black', 'fen': '8/3P4/8/8/8/4k3/6q1/2K5 b - - 0 1',
     'objetivo': 'segurar', 'bot_rating': 1100,
     'dica': 'Xeque até aproximar o seu rei; o peão não pode promover.'},
    {'id': 'peao_passado', 'nome': 'Peão passado com rei perto',
     'cor': 'white', 'fen': '8/2k5/8/2K1P3/8/8/8/8 w - - 0 1',
     'objetivo': 'vencer', 'bot_rating': 1200,
     'dica': 'Afaste o rei dele com o seu rei e só depois avance.'},
)
FINAIS_POR_ID = {f['id']: f for f in FINAIS}

# Linhas de repertório (os 10 gambitos dos Estudos): o bot segue a
# linha enquanto o jogador seguir; desviou, o bot joga normal e o
# relatório aponta o lance do desvio. `cor` é a cor do jogador.
REPERTORIO = (
    {'id': 'kings', 'nome': 'Gambito do Rei', 'cor': 'white',
     'linha': 'e2e4 e7e5 f2f4 e5f4 g1f3 g7g5 h2h4 g5g4 f3e5'.split(),
     'plano': 'Entregue o peão de f4, abra a coluna f e mire f7.'},
    {'id': 'queens', 'nome': 'Gambito da Dama', 'cor': 'white',
     'linha': 'd2d4 d7d5 c2c4 d5c4 g1f3 g8f6 e2e3 e7e6 f1c4'.split(),
     'plano': 'Recupere c4 com o bispo e prepare e4 no centro.'},
    {'id': 'evans', 'nome': 'Gambito Evans', 'cor': 'white',
     'linha': 'e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4 c5b4 c2c3 b4a5 d2d4'.split(),
     'plano': 'c3, d4 e roque: centro forte e ataque rápido.'},
    {'id': 'danish', 'nome': 'Gambito Dinamarquês', 'cor': 'white',
     'linha': 'e2e4 e7e5 d2d4 e5d4 c2c3 d4c3 f1c4 c3b2 c1b2'.split(),
     'plano': 'Dois peões por dois bispos mirando o rei dele.'},
    {'id': 'scotch', 'nome': 'Gambito Escocês', 'cor': 'white',
     'linha': 'e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f1c4 f8c5 c2c3 g8f6'.split(),
     'plano': 'Desenvolvimento rápido e pressão em f7.'},
    {'id': 'budapest', 'nome': 'Gambito Budapeste', 'cor': 'black',
     'linha': 'd2d4 g8f6 c2c4 e7e5 d4e5 f6g4'.split(),
     'plano': 'O cavalo entra em g4 e disputa o peão de e5.'},
    {'id': 'benko', 'nome': 'Gambito Benko', 'cor': 'black',
     'linha': 'd2d4 g8f6 c2c4 c7c5 d4d5 b7b5 c4b5 a7a6 b5a6 c8a6'.split(),
     'plano': 'Peão pela pressão nas colunas a e b a partida inteira.'},
    {'id': 'latvian', 'nome': 'Gambito Letão', 'cor': 'black',
     'linha': 'e2e4 e7e5 g1f3 f7f5'.split(),
     'plano': 'f5 abre a posição na cara do cavalo de f3.'},
    {'id': 'englund', 'nome': 'Gambito Englund', 'cor': 'black',
     'linha': 'd2d4 e7e5 d4e5 b8c6 g1f3 d8e7'.split(),
     'plano': 'Recupere e5 com pressão e desenvolvimento rápido.'},
    {'id': 'smith-morra', 'nome': 'Gambito Smith-Morra', 'cor': 'white',
     'linha': 'e2e4 c7c5 d2d4 c5d4 c2c3 d4c3 b1c3'.split(),
     'plano': 'Peão por desenvolvimento e colunas c e d abertas.'},
)
REPERTORIO_POR_ID = {r['id']: r for r in REPERTORIO}

# Vantagem de peça: casa da peça que sai, por cor que dá a vantagem.
VANTAGEM_PECAS = {
    'dama': {'nome': 'sem dama', 'white': 'd1', 'black': 'd8'},
    'torre': {'nome': 'sem uma torre', 'white': 'a1', 'black': 'a8'},
    'cavalo': {'nome': 'sem um cavalo', 'white': 'b1', 'black': 'b8'},
}

# Metas semanais mensuráveis de verdade (contadas do banco).
METAS = (
    {'id': 'partidas10', 'nome': 'Jogar 10 partidas', 'alvo': 10,
     'evento': 'partidas'},
    {'id': 'vitorias5', 'nome': 'Vencer 5 partidas', 'alvo': 5,
     'evento': 'vitorias'},
    {'id': 'vitorias_pretas3', 'nome': 'Vencer 3 de pretas', 'alvo': 3,
     'evento': 'vitorias_pretas'},
    {'id': 'problemas50', 'nome': 'Resolver 50 problemas novos',
     'alvo': 50, 'evento': 'problemas'},
    {'id': 'analises3', 'nome': 'Analisar 3 partidas suas', 'alvo': 3,
     'evento': 'analises'},
)
METAS_POR_ID = {m['id']: m for m in METAS}

_EPOCH = date(1970, 1, 1)


# ---------------------------------------------------------------- datas
def daily_puzzle_index(day: date, total: int) -> int:
    """Mesma fórmula do cartão dos Estudos (7919 primo), com o dia do
    servidor: todo mundo vê o mesmo problema no mesmo dia."""
    if total <= 0:
        return -1
    day_number = (day - _EPOCH).days
    return (day_number * 7919) % total


def week_start(day: date) -> date:
    """Segunda-feira da semana de `day`."""
    return day - timedelta(days=day.weekday())


def streak(days, today: date) -> int:
    """Dias seguidos terminando hoje (ou ontem, se hoje ainda não
    foi feito — a sequência só quebra quando um dia inteiro passa)."""
    have = set(days)
    cursor = today if today in have else today - timedelta(days=1)
    count = 0
    while cursor in have:
        count += 1
        cursor -= timedelta(days=1)
    return count


def calendar_grid(counts: dict, today: date, weeks: int = 17):
    """Grade do mapa de calor: `weeks` colunas terminando na semana
    atual, cada coluna de segunda a domingo. `counts`: date -> n."""
    start = week_start(today) - timedelta(weeks=weeks - 1)
    grid = []
    for w in range(weeks):
        column = []
        for d in range(7):
            day = start + timedelta(weeks=w, days=d)
            column.append({'dia': day.isoformat(),
                           'n': int(counts.get(day, 0)),
                           'futuro': day > today})
        grid.append(column)
    return grid


# -------------------------------------------------------------- posições
def board_from_fen(fen) -> chess.Board:
    """FEN válido e jogável, ou ValueError com motivo em português."""
    if not isinstance(fen, str) or not fen.strip() or len(fen) > 200:
        raise ValueError('Posição inválida.')
    try:
        board = chess.Board(fen.strip())
    except (ValueError, AssertionError):
        raise ValueError('Posição inválida.') from None
    if not board.is_valid():
        raise ValueError('Posição inválida: confira reis, peões e a vez.')
    if board.is_game_over():
        raise ValueError('Essa posição já está encerrada.')
    return board


def handicap_fen(piece_key: str, giver_color: str) -> str:
    """Posição inicial com `giver_color` sem a peça escolhida."""
    info = VANTAGEM_PECAS.get(piece_key)
    if info is None or giver_color not in ('white', 'black'):
        raise ValueError('Vantagem inválida.')
    board = chess.Board()
    square = chess.parse_square(info[giver_color])
    board.remove_piece_at(square)
    # Torre de a1/a8 fora: o roque daquele lado sai junto.
    if piece_key == 'torre':
        board.set_castling_fen(
            board.castling_xfen().replace(
                'Q' if giver_color == 'white' else 'q', '') or '-')
    return board.fen()


def opening_info_for_moves(moves_uci):
    """Nome da abertura pelo livro de posições (transposição conta) e
    o meio-lance em que saiu do livro. Sem reconhecimento, nome None:
    nunca chuta."""
    board = chess.Board()
    named = None
    book_plies = 0
    left_book_ply = None
    for index, uci in enumerate(moves_uci or []):
        try:
            move = chess.Move.from_uci(str(uci).strip().lower())
        except (ValueError, AssertionError):
            break
        if not board.is_legal(move):
            break
        board.push(move)
        info = book_info(board)
        if info is None:
            if left_book_ply is None and book_plies > 0:
                left_book_ply = index + 1
            # Fora do livro pode voltar por transposição; segue olhando
            # só enquanto a abertura ainda pode ser nomeada (30 lances).
            if index >= 30:
                break
            continue
        book_plies = index + 1
        if info.get('name'):
            named = {'eco': info.get('eco'), 'nome': info['name'],
                     'ply': index + 1}
        if index >= 30:
            break
    return {'abertura': named, 'lances_no_livro': book_plies,
            'saiu_do_livro_no_lance': left_book_ply}


def validate_puzzle_solution(puzzle: dict, player_moves) -> bool:
    """Confere a sequência do jogador contra a solução do problema
    (o primeiro lance aceita as alternativas de `accepts`)."""
    if not isinstance(player_moves, list) or not player_moves:
        return False
    moves = [str(m).strip().lower() for m in player_moves]
    if any(not re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', m)
           for m in moves):
        return False
    solution = puzzle.get('moves') or []
    expected = solution[0::2]
    if len(moves) != len(expected):
        return False
    accepts = puzzle.get('accepts') or expected[:1]
    if moves[0] not in accepts:
        return False
    return moves[1:] == expected[1:]


# ------------------------------------------------------------------ PGN
PGN_MAX_CHARS = 100_000
PGN_MAX_PLIES = 600


def parse_pgn(text):
    """PGN colado -> lances validados um a um. Importado é treino:
    nunca vira rating, moeda, missão ou selo."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Cole o PGN da partida.')
    if len(text) > PGN_MAX_CHARS:
        raise ValueError('PGN grande demais.')
    try:
        game = chess.pgn.read_game(io.StringIO(text))
    except Exception:
        raise ValueError('Não consegui ler esse PGN.') from None
    if game is None or game.errors:
        raise ValueError('PGN inválido: confira os lances.')
    board = game.board()
    start_fen = board.fen()
    sans, ucis, fens = [], [], [start_fen]
    for move in game.mainline_moves():
        if len(ucis) >= PGN_MAX_PLIES:
            raise ValueError('Partida longa demais para importar.')
        if not board.is_legal(move):
            raise ValueError('PGN inválido: lance ilegal no caminho.')
        sans.append(board.san(move))
        ucis.append(move.uci())
        board.push(move)
        fens.append(board.fen())
    if not ucis:
        raise ValueError('PGN sem lances.')
    headers = {k: str(v)[:80] for k, v in game.headers.items()
               if k in ('White', 'Black', 'Event', 'Date', 'Result')}
    return {'headers': headers, 'sans': sans, 'ucis': ucis,
            'fens': fens, 'start_fen': start_fen,
            'result': headers.get('Result', '*')}


def _pgn_escape(value) -> str:
    return str(value or '').replace('\\', '\\\\').replace(
        '"', '\\"').replace('\n', ' ')[:80]


def build_pgn_export(games) -> str:
    """PGN das partidas do próprio jogador (histórico do mês)."""
    out = []
    for g in games:
        result = {'white': '1-0', 'black': '0-1',
                  'draw': '1/2-1/2'}.get(g.get('winner'), '*')
        out.append(f'[Event "Capybara Chess"]')
        out.append(f'[Date "{_pgn_escape(g.get("date"))}"]')
        out.append(f'[White "{_pgn_escape(g.get("white"))}"]')
        out.append(f'[Black "{_pgn_escape(g.get("black"))}"]')
        out.append(f'[Result "{result}"]')
        if g.get('start_fen') and g['start_fen'] != chess.STARTING_FEN:
            out.append('[SetUp "1"]')
            out.append(f'[FEN "{_pgn_escape(g["start_fen"])}"]')
        out.append('')
        sans = g.get('sans') or []
        parts = []
        for i in range(0, len(sans), 2):
            chunk = f'{i // 2 + 1}. {sans[i]}'
            if i + 1 < len(sans):
                chunk += f' {sans[i + 1]}'
            parts.append(chunk)
        out.append(' '.join(parts + [result]).strip())
        out.append('')
    return '\n'.join(out)


# ---------------------------------------------------------------- série
def series_state(results, player_a: str, player_b: str, target: int):
    """Placar da série a partir dos vencedores das partidas
    encerradas (None = empate/abortada, não conta ponto).
    Teto de partidas: alvo*2 + 3 (empates repetem, sem loop eterno)."""
    wins_a = sum(1 for r in results if r == player_a)
    wins_b = sum(1 for r in results if r == player_b)
    cap = target * 2 + 3
    champion = None
    if wins_a >= target:
        champion = player_a
    elif wins_b >= target:
        champion = player_b
    finished = champion is not None or len(results) >= cap
    if finished and champion is None and wins_a != wins_b:
        champion = player_a if wins_a > wins_b else player_b
    return {'vitorias_a': wins_a, 'vitorias_b': wins_b,
            'partidas': len(results), 'teto': cap,
            'campeao': champion, 'encerrada': finished}


def final_objective_met(objective: str, player_result: str) -> bool:
    if objective == 'vencer':
        return player_result == 'win'
    if objective == 'segurar':
        return player_result in ('win', 'draw')
    return False


def repertoire_status(line, history_uci, player_color: str):
    """Onde o jogador desviou da linha (meio-lance) e qual é o
    próximo lance do bot seguindo o livro, se ainda estiver nela."""
    player_turn = 'w' if player_color == 'white' else 'b'
    deviated_ply = None
    for index, uci in enumerate(history_uci or []):
        turn = 'w' if index % 2 == 0 else 'b'
        if turn != player_turn:
            continue
        if index >= len(line) or str(uci).lower() != line[index]:
            if index < len(line):
                deviated_ply = index + 1
            break
    next_bot_move = None
    played = len(history_uci or [])
    bot_turn = 'b' if player_turn == 'w' else 'w'
    next_turn = 'w' if played % 2 == 0 else 'b'
    if (deviated_ply is None and next_turn == bot_turn
            and played < len(line)):
        next_bot_move = line[played]
    return {'desviou_no_lance': deviated_ply,
            'proximo_lance_bot': next_bot_move,
            'linha_completa': played >= len(line)
            and deviated_ply is None}
