"""Beta 209 (frente frontend) — versoes alinhadas + auditoria HHH.

Sem mudanca visual nesta rodada (frentes de avaliacao e
backend): o teste trava a consistencia de versao entre config,
service worker (cache + precache) e template (?v= unico),
preserva a regra CSS do toast de conexao em modo foco byte a
byte (1x) e trava a auditoria de IDs estaticos do template
(489, nenhum duplicado). A auditoria GGG da Beta 208 (todo id
referenciado pelo JS resolve) segue travada aqui.

Auditoria estrutural nova HHH (300#300), irma das auditorias
de classes/ids das Betas 205-208: todo seletor #id do CSS do
projeto (blocos <style> do template + capybara-beta.css +
capybara-custom.css, comentarios removidos e cores hex fora
da conta — 117 seletores distintos) resolve para um id que
existe: nos 502 ids estaticos do template, nos 5 criados em
runtime via .id = '...' ou num id de markup montado pelo JS
em string (ex.: o cartao beta-more-card). Sobram 4 seletores
mortos travados por nome, com a evidencia conferida nesta
rodada: #beta-tip e #beta-highlights (o JS consulta os dois
com guarda de nulo em capybara-beta.js e nenhum markup os
cria), #bot-picker (o elemento virou official-bot-picker no
template) e #install-app-btn (consulta guardada no template,
elemento inexistente). Seletor para id inexistente nao
quebra nada em voz alta — so pesa a folha —, por isso o
conjunto morto fica travado: elemento novo com um desses ids
tem que atualizar este teste de proposito.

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

# --- auditoria GGG (Beta 208): id referenciado pelo JS resolve -------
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

# --- auditoria HHH: seletor #id do CSS resolve ------------------------
estilos =''.join (re .findall (r'<style[^>]*>(.*?)</style>',tpl ,re .S ))
estilos +=read ('static','capybara-beta.css')
estilos +=read ('static','capybara-custom.css')
estilos =re .sub (r'/\*.*?\*/','',estilos ,flags =re .S )
seletores =set (re .findall (r'#([A-Za-z][\w-]*)',estilos ))
# Cores hex (#fff, #a7c4b5...) nao sao seletor de id: fora da
# conta os tokens que sao hex puro de 3/4/6/8 digitos.
seletores ={s for s in seletores 
if not re .fullmatch (
r'[0-9a-fA-F]{3}|[0-9a-fA-F]{4}'
r'|[0-9a-fA-F]{6}|[0-9a-fA-F]{8}',s )}
check (len (seletores )==129 ,# Ciclo 6: delta auditado guerra/Google/molduras/vazios;  Beta 297: #club-list-container/#missions-done-list no CSS  # Beta 295: #rank-search-results  # Beta 290
f'seletores #id distintos auditados ({len (seletores )})')
# Ids de markup montado pelo JS em string (innerHTML) tambem
# existem de verdade: o cartao beta-more-card nasce assim em
# capybara-beta.js, fora do template estatico.
ids_js_markup =set (re .findall (r'id="([^"]+)"',fontes_js ))
existentes =ids_estaticos |criados |ids_js_markup 
mortos =sorted (seletores -existentes )
check (mortos ==['beta-highlights','beta-tip',
'install-app-btn'],  # Ciclo 4: #bot-picker removido
f'seletores mortos travados por nome ({mortos })')
check ('beta-more-card'in ids_js_markup 
and 'beta-more-card'in seletores ,
'cartao montado pelo JS conta como existente')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):',errors )
    sys .exit (1 )
print ('Beta 209 (frontend) verde.')
