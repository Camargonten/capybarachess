"""Beta 113 (revisão contínua 15 min): auditoria frontend (MELHORIAS_300).

Correções provadas aqui (reproduzidas antes na sonda /tmp/probe113.js
sobre a base Beta 112 — 19 verificações, 15 itens):
#224 tradutor não percorre script/style/texto do usuário; #225 botão
Google não restaura frase anterior; #233 coins/rating/skin saneados;
#236 timer Missões não expulsa nem sobrevive à saída do lobby;
#249 poll PvP/espectador com timeout; #250 FEN validado antes do load;
#254 resize da revisão preso ao tabuleiro dela; #255 listKey com
idioma/análise; #261 onclick inline escapa aspas simples; #265 retry
de imagem respeita query e reseta; #266 toast/status online sem timer
velho; #270 CSRF só de resposta same-origin; #271 material após
promoção e cor indefinida; #273 barra inferior relê idioma; #284
loadState/saveState dos Estudos robustos e sem gravação à toa.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta113.db python3 tests/test_beta113_audit.py
"""
import os ,re ,shutil ,subprocess ,sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()

tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
beta =read ('static','capybara-beta.js')
studies =read ('static','capybara-studies.js')

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and ASSET_V in read ('static','sw.js'),'SW v113 + precache beta113')
check (f'?v={ASSET_V}'in tpl and '?v=beta113'not in tpl ,f'assets ?v={ASSET_V} no template')
# Regra CSS do Gabriel (toast de conexão em modo foco) preservada.
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')

# --- #224/#225 tradutor e Google -------------------------------------------
check ("closest('script, style, textarea, noscript, code, pre"in tpl 
and '[data-no-translate]'in tpl ,'#224 TreeWalker pula script/style/campo/texto do usuário')
check (tpl .count ('data-no-translate')>=10 ,'#224 contêineres de chat/listas marcados data-no-translate')
check ("setLocalizedText(googleButton, data.google_enabled ? 'Continuar com Google'"in tpl 
and 'node.__capybaraText = phrasePT'in tpl ,'#225 botão Google localizado sem restaurar frase guardada (Beta 116 F5)')
for phrase in ('Continue with Google','Continuar con Google','Continuer avec Google',
'Продолжить с Google','Mit Google fortfahren','Google के साथ जारी रखें'):
    check (phrase in tpl ,f'#225 "Continuar com Google" traduzido: {phrase }')

    # --- #233 coins/rating/skin -------------------------------------------------
check ('userData.coins = Math.max(0, Math.floor(safeNum(userData.coins)))'in tpl 
and 'userData.rating = Math.floor(safeNum(userData.rating))'in tpl ,
'#233 coins/rating saneados no lobby')
check ("typeof skinId === 'string' && /^[a-z0-9_-]+$/i.test(skinId)"in tpl 
and 'if (skinClass) boardElement.classList.add(skinClass)'in tpl ,
'#233 skin corrompida não quebra classList')

# --- #236 missões ------------------------------------------------------------
check ('missionsAutoReturnTimer = setTimeout'not in tpl ,'#236 sem retorno automático das Missões p/ Bots')
show_only =tpl [tpl .index ('function showOnlyScreen'):tpl .index ('function openConfig')]
check ('missionsAutoReturnTimer'in show_only ,'#236 sair do lobby cancela timer de missões')

# --- #249/#250 polls ----------------------------------------------------------
check ('function pollFetchState'in tpl and 'AbortController'in tpl 
and tpl .count ('pollFetchState(gidAtFetch)  // Beta 113')==2 ,'#249 polls PvP/espectador com timeout de 5 s')
# Beta 293 (item 4): comparacao virou samePosition (en passant
# chess.js x python-chess); a validacao do FEN continua a mesma.
check ('function isValidFen'in tpl and 'isValidFen(state.fen) && !samePosition(state.fen, game.fen())'in tpl 
and '!state || !isValidFen(state.fen)'in tpl ,'#250 FEN validado antes do load nos dois polls')

# --- #254/#255 revisão ---------------------------------------------------------
check ('const boardAtOpen = replayBoard;'in tpl and 'boardAtOpen === replayBoard'in tpl ,
'#254 resize preso ao tabuleiro da própria revisão')
check ('${currentLanguage}:${analysisKey}'in tpl ,'#255 listKey com idioma e conteúdo da análise')

# --- #261 aspas simples ---------------------------------------------------------
check ("function inlineArg(value) { return encodeURIComponent(String(value ?? '')).replace(/'/g, '%27'); }"in tpl ,
'#261 inlineArg escapa aspas simples')
check ("'${encodeURIComponent("not in tpl and tpl .count ("'${inlineArg(")>=15 ,
'#261 nenhum onclick inline com encodeURIComponent cru')

# --- #265/#266 imagem/toast/online ----------------------------------------------
check ("retryUrl.searchParams.set('retry'"in tpl and 'delete img.dataset.retry'in tpl ,
'#265 retry respeita query existente e reseta no load')
check ('clearTimeout(showConnectionToast._timer)'in tpl ,'#266 timer do toast anterior cancelado')
check ('let onlineCheckSeq = 0;'in tpl and tpl .count ('seq !== onlineCheckSeq')==2 ,
'#266 status online só aceita a checagem mais nova')

