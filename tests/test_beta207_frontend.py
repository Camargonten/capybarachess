"""Beta 207 (frente frontend) — versoes alinhadas + auditoria FFF.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova FFF (300#300), irma da DDD da
Beta 205 (classes operadas por classList): toda classe literal
atribuida por .className = '...' no template inline e nos JS
estaticos (63 atribuicoes, 104 tokens distintos) tem regra CSS
nas folhas do projeto (template inline + static/*.css) ou uso
em class="..." do markup/strings JS, com as contagens travadas
e 0 mortas fora as 6 excecoes pinadas: 5 utilitarias do
Tailwind Play CDN (geradas em runtime pelo MutationObserver
da CDN) e 1 fragmento de prefixo ('capybara-guide-' seguido
de concatenacao em runtime). Classe sem regra e sem uso faz a
atribuicao virar no-op silencioso — o estado visual nunca
muda e nada quebra em voz alta.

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
check (f'capybara-beta-shell-{SW_V}'in sw ,'SW cache v207')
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

# --- auditoria FFF: classe literal de className resolve ----------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
fontes_css =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.css'))
refs =[m .group (1 )or m .group (2 )for m in re .finditer (
r"\.className\s*=\s*(?:'([^']+)'|\"([^\"]+)\")",fontes_js )]
tokens =set ()
for bloco in refs :
    tokens .update (bloco .split ())
classes_css =set (re .findall (r'\.([A-Za-z_][\w-]*)',fontes_css ))
classes_markup =set ()
for bloco in re .findall (r'class="([^"]+)"',fontes_js ):
    classes_markup .update (bloco .split ())
    # Utilitarias do Tailwind Play CDN: a CDN observa o DOM e gera
    # estas classes em runtime (MutationObserver), entao nao tem
    # regra nas folhas do projeto de proposito. O fragmento e o
    # prefixo concatenado em runtime ('capybara-guide-' + tipo).
TAILWIND_RUNTIME ={'border-amber-500/70',  # Ciclo 7: regra propria no beta.css, regex nao captura /70
'bg-emerald-950/70','bg-red-950/70',
'bg-slate-500','border-amber-700',
'disabled:opacity-60','disabled:opacity-70'}# Beta 295: variante no Tailwind gerado
FRAGMENTO_PREFIXO ={'capybara-guide-'}
inexistentes =sorted (tokens -classes_css -classes_markup 
-TAILWIND_RUNTIME -FRAGMENTO_PREFIXO )
check (not inexistentes ,
f'toda classe de className resolve para CSS/markup '
f'(inexistentes: {inexistentes })')
check (len (refs )==79 ,# Ciclo 7: +3 faixa sessao; Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Beta 298: faixa do link  # Beta 290: carregando/erro Kids-ABC
f'atribuicoes className auditadas ({len (refs )})')
check (len (tokens )==130 ,# Ciclo 7: +11 tokens da faixa; Beta 298: faixa do link
f'tokens de classe distintos auditados ({len (tokens )})')
check (TAILWIND_RUNTIME <=tokens ,
'excecoes Tailwind seguem atribuidas por className (runtime)')
check (FRAGMENTO_PREFIXO <=tokens ,
'fragmento de prefixo segue atribuido por className')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 207 (frontend) verde.')
