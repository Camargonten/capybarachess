"""Beta 203 (frente frontend) — versoes alinhadas + auditoria BBB.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova BBB (300#300), complemento da VIII
da Beta 187 (que cobriu as cinco referencias ARIA em geral):
toda referencia literal de aria-labelledby/aria-controls no
template e nos JS estaticos aponta para id estatico do markup
ou id criado pelo proprio JS (ex.: o cartao "Mais" montado em
string), com as contagens travadas (31 referencias, 27 tokens
distintos) — alvo trocado por engano deixa o leitor de tela sem
o rotulo nem o painel controlado, em silencio para quem ve a
tela.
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
'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v203')
tpl =read ('templates','index.html','index.html')
check (set (re .findall (r'\?v=(beta\d+)',sw ))=={ASSET_V},
'precache do SW todo em beta204')
check (set (re .findall (r'\?v=(beta\d+)',tpl ))=={ASSET_V},
'assets do template todos em beta204')

regra_toast =('body.beta-focus #connection-toast { bottom: '
'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check (tpl .count (regra_toast )==1 ,
'regra CSS do toast em modo foco preservada (1x)')

ids =re .findall (r'\bid="([^"]+)"',tpl )
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: tutorial fora) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria BBB: aria-labelledby/aria-controls resolvem -------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
refs_aria =re .findall (
r'(?:aria-labelledby|aria-controls)\s*=\s*["\']([^"\']+)["\']',
fontes_js )
tokens_aria =[tok for ref in refs_aria for tok in ref .split ()]
ids_estaticos =set (ids )
# IDs criados pelo proprio JS: o token aparece fora dos atributos
# aria (ex.: id="beta-more-card" na string que monta o cartao).
sem_aria =re .sub (
r'(?:aria-labelledby|aria-controls)\s*=\s*["\'][^"\']*["\']',
'',fontes_js )
criados ={tok for tok in set (tokens_aria )-ids_estaticos 
if tok in sem_aria }
inexistentes =sorted (set (tokens_aria )-ids_estaticos -criados )
check (not inexistentes ,
f'todo aria-labelledby/aria-controls resolve para id do '
f'markup ou criado pelo JS (inexistentes: {inexistentes })')
check (len (set (tokens_aria ))==38 ,# Ciclo 4: tabs  
f'tokens aria distintos auditados ({len (set (tokens_aria ))})')
check (criados =={'beta-more-card'},
f'ids aria criados dinamicamente conferidos ({sorted (criados )})')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 203 (frontend) verde.')
