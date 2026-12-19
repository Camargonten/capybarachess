"""Beta 192 (frente frontend) — versoes alinhadas + auditoria XII.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XII, diferente das Betas 175-191: toda URL literal de
fetch(...) no markup inline ou nos JS estaticos tem rota
correspondente no servidor (decoradores @app.route/@bp.route
em xadrez.py e blueprints/, segmentos <...> casando qualquer
segmento e segmentos ${...} de template casando pelo prefixo
literal) ou e arquivo /static/ existente — URL morta vira 404
silencioso no polling. URLs externas (http/https//), data:,
blob: e fragmentos ficam fora; URL montada em variavel antes
do fetch fica fora (dinamica).

python tests/test_beta199_frontend.py
"""
import os 
import re 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


check (re .search (r"APP_VERSION = '" + re.escape(APP_VERSION) + "'",
read ('core','config.py'))is not None ,
'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v192')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta199')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta199')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria XII: fetch literal com rota real --------------------------
rotas =set ()
for caminho in [os .path .join (ROOT ,'xadrez.py')]+[
os .path .join (ROOT ,'blueprints',nome )
for nome in sorted (os .listdir (os .path .join (ROOT ,'blueprints')))
if nome .endswith ('.py')]:
    with open (caminho ,encoding ='utf-8')as handle :
        fonte =handle .read ()
    for rota in re .findall (
    r"@(?:app|bp|\w+)\.route\(\s*['\"]([^'\"]+)['\"]",fonte ):
        rotas .add (re .sub (r'<[^>]+>','*',rota ))
check (len (rotas )>=100 ,f'rotas do servidor coletadas ({len (rotas )})')


def _tem_rota (caminho ):
    caminho =caminho .split ('?')[0 ].split ('#')[0 ]
    segmentos =caminho .strip ('/').split ('/')if caminho .strip ('/')else []
    for rota in rotas :
        partes =rota .strip ('/').split ('/')if rota .strip ('/')else []
        if len (partes )!=len (segmentos ):
            continue 
        confere =True 
        for padrao ,trecho in zip (partes ,segmentos ):
            if padrao =='*':
                continue 
            if '${'in trecho :
                prefixo =trecho .split ('${')[0 ]
                if prefixo and not padrao .startswith (prefixo ):
                    confere =False 
                    break 
                continue 
            if padrao !=trecho :
                confere =False 
                break 
        if confere :
            return True 
    return False 


fontes =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
urls =set (re .findall (r"""fetch\(\s*['\"`]([^'\"`]+)['\"`]""",fontes ))
mortas =[]
for url in sorted (urls ):
    if (url .startswith (('http://','https://','//','data:','blob:',
    'mailto:','#'))
    or not url ):
        continue 
    if url .startswith ('/static/'):
        destino =os .path .join (ROOT ,url .lstrip ('/').split ('?')[0 ])
        if not os .path .isfile (destino ):
            mortas .append (url )
        continue 
    if not _tem_rota (url ):
        mortas .append (url )
check (not mortas ,
f'toda URL literal de fetch tem rota/arquivo (mortas: {mortas })')
check (len (urls )>=90 ,
f'URLs literais de fetch auditadas ({len (urls )})')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 192 (frontend) verde.')
