"""Beta 208 (frente frontend) — versoes alinhadas + auditoria GGG.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova GGG (300#300), irma das auditorias
de classes das Betas 205-207: todo id literal referenciado
pelo JS (getElementById/querySelector/querySelectorAll com
'#...', 365 ids distintos no template inline e nos JS
estaticos) existe nos 502 ids estaticos do template ou e um
dos 5 ids que o proprio JS cria em runtime via .id = '...'
(navegacao inferior, folha de menu, guia, dialog e pilha de
toasts). Referencia a id inexistente faz a busca voltar
null/NodeList vazia em silencio — o controle some da tela e
nada quebra em voz alta.

DATABASE_PATH=<descartavel> python3 tests/test_beta214_frontend.py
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
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


check (re .search (r"APP_VERSION = '" + re.escape(APP_VERSION) + "'",
read ('core','config.py'))is not None ,
'APP_VERSION beta.209')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v209')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta216')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta216')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria GGG: id referenciado pelo JS resolve ------------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
refs =set (re .findall (r"getElementById\(['\"]([^'\"]+)['\"]\)",
fontes_js ))
refs |=set (re .findall (r"querySelector\(['\"]#([A-Za-z][\w-]*)",
fontes_js ))
refs |=set (re .findall (r"querySelectorAll\(['\"]#([A-Za-z][\w-]*)",
fontes_js ))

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
refs -=_admin_refs
# Ids que o proprio JS cria em runtime (.id = '...'): nascem fora
# do markup estatico de proposito (nav inferior, folha de menu,
# guia, dialog e pilha de toasts), entao a referencia resolve
# para a criacao, nao para o template.
criados =set (re .findall (r"\.id\s*=\s*'([^']+)'",fontes_js ))
criados |=set (re .findall (r'\.id\s*=\s*"([^"]+)"',fontes_js ))
ids_estaticos =set (ids )
inexistentes =sorted (refs -ids_estaticos -criados )
check (not inexistentes ,
f'todo id referenciado pelo JS resolve para o template ou '
f'para criacao em runtime (inexistentes: {inexistentes })')
check (len (refs )==446 ,# Ciclo 7: +session-stale-banner; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 4: refs do tutorial fora  # Beta 298: faixa do link  # Beta 297: campos min/s
f'ids distintos referenciados pelo JS auditados ({len (refs )})')
check (criados =={'beta-bottom-nav','beta-more-sheet','capy-ban-notice-modal','capybara-guide',
'join-retry-banner','session-stale-banner','ui-dialog','ui-toast-stack'},# Beta 298
f'ids criados em runtime travados ({sorted (criados )})')
check (sorted (refs -ids_estaticos )==sorted (criados ),
'referencias fora do template sao exatamente as criadas')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 208 (frontend) verde.')
