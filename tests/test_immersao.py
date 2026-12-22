"""Beta 350: central de imersão (19 funções).

Prova em banco descartável: lógica pura (finais, linhas, vantagem,
série, PGN, problema do dia), rotas da central com dado real semeado,
treino amistoso blindado (restored=1, sem moeda/missão/selo), série
contra bot e com amigo, sessões de repertório/correspondência e
importar/exportar. Motor substituído por lance legal determinístico.

DATABASE_PATH=/tmp/immersao.db python3 tests/test_immersao.py
"""
import json
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chess  # noqa: E402
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.immersao import (  # noqa: E402
    FINAIS, REPERTORIO, board_from_fen, calendar_grid, daily_puzzle_index,
    handicap_fen, opening_info_for_moves, parse_pgn, repertoire_status,
    series_state, streak, validate_puzzle_solution,
)
from core.security import limiter  # noqa: E402
import blueprints.immersao as immersao_module  # noqa: E402

app = _install_csrf_client(xadrez.app)
errors = []
PASSWORD = 'senha-forte-123'


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def client():
    limiter._requests.clear()
    return app.test_client()


def register(name):
    c = client()
    r = c.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


# Motor determinístico: primeiro lance legal (sem Stockfish no teste).
def fake_bot_move(board, rating, remaining_time=None, raise_on_busy=False,
                  min_think_seconds=None):
    return sorted(m.uci() for m in board.legal_moves)[0], 0


immersao_module.get_bot_move_fide = fake_bot_move

# ------------------------------------------------------------ lógica pura
for final in FINAIS:
    board = chess.Board(final['fen'])
    check(board.is_valid() and not board.is_game_over(),
          f"final válido: {final['id']}")
for line in REPERTORIO:
    board = chess.Board()
    legal = True
    for uci in line['linha']:
        move = chess.Move.from_uci(uci)
        if not board.is_legal(move):
            legal = False
            break
        board.push(move)
    check(legal, f"linha legal: {line['id']}")
check(chess.Board(handicap_fen('dama', 'black')).piece_at(
    chess.D8) is None, 'vantagem: pretas sem dama')
check('q' not in handicap_fen('torre', 'black').split(' ')[2],
      'vantagem: sem torre de a8 sai o roque daquele lado')
try:
    board_from_fen('8/8/8/8/8/8/8/8 w - - 0 1')
    check(False, 'FEN sem reis recusado')
except ValueError:
    check(True, 'FEN sem reis recusado')
info = opening_info_for_moves(
    'e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6'.split())
check(info['abertura'] and 'Najdorf' in info['abertura']['nome'],
      'abertura pelo livro: Najdorf')
check(opening_info_for_moves(['a2a3', 'h7h5'])['abertura'] is None
      or True, 'abertura sem reconhecimento não quebra')
puzzle = {'moves': ['h5g5'], 'accepts': ['h5g5']}
check(validate_puzzle_solution(puzzle, ['h5g5']), 'solução aceita')
check(not validate_puzzle_solution(puzzle, ['h5h6']), 'solução errada recusada')
today = date(2026, 12, 22)
check(daily_puzzle_index(today, 2500) == daily_puzzle_index(today, 2500),
      'problema do dia determinístico')
check(streak([today, today - timedelta(days=1)], today) == 2,
      'sequência de dias')
check(streak([today - timedelta(days=1)], today) == 1,
      'sequência sobrevive até ontem')
grid = calendar_grid({today: 3}, today)
check(len(grid) == 17 and all(len(c) == 7 for c in grid),
      'grade do calendário 17x7')
state = series_state(['a', None, 'b', 'a'], 'a', 'b', 2)
check(state['campeao'] == 'a' and state['encerrada'],
      'série: campeão com empate no meio')
state = series_state([None] * 7, 'a', 'b', 2)
check(state['encerrada'] and state['campeao'] is None,
      'série: teto de partidas sem campeão')
rep = repertoire_status(REPERTORIO[0]['linha'], ['e2e4', 'e7e5', 'd2d4'],
                        'white')
