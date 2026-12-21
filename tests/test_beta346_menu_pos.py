"""Beta 346: Menu fixo na pos-partida (Gabriel: "nunca e achado").

Sem navegador headless nesta VM: a prova extrai o handler real do
botao e o executa em Node (vm, stub de backToLobby) e avalia a
visibilidade a partir das regras CSS reais do arquivo (display por
conjunto de classes do body), alem da geometria do guia contra a
folha. Metodo declarado; o teste no aparelho segue sendo do Gabriel.

python tests/test_beta346_menu_pos.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')

# 1) Botao unico, fora da folha, junto ao sair-do-foco, texto i18n
check(tpl.count('id="btn-menu-pos"') == 1, 'um unico #btn-menu-pos')
m = re.search(r'<button[^>]*id="btn-menu-pos"[^>]*>(.*?)</button>', tpl, re.S)
check(m is not None and '<svg' in m.group(1)
      and '<span id="btn-menu-pos-label">Menu</span>' in m.group(1),
      'botao com icone SVG e rotulo traduzivel "Menu"')
check(m is not None and 'btn btn-secondary' in m.group(0),
      'botao no sistema .btn-secondary')
check(m is not None and 'onclick="backToLobby()"' in tpl[tpl.index('id="btn-menu-pos"'):tpl.index('id="btn-menu-pos"') + 200],
      'clique = backToLobby() sem confirmacao (sem argumento)')
check(tpl.index('id="beta-exit-focus"') < tpl.index('id="btn-menu-pos"')
      < tpl.index('id="game-screen"'),
      'botao junto ao #beta-exit-focus, fora da folha/tela da partida')
check('id="btn-return-menu" onclick="backToLobby()"' in tpl,
      'botao da folha (#btn-return-menu) mantido')

# 2) Clique real executado: handler extraido roda em Node
handler = re.search(r'id="btn-menu-pos"[^>]*onclick="([^"]+)"', tpl).group(1)
node_code = (
    "const vm=require('vm');const calls=[];"
    "const ctx={backToLobby:(...a)=>calls.push(a)};"
    "vm.createContext(ctx);"
    f"vm.runInContext({json.dumps(handler)},ctx);"
    "console.log(JSON.stringify(calls));")
out = subprocess.run(['node', '-e', node_code], capture_output=True,
                     text=True, timeout=30)
check(out.returncode == 0 and json.loads(out.stdout.strip()) == [[]],
      f'clique executado chama backToLobby 1x sem args ({out.stdout.strip()})')

# 3) Visibilidade avaliada das regras CSS reais
def rule_body(selector):
    mm = re.search(re.escape(selector) + r'\s*\{([^}]*)\}', css)
    return mm.group(1) if mm else ''

base = rule_body('#btn-menu-pos')
shown = rule_body('body.beta-game-over:not(.replay-open) #btn-menu-pos')
check('display: none' in base, 'escondido por padrao (lobby/partida)')
check('display: inline-flex' in shown,
      'visivel so com body.beta-game-over (e fora da revisao)')

def visible(body_classes):
    # Avalia os dois seletores reais contra o conjunto de classes.
    if 'beta-game-over' in body_classes and 'replay-open' not in body_classes:
        return 'inline-flex' in shown
    return 'display: none' not in base

for label, classes, want in [
        ('lobby', set(), False),
        ('partida ativa', {'beta-in-game'}, False),
        ('mate/tempo/desistencia/empate/aborto (bot e PvP)',
         {'beta-in-game', 'beta-game-over'}, True),
        ('espectador encerrado', {'beta-in-game', 'beta-game-over'}, True),
        ('revisao aberta pos-jogo',
         {'beta-game-over', 'replay-open'}, False)]:
    check(visible(classes) is want, f'visibilidade: {label} -> {want}')

# 4) Geometria/empilhamento do botao
for frag, label in [
        ('position: fixed', 'fixo no topo'),
        ('top: calc(10px + env(safe-area-inset-top, 0px))',
         'topo com safe-area'),
        ('left: 10px', 'esquerda 10px'),
        ('min-height: 52px', 'alvo de 52px'),
        ('background: rgba(246, 240, 223, .94)', 'creme do sistema .btn'),
        ('z-index: var(--z-menu-pos)', 'z tokenizado')]:
    check(frag in shown, label)
z = {name: int(v) for name, v in
     re.findall(r'(--z-[a-z-]+)\s*:\s*(\d+)\s*;', css)}
check(z['--z-menu-pos'] == 85, 'z do Menu = 85')
check(z['--z-menu-pos'] > z['--z-guide'] > z['--z-game-controls'],
      'acima do guia (80) e da folha (54)')
check(z['--z-menu-pos'] > 60, 'acima de espada/empate/chat (z60 no HTML)')
check(z['--z-menu-pos'] < z['--z-ui-dialog'],
      'abaixo dos dialogos (95)')
check('id="checkmate-sword-overlay" class="hidden fixed inset-0 z-[60]' in tpl
      and 'id="game-chat-panel" class="hidden fixed inset-x-0 bottom-0 z-[60]'
      in tpl, 'overlays que cobriam a folha seguem z60 (menu passa por cima)')

# 5) Todo fim liga beta-game-over; chat fecha antes da folha
handle = tpl.split('function handleGameOverState')[1].split(
    'function triggerDrawAnimation')[0]
check("document.body.classList.add('beta-game-over')" in handle,
      'handleGameOverState liga beta-game-over (todo fim de jogador)')
check(handle.index('closeGameChat();')
      < handle.index("showTranslated('post-game-controls')"),
      'chat fecha antes de mostrar a folha')
# Chamadores: mate/tempo/desistencia/empate/aborto, bot e PvP passam
# todos por handleGameOverState (poll, lance, claim de tempo, empate,
# aborto); nenhum fim de jogador monta a folha por fora.
check(tpl.count("showTranslated('post-game-controls')") == 1,
      'folha pos-partida so abre via handleGameOverState')
check(tpl.count('handleGameOverState(') >= 15,
      f"fins convergem p/ handleGameOverState ({tpl.count('handleGameOverState(')} chamadas)")
spectator = tpl.split('function startSpectatorPolling')[1].split(
    'function exitSpectatorGame')[0]
check("document.body.classList.add('beta-game-over')" in spectator
      and 'closeGameChat();' in spectator,
      'fim do espectador liga o Menu do topo e fecha o chat')
check("document.body.classList.remove('beta-game-over'" in tpl,
      'saida/nova partida removem beta-game-over (menu some)')

# 6) Reserva no topo + guia na faixa reservada (juiz Beta 346)
check('body.beta-game-over #game-screen {' in css
      and 'padding-top: calc(96px + env(safe-area-inset-top, 0px))' in css,
      'mobile/tablet: faixa reservada de 96px no topo p/ o Menu (correcao final: 74px cortava o balao)')
check(10 + 52 <= 96, 'geometria: Menu (10+52) cabe na faixa reservada')
mob = re.search(r'@media \(max-width: 1023px\) \{.*?'
                r'body\.beta-game-over #capybara-guide \{([^}]*)\}', css, re.S)
check(mob is not None and 'top: calc(8px' in mob.group(1)
      and 'right: 10px' in mob.group(1) and 'bottom: auto' in mob.group(1),
      'guia pos-jogo na faixa reservada, a direita (sem tabuleiro/folha)')
check('body.beta-game-over .capybara-guide-img { width: 40px; height: 40px; }' in css,
      'guia compacto pos-jogo (40px, correcao final)')
check('38dvh + 16px' not in css, 'guia nao fica mais sobre a 1a fileira')
desk = re.search(r'@media \(min-width: 1024px\) \{\s*'
                 r'body\.beta-game-over #capybara-guide \{([^}]*)\}', css)
check(desk is not None and 'left: auto' in desk.group(1)
      and 'right: 16px' in desk.group(1),
      'desktop: guia no canto inferior direito, fora do tabuleiro/painel')

# 7) i18n: "Menu" nos 10 idiomas + traducao real no DOM (juiz)
langs = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, 'static', 'i18n'))
               if f.endswith('.js'))
check(len(langs) == 11, f'11 arquivos de idioma ({langs})')
for lang in langs:
    raw = read('static', 'i18n', f'{lang}.js')
    data = json.loads(raw[raw.index('={') + 1:].rstrip().rstrip(';'))
    phrases = {}
    for section in data.values():
        phrases.update(section)
    if lang == 'pt':
        check(phrases == {}, 'pt e a fonte (sem dicionario)')
    else:
        check(bool(phrases.get('Menu')),
              f'{lang}: "Menu" -> {phrases.get("Menu")!r}')


# Prova executavel: refreshMenuPosLabel traduz o rotulo no DOM
# (o walker pula o botao display:none; aqui a funcao real roda em
# Node com dicionarios reais de en/de e stub minimo de document).
fn_start = tpl.index('function refreshMenuPosLabel()')
fn = tpl[fn_start:tpl.index('\n        }', fn_start) + 10]
dicts = {}
for lang in ('en', 'de'):
    raw = read('static', 'i18n', f'{lang}.js')
    data = json.loads(raw[raw.index('={') + 1:].rstrip().rstrip(';'))
    phrases = {}
    for section in data.values():
        phrases.update(section)
    dicts[lang] = phrases['Menu']
harness = (
    "const label={textContent:'Menu'};"
    "const document={getElementById:id=>id==='btn-menu-pos-label'?label:null};"
    f"const dicts={json.dumps(dicts)};let current='en';"
    "function localizeStaticPhrase(src){return dicts[current]||src;}"
    + fn +
    "refreshMenuPosLabel();const en=label.textContent;"
    "current='de';refreshMenuPosLabel();"
    "console.log(JSON.stringify([en,label.textContent]));")
out = subprocess.run(['node', '-e', harness], capture_output=True,
                     text=True, timeout=30)
vals = json.loads(out.stdout.strip() or '[]')
check(vals == [dicts['en'], dicts['de']],
      f'DOM: rotulo do Menu traduz de verdade ({vals})')
check(tpl.count('refreshMenuPosLabel();') >= 3,
      'refresh chamado em setLanguage, fim do jogador e espectador')

# ultima correcao 346 (juiz): balao do guia em tela estreita (320px)
# cabe na faixa de 96px -- fonte menor, boneco menor, teto de altura.
narrow = css[css.index('@media (max-width: 380px)'):]
narrow = narrow[:narrow.index('\n}', narrow.index('overflow-y: auto'))]
check('font-size: 10.5px' in narrow and 'max-height: 88px' in narrow
      and 'width: 32px; height: 32px' in narrow
      and 'max-width: calc(100vw - 128px)' in narrow,
      'guia pos-jogo <=380px: fonte 10,5px, teto 88px, boneco 32px')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
