"""Beta 152 (frente avaliacao/minerais/livro): ameaca de promocao
na setima precificada por respostas na heuristica sem motor.

Reproduzido antes: e6-e7 (peao na setima ameacando e8=D defendida
pela torre de e1, rei preto sem alcancar parar) valia o material
parado (700), empatava com lance quieto de torre que jogava fora a
dama e nem entrava no topo dos candidatos. A heuristica so
precificava ameaca silenciosa de garfo (Beta 149), cravada (Beta
150) e espeto (Beta 151); peao prestes a promover seguia sem preco.
Agora peao que chega a setima com promocao a dama ganhando pelo
menos um peao no SEE-lite (recaptura conferida simulando a
promocao: rei nao recaptura casa defendida, defensor cravado nao
recaptura, peao cravado/bloqueado nao dispara) e precificado pela
pior resposta legal, na mesma variante barata do garfo/cravada/
espeto, com o mesmo teto de 4 ameacas silenciosas por posicao. Na
precificacao, a recaptura da promocao seguinte tambem e simulada,
entao rei controlando a casa nao "recaptura" dama defendida pela
torre atras do peao. Promocao que nao ganha (casa controlada,
peao bloqueado/cravado) nao dispara e nao infla a avaliacao;
captura do peao, controle da casa e contra-promocao limitam o
valor pela pior resposta.
DATABASE_PATH=/tmp/b152eval.db python3 tests/test_beta152_eval.py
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
    PRECISION_VERSION, _HEURISTIC_CP, _build_contexts,
    _heuristic_evaluation, _position_features,
    _quiet_promotion_threat, _quiet_threat_value, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 17 invalida cache da heuristica antiga')


def context_of(board, uci):
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


def material_cp(position):
    return sum(
        _HEURISTIC_CP[piece.piece_type]
        if piece.color == chess.WHITE
        else -_HEURISTIC_CP[piece.piece_type]
        for piece in position.piece_map().values())


# --- Promocao imparavel ganha a dama --------------------------------
# e6-e7 ameaca e8=D defendida pela torre; rei em g8 tenta Kf8
# controlando e8, mas nao recaptura dama defendida. Material
# parado 700, valor real 700 + 800 = 1500.
FEN_PROMO = '6k1/pp6/4P3/8/8/8/5PPP/4R1K1 w - - 0 1'
board = chess.Board(FEN_PROMO)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e6e7'
      and ev['candidates'][0]['cp'] == 1500 and ev['cp'] == 1500,
      'peao na setima e o melhor candidato ganhando a dama')
ctx = context_of(board, 'e6e7')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'ameaca de promocao nao sai mais como lance comum')
ctx = context_of(board, 'e1a1')
check(ctx.rank is not None and ctx.rank > 1 and ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'lance quieto que joga fora a promocao mostra a perda')
# Espelho das pretas: e3-e2 ameaca e1=D defendida pela torre de e8.
board_black = chess.Board(FEN_PROMO).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e3e2'
      and ev['candidates'][0]['cp'] == -1500 and ev['cp'] == -1500,
      'espelho pretas: peao na setima ganha a dama')

# --- Helper direto: gatilho so com promocao que ganha ---------------
board = chess.Board(FEN_PROMO)
board.push_uci('e6e7')
check(_quiet_promotion_threat(board, True,
                              chess.Move.from_uci('e6e7')),
      'helper: peao na setima com promocao defendida dispara')
check(not _quiet_promotion_threat(chess.Board(), True,
                                  chess.Move.from_uci('e2e4')),
      'helper: posicao inicial nao tem ameaca de promocao')
# Captura chegando a setima tambem ameaca: exd7 ganha a torre agora
# e ameaca d8=D depois. Material parado 200, valor real
# 200 + 500 (torre) + 800 (dama) = 1500.
ev = _heuristic_evaluation(
    chess.Board('7k/pp1r4/4P3/8/8/8/5PPP/4R1K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'e6d7'
      and ev['candidates'][0]['cp'] == 1500,
      'captura para a setima ganha peca e ameaca promover')
# Mate pela promocao: e6-e7 ameaca e8=D# (bispo cobre g7, cavalo
# cobre h7/f7) e nenhuma resposta para. Mate em 2, nao so dama.
# Beta 203: e1b1/e1c1 tambem ameacam mate de longe na fileira
# (Rb8#) e desempatam na frente pelo uci; o lance da promocao
# segue precificado em mate em 2 na lista.
ev = _heuristic_evaluation(
    chess.Board('7k/6pp/4P3/6N1/3B4/8/5PPP/4R1K1 w - - 0 1'))
promo = next((c for c in ev['candidates'] if c['uci'] == 'e6e7'), None)
check(promo is not None and promo['mate'] == 2 and promo['cp'] == 9980,
      'ameaca de promocao com mate vale mate em 2')

# --- Respostas que param/limitam a ameaca ---------------------------
# Rei controla a casa e peao sem defesa: Kf8 para a promocao
# (recaptura a dama), e6-e7 fica no material parado (200).
ev = _heuristic_evaluation(
    chess.Board('6k1/pp6/4P3/8/8/8/5PPP/6K1 w - - 0 1'))
check(ev['cp'] == 200
      and all(c['cp'] <= 200 for c in ev['candidates']),
      'rei controlando a casa sem defesa para a promocao')
# Bispo captura o peao e a torre recaptura: e6-e7 vale
# 370 + (330 - 100) = 600, nao a dama cheia.
ev = _heuristic_evaluation(
    chess.Board('3b3k/pp6/4P3/8/8/8/5PPP/4R1K1 w - - 0 1'))
check(ev['candidates'][0]['uci'] == 'e6e7'
      and ev['candidates'][0]['cp'] == 600,
      'captura do peao limita a ameaca a troca do bispo')
# Contra-promocao: peao preto em a2 promove junto. A pior resposta
# (a1=D) limita e6-e7 a 800 na precificacao (torre captura a dama
# promovida; Beta 156: a dama capturada nao contra-captura a
# torre no papel), sem inflar para 1500.
board = chess.Board('7k/1p6/4P3/8/8/8/p4PPP/4R1K1 w - - 0 1')
board.push_uci('e6e7')
check(_quiet_threat_value(board, True, material_cp) == (800, None),
      'contra-promocao limita o valor da ameaca')

# --- Controle: promocao que nao ganha nao infla ---------------------
# Torre controla a casa de promocao: e8=D e recapturada, gatilho
# nao dispara e a posicao fica no material parado (300).
board = chess.Board('r6k/1p6/4P3/8/8/8/5PPP/4R1K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['cp'] == 300
      and all(c['cp'] <= 300 for c in ev['candidates']),
      'casa de promocao controlada nao e premiada')
board.push_uci('e6e7')
check(not _quiet_promotion_threat(board, True,
                                  chess.Move.from_uci('e6e7')),
      'helper: casa controlada nao dispara')
# Peao bloqueado pela torre em e8, sem captura de promocao: nao
# dispara e e6-e7 perde o peao para a torre no SEE-lite.
board = chess.Board('4r2k/pp6/4P3/8/8/8/5PPP/4R1K1 w - - 0 1')
ev = _heuristic_evaluation(board)
check(ev['candidates'][0]['uci'] != 'e6e7',
      'peao bloqueado nao e premiado')
board.push_uci('e6e7')
check(not _quiet_promotion_threat(board, True,
                                  chess.Move.from_uci('e6e7')),
      'helper: peao bloqueado nao dispara')
# Peao cravado na diagonal do rei: promover sai da linha da
# cravada e e ilegal; sem o bispo que crava, o mesmo peao dispara
# (par de controle).
board = chess.Board('k4K2/4P3/8/8/8/b7/8/8 b - - 0 1')
check(not _quiet_promotion_threat(board, True,
                                  chess.Move.from_uci('e6e7')),
      'helper: peao cravado nao dispara')
board = chess.Board('k4K2/4P3/8/8/8/8/8/8 b - - 0 1')
check(_quiet_promotion_threat(board, True,
                              chess.Move.from_uci('e6e7')),
      'helper: mesmo peao sem cravada dispara')

# --- Borda: posicao corrompida nao quebra ---------------------------
# Sem reis no tabuleiro a heuristica nao pode explodir (dado
# corrompido nao vira erro 500 na revisao).
board = chess.Board('8/pp6/4P3/8/8/8/5PPP/4R3 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem reis nao quebra a heuristica')

# --- Regressao: posicao inicial intacta ----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta152_eval: tudo verde')