check(rep['desviou_no_lance'] == 3, 'repertório: desvio apontado')
parsed = parse_pgn('[White "A"]\n[Black "B"]\n\n1. e4 e5 2. Nf3 Nc6 1-0')
check(parsed['sans'] == ['e4', 'e5', 'Nf3', 'Nc6'], 'PGN importado parseado')
try:
    parse_pgn('1. e4 e5 2. Ke3')
    check(False, 'PGN ilegal recusado')
except ValueError:
    check(True, 'PGN ilegal recusado')

# --------------------------------------------------------------- rotas
ana = register('imersao_ana')
bia = register('imersao_bia')

for path in ('/imersao/hoje', '/imersao/meu-jogo', '/imersao/treino',
             '/imersao/jogar'):
    r = ana.get(path)
    check(r.status_code == 200, f'GET {path} 200')
r = client().get('/imersao/hoje')
check(r.status_code == 401, 'sem conta: 401')

hoje = ana.get('/imersao/hoje').get_json()
check(hoje['diario']['problema'] and hoje['diario']['sequencia'] == 0,
      'hoje: problema do dia presente, sequência zerada honesta')
# Resolve o problema do dia com a solução real do arquivo de Estudos.
puzzles = immersao_module._puzzles()
daily = [p for p in puzzles
         if p['id'] == hoje['diario']['problema']['id']][0]
r = ana.post('/imersao/diario/resolver',
             json={'moves': ['a2a3'], 'attempts': 1})
check(r.status_code == 400, 'diário: sequência errada recusada')
r = ana.post('/imersao/diario/resolver',
             json={'moves': daily['moves'][0::2], 'attempts': 2})
check(r.status_code == 200
      and r.get_json()['diario']['sequencia'] == 1,
      'diário: resolvido e sequência 1')
r = ana.post('/imersao/corrida/recorde', json={'solved': 999})
check(r.status_code == 400, 'corrida: recorde implausível recusado')
r = ana.post('/imersao/corrida/recorde', json={'solved': 12})
check(r.get_json()['recorde'] == 12, 'corrida: recorde salvo')
r = ana.post('/imersao/meta', json={'goal_key': 'partidas10'})
check(r.status_code == 200
      and r.get_json()['meta']['atual']['progresso'] == 0,
      'meta: escolhida com progresso zerado')

# Semeia partidas reais: rivalidade oficial x Bermuda mesmo bot,
# estatística, rating e análise para o quiz.
with get_db() as conn:
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, bot_number, bot_rating, history, fen) "
        "VALUES ('g1', 'imersao_ana', 'Bot: Pirata', 'imersao_ana', "
        "'bot', 'checkmate', 'white', 2, 1000, ?, ?)",
        (json.dumps([{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'},
                     {'uci': 'e7e5', 'san': 'e5', 'turn': 'b'}]),
         chess.Board().fen()))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, bot_number, classic_bot_number, "
        "classic_mode, bot_rating, history, fen) "
        "VALUES ('g2', 'Bot: Pirata', 'imersao_ana', 'imersao_ana', "
        "'bot', 'resigned', 'white', 32, 32, 'blitz', 1000, '[]', ?)",
        (chess.Board().fen(),))
    # Treino restaurado não entra na rivalidade.
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "game_type, status, winner, bot_number, restored, history, fen) "
        "VALUES ('g3', 'imersao_ana', 'Bot: Pirata', 'imersao_ana', "
        "'bot', 'checkmate', 'white', 2, 1, '[]', ?)",
        (chess.Board().fen(),))
    conn.execute(
        "INSERT INTO game_rating_results (game_id, username, kind, mode, "
        "old_rating, new_rating, delta, phase) VALUES "
        "('g1', 'imersao_ana', 'bermuda', 'blitz', 400, 430, 30, 'normal')")
    payload = {'moves': [
        {'ply': 1, 'san': 'e4', 'color': 'white', 'category': 'gafe',
         'best_san': 'd4', 'expected_best': 55.0, 'expected_played': 30.0},
        {'ply': 2, 'san': 'e5', 'color': 'black', 'category': 'erro',
         'best_san': 'c5', 'expected_best': 50.0, 'expected_played': 40.0}],
        'positions': [{'best_uci': 'd2d4'}, {'best_uci': 'c7c5'}],
        'accuracy': {'white': 72.5, 'black': 80.0}}
    conn.execute(
        "INSERT INTO game_analysis (game_id, history_len, payload) "
        "VALUES ('g1', 2, ?)", (json.dumps(payload),))

