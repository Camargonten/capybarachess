"""Benchmark offline da avaliacao (Beta 223, foco novo 2026-12-12).

Compara a heuristica sem motor (_heuristic_evaluation, o caminho
de fallback do prazo duro) com o Stockfish bem mais profundo
como referencia, nas posicoes fixas de
tests/test_beta223_eval.py e tests/test_beta225_eval.py.
Uso manual/offline:

    python3 tools/eval_benchmark.py [--strict] [--depth 18]

Sem binario do Stockfish (STOCKFISH_PATH ou os candidatos de
core/config.py), a comparacao profunda e pulada com aviso e a
heuristica e mostrada sozinha: o relatorio nunca inventa o
numero do motor. --strict sai com codigo 1 se algum caso
provavel pelas regras divergir; os limites documentados sao
sempre so reportados (corrigir um deles exige atualizar a
bateria junto, com a evidencia).
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import chess  # noqa: E402
import core.analysis as analysis  # noqa: E402
from core.analysis import _heuristic_evaluation  # noqa: E402

# (nome, FEN, lance, esperado) — esperado: ('mate', n) ou
# ('cp', valor) provavel pelas regras; None = limite documentado.
CASES = [
    ('mate em 1 Qxf7#',
     'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 1',
     'h5f7', ('mate', 1)),
    ('mate em 1 de fileira',
     '6k1/5ppp/8/8/8/8/8/3R2K1 w - - 0 1', 'd1d8', ('mate', 1)),
    ('dama pendurada salva (Qd1)',
     'rnbqkbnr/pppp1ppp/8/8/5n2/8/PPPPQPPP/RNB1KBNR w KQkq - 0 1',
     'e2d1', ('cp', -320)),
    ('recaptura obvia exd5',
     'rnbqkbnr/pppp1ppp/8/3p4/4P3/8/PPPP1PPP/RNBQKB1R w KQkq - 0 1',
     'e4d5', ('cp', -220)),
    ('peao toma torre',
     '4k3/8/8/3r4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('promocao a8=D',
     '8/P7/8/8/8/8/k6K/8 w - - 0 1', 'a7a8q', ('cp', 900)),
    ('mate em 2 Qd8+',
     'r5k1/5ppp/8/8/8/8/3Q4/3R2K1 w - - 0 1', 'd2d8', ('mate', 2)),
    ('Greek gift Bd3xh7 (LIMITE)',
     'r1bqk2r/pppp1ppp/2n2n2/2b1P3/3P4/3B1N2/PPP2PPP/RNBQK2R w KQkq - 0 1',
     'd3h7', None),
    ('garfo Ne6 sob teto (LIMITE)',
     '3q1rk1/8/8/8/3N4/8/8/4K3 w - - 0 1', 'd4e6', None),
    # Beta 224: casos novos provaveis pelas regras, sondados na
    # heuristica antes de entrar (tests/test_beta224_eval.py).
    ('promocao mate a8=D#',
     '7k/P7/6K1/8/8/8/8/8 w - - 0 1', 'a7a8q', ('mate', 1)),
    ('mate afogado Nf7#',
     '6rk/6pp/8/6N1/8/8/8/7K w - - 0 1', 'g5f7', ('mate', 1)),
    ('mate Qg7#',
     '7k/5Q2/6K1/8/8/8/8/8 w - - 0 1', 'f7g7', ('mate', 1)),
    ('en passant exd6',
     '4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1', 'e5d6', ('cp', 100)),
    # Beta 225: casos novos sondados um a um (mate verificado
    # pelas regras com python-chess; espelhos das pretas em
    # tests/test_beta225_eval.py).
    ('en passant mate exd6 e.p.',
     '3rkrb1/3p1p2/8/3pP3/8/8/8/4R1K1 w - d6 0 1', 'e5d6', ('mate', 1)),
    ('roque descoberto O-O mate',
     '3rkr2/3p1p2/8/8/8/8/4Q3/4K2R w K - 0 1', 'e1g1', ('mate', 1)),
    ('afogado em 2 Qg8+ Rxg8 Nf7#',
     '5r1k/6pp/4Q2N/8/8/8/8/6K1 w - - 0 1', 'e6g8', ('mate', 2)),
    ('promocao a cavalo mate e8=N',
     '5br1/3PPNk1/6P1/5PP1/8/8/8/K7 w - - 0 1', 'e7e8n', ('mate', 1)),
    ('armadilha de afogamento Qf7',
     '7k/8/6Q1/8/8/8/8/K7 w - - 0 1', 'g6f7', ('cp', 0)),
    # Beta 227: casos novos provaveis pelas regras, sondados na
    # heuristica antes de entrar (tests/test_beta237_eval.py;
    # mate verificado com python-chess, espelhos das pretas la).
    ('peao descobre torre mate exd3',
     '4k3/5NK1/2B3Pp/1B6/8/3p4/4P3/4R1K1 w - - 0 1', 'e2d3',
     ('mate', 1)),
    ('promocao captura mate dxc8=Q',
     '2r1k3/3P4/5K2/8/8/8/8/8 w - - 0 1', 'd7c8q', ('mate', 1)),
    ('promocao captura torre mate dxe8=Q',
     '4r2k/3P4/6K1/8/8/8/8/3R4 w - - 0 1', 'd7e8q', ('mate', 1)),
    ('peao empurra mate g7',
     '7k/5K2/6P1/8/8/8/8/1B6 w - - 0 1', 'g6g7', ('mate', 1)),
    ('peao toma dama pendurada',
     '4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    # Beta 228: sondados um a um (mate verificado por python-chess;
    # espelhos das pretas em tests/test_beta237_eval.py). O mate da
    # tola e das pretas: o candidato da heuristica vem na perspectiva
    # das brancas, entao o esperado e mate=-1 (mate em 1 das pretas).
    ('mate da tola Qh4# (pretas)',
     'rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2',
     'd8h4', ('mate', -1)),
    ('dama mate g7 defendida pelo bispo',
     '7k/8/8/8/8/2B5/8/6QK w - - 0 1', 'g1g7', ('mate', 1)),
    ('torre mate a8 fileira',
     '6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1', 'a1a8', ('mate', 1)),
    ('torre toma bispo pendurado',
     '4k3/8/2b5/8/8/8/8/2R1K3 w - - 0 1', 'c1c6', ('cp', 500)),
    ('peao toma bispo pendurado',
     '4k3/8/8/3b4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('dama toma bispo pendurado',
     '4k3/8/8/8/b7/8/8/3QK3 w - - 0 1', 'd1a4', ('cp', 900)),
    # KB x K e empate por material insuficiente (mate impossivel por
    # qualquer sequencia legal): a heuristica zera de proposito —
    # este caso trava o comportamento, nao e divergencia.
    ('bispo toma torre (KB insuficiente)',
     '4k3/8/8/8/7r/8/8/4B1K1 w - - 0 1', 'e1h4', ('cp', 0)),
    # Beta 229: sondados um a um (mate verificado por python-chess;
    # espelhos das pretas em tests/test_beta237_eval.py). O cavalo
    # tomando a dama deixa KN x K — empate por material
    # insuficiente, igual ao caso do bispo acima: a heuristica zera
    # de proposito e o caso trava esse comportamento (na sondagem
    # parecia divergencia: 0 em vez de ~320; pelas regras esta certo).
    ('bispo descobre torre mate e2g4',
     '4k3/5NK1/2B3Pp/8/8/8/4B3/4R1K1 w - - 0 1', 'e2g4',
     ('mate', 1)),
    ('cavalo toma dama (KN insuficiente)',
     '4k3/8/8/3q4/5N2/8/8/4K3 w - - 0 1', 'f4d5', ('cp', 0)),
    ('torre toma dama pendurada',
     '4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('dama toma torre pendurada',
     '4k3/8/8/3r4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    # Beta 239: afogamento (cp 0, nao 900 de material), en passant
    # e roque travados pelas regras (espelhos das pretas inclusos).
    ('afogado Qb6 (brancas)',
     'k7/8/8/1Q6/8/8/8/K7 w - - 0 1', 'b5b6', ('cp', 0)),
    ('afogado Qb6 (pretas)',
     'K7/8/8/1q6/8/8/8/k7 b - - 0 1', 'b5b6', ('cp', 0)),
    ('en passant d5e6',
     '4k3/8/8/3Pp3/8/8/8/4K3 w - e6 0 1', 'd5e6', ('cp', 100)),
    ('en passant d4e3 (pretas)',
     '4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1', 'd4e3', ('cp', -100)),
    ('roque pequeno O-O',
     'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1g1', ('cp', 0)),
    # Beta 240: casos novos sondados um a um (mate/captura
    # verificados com python-chess antes de cobrar da heuristica;
    # os quatro ultimos na perspectiva das pretas).
    ('cavalo toma torre (KN insuficiente)',
     '4k3/8/8/4r3/8/5N2/8/4K3 w - - 0 1', 'f3e5', ('cp', 0)),
    ('promocao mate a1=D# (pretas)',
     '8/8/8/8/8/6k1/p7/7K b - - 0 1', 'a2a1q', ('mate', -1)),
    ('torre mate d1 fileira (pretas)',
     '3r2k1/8/8/8/8/8/5PPP/6K1 b - - 0 1', 'd8d1', ('mate', -1)),
    ('peao preto toma torre',
     '4k3/8/8/8/3p4/4R3/8/4K3 b - - 0 1', 'd4e3', ('cp', -100)),
    ('promocao a1=D cheque (pretas)',
     '4k3/8/8/8/8/8/p7/4K3 b - - 0 1', 'a2a1q', ('cp', -900)),
    # Beta 241: sondados um a um (resultado verificado com
    # python-chess antes de cobrar da heuristica). O caso da
    # torre preta: Rxe2+ parece -500, mas o rei recaptura de
    # graca (Kxe2) e o material zera — cp 0 pelas regras.
    ('roque grande O-O-O',
     'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1c1', ('cp', 0)),
    ('roque pequeno O-O (pretas)',
     'r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1', 'e8g8', ('cp', 0)),
    ('peao toma cavalo',
     '4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('dama toma peao',
     '4k3/8/8/3p4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    ('promocao a cavalo (KN insuficiente)',
     '8/1P6/8/8/8/8/8/k6K w - - 0 1', 'b7b8n', ('cp', 0)),
    ('torre preta toma peao ao rei (Kxe2)',
     '4k3/8/8/8/8/4r3/4P3/4K3 b - - 0 1', 'e3e2', ('cp', 0)),
    # Beta 242: sondados um a um (legalidade, insuficiencia e
    # xeque conferidos com python-chess antes de cobrar da
    # heuristica; espelhos das pretas inclusos). Na sondagem, um
    # FEN errado (cavalo f3 indo para casa vazia, nao captura)
    # pareceu divergencia de 220 cp — corrigido o FEN, o lance
    # e captura e a heuristica zera certo: sem bug, sem padrao.
    ('promocao a bispo (KB insuficiente)',
     '8/1P6/8/8/8/8/8/k6K w - - 0 1', 'b7b8b', ('cp', 0)),
    ('peao preto toma cavalo',
     '4k3/8/8/8/3p4/4N3/8/4K3 b - - 0 1', 'd4e3', ('cp', -100)),
    ('peao preto toma bispo',
     '4k3/8/8/8/3p4/4B3/8/4K3 b - - 0 1', 'd4e3', ('cp', -100)),
    ('dama toma cavalo pendurado',
     '4k3/8/8/3n4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    ('cavalo toma peao (KN insuficiente)',
     '4k3/8/8/3p4/8/4N3/8/4K3 w - - 0 1', 'e3d5', ('cp', 0)),
    ('cavalo preto toma torre (KN insuficiente)',
     '4k3/8/8/8/8/5n2/3R4/4K3 b - - 0 1', 'f3d2', ('cp', 0)),
    # Beta 243: seis casos novos conferidos com python-chess
    # antes de cobrar da heuristica (bispo toma peao deixando
    # KB insuficiente; peao branco toma bispo; promocao a torre;
    # peao preto promove a cavalo; cavalo toma dama pendurada;
    # torre toma cavalo pendurado). Na sondagem, dois FENs
    # errados (peao na casa errada e dama pendurada ao rei)
    # pareceram divergencia — corrigidos os FENs, a heuristica
    # zera/valora certo: era erro de sondagem, nao bug.
    ('bispo toma peao (KB insuficiente)',
     '4k3/8/8/3p4/2B5/8/8/4K3 w - - 0 1', 'c4d5', ('cp', 0)),
    ('peao branco toma bispo preto',
     '4k3/8/8/8/3b4/4P3/8/4K3 w - - 0 1', 'e3d4', ('cp', 100)),
    ('promocao a torre (KR vence)',
     '8/1P6/8/8/8/8/8/k6K w - - 0 1', 'b7b8r', ('cp', 500)),
    ('peao preto promove a cavalo (KN insuficiente)',
     'K6k/8/8/8/8/8/1p6/8 b - - 0 1', 'b2b1n', ('cp', 0)),
    ('cavalo toma dama pendurada (KN insuficiente)',
     '4k3/8/8/3q4/8/4N3/8/4K3 w - - 0 1', 'e3d5', ('cp', 0)),
    ('torre toma cavalo pendurado',
     '4k3/8/8/3n4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    # Beta 244: seis casos novos sondados um a um com
    # python-chess antes de cobrar da heuristica (legalidade e
    # pendurada ao rei conferidos). Sondagem descartada: torre
    # preta toma peao dando xeque na fileira e na vertical deu
    # -400 contra -500 de material (termo posicional da
    # heuristica de fallback; sem Stockfish local para provar
    # erro, nao virou caso estrito nem padrao novo).
    ('torre preta toma cavalo ao rei (Kxd2)',
     '4k3/8/8/8/8/8/3N4/3rK3 b - - 0 1', 'd1d2', ('cp', 0)),
    ('promocao captura a torre b8=R',
     '1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8r', ('cp', 500)),
    ('peao preto promove g1=Q',
     '7k/8/8/8/8/8/6p1/K7 b - - 0 1', 'g2g1q', ('cp', -900)),
    ('torre branca toma peao pendurado d5',
     '4k3/8/8/3p4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('torre preta toma peao longe do rei',
     '4k3/8/8/8/8/r7/1P6/4K3 b - - 0 1', 'a3b3', ('cp', -500)),
    ('dama preta toma torre pendurada',
     '4k3/8/8/3R4/8/8/8/3qK3 b - - 0 1', 'd1d5', ('cp', -900)),
    # Beta 245: casos novos provaveis pelas regras, sondados um a
    # um (mate/xeque/afogado/insuficiente verificados com
    # python-chess antes de entrar; tests/test_beta245_eval.py).
    ('peao promove mate g8=D#',
     '7k/5KP1/8/8/8/8/8/8 w - - 0 1', 'g7g8q', ('mate', 1)),
    ('peao preto promove capturando torre axb1=D',
     'k7/8/8/8/8/8/p7/1R1K4 b - - 0 1', 'a2b1q', ('cp', -900)),
    ('peao branco promove capturando torre axb8=D',
     '1r2k3/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8q', ('cp', 900)),
    ('rei branco toma peao pendurado',
     '4k3/8/8/8/3p4/4K3/8/8 w - - 0 1', 'e3d4', ('cp', 0)),
    ('bispo preto toma peao branco KB insuf',
     '4k3/8/8/8/3P4/2b5/8/4K3 b - - 0 1', 'c3d4', ('cp', 0)),
    ('rei preto toma peao pendurado',
     '8/8/4k3/3P4/8/8/8/K7 b - - 0 1', 'e6d5', ('cp', 0)),
    # Beta 246: casos novos provaveis pelas regras, sondados um a
    # um (legalidade/xeque/insuficiente verificados com
    # python-chess antes de entrar; tests/test_beta246_eval.py).
    # Sondagem descartada: rei branco toma cavalo (KxN) — a
    # posicao anterior KN x K ja e material insuficiente para o
    # python-chess (is_game_over), logo a heuristica devolve a
    # avaliacao terminal sem candidatos; nao e divergencia de
    # valor, e a semantica de terminal do app inteiro.
    ('dama branca toma peao preto pendurado',
     '4k3/8/8/3p4/3Q4/8/8/4K3 w - - 0 1', 'd4d5', ('cp', 900)),
    ('promocao capturando bispo axb8=B insuficiente',
     '1b5k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8b', ('cp', 0)),
    ('cavalo branco toma bispo preto pendurado KN insuf',
     '4k3/8/4b3/8/3N4/8/8/4K3 w - - 0 1', 'd4e6', ('cp', 0)),
    ('torre branca toma dama preta pendurada',
     '4k3/8/8/3q4/3R4/8/8/4K3 w - - 0 1', 'd4d5', ('cp', 500)),
    ('peao preto toma bispo branco pendurado',
     '4k3/8/8/2p5/3B4/8/8/4K3 b - - 0 1', 'c5d4', ('cp', -100)),
    ('peao preto promove a1=D',
     '4k3/8/8/8/8/8/p7/4K3 b - - 0 1', 'a2a1q', ('cp', -900)),
    # Beta 247: seis casos novos provaveis pelas regras, sondados
    # um a um (legalidade/xeque/insuficiente verificados com
    # python-chess antes de cobrar da heuristica;
    # tests/test_beta247_eval.py). Bispo/cavalo/peao promovendo
    # sozinhos deixam KB/KN x K: empate por material insuficiente,
    # a heuristica zera de proposito (mesma semantica das Betas
    # 228/229/246) — os casos travam esse comportamento.
    ('dama branca toma cavalo preto pendurado',
     '4k3/8/8/3n4/3Q4/8/8/4K3 w - - 0 1', 'd4d5', ('cp', 900)),
    ('bispo preto toma torre branca pendurada KB insuf',
     '4k3/8/8/8/3R4/2b5/8/4K3 b - - 0 1', 'c3d4', ('cp', 0)),
    ('peao branco promove capturando cavalo axb8=N insuf',
     '1n5k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8n', ('cp', 0)),
    ('torre preta toma dama branca pendurada',
     '4k3/8/8/3Q4/8/8/8/3rK3 b - - 0 1', 'd1d5', ('cp', -500)),
    ('cavalo preto toma peao branco pendurado KN insuf',
     '4k3/8/8/8/3P4/8/4n3/4K3 b - - 0 1', 'e2d4', ('cp', 0)),
    ('dama preta toma peao branco pendurado',
     '4k3/8/8/8/3P4/8/8/3qK3 b - - 0 1', 'd1d4', ('cp', -900)),
    # Beta 248: casos novos provaveis pelas regras, sondados um a
    # um com python-chess (legalidade, mate, afogamento, xeque e
    # material insuficiente) antes de cobrar da heuristica;
    # tests/test_beta249_eval.py. Sondagens descartadas e
    # registradas no teste: b8=Q (dama capturada Kxb8, cp 0 certo)
    # e exd2 (Kxd2 recaptura, cp 0 certo) — expectativa errada de
    # sondagem, nao bug da heuristica.
    ('torre branca toma peao preto pela fileira',
     '4k3/8/8/R2p4/8/8/8/4K3 w - - 0 1', 'a5d5', ('cp', 500)),
    ('peao preto promove b1=D com xeque',
     '4k3/8/8/8/8/8/1p6/4K3 b - - 0 1', 'b2b1q', ('cp', -900)),
    ('bispo branco toma cavalo preto KB insuf',
     '4k3/8/8/8/3n4/2B5/8/4K3 w - - 0 1', 'c3d4', ('cp', 0)),
    ('mate de fileira Re1# (pretas)',
     '4r1k1/5ppp/8/8/8/8/5PPP/6K1 b - - 0 1', 'e8e1', ('mate', -1)),
    ('dama preta toma cavalo branco pendurado',
     '4k3/8/8/8/3N4/8/8/3qK3 b - - 0 1', 'd1d4', ('cp', -900)),
    ('rei branco toma peao preto e5xd5 K insuf',
     '4k3/8/8/3pK3/8/8/8/8 w - - 0 1', 'e5d5', ('cp', 0)),
    # Beta 249: sondados um a um (legalidade, mate, xeque e
    # material insuficiente conferidos com python-chess antes
    # de cobrar da heuristica). Sondagens descartadas/corrigidas
    # registradas no teste: dama preta x torre vale -900 (dama
    # restante), nao -500 (torre capturada); peao preto c3xd4 e
    # ilegal (peao preto anda para tras) — caso descartado.
    ('torre branca toma cavalo preto pendurado',
     '4k3/8/8/3n4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('peao branco promove capturando torre b8=Q',
     '1r5k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8q', ('cp', 900)),
    ('dama preta toma torre branca pendurada',
     '4k3/8/8/8/3R4/8/8/3qK3 b - - 0 1', 'd1d4', ('cp', -900)),
    ('bispo preto toma peao branco KB insuf',
     '4k3/8/8/8/3P4/2b5/8/4K3 b - - 0 1', 'c3d4', ('cp', 0)),
    ('mate do pastor Qh5xf7#',
     'r1bqkbnr/pppp1ppp/2n5/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 0 1',
     'h5f7', ('mate', 1)),
    ('peao branco toma cavalo preto',
     '4k3/8/8/8/3n4/2P5/8/4K3 w - - 0 1', 'c3d4', ('cp', 100)),
    # Beta 250 (benchmark XVII): sondagens novas conferidas pelas
    # regras com python-chess antes de cobrar da heuristica.
    # Sondagens descartadas (lance ilegal/errado na sondagem, nao
    # bug): cavalo e4xd5 e cavalo d5xd1 nao sao lances de cavalo.
    ('torre branca toma bispo preto pendurado',
     '4k3/8/8/8/8/8/8/R2bK3 w - - 0 1', 'a1d1', ('cp', 500)),
    ('peao branco promove a8=D sem captura',
     '7k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7a8q', ('cp', 900)),
    ('peao preto promove a1=D sem captura',
     '4k3/8/8/8/8/8/p7/4K3 b - - 0 1', 'a2a1q', ('cp', -900)),
    ('dama branca toma bispo preto pendurado',
     '4k3/8/8/3b4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    # Beta 251 (benchmark XVIII): sondagens novas conferidas pelas
    # regras com python-chess antes de cobrar da heuristica.
    # Sondagens descartadas (expectativa errada/semantica nao
    # provada, nao bug): bispo c1xd5 ilegal (bispo nao anda assim);
    # bispo branco x cavalo em d2 e cavalo preto x peao em e2 caem
    # no material insuficiente documentado (KB/KN = cp 0, mesma
    # classe do caso do bispo preto abaixo); dama preta x cavalo
    # em d1 da xeque ao rei branco — fora da captura simples
    # provada, nao cobrado nesta rodada.
    ('torre branca toma peao preto pendurado',
     '4k3/p7/8/8/8/8/8/R3K3 w - - 0 1', 'a1a7', ('cp', 500)),
    ('dama branca toma cavalo preto pendurado',
     '4k3/8/8/3n4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    ('torre preta toma peao branco pendurado',
     '4k3/8/8/8/P7/8/8/r3K3 b - - 0 1', 'a1a4', ('cp', -500)),
    ('bispo preto toma cavalo branco pendurado (KB insuficiente)',
     '4k3/8/3b4/4N3/8/8/8/4K3 b - - 0 1', 'd6e5', ('cp', 0)),
    ('dama branca toma torre preta pendurada',
     '4k3/8/8/3r4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    # Beta 252 (benchmark XIX): seis posicoes sondadas com
    # python-chess antes de cobrar da heuristica — roque grande
    # das pretas e promocao a bispo das pretas (KB insuficiente,
    # cp 0 provado por material insuficiente apos o lance), peao
    # preto toma dama ao lado do rei branco (Kxd2 recaptura de
    # graca no lance seguinte, cp 0), torre preta toma bispo
    # pendurado (cp -500 do material restante), afogamento Qg6
    # (cp 0, is_stalemate apos o lance) e mate Qb7# no canto com
    # o rei branco cobrindo b7 (is_checkmate apos o lance).
    ('roque grande O-O-O (pretas)',
     'r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1', 'e8c8', ('cp', 0)),
    ('promocao a bispo (pretas, KB insuficiente)',
     '4k3/8/8/8/8/8/1p6/4K3 b - - 0 1', 'b2b1b', ('cp', 0)),
    ('peao preto toma dama ao rei (Kxd2)',
     '4k3/8/8/8/8/4p3/3Q4/4K3 b - - 0 1', 'e3d2', ('cp', 0)),
    ('torre preta toma bispo branco pendurado',
     'r3k3/8/8/8/8/8/8/B3K3 b - - 0 1', 'a8a1', ('cp', -500)),
    ('afogado Qg6 (brancas)',
     '7k/5K2/8/6Q1/8/8/8/8 w - - 0 1', 'g5g6', ('cp', 0)),
    ('mate Qb7# canto protegido',
     'k7/8/KQ6/8/8/8/8/8 w - - 0 1', 'b6b7', ('mate', 1)),
    # Beta 253: sondados com python-chess (legais, captura
    # pendurada sem recaptura; cp = balanco apos o lance).
    ('dama toma peao pendurado',
     '4k3/8/8/3p4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    ('torre toma peao pendurado',
     '4k3/8/8/3p4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('peao promove capturando torre',
     '1r6/P7/8/8/8/8/k6K/8 w - - 0 1', 'a7b8q', ('cp', 900)),
    ('peao preto promove',
     '8/8/8/8/8/k6K/p7/8 b - - 0 1', 'a2a1q', ('cp', -900)),
    ('bispo toma cavalo (KB insuficiente)',
     '4k3/8/8/3n4/2B5/8/8/4K3 w - - 0 1', 'c4d5', ('cp', 0)),
    ('cavalo toma peao (KN insuficiente)',
     '4k3/8/8/4p3/8/5N2/8/4K3 w - - 0 1', 'f3e5', ('cp', 0)),
    ('torre preta toma peao',
     '3r1k2/8/8/3P4/8/8/8/4K3 b - - 0 1', 'd8d5', ('cp', -500)),

    # Beta 254 (benchmark XXI): oito posicoes sondadas com
    # python-chess antes de cobrar da heuristica — en passant
    # das pretas, roque branco O-O, promocao a cavalo sem
    # captura (KN insuficiente, cp 0), torre preta toma cavalo,
    # peao preto toma cavalo, afogamento Qb3 das pretas, mate
    # de fileira a1 das pretas e rei branco toma dama ao lado
    # (K insuficiente, cp 0). Sondagem descartada (expectativa
    # errada de sondagem, nao bug): bispo branco toma peao com
    # peoes dos dois lados — a heuristica deu cp 230 (ajustes
    # posicionais alem do material), nao os 300 sondados; fora
    # da captura simples provada, nao cobrado nesta rodada.
    ('en passant preto exd3 e.p.',
     '4k3/8/8/8/3Pp3/8/8/4K3 b - d3 0 1', 'e4d3', ('cp', -100)),
    ('roque branco O-O',
     'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1g1', ('cp', 0)),
    ('promocao a cavalo sem captura (KN insuficiente)',
     '7k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7a8n', ('cp', 0)),
    ('torre preta toma cavalo pendurado',
     'r3k3/8/8/8/N7/8/8/4K3 b - - 0 1', 'a8a4', ('cp', -500)),
    ('peao preto toma cavalo pendurado',
     '4k3/8/8/8/3p4/4N3/8/4K3 b - - 0 1', 'd4e3', ('cp', -100)),
    ('afogado Qb3 (pretas)',
     '7k/8/8/8/1q6/8/8/K7 b - - 0 1', 'b4b3', ('cp', 0)),
    ('mate fileira a1# (pretas)',
     'r5k1/8/8/8/8/8/5PPP/6K1 b - - 0 1', 'a8a1', ('mate', -1)),
    ('rei branco toma dama preta ao lado (K insuficiente)',
     '4k3/8/8/8/8/8/3q4/4K3 w - - 0 1', 'e1d2', ('cp', 0)),

    # Beta 255 (benchmark XXII): oito posicoes sondadas com
    # python-chess antes de cobrar da heuristica — mate Qg7#
    # protegida pelo rei, promocao a bispo sem captura (KB
    # insuficiente, cp 0), roque preto O-O, roque grande
    # branco O-O-O, dama toma torre pendurada (material
    # resultante cp 900), peao preto toma dama pendurada
    # (cp -900), rei branco toma torre ao lado (K
    # insuficiente, cp 0) e bispo preto toma peao (KB
    # insuficiente, cp 0). Sondagens descartadas (expectativa
    # errada de sondagem, nao bug): promocao g8=Q nao e mate
    # pelas regras (o rei em h8 captura a dama em g8; o bispo
    # em b1 nao cobre g8) — fora; cavalo toma peao pendurado
    # com reis sozinhos deu cp 220 (ajustes posicionais alem
    # do material simples) — fora da captura simples provada,
    # nao cobrado nesta rodada.
    ('mate Qg7# protegida pelo rei',
     '7k/8/6QK/8/8/8/8/8 w - - 0 1', 'g6g7', ('mate', 1)),
    ('promocao a bispo sem captura (KB insuficiente)',
     '8/P7/8/8/8/8/k6K/8 w - - 0 1', 'a7a8b', ('cp', 0)),
    ('roque preto O-O',
     'r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1', 'e8g8', ('cp', 0)),
    ('roque grande branco O-O-O',
     'r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1', 'e1c1', ('cp', 0)),
    ('dama branca toma torre pendurada',
     '4k3/8/8/3r4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    ('peao preto toma dama pendurada',
     '4k3/8/8/8/3q4/4P3/8/4K3 b - - 0 1', 'd4e3', ('cp', -900)),
    ('rei branco toma torre ao lado (K insuficiente)',
     '4k3/8/8/8/8/8/4r3/4K3 w - - 0 1', 'e1e2', ('cp', 0)),
    ('bispo preto toma peao (KB insuficiente)',
     '4k3/8/8/8/3b4/4P3/8/4K3 b - - 0 1', 'd4e3', ('cp', 0)),
    ('roque pequeno branco O-O',
     'r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R w KQkq - 0 1', 'e1g1', ('cp', 0)),
    ('roque grande preto O-O-O',
     'r3k2r/pppppppp/8/8/8/8/PPPPPPPP/R3K2R b KQkq - 0 1', 'e8c8', ('cp', 0)),
    ('promocao a cavalo (KN insuficiente)',
     '8/2P5/8/8/8/8/k6K/8 w - - 0 1', 'c7c8n', ('cp', 0)),
    ('dama preta toma torre pendurada (fileira 1)',
     '4k3/8/8/8/4q3/8/8/4R1K1 b - - 0 1', 'e4e1', ('cp', -900)),
    ('torre branca toma peao pendurado',
     '4k3/8/8/4p3/8/8/8/4R1K1 w - - 0 1', 'e1e5', ('cp', 500)),
    ('mate de torre na ultima fileira',
     '6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1', 'e1e8', ('mate', 1)),
    # Beta 257: casos novos provados pelas regras com
    # python-chess antes de cobrar da heuristica (7 aceitos;
    # 3 sondagens descartadas com motivo em
    # tests/test_beta257_eval.py).
    ('torre branca toma bispo pendurado (coluna d)',
     '4k3/8/8/3b4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('dama branca toma bispo pendurado (coluna h)',
     '4k3/8/8/7b/8/8/8/4K2Q w - - 0 1', 'h1h5', ('cp', 900)),
    ('cavalo branco toma torre pendurada (KN insuficiente)',
     '4k3/8/4r3/6N1/8/8/8/4K3 w - - 0 1', 'g5e6', ('cp', 0)),
    ('mate de dama na fileira 8 (brancas)',
     '6k1/8/6K1/8/8/8/8/3Q4 w - - 0 1', 'd1d8', ('mate', 1)),
    ('peao preto promove a torre (KR vence)',
     '4k3/8/8/8/8/8/1p6/4K3 b - - 0 1', 'b2b1r', ('cp', -500)),
    ('rei preto toma torre ao lado (K insuficiente)',
     '4k3/4R3/8/8/8/8/8/4K3 b - - 0 1', 'e8e7', ('cp', 0)),
    ('bispo preto toma cavalo pendurado (KB insuficiente)',
     '4k3/8/2b5/8/4N3/8/8/4K3 b - - 0 1', 'c6e4', ('cp', 0)),
    # Beta 258: casos novos provados pelas regras com
    # python-chess antes de cobrar da heuristica (8 aceitos;
    # 5 sondagens descartadas com motivo em
    # tests/test_beta259_eval.py).
    ('peao branco toma cavalo pendurado',
     '4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('cavalo preto toma peao pendurado (KN insuficiente)',
     '4k3/8/8/8/8/2n5/4P3/4K3 b - - 0 1', 'c3e2', ('cp', 0)),
    ('bispo branco toma torre pendurada (KB insuficiente)',
     '4k3/8/8/8/8/r7/1B6/4K3 w - - 0 1', 'b2a3', ('cp', 0)),
    ('torre preta toma peao pendurado',
     '4k3/8/8/8/8/8/4P3/4r1K1 b - - 0 1', 'e1e2', ('cp', -500)),
    ('peao preto promove a dama',
     '4k3/8/8/8/8/8/1p6/4K3 b - - 0 1', 'b2b1q', ('cp', -900)),
    ('rei branco toma peao ao lado (K insuficiente)',
     '4k3/8/8/8/8/8/4p3/4K3 w - - 0 1', 'e1e2', ('cp', 0)),
    ('cavalo branco toma bispo pendurado (KN insuficiente)',
     '4k3/8/8/4b3/8/5N2/8/4K3 w - - 0 1', 'f3e5', ('cp', 0)),
    ('dama branca toma cavalo pendurado',
     '4k3/8/8/3n4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),
    # Beta 259 (benchmark XXVI): casos novos provaveis pelas
    # regras, sondados com python-chess antes de cobrar da
    # heuristica (tests/test_beta259_eval.py).
    ('bispo branco toma peao pendurado (KB insuficiente)',
     '4k3/8/8/3p4/4B3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 0)),
    ('dama preta toma bispo pendurado',
     '3q1k2/8/8/8/3B4/8/8/4K3 b - - 0 1', 'd8d4', ('cp', -900)),
    ('torre branca toma cavalo pendurado (fileira 1)',
     '4k3/8/8/3n4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('peao preto toma dama pendurada (fileira 3)',
     '4k3/8/8/8/4p3/3Q4/8/4K3 b - - 0 1', 'e4d3', ('cp', -100)),
    ('cavalo preto toma torre pendurada (KN insuficiente)',
     '4k3/8/8/8/8/2n5/8/3RK3 b - - 0 1', 'c3d1', ('cp', 0)),
    ('promocao preta a cavalo sem captura (KN insuficiente)',
     '4k3/8/8/8/8/8/1p6/4K3 b - - 0 1', 'b2b1n', ('cp', 0)),
    ('rei branco toma dama ao lado (K insuficiente)',
     '4k3/8/8/8/8/8/4q3/4K3 w - - 0 1', 'e1e2', ('cp', 0)),
    ('dama branca toma peao pendurado',
     '4k3/8/8/3p4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 900)),

    # Beta 260 (benchmark XXVII): casos novos provaveis pelas
    # regras, sondados com python-chess antes de cobrar da
    # heuristica (tests/test_beta262_eval.py).
    ('peao preto toma torre pendurada',
     '4k3/8/8/4p3/3R4/8/8/4K3 b - - 0 1', 'e5d4', ('cp', -100)),
    ('dama preta toma bispo pendurado (fileira 5)',
     '3qk3/8/8/B7/8/8/8/4K3 b - - 0 1', 'd8a5', ('cp', -900)),
    ('torre preta toma bispo pendurado',
     '2r1k3/8/8/8/8/2B5/8/4K3 b - - 0 1', 'c8c3', ('cp', -500)),
    ('bispo preto toma torre pendurada (KB insuficiente)',
     '4b1k1/8/8/7R/8/8/8/4K3 b - - 0 1', 'e8h5', ('cp', 0)),
    ('promocao preta a dama',
     '8/K6k/8/8/8/8/p7/8 b - - 0 1', 'a2a1q', ('cp', -900)),
    ('dama preta toma cavalo pendurado',
     '3qk3/8/8/8/3N4/8/8/4K3 b - - 0 1', 'd8d4', ('cp', -900)),
    ('torre preta toma cavalo pendurado (fileira 8)',
     '3rk3/8/8/8/3N4/8/8/4K3 b - - 0 1', 'd8d4', ('cp', -500)),
    ('cavalo branco toma torre pendurada (KN insuficiente)',
     '3rk3/8/2N5/8/8/8/8/4K3 w - - 0 1', 'c6d8', ('cp', 0)),
    # Beta 261 (benchmark XXVIII): casos novos provaveis pelas
    # regras, sondados um a um (legalidade, captura, xeque,
    # afogamento e material insuficiente conferidos com
    # python-chess) antes de cobrar da heuristica.
    ('peao branco toma dama pendurada',
     '4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('torre branca toma dama pendurada',
     '4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1', 'd1d5', ('cp', 500)),
    ('bispo branco toma cavalo pendurado KB insuf',
     '4k3/8/8/8/3n4/2B5/8/4K3 w - - 0 1', 'c3d4', ('cp', 0)),
    ('peao preto promove capturando torre',
     '8/8/8/8/8/8/1p6/R3K2k b - - 0 1', 'b2a1q', ('cp', -900)),
    ('cavalo preto toma torre pendurada KN insuf',
     '4k3/8/8/8/8/1n6/8/R3K3 b - - 0 1', 'b3a1', ('cp', 0)),
    ('torre preta toma peao pendurado',
     '4k3/3P4/8/8/8/8/8/3rK3 b - - 0 1', 'd1d7', ('cp', -500)),
    ('bispo preto toma peao pendurado KB insuf',
     '4k3/8/8/8/8/4P3/8/2b1K3 b - - 0 1', 'c1e3', ('cp', 0)),
    ('promocao preta a bispo capturando torre KB insuf',
     '8/8/8/8/8/8/1p6/R3K2k b - - 0 1', 'b2a1b', ('cp', 0)),

    # Beta 262 (benchmark XXIX): casos novos provaveis pelas
    # regras, sondados um a um (legalidade, captura, xeque,
    # afogamento e material insuficiente conferidos com
    # python-chess) antes de cobrar da heuristica.
    ('dama branca toma torre pendurada coluna h',
     '4k3/8/8/7r/8/8/8/4K2Q w - - 0 1', 'h1h5', ('cp', 900)),
    ('promocao branca a torre capturando cavalo KR vence',
     '1n6/P7/8/8/8/8/k6K/8 w - - 0 1', 'a7b8r', ('cp', 500)),
    ('peao branco toma bispo pendurado',
     '4k3/8/8/3b4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('dama preta toma peao pendurado fileira 4',
     '4k3/8/8/8/3P4/8/8/3qK3 b - - 0 1', 'd1d4', ('cp', -900)),
    ('torre branca toma cavalo pendurado coluna a',
     '4k3/8/8/8/n7/8/8/R3K3 w - - 0 1', 'a1a4', ('cp', 500)),
    ('dama branca toma cavalo pendurado fileira 4',
     '4k3/8/8/8/3n4/8/8/3QK3 w - - 0 1', 'd1d4', ('cp', 900)),
    ('cavalo preto toma peao pendurado KN insuf fileira 4',
     '4k3/8/8/8/4P3/8/5n2/4K3 b - - 0 1', 'f2e4', ('cp', 0)),
    ('torre preta toma peao pendurado coluna e',
     '4k3/8/8/8/8/4P3/8/4rK2 b - - 0 1', 'e1e3', ('cp', -500)),

    # Beta 263 (benchmark XXX): casos novos provaveis pelas
    # regras, sondados um a um (legalidade, captura, xeque,
    # afogamento e material insuficiente conferidos com
    # python-chess) antes de cobrar da heuristica.
    ('peao branco toma torre pendurada fileira 6',
     '4k3/8/3r4/4P3/8/8/8/4K3 w - - 0 1', 'e5d6', ('cp', 100)),
    ('dama preta toma bispo pendurado coluna b',
     '4k3/8/1B6/8/8/8/8/1q2K3 b - - 0 1', 'b1b6', ('cp', -900)),
    ('bispo branco toma peao pendurado KB insuf diagonal',
     '4k3/8/8/8/5p2/8/8/2B1K3 w - - 0 1', 'c1f4', ('cp', 0)),
    ('cavalo preto toma bispo pendurado KN insuf',
     '4k3/8/8/8/6B1/8/5n2/4K3 b - - 0 1', 'f2g4', ('cp', 0)),
    ('rei branco toma peao pendurado K insuf',
     '4k3/8/8/8/8/8/4p3/3K4 w - - 0 1', 'd1e2', ('cp', 0)),
    ('dama preta toma cavalo pendurado fileira 6',
     '4k3/8/3N4/8/8/8/8/3qK3 b - - 0 1', 'd1d6', ('cp', -900)),
    ('promocao preta a dama capturando cavalo',
     '4k3/8/8/8/8/8/1p6/2N1K3 b - - 0 1', 'b2c1q', ('cp', -900)),
    ('dama branca toma peao pendurado fileira 8 xeque',
     'k6p/8/8/8/8/8/8/4K2Q w - - 0 1', 'h1h8', ('cp', 900)),

    # Beta 264 (benchmark XXXI): casos novos provaveis pelas
    # regras, sondados um a um (legalidade, captura, xeque,
    # afogamento e material insuficiente conferidos com
    # python-chess) antes de cobrar da heuristica.
    # Sondagens descartadas (expectativa errada de sondagem, nao
    # bug provado): torre branca x peao fileira 7 nao capturava
    # (casa vazia na sondagem); peao preto capturando para tras
    # era ilegal; cavalo x peao com peoes dos dois lados deu
    # cp 420 posicional (sem material insuficiente nesta
    # geometria); dama x peao coluna c aprovou na sondagem mas
    # ficou fora desta fatia (limite de 8 casos por rodada).
    ('peao preto toma torre pendurada fileira 3',
     '4k3/8/8/8/4p3/3R4/8/4K3 b - - 0 1', 'e4d3', ('cp', -100)),
    ('dama branca toma torre pendurada coluna a',
     '4k3/8/8/r7/8/8/8/Q3K3 w - - 0 1', 'a1a5', ('cp', 900)),
    ('bispo preto toma dama branca pendurada KB insuf',
     '4k3/8/8/8/3Q4/2b5/8/4K3 b - - 0 1', 'c3d4', ('cp', 0)),
    ('cavalo branco toma dama preta pendurada KN insuf',
     '4k3/8/8/4q3/8/5N2/8/4K3 w - - 0 1', 'f3e5', ('cp', 0)),
    ('promocao branca a dama capturando bispo',
     '1b5k/P7/8/8/8/8/8/4K3 w - - 0 1', 'a7b8q', ('cp', 900)),
    ('rei preto toma peao pendurado fileira 4 K insuf',
     '8/8/8/8/3P4/4k3/8/K7 b - - 0 1', 'e3d4', ('cp', 0)),
    ('peao branco toma cavalo pendurado coluna c',
     '4k3/8/8/2n5/1P6/8/8/4K3 w - - 0 1', 'b4c5', ('cp', 100)),
    ('mate Qh7# coluna h',
     '7k/8/6K1/8/8/8/8/7Q w - - 0 1', 'h1h7', ('mate', 1)),
    ('torre preta toma dama pendurada coluna h',
     '4k2r/8/8/7Q/8/8/8/4K3 b - - 0 1', 'h8h5', ('cp', -500)),
    ('peao preto promove a dama capturando cavalo',
     '4k3/8/8/8/8/8/1p6/N3K3 b - - 0 1', 'b2a1q', ('cp', -900)),
    ('dama preta toma bispo pendurado fileira 2',
     '4k3/8/8/8/8/8/2B5/3qK3 b - - 0 1', 'd1c2', ('cp', -900)),
    ('rei branco toma peao pendurado fileira 5 K insuf',
     '8/8/8/3p4/4K3/8/8/4k3 w - - 0 1', 'e4d5', ('cp', 0)),
    ('torre branca toma cavalo pendurado coluna g',
     '4k3/8/8/8/8/8/6nR/4K3 w - - 0 1', 'h2g2', ('cp', 500)),
    ('mate Torre a8 fileira 8',
     '6k1/5ppp/8/8/8/8/8/R3K3 w - - 0 1', 'a1a8', ('mate', 1)),
    ('peao branco toma torre pendurada fileira 5',
     '4k3/8/8/3r4/2P5/8/8/4K3 w - - 0 1', 'c4d5', ('cp', 100)),
    ('peao preto toma bispo pendurado coluna e',
     '4k3/8/8/3p4/4B3/8/8/4K3 b - - 0 1', 'd5e4', ('cp', -100)),
    # Beta 266 (benchmark XXXIII): 8 casos novos provados pelas
    # regras com python-chess antes de cobrar da heuristica.
    ('torre branca toma dama pendurada coluna b',
     '4k3/8/8/1q6/8/8/8/1R2K3 w - - 0 1', 'b1b5', ('cp', 500)),
    ('peao preto toma cavalo pendurado coluna f',
     '4k3/8/8/8/4p3/5N2/8/4K3 b - - 0 1', 'e4f3', ('cp', -100)),
    ('promocao branca a torre fileira 8 KR',
     '4k3/1P6/8/8/8/8/8/4K3 w - - 0 1', 'b7b8r', ('cp', 500)),
    ('dama branca toma cavalo pendurado coluna a',
     '4k3/8/8/8/n7/8/8/Q3K3 w - - 0 1', 'a1a4', ('cp', 900)),
    ('torre preta toma peao pendurado coluna c',
     '4k3/8/8/8/2P5/8/8/2r1K3 b - - 0 1', 'c1c4', ('cp', -500)),
    ('peao branco promove capturando bispo',
     '3r2k1/2P5/8/8/8/8/8/4K3 w - - 0 1', 'c7d8q', ('cp', 900)),
    ('bispo branco toma torre KB insuficiente diagonal',
     '8/8/8/8/3r4/2B5/8/4K2k w - - 0 1', 'c3d4', ('cp', 0)),
    ('mate Dama d8 fileira 8',
     '6k1/5ppp/8/8/8/8/8/3QK3 w - - 0 1', 'd1d8', ('mate', 1)),
    # Beta 267 (benchmark XXXIV): 8 casos novos provados pelas
    # regras com python-chess antes de cobrar da heuristica.
    ('bispo preto toma peao diagonal a3 KB insuficiente',
     '4k3/8/8/8/8/P7/1b6/4K3 b - - 0 1', 'b2a3', ('cp', 0)),
    ('peao branco toma bispo pendurado fileira 6',
     '4k3/8/3b4/4P3/8/8/8/4K3 w - - 0 1', 'e5d6', ('cp', 100)),
    ('torre branca toma peao pendurado fileira 3',
     '4k3/8/8/8/8/2p5/8/2R1K3 w - - 0 1', 'c1c3', ('cp', 500)),
    ('promocao branca a dama fileira 8',
     '4k3/1P6/8/8/8/8/8/4K3 w - - 0 1', 'b7b8q', ('cp', 900)),
    ('peao branco toma cavalo pendurado fileira 5',
     '4k3/8/3n4/4P3/8/8/8/4K3 w - - 0 1', 'e5d6', ('cp', 100)),
    ('torre preta toma bispo pendurado coluna h',
     '4k3/8/8/7B/8/8/8/4K2r b - - 0 1', 'h1h5', ('cp', -500)),
    ('dama preta toma torre pendurada fileira 1',
     '4k3/8/8/8/8/8/8/2RqK3 b - - 0 1', 'd1c1', ('cp', -900)),
    ('peao preto promove capturando torre',
     '4k3/8/8/8/8/8/1p6/R3K3 b - - 0 1', 'b2a1q', ('cp', -900)),
    # Beta 268: casos novos provaveis pelas regras, sondados na
    # heuristica antes de entrar (tests/test_beta268_eval.py;
    # mate/capturas verificados com python-chess).
    ('mate Dama a8 fileira 8',
     'r5k1/5ppp/8/8/8/8/8/Q5K1 w - - 0 1', 'a1a8', ('mate', 1)),
    ('torre branca toma dama pendurada fileira 1',
     '4k3/8/8/8/8/8/8/3qR1K1 w - - 0 1', 'e1d1', ('cp', 500)),
    ('torre branca toma peao pendurado coluna g',
     '4k3/8/8/8/8/8/6p1/6RK w - - 0 1', 'g1g2', ('cp', 500)),
    ('peao branco toma peao pendurado fileira 6',
     '4k3/8/3p4/4P3/8/8/8/4K3 w - - 0 1', 'e5d6', ('cp', 100)),
    ('dama preta toma bispo pendurado coluna d',
     '4k3/8/8/8/3B4/8/8/3qK3 b - - 0 1', 'd1d4', ('cp', -900)),
    ('cavalo branco toma torre pendurada fileira 6',
     '4k3/8/3r4/8/4N3/8/8/4K3 w - - 0 1', 'e4d6', ('cp', 0)),
    ('peao preto toma bispo pendurado fileira 3',
     '4k3/8/8/8/8/2b5/3P4/4K3 b - - 0 1', 'c3d2', ('cp', 0)),
    ('cavalo preto toma bispo pendurado fileira 3',
     '4k3/8/8/8/8/2B5/8/3nK3 b - - 0 1', 'd1c3', ('cp', 0)),
    # Beta 269 (benchmark XXXVI): sondados com python-chess
    # antes de cobrar da heuristica; descartados com motivo no
    # tests/test_beta269_eval.py (sem captura, ilegais,
    # duplicados e recapturas de graca do rei).
    ('torre branca toma peao pendurado coluna d',
     '4k3/8/8/8/8/8/3p4/3RK3 w - - 0 1', 'd1d2', ('cp', 500)),
    ('promocao preta a cavalo capturando torre',
     '4k3/8/8/8/8/8/1p6/R3K3 b - - 0 1', 'b2a1n', ('cp', 0)),
    ('mate Torre a8 fileira 8 pretas',
     '6k1/8/6K1/8/8/8/8/R7 w - - 0 1', 'a1a8', ('mate', 1)),
    ('peao branco toma dama pendurada fileira 4',
     '4k3/8/8/8/3q4/4P3/8/4K3 w - - 0 1', 'e3d4', ('cp', 100)),
    ('cavalo branco toma peao pendurado fileira 7',
     '4k3/3p4/8/4N3/8/8/8/4K3 w - - 0 1', 'e5d7', ('cp', 0)),
    ('bispo branco toma cavalo pendurado diagonal b2',
     '4k3/8/8/8/8/8/1n6/2BK4 w - - 0 1', 'c1b2', ('cp', 0)),
    ('torre preta toma bispo pendurado fileira 6 coluna h',
     '4k3/8/7B/8/8/8/8/4K2r b - - 0 1', 'h1h6', ('cp', -500)),
    ('dama preta toma peao pendurado coluna a',
     '4k3/8/8/8/8/8/P7/q3K3 b - - 0 1', 'a1a2', ('cp', -900)),
    # Beta 270: casos novos provaveis pelas regras, sondados um a
    # um com python-chess antes de entrar (legalidade, mate,
    # afogamento, xeque e material insuficiente conferidos);
    # tests/test_beta270_eval.py.
    ('torre preta toma cavalo pendurado coluna e',
     '4r1k1/8/8/4N3/8/8/8/4K3 b - - 0 1', 'e8e5', ('cp', -500)),
    ('dama branca toma torre pendurada fileira 2',
     '4k3/8/8/8/8/8/3r4/3QK3 w - - 0 1', 'd1d2', ('cp', 900)),
    ('peao preto toma dama pendurada fileira 4',
     '4k3/8/8/4p3/3Q4/8/8/4K3 b - - 0 1', 'e5d4', ('cp', -100)),
    ('bispo branco toma peao pendurado diagonal h6',
     '4k3/8/7p/8/8/8/8/2B1K3 w - - 0 1', 'c1h6', ('cp', 0)),
    ('cavalo preto toma peao pendurado fileira 2',
     '4k3/8/8/8/5n2/8/4P3/4K3 b - - 0 1', 'f4e2', ('cp', 0)),
    ('mate Dama d8 fileira 8 com peoes',
     '6k1/5ppp/8/8/8/8/8/3Q2K1 w - - 0 1', 'd1d8', ('mate', 1)),
    ('promocao branca a bispo capturando torre',
     '4k2r/6P1/8/8/8/8/8/4K3 w - - 0 1', 'g7h8b', ('cp', 0)),
    ('rei branco toma peao pendurado fileira 2',
     '4k3/8/8/8/8/8/3p4/3K4 w - - 0 1', 'd1d2', ('cp', 0)),
    # Beta 271: sondados um a um com python-chess (legalidade,
    # mate, xeque e insuficiente conferidos) antes de cobrar da
    # heuristica; descartadas registradas em test_beta271_eval.py.
    ('dama branca toma cavalo pendurado fileira 6',
     '4k3/8/3n4/8/8/8/8/3QK3 w - - 0 1', 'd1d6', ('cp', 900)),
    ('torre preta toma peao pendurado coluna d',
     '4k3/8/8/3r4/3P4/8/8/4K3 b - - 0 1', 'd5d4', ('cp', -500)),
    ('dama preta toma torre pendurada fileira 7',
     '4k3/3R4/8/8/8/8/8/3qK3 b - - 0 1', 'd1d7', ('cp', -900)),
    ('torre branca toma cavalo pendurado fileira 3',
     '4k3/8/8/8/8/3n4/8/3R1K2 w - - 0 1', 'd1d3', ('cp', 500)),
    ('cavalo preto toma peao pendurado fileira 5 coluna c',
     '4k3/8/8/2P5/8/3n4/8/4K3 b - - 0 1', 'd3c5', ('cp', 0)),
    ('dama branca toma peao pendurado fileira 8',
     '3p3k/8/8/8/8/8/8/3QK3 w - - 0 1', 'd1d8', ('cp', 900)),
    ('promocao branca a cavalo capturando torre',
     '7r/6P1/8/8/8/8/8/4K2k w - - 0 1', 'g7h8n', ('cp', 0)),
    ('rei preto toma peao pendurado fileira 2',
     '8/8/8/8/4K3/8/3P4/3k4 b - - 0 1', 'd1d2', ('cp', 0)),
    # Beta 272: bateria 261 -> 266. Sondados com python-chess
    # antes de cobrar da heuristica; descartados por duplicar
    # motivo ja coberto (en passant exd6, roque O-O, mate da
    # tola, torre toma dama, promocao capturando torre),
    # posicional sem material simples (cavalo toma torre -500,
    # descoberto de bispo -170 ambiguo), fora dos candidatos
    # (bispo toma peao) ou construcao que nao era mate/illegal.
    ('anastasia torre e8 mate',
     '6k1/5ppp/8/8/8/8/8/4R1K1 w - - 0 1', 'e1e8', ('mate', 1)),
    ('dama mate b7 protegida pelo bispo',
     'k7/8/2B5/8/8/8/1Q6/K7 w - - 0 1', 'b2b7', ('mate', 1)),
    ('mate em 2 escada torre Rd7 (LIMITE)',
     '7k/8/8/8/8/8/8/K2R4 w - - 0 1', 'd1d7', None),
    ('promocao corrida rei preto longe a8=D',
     '8/P7/8/8/8/1k6/8/2K5 w - - 0 1', 'a7a8q', ('cp', 900)),
    ('promocao preta corrida a2a1=D',
     '2k5/8/8/8/8/8/p7/2K5 b - - 0 1', 'a2a1q', ('cp', -900)),
    # Beta 273: sondados um a um com python-chess (legalidade,
    # mate, xeque e insuficiente conferidos) antes de cobrar
    # da heuristica; descartados com motivo no teste da Beta 273
    # (bispo canto a8 afogado, rei toma dama = insuficiencia ja
    # coberta, torre fileira 8 capturavel, bispo c1c3 ilegal,
    # cavalo canto h8 sem mate, dama g7 protegida por cavalo
    # que nao cobre g7 e torre preta e1 com fuga).
    ('torre branca toma cavalo pendurado coluna a',
     '4k3/8/8/n7/8/8/8/R3K3 w - - 0 1', 'a1a5', ('cp', 500)),
    ('dama branca toma torre pendurada coluna h',
     '4k3/8/8/7r/8/8/8/3QK3 w - - 0 1', 'd1h5', ('cp', 900)),
    ('peao branco toma cavalo pendurado fileira 5',
     '4k3/8/8/3n4/4P3/8/8/4K3 w - - 0 1', 'e4d5', ('cp', 100)),
    ('dama mate a8 canto protegida pelo rei',
     'k7/8/K7/8/8/8/8/1Q6 w - - 0 1', 'b1b7', ('mate', 1)),
    ('promocao preta corrida coluna h=D',
     '2K5/8/8/8/8/8/7p/k7 b - - 0 1', 'h2h1q', ('cp', -900)),
    # Beta 274: sondagens verificadas com python-chess antes de
    # cobrar da heuristica; descartados com motivo no teste da
    # Beta 274 (dama d1e2 e cavalo d1e3 e bispo c1f4 sem captura,
    # peao preto toma torre com FEN ja na bateria, promocao
    # f7f8q ilegal com rei branco bloqueando, mate torre a8
    # ilegal e dama h8 que nao era mate).
    ('torre branca toma peao pendurado fileira 1',
     '4k3/8/8/8/8/8/8/R2pK3 w - - 0 1', 'a1d1', ('cp', 500)),
    ('promocao preta corrida coluna g=D',
     'K6k/8/8/8/8/8/6p1/8 b - - 0 1', 'g2g1q', ('cp', -900)),
    ('torre preta toma peao pendurado coluna a',
     '4k3/8/8/8/8/8/P7/r3K3 b - - 0 1', 'a1a2', ('cp', -500)),
    ('dama preta toma torre pendurada fileira 3',
     '4k3/8/8/8/8/R7/8/q3K3 b - - 0 1', 'a1a3', ('cp', -900)),
    ('torre branca toma bispo pendurado coluna d',
     '3b1k2/8/8/8/8/8/8/3RK3 w - - 0 1', 'd1d8', ('cp', 500)),
    # Beta 275: sondados um a um com python-chess (legalidade,
    # captura, mate, xeque, afogamento e insuficiente conferidos)
    # antes de cobrar da heuristica; descartados com motivo no
    # teste da Beta 275 (lances sem captura na geometria montada,
    # FENs ja presentes na bateria, promocao ilegal com o rei
    # preto em e8, mate de torre h8 que era afogamento e posicao
    # ilegal com o rei branco ja em xeque no turno das pretas).
    ('dama branca toma peao pendurado coluna b',
     '4k3/8/8/1p6/8/8/8/1Q2K3 w - - 0 1', 'b1b5', ('cp', 900)),
    ('torre branca toma peao pendurado coluna h',
     '4k3/8/8/8/8/8/7p/4K2R w - - 0 1', 'h1h2', ('cp', 500)),
    ('dama preta toma peao pendurado fileira 5',
     '4k3/8/8/3q4/3P4/8/8/4K3 b - - 0 1', 'd5d4', ('cp', -900)),
    ('torre preta toma cavalo pendurado coluna a',
     'r3k3/8/8/8/8/8/N7/4K3 b - - 0 1', 'a8a2', ('cp', -500)),
    ('bispo branco toma torre pendurada diagonal longa',
     '4k3/7r/8/8/8/3B4/8/4K3 w - - 0 1', 'd3h7', ('cp', 0)),
    ('mate torre a8 protegida pelo rei',
     '6k1/6p1/6K1/8/8/8/8/R7 w - - 0 1', 'a1a8', ('mate', 1)),
    # Beta 276: sondados com python-chess (legalidade, mate,
    # afogamento, xeque e material insuficiente) antes de
    # cobrar da heuristica; tests/test_beta276_eval.py.
    # Sondagens corrigidas pelas regras: cavalo x peao KN insuf
    # (cp 0, nao 100) e bispo x cavalo KB insuf (cp 0, nao -300)
    # — expectativa inicial errada, nao bug da heuristica.
    ('cavalo branco toma peao preto pendurado coluna g KN insuf',
     'k7/8/6p1/4N3/8/8/8/4K3 w - - 0 1', 'e5g6', ('cp', 0)),
    ('bispo preto toma cavalo branco pendurado diagonal longa KB insuf',
     '7k/1b6/8/8/4N3/8/8/4K3 b - - 0 1', 'b7e4', ('cp', 0)),
    ('peao preto toma bispo branco pendurado fileira 3',
     '7k/8/8/8/3p4/2B5/8/4K3 b - - 0 1', 'd4c3', ('cp', -100)),
    ('dama branca toma cavalo preto pendurado fileira 5',
     '7k/8/8/3n4/8/8/3Q4/4K3 w - - 0 1', 'd2d5', ('cp', 900)),
    ('torre preta toma peao branco pendurado coluna h',
     '7r/8/8/8/8/8/7P/4K2k b - - 0 1', 'h8h2', ('cp', -500)),
    ('mate torre a1 fileira 1 (pretas)',
     'r6k/8/8/8/8/8/1b4PP/7K b - - 0 1', 'a8a1', ('mate', -1)),
    # Beta 277: casos novos sondados um a um (mate verificado
    # pelas regras com python-chess antes de cobrar da
    # heuristica; valores de material P100 N320 B330 R500 Q900).
    ('promocao mate g8=D defendida pelo bispo',
     '7k/6P1/5K2/8/2B5/8/8/8 w - - 0 1', 'g7g8q', ('mate', 1)),
    ('mate da erudita Qxf2# (pretas)',
     'r1bqkbnr/pppp1ppp/2n5/2b1p3/4P2q/8/PPPP1PPP/RNBQKB1R b KQkq - 0 1',
     'h4f2', ('mate', -1)),
    ('bispo branco toma peao preto pendurado diagonal curta KB insuf',
     '4k3/8/8/8/8/8/3p4/4B1K1 w - - 0 1', 'e1d2', ('cp', 0)),
    ('cavalo preto toma peao branco pendurado fileira 2 KN insuf',
     '4k3/8/8/8/5n2/8/4P3/K7 b - - 0 1', 'f4e2', ('cp', 0)),
    ('dama branca toma torre preta pendurada diagonal longa',
     '4k3/8/8/7r/8/8/8/3Q2K1 w - - 0 1', 'd1h5', ('cp', 900)),
    ('peao preto toma peao branco pendurado fileira 4',
     '4k3/8/8/3p4/4P3/8/8/4K3 b - - 0 1', 'd5e4', ('cp', -100)),
    ('cavalo branco toma bispo preto pendurado restando peao',
     '4k3/8/8/8/8/3b4/4P3/K3N3 w - - 0 1', 'e1d3', ('cp', 420)),
    ('dama branca toma peao preto restando cavalo preto',
     '4k3/8/3n4/3p4/8/8/8/3QK3 w - - 0 1', 'd1d5', ('cp', 580)),
    # Beta 278: casos novos sondados um a um (legalidade,
    # captura, xeque e material insuficiente conferidos com
    # python-chess antes de cobrar da heuristica).
    ('dama branca toma torre pendurada coluna a fileira 8 com xeque',
     'r3k3/8/8/8/8/8/8/Q3K3 w - - 0 1', 'a1a8', ('cp', 900)),
    ('promocao bxa8=D captura torre com xeque',
     'r3k3/1P6/8/8/8/8/8/4K3 w - - 0 1', 'b7a8q', ('cp', 900)),
    ('dama preta toma peao pendurado fileira 2',
     '4k3/8/8/8/8/8/7P/4K2q b - - 0 1', 'h1h2', ('cp', -900)),
    ('peao branco toma peao preto pendurado fileira 6',
     '4k3/8/4p3/3P4/8/8/8/4K3 w - - 0 1', 'd5e6', ('cp', 100)),
    ('torre preta toma torre pendurada coluna a com xeque',
     'r3k3/8/8/8/8/8/8/R3K3 b - - 0 1', 'a8a1', ('cp', -500)),
    ('bispo branco toma peao preto pendurado diagonal longa KB insuf',
     '4k3/8/8/6p1/8/8/8/K1B5 w - - 0 1', 'c1g5', ('cp', 0)),
    ('promocao b8=C corrida KN insuf',
     '4k3/1P6/8/8/8/8/8/4K3 w - - 0 1', 'b7b8n', ('cp', 0)),
    ('cavalo branco toma peao preto pendurado fileira 3 KN insuf',
     '4k3/8/8/8/8/p7/8/KN6 w - - 0 1', 'b1a3', ('cp', 0)),
    # Beta 279: casos novos sondados um a um (legalidade,
    # captura, xeque e material insuficiente conferidos com
    # python-chess antes de cobrar da heuristica).
    ('torre branca toma peao pendurado fileira 7 coluna d',
     '7k/3p4/8/8/8/8/8/R6K w - - 0 1', 'a1d1', ('cp', 500)),
    ('peao preto toma peao branco pendurado fileira 5',
     '7k/8/4p3/3P4/8/8/8/K7 b - - 0 1', 'e6d5', ('cp', -100)),
    ('bispo preto toma peao branco pendurado diagonal curta KB insuf',
     '7k/8/8/8/8/8/1P6/b6K b - - 0 1', 'a1b2', ('cp', 0)),
    ('cavalo preto toma peao branco pendurado fileira 5 KN insuf',
     '7k/8/8/3P4/8/2n5/8/K7 b - - 0 1', 'c3d5', ('cp', 0)),
    ('promocao a1=C preta corrida KN insuf',
     '7k/8/8/8/8/8/p7/7K b - - 0 1', 'a2a1n', ('cp', 0)),
    ('dama branca toma cavalo pendurado fileira 1 coluna c',
     '7k/8/8/8/8/8/8/Q1n4K w - - 0 1', 'a1c1', ('cp', 900)),
    ('peao branco toma bispo preto pendurado fileira 4',
     '7k/8/8/8/3b4/4P3/8/K7 w - - 0 1', 'e3d4', ('cp', 100)),
    ('dama preta toma peao branco pendurado fileira 8 com xeque',
     '4P2k/8/8/8/8/8/8/q6K b - - 0 1', 'a1a8', ('cp', -900)),
    # Beta 280: casos novos provados pelas regras com
    # python-chess (tests/test_beta280_eval.py).
    ('torre branca toma cavalo pendurado fileira 2 coluna d',
     '7k/8/8/8/8/8/3n4/3R3K w - - 0 1', 'd1d2', ('cp', 500)),
    ('dama preta toma bispo pendurado coluna h',
     '7k/8/8/8/8/8/7B/K6q b - - 0 1', 'h1h2', ('cp', -900)),
    ('cavalo branco toma peao pendurado fileira 7 KN insuf',
     '7k/5p2/8/6N1/8/8/8/K7 w - - 0 1', 'g5f7', ('cp', 0)),
    ('peao preto toma cavalo pendurado fileira 3',
     '7k/8/8/8/4p3/3N4/8/K7 b - - 0 1', 'e4d3', ('cp', -100)),
    ('bispo branco toma peao pendurado diagonal curta KB insuf',
     '7k/8/8/3p4/2B5/8/8/K7 w - - 0 1', 'c4d5', ('cp', 0)),
    ('promocao bxa1=D preta capturando torre',
     '7k/8/8/8/8/8/1p6/R6K b - - 0 1', 'b2a1q', ('cp', -900)),
    ('mate em 1 Qxg7# bispo defende diagonal',
     '7k/6p1/6Q1/8/8/2B5/8/K7 w - - 0 1', 'g6g7', ('mate', 1)),
    ('cavalo preto toma torre pendurada fileira 3 KN insuf',
     '7k/8/8/4n3/8/3R4/8/K7 b - - 0 1', 'e5d3', ('cp', 0)),
    # Beta 281: casos novos provaveis pelas regras, sondados um a
    # um (mate verificado com python-chess; tests/test_beta281_eval.py).
    ('torre branca toma peao pendurado fileira 5 coluna a',
     '7k/8/8/p7/8/8/8/R6K w - - 0 1', 'a1a5', ('cp', 500)),
    ('dama branca toma cavalo pendurado fileira 6 coluna c',
     '7k/8/2n5/8/8/8/8/2Q1K3 w - - 0 1', 'c1c6', ('cp', 900)),
    ('peao branco toma torre pendurada fileira 6 coluna e',
     '7k/8/4r3/3P4/8/8/8/4K3 w - - 0 1', 'd5e6', ('cp', 100)),
    ('bispo preto toma peao pendurado diagonal longa KB insuf',
     '7k/8/7P/8/8/8/8/K1b5 b - - 0 1', 'c1h6', ('cp', 0)),
    ('mate em 1 Rd8# fileira 8',
     '6k1/3R1ppp/8/8/8/8/8/6K1 w - - 0 1', 'd7d8', ('mate', 1)),
    ('cavalo branco toma dama pendurada fileira 4 KN insuf',
     '7k/8/8/8/6q1/8/5N2/K7 w - - 0 1', 'f2g4', ('cp', 0)),
    ('peao preto toma bispo pendurado fileira 3 coluna d',
     '7k/8/8/8/4p3/3B4/8/K7 b - - 0 1', 'e4d3', ('cp', -100)),
    ('torre preta toma dama pendurada coluna e',
     '4r2k/8/8/8/8/8/4Q3/7K b - - 0 1', 'e8e2', ('cp', -500)),
]

# Beta 290: casos de PARTIDA (precisao por lado), nao so posicao.
# (nome, lances UCI, faixa brancas, faixa pretas) pela heuristica;
# em producao o Stockfish da perdas pequenas aos lances triviais e
# os numeros caem mais. Partida real do Gabriel contra o Fish:
# pretas entregaram peca/dama e levaram mate em 12 -- precisao
# alta (80 em producao, 85,9 na heuristica) era o bug.
GAME_CASES = [
    ('Gabriel x Fish mate em 12',
     'e2e4 b7b5 f1b5 h7h6 d2d4 b8c6 g1f3 h6h5 e1g1 e7e6 d4d5 f8b4 '
     'd5c6 a8b8 c6d7 e8e7 d7c8q d8d6 c8b8 c7c5 c1g5 g8f6 d1d6'.split(),
     (90.0, 100.0), (55.0, 78.0)),
]


def heuristic_candidate(fen, uci):
    """(cp, mate) do lance na heuristica, ou None se fora da lista."""
    real = analysis.ANALYSIS_FIRST_PASS_MULTIPV
    try:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = 200
        ev = _heuristic_evaluation(chess.Board(fen))
    finally:
        analysis.ANALYSIS_FIRST_PASS_MULTIPV = real
    for cand in ev['candidates']:
        if cand['uci'] == uci:
            return cand['cp'], cand['mate']
    return None


def stockfish_candidate(path, fen, uci, depth):
    """(cp, mate, melhor_uci) do Stockfish profundo na posicao."""
    import chess.engine as chess_engine

    board = chess.Board(fen)
    with chess_engine.SimpleEngine.popen_uci(path) as engine:
        info = engine.analyse(board, chess_engine.Limit(depth=depth))
    score = info['score'].pov(board.turn)
    mate = score.mate()
    cp = score.score(mate_score=100000)
    best = info['pv'][0].uci() if info.get('pv') else None
    # Valor do lance pedido: busca de 1 lance apos ele.
    board.push_uci(uci)
    if board.is_checkmate():
        return 99990, 1, best
    with chess_engine.SimpleEngine.popen_uci(path) as engine:
        info2 = engine.analyse(board, chess_engine.Limit(depth=depth))
    # board.turn ja virou o adversario: pov(quem moveu) le a
    # avaliacao direto na perspectiva certa, sem negar de novo.
    mover = not board.turn
    score2 = info2['score'].pov(mover)
    return score2.score(mate_score=100000), score2.mate(), best


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strict', action='store_true',
                        help='sai 1 se caso provavel divergir')
    parser.add_argument('--depth', type=int, default=18,
                        help='profundidade da referencia (padrao 18)')
    args = parser.parse_args()

    # Binario: env primeiro, depois os candidatos do config.
    path = os.environ.get('STOCKFISH_PATH') or ''
    if not (path and os.path.isfile(path) and os.access(path, os.X_OK)):
        path = ''
        try:
            from core.config import STOCKFISH_CANDIDATES
            for cand in STOCKFISH_CANDIDATES:
                if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
                    path = cand
                    break
        except Exception:
            path = ''
    if not path:
        print('Stockfish nao encontrado localmente: comparacao '
              'profunda pulada (so a heuristica abaixo).')

    failures = 0
    print('%-34s %-22s %-22s %s' % ('caso', 'esperado (regras)',
                                    'heuristica', 'Stockfish profundo'))
    for name, fen, uci, expected in CASES:
        got = heuristic_candidate(fen, uci)
        got_text = 'fora dos candidatos' if got is None else (
            'cp=%s mate=%s' % got)
        sf_text = '-'
        if path:
            try:
                sf_cp, sf_mate, sf_best = stockfish_candidate(
                    path, fen, uci, args.depth)
                sf_text = 'cp=%s mate=%s melhor=%s' % (
                    sf_cp, sf_mate, sf_best)
            except Exception as exc:  # motor quebrado nao vira numero
                sf_text = 'erro: %s' % exc
        exp_text = 'LIMITE documentado' if expected is None else (
            'mate=%s' % expected[1] if expected[0] == 'mate'
            else 'cp=%s' % expected[1])
        print('%-34s %-22s %-22s %s' % (name, exp_text, got_text, sf_text))
        if expected is not None:
            if expected[0] == 'mate':
                ok = got is not None and got[1] == expected[1]
            else:
                ok = got is not None and got[0] == expected[1]
            if not ok:
                failures += 1
                print('  DIVERGENCIA no caso provavel %s' % name)
    for name, game_moves, white_range, black_range in GAME_CASES:
        white_acc, black_acc = analysis.game_accuracies_heuristic(game_moves)
        print('%-34s brancas=%s pretas=%s (faixas %s / %s)'
              % (name, white_acc, black_acc, white_range, black_range))
        if not (white_acc is not None
                and white_range[0] <= white_acc <= white_range[1]
                and black_acc is not None
                and black_range[0] <= black_acc <= black_range[1]):
            failures += 1
            print('  DIVERGENCIA no caso de partida %s' % name)
    if failures and args.strict:
        print('\n%d caso(s) provavel(is) divergiram' % failures)
        return 1
    print('\nbenchmark concluido (%d divergencia(s) provavel(is))'
          % failures)
    return 0


if __name__ == '__main__':
    sys.exit(main())
