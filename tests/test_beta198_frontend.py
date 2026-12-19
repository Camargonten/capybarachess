"""Beta 198 (frente frontend) — versoes alinhadas + auditoria XVIII.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XVIII, diferente das Betas 175-197: toda consulta
literal getElementById('x') no template e nos JS estaticos
aponta para id estatico do markup ou criado pelo proprio JS
(.id = 'x', setAttribute('id', 'x') ou id="..." em string
montada) — consulta a id inexistente devolve null e o codigo
que a usa quebra ou some em silencio. Diferente da auditoria
XIII (querySelector('#id')): outra API, outros pontos de
chamada.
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
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v198')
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

# --- auditoria XVIII: consultas getElementById literais resolvem -------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
ids_estaticos =set (re .findall (r'\bid="([^"]+)"',tpl ))
criados =set (re .findall (r"\.id\s*=\s*['\"]([^'\"]+)['\"]",
fontes_js ))
criados |=set (re .findall (
r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]",
fontes_js ))
criados |=set (re .findall (r'\bid="([^"]+)"',fontes_js ))
refs_gebi =set (re .findall (
r"getElementById\(\s*['\"]([^'\"]+)['\"]",fontes_js ))

# re-travado ciclo 3: particao admin -- refs do admin.js resolvem no
# admin.html (auditoria propria, nao excecao na do jogo).
_admin_js =read ('static','admin.js')
_admin_ids =set (re .findall (r'\bid="([^"]+)"',
read ('templates','index.html','admin.html')))
_admin_refs =set (re .findall (
r"getElementById\(['\"]([^'\"]+)['\"]\)",_admin_js ))
_admin_refs |=set (re .findall (
r"querySelector(?:All)?\(['\"]#([A-Za-z][\w-]*)",_admin_js ))
check (_admin_refs <=_admin_ids ,
f'todo id do admin.js resolve no admin.html '
f'(mortos: {sorted (_admin_refs -_admin_ids )})')
check (len (_admin_refs )==21 ,
f'ids distintos do admin.js auditados ({len (_admin_refs )})')
refs_gebi -=_admin_refs
mortos =sorted (r for r in refs_gebi 
if r not in ids_estaticos and r not in criados 
# Beta 296: prefixos de aba montados dinamicamente
# (achievements-tab-<aba>, gift-tab-<categoria>).
and not (r .endswith ('-')and any (
i .startswith (r )for i in ids_estaticos |criados )))
check (not mortos ,
f'toda consulta getElementById literal resolve (mortas: {mortos })')
check (len (refs_gebi )>=100 ,
f'consultas getElementById auditadas ({len (refs_gebi )})')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 198 (frontend) verde.')
