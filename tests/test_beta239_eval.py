"""Beta 239 (avaliacao/minerais): bateria de benchmark ampliada VI.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- afogamento Qb6 das brancas e espelho das pretas: posição
  final afogada vale cp 0 (empate), nao os 900 de material da
  dama contra o rei pelado;
- en passant d5e6 das brancas (cp 100) e espelho d4e3 das
  pretas (cp -100);
- roque pequeno O-O (cp 0, material igual).

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
cinco casos entraram em tools/eval_benchmark.py (bateria
34 -> 39).

DATABASE_PATH=<descartavel> python3 tests/test_beta240_eval.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def main():
    import chess
    from eval_benchmark import CASES, heuristic_candidate

    check(len(CASES) == 328, 'bateria com 328 casos')  # Beta 241: bateria 44 -> 50
    novos = {
        'afogado Qb6 (brancas)': (('cp', 0), True),
        'afogado Qb6 (pretas)': (('cp', 0), True),
        'en passant d5e6': (('cp', 100), False),
        'en passant d4e3 (pretas)': (('cp', -100), False),
        'roque pequeno O-O': (('cp', 0), False),
    }
    por_nome = {c[0]: c for c in CASES}
    for nome, (esperado, afogado) in novos.items():
        check(nome in por_nome, 'caso presente: %s' % nome)
        if nome not in por_nome:
            continue
        _, fen, uci, exp = por_nome[nome]
        check(exp == esperado, 'esperado pelas regras: %s' % nome)
        board = chess.Board(fen)
        board.push_uci(uci)
        check(board.is_stalemate() == afogado,
              'python-chess confirma afogamento=%s: %s' % (afogado, nome))
        got = heuristic_candidate(fen, uci)
        check(got is not None and got[0] == esperado[1],
              'heuristica confere %s: %s' % (esperado, nome))
    # Bateria inteira sem divergencia provavel.
    divergencias = 0
    for nome, fen, uci, exp in CASES:
        if exp is None:
            continue
        got = heuristic_candidate(fen, uci)
        if exp[0] == 'mate':
            ok = got is not None and got[1] == exp[1]
        else:
            ok = got is not None and got[0] == exp[1]
        if not ok:
            divergencias += 1
            print('  divergencia:', nome, 'esperado', exp, 'obtido', got)
    check(divergencias == 0, 'benchmark --strict: 0 divergencias em 328 casos')  # Beta 241
    if errors:
        print('\nBeta 239 (benchmark VI): %d FALHA(s)' % len(errors))
        return 1
    print('\nBeta 239 (benchmark VI): tudo verde.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
