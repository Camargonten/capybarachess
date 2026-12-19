"""Beta 234 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 4 do Modo Kids — jogo de memória das peças e diploma ao
completar o mapa. A memória vira duas cartas e acha o par de
cada peça (sem cronômetro, sem pontos, sem ranking); o diploma
em SVG desenhado só aparece com todas as fases feitas. Sem
rota nova, sem escrita no servidor: progresso segue só no
localStorage por conta, como nas fatias anteriores.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_learning.py
"""
import os 
import re 
import subprocess 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


tpl =read ('templates','index.html','index.html')
kids =read ('static','capybara-kids.js')
css =read ('static','capybara-learning.css')

# --- Versão consistente (config, SW, template) ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW shell-v296')
check (f'capybara-kids.js?v={ASSET_V}'in tpl and f'capybara-abc.js?v={ASSET_V}'in tpl ,
'loaders Kids/ABC versionados beta253')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^\"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Baralho da memória: 6 pares, cada peça exatamente 2 vezes ---
m =re .search (r"var MEMORY_DECK = \[([^\]]+)\];",kids )
check (m is not None ,'MEMORY_DECK presente no módulo Kids')
deck =re .findall (r"'([wb][pnbrqkPNBRQK])'",m .group (1 ))if m else []
check (len (deck )==12 ,f'memória tem 12 cartas ({len (deck )})')
check (sorted (set (deck ))==['wB','wK','wN','wP','wQ','wR'],
'memória usa as seis peças')
check (all (deck .count (c )==2 for c in set (deck )),
'cada peça aparece exatamente duas vezes (pares fechados)')
for code in sorted (set (deck )):
    check (os .path .exists (os .path .join (ROOT ,'static','pieces',code +'.svg')),
    f'peça {code } tem SVG no projeto')

    # --- Lógica da memória e do diploma no módulo ---
check ('function startMemory()'in kids and 'function renderMemory()'in kids ,
'tela do jogo de memória presente')
check ("if ((state.deck || MEMORY_DECK)[a] === (state.deck || MEMORY_DECK)[b])"in kids ,
'par certo casa as duas cartas (deck embaralhado, Beta 295)')
check ('state.matched[a] = true; state.matched[b] = true;'in kids ,
'par certo fica aberto (matched)')
check ('if (state !== myState || state.mode !== \'memory\') return;'in kids ,
'timer do par errado não mexe em tela já trocada')
check ('progress.memoryDone = true;'in kids ,
'completar a memória salva o feito por conta')
check ('function allDone()'in kids and 'LESSONS.every'in kids ,
'allDone confere todas as fases do mapa')
check ("if (action === 'diploma') { if (allDone()) renderDiploma(); return; }"in kids ,
'botão do diploma só abre com o mapa completo')
check ("if (!allDone()) { state = null; renderMap(); return; }"in kids ,
'renderDiploma se recusa sem o mapa completo (guarda dupla)')
check ('function diplomaSvg()'in kids and 'kids-diploma-svg'in kids ,
'diploma desenhado em SVG')
check ("data-action=\"memory\""in kids ,'botão da memória no módulo')
check ('state.mode === \'memory\') renderMemory()'in kids 
and "state.mode === 'diploma') renderDiploma()"in kids ,
'troca de idioma repinta memória e diploma')

# --- As oito fases seguem intactas (fatia 4 não mexe no mapa) ---
for lesson_id in ('pawn','knight','rook','bishop','queen','king','check','mate'):
    check (f"id: '{lesson_id }'"in kids ,f'lição Kids {lesson_id } mantida')

    # --- Textos da memória e do diploma nos 7 idiomas ---
for key in ('memoryTask','memoryWin','memoryDone','diplomaMsg','diplomaBtn'):
    found =kids .count (f"{key }: '")
    check (found ==11 ,f'texto {key } traduzido nos 11 idiomas ({found })')# Beta 241: +zh/uk/tr/ar
langs =set (re .findall (r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",kids ,re .M ))
check (langs =={'pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'},
f'Kids: textos nos 11 idiomas ({sorted (langs )})')# Beta 241
check ('\ufffd'not in kids ,'sem caractere de substituição nos textos do Kids')

# --- CSS da fatia: cartas grandes e diploma legível ---
for cls in ('.kids-memory-grid','.kids-card','.kids-card.matched',
'.kids-diploma','.kids-diploma-svg','.kids-big-btn.wide'):
    check (cls in css ,f'CSS presente: {cls }')

    # --- Segurança infantil e regras simples intactas ---
check ('http://'not in kids and 'https://'not in kids ,'Kids sem links externos')
check ('function legalTargets'in kids ,'regras simples de movimento presentes')
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (kids ),'Kids sem emojis')

# --- Node: o módulo carrega e expõe a API ---
node_probe =r'''
global.window = global;
global.document = { getElementById: () => null, createElement: () => ({}) };
require(ROOT_PLACEHOLDER + '/static/capybara-kids.js');
const ok = window.CapybaraKids
  && typeof window.CapybaraKids.open === 'function'
  && typeof window.CapybaraKids.pause === 'function'
  && typeof window.CapybaraKids.refreshLanguage === 'function';
console.log(ok ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning234.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo Kids carrega no Node com a API completa')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 234 (Modo Kids fatia 4: memória das peças e diploma): tudo verde.')
