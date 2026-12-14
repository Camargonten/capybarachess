"""Beta 200 (frente frontend) — versoes alinhadas + auditoria XX.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XX, diferente das Betas 175-199: todo nome literal
de evento em ``addEventListener('...')`` no template e nos
JS estaticos e um evento DOM/service worker conhecido —
nome trocado por engano (ex.: 'clik') nunca dispara e o
handler some em silencio. Os atributos on* do markup
(onclick, onchange...) tambem conferem contra a mesma
lista. Uma chamada com nome em variavel nao e auditavel
estatisticamente e fica contada a parte.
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


check(re.search(r"APP_VERSION = '0\.9\.0-beta.295'",
                read('core', 'config.py')) is not None,
      'APP_VERSION beta.204')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v295' in sw, 'SW cache v200')
tpl = read('templates', 'index.html', 'index.html')
check(set(re.findall(r'\?v=(beta\d+)', sw)) == {'beta295'},
      'precache do SW todo em beta200')
check(set(re.findall(r'\?v=(beta\d+)', tpl)) == {'beta295'},
      'assets do template todos em beta200')

regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

ids = re.findall(r'\bid="([^"]+)"', tpl)
check(len(ids) == 550, f'550 ids (Beta 295: coordenadas/stockfish/replay) estaticos no template ({len(ids)})')
check(len(ids) == len(set(ids)), 'nenhum id duplicado no template')

# --- auditoria XX: eventos literais de addEventListener conhecidos -----
fontes_js = tpl + ''.join(read('static', nome)
                          for nome in sorted(os.listdir(
                              os.path.join(ROOT, 'static')))
                          if nome.endswith('.js'))

EVENTOS_CONHECIDOS = {
    # documento / janela
    'DOMContentLoaded', 'load', 'beforeunload', 'pagehide', 'pageshow',
    'unload', 'resize', 'scroll', 'orientationchange', 'popstate',
    'hashchange', 'error', 'online', 'offline', 'focus', 'blur',
    'visibilitychange', 'keydown', 'keyup', 'keypress',
    # ponteiro / toque / mouse
    'click', 'dblclick', 'mousedown', 'mouseup', 'mousemove',
    'mouseover', 'mouseout', 'pointerdown', 'pointerup',
    'pointermove', 'pointercancel', 'pointerover', 'pointerout',
    'touchstart', 'touchend', 'touchmove', 'touchcancel',
    'wheel', 'contextmenu',
    # formulario / edicao
    'change', 'input', 'submit', 'reset', 'invalid', 'select',
    # animacao / transicao / midia
    'animationend', 'animationstart', 'transitionend', 'play',
    'pause', 'ended', 'timeupdate', 'loadedmetadata',
    # service worker
    'install', 'activate', 'fetch', 'message', 'sync',
    'push', 'notificationclick', 'controllerchange',  # Beta 295: SW assume e pagina avisa idioma
}

chamadas = re.findall(
    r"addEventListener\(\s*['\"]([A-Za-z]+)['\"]", fontes_js)
desconhecidos = sorted(set(chamadas) - EVENTOS_CONHECIDOS)
check(not desconhecidos,
      f'todo evento literal e conhecido (desconhecidos: {desconhecidos})')
check(len(chamadas) == 96,  # Beta 295: +controllerchange  # Beta 290: +retry Kids/ABC  # Beta 230: +addEventListener Kids/ABC
      f'chamadas literais auditadas ({len(chamadas)})')
check(len(set(chamadas)) == 29,  # Beta 295: +controllerchange  # Beta 225: +1 evento distinto (pagehide)
      f'eventos distintos auditados ({len(set(chamadas))})')
variaveis = re.findall(
    r"addEventListener\(\s*(?!['\"])", fontes_js)
check(len(variaveis) == 1,
      f'chamadas com nome em variavel fora da auditoria ({len(variaveis)})')
atributos_on = set(re.findall(r'\bon([a-z]+)=', tpl))
check(atributos_on <= EVENTOS_CONHECIDOS,
      f'atributos on* do markup sao eventos conhecidos '
      f'({sorted(atributos_on)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 200 (frontend) verde.')
