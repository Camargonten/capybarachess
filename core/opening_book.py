"""Banco de teoria de aberturas (Livro) — Beta 75.

Os dados vivem separados do código em ``core/data/opening_book.tsv.gz``
(gerado por ``tools/build_opening_book.py`` a partir dos TSVs CC0 do
repositório ``lichess-org/chess-openings``; fonte e licença em
``AVALIACAO.md``). Cada linha do arquivo é uma posição de teoria em
EPD, opcionalmente com ECO e nome da abertura quando a posição é o
fim de uma linha nomeada.

A detecção é **por posição**, não por prefixo da partida: transposição
que chega à mesma posição teórica também é Livro. O carregamento é
preguiçoso (só na primeira análise), uma única vez por processo, e o
arquivo compactado tem dezenas de KB — leve para o Render grátis.
"""
import gzip
import hashlib
import logging
import re
import threading
import time
from pathlib import Path

import chess

_DATA_PATH = Path(__file__).resolve().parent / 'data' / 'opening_book.tsv.gz'
# Beta 136 (500#370): checksum esperado do banco gerado. Arquivo
# trocado/corrompido nao vira teoria silenciosa: divergiu, loga e
# o livro fica vazio (fallback legado segue). Rebuild do livro
# (tools/build_opening_book.py) atualiza esta constante junto.
# Beta 226 (500#406): checksum do rebuild com commit fixado.
_EXPECTED_SHA256 = '4809f843079b15d53a52bcc45751adf66751ed2772897bb63379529af082921f'
# Beta 139 (500#406): origem reproduzivel num lugar so. O banco
# anterior foi gerado antes do registro do commit (desconhecido);
# a Beta 226 reconstruiu o livro dos TSVs CC0 num commit fixado e
# provou conteudo identico (7982 posicoes, 3865 nomeadas, 0
# diferencas) — o arquivo novo so ganha a linha commit_fonte no
# cabecalho. Rebuilds seguem exigindo --source-commit.
BOOK_SOURCE = {
    'repository': 'lichess-org/chess-openings',
    'files': 'a.tsv-e.tsv',
    'license': 'CC0 1.0',
    'source_commit': '48a8c0e733facfdc9a3723fe882e51ec28014074',
    'sha256': _EXPECTED_SHA256,
}
logger = logging.getLogger('capybara_book')
_ECO_RE = re.compile(r'^[A-E][0-9]{2}$')
# EPD: peças, vez, roques, en passant (sem contadores de lance).
# Beta 133 (500#369): roque em ordem canonica sem repeticao.
_EPD_RE = re.compile(
    r'^[1-8pnbrqkPNBRQK/]+ [wb] (?:-|K?Q?k?q?) (?:-|[a-h][36])$')

_lock = threading.Lock()
_positions = None      # set[str] de EPDs de teoria
_named = None          # dict[epd, (eco, nome)] das linhas nomeadas
_stats = {'positions': 0, 'named': 0, 'loaded': False}
_failed_at = 0.0  # Beta 125: cache negativo (monotonic) da falha de carga


