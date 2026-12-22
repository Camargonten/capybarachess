"""Empacota a beta em ZIP sem vazar banco nem segredos.

O empacotamento manual ja vazou o capybara.db local (Beta 295) e a
auditoria da 4a rodada (frente E, E1) provou vazamento por symlink
para fora da arvore e por nomes nao listados (id_rsa, credentials,
.envrc, backup/dump, print de analise). Este script e o unico
caminho de empacotamento:

- RECUSA (falha alto, sem gerar ZIP) qualquer symlink ou arquivo
  nao-regular na arvore: symlink copia o conteudo do destino, que
  pode estar fora do projeto. Se um asset legitimo virar symlink,
  copie o arquivo de verdade para dentro da arvore.
- Exclui banco, .env/.envrc (so o .env.example entra), chave/
  certificado (com ou sem extensao: id_rsa*, credentials*, token*),
  log, backup/dump, pacote aninhado, cobertura, .DS_Store e imagem
  com nome de print/captura/screenshot (print de analise nao vai
  no ZIP de entrega; icone legitimo de static/ nao tem esse nome).
- Unica excecao de arquivo compactado: o livro de aberturas
  core/data/opening_book.tsv.gz, dado legitimo do jogo.
- Depois de escrever, reabre o ZIP e falha (apagando o arquivo) se
  qualquer proibido tiver entrado.

Uso: python scripts/package_beta.py <saida.zip> [raiz_do_projeto]
Nao apaga nem altera o banco local: so nao o inclui no pacote.
"""
import fnmatch
import os
import re
import stat
import sys
import zipfile

# Diretorios que nunca vao no pacote de entrega.
EXCLUDED_DIRS = {'.git', '__pycache__', 'venv', '.venv', '.stagged-uploads',
                 '.vscode', '.idea', 'htmlcov', '.pytest_cache',
                 '.mypy_cache', '.ssh', '.aws', '.gnupg', 'node_modules'}
# Diretorios de backup (backup_atualizar_1/app.py vazou na prova E1).
EXCLUDED_DIR_PATTERNS = ('backup_atualizar_*', 'backup-*', '*_backup',
                         'backups')
# Arquivos proibidos em qualquer nivel da arvore.
FORBIDDEN_PATTERNS = (
    '*.db', '*.db-wal', '*.db-shm', '*.sqlite', '*.sqlite3', '*.pyc',
    '*.pem', '*.key', '*.keystore', '*.jks', '*.p12', '*.pfx',
    '*.crt', '*.cer', '*.der', '*.ppk', '*.gpg',
    'id_rsa*', 'id_ed25519*', 'id_ecdsa*', 'id_dsa*',
    '*credentials*', '*credential*', 'token.txt', 'token.json',
    '*_token.*', 'token_*.*', 'secrets.json', 'secrets.yaml',
    'secrets.yml', 'secrets.toml', '.netrc', '.npmrc', '.pypirc',
    '*.log', '*.bak', '*.bak*', '*.backup', '*.tmp',
    '*.zip', '*.tar', '*.tar.*', '*.tgz', '*.gz', '*.bz2', '*.xz',
    '*.7z', '*.rar',
    '*.sql', '*.dump', '*.pgdump',
    '.coverage', '.coverage.*', 'coverage.xml', 'sbom.cdx.json',
    'settings.json', '.ds_store', 'thumbs.db', 'desktop.ini',
    '*.env',
)
# .env e variantes sao segredo; o exemplo documentado pode ir.
ALLOWED_ENV = '.env.example'
# Dado legitimo compactado (livro de aberturas); qualquer outro
# .gz/.tar e backup/pacote aninhado e fica fora.
ALLOWED_PATHS = {'core/data/opening_book.tsv.gz'}
_IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp'}
_PRINT_TOKENS = {'print', 'prints', 'screenshot', 'screenshots',
                 'captura', 'capturas', 'printscreen', 'screencapture'}


def _is_print_image(name):
    stem, ext = os.path.splitext(name)
    if ext not in _IMAGE_EXTS:
        return False
    tokens = [t for t in re.split(r'[^a-z0-9]+', stem) if t]
    if any(t in _PRINT_TOKENS for t in tokens):
        return True
    # screenshot-1, captura_tela, print2026: prefixo colado no numero.
    return stem.startswith(('screenshot', 'captura', 'printscreen'))


