"""Beta 226 (livro de aberturas): proveniência reproduzível (500#406).

O banco atual foi gerado antes do registro do commit-fonte
(source_commit=None). Esta rodada reconstruiu o livro a partir
dos TSVs CC0 de lichess-org/chess-openings num commit fixado e
provou conteúdo idêntico (mesmas 7982 posições e 3865 nomeadas,
0 diferenças): o arquivo novo só ganha a linha de cabeçalho
``commit_fonte=<sha>``. Com o commit registrado em BOOK_SOURCE e
o checksum conferindo, o livro é reproduzível — item fechado de
verdade, não no papel.

DATABASE_PATH=<descartavel> python3 tests/test_beta226_book.py
"""
import gzip
import hashlib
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


from core.opening_book import (  # noqa: E402
    BOOK_SOURCE, _DATA_PATH, _EXPECTED_SHA256, opening_book_stats)

PINNED_COMMIT = '48a8c0e733facfdc9a3723fe882e51ec28014074'

# --- proveniência registrada e conferente ------------------------------
check(BOOK_SOURCE['source_commit'] == PINNED_COMMIT,
      'BOOK_SOURCE registra o commit fixado da fonte')
check(BOOK_SOURCE['repository'] == 'lichess-org/chess-openings'
      and BOOK_SOURCE['license'] == 'CC0 1.0',
      'fonte e licença registradas')
digest = hashlib.sha256(_DATA_PATH.read_bytes()).hexdigest()
check(digest == _EXPECTED_SHA256 == BOOK_SOURCE['sha256'],
      'checksum do arquivo confere com o esperado')

# --- cabeçalho do arquivo carrega o mesmo commit ------------------------
with gzip.open(_DATA_PATH, 'rt', encoding='utf-8') as handle:
    header = [next(handle) for _ in range(5)]
check(any(f'commit_fonte={PINNED_COMMIT}' in line for line in header),
      'cabeçalho do .gz registra o commit_fonte fixado')

# --- conteúdo: mesmas posições/nomeadas da geração anterior -------------
stats = opening_book_stats()
check(stats['loaded'] is True, 'livro carrega com o checksum novo')
check(stats['positions'] == 7983,
      '7983 posições no loader (7982 linhas + inicial; mesma da Beta 225)')
check(stats['named'] == 3865, '3865 nomeadas (mesmas da Beta 225)')
check(stats['source']['source_commit'] == PINNED_COMMIT,
      'opening_book_stats expõe a proveniência')

print()
if errors:
    print(f'{len(errors)} FALHA(S): {errors}')
    sys.exit(1)
print('test_beta226_book: tudo ok')
