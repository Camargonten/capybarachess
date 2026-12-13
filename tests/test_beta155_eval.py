"""Beta 155 (frente avaliacao/minerais): ataque descoberto
silencioso com perna de peao precificado por respostas na
heuristica sem motor.

Reproduzido antes: Ne4-f6 saia da coluna da torre descobrindo
ataque a dama de e8 e atacando o peao indefeso de h7, mas valia
o material parado (-180) e nem entrava nos candidatos. A
heuristica so precificava ameaca silenciosa de garfo (Beta 149),
cravada (Beta 150), espeto (Beta 151), promocao na setima
(Beta 152), peca encurralada (Beta 153) e mate em 1 (Beta 154);
o garfo exclui peao como alvo, entao o descoberto duplo com
perna de peao ficava sem preco. Agora ele e precificado pela
pior resposta legal, com teto proprio de 2 por posicao.
Descoberto simples segue sem preco (o alvo foge da linha) e
descoberto duplo so de pecas ja era o garfo. Ameaca paravel
(dama foge defendendo o peao) nao infla.
DATABASE_PATH=/tmp/b155eval.db python3 tests/test_beta155_eval.py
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
    _position_features, _quiet_discovered_threat,
    _quiet_fork_threat, classify_move)

check(PRECISION_VERSION == 88,
      'PRECISION_VERSION 20 invalida cache da heuristica antiga')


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
    return _quiet_discovered_threat(
        board, mover_is_white, chess.Move.from_uci(uci))


# --- Descoberto duplo com perna de peao ganha o peao ----------------
# Bispo f8 bloqueia a fuga Qh8 defendendo h7 e o peao f7 bloqueia
# a defesa pela setima fileira: a dama salva-se e o peao cai.
FEN_DISC = 'k3qb2/5p1p/8/8/3BN3/2P5/5K2/4R3 w - - 0 1'
board = chess.Board(FEN_DISC)
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before,
      'heuristica nao altera o tabuleiro (push/pop balanceados)')
check(ev['candidates'][0]['uci'] == 'e4f6'
      and ev['candidates'][0]['cp'] == -80 and ev['mate'] is None,
      'cavalo que descobre a torre na dama e ataca o peao e o topo')
check(helper_after(FEN_DISC, 'e4f6'),
      'helper: descoberto dama + peao dispara')
ctx = context_of(board, 'e4f6')
check(ctx.rank == 1 and ctx.loss == 0
      and classify_move(ctx) in ('melhor', 'excelente', 'brilhante',
                                 'super_brilhante'),
      'ataque descoberto nao sai mais como lance comum')
ctx = context_of(board, 'e1a1')
check(ctx.loss > 0
      and classify_move(ctx) not in ('melhor', 'excelente'),
      'ignorar o descoberto mostra a perda')
# Espelho das pretas: Ne5-f3 descobre a torre na dama e ataca h2.
board_black = chess.Board(FEN_DISC).mirror()
ev = _heuristic_evaluation(board_black)
check(ev['candidates'][0]['uci'] == 'e5f3'
      and ev['candidates'][0]['cp'] == 80 and ev['mate'] is None,
      'espelho pretas: cavalo descobre a torre e ataca o peao')

# --- Variantes do gatilho -------------------------------------------
# Perna descoberta e o peao: torre descobre ataque ao peao e7 e o
# cavalo ataca a dama g8 (o garfo so contava a dama).
check(helper_after('k5q1/4p2p/8/8/4N3/8/6PP/4RK2 w - - 0 1',
                   'e4f6'),
      'helper: descoberto peao + dama dispara')
# Origem na borda: cavalo sai da coluna a descobrindo a torre na
# dama e atacando o peao e6.
check(helper_after('q6k/8/4p3/8/N7/8/8/R4K2 w - - 0 1', 'a4c5'),
      'helper: descoberto com origem na borda dispara')
# Descoberto simples, sem segunda perna: o alvo foge, sem preco.
check(not helper_after(FEN_DISC, 'e4d2'),
      'helper: descoberto simples nao dispara')
# Descoberto duplo so de pecas ja e o garfo da Beta 149: o helper
# novo nao duplica e o garfo continua disparando.
board = chess.Board('k3qb2/5p1r/8/8/3BN3/2P5/5K2/4R3 w - - 0 1')
board.push_uci('e4f6')
check(not _quiet_discovered_threat(
          board, True, chess.Move.from_uci('e4f6'))
      and _quiet_fork_threat(board, True),
      'helper: descoberto so de pecas fica com o garfo')

# --- Controle: ameaca paravel nao infla -----------------------------
# Sem bispo f8, Qh8 foge defendendo o peao h7: o gatilho dispara
# para precificar, mas o valor fica no material parado (150).
FEN_PARRY = 'k3q3/5p1p/8/8/3BN3/2P5/5K2/4R3 w - - 0 1'
ev = _heuristic_evaluation(chess.Board(FEN_PARRY))
check(ev['cp'] == 150 and candidate_cp(ev, 'e4f6') in (None, 150),
      'ameaca paravel nao infla a posicao')
check(helper_after(FEN_PARRY, 'e4f6'),
      'helper: ameaca paravel dispara para precificar')

# --- SEE: alvo defendido sem ganho nao dispara ----------------------
# Peao h7 defendido pelo bispo g8 (e o bispo, pela dama): capturar
# qualquer um perde o cavalo, entao nao ha segunda perna.
check(not helper_after(
          'k3q1b1/5p1p/8/8/3BN3/2P5/5K2/4R3 w - - 0 1', 'e4f6'),
      'helper: peao defendido nao e segunda perna')
# Deslizante cara demais: dama atras do cavalo atacando torre
# defendida pela dama nao ganha a troca, mesmo com peao atacado
# (Beta 199: com o rei defendendo, o cavalo defende a casa e a
# recaptura do rei e ilegal — SEE nova dispara; aqui a dama
# recaptura de verdade e o controle segue sem disparo).
check(not helper_after(
          'k2qr3/7p/8/8/4N3/8/6PP/4QK2 w - - 0 1', 'e4f6'),
      'helper: descoberto sem ganho SEE nao dispara')
# Deslizante cravada fora da linha da cravada nao captura o alvo.
check(not helper_after(
          'k3qb2/5p1p/8/8/3BN3/2P5/8/K3R2r w - - 0 1', 'e4f6'),
      'helper: torre cravada na fileira nao descobre ameaca')
# Peca movida cravada nao captura a segunda perna fora da linha.
check(not helper_after(
          'k3qb2/5pb1/8/7p/3KN3/2P5/8/4R3 w - - 0 1', 'e4f6'),
      'helper: cavalo cravado nao e segunda perna')

# --- Borda: rei, vez, roque e dado podre ----------------------------
# Sem rei adversario a heuristica segue devolvendo candidatos.
board = chess.Board('4qb2/5p1p/8/8/3BN3/2P5/5K2/4R3 w - - 0 1')
fen_before = board.fen()
ev = _heuristic_evaluation(board)
check(board.fen() == fen_before and ev['candidates'],
      'posicao sem rei adversario nao quebra a heuristica')
# Xeque descoberto ja e precificado por respostas: nao duplica.
board = chess.Board('4k3/7p/8/8/3BN3/2P5/5K2/4R3 w - - 0 1')
board.push_uci('e4f6')
check(board.is_check()
      and not _quiet_discovered_threat(
          board, True, chess.Move.from_uci('e4f6')),
      'helper: xeque descoberto nao e ameaca silenciosa')
# Roque: rei como peca movida fica fora do gatilho.
check(not helper_after(
          'k3q3/5p1p/8/8/4N3/8/6PP/4K2R w K - 0 1', 'e1g1'),
      'helper: roque nao dispara')
board = chess.Board(FEN_DISC)
board.push_uci('e4f6')
check(not _quiet_discovered_threat(
          board, True, chess.Move.from_uci('e2e4')),
      'helper: lance podre sem peca no destino nao dispara')
check(not _quiet_discovered_threat(
          board, True, chess.Move.from_uci('e4f7')),
      'helper: peca do adversario no destino nao dispara')
board.turn = chess.WHITE
check(not _quiet_discovered_threat(
          board, True, chess.Move.from_uci('e4f6')),
      'helper: vez errada nao dispara')
check(not _quiet_discovered_threat(board, True, None),
      'helper: lance ausente nao dispara')

# --- Teto proprio: no maximo 2 precificacoes por posicao ------------
# Gatilho forcado em todo candidato da posicao inicial: o teto
# proprio do descoberto limita a precificacao a 2, mesmo com o
# teto comum livre.
priced = []
real_threat = analysis._quiet_discovered_threat
real_value = analysis._quiet_threat_value
try:
    analysis._quiet_discovered_threat = (
        lambda board_, mover_, move_: True)

    def counting_value(board_, mover_, material_cp_):
        priced.append(1)
        return material_cp_(board_), None

    analysis._quiet_threat_value = counting_value
    _heuristic_evaluation(chess.Board())
finally:
    analysis._quiet_discovered_threat = real_threat
    analysis._quiet_threat_value = real_value
check(len(priced) == 2,
      'teto proprio precifica no maximo 2 descobertos por posicao')

# --- Regressao: posicao inicial intacta -----------------------------
ev = _heuristic_evaluation(chess.Board())
check(all(c['cp'] == 0 for c in ev['candidates']),
      'posicao inicial segue empatada na heuristica')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', *errors, sep='\n- ')
    sys.exit(1)
print('test_beta155_eval: tudo verde')