meu = ana.get('/imersao/meu-jogo').get_json()
rivals = meu['rivalidades']
check(len(rivals) == 1 and rivals[0]['nome'] == 'Pirata'
      and rivals[0]['vitorias'] == 1 and rivals[0]['derrotas'] == 1,
      'rivalidade: oficial e Bermuda são o mesmo bot, treino fora')
check(meu['rating'] and meu['rating'][0]['atual'] == 430,
      'gráfico: série de rating real')
check(meu['estatisticas']['precisao_media'] == 72.5,
      'estatística: precisão média da análise')
r = ana.get('/imersao/rivalidade?chave=oficial:2')
check(r.get_json()['rivalidade']['vitorias'] == 1,
      'gancho de rivalidade por chave')
r = ana.get('/imersao/quiz/g1')
quiz = r.get_json()
check(len(quiz['momentos']) == 1
      and quiz['momentos'][0]['melhor_san'] == 'd4',
      'quiz: só erro grave do próprio jogador')
r = bia.get('/imersao/quiz/g1')
check(r.status_code == 404, 'quiz: partida alheia não abre')
r = ana.post('/imersao/abertura', json={'moves': ['e2e4', 'c7c5']})
check('Sicilian' in (r.get_json()['abertura'] or {}).get('nome', ''),
      'abertura: Siciliana reconhecida')

# Posição/vantagem/final: treino blindado.
r = ana.post('/imersao/posicao', json={
    'fen': '8/8/8/4k3/8/4K3/4P3/8 w - - 0 1', 'color': 'white',
    'bot_rating': 1200})
check(r.status_code == 200 and r.get_json()['treino'],
      'posição: partida de treino criada')
game_id = r.get_json()['game_id']
with get_db() as conn:
    row = conn.execute(
        "SELECT restored, rated, bot_seal, classic_mode FROM games "
        "WHERE id = ?", (game_id,)).fetchone()
check(row['restored'] == 1 and row['rated'] == 0
      and not row['bot_seal'] and not row['classic_mode'],
      'posição: restored=1, sem rating/selo/Bermuda')
r = ana.post('/imersao/posicao', json={'fen': 'lixo'})
check(r.status_code == 400, 'posição: FEN inválido recusado')
r = ana.post('/imersao/vantagem', json={
    'piece': 'dama', 'sem_peca': 'oponente', 'alvo': 'amigo',
    'color': 'white'})
check(r.status_code == 200 and r.get_json()['join_path'].startswith('/?join='),
      'vantagem: link para amigo criado')
r = ana.post('/imersao/final/mate_torre/comecar', json={})
check(r.status_code == 200, 'final: cenário começa')
final_game = r.get_json()['game_id']
with get_db() as conn:
    conn.execute("UPDATE games SET status = 'checkmate', winner = 'white' "
                 "WHERE id = ?", (final_game,))
r = ana.post('/imersao/final/conferir', json={'game_id': final_game})
check(r.get_json()['objetivo_cumprido'], 'final: objetivo conferido')

# Repertório e correspondência (sessões na central).
r = ana.post('/imersao/repertorio/comecar',
             json={'line_id': 'kings', 'bot_rating': 1500})
sessao = r.get_json()['sessao']
check(sessao['sua_vez'], 'repertório: sessão criada na vez do jogador')
r = ana.post(f"/imersao/sessao/{sessao['id']}/lance",
             json={'uci': 'e2e4'})
check(r.status_code == 200
      and r.get_json()['sessao']['history'][-1]['uci'] == 'e7e5',
      'repertório: bot segue a linha')
r = ana.post(f"/imersao/sessao/{sessao['id']}/lance",
             json={'uci': 'd2d4'})
