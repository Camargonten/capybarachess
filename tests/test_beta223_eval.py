"""Beta 223 (avaliacao/minerais): bateria fixa de benchmark.

Decisao de Gabriel em 2026-12-12 15:11 (foco novo das rodadas):
a avaliacao so ganha padrao novo quando um benchmark mostrar
erro real. Esta bateria e esse marco: posicoes conhecidas com
resultado esperado provavel pelas regras (mate em 1, dama
pendurada salva, recaptura obvia melhor lance, promocao,
afogamento, livro) avaliadas pela heuristica sem motor
(_heuristic_evaluation) — o caminho de fallback do prazo duro.

Limites documentados (comportamento atual travado de proposito;
quando uma rodada corrigir um deles, este teste deve ser
atualizado junto, com a evidencia da correcao):
- sacrificio em dois lances (Greek gift Bd3xh7+) vale so o
  SEE-lite (-130): sem preco do mate em 2 seguinte, o lance
  nao sobe na lista embora o Stockfish profundo avalie a
  posicao como vencida para quem sacrifica;
- garfo de cavalo em dama+torre vale o material parado quando
  o teto de ameacas precificadas da posicao ja foi consumido
  por candidatos anteriores na ordem legal (o gatilho isolado
  _quiet_fork_threat e True; o valor final nao).

A comparacao com Stockfish bem mais profundo roda offline em
tools/eval_benchmark.py (binario local, sem rede); esta bateria
nao depende de binario nenhum.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_eval.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _heuristic_evaluation, _quiet_fork_threat,
    book_info,
)

# Sem mudanca de heuristica nesta rodada: a versao de precisao
# fica em 87 (os caches de analise existentes seguem validos).
check(PRECISION_VERSION == 87, 'PRECISION_VERSION 87 (sem mudanca de padrao)')


def evaluation(fen):
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        return _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real


def candidate(fen, uci):
    ev = evaluation(fen)
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp'], cand['mate']
    return None


# --- mate em 1 provavel pelas regras --------------------------------
# Qxf7# (mate do pastor): dama toma f7 com bispo c4 cobrindo.
got = candidate(
    'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 1',
    'h5f7')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate em 1 Qxf7# reconhecido (mate=1): %r' % (got,))

# Mate de fileira: torre toma d8 e fecha o rei atras dos peoes.
got = candidate('6k1/5ppp/8/8/8/8/8/3R2K1 w - - 0 1', 'd1d8')
check(got is not None and got[1] == 1 and got[0] >= 9000,
      'mate em 1 de fileira reconhecido (mate=1): %r' % (got,))

# Mate em 2 provavel: Qd8+ Rxd8 (forcado) Rd8# — a
# precificacao por respostas do xeque enxerga o mate seguinte.
got = candidate('r5k1/5ppp/8/8/8/8/3Q4/3R2K1 w - - 0 1', 'd2d8')
check(got is not None and got[1] == 2 and got[0] >= 9000,
      'mate em 2 Qd8+ reconhecido (mate=2): %r' % (got,))

# --- dama pendurada: salvar vale material, perder vale -1220 -------
# Cavalo preto em f4 ataca a dama e2; qualquer fuga da dama
# mantem o material (pretas tem um cavalo a mais: -320).
fen_hang = 'rnbqkbnr/pppp1ppp/8/8/5n2/8/PPPPQPPP/RNB1KBNR w KQkq - 0 1'
ev = evaluation(fen_hang)
check(ev['candidates'] and ev['candidates'][0]['cp'] == -320,
      'dama pendurada: melhor lance salva a dama (cp -320, '
      'material): %r' % (ev['candidates'][:1],))
got = candidate(fen_hang, 'e2d1')
check(got == (-320, None),
      'fuga Qd1 vale o material (-320): %r' % (got,))

# --- recaptura obvia: melhor lance, sem mate, sem brilho inflado ---
# exd5 recapturando o peao que acabou de vir; material apos a
# recaptura: -220 (pretas tem peao a mais de estrutura da abertura).
fen_rec = 'rnbqkbnr/pppp1ppp/8/3p4/4P3/8/PPPP1PPP/RNBQKB1R w KQkq - 0 1'
ev = evaluation(fen_rec)
check(ev['candidates'] and ev['candidates'][0]['uci'] == 'e4d5'
      and ev['candidates'][0]['mate'] is None,
      'recaptura obvia exd5 e o melhor lance, sem mate inventado: '
      '%r' % (ev['candidates'][:1],))

# --- captura de torre e promocao: material exato --------------------
got = candidate('4k3/8/8/3r4/4P3/8/8/4K3 w - - 0 1', 'e4d5')
check(got == (100, None),
      'peao toma torre e fica so o peao (cp 100): %r' % (got,))
got = candidate('8/P7/8/8/8/8/k6K/8 w - - 0 1', 'a7a8q')
check(got == (900, None),
      'promocao a8=D vale a dama (cp 900): %r' % (got,))

# --- afogamento: empate terminal vale 0 ------------------------------
board = chess.Board('7k/5Q2/6K1/8/8/8/8/8 b - - 0 1')
check(board.is_stalemate(), 'posicao de afogamento conferida')
ev = _heuristic_evaluation(board)
check(ev['cp'] == 0 and ev['mate'] is None,
      'afogamento vale empate (cp 0): %r' % ((ev['cp'], ev['mate']),))

# --- livro: inicial e Morphy reconhecidos ---------------------------
check(book_info(chess.Board()) is not None,
      'posicao inicial reconhecida pelo livro')
board = chess.Board()
for uci in ('e2e4', 'e7e5', 'g1f3', 'b8c6', 'f1b5', 'a7a6'):
    board.push_uci(uci)
info = book_info(board)
check(info is not None and info.get('eco') == 'C70',
      'Ruy Lopez Morphy (C70) reconhecido: %r' % (info,))

# --- limites documentados (comportamento atual, travado) ------------
# Greek gift: Bd3xh7+ sacrifica o bispo pelo peao; sem o
# preco do mate em 2 seguinte (Ng5+ e Qh5#), o lance vale so
# o SEE-lite. O Stockfish profundo avalia a posicao como
# vencida para as brancas (+668 na referencia da Beta 223).
fen_gift = 'r1bqk2r/pppp1ppp/2n2n2/2b1P3/3P4/3B1N2/PPP2PPP/RNBQK2R w KQkq - 0 1'
got = candidate(fen_gift, 'd3h7')
check(got == (-130, None),
      'LIMITE sacrificio Bd3xh7 so no SEE-lite (-130): %r' % (got,))

# Garfo de cavalo em dama+torre: o gatilho isolado dispara,
# mas o teto de ameacas da posicao pode consumir o preco.
fen_fork = '3q1rk1/8/8/8/3N4/8/8/4K3 w - - 0 1'
board = chess.Board(fen_fork)
board.push_uci('d4e6')
check(_quiet_fork_threat(board, True),
      'gatilho de garfo silencioso dispara isolado (Ne6)')
got = candidate(fen_fork, 'd4e6')
check(got == (-1080, None),
      'LIMITE garfo sob o teto vale o material parado (-1080): '
      '%r' % (got,))

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\nbateria Beta 223 ok')
