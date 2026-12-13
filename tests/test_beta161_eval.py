"""Beta 161 (frente avaliacao/minerais): ataque ao defensor unico
(desvio) precificado por respostas na heuristica sem motor.

Escolha: desvio, padrao ainda sem preco. A peca movida passa a
atacar a unica peca que defendia um alvo ja atacado por outra
peca: ficar perde o defensor por troca no minimo igual e sair
com ele abandona o alvo. Nao e o garfo (dois alvos de menor para
cima com ganho de um peao), nem o ataque duplo (a propria peca
movida atacando os dois alvos com ganho), nem o defensor
sobrecarregado (isca atacada pelo defensor), nem a remocao do
defensor (captura-lo em vez de ataca-lo).

Reproduzido antes: cavalo h5-f4 atacava o bispo e6, defensor
unico do peao d5 atacado pelo cavalo c3, mas o lance valia o
material parado (510) e empatava com lance quieto, embora
salvar o bispo perdesse o peao e ficar perdesse o bispo pelo
cavalo (defendido pelo peao d7). Agora o desvio e precificado
pela pior resposta legal, com teto proprio de 2: o lance vale
520 no topo. Defensor que foge ainda defendendo o alvo (bispo
f7 sem o peao g6) e alvo com segundo defensor nao inflam.
DATABASE_PATH=/tmp/b161eval.db python3 tests/test_beta162_eval.py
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
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, _quiet_defender_attack_threat,
    classify_move)

check(PRECISION_VERSION >= 25,
      'PRECISION_VERSION nao regride (integracao sobe a versao)')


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


def helper_after(fen, uci, mover_is_white=True):
    board = chess.Board(fen)
    board.push_uci(uci)
    return _quiet_defender_attack_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Desvio ganha material ------------------------------------------
# Cavalo h5-f4 ataca o bispo e6, defensor unico do peao d5
# atacado pelo cavalo c3; o peao g6 cobre a fuga f7 que ainda
# defenderia o peao.
FEN_MAIN = '6k1/3p4/4b1P1/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1'
board = chess.Board(FEN_MAIN)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'h5f4'
      and ev['candidates'][0]['cp'] == 520
      and ev['mate'] is None,
      'cavalo que ataca o defensor e o topo acima do material')
check(helper_after(FEN_MAIN, 'h5f4'),
      'helper: ataque ao defensor dispara')
ctx = context_of(board, 'h5f4')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'atacar o defensor nao sai mais como lance comum')
ctx = context_of(board, 'b2b3')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o desvio mostra a perda')
# Espelho das pretas: cavalo h4-f5 ataca o bispo e3 defensor do
# peao d4.
board_black = chess.Board(FEN_MAIN).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'h4f5'
      and ev['candidates'][0]['cp'] == -520 and ev['mate'] is None,
      'espelho pretas: cavalo ataca o defensor do peao')

# --- Controle: ameaca paravel nao infla -----------------------------
# Sem o peao g6 o bispo foge para f7 ainda defendendo o peao d5:
# o gatilho dispara para precificar, mas o lance vale so o
# material parado.
FEN_FLEE = '6k1/3p4/4b3/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_FLEE))
check(ev['cp'] == 410
      and candidate_cp(ev, 'h5f4') in (None, 410),
      'defensor que foge defendendo nao infla a posicao')
check(helper_after(FEN_FLEE, 'h5f4'),
      'helper: ameaca paravel dispara para precificar')
# Segundo defensor do alvo (peao c6): sair com o bispo nao
# abandona o peao e o gatilho nem dispara.
FEN_SECOND = '6k1/3p4/2p1b1P1/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_SECOND))
check(ev['cp'] == 410
      and candidate_cp(ev, 'h5f4') in (None, 410),
      'segundo defensor nao infla a posicao')
check(not helper_after(FEN_SECOND, 'h5f4'),
      'helper: alvo ainda defendido nao dispara')

# --- Estrutura incompleta nao dispara -------------------------------
# Ataque ao defensor preexistente (bispo h3 ja atacava e6 e so
# desliza para g4): nao e ameaca nova do candidato.
check(not helper_after(
          '6k1/3p4/4b1P1/3p4/3P4/2N2P1B/1P6/6K1 w - - 0 1', 'h3g4'),
      'helper: ataque preexistente nao dispara')
# Peca movida pendurada sem defesa (peao g5 ataca f4): cai na
# resposta e o desvio nao consome tempo.
check(not helper_after(
          '6k1/3p4/4b1P1/3p2pN/3P4/2N5/1P5P/6K1 w - - 0 1', 'h5f4'),
      'helper: peca movida pendurada nao dispara')
# Defensor cravado no rei (torre e1 crava o bispo e6 no rei e8)
# nao defendia o peao de verdade.
check(not helper_after(
          '4k3/3p4/4b1P1/3p3N/3P4/2N5/1P5P/4RK2 w - - 0 1', 'h5f4'),
      'helper: defensor cravado nao dispara')
# Atacante do alvo cravado (bispo b4 crava o cavalo c3 no rei
# e1) nao captura o peao se o defensor sair.
check(not helper_after(
          '6k1/3p4/4b1P1/3p3N/1b1P4/2N5/1P5P/4K3 w - - 0 1', 'h5f4'),
      'helper: atacante do alvo cravado nao dispara')
# Peca movida cravada fora da linha (torre f8 crava o cavalo f4
# no rei f1) nao captura o defensor.
check(not helper_after(
          '5rk1/3p4/4b1P1/3p3N/3P4/2N5/1P5P/5K2 w - - 0 1', 'h5f4'),
      'helper: peca movida cravada nao dispara')
# Lance quieto que nao ataca defensor nenhum.
check(not helper_after(FEN_MAIN, 'b2b3'),
      'helper: lance sem ataque ao defensor nao dispara')
# En passant que pousa atacando o defensor (peao d6 ataca o
# cavalo e7, defensor unico do peao f5 atacado pelo cavalo g3)
# e promocao a cavalo atacando o defensor disparam.
check(helper_after(
          '6k1/2p1n3/8/2PpPp2/5P2/6N1/1P5P/6K1 w - d6 0 1', 'e5d6'),
      'helper: en passant atacando o defensor dispara')
check(helper_after(
          'k7/4p1PP/5n2/3p4/3P4/2N5/1P6/6K1 w - - 0 1', 'g7g8n'),
      'helper: promocao atacando o defensor dispara')

# --- Borda: rei, vez, roque e dado podre ----------------------------
check(not helper_after(
          '8/3p4/4b1P1/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1', 'h5f4'),
      'helper: sem rei adversario nao dispara')
check(not helper_after(
          '6k1/3p4/4b1P1/3p3N/3P4/2N5/1P5P/8 w - - 0 1', 'h5f4'),
      'helper: sem rei de quem moveu nao dispara')
board = chess.Board('8/3p4/4b1P1/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque ja e precificado por respostas: nao duplica.
board = chess.Board('8/3p4/4b1k1/3p3N/3P4/2N5/1P5P/6K1 w - - 0 1')
board.push_uci('h5f4')
check(board.is_check()
      and not _quiet_defender_attack_threat(
          board, True, chess.Move.from_uci('h5f4')),
      'helper: xeque nao e ameaca silenciosa')
check(not helper_after(
          '8/B4k2/r7/2q5/3p4/8/8/R3K2R w KQ - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_MAIN)
board.push_uci('h5f4')
check(not _quiet_defender_attack_threat(
          board, True, chess.Move(chess.F4, chess.F4)),
      'helper: lance podre sem sair da casa nao dispara')
check(not _quiet_defender_attack_threat(
          board, True, chess.Move.from_uci('f4e6')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_defender_attack_threat(
          board, True, chess.Move.from_uci('h5f4')),
      'helper: vez errada nao dispara')
check(not _quiet_defender_attack_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
calls = []
real_threat = analysis._quiet_defender_attack_threat
try:
    analysis._quiet_defender_attack_threat = (
        lambda *args, **kwargs: calls.append(1) or True)
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_defender_attack_threat = real_threat
check(len(calls) == 2,
      'teto proprio precifica no maximo 2 ataques ao defensor')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta162_eval: tudo verde')
