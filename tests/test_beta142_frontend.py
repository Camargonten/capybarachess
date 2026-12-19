"""Beta 142 (frente frontend/infra): promocao nos Estudos, cache de
puzzles, timers, historico/Voltar, relogio DOM, i18n observavel,
confirmacao de transferencia e libs atualizadas."""
import base64 
import hashlib 
import importlib .util 
import pathlib 
import re 
import shutil 
import subprocess 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =pathlib .Path (__file__ ).resolve ().parent .parent 
failures =[]


def check (cond ,label ):
    print (('ok  'if cond else 'FAIL')+' '+label )
    if not cond :
        failures .append (label )


def read (*parts ):
    return ROOT .joinpath (*parts ).read_text (encoding ='utf-8')


tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
studies =read ('static','capybara-studies.js')
css =read ('static','capybara-beta.css')

# Regra do ZIP corrigido do Gabriel preservada; versao nao muda aqui.
check ('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }'in tpl ,
'regra CSS toast modo foco preservada')
check (f"APP_VERSION = '{APP_VERSION}'"in read ('core','config.py'),
'APP_VERSION segue beta141 nesta frente')

# 300#290: subpromocao existe nos dados e o seletor cobre puzzle+gambito.
puzzles =read ('static','capybara-puzzles.js')
under =[m for m in re .findall (r'"([a-h][1-8][a-h][1-8][qrbn])"',puzzles )if m [4 ]!='q']
check (bool (under ),'dados tem subpromocao (ex.: %s)'%(under [:2 ],))
check ('function askPromotion(color, callback)'in studies 
and 'function isPromotionMove(game, from, to)'in studies ,
'seletor de promocao dos Estudos existe')
check (studies .count ('askPromotion(')>=3 ,'seletor usado em puzzle e gambito')
for lang in ('pt','en','es','fr','ru','de','hi'):
    check (re .search (r'\b%s: \{ title:'%lang ,studies )is not None ,
    'seletor de promocao traduzido: '+lang )
check ('.study-promotion-overlay'in css and 'min-height: 44px'in css ,
'CSS do seletor com alvo 44px')

# 300#287/285: cache por tema, tabuleiro reaproveitado, timers vivos so no puzzle.
check ('var puzzlesCache = { source: null, byTheme: {} };'in studies ,
'cache de puzzles por tema')
check ('studyBoard.position(currentPuzzle.fen, false)'in studies 
and 'gambitBoard.position(gambitGame.fen(), false)'in studies ,
'tabuleiros reaproveitados quando orientacao/skin iguais')
check ('function ensureStudyTimers()'in studies and 'function stopStudyTimers()'in studies ,
'timers de Estudos nascem/morrem com o puzzle')
init_region =studies .split ('function initStudies()',1 )[1 ].split ('if (document.readyState',1 )[0 ]
check ('setInterval'not in init_region ,'init sem intervalos eternos')

# 300#237: historico das telas principais + Voltar na partida confirma.
check ("window.addEventListener('popstate'"in tpl and 'recordScreenHistory(id)'in tpl ,
'historico/Voltar das telas principais')
check ('await backToLobby(true)'in tpl ,'Voltar na partida pede confirmacao do Menu')
check ('history.replaceState(null'not in tpl ,'limpar query preserva a tela do historico')

# 300#252: relogio sem getElementById/toggle incondicional a cada 100 ms.
clock_region =tpl .split ('function updateClocks()',1 )[1 ].split ('let lastLowTimeTick',1 )[0 ]
check (clock_region .count ("getElementById('btn-claim-victory')")==1 
and 'claim: document.getElementById'in clock_region ,
'botao reivindicar em cache no relogio (1 busca, na criacao do cache)')
check ('toggleIfChanged'in clock_region and 'wholeSeconds % 5 === 0'in clock_region ,
'classes so mudam com estado; varredura de pecas a cada 5 s')

# 500#470/497: TreeWalker com cache por pai; fallback i18n observavel.
check ('const parentDecision = new Map();'in tpl ,'TreeWalker com cache de decisao por pai')
check ('const missingPhrases = new Set();'in tpl and '[i18n] frase sem traducao'in tpl ,
'frase sem traducao registrada, nao silenciosa')

# 500#282: confirmacao nomeia quem recebe a lideranca, 7 idiomas.
check ('Transferir a liderança do clube para {username}?'in tpl 
and 'translateFeaturePhrase('in tpl .split ('async function transferClubLeadership',1 )[1 ][:600 ],
'confirmacao de transferencia nomeia o novo lider')
# Beta 257: a fatia 18 adicionou a mesma frase em additionalPagePhrases
# (que vem antes no arquivo); a linha dos 7 idiomas e a do pagePhrases,
# que comeca com 12 espacos + aspas simples.
# Beta 293 (item 6): frase vive nos arquivos i18n (10 idiomas).
check (tpl .count ('Transferir a liderança do clube para {username}?')>=10 ,
'frase de transferencia nos 10 idiomas')

# 500#55/#56 parcial + 500#499: libs atuais, SRI do jQuery, confetti reduced-motion.
check ('jquery-3.7.1.min.js" integrity="sha256-/JqT3SQfawRcv/BIHPThkBvs0OEvtFFmqPF/lYI/Cxo="'in tpl ,
'jQuery 3.7.1 com SRI')
check ('canvas-confetti@1.9.4'in tpl and tpl .count ('disableForReducedMotion: true')==2 ,
'confetti 1.9.4 respeitando reduced-motion')
check ('jquery-3.5.1'not in tpl and 'canvas-confetti@1.5.1'not in tpl ,
'versoes antigas fora do template')

# scripts/aplicar_sri.py confere pin sha256 sem duplicar integrity.
spec =importlib .util .spec_from_file_location ('aplicar_sri',ROOT /'scripts'/'aplicar_sri.py')
sri =importlib .util .module_from_spec (spec )
spec .loader .exec_module (sri )
check ('jquery-3.7.1.min.js'in ' '.join (sri .RECURSOS )
and 'canvas-confetti@1.9.4'in ' '.join (sri .RECURSOS ),
'aplicar_sri com as URLs novas')
payload =b'conteudo-de-teste'
pin ='sha256-'+base64 .b64encode (hashlib .sha256 (payload ).digest ()).decode ()
html ='\n'.join (
'<script src="%s"%s></script>'%(url ,' integrity="%s" crossorigin="anonymous"'%pin 
if 'jquery'in url else '')
for url in sri .RECURSOS )
out =sri .processar (html ,baixar_url =lambda url :payload )
check (out .count ('integrity=')==len (sri .RECURSOS ),'SRI aplicado/conferido sem duplicar')
check (pin in out ,'pin sha256 do jQuery conferido no mesmo algoritmo')
try :
    sri .processar (html ,baixar_url =lambda url :b'outro-conteudo')
    check (False ,'pin divergente deve falhar')
except SystemExit :
    check (True ,'pin divergente deve falhar')

    # Teste comportamental JS (Estudos) quando node esta disponivel.
node =shutil .which ('node')
if node :
    result =subprocess .run ([node ,str (ROOT /'tests'/'beta142_frontend_test.js')],
    capture_output =True ,text =True ,timeout =60 )
    check (result .returncode ==0 and 'beta142_frontend_test: ok'in result .stdout ,
    'teste JS de Estudos (subpromocao/cache/timers/tabuleiro)')
    if result .returncode !=0 :
        print (result .stdout ,result .stderr )
else :
    print ('skip teste JS: node ausente')

if failures :
    print ('\n%d falha(s)'%len (failures ))
    sys .exit (1 )
print ('\ntest_beta143_frontend: ok')
