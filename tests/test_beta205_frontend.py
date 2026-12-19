"""Beta 205 (frente frontend) — versoes alinhadas + auditoria DDD.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova DDD (300#300), irma da VII da
Beta 186 (classes consultadas por querySelector): toda classe
literal operada por classList.add/remove/toggle/contains (o
primeiro argumento, que e a classe operada) tem regra CSS nas
folhas do projeto (template inline + static/*.css) ou uso em
class="..." do markup/strings JS, com as contagens travadas
(395 referencias, 61 distintas, 0 mortas fora as 5 utilitarias
do Tailwind Play CDN, geradas em runtime pelo
MutationObserver da CDN). Classe sem regra e sem uso faz o
toggle virar no-op silencioso — o estado visual nunca muda e
nada quebra em voz alta.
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
'APP_VERSION beta.205')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v205')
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

# --- auditoria DDD: classe literal de classList resolve ----------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
fontes_css =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.css'))
refs =[m .group (1 )or m .group (2 )for m in re .finditer (
r"classList\.(?:add|remove|toggle|contains)\(\s*"
r"(?:'([^']+)'|\"([^\"]+)\")",fontes_js )]
classes_css =set (re .findall (r'\.([A-Za-z_][\w-]*)',fontes_css ))
classes_markup =set ()
for bloco in re .findall (r'class="([^"]+)"',fontes_js ):
    classes_markup .update (bloco .split ())
    # Utilitarias do Tailwind Play CDN: a CDN observa o DOM e gera
    # estas classes em runtime (MutationObserver), entao nao tem
    # regra nas folhas do projeto de proposito.
TAILWIND_RUNTIME ={'bg-emerald-950/30','border-emerald-700/50',
'opacity-50','opacity-60'}
inexistentes =sorted (set (refs )-classes_css -classes_markup 
-TAILWIND_RUNTIME )
check (not inexistentes ,
f'toda classe de classList resolve para CSS/markup '
f'(inexistentes: {inexistentes })')
check (len (refs )==489 ,# Ciclo 14: +2 fecha modal perfil logout/troca; Ciclo 7: +6 multi-aba/faixa; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Ciclo 4: classList do tutorial fora  # Beta 321: remove beta-focus direto no fim de partida  # Beta 298: faixa do link  # Beta 292 picker  # Beta 290  # Beta 287: +contains do walker (500#470)
f'referencias classList auditadas ({len (refs )})')
check (len (set (refs ))==64 ,
f'classes classList distintas auditadas ({len (set (refs ))})')
check (TAILWIND_RUNTIME <=set (refs ),
'excecoes Tailwind seguem operadas por classList (runtime)')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 205 (frontend) verde.')
