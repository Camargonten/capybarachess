"""Beta 153 (frente avaliacao/minerais/livro): peca encurralada
sem fuga precificada por respostas na heuristica sem motor.

Reproduzido antes: b4-b5 encurralava o bispo de a6 (fugas b7 pelo
cavalo de a5, c8 pela torre de c1 e b5 defendida pelo peao de a4)
e valia o material parado (690), empatando com lance quieto que
jogava o bispo fora. A heuristica so precificava ameaca silenciosa
de garfo (Beta 149), cravada (Beta 150), espeto (Beta 151) e
promocao na setima (Beta 152); ataque simples a peca sem fuga
seguia sem preco, porque peca atacada normalmente foge. Agora peca
de menor para cima atacada com ganho SEE-lite de pelo menos um
peao e sem lance legal para casa nao atacada, quando o lance ataca
a peca, cobre uma fuga ou descobriu o ataque, e precificada pela
pior resposta legal, na mesma variante barata das outras ameacas,
com o mesmo teto de 4 ameacas silenciosas por posicao. Fuga segura,
peca defendida demais para a captura ganhar e atacante cravado nao
disparam; defesa e contra-captura limitam o valor pela pior
resposta, sem inflar.
DATABASE_PATH=/tmp/b153eval.db python3 tests/test_beta153_eval.py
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
    _position_features, _quiet_trapped_threat, classify_move)

check(PRECISION_VERSION == 87,
      'PRECISION_VERSION 18 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


def candidate_cp(ev, uci):
    for candidate in ev['candidates']:
        if candidate['uci'] == uci:
            return candidate['cp']
    return None


# --- Bispo encurralado ganha a peca ---------------------------------
# b4-b5 ataca o bispo de a6 sem fuga segura. Material parado 690;
# a pior resposta e Bxb5, e a recaptura axb5 vale o bispo menos o
# peao (Beta 156: o peao que recaptura nao e contra-capturado na
# casa de origem), valendo 920.
FEN_TRAP = '6k1/5ppp/b7/N7/PP6/8/5PPP/2R3K1 w - - 0 1'
board = chess.Board(FEN_TRAP)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'b4b5'
      and ev['candidates'][0]['cp'] == 920 and ev['cp'] == 920,
      'peao que encurrala o bispo e o melhor candidato')
ctx = context_of(board, 'b4b5')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'encurralar a peca nao sai mais como lance comum')
ctx = context_of(board, 'c1a1')
check(ctx.rank is not None and ctx.rank > 1 and ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'lance quieto que joga fora o bispo mostra a perda')
# Espelho das pretas: b5-b4 encurrala o bispo de a3.
board_black = chess.Board(FEN_TRAP).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'b5b4'
      and ev['candidates'][0]['cp'] == -920 and ev['cp'] == -920,
      'espelho pretas: peao encurrala o bispo')

# --- Helper direto e variantes de relevancia ------------------------
board = chess.Board(FEN_TRAP)
board.push_uci('b4b5')
check(_quiet_trapped_threat(board, True,
                            chess.Move.from_uci('b4b5')),
      'helper: bispo sem fuga dispara')
check(not _quiet_trapped_threat(chess.Board(), True,
                                chess.Move.from_uci('e2e4')),
      'helper: posicao inicial nao tem peca encurralada')
# Cobertura de fuga: o peao de b5 ja ataca o bispo e c4-a5 cobre a
# ultima fuga (b7). Capturar o bispo agora (1020) segue acima do
# encurralamento (920), que nao empata mais com lance quieto (690).
board = chess.Board('6k1/5ppp/b7/1P6/P1N5/8/5PPP/2R3K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['candidates'][0]['uci'] == 'b5a6'
      and candidate_cp(ev, 'c4a5') == 920,
      'cobrir a ultima fuga tambem precifica o bispo')
board.push_uci('c4a5')
check(_quiet_trapped_threat(board, True,
                            chess.Move.from_uci('c4a5')),
      'helper: cobertura de fuga dispara')
# Ataque descoberto: a3-b5 sai da linha da torre de a1 e descobre
# o ataque ao bispo, sem atacar o bispo nem cobrir fuga (b7 pelo
# peao de c6, c8 pelo bispo de d7, b5 defendida pelo peao de c4).
# Beta 154: Bxb5 abre a coluna a e leva mate quieto a1-a8, entao
# a pior resposta passa a ser outra e o valor sobe para o material
# mais o bispo encurralado (1850, acima do material 1520).
board = chess.Board('6k1/3B1ppp/b1P5/8/2P5/N7/5PPP/R1R3K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(candidate_cp(ev, 'a3b5') == 1850,
      'descobrir o ataque a peca encurralada precifica')
board.push_uci('a3b5')
check(_quiet_trapped_threat(board, True,
                            chess.Move.from_uci('a3b5')),
      'helper: ataque descoberto dispara')

# --- Controle: sem encurralamento nao infla -------------------------
# Sem o cavalo de a5, b7 e fuga segura: b4-b5 fica no material
# parado (370) e o gatilho nao dispara.
board = chess.Board('6k1/5ppp/b7/8/PP6/8/5PPP/2R3K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['cp'] == 370
      and all(c['cp'] <= 370 for c in ev['candidates']),
      'fuga segura nao e premiada')
board.push_uci('b4b5')
check(not _quiet_trapped_threat(board, True,
                                chess.Move.from_uci('b4b5')),
      'helper: fuga segura nao dispara')
# Dama ataca bispo defendido pelo peao de b7: capturar perde a
# dama no SEE-lite, entao nao ha ganho e o gatilho nao dispara,
# mesmo com as fugas cobertas (b7 ocupada, c8 pela torre, b5
# defendida pelo peao de a4).
board = chess.Board('6k1/1p3ppp/b7/8/P7/8/5PPP/1QR3K1 w - - 0 1')
board.push_uci('b1b5')
check(not _quiet_trapped_threat(board, True,
                                chess.Move.from_uci('b1b5')),
      'helper: peca defendida demais nao dispara')
# Atacante cravado nao captura: o peao de b5 esta cravado na
# coluna b pela torre de b8 contra o rei de b1, e nenhum outro
# atacante ganha o bispo.
board = chess.Board('1r4k1/5ppp/b7/N7/PP6/8/5PPP/1KR5 w - - 0 1')
board.push_uci('b4b5')
check(not _quiet_trapped_threat(board, True,
                                chess.Move.from_uci('b4b5')),
      'helper: atacante cravado nao dispara')
# Defesa e contra-captura limitam: com a torre de a8 defendendo o
# bispo, o gatilho dispara mas a precificacao nao infla a posicao
# acima do material parado (190); b4-b5 nem entra nos candidatos.
board = chess.Board('r5k1/5ppp/b7/N7/PP6/8/5PPP/2R3K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['cp'] == 190 and candidate_cp(ev, 'b4b5') is None,
      'defesa com contra-captura limita o encurralamento')
board.push_uci('b4b5')
check(_quiet_trapped_threat(board, True,
                            chess.Move.from_uci('b4b5')),
      'helper: encurralamento defendido dispara para precificar')

# --- Borda: posicao corrompida nao quebra ---------------------------
# Sem reis no tabuleiro a heuristica nao pode explodir (dado
# corrompido nao vira erro 500 na revisao).
board = chess.Board('8/5ppp/b7/N7/PP6/8/5PPP/2R5 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates']
      and ev['candidates'][0]['uci'] == 'b4b5',
      'posicao sem reis nao quebra a heuristica')
# Lance que nao corresponde ao tabuleiro (destino vazio ou peca do
# adversario) nao afirma relevancia.
board = chess.Board(FEN_TRAP)
board.push_uci('b4b5')
check(not _quiet_trapped_threat(board, True,
                                chess.Move.from_uci('e2e4')),
      'helper: lance podre sem peca no destino nao dispara')
check(not _quiet_trapped_threat(chess.Board(), True,
                                chess.Move.from_uci('e7e5')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_trapped_threat(board, True,
                                chess.Move.from_uci('b4b5')),
      'helper: vez errada nao dispara')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta153_eval: tudo verde')