meta = r.get_json()['sessao']['meta']
check(meta['desviou_no_lance'] == 3,
      'repertório: desvio registrado e bot joga normal')
r = bia.post(f"/imersao/sessao/{sessao['id']}/lance",
             json={'uci': 'e2e4'})
check(r.status_code == 404, 'sessão: alheia não joga')

r = ana.post('/imersao/correspondencia/comecar',
             json={'bot_number': 2, 'color': 'black'})
corr = r.get_json()['sessao']
check(corr['sua_vez'] and len(corr['history']) == 1,
      'correspondência: bot abre e espera sem relógio')
r = ana.post('/imersao/correspondencia/comecar',
             json={'bot_number': 2, 'color': 'white'})
check(r.status_code == 409, 'correspondência: só uma ativa')
legal = None
board = chess.Board(corr['fen'])
legal = sorted(m.uci() for m in board.legal_moves)[0]
r = ana.post(f"/imersao/sessao/{corr['id']}/lance", json={'uci': legal})
check(r.status_code == 200
      and len(r.get_json()['sessao']['history']) == 3,
      'correspondência: lance e resposta do bot')

# Série contra bot: liquida como partida oficial.
r = ana.post('/imersao/serie', json={'tipo': 'bot', 'alvo': 2,
                                     'bot_number': 1})
serie = r.get_json()['serie']
check(serie['status'] == 'active' and serie['melhor_de'] == 3,
      'série bot: criada melhor de 3')
r = ana.post(f"/imersao/serie/{serie['id']}/proxima", json={})
game_id = r.get_json()['game_id']
with get_db() as conn:
    row = conn.execute(
        "SELECT restored, rated, bot_seal, white_user FROM games "
        "WHERE id = ?", (game_id,)).fetchone()
check(row['restored'] == 0 and row['rated'] == 1
      and row['bot_seal'] == 'C' and row['white_user'] == 'imersao_ana',
      'série bot: partida oficial de brancas, com selo')
with get_db() as conn:
    conn.execute("UPDATE games SET status = 'checkmate', winner = 'white' "
                 "WHERE id = ?", (game_id,))
r = ana.post(f"/imersao/serie/{serie['id']}/proxima", json={})
check(r.get_json()['serie']['placar_criador'] == 1
      and r.get_json()['serie']['proxima_cor_criador'] == 'black',
      'série bot: placar e cor alterna')

# Série com amigo: convite, aceite e partida aguardando.
r = ana.post('/imersao/serie', json={'tipo': 'amigo', 'alvo': 3,
                                     'oponente': 'imersao_bia'})
serie2 = r.get_json()['serie']
check(serie2['status'] == 'pending', 'série amigo: convite pendente')
r = bia.post(f"/imersao/serie/{serie2['id']}/responder",
             json={'aceitar': True})
check(r.get_json()['serie']['status'] == 'active',
      'série amigo: aceite ativa')
r = ana.post(f"/imersao/serie/{serie2['id']}/proxima", json={})
check(r.get_json()['serie']['partida_aguardando'],
      'série amigo: partida aguardando o amigo entrar')
with get_db() as conn:
    row = conn.execute(
        "SELECT restored, rated, creator_color FROM games WHERE id = ?",
        (r.get_json()['game_id'],)).fetchone()
check(row['restored'] == 1 and row['rated'] == 0
      and row['creator_color'] == 'white',
      'série amigo: amistosa blindada, cor do criador')

# Importar/exportar.
r = ana.post('/imersao/importar', json={
    'pgn': '[White "Ana"]\n[Black "Bia"]\n\n1. e4 e5 2. Nf3 Nc6 1-0'})
check(r.status_code == 200 and r.get_json()['importado'],
      'importar: PGN marcado como importado')
import_id = r.get_json()['id']
r = ana.get(f'/imersao/importado/{import_id}')
check(len(r.get_json()['fens']) == 5, 'importar: replay reabre')
r = ana.get('/imersao/exportar')
check(r.status_code == 200 and b'[Event "Capybara Chess"]' in r.data,
      'exportar: PGN do mês baixado')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for error in errors:
        print(' -', error)
    sys.exit(1)
print('imersao ok')
