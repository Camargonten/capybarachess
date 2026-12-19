"""Beta 151 (frente frontend): 300#252 loop do relogio adaptativo
(100 ms fixos -> cadencia por zona: milesimos 100 ms, acima de
20,5 s acorda ao virar o segundo, escondido/sem relogio 1 s),
300#292 CSS morto provado (.gift-open-animation/@keyframes
gift-open), 300#297 duplicacao do custom.css (touch-action ja
declarado no capybara-beta.css; image-rendering:auto no-op) e
500#499 alvos/texto pequeno (inputs number/range/sem-type e links
legais/CSV em 44px; rotulos/botoes 10-11px fora da partida em
12px). Sem texto novo visivel, sem polling novo.

Estrutural + node --check + harness Node que executa
clockTickDelay/startClocks extraidos do template com timers falsos.

python tests/test_beta152_frontend.py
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


def sem_comentarios_css(texto):
    return re.sub(r'/\*.*?\*/', '', texto, flags=re.S)


tpl = read('templates', 'index.html', 'index.html')
custom_css = read('static', 'capybara-custom.css')
beta_css = read('static', 'capybara-beta.css')

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- 300#252: loop do relogio adaptativo ------------------------------
check('function clockTickDelay()' in tpl
      and 'timerInterval = setTimeout(tick, 100);' in tpl
      and 'timerInterval = setTimeout(tick, clockTickDelay());' in tpl,
      'tick reagendado com cadencia adaptativa (1o em 100 ms)')
check('timerInterval = setInterval' not in tpl,
      'setInterval fixo de 100 ms do relogio fora')
m = re.search(r'(        // Beta 151 \(300#252\): cadencia.*?)\n'
              r'        // Cronômetro:', tpl, re.S)
check(m is not None, 'bloco clockTickDelay/startClocks presente')
clock_block = m.group(1) if m else ''
check('if (matchActive) timerInterval = setTimeout' in clock_block,
      'sem reagendar depois que a partida encerra no tick')
check(not re.search(r'[\U0001F300-\U0001FAFF☀-➿]', clock_block),
      'sem emoji no bloco novo')

# --- 300#292: CSS morto provado fora ----------------------------------
# .gift-open-animation so era citada pela propria regra e pelo
# @keyframes gift-open; nenhum HTML/JS monta esse nome (nem por
# concatenacao: nao existe prefixo 'gift-open' em JS).
tpl_sem_css = sem_comentarios_css(tpl)
check('.gift-open-animation' not in tpl_sem_css
      and '@keyframes gift-open' not in tpl_sem_css,
      'seletor/keyframes gift-open mortos fora do CSS')
check('gift-open' not in ''.join(
    read('static', name)
    for name in os.listdir(os.path.join(ROOT, 'static'))
    if name.endswith('.js')),
    'nenhum JS de static/ monta gift-open')
# Vivos que parecem mortos ficam: classes da lib do tabuleiro e
# nomes montados por concatenacao (piece-skin-/frame-/effect-/guia).
for vivo in ('.white-1e1d7', '.black-3c85d'):
    check(vivo in tpl, f'classe da lib mantida: {vivo}')
check('piece-skin-' in beta_css and 'capybara-guide-party' in beta_css,
      'seletores dinamicos (skin/guia) mantidos')

# --- 300#297: duplicacao do custom.css --------------------------------
custom_sem = sem_comentarios_css(custom_css)
check('touch-action' not in custom_sem
      and 'button, select, input { touch-action: manipulation; }'
      in beta_css,
      'touch-action duplicado fora do custom (beta.css declara)')
# Todo .choice do HTML e <button>, entao a regra do beta.css cobre.
tags_choice = re.findall(r'<([a-z]+)[^>]*class="[^"]*\bchoice\b', tpl)
check(tags_choice and set(tags_choice) == {'button'},
      f'todo .choice e button ({len(tags_choice)} no HTML)')
check('image-rendering' not in custom_sem
      and 'image-rendering' not in sem_comentarios_css(beta_css)
      and 'image-rendering' not in tpl_sem_css,
      'image-rendering:auto (padrao, sem concorrente) fora')
check('#shop-items, #achievement-list { -webkit-overflow-scrolling:'
      ' touch; }' in custom_css,
      'overflow-scrolling mantido (Safari antigo, nao provado morto)')

# --- 500#499: alvos 44px que escapavam --------------------------------
check('input[type="number"], input[type="range"], input:not([type])'
      in custom_css,
      'inputs number/range/sem-type com alvo 44px')
for href in ('a[href="/privacidade"]', 'a[href="/termos"]',
             'a[href="/excluir-conta"]', 'a[href$="/export.csv"]'):
    check(href in custom_css, f'link com alvo 44px: {href}')
check('display: inline-flex; align-items: center;\n'
      '    min-height: 44px; padding-inline: 6px;' in custom_css,
      'links legais/CSV em inline-flex 44px')
# Os inputs reais que a regra nova cobre existem no HTML.
for input_id in ('custom-time-minutes', 'custom-time-seconds', 'custom-time-increment',
                 'new-club-min-rating', 'engine-strength'):
    check(f'id="{input_id}"' in tpl, f'input coberto existe: {input_id}')

# --- 500#499: texto pequeno fora da tela da partida -------------------
for trecho in (
        '<label for="matchmake-min-offset" class="text-xs',
        '<label for="matchmake-max-offset" class="text-xs',
        '<label class="text-xs font-bold text-slate-300">'
        'Tipo da partida do link:</label>',
        '<label class="min-w-0 text-xs text-slate-400">Mínimo abaixo:',  # Ciclo 5: select nao trunca
        '<label class="min-w-0 text-xs text-slate-400">Máximo acima:',
        '<span id="ranked-matchmaking-range" '
        'class="col-span-2 text-xs',
        '<span id="club-active-meta" class="text-xs',
        '<span id="player-profile-id" class="text-xs',
        '<span id="shop-preview-type" class="text-xs'):
    check(trecho in tpl, f'texto 12px: {trecho[:52]}')
for botao in ('link-kind-friendly', 'link-kind-bermuda',
              'link-kind-ranked'):
    linha = next((ln for ln in tpl.splitlines()
                  if f'id="{botao}"' in ln), '')
    check('text-xs' in linha and 'text-[11px]' not in linha,
          f'botao {botao} em 12px')
for trecho in (  # Ciclo 5: chip Explorar duplicado removido (fica a aba)
               "loadClubs('', 'ranking')\" class=\"min-h-[44px] bg-slate-700 "
               "px-2.5 py-1.5 rounded-lg text-xs",
               "loadClubs('', 'recommended')\" class=\"min-h-[44px] bg-slate-700 "
               "px-2.5 py-1.5 rounded-lg text-xs",
               'createClubChallengePrompt()" class="min-h-[44px] bg-blue-600 '
               'hover:bg-blue-500 text-xs',
               '/export.csv" class="bg-slate-700 px-2.5 py-1.5 '
               'min-h-[44px] inline-flex items-center rounded-lg text-xs'):  # Beta 160: alvo 44px
    check(trecho in tpl, f'acao de clube em 12px: {trecho[:44]}')
# Selo do modo subiu p/ 12px na Beta 156 (500#499).
check('id="game-mode-badge" class="min-w-0 text-right text-xs' in tpl,
      'selo do modo em 12px (Beta 156)')

# IDs: nenhum duplicado no HTML inteiro (nada de HTML novo, mas a
# conferencia vale igual).
ids = re.findall(r'id="([^"]+)"', tpl)
dup = sorted({i for i in ids if ids.count(i) > 1})
check(not dup, f'IDs duplicados no HTML = 0 ({len(ids)} ids)'
      + ('' if not dup else ' :: ' + ', '.join(dup)))

# --- Harness Node: clockTickDelay/startClocks de verdade --------------
harness = r'''
'use strict';
// Globais do app (versoes fieis as do template) + timers falsos.
let document = { hidden: false };
let clockEnabled = true, spectatorMode = false, matchActive = true;
let playerTime = 600, opponentTime = 600, myTurn = true;
let timerInterval = null, clockFrameId = null, clockAnchorAt = 0;
const performance = { now: () => 123456 };
function isMyTurnNow() { return myTurn; }
function cancelAnimationFrame() {}
let spectatorStops = 0;
function stopSpectatorClock() { spectatorStops++; }
let advances = 0, updates = 0, expired = 0, timeoutChecks = 0;
let endMatchOnUpdate = false;
function advanceClocks() { advances++; }
function updateClocks() { updates++; if (endMatchOnUpdate) matchActive = false; }
function showClockExpiredState() { expired++; }
function checkTimeoutServer() { timeoutChecks++; }
const scheduled = [];
let nextTimerId = 1;
function setTimeout(fn, delay) {
  const id = nextTimerId++;
  scheduled.push({ id, fn, delay });
  return id;
}
const cleared = [];
function clearInterval(id) { cleared.push(id); }
let passed = 0;
function assert(cond, label) {
  if (!cond) { console.error('FALHA JS:', label); process.exit(1); }
  passed++; console.log('ok JS', label);
}
'''

tests_js = r'''
// Cadencia por zona.
document.hidden = true;
assert(clockTickDelay() === 1000, 'aba escondida: 1 s');
document.hidden = false; clockEnabled = false;
assert(clockTickDelay() === 1000, 'sem relogio: 1 s');
clockEnabled = true; playerTime = 20.5;
assert(clockTickDelay() === 33, '20,5 s (centesimos Beta 332): 33 ms');  // re-travado ciclo 3
playerTime = 20.6;
assert(clockTickDelay() === 33, '20,6 s (centesimos Beta 332): 33 ms');
playerTime = 65.3;
assert(clockTickDelay() === 320, '65,3 s: 300 ms ate virar + 20');
playerTime = 65.99;
assert(clockTickDelay() === 1000, 'teto de 1 s');
playerTime = 65.01;
assert(clockTickDelay() === 50, 'piso de 50 ms');
playerTime = NaN;
assert(clockTickDelay() === 33, 'tempo corrompido: 33 ms (seguro, Beta 332)');
myTurn = false; playerTime = 600; opponentTime = 9.2;
assert(clockTickDelay() === 33, 'vez do oponente usa o relogio dele (centesimos)');
myTurn = true; opponentTime = 600;

// startClocks: primeiro tick em 100 ms, reagenda adaptativo.
playerTime = 65.3; matchActive = true;
startClocks();
assert(spectatorStops === 1 && clockAnchorAt === 123456,
       'startClocks para espectador e ancora o relogio');
assert(scheduled.length === 1 && scheduled[0].delay === 100,
       'primeiro tick em 100 ms (pintura inicial)');
scheduled.shift().fn();
assert(advances === 1 && updates === 1, 'tick visivel avanca e pinta');
assert(scheduled.length === 1 && scheduled[0].delay === 320,
       'reagenda na cadencia adaptativa');

// Aba escondida: so avanca, sem pintar, reagenda em 1 s.
document.hidden = true;
scheduled.shift().fn();
assert(advances === 2 && updates === 1, 'tick escondido nao pinta');
assert(scheduled[0].delay === 1000, 'tick escondido reagenda em 1 s');
document.hidden = false;

// Tempo zerado na minha vez: expiracao + confirmacao no servidor.
playerTime = 0;
scheduled.shift().fn();
assert(expired === 1 && timeoutChecks === 1,
       'zerou: mostra expirado e confirma com o servidor');
assert(scheduled[0].delay === 33, 'zona de expiracao segue em 33 ms (centesimos Beta 332)');

// Partida encerra dentro do tick: nao reagenda (sem loop zumbi).
playerTime = 600; endMatchOnUpdate = true;
scheduled.shift().fn();
assert(scheduled.length === 0, 'sem reagendar apos encerrar no tick');
endMatchOnUpdate = false;

// Tick com partida ja encerrada: para e limpa o timer.
matchActive = true; startClocks();
const orphan = scheduled.shift();
matchActive = false;
orphan.fn();
assert(scheduled.length === 0 && cleared.length > 0,
       'tick orfao para sem reagendar');

// Espectador: startClocks nao agenda nada.
spectatorMode = true; matchActive = true;
startClocks();
assert(scheduled.length === 0, 'espectador sem loop do relogio');
spectatorMode = false;

console.log('JS OK', passed, 'asserts');
'''

with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False,
                                 encoding='utf-8') as f:
    f.write(harness + clock_block + tests_js)
    harness_path = f.name
try:
    proc = subprocess.run(['node', harness_path], capture_output=True,
                          text=True, timeout=60)
    print(proc.stdout, end='')
    check(proc.returncode == 0 and 'JS OK' in proc.stdout,
          'harness Node do loop do relogio'
          + ('' if proc.returncode == 0 else ' :: ' + proc.stderr[:600]))
finally:
    os.unlink(harness_path)

# --- node --check do script inline principal ---------------------------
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
