"""Gera ``core/data/opening_book.tsv.gz`` a partir de TSVs de aberturas.

Uso (manual, fora de produção)::

    python tools/build_opening_book.py /caminho/para/tsvs --source-commit <sha>

Fonte dos dados: repositório ``lichess-org/chess-openings`` (CC0 1.0),
arquivos ``a.tsv``–``e.tsv`` com colunas ``eco``, ``name``, ``pgn``.
Somente os arquivos de dados são lidos — nenhum código da fonte é
executado. Os TSVs são tratados como dados não confiáveis: formato,
ECO e cada lance SAN são validados com python-chess; linha inválida
é ignorada e contada, nunca quebra a geração.

Saída: uma posição de teoria por linha (EPD), com ECO/nome quando a
posição encerra uma linha nomeada. Inclui todas as posições
intermediárias das linhas, para a detecção por posição reconhecer
transposições e teoria profunda, não só os primeiros lances.
"""
import argparse
import csv
import gzip
import re
import sys
from pathlib import Path

import chess

ECO_RE = re.compile(r'^[A-E][0-9]{2}$')
SAN_RE = re.compile(r'^[A-Za-z0-9+#=x\-]{2,10}$')
MOVE_NUMBER_RE = re.compile(r'^\d+\.(\.\.)?$')
MAX_PLY = 60
MAX_NAME = 200


def build(source_dir: Path):
    positions = set()
    named = {}  # epd -> (eco, nome, ply); fica a linha nomeada mais longa
    lines = invalid = max_ply = 0
    for letter in 'abcde':
        path = source_dir / f'{letter}.tsv'
        with path.open(newline='', encoding='utf-8') as handle:
            reader = csv.DictReader(handle, delimiter='\t')
            if reader.fieldnames != ['eco', 'name', 'pgn']:
                raise ValueError(f'{path}: cabeçalho inesperado {reader.fieldnames!r}')
            for row in reader:
                lines += 1
                eco = (row.get('eco') or '').strip()
                name = (row.get('name') or '').strip()
                pgn = (row.get('pgn') or '').strip()
                if (not ECO_RE.match(eco) or not name or len(name) > MAX_NAME
                        or any(ord(ch) < 32 or ord(ch) == 127 for ch in name)  # Beta 129 (500#407): DEL igual ao loader
                        or not pgn or len(pgn) > 2000):
                    invalid += 1
                    continue
                tokens = [tok for tok in pgn.split()
                          if not MOVE_NUMBER_RE.match(tok)]
                if not tokens or len(tokens) > MAX_PLY:
                    invalid += 1
                    continue
                board = chess.Board()
                line_positions = []
                valid = True
                for san in tokens:
                    if not SAN_RE.match(san):
                        valid = False
                        break
                    try:
                        board.push_san(san)
                    except (ValueError, AssertionError):
                        valid = False
                        break
                    line_positions.append(board.epd())
                if not valid:
                    invalid += 1
                    continue
                positions.update(line_positions)
                max_ply = max(max_ply, len(tokens))
                epd = line_positions[-1]
                if epd not in named or len(tokens) > named[epd][2]:
                    named[epd] = (eco, name, len(tokens))
    return positions, named, {'lines': lines, 'invalid': invalid,
                               'max_ply': max_ply}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_dir', type=Path,
                        help='pasta com a.tsv–e.tsv (só dados)')
    # Beta 139 (500#406): sem o commit da fonte o banco nao e
    # reproduzivel; exigir e gravar no cabecalho do arquivo gerado.
    parser.add_argument('--source-commit', required=True,
                        help='commit (7-64 hex) do lichess-org/chess-openings usado')
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve()
                        .parent.parent / 'core' / 'data' / 'opening_book.tsv.gz')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[0-9a-fA-F]{7,64}', args.source_commit):
        parser.error('--source-commit deve ser hex de 7 a 64 caracteres')
    source_commit = args.source_commit.lower()

    positions, named, stats = build(args.source_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    header = [
        '# Capybara Chess — banco de teoria de aberturas (Beta 73)',
        '# Fonte: lichess-org/chess-openings (arquivos a.tsv-e.tsv), CC0 1.0',
        f'# commit_fonte={source_commit}',
        f"# linhas={stats['lines']} invalidas={stats['invalid']} "
        f"posicoes={len(positions)} nomeadas={len(named)} "
        f"profundidade_max_meios_lances={stats['max_ply']}",
        '# formato: EPD [TAB ECO TAB nome]',
    ]
    rows = []
    for epd in sorted(positions):
        if epd in named:
            eco, name, _ply = named[epd]
            rows.append(f'{epd}\t{eco}\t{name}')
        else:
            rows.append(epd)
    payload = ('\n'.join(header + rows) + '\n').encode('utf-8')
    # mtime=0: geração determinística, diff limpo entre regenerações.
    # Beta 129 (500#405): escrita atomica (tmp + replace) — interrupcao
    # no meio nao deixa livro truncado no lugar do bom.
    tmp = args.output.with_suffix(args.output.suffix + '.tmp')
    with tmp.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', compresslevel=9,
                           fileobj=raw, mtime=0) as gz:
            gz.write(payload)
    tmp.replace(args.output)
    print(f"{args.output}: {args.output.stat().st_size} bytes, "
          f"{len(positions)} posições, {len(named)} nomeadas, "
          f"{stats['lines']} linhas ({stats['invalid']} inválidas), "
          f"profundidade máx. {stats['max_ply']} meios-lances")
    return 0


if __name__ == '__main__':
    sys.exit(main())