# --- #270/#271/#273 capybara-beta.js ----------------------------------------------
check ('if (sameOrigin) {'in beta and "response.headers.get('X-CSRF-Token')"in beta ,
'#270 CSRF só de resposta same-origin')
check ('promotedAlive'in beta and "provided.playerColorChoice === 'white' ? 'w' : null"in beta ,
'#271 promoção descontada e cor indefinida não vira brancas')
check ('function refreshNavLabels()'in beta and 'refreshNavLabels: refreshNavLabels'in beta 
and 'CapybaraBeta.refreshNavLabels()'in tpl ,'#273 barra inferior relê idioma na troca')

# --- #284 estudos -------------------------------------------------------------------
check ("Array.isArray(value)) value = {};"in studies  # Ciclo 7: sanitizeState and 'lastSavedJson'in studies 
and 'if (json === lastSavedJson) return;'in studies ,
'#284 loadState rejeita tipo errado e saveState não regrava igual')

# --- Comportamental via Node (funções reais extraídas) -------------------------------
node =shutil .which ('node')
check (node is not None ,'node disponível p/ prova comportamental')
if node :
    script =r'''
const fs=require('fs');const R=process.argv[1];
const tpl=fs.readFileSync(R+'/templates/index.html/index.html','utf8');
const beta=fs.readFileSync(R+'/static/capybara-beta.js','utf8');
let fails=0;const ok=(c,l)=>{console.log((c?'ok   ':'FALHA')+' [node] '+l);if(!c)fails++;};
// #261 inlineArg real
eval(tpl.match(/function inlineArg\(value\) \{[^}]+\}/)[0]);
ok(inlineArg("o'brien;alert(1)")==="o%27brien%3Balert(1)",'#261 aspa simples escapada');
ok(decodeURIComponent(inlineArg("o'brien"))==="o'brien",'#261 decode desfaz %27');
// #233 pieceSkinClass real
eval(tpl.slice(tpl.indexOf('function pieceSkinClass'),tpl.indexOf('function applyActiveCosmetics')));
ok(pieceSkinClass('skin_ouro')==='piece-skin-ouro','#233 skin válida vira classe (controle)');
ok(pieceSkinClass(42)===''&&pieceSkinClass({})===''&&pieceSkinClass('a b')===''&&pieceSkinClass(null)==='',
   '#233 skin corrompida vira vazio sem quebrar');
// #271 materialSummary real
eval("var PIECE_VALUES={p:1,n:3,b:3,r:5,q:9,k:0};var INITIAL_COUNTS={p:8,n:2,b:2,r:2,q:1,k:1};"
  +beta.slice(beta.indexOf('function materialSummary'),beta.indexOf('/* Imersão 3'))
        .replace('function materialSummary','globalThis.materialSummary=function'));
const start=materialSummary('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1');
ok(start.capturedByWhite.length===0&&start.capturedByBlack.length===0&&start.diff===0,'#271 posição inicial sem capturas (controle)');
const promoted=materialSummary('Q7/8/8/8/8/8/k6K/1Q6 w - - 0 1');
ok(promoted.capturedByBlack.filter(p=>p==='p').length===7,'#271 promoção não conta peão capturado (7, não 8)');
// captura com promoção: peão branco captura torre e promove (torre preta some, peão não vira capturado)
const capPromo=materialSummary('Q7/8/8/8/8/8/k6K/1Qr5 w - - 0 1');
ok(capPromo.capturedByWhite.includes('r')&&capPromo.capturedByBlack.filter(p=>p==='p').length===7,
   '#271 captura+promoção: torre capturada, peão não');
// #284 loadState/saveState reais com localStorage falso
const studies=fs.readFileSync(R+'/static/capybara-studies.js','utf8');
const ls=studies.slice(studies.indexOf('function sanitizeState'),studies.indexOf('function formatTime'));  // Ciclo 7: loadState usa sanitize/readDisk/merge
let store={};let writes=0;
globalThis.localStorage={getItem:k=>store[k]??null,setItem:(k,v)=>{writes++;store[k]=v;}};
globalThis.appState=()=>({username:'Ana'});
let state=null,stateKey='',currentTheme='attack';const THEMES=['attack','mate'];
let stateOwner='',stateDiskExisted=false,stateDeletedOwner='',sessionMismatchFor='';  // Ciclo 7: dono/multi-aba
eval(ls.replace('function loadState','globalThis.loadState=function').replace('function saveState','globalThis.saveState=function'));
for(const bad of ['null','[]','"x"','42','{"solved":[1,2],"theme":9}']){
  store={'capybara-studies-v1:ana':bad};state=null;stateKey='';
  const s=loadState();
  ok(s&&typeof s==='object'&&!Array.isArray(s)&&typeof s.solved==='object'&&!Array.isArray(s.solved),
     '#284 loadState sobrevive a '+bad);
}
store={};state=null;stateKey='';loadState();state.solved.p1=true;
saveState();const w1=writes;saveState();saveState();
ok(writes===w1,'#284 saveState sem mudança não regrava');
state.solved.p2=true;saveState();
ok(writes===w1+1,'#284 saveState com mudança grava uma vez (controle)');
process.exit(fails?1:0);
'''
    proc =subprocess .run ([node ,'-e',script ,ROOT ],capture_output =True ,text =True ,timeout =60 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova comportamental Node (261/233/271/284)')

print ('FALHAS:',len (errors ))
sys .exit (1 if errors else 0 )
