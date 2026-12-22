"""Beta 152 (frente prioritaria do tutorial): quem explica o tutorial
e o Camargo, nao a Capivara Carinhosa nem a capivara. Desenho animado em SVG
escrito no codigo a partir da foto dele (boina escura, camiseta
cinza-azulada), sem embutir a foto e sem emoji: ele anda ate o alvo,
pula, aponta, vira para o lado do movimento e pisca, respeitando
prefers-reduced-motion. Textos nos 7 idiomas em primeira pessoa,
apresentando-se como Camargo. O bot Capivara Carinhosa continua no jogo.

Estrutural + harness Node (passos nos 7 idiomas, proximo/voltar nas
bordas, posicionamento com cliques rapidos e tela pequena) +
node --check do script inline.

python tests/test_beta152_tutorial.py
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
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
css = read('static', 'capybara-beta.css')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- Personagem: SVG do Camargo no #guide-tour ---------------------
# Ciclo 4: a tela morta #tutorial-screen (nunca exibida) saiu com a
# 2a copia do desenho; resta 1 SVG, no guia de verdade.
check(tpl.count('class="camargo-guide-svg"') == 1,
      'SVG do Camargo no tour (1x, tela morta removida)')
check('id="guide-capy"' in tpl
      and 'id="tutorial-screen"' not in tpl
      and 'class="tutorial-camargo"' not in tpl,
      'guia do tour e o Camargo, sem tela morta do tutorial')
for parte in ('camargo-leg-left', 'camargo-leg-right',
              'camargo-arm-point', 'camargo-eyes', 'camargo-spark'):
    check(tpl.count(parte) == 1, 'parte animavel do desenho: ' + parte)
# Ciclo 7: paleta do inline unificada com os SVG (#6d97bd).
check('#24282f' in tpl and '#6d97bd' in tpl and '#7f97ab' not in tpl,
      'boina escura e camiseta azulada da foto no desenho')
check('aria-label="Camargo, seu guia"' in tpl,
      'rotulo acessivel no nome do Camargo')
check('Capivara guia com chapéu' not in tpl
      and 'class="tutorial-capy"' not in tpl
      and 'Voltar à Capivara Guia' not in tpl
      and '>Voltar ao Camargo</button>' in tpl,
      'capivara nao e mais a guia do tutorial')

# Sem foto embutida: nada de base64/data URI nem <img> no guia.
guia = tpl[tpl.index('id="guide-tour"'):tpl.index('id="friends-screen"')]
# Beta 346: mini-avatar do Camargo no cabecalho do guia e o unico
# <img> permitido; foto embutida/icone da capivara seguem fora.
check(guia.count('<img') == 1 and 'camargo-bust.svg' in guia
      and 'data:image' not in guia and 'base64' not in guia
      and 'capybara-icon.svg' not in guia,
      'sem foto embutida nem icone da capivara no guia')

# Sem emoji novo no desenho nem nos textos novos do guia.
emoji = re.compile(
    '[\U0001F300-\U0001FAFF☀-➿️]')
check(not emoji.search(guia),
      'sem emoji no guia do tutorial')

# A Capivara Carinhosa continua existindo como bot (so nao e a guia).
check('data-name="Capivara Carinhosa"' in tpl and 'Sou a Capivara Carinhosa' in tpl,
      'bot Capivara Carinhosa preservado no jogo')

# --- Animacoes: andar, pular, apontar, virar, piscar ----------------
for kf in ('camargo-bob', 'camargo-blink', 'camargo-point',
           'camargo-jump', 'camargo-step', 'camargo-spark'):
    check('@keyframes ' + kf in css, 'animacao definida: ' + kf)
check('#guide-capy.guide-facing-left .camargo-guide-svg'
      ' { transform: scaleX(-1); }' in css,
      'vira para o lado do movimento (scaleX)')
check('#guide-capy.guide-walking .camargo-leg-left' in css
      and '#guide-capy.guide-walking .camargo-leg-right' in css
      and '#guide-capy.guide-walking .camargo-all' in css,
      'andando: pernas alternando e pulinho')
check('.camargo-arm-point' in css and 'animation: camargo-point' in css,
      'apontando para o alvo')
_rm = css.index('@media (prefers-reduced-motion: reduce) {\n'
                '  #guide-capy { transition: none; }')  # Beta 346
reduzido = css[_rm:]
check('animation: none' in reduzido[:700]
      and 'camargo-arm-point' in reduzido[:700],
      'prefers-reduced-motion desliga as animacoes do Camargo')
check('@media (max-width: 480px)' in css
      and '#guide-capy { width: 62px; height: 73px; }' in css,
      'tela pequena: Camargo encolhe para nao cobrir o alvo')
check("matchMedia('(prefers-reduced-motion: reduce)')" in tpl
      and "behavior: reducedMotion ? 'auto' : 'smooth'" in tpl,
      'JS respeita reduced-motion na rolagem do tour')

# --- Tour continua funcionando: ids e funcoes ------------------------
for id_ in ('guide-tour', 'guide-capy', 'guide-panel', 'guide-title',
            'guide-text', 'guide-back', 'guide-skip', 'guide-next',
            'guide-progress-fill'):
    check(tpl.count('id="%s"' % id_) == 1, 'id unico do tour: ' + id_)
for fn in ('showTutorial', 'renderTutorialStep', 'nextTutorialStep',
           'previousTutorialStep', 'skipTutorial', 'finishTutorial',
           'returnToTutorial',  # Ciclo 5: openTutorialDestination morta removida
           'positionGuideCapy'):
    check('function %s(' % fn in tpl, 'funcao do tour presente: ' + fn)
render = tpl[tpl.index('function renderTutorialStep()'):
             tpl.index('function nextTutorialStep()')]
check('innerText' in render and 'innerHTML' not in render,
      'texto do passo entra com innerText (sem innerHTML)')
check('if (guideTourActive) renderTutorialStep();' in tpl,
      'trocar o idioma no meio do tour re-renderiza o passo')

# --- Harness Node: textos 7 idiomas + bordas + posicionamento -------
passos_pt = next(l for l in tpl.splitlines()
                 if 'const tutorialSteps =' in l)
inicio = tpl.index('const languageText = {')
fim = tpl.index('const pagePhrases = Object.create')  # Beta 293
bloco = tpl[inicio:fim]
pos_inicio = tpl.index('function guideSafePosition')  # Beta 346 juiz
pos_fim = tpl.index('function renderTutorialStep()')
posicao = tpl[pos_inicio:pos_fim]
nav_inicio = tpl.index('function nextTutorialStep()')
nav_fim = tpl.index('function skipTutorial()')
navegacao = tpl[nav_inicio:nav_fim]

harness = r'''
'use strict';
let passed = 0;
function assert(cond, label) {
  if (!cond) { console.error('FALHA JS:', label); process.exit(1); }
  passed++; console.log('ok   JS', label);
}
'''
testes = r'''
// 11 idiomas (Beta 240: +4 pelo ingles), mesmo numero de passos, Camargo se apresentando.
const langs = Object.keys(languageText);
assert(langs.length === 11, 'tutorial nos 11 idiomas (Beta 240: +4 pelo ingles)');
const total = languageText.pt.tutorial.length;
assert(total === tutorialDestinations.length
  && total === tutorialTargets.length,
  'passos, destinos e alvos alinhados (' + total + ')');
const apresenta = { pt: 'Eu sou o Camargo', en: 'I am Camargo',
  es: 'Soy Camargo', fr: 'Je suis Camargo', ru: 'Я Камарго',
  de: 'Ich bin Camargo', hi: 'मैं कैमार्गो हूँ',
  zh: '我是 Camargo', uk: 'Я Камарго', tr: 'Ben Camargo', ar: 'أنا كامارغو' };  // Beta 245: fatia 6, passos reais nos +4
for (const lang of langs) {
  const passos = languageText[lang].tutorial;
  assert(passos.length === total, lang + ': ' + total + ' passos');
  assert(passos[0][1].includes(apresenta[lang]),
    lang + ': Camargo se apresenta no primeiro passo');
  assert(!passos.some(([t, x]) => /Capivara Carinhosa|Рафачесс|राफाचेस/.test(t + x)),
    lang + ': guia nao e a Capivara Carinhosa em nenhum passo');
  assert(/Camargo|Камарго|कैमार्गो|كامارغو/.test(passos[total - 1][1]),  // Ciclo 4: grafia hi
    lang + ': despedida assinada pelo Camargo no ultimo passo');
  assert(passos.every(([t, x]) => t && x),
    lang + ': nenhum passo vazio');
}
assert(tutorialSteps[0][1].includes('Eu sou o Camargo'),
  'copia PT (tutorialSteps) tambem e o Camargo');

// Bordas da navegacao: voltar no primeiro e proximo no ultimo.
let renders = 0, finishes = 0;
'''
# Stubs antes das funcoes extraidas de navegacao/posicao.
stubs = r'''
let tutorialIndex = 0;
let currentLanguage = 'pt';
let guideTourActive = true;
let guideTourTimer = null;
let guideLastX = 16;
global.window = { addEventListener() {} };  // Beta 346 juiz: listeners de resize
function renderTutorialStep() { renders++; }
function finishTutorial() { finishes++; }
'''
testes2 = r'''
previousTutorialStep();
assert(tutorialIndex === 0 && renders === 0,
  'voltar no primeiro passo nao sai do lugar');
nextTutorialStep(); nextTutorialStep();
assert(tutorialIndex === 2 && renders === 2, 'proximo avanca');
tutorialIndex = total - 1;
nextTutorialStep();
assert(finishes === 1 && tutorialIndex === total - 1,
  'proximo no ultimo passo conclui sem estourar o indice');
currentLanguage = 'hi'; tutorialIndex = 0; renders = 0;
nextTutorialStep();
assert(tutorialIndex === 1 && renders === 1,
  'navegacao segue no idioma trocado no meio do tour');

// Posicionamento: cliques rapidos, virar de lado, tela pequena.
const classes = new Set();
const guide = { offsetWidth: 62, offsetHeight: 72, style: {},
  getBoundingClientRect: () => ({ top: 500, bottom: 640 }),
  classList: { add: c => classes.add(c), remove: c => classes.delete(c),
    toggle: (c, on) => { on ? classes.add(c) : classes.delete(c); } } };
let alvoX = 300;
const target = { offsetParent: {}, classList: { add() {}, remove() {} },
  scrollIntoView() {},
  getBoundingClientRect: () => ({ left: alvoX, top: 200, width: 120, height: 60, bottom: 260 }) };
global.document = {
  getElementById: () => guide,
  querySelector: () => target,
  querySelectorAll: () => [] };
let timers = [], cancelados = 0;
global.setTimeout = (fn) => { timers.push(fn); return timers.length; };
global.clearTimeout = () => { cancelados++; };
global.window = { innerWidth: 360, innerHeight: 640, addEventListener() {},
  scrollTo() {},  // Ciclo 4: positionGuideCapy rola ate o alvo
  matchMedia: () => ({ matches: false }) };
tutorialIndex = 0;
positionGuideCapy(); positionGuideCapy(); positionGuideCapy();
assert(cancelados >= 2, 'cliques rapidos cancelam o timer anterior');
timers[timers.length - 1]();
assert(classes.has('guide-walking'), 'chegando ao alvo, anda/pula');
assert(!classes.has('guide-facing-left'), 'indo para a direita, nao espelha');
const xDireita = parseFloat(guide.style.left);
assert(xDireita >= 8 && xDireita <= 360 - 62 - 8,
  'posicao presa dentro da tela pequena (' + xDireita + 'px)');
alvoX = 0; timers = [];
positionGuideCapy(); timers[timers.length - 1]();
assert(classes.has('guide-facing-left'), 'voltando, vira para a esquerda');
// Tour interrompido: timer atrasado nao reposiciona.
guideTourActive = false; guide.style.left = '999px'; timers = [];
positionGuideCapy(); timers[timers.length - 1]();
assert(guide.style.left === '999px',
  'tour interrompido nao reposiciona o Camargo');
console.log('JS OK', passed, 'asserts');
'''
codigo = harness + passos_pt + '\n' + bloco + stubs + navegacao + posicao + testes + testes2
# renders/finishes precisam existir antes dos stubs que os usam.
codigo = codigo.replace("let renders = 0, finishes = 0;\n", "")
codigo = codigo.replace("let tutorialIndex = 0;",
                        "let renders = 0, finishes = 0;\nlet tutorialIndex = 0;")
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(codigo)
    harness_path = f.name
try:
    proc = subprocess.run(['node', harness_path], capture_output=True,
                          text=True, timeout=60)
    print(proc.stdout, end='')
    check(proc.returncode == 0 and 'JS OK' in proc.stdout,
          'harness Node do tutorial do Camargo'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:800]))
finally:
    os.unlink(harness_path)

# --- node --check do script inline principal -------------------------
scripts = re.findall(r'<script>(.*?)</script>', tpl, re.S)
big = max(scripts, key=len)
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(big)
    path = f.name
try:
    proc = subprocess.run(['node', '--check', path], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0, 'node --check script inline'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:300]))
finally:
    os.unlink(path)

print(f'\n{len(errors)} falhas' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
