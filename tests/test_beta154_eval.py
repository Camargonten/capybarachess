"""Beta 154 (frente avaliacao/minerais): ameaca silenciosa de
mate em 1 precificada por respostas na heuristica sem motor.

Reproduzido antes: a1-e1 ameacava mate imparavel na ultima
fileira (e1-e8, fugas cobertas pelos bispos d5/d3 e cavalo h5) e
valia o material parado (1480), fora dos candidatos; capturar o
bispo de b7 (1810) ocupava o topo. A heuristica so precificava
ameaca silenciosa de garfo (Beta 149), cravada (Beta 150), espeto
(Beta 151), promocao na setima (Beta 152) e peca encurralada
(Beta 153); ameaca de mate seguia sem preco. Agora lance que cria
ameaca de mate em 1 conferida lance a lance (peca movida, roque
ou descoberta tocando a zona de perigo do rei) e precificado pela
pior resposta legal, com teto proprio de 2 ameacas de mate por
posicao, e a precificacao enxerga tambem o mate quieto seguinte
(torre quieta na oitava), nao so captura com xeque. Ameaaca
paravel nao infla: defesa do mate limita o valor ao material.
DATABASE_PATH=/tmp/b154eval.db python3 tests/test_beta154_eval.py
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
    _position_features, _quiet_mate_threat, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 19 invalida cache da heuristica antiga')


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


# --- Ameaca de mate imparavel vale mate em 2 ------------------------
FEN_MATE = '6k1/1b1B1ppp/8/3B3N/8/3B4/5PPP/R5K1 w - - 0 1'
board = chess.Board(FEN_MATE)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'a1e1'
      and ev['candidates'][0]['cp'] == 9980 and ev['mate'] == 2,
      'torre que ameaca mate na ultima fileira e o melhor candidato')
ctx = context_of(board, 'a1e1')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'ameacar o mate nao sai mais como lance comum')
ctx = context_of(board, 'd5b7')
check(ctx.rank is not None and ctx.rank > 1 and ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'capturar o bispo ignorando o mate mostra a perda')
# Espelho das pretas: a8-e8 ameaca mate na primeira fileira.
board_black = chess.Board(FEN_MATE).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'a8e8'
      and ev['candidates'][0]['cp'] == -9980 and ev['mate'] == -2,
      'espelho pretas: torre ameaca mate')

# --- Helper direto e variantes de relevancia ------------------------
board = chess.Board(FEN_MATE)
board.push_uci('a1e1')
check(_quiet_mate_threat(board, True, chess.Move.from_uci('a1e1')),
      'helper: ameaca de mate na ultima fileira dispara')
check(not _quiet_mate_threat(chess.Board(), True,
                             chess.Move.from_uci('e2e4')),
      'helper: posicao inicial nao ameaca mate')
# Descoberta: bispo sai da coluna da torre e descobre a ameaca.
board = chess.Board('6k1/5ppp/8/8/8/8/4BPPP/4R1K1 w - - 0 1')
board.push_uci('e2d1')
check(_quiet_mate_threat(board, True, chess.Move.from_uci('e2d1')),
      'helper: descoberta da ameaca de mate dispara')
# Sufocado: cavalo chega ameacando o mate sufocado em f7.
board = chess.Board('6rk/6pp/8/8/6N1/8/5PPP/6K1 w - - 0 1')
board.push_uci('g4e5')
check(_quiet_mate_threat(board, True, chess.Move.from_uci('g4e5')),
      'helper: ameaca de mate sufocado dispara')

# --- Controle: ameaca paravel nao infla -----------------------------
# Sem bispo d5/cavalo h5, cavalo a6-c7 defende e8 e peao f7-f6
# abre fuga: a ameaca dispara para precificar, mas o valor fica no
# material parado (840) e a1e1 nem entra nos candidatos.
board = chess.Board('6k1/3B1ppp/n7/8/8/3B4/5PPP/R5K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['mate'] is None and candidate_cp(ev, 'a1e1') is None
      and ev['cp'] == 1160,
      'ameaca paravel nao infla a posicao')
board.push_uci('a1e1')
check(_quiet_mate_threat(board, True, chess.Move.from_uci('a1e1')),
      'helper: ameaca paravel dispara para precificar')
# Beta 203: a torre que sobe na coluna a agora ameaca mate de
# longe na fileira (Ra8# na copia: fileira 8 livre, f8/h8
# cobertos pela torre, f7/g7/h7 ocupados pelos proprios peoes)
# — o helper dispara para precificar. Sem ameaca nenhuma segue
# o lance do rei longe do rei adversario.
board = chess.Board('6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1')
board.push_uci('a1a3')
check(_quiet_mate_threat(board, True,
                         chess.Move.from_uci('a1a3')),
      'helper: torre na coluna ameaca mate de longe (Beta 203)')
# Beta 215: com peoes brancos na segunda (f2/g2/h2), a copia
# liga pela promocao nas linhas do rei em g8 e Ra8# e mate —
# o negativo passa a ser a mesma posicao sem os peoes.
# Beta 218: a torre em a1 pronta para Ra8# (mate de
# verdade: peoes f7/g7/h7 trancam o rei) agora liga a
# copia pelo recorte das linhas mesmo com o rei quieto
# longe — o negativo passa a ser a mesma posicao sem a
# torre.
board = chess.Board('6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1')
board.push_uci('g1h1')
check(_quiet_mate_threat(board, True,
                         chess.Move.from_uci('g1h1')),
      'helper: torre pronta p/ Ra8# liga pelas linhas (Beta 218)')
board = chess.Board('6k1/5ppp/8/8/8/8/8/6K1 w - - 0 1')
board.push_uci('g1h1')
check(not _quiet_mate_threat(board, True,
                             chess.Move.from_uci('g1h1')),
      'helper: lance sem ameaca de mate nao dispara')

# --- Borda: posicao corrompida nao quebra ---------------------------
# Sem rei adversario nao ha ameaca para afirmar, e a heuristica
# segue devolvendo candidatos.
board = chess.Board('8/1b1B1ppp/8/3B3N/8/3B4/5PPP/R5K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
board.push_uci('a1e1')
check(not _quiet_mate_threat(board, True,
                             chess.Move.from_uci('a1e1')),
      'helper: sem rei adversario nao dispara')
# Lance que nao corresponde ao tabuleiro nao afirma relevancia.
board = chess.Board(FEN_MATE)
board.push_uci('a1e1')
check(not _quiet_mate_threat(board, True,
                             chess.Move.from_uci('e2e4')),
      'helper: lance podre sem peca no destino nao dispara')
check(not _quiet_mate_threat(chess.Board(), True,
                             chess.Move.from_uci('e7e5')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_mate_threat(board, True,
                             chess.Move.from_uci('a1e1')),
      'helper: vez errada nao dispara')
# Xeque ja e precificado por respostas: helper nao duplica.
board = chess.Board('6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1')
board.push_uci('e1e8')
check(board.is_check()
      and not _quiet_mate_threat(board, True,
                                 chess.Move.from_uci('e1e8')),
      'helper: xeque nao e ameaca silenciosa')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta154_eval: tudo verde')
