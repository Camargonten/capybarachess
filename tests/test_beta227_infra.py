"""Beta 227 (infra): gitleaks no CI fecha o item 92 da MELHORIAS_500.

O item pedia as quatro pernas de seguranca de CI: Dependabot
(Beta 134), pip-audit + SBOM (Beta 138), CodeQL Python+JS
(Betas 139/146) e gitleaks — que seguia fora porque a action
oficial exige licenca para organizacoes. A Beta 227 usa o
binario oficial (MIT) pinado por versao + sha256 conferido no
release, com allowlist estreita (.gitleaks.toml) so para as
senhas sinteticas de teste/CI. Sem `uses:` novo: o pin por SHA
das actions (Beta 223) nao muda.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_infra.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as handle:
        return handle.read()


ci = read('.github', 'workflows', 'deploy.yml')

# --- gitleaks pinado por versao + sha256 no CI ------------------------------
check('gitleaks_8.30.1_linux_x64.tar.gz' in ci,
      'CI baixa o binario gitleaks v8.30.1 pinado')
check(re.search(r'[0-9a-f]{64}', ci) is not None
      and 'sha256sum -c -' in ci,
      'CI confere o sha256 do binario antes de rodar')
check('/tmp/gitleaks detect' in ci or 'gitleaks detect' in ci,
      'CI roda gitleaks detect no repositorio')

# --- allowlist estreita: so fixtures sinteticas conhecidas ------------------
cfg = read('.gitleaks.toml')
check(r"senha-forte-\d+" in cfg,
      'allowlist cobre as senhas sinteticas senha-forte-<beta>')
check('ci-only-secret' in cfg,
      'allowlist cobre o segredo descartavel do CI')
check('[allowlist]' in cfg,
      '.gitleaks.toml declara a allowlist')

# --- as outras tres pernas do item 92 seguem presentes ----------------------
dep = read('.github', 'dependabot.yml')
check('package-ecosystem: pip' in dep
      and 'package-ecosystem: github-actions' in dep
      and 'package-ecosystem: docker' in dep,
      'Dependabot semanal pip/actions/docker presente')
check('pip-audit' in ci, 'pip-audit presente no CI')
codeql = read('.github', 'workflows', 'codeql.yml')
check('languages: python, javascript-typescript' in codeql,
      'CodeQL Python+JS presente')

if errors:
    print('\n%d verificacao(oes) falharam' % len(errors))
    sys.exit(1)
print('\ninfra Beta 227 ok')
