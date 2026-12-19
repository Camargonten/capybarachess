"""Integracao 3 (frente E/E1): empacotador barra symlink e nomes novos.

Arvore falsa com valores ficticios; rodar da raiz do jogo:
    python3 tests/test_integracao3_empacotador.py
"""
import importlib.util
import os
import pathlib
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    'package_beta', ROOT / 'scripts' / 'package_beta.py')
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)

for rel in ('id_rsa', 'sub/id_ed25519', 'credentials.json', 'token.txt',
            '.envrc', '.env', 'cert.crt', 'backup.tar.gz',
            'backup_atualizar_1/app.py', 'dump.sql', 'dump.dump',
            'coverage.xml', '.DS_Store', 'print.png',
            'screenshot-1.jpg', 'captura.webp', 'sub/print.png'):
    assert pkg.is_forbidden(rel), rel
# Legitimos que nao podem cair na trava nova:
for rel in ('app.py', '.env.example', 'static/icons/icon-192.png',
            'core/data/opening_book.tsv.gz', 'scripts/backup_sqlite.py'):
    assert not pkg.is_forbidden(rel), rel

with tempfile.TemporaryDirectory() as tmp:
    fake = pathlib.Path(tmp) / 'capybara-chess-beta'
    (fake / 'static').mkdir(parents=True)
    for name in ('app.py', '.env.example', 'id_rsa', 'print.png'):
        (fake / name).write_text('x')
    (fake / 'static' / 'icon-192.png').write_text('x')
    entries = pkg.build_package(str(fake), os.path.join(tmp, 'p.zip'))
    assert entries == ['capybara-chess-beta/.env.example',
                       'capybara-chess-beta/app.py',
                       'capybara-chess-beta/static/icon-192.png'], entries
    outside = pathlib.Path(tmp) / 'fora.txt'
    outside.write_text('ficticio')
    os.symlink(outside, fake / 'inocente.txt')
    try:
        pkg.build_package(str(fake), os.path.join(tmp, 'p2.zip'))
    except SystemExit:
        pass
    else:
        raise AssertionError('symlink para fora foi aceito')
print('empacotador do jogo ok')
