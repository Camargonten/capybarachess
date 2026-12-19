"""Beta 199 (frente frontend) — versoes alinhadas + auditoria XIX.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova (300#300): interacao que falha em
silencio XIX, diferente das Betas 175-198: toda leitura
literal de dataset (``el.dataset.<propriedade>``) no template
e nos JS estaticos resolve para atributo data-* do markup ou
de string montada pelo JS (inclusive setAttribute) ou para
escrita dataset.<propriedade> = no proprio JS — leitura de
propriedade nunca escrita devolve undefined e o codigo que a
usa quebra ou some em silencio. Diferente da auditoria X
(seletores [data-*] em querySelector): aqui e a API dataset,
outros pontos de chamada.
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

# --- auditoria XIX: leituras dataset.* literais resolvem --------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))


def _kebab (nome ):
    return re .sub (r'([a-z0-9])([A-Z])',r'\1-\2',nome ).lower ()


leituras =set (re .findall (
r'\.dataset\.([A-Za-z_][A-Za-z0-9_]*)',fontes_js ))
atributos =set (re .findall (r'data-([a-z0-9-]+)',fontes_js ))
escritas =set (re .findall (
r'\.dataset\.([A-Za-z_][A-Za-z0-9_]*)\s*=',fontes_js ))
mortas =sorted (p for p in leituras 
if _kebab (p )not in atributos and p not in escritas )
check (not mortas ,
f'toda leitura dataset literal resolve (mortas: {mortas })')
check (len (leituras )==27 ,# Beta 290: retryFn
f'leituras dataset auditadas ({len (leituras )})')
check (not re .findall (r'\.dataset\[',fontes_js ),
'sem leitura dataset por colchetes')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 199 (frontend) verde.')
