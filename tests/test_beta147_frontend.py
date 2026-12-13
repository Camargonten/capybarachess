"""Beta 147 (frente frontend, 500#258): botoes editar/denunciar DM na
tela (backend da Beta 146), selo "editada", assinatura que enxerga
edicao de mensagem antiga, alvos 44px e textos nos 7 idiomas.

Estrutural + node --check do script inline extraido.

python tests/test_beta147_frontend.py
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

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta, byte a byte.
check('body.beta-focus #connection-toast { bottom: calc(150px + '
      'env(safe-area-inset-bottom, 0px)); }' in tpl,
      'regra CSS do toast em modo foco preservada')

# --- Botoes na bolha: editar/apagar so na propria, denunciar na recebida
check('onclick="editOwnMessage(${mid})"' in tpl, 'botao editar na propria bolha')
check('onclick="reportMessage(${mid})"' in tpl, 'botao denunciar na bolha recebida')
check("const editButton = own && validId" in tpl, 'editar so p/ autor com id valido')
check("const reportButton = !own && validId" in tpl,
      'denunciar so p/ destinatario com id valido')
check("Number.isSafeInteger(mid) && mid > 0" in tpl, 'id numerico validado')
check("min-h-[44px] min-w-[44px]" in tpl, 'alvo de toque 44px nos botoes da DM')
check('min-h-[28px] min-w-[28px]' not in tpl.split('deleteOwnMessage')[0]
      .rsplit('loadMessages', 1)[-1],
      'apagar tambem saiu dos 28px')
check(tpl.count('aria-hidden="true"><path d="M17 3a2.8') == 1
      and 'M5 21V4m0 1h12' in tpl, 'icones SVG lapis/bandeira, sem emoji')

# --- Selo de editada + assinatura enxerga edicao antiga ----------------
check('message.edited_at' in tpl and "localizeStaticPhrase('editada')" in tpl,
      'selo (editada) quando edited_at vem do servidor')
check("messages.map(m => [m.id, m.edited_at || '', m.content]" in tpl,
      'assinatura inclui id+edited_at+texto de todas as mensagens')

# --- Funcoes: payloads batem com as rotas da Beta 146 ------------------
check("fetch(`/messages/${encodeURIComponent(mid)}/edit`" in tpl
      and 'body: JSON.stringify({ content })' in tpl,
      'POST /messages/<id>/edit com {content}')
check("fetch(`/messages/${encodeURIComponent(mid)}/report`" in tpl
      and 'body: JSON.stringify({ reason })' in tpl,
      'POST /messages/<id>/report com {reason}')
check('[...content].length > 500' in tpl, 'edicao respeita o teto de 500 do servidor')
check('[...reason].length > 200' in tpl, 'motivo respeita o teto de 200 do servidor')
check('editingMessageIds.has(mid)' in tpl and 'reportingMessageIds.has(mid)' in tpl,
      'trava anti duplo toque em editar/denunciar')
check('if (typed === null) return;' in tpl, 'cancelar o prompt nao chama o servidor')
check('content === current.trim()' in tpl, 'editar p/ o mesmo texto e no-op local')
check('dmMessageTexts.get(mid)' in tpl and 'dmMessageTexts.clear()' in tpl,
      'texto do prompt vem do mapa (nada embutido no onclick) e limpa na troca')
check('data.already_reported' in tpl, 'denuncia repetida avisa que ja denunciou')
# Conteudo da mensagem nunca entra cru no HTML/onclick.
check('${escapeHtml(message.content)}' in tpl, 'conteudo escapado na bolha')

# --- Textos nos 7 idiomas (pt fonte + 6 traducoes) ---------------------
m = re.search(r'const beta147Phrases = \{(.*?)\n        \};', tpl, re.S)
check(m is not None, 'bloco beta147Phrases presente')
block = m.group(1) if m else ''
for phrase in ('Editar mensagem', 'Denunciar mensagem', 'Denunciar',
               'editada', 'Motivo da denúncia (opcional):',
               'Não foi possível editar a mensagem.',
               'Não foi possível denunciar a mensagem.',
               'Mensagem denunciada. Obrigado por avisar.',
               'Você já denunciou esta mensagem.',
               'Mensagem inválida.', 'Mensagem não encontrada.'):
    line = next((ln for ln in block.splitlines()
                 if ln.strip().startswith(f"'{phrase}':")), '')
    check(line.count("', '") + line.count('", \'') >= 5 and line != '',
          f'frase nos 7 idiomas: {phrase}')
check("['en', 'es', 'fr', 'ru', 'de', 'hi'].forEach((lang, i) => {\n"
      "            for (const [source, translations] of "
      "Object.entries(beta147Phrases))" in tpl,
      'beta147Phrases registrada nos 6 idiomas alem do pt')

# --- node --check do script inline principal ---------------------------
scripts = re.findall(r'<script>(.*?)</script>', tpl, re.S)
big = max(scripts, key=len)
with tempfile.NamedTemporaryFile(
        'w', suffix='.js', delete=False, encoding='utf-8') as f:
    f.write(big)
    path = f.name
try:
    proc = subprocess.run(['node', '--check', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0,
          'node --check script inline'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
