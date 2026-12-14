"""Beta 202 (frente frontend) — versoes alinhadas + auditorias YY/ZZ/AAA.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova YY (300#300): todo handler inline
on*="nome(...)" do markup chama uma funcao definida no
template ou nos JS estaticos — nome trocado por engano nunca
dispara e o clique some em silencio. Nome que e palavra-chave
do JS (ex.: onclick="if(...)...") nao e chamada de funcao e
fica fora. Handler definido via atribuicao a window. tambem
conta como definido.

Auditoria estrutural nova ZZ (300#300): todo id literal de
getElementById('...') no template e nos JS estaticos e um id
estatico do markup ou um id criado pelo proprio JS (a string
aparece fora do getElementById, em createElement/innerHTML/
atribuicao de id) — typo no id devolve null e o codigo quebra
em silencio na pagina.

Auditoria estrutural nova AAA (300#300): toda classe literal
usada em seletor de querySelector/querySelectorAll no template
e nos JS estaticos existe como classe do markup ou aparece em
string do proprio JS (criada dinamicamente) — classe trocada
por engano devolve lista vazia e o codigo quebra em silencio
na pagina.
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


check(re.search(r"APP_VERSION = '0\.9\.0-beta.330'",
                read('core', 'config.py')) is not None,
      'APP_VERSION beta.204')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v332' in sw, 'SW cache v201')
tpl = read('templates', 'index.html', 'index.html')
check(set(re.findall(r'\?v=(beta\d+)', sw)) == {'beta332'},
      'precache do SW todo em beta204')
check(set(re.findall(r'\?v=(beta\d+)', tpl)) == {'beta332'},
      'assets do template todos em beta204')

regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

ids = re.findall(r'\bid="([^"]+)"', tpl)
check(len(ids) == 563, f'563 ids (Beta 298: faixa do link) estaticos no template ({len(ids)})')
check(len(ids) == len(set(ids)), 'nenhum id duplicado no template')

# --- auditoria YY: handlers inline on* definidos -----------------------
fontes_js = tpl + ''.join(read('static', nome)
                          for nome in sorted(os.listdir(
                              os.path.join(ROOT, 'static')))
                          if nome.endswith('.js'))

PALAVRAS_RESERVADAS = {
    'if', 'for', 'while', 'switch', 'catch', 'return', 'function',
    'typeof', 'new', 'delete', 'void', 'in', 'of', 'instanceof',
    'this', 'do', 'else', 'var', 'let', 'const', 'await', 'yield',
    'throw', 'try',
}
handlers = set(re.findall(r'\bon\w+\s*=\s*"([A-Za-z_$][\w$]*)\s*\(',
                          tpl))
handlers |= set(re.findall(r"\bon\w+\s*=\s*'([A-Za-z_$][\w$]*)\s*\(",
                           tpl))
handlers -= PALAVRAS_RESERVADAS
definidas = set(re.findall(r'function\s+([A-Za-z_$][\w$]*)\s*\(',
                           fontes_js))
definidas |= set(re.findall(
    r'(?:window|globalThis)\.([A-Za-z_$][\w$]*)\s*=', fontes_js))
definidas |= set(re.findall(r'\b([A-Za-z_$][\w$]*)\s*=\s*function\b',
                            fontes_js))
definidas |= set(re.findall(
    r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:function|\()',
    fontes_js))
indefinidos = sorted(handlers - definidas)
check(not indefinidos,
      f'todo handler inline chama funcao definida '
      f'(indefinidos: {indefinidos})')
check(len(handlers) == 193,  # Beta 214: +toggleMoveTimes
      f'handlers inline distintos auditados ({len(handlers)})')

# --- auditoria ZZ: getElementById literal existe -----------------------
ids_estaticos = set(ids)
geb = set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)",
                     fontes_js))
# IDs criados pelo proprio JS: a string aparece fora do
# getElementById (createElement/innerHTML/atribuicao de id).
criados = set()
for alvo in geb - ids_estaticos:
    resto = fontes_js.replace(f"getElementById('{alvo}')", '')
    resto = resto.replace(f'getElementById("{alvo}")', '')
    if alvo in resto:
        criados.add(alvo)
inexistentes = sorted(geb - ids_estaticos - criados)
check(not inexistentes,
      f'todo getElementById literal existe ou e criado pelo JS '
      f'(inexistentes: {inexistentes})')
check(len(geb) == 402,  # Beta 298: faixa do link, sem Desafiar busca/clube
      f'ids literais de getElementById auditados ({len(geb)})')
check(criados == {'beta-more-sheet', 'capybara-guide', 'join-retry-banner',
                  'ui-dialog', 'ui-toast-stack'},  # Beta 298
      f'ids criados dinamicamente conferidos ({sorted(criados)})')

# --- auditoria AAA: classes literais de querySelector existem ----------
seletores = re.findall(r"querySelector(?:All)?\(\s*['\"`]([^'\"`]+)['\"`]",
                       fontes_js)
classes_seletor = set()
for sel in seletores:
    classes_seletor.update(re.findall(r'\.([A-Za-z_][\w-]*)', sel))
classes_markup = set()
for trecho in re.finditer(r'class="([^"]*)"', tpl):
    classes_markup.update(trecho.group(1).split())
mortas = []
for classe in sorted(classes_seletor):
    if classe in classes_markup:
        continue
    if re.search(r"['\"`][^'\"`]*\b" + re.escape(classe)
                 + r"\b[^'\"`]*['\"`]", fontes_js):
        continue
    mortas.append(classe)
check(not mortas,
      f'toda classe literal de querySelector existe no markup '
      f'ou em string JS (mortas: {mortas})')
check(len(classes_seletor) == 21,
      f'classes literais de querySelector auditadas '
      f'({len(classes_seletor)})')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 202 (frontend) verde.')
