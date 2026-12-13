"""Beta 289 final (500#91/#411): gera os hashes do lockfile.

Le os pins de requirements.lock.txt, busca no PyPI (JSON publico da
versao exata) o sha256 de TODOS os arquivos daquela versao — wheels
de todas as plataformas/Pythons e o sdist — e reescreve o lock no
formato que o pip aceita com --require-hashes:

    Flask==3.1.3 \\
        --hash=sha256:<...> \\
        --hash=sha256:<...>

Incluir todos os arquivos (e nao so o wheel da maquina que gerou) e
o que torna o lock valido ao mesmo tempo no Python 3.12 da VM e no
3.14 do deploy/CI: o pip confere o hash do arquivo que ele baixar,
seja qual for a plataforma. Saida deterministica (pins e hashes
ordenados), entao rodar de novo sem mudar pin nao gera diff.

Uso (exige rede, so para regenerar; o CI nao roda isto):
    python3 scripts/generate_lockfile_hashes.py
"""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK_PATH = os.path.join(ROOT, 'requirements.lock.txt')

HEADER = """\
# Beta 289 final (500#91/#411): lockfile pinado com hashes.
# Diretas + transitivas resolvidas do requirements.txt, com o sha256
# de TODOS os arquivos de cada versao no PyPI (wheels de todas as
# plataformas/Pythons + sdist) — valido no Python 3.12 da VM e no
# 3.14 do deploy/CI com `pip install --require-hashes -r
# requirements.lock.txt`. Regenerar (exige rede):
#   python3 scripts/generate_lockfile_hashes.py
# O CI confere pins e hashes sem rede: scripts/check_lockfile.py.
"""


def read_pins(path):
    """[(nome, versao)] das linhas 'nome==versao', ignorando os
    hashes/continuacoes de um lock ja gerado (idempotente)."""
    pins = []
    with open(path, encoding='utf-8') as fh:
        for raw in fh:
            line = raw.split('#', 1)[0].strip().rstrip('\\').strip()
            if not line or line.startswith('--hash='):
                continue
            if '==' not in line:
                raise SystemExit('linha sem pin exato no lock: %r' % raw)
            name, version = line.split('==', 1)
            pins.append((name.strip(), version.strip()))
    return pins


def fetch_hashes(name, version):
    """sha256 de todos os arquivos da versao exata no PyPI."""
    url = 'https://pypi.org/pypi/%s/%s/json' % (name, version)
    with urllib.request.urlopen(url, timeout=60) as resp:
        data = json.load(resp)
    hashes = sorted({f['digests']['sha256'] for f in data['urls']})
    if not hashes:
        raise SystemExit('PyPI sem arquivos para %s==%s' % (name, version))
    return hashes


def main():
    pins = read_pins(LOCK_PATH)
    blocks = []
    for name, version in sorted(pins, key=lambda p: p[0].lower()):
        hashes = fetch_hashes(name, version)
        lines = ['%s==%s \\' % (name, version)]
        for i, digest in enumerate(hashes):
            suffix = ' \\' if i < len(hashes) - 1 else ''
            lines.append('    --hash=sha256:%s%s' % (digest, suffix))
        blocks.append('\n'.join(lines))
        print('%s==%s: %d hashes' % (name, version, len(hashes)))
    with open(LOCK_PATH, 'w', encoding='utf-8') as fh:
        fh.write(HEADER + '\n'.join(blocks) + '\n')
    print('requirements.lock.txt reescrito com %d pins.' % len(pins))
    return 0


if __name__ == '__main__':
    sys.exit(main())