def _load():
    """Carrega o banco uma vez; arquivo ausente/corrompido = livro vazio.

    Nunca derruba a análise: sem banco, nenhum lance é Livro pelo
    banco (o chamador pode usar o fallback legado de prefixos).
    """
    global _positions, _named, _failed_at
    if _positions is not None:
        return
    # Beta 125: arquivo corrompido era relido a CADA posicao (analise de
    # 240 lances gastava ~90s so tentando carregar o livro). Falha fica
    # em cache por 120s; depois tenta de novo (falha transitoria cura).
    if _failed_at and time.monotonic() - _failed_at < 120:
        return
    with _lock:
        if _positions is not None:
            return
        if _failed_at and time.monotonic() - _failed_at < 120:
            return
        positions = set()
        named = {}
        try:
            # So o arquivo empacotado tem checksum conhecido; caminho
            # trocado (teste/ferramenta) segue a validacao estrutural.
            digest = hashlib.sha256(_DATA_PATH.read_bytes()).hexdigest() \
                if _DATA_PATH.name == 'opening_book.tsv.gz' else _EXPECTED_SHA256
            if digest != _EXPECTED_SHA256:
                logger.warning('Banco de aberturas com checksum divergente; livro desativado.')
                raise ValueError('checksum do livro divergente')
        except (OSError, ValueError):
            _failed_at = time.monotonic()
            return
        try:
            with gzip.open(_DATA_PATH, 'rt', encoding='utf-8') as handle:
                line_number = 0
                while True:
                    # Beta 75: leitura com teto por linha — uma linha
                    # gigante (gzip bomb de uma linha só) não pode
                    # estourar a memória antes do limite de linhas.
                    raw = handle.readline(4097)
                    if not raw:
                        break
                    # Beta 139 (500#381): conta a linha FISICA antes do
                    # desvio da gigante — milhoes de linhas >4KB nunca
                    # atingiam o teto de 100 mil e o descarte em pedacos
                    # nao tinha teto de bytes.
                    line_number += 1
                    if line_number > 100_000:
                        raise ValueError('banco de aberturas grande demais')
                    if len(raw) > 4096:
                        # Beta 111 (#203): linha gigante é pulada (consome
                        # até o fim dela em pedaços), não descarta o banco
                        # inteiro nem força recarga a cada análise.
                        skipped = len(raw)
                        while raw and not raw.endswith('\n'):
                            raw = handle.readline(4097)
                            skipped += len(raw)
                            if skipped > 33_554_432:  # 32 MiB numa linha
                                raise ValueError('linha do livro grande demais')
                        continue
                    line = raw.rstrip('\n')
                    if not line or line.startswith('#'):
                        continue
                    parts = line.split('\t')
                    epd = parts[0].strip()
                    if not _EPD_RE.match(epd):
                        continue  # linha podre não entra no banco
                    try:
                        # Regex sozinha aceita posição impossível; a
                        # validação do tabuleiro fecha essa porta.
                        _board = chess.Board(epd)
                        if not _board.is_valid():
                            continue
                        # Beta 133 (500#369): grava o EPD canonico (a
                        # consulta usa board.epd()); en passant sem
                        # captura possivel ou roque fora de ordem
                        # ficavam inalcancaveis para sempre.
                        epd = _board.epd()
                    except (ValueError, AssertionError):
                        continue
                    positions.add(epd)
                    if len(parts) == 3 and epd not in named:
                        eco, name = parts[1].strip(), parts[2].strip()
                        # Beta 75: nome com controle/DEL ou coluna extra
                        # é linha podre; duplicado não sobrescreve o
                        # nome já validado.
                        if (_ECO_RE.match(eco) and name
                                and len(name) <= 200
                                and not any(ord(ch) < 32 or ord(ch) == 127
                                            for ch in name)):
                            named[epd] = (eco, name)
        except (OSError, EOFError, UnicodeDecodeError, ValueError):
            # Beta 95/125: falha transitoria nao fixa livro vazio ate
            # reiniciar, mas tambem nao relê o arquivo a cada posicao:
            # cache negativo de 120s e tenta de novo depois.
            _failed_at = time.monotonic()
            return
        # Beta 111 (#204): a posição inicial é teoria por definição —
        # sem ela, book_info(Board()) era None e o 1º lance só contava
        # Livro pelo pouso, não pela partida da posição inicial.
        positions.add(chess.Board().epd())
        _positions, _named = positions, named
        _failed_at = 0.0
        _stats.update(positions=len(positions), named=len(named),
                      loaded=bool(positions))


def book_info(board: chess.Board):
    """Info de livro da posição, ou ``None`` se fora da teoria.

    Retorna ``{'eco': str|None, 'name': str|None}``: ECO/nome só
    quando a posição é o fim de uma linha nomeada do banco.
    """
    # Beta 128 (500#371): board None/texto/corrompido é "fora do livro",
    # não AttributeError derrubando a análise inteira.
    if not isinstance(board, chess.Board):
        return None
    _load()
    if not _positions:  # Beta 99: banco ausente/corrompido cai no fallback, sem TypeError
        return None
    epd = board.epd()
    if epd not in _positions:
        return None
    eco, name = _named.get(epd, (None, None))
    return {'eco': eco, 'name': name}


def is_book_position(board: chess.Board) -> bool:
    return book_info(board) is not None


def warm_opening_book() -> bool:
    """Ciclo 4: aquece o livro (carga unica) fora do orcamento da
    analise. A 1a analise apos o deploy pagava a leitura/validacao
    do banco dentro do relogio do orcamento e degradava (menos
    buscas, accuracy diferente da 2a analise quente —
    test_beta141). Carga unica nao e custo da partida: quem chama
    aquece antes de abrir o relogio. Devolve se o livro carregou;
    falha segue o cache negativo de _load (livro vazio, fallback)."""
    _load()
    return bool(_stats['loaded'])


def opening_book_stats() -> dict:
    """Contadores do banco (para testes/documentação/diagnóstico)."""
    _load()
    return {**_stats, 'source': dict(BOOK_SOURCE)}
