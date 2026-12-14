"""Empacota a beta em ZIP sem vazar banco nem segredos (Beta 295).

Relato do Gabriel (revisao da 294, item 1 URGENTE): o capybara.db
local foi dentro do ZIP de entrega. O .gitignore/.dockerignore ja
ignoravam, mas o empacotamento manual nao. Este script e o unico
caminho de empacotamento: exclui *.db, *.db-wal, *.db-shm e .env
(so o .env.example entra) e, depois de escrever, reabre o ZIP e
falha (apagando o arquivo) se qualquer proibido tiver entrado.

Uso: python scripts/package_beta.py <saida.zip> [raiz_do_projeto]
Nao apaga nem altera o banco local: so nao o inclui no pacote.
"""
import fnmatch
import os
import sys
import zipfile

# Diretorios que nunca vao no pacote de entrega.
EXCLUDED_DIRS = {'.git', '__pycache__', 'venv', '.venv', '.stagged-uploads'}
# Arquivos proibidos em qualquer nivel da arvore.
FORBIDDEN_PATTERNS = ('*.db', '*.db-wal', '*.db-shm', '*.pyc')
# .env e variantes sao segredo; o exemplo documentado pode ir.
ALLOWED_ENV = '.env.example'


def is_forbidden(relpath):
    """True se o caminho relativo nao pode entrar no ZIP de entrega."""
    parts = relpath.split('/')
    if any(part in EXCLUDED_DIRS for part in parts[:-1]):
        return True
    name = parts[-1]
    if name == '.env' or (name.startswith('.env.') and name != ALLOWED_ENV):
        return True
    return any(fnmatch.fnmatch(name, pattern) for pattern in FORBIDDEN_PATTERNS)


def iter_package_files(root):
    """Lista (caminho_absoluto, caminho_no_zip) do que vai no pacote."""
    root = os.path.abspath(root)
    base = os.path.basename(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDED_DIRS)
        for filename in sorted(filenames):
            abspath = os.path.join(dirpath, filename)
            relpath = os.path.relpath(abspath, root).replace(os.sep, '/')
            if is_forbidden(relpath):
                continue
            yield abspath, f'{base}/{relpath}'


def build_package(root, output_zip):
    """Escreve o ZIP e confere o conteudo; devolve a lista de entradas."""
    entries = []
    with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
        for abspath, arcname in iter_package_files(root):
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
    print(f'{output}: {len(built)} entradas, sem .db/.env')
