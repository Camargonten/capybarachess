"""Beta 150 (frente avaliacao/minerais/livro): cravada silenciosa
precificada por respostas na heuristica sem motor.

Reproduzido antes: Re1 (crava o cavalo de e5 no rei de e8, sem
xeque; o cavalo indefeso cai no lance seguinte) valia o material
parado (610), ficava fora dos 5 candidatos e saia mineral "bom",
enquanto lance quieto de bispo, que jogava fora a peca, saia no
topo como "melhor". A heuristica so precificava ameaca silenciosa
de garfo (Beta 149); cravada seguia sem preco. Agora candidato que
cria cravada (ou passa a atacar a peca cravada) com ganho SEE-lite
de pelo menos um peao e precificado pela pior resposta legal, na
mesma variante barata do garfo, com o mesmo teto de 4 ameacas
silenciosas por posicao. Captura do alvo que afoga ou deixa
material insuficiente vale o empate, nao o material no papel.
DATABASE_PATH=/tmp/b150eval.db python3 tests/test_beta150_eval.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import chess  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_pin_threat, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 15 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# --- Cravada silenciosa ganha a peca -------------------------------
# Re1 crava Ne5 no rei e8 sem xeque. O cavalo nao sai da linha,
# ninguem defende nem bloqueia: material parado 610, valor real
# 610 + 320 = 930.
FEN_PIN = '4k3/pp6/8/4n3/8/8/5PPP/2BR2K1 w - - 0 1'
board = chess.Board(FEN_PIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'd1e1'
      and ev['candidates'][0]['cp'] == 930 and ev['cp'] == 930,
      'cravada silenciosa e o melhor candidato ganhando a peca')
ctx = context_of(board, 'd1e1')
check(ctx.rank == 1 and classify_move(ctx) in (
    'excelente', 'brilhante', 'super_brilhante'),
    'cravada silenciosa nao sai mais como lance comum')
ctx = context_of(board, 'c1b2')
check(ctx.rank is not None and ctx.rank > 1 and ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'lance quieto que joga fora a cravada mostra a perda')
# Espelho das pretas: Re8 crava Ne4 no rei e1, mesmo ganho invertido.
board_black = chess.Board(FEN_PIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'd8e8'
      and ev['candidates'][0]['cp'] == -930 and ev['cp'] == -930,
      'espelho pretas: cravada silenciosa ganha a peca')

# --- Helper direto: gatilho so com cravada que ganha ---------------
board = chess.Board(FEN_PIN)
board.push_uci('d1e1')
check(_quiet_pin_threat(board, True, chess.Move.from_uci('d1e1')),
      'helper: cravada em peca indefesa dispara')
board = chess.Board(FEN_PIN)
board.push_uci('c1b2')
check(not _quiet_pin_threat(board, True, chess.Move.from_uci('c1b2')),
      'helper: lance quieto sem cravada nao dispara')
check(not _quiet_pin_threat(chess.Board(), True,
                            chess.Move.from_uci('e2e4')),
      'helper: posicao inicial nao tem cravada')
# Cravada descoberta: o bispo sai da coluna e e a torre de e1 que
# crava o cavalo; a origem do lance esta na linha da cravada.
board = chess.Board('4k3/pp6/8/4n3/8/4B3/5PPP/4R1K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['cp'] == 1030
      and any(c['uci'] == 'e3g5' and c['cp'] == 930
              for c in ev['candidates']),
      'cravada descoberta tambem ganha a peca')
board.push_uci('e3g5')
check(_quiet_pin_threat(board, True, chess.Move.from_uci('e3g5')),
      'helper: cravada descoberta dispara')
# Atacar peca ja cravada: peao d6 defende o cavalo cravado, mas
# f4 ataca com peao e ganha a troca (fxe5 dxe5): 510 + 220 = 730.
ev = _heuristic_evaluation(
    chess.Board('4k3/pp6/3p4/4n3/8/8/5PPP/2B1R1K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'f2f4'
      and ev['candidates'][0]['cp'] == 730,
      'ataque de peao a peca cravada defendida ganha a troca')
# Peao cravado indefeso tambem cai: Re1 crava o peao de e5.
ev = _heuristic_evaluation(
    chess.Board('4k3/pp6/8/4p3/8/8/5PPP/2BR2K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'd1e1'
      and ev['candidates'][0]['cp'] == 930,
      'peao cravado indefeso e ganho no lance seguinte')

# --- Controle: cravada defendida nao ganha bonus -------------------
# Peao d6 defende o cavalo: Rxe5 dxe5 perde a troca, o gatilho nao
# dispara e a cravada nao sobe ao topo como se ganhasse a peca.
board = chess.Board('4k3/pp6/3p4/4n3/8/8/5PPP/2BR2K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(all(c['uci'] != 'd1e1' for c in ev['candidates']),
      'cravada defendida nao e premiada')
board.push_uci('d1e1')
check(not _quiet_pin_threat(board, True, chess.Move.from_uci('d1e1')),
      'helper: cravada defendida nao dispara')

# --- Controle: peca cravada captura quem crava ---------------------
# Dama cravada em e5 captura a torre na linha da cravada (Qxe1):
# a precificacao por respostas enxerga e o candidato nao sobe.
ev = _heuristic_evaluation(
    chess.Board('4k3/pp6/8/4q3/8/8/5PPP/2BR2K1 w - - 0 1'))
check(ev['cp'] == 30
      and all(c['uci'] != 'd1e1' for c in ev['candidates']),
      'dama cravada que captura a torre nao e premiada')

# --- Controle: captura que empata nao infla ------------------------
# Bc2 crava o cavalo de e4 no rei g6, mas Bxe4 deixa bispo contra
# rei (material insuficiente): vale o material parado (10), nao
# a peca no papel (330).
ev = _heuristic_evaluation(
    chess.Board('8/8/6k1/8/4n3/8/8/1B4K1 w - - 0 1'))
check(ev['cp'] == 10
      and any(c['uci'] == 'b1c2' and c['cp'] == 10
              for c in ev['candidates']),
      'captura da peca cravada que empata nao infla a avaliacao')

# --- Desempate: ganho imediato vence ganho prometido ---------------
# Qb3 crava o peao de d5 no rei g8 e vale o mesmo cp de Qxd5, mas
# capturar agora nao depende de resposta: fica no topo.
ev = _heuristic_evaluation(
    chess.Board('6k1/8/8/3p4/8/8/8/3Q2K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'd1d5'
      and ev['candidates'][0]['cp'] == 900
      and ev['candidates'][1]['uci'] == 'd1b3'
      and ev['candidates'][1]['cp'] == 900,
      'captura imediata desempata com a cravada de mesmo valor')

# --- Borda: posicao corrompida nao quebra --------------------------
# Sem reis no tabuleiro a heuristica nao pode explodir (dado
# corrompido nao vira erro 500 na revisao).
board = chess.Board('q3r3/8/4N3/8/8/8/8/8 w - - 0 1')
ev = _heuristic_evaluation(board)
check(board.fen() == 'q3r3/8/4N3/8/8/8/8/8 w - - 0 1'
      and ev['candidates'],
      'posicao sem reis nao quebra a heuristica')

# --- Regressao: posicao inicial intacta ----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta150_eval: tudo verde')