def is_forbidden(relpath):
    """True se o caminho relativo nao pode entrar no ZIP de entrega."""
    relpath = relpath.replace('\\', '/')
    while relpath.startswith('./'):
        relpath = relpath[2:]
    if relpath.lower() in ALLOWED_PATHS:
        return False
    parts = relpath.split('/')
    for part in parts[:-1]:
        low = part.lower()
        if low in EXCLUDED_DIRS:
            return True
        if any(fnmatch.fnmatch(low, p) for p in EXCLUDED_DIR_PATTERNS):
            return True
    name = parts[-1].lower()
    if name == ALLOWED_ENV:
        return False
    if name in ('.env', '.envrc') or name.startswith('.env.'):
        return True
    # backup/dump como arquivo de dados (backup_sqlite.py e codigo
    # legitimo e continua entrando).
    if name.startswith(('backup', 'dump')) and not name.endswith('.py'):
        return True
    if _is_print_image(name):
        return True
    return any(fnmatch.fnmatch(name, pattern)
               for pattern in FORBIDDEN_PATTERNS)


def iter_package_files(root):
    """Lista (caminho_absoluto, caminho_no_zip) do que vai no pacote.

    Symlink (arquivo ou diretorio) e arquivo nao-regular levantam
    SystemExit: seguir symlink copiaria conteudo de fora da arvore
    para dentro do ZIP sem o nome denunciar (prova E1).
    """
    root = os.path.realpath(root)
    base = os.path.basename(root)
    refused = []
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for dirname in sorted(dirnames):
            full = os.path.join(dirpath, dirname)
            if os.path.islink(full):
                refused.append(os.path.relpath(full, root))
            elif dirname.lower() in EXCLUDED_DIRS or any(
                    fnmatch.fnmatch(dirname.lower(), p)
                    for p in EXCLUDED_DIR_PATTERNS):
                continue
            else:
                kept.append(dirname)
        dirnames[:] = kept
        for filename in sorted(filenames):
            abspath = os.path.join(dirpath, filename)
            relpath = os.path.relpath(abspath, root).replace(os.sep, '/')
            if os.path.islink(abspath) or not stat.S_ISREG(
                    os.lstat(abspath).st_mode):
                refused.append(relpath)
                continue
            # Defesa extra: destino real tem de estar dentro da raiz.
            if os.path.commonpath([root, os.path.realpath(abspath)]) != root:
                refused.append(relpath)
                continue
            if is_forbidden(relpath):
                continue
            # Beta 356: ZIP aninhado sem extensao (arquivo '--help'
            # de 6,6 MB entrou na 355) nao casa '*.zip'. Magic
            # PK\x03\x04 em arquivo nao permitido = pacote aninhado.
            if relpath.lower() not in ALLOWED_PATHS:
                with open(abspath, 'rb') as fh:
                    if fh.read(4) == b'PK\x03\x04':
                        refused.append(relpath)
                        continue
            found.append((abspath, f'{base}/{relpath}'))
    if refused:
        raise SystemExit(
            'Pacote recusado: symlink/arquivo nao-regular na arvore '
            f'(copie o conteudo para dentro ou remova): {sorted(refused)}')
    return found


def build_package(root, output_zip):
    """Escreve o ZIP e confere o conteudo; devolve a lista de entradas."""
    files = iter_package_files(root)
    entries = []
    with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
        for abspath, arcname in files:
            zf.write(abspath, arcname)
            entries.append(arcname)
    # Conferencia pos-escrita: se algo proibido entrou, o pacote nao
    # pode ser entregue -- apaga e falha alto.
    with zipfile.ZipFile(output_zip) as zf:
        bad = [name for name in zf.namelist()
               if is_forbidden(name.split('/', 1)[1] if '/' in name else name)]
        broken = zf.testzip()
    if bad or broken:
        os.remove(output_zip)
        raise SystemExit(f'Pacote recusado: proibidos={bad} corrompido={broken}')
    return entries


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    output = sys.argv[1]
    project_root = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    built = build_package(project_root, output)
    print(f'{output}: {len(built)} entradas, sem banco/segredo/log/backup/print')
