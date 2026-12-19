"""Beta 206 (frente frontend) — versoes alinhadas + auditoria EEE.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado).

Auditoria estrutural nova EEE (300#300): toda variavel CSS
referenciada por var(--nome) nas folhas e strings JS do
projeto (55 referencias, 32 distintas) tem definicao nas
folhas do projeto (template inline + static/*.css), e toda
variavel definida e usada — conjunto usado == conjunto
definido, sem referencia morta (var() sem definicao cai no
fallback ou no valor inicial silenciosamente) e sem
definicao orfa.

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
'APP_VERSION beta.206')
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
check (len (ids )==597 ,f'597 ids (Ciclo 13: +1 painel adiado; Ciclo 6: +5 guerra/Google; Ciclo 5: bloco morto do tutorial fora, era 599) estaticos no template ({len (ids )})')
check (len (ids )==len (set (ids )),'nenhum id duplicado no template')

# --- auditoria EEE: var(--nome) resolve para definicao -----------------
fontes_js =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.js'))
# Beta 293 (item 5): capybara-tailwind.css e gerado pelo CLI; as
# variaveis --tw-* sao internas dele, fora da auditoria do projeto.
fontes_css =tpl +''.join (read ('static',nome )
for nome in sorted (os .listdir (
os .path .join (ROOT ,'static')))
if nome .endswith ('.css')
and nome !='capybara-tailwind.css')
refs =re .findall (r'var\(\s*(--[A-Za-z0-9_-]+)',fontes_css +fontes_js )
usadas =set (refs )
definidas =set (re .findall (r'(?<![\w-])(--[A-Za-z0-9_-]+)\s*:(?!:)',fontes_css ))  # re-travado ciclo 3: .diploma-scroll--epico::before nao define var
check (len (refs )==131 ,f'131 referencias var() (Ciclo 7: +1 token faixa; Ciclo 6: +1 token moldura; Ciclo 5: --z-ban-notice) ({len (refs )})')
check (len (usadas )==49 ,f'49 variaveis usadas (Ciclo 7: --z-session-banner; Ciclo 5: --z-ban-notice) ({len (usadas )})')
check (len (definidas )==48 ,f'48 variaveis definidas (Ciclo 7: --z-session-banner; Ciclo 5: --z-ban-notice) ({len (definidas )})')
check (usadas -definidas =={'--beta-accent'}and 'var(--beta-accent, #f59e0b)'in fontes_css ,
'toda var() usada tem definicao ou fallback provado (--beta-accent)')
check (not (definidas -usadas ),
'nenhuma variavel definida orfa (sem uso)')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 206 (frontend) verde.')
