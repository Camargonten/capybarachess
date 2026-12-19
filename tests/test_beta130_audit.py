"""Beta 130 (revisao continua 15 min): bot/chat/classico + itens ja corrigidos provados.

500#348/#359 pensamento do bot limitado perto dos 20 s; #146 chat so
em partida ativa; #181 erro classico especifico; #26/#51/#73 decisoes
documentadas; #130/#180/#399/#415 ja estavam corrigidos/documentados
e ganham prova nesta rodada antes de fechar na lista.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta131.db python3 tests/test_beta131_audit.py
"""
import os ,sys ,time 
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
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta131')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
for phrase in ('O chat só aceita mensagens durante a partida.',
'Este bot é do modo Bermuda: escolha-o pelo catálogo clássico do ritmo.'):
    check (phrase in tpl ,f'frase beta131 nos 7 idiomas: {phrase [:30 ]}')
check ('ASSINADA, nao cifrada'in read ('core','auth_sessions.py'),
'sessao assinada documentada (500#26)')
check ("sem 'preload' de proposito"in read ('core','security.py'),
'decisao HSTS sem preload documentada (500#51)')
check ('enumeracao'in read ('blueprints','auth.py'),
'enumeracao no cadastro documentada (500#73)')
check ('Anti-pirataria realista'in read ('SEGURANCA.md')
and 'servidor'in read ('SEGURANCA.md'),
'anti-pirataria documentada em SEGURANCA.md (500#415)')

# 500#399: identidade classica unica e bandeira existente para todo codigo.
from core .bot_identity import classic_bot_identity 
names ,codes ={},set ()
for n in range (1 ,712 ):
    name ,code =classic_bot_identity (n )
    names .setdefault (name ,[]).append (n )
    if code :codes .add (code )
dupes ={k :v for k ,v in names .items ()if len (v )>1 }
check (not dupes ,f'nomes classicos 1-711 unicos (dupes={list (dupes )[:3 ]}) (500#399)')
missing =[c for c in codes 
if not os .path .exists (os .path .join (ROOT ,'static','flags',c .lower ()+'.svg'))]
check (not missing ,f'toda bandeira classica tem SVG (faltam={missing }) (500#399)')

# 500#348/#359: pensamento limitado pelo relogio, think_ms coerente.
import chess 
from core .engine import get_bot_move_fide 
board =chess .Board ()
t0 =time .monotonic ()
move ,think_ms =get_bot_move_fide (board ,500 ,remaining_time =20.5 )
elapsed =time .monotonic ()-t0 
check (move in [m .uci ()for m in board .legal_moves ]and think_ms ==500 
and elapsed <2.0 ,
f'com 20,5s pensa 0,5s nao 4s (think_ms={think_ms }, {elapsed :.2f}s) (500#348)')
move ,think_ms =get_bot_move_fide (board ,500 ,remaining_time =15 )
# Beta 290: modo rapido tem piso de busca por faixa (era 1 ms e o
# bot forte virava lance cego); fraco 500 com 15 s busca 100 ms.
check (think_ms ==100 ,f'com 15s piso de busca, nao 1ms (think_ms={think_ms }) (Beta 290)')
move ,think_ms =get_bot_move_fide (board ,500 ,remaining_time =300 ,min_think_seconds =0 )
check (think_ms ==1 ,'dica sem sono segue instantanea (500#359)')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter 
app =install (xadrez .app );app .testing =True 

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

ana =client ('Ana130')
bia =client ('b130_bia')
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

def game (gid ,status ):
    with get_db ()as conn :
        conn .execute (
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,fen,history,turn) VALUES (?,?,?,?, 'pvp',?,?, '[]','w')",
        (gid ,'Ana130','b130_bia','Ana130',status ,START ))

        # 500#146: chat envia em ativa/encerrada (gg); abortada/waiting nao.
for gid ,status ,esperado in (('b130ativa','active',200 ),
('b130fim','finished',200 ),
('b130abort','aborted',400 ),
('b130wait','waiting',400 )):
    game (gid ,status )
    r =ana .post (f'/game/{gid }/chat',json ={'message':'ola'})
    check (r .status_code ==esperado ,
    f'chat POST {status } -> {esperado } ({r .status_code }) (500#146)')
r =ana .get ('/game/b130fim/chat')
check (r .status_code ==200 ,f'chat GET encerrada le historico ({r .status_code }) (500#146)')

# 500#181: bot classico sem classic_mode diz o que falta.
limiter ._requests .clear ()
r =ana .post ('/game/create',json ={'mode':'bot','bot_number':100 ,
'bot_rating':1500 ,'color':'white',
'time_initial':180 ,'time_increment':0 })
check (r .status_code ==400 and 'Bermuda'in (r .get_json ()or {}).get ('error',''),
f'bot 100 sem classic_mode erro especifico ({r .status_code }) (500#181)')

# 500#130: premio sem linha em users nao consome o award.
from blueprints .game import award_game_coins 
game ('b130moeda','finished')
with get_db ()as conn :
    conn .execute ("UPDATE games SET black_user='Fantasma130' WHERE id='b130moeda'")
    paid =award_game_coins (conn ,'b130moeda','Fantasma130',50 )
    row =conn .execute ("SELECT 1 FROM game_coin_awards WHERE game_id='b130moeda'").fetchone ()
check (paid ==0 and row is None ,
'award sem conta nao registra premio fantasma (500#130)')

# 500#180: nome classico em BLOB nao vira identidade "Bot: b'...'".
from blueprints .game import _as_text 
check (_as_text ('Nome130'.encode ())=='Nome130'
and "_as_text(classic_opponent['bot_name'])"in read ('blueprints','game.py'),
'nome classico BLOB decodificado antes da identidade (500#180)')

r =app .test_client ().get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),'health beta131')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('beta131 ok')
