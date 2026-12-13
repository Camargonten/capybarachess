"""Beta 224 (500#91/#411): confere o lockfile pinado com hashes.

Falha (exit 1) se:
- alguma dependencia direta do requirements.txt faltar no
  requirements.lock.txt ou estiver com versao diferente;
- o lock tiver entrada sem pin exato (==);
- o lock tiver nome repetido;
- algum pin do lock estiver sem hash, com hash fora do formato
  sha256:<64 hex> ou com hash repetido (Beta 289 final: o lock
  carrega o sha256 de todos os arquivos de cada versao no PyPI,
  gerado por scripts/generate_lockfile_hashes.py, e o CI/Docker
  instalam com --require-hashes).

Nao resolve nada da rede: so compara os dois arquivos do repo.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HASH_RE = re.compile(r'^--hash=sha256:([0-9a-f]{64})$')


def parse_pins(path, require_hashes=False):
    """({nome_normalizado: versao}, problemas) das linhas
    'nome==versao' do arquivo. Com require_hashes, as linhas de
    continuacao '--hash=sha256:...' sao conferidas e cada pin
    precisa de pelo menos um hash valido e nao repetido."""
    pins = {}
    hashes = {}
    problems = []
    current = None
    with open(path, encoding='utf-8') as f:
        for raw in f:
            line = raw.split('#', 1)[0].strip().rstrip('\\').strip()
            if not line:
                continue
            if line.startswith('--hash='):
                if not require_hashes:
                    problems.append(
                        '%s: hash fora do lock: %r' % (path, raw.strip()))
                    continue
                match = HASH_RE.match(line)
                if current is None:
                    problems.append(
                        '%s: hash sem pin anterior: %r'
                        % (path, raw.strip()))
                elif not match:
                    problems.append(
                        '%s: hash fora do formato sha256:<64 hex>: %r'
                        % (path, raw.strip()))
                elif match.group(1) in hashes[current]:
                    problems.append(
                        '%s: hash repetido em %s' % (path, current))
                else:
                    hashes[current].add(match.group(1))
                continue
            if '==' not in line:
                problems.append('%s: linha sem pin exato: %r' % (path, raw.strip()))
                current = None
                continue
            name, version = line.split('==', 1)
            key = name.strip().lower().replace('_', '-')
            version = version.strip()
            if key in pins:
                problems.append('%s: nome repetido: %s' % (path, key))
            pins[key] = version
            hashes.setdefault(key, set())
            current = key
    if require_hashes:
        for key in sorted(pins):
            if not hashes.get(key):
                problems.append('%s: pin sem hash: %s' % (path, key))
    return pins, problems


def main():
    req_path = os.path.join(ROOT, 'requirements.txt')
    lock_path = os.path.join(ROOT, 'requirements.lock.txt')
    direct, problems = parse_pins(req_path)
    lock, lock_problems = parse_pins(lock_path, require_hashes=True)
    problems += lock_problems
    for name, version in sorted(direct.items()):
        if name not in lock:
            problems.append('lock sem a direta %s==%s' % (name, version))
        elif lock[name] != version:
            problems.append(
                'lock diverge em %s: requirements=%s lock=%s'
                % (name, version, lock[name]))
    if problems:
        for problem in problems:
            print('FALHA', problem)
        return 1
    print('lockfile ok (%d diretas, %d pinadas no total, hashes ok)'
          % (len(direct), len(lock)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
