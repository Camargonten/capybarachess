"""Beta 159 (frontend): textos das decisoes de Gabriel nos 7 idiomas.

Desafio direto so entre amigos (erro claro do servidor traduzido no
feedback, que ja passa por localizeStaticPhrase), espectador livre
(texto vazio da lista ao vivo sem falar so de amigos) e o erro de
assistir sem conta. Sem polling novo, sem tela nova.

python tests/test_beta159_frontend.py
"""
import collections
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


tpl = read('templates', 'index.html', 'index.html')
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')
check('        body.beta-focus #connection-toast { bottom: '
      'calc(150px + env(safe-area-inset-bottom, 0px)); }' in tpl,
      'toast de conexao em modo foco intacto')
ids = re.findall(r'\bid="([^"]+)"', tpl)
dups = [k for k, v in collections.Counter(ids).items() if v > 1]
check(not dups, f'IDs sem duplicar ({len(ids)} ids, dup={dups[:5]})')

# Cada texto novo: chave pt nos 4 dicionarios (en/es/fr, ru, de, hi).
for frase in (
        'Desafio direto é só entre amigos. Adicione este jogador '
        'como amigo para desafiar.',
        'Entre na sua conta para assistir a esta partida.',
        'Nenhuma partida ao vivo agora.'):
    check(tpl.count(f"'{frase}':") >= 6,  # Beta 293: feature+additional
          f'7 idiomas (4 dicionarios): {frase[:44]}')

# Traducoes presentes (nao so a chave repetida).
for trecho in (
        'Direct challenges are for friends only.',
        'El desafío directo es solo entre amigos.',
        'Le défi direct est réservé aux amis.',
        'Прямой вызов — только между друзьями.',
        'Direkte Herausforderungen sind nur unter Freunden möglich.',
        'सीधी चुनौती केवल मित्रों के बीच होती है।',
        'Sign in to watch this game.',
        'No live games right now.'):
    check(trecho in tpl, f'traducao: {trecho[:44]}')

# Erro do servidor chega traduzido: feedback do desafio localiza.
check('element.textContent = localizeStaticPhrase(message);' in tpl,
      'feedback do desafio traduz erro do servidor')
# Lista ao vivo: vazio fala de partida, nao so de amigo.
# Ciclo 6: vazio ilustrado via emptyStateNode (frase localizada dentro)
check("emptyStateNode(" in tpl
      and "'Nenhuma partida ao vivo agora.'));" in tpl
      and "localizeStaticPhrase('Nenhum amigo está em partida agora.')"
      not in tpl,
      'vazio da lista ao vivo sem restringir a amigos')

scripts = re.findall(r'<script>(.*?)</script>', tpl, re.S)
big = max(scripts, key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(big)
    path = f.name
try:
    proc = subprocess.run(['node', '--check', path],
                          capture_output=True, text=True, timeout=60)
    check(proc.returncode == 0, 'node --check script inline'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
