"""Beta 153 (frente frontend): 300#295/500#499 alvos de toque que
escapavam da regra global de 44px.

1. Acoes da mensagem do clube (curtir/fixar/excluir) tinham
   min-h-[36px] min-w-[36px]: a classe utilitaria vence a regra
   global button{min-height:44px} por especificidade, entao o alvo
   real era 36px. Agora 44px e fonte 11px -> 12px (text-xs).
2. Os 3 <summary> restantes (Mais do clube, Gerenciar clube,
   Atalhos de teclado) nao tinham altura minima (~16px de alvo);
   agora min-h-[44px] + leading-[44px] (sem display:flex, que
   esconderia o marcador nativo — estes nao tem seta via ::after
   como blocked/muted) e o custom.css ganha summary{min-height:44px}
   para summaries futuros nao escaparem.

Auditoria: nenhum min-h/min-w abaixo de 44px sobra em elemento
interativo do template/JS de static/ (o unico restante e o
#bot-speech, div de status nao interativa, min-h-[38px]).
Sem texto novo visivel (sem i18n novo), sem emoji, sem polling.

python tests/test_beta153_frontend.py
"""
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
custom_css = read('static', 'capybara-custom.css')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- Acoes da mensagem do clube em 44px/12px ---------------------------
check('min-h-[36px]' not in tpl and 'min-w-[36px]' not in tpl,
      'nenhum alvo explicito de 36px sobra no template')
acoes = re.findall(
    r'class="min-h-\[44px\] min-w-\[44px\] text-xs [^"]*"', tpl)
check(len(acoes) == 3,
      f'3 acoes do chat do clube em 44px/text-xs ({len(acoes)})')
for trecho in ("messages/${safeId(m.id)}/like",
               "/pin', {message_id: ${safeId(m.id)}}",
               "messages/${safeId(m.id)}/delete"):
    check(trecho in tpl, f'acao preservada: {trecho[:38]}')
# Seguranca: rotulos seguem escapados e ids seguem via safeId.
check("aria-label=\"${escapeHtml(localizeStaticPhrase('Curtir'))}\""
      in tpl
      and "aria-label=\"${escapeHtml(localizeStaticPhrase("
          "'Excluir mensagem'))}\"" in tpl,
      'aria-labels das acoes seguem escapados (escapeHtml)')

# --- Summaries: todos com alvo de 44px ---------------------------------
summaries = re.findall(r'<summary[^>]*>', tpl)
check(len(summaries) == 6, f'6 summaries no HTML ({len(summaries)})')
check(all('min-h-[44px]' in s for s in summaries),
      'todo summary com min-h-[44px]')
for rotulo in ('Mais do clube', 'Gerenciar clube',
               'Atalhos de teclado'):
    linha = next((ln for ln in tpl.splitlines()
                  if f'>{rotulo}</summary>' in ln), '')
    check('min-h-[44px] cursor-pointer' in linha
          and 'leading-[44px]' in linha and 'flex' not in linha,
          f'summary alinhado em 44px: {rotulo}')
check('summary { min-height: 44px; }' in custom_css,
      'regra global summary 44px no custom.css (futuros cobertos)')
# Beta 165: as duas regras identicas do custom.css viraram uma so
# (min-height + min-width na mesma regra); o pino acompanha a fusao.
check('button, .choice, select {\n    min-height: 44px;' in custom_css
      and 'min-width: 44px;' in custom_css,
      'regra global de botao 44px intacta (fundida na Beta 165)')

# --- Auditoria: min-h/min-w < 44 so em nao-interativo ------------------
fontes = {'template': tpl}
for nome in os.listdir(os.path.join(ROOT, 'static')):
    if nome.endswith('.js'):
        fontes[nome] = read('static', nome)
pequenos = []
for nome, texto in fontes.items():
    for m in re.finditer(r'min-[hw]-\[(\d+)px\]', texto):
        if int(m.group(1)) < 44:
            ini = max(0, m.start() - 160)
            pequenos.append((nome, m.group(0), texto[ini:m.start()]))
check(len(pequenos) == 1 and pequenos[0][1] == 'min-h-[38px]'
      and 'id="bot-speech"' in pequenos[0][2],
      'unico min-* <44px restante e o #bot-speech (status, nao '
      f'interativo): {[(n, v) for n, v, _ in pequenos]}')

# Sem emoji nos trechos alterados (classes/rotulos ja existiam).
trechos = ' '.join(acoes + summaries)
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]', trechos),
      'sem emoji nos trechos alterados')

# IDs: nenhum duplicado no HTML inteiro.
ids = re.findall(r'id="([^"]+)"', tpl)
dup = sorted({i for i in ids if ids.count(i) > 1})
check(not dup, f'IDs duplicados no HTML = 0 ({len(ids)} ids)'
      + ('' if not dup else ' :: ' + ', '.join(dup)))

# --- node --check do script inline principal (template literal das
# acoes do clube vive nele) ---------------------------------------------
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
          + ('' if proc.returncode == 0
             else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
