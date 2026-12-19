"""Beta 147 (backend jogo/social): orcamento acumulado de compensacao
de lag por jogador/partida (500#105) e bloqueio social no backend
(500#265, avancando 500#147 chat da partida e 500#244 desafio direto;
botao na tela e outra frente).

Reproduzido antes: apply_lag_compensation concedia 0,25 s por lance
sem teto acumulado (40 lances forjados = 10 s gratis) e nao existia
rota de bloqueio (DM/desafio/amizade/chat sem block).
DATABASE_PATH=/tmp/b147back.db python3 tests/test_beta147_backend.py
"""
import os 
import sqlite3 
import sys 
import time 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


# re-travado ciclo 3: import _versao antes do primeiro uso (NameError)
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
check (f"'{APP_VERSION}'"in read ('core','config.py'),
'APP_VERSION beta.204 (integrador sobe)')

from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
alice =app .test_client ()
bob =app .test_client ()
carol =app .test_client ()
for client ,name in ((alice ,'alice147'),(bob ,'bob147'),
(carol ,'carol147')):
    check (client .post ('/register',json ={
    'username':name ,'password':'senha-forte-147'}).status_code ==200 ,
    f'registro {name }')
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


    # --- 500#105: orcamento acumulado de lag ------------------------------
from blueprints .game import (# noqa: E402
apply_lag_compensation ,lag_compensation_budget )

check (lag_compensation_budget (60 )==1.0 
and lag_compensation_budget (180 )==3.0 
and lag_compensation_budget (3600 )==10.0 
and lag_compensation_budget (0 )==0.0 
and lag_compensation_budget ('lixo')==0.0 ,
'orcamento de lag escala com o ritmo e saneia lixo (500#105)')
check (abs (apply_lag_compensation (1.0 ,750 ,budget_remaining =0.0 )-1.0 )<1e-9 
and abs (apply_lag_compensation (1.0 ,750 ,budget_remaining =0.1 )-0.9 )<1e-9 
and abs (apply_lag_compensation (1.0 ,750 )-0.75 )<1e-9 
and abs (apply_lag_compensation (1.0 ,750 ,budget_remaining =-5 )-1.0 )<1e-9 
and abs (apply_lag_compensation (1.0 ,750 ,budget_remaining =float ('nan'))-1.0 )<1e-9 ,
'credito de lag respeita o restante do orcamento (500#105)')

# Partida PvP 60+0: pool unico = orcamento (1 s) + folga unica de
# 0,90 s (Ciclo 2) = 1,9 s. Brancas ja gastaram o pool inteiro (1,9),
# pretas tem 0,1 s restantes (usado 1,8). Lance de 1 s no servidor
# declarando 750 ms nao pode render credito alem do restante.
ex ("INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
" time_initial, time_increment, white_time, black_time, last_move_time,"
" turn, status, rated, lag_credit_white, lag_credit_black)"
" VALUES ('lag147','alice147','bob147','alice147','pvp',60,0,60,60,?,"
" 'w','active',0,1.9,1.8)",(time .time ()-1.0 ,))
r =alice .post ('/game/lag147/move',json ={
'username':'alice147','move':'e2e4','client_elapsed_ms':750 })
row =q ("SELECT white_time, lag_credit_white FROM games WHERE id='lag147'")[0 ]
# Beta 279: tolerancia 0,05 -> 0,15 so neste check de relogio — a VM
# compartilhada atual mede ~1,067 s de servidor p/ 1,0 s montados
# (overhead insert->move sob CPU estrangulada); a invariante dura
# (credito exato 1,0, sem credito alem do orcamento) segue exata.
check (r .status_code ==200 and abs (row ['white_time']-59.0 )<0.15 
and abs (row ['lag_credit_white']-1.9 )<1e-9 ,
'pool esgotado (1,9): lance cobra o segundo inteiro (500#105)')
ex ("UPDATE games SET last_move_time=? WHERE id='lag147'",(time .time ()-1.0 ,))
r =bob .post ('/game/lag147/move',json ={
'username':'bob147','move':'e7e5','client_elapsed_ms':750 })
row =q ("SELECT black_time, lag_credit_black FROM games WHERE id='lag147'")[0 ]
check (r .status_code ==200 and abs (row ['black_time']-59.1 )<0.05 
and abs (row ['lag_credit_black']-1.9 )<1e-9 ,
'restante parcial: credito limitado a 0,1 s e gravado (pool 1,9) (500#105)')

# Credito corrompido (negativo/texto) nao reabre o orcamento.
ex ("UPDATE games SET lag_credit_white=-50, last_move_time=? WHERE id='lag147'",
(time .time ()-1.0 ,))
r =alice .post ('/game/lag147/move',json ={
'username':'alice147','move':'g1f3','client_elapsed_ms':750 })
row =q ("SELECT white_time, lag_credit_white FROM games WHERE id='lag147'")[0 ]
check (r .status_code ==200 and row ['white_time']<58.3 
and abs (row ['lag_credit_white']-1.9 )<1e-9 ,
'credito negativo saneado: pool esgotado gravado 1,9 (500#105)')

# --- 500#265: bloqueio social -----------------------------------------
ex ("INSERT INTO friend_requests (sender, recipient, status)"
" VALUES ('alice147','bob147','accepted')")
check (alice .post ('/messages',json ={
'sender':'alice147','recipient':'bob147','content':'oi'}).status_code ==200 ,
'DM entre amigos antes do bloqueio')
anon =app .test_client ()
check (anon .post ('/users/block',json ={'username':'bob147'}).status_code ==401 ,
'bloquear exige autenticacao')
check (alice .post ('/users/block',json ={'username':'alice147'}).status_code ==400 ,
'nao bloqueia a si mesmo')
check (alice .post ('/users/block',json ={'username':'ninguem147'}).status_code ==404 ,
'bloquear inexistente da 404')
check (alice .post ('/users/block',json ={'username':'bob147'}).status_code ==200 ,
'alice bloqueia bob')
check (alice .post ('/users/block',json ={'username':'bob147'}).status_code ==200 
and len (q ("SELECT 1 FROM user_blocks WHERE blocker='alice147'"))==1 ,
'bloquear de novo e idempotente')
check (not q ("SELECT 1 FROM friend_requests WHERE status='accepted'"
" AND ((sender='alice147' AND recipient='bob147')"
" OR (sender='bob147' AND recipient='alice147'))"),
'bloqueio desfaz a amizade')
check (bob .post ('/messages',json ={
'sender':'bob147','recipient':'alice147','content':'oi'}).status_code ==403 
and alice .post ('/messages',json ={
'sender':'alice147','recipient':'bob147','content':'oi'}).status_code ==403 ,
'DM barrada nos dois sentidos apos bloqueio (500#265)')
check (bob .post ('/friends/request',json ={
'recipient':'alice147'}).status_code ==404 
and alice .post ('/friends/request',json ={
'recipient':'bob147'}).status_code ==400 ,
'pedido de amizade barrado sem revelar o bloqueio (500#265)')
check (bob .post ('/challenges/direct',json ={
'recipient':'alice147'}).status_code ==404 
and alice .post ('/challenges/direct',json ={
'recipient':'bob147'}).status_code ==400 ,
'desafio direto barrado apos bloqueio (500#244)')
check (alice .get ('/users/blocked').get_json ().get ('blocked')==['bob147']
and bob .get ('/users/blocked').get_json ().get ('blocked')==[],
'lista de bloqueados e so do dono')

# Chat da partida: quem bloqueou nao ve as mensagens do bloqueado.
ex ("INSERT INTO game_chat (game_id, sender, message)"
" VALUES ('lag147','bob147','provocacao'),('lag147','alice147','gg')")
msgs =alice .get ('/game/lag147/chat').get_json ()['messages']
check ([m ['message']for m in msgs ]==['gg'],
'chat da partida esconde o bloqueado p/ quem bloqueou (500#147)')
msgs =bob .get ('/game/lag147/chat').get_json ()['messages']
check ([m ['message']for m in msgs ]==['provocacao','gg'],
'bloqueado segue vendo o chat normalmente')

# Linha de bloqueio em BLOB (corrompida/legada) tambem vale.
ex ("INSERT INTO friend_requests (sender, recipient, status)"
" VALUES ('alice147','carol147','accepted')")
ex ("INSERT INTO user_blocks (blocker, blocked)"
" VALUES (CAST('alice147' AS BLOB), CAST('carol147' AS BLOB))")
check (carol .post ('/messages',json ={
'sender':'carol147','recipient':'alice147','content':'oi'}).status_code ==403 ,
'bloqueio gravado em BLOB tambem barra a DM')
ex ("DELETE FROM user_blocks WHERE CAST(blocked AS TEXT)='carol147'")

check (alice .post ('/users/unblock',json ={'username':'bob147'}).status_code ==200 
and alice .get ('/users/blocked').get_json ().get ('blocked')==[],
'desbloquear remove o bloqueio')
check (bob .post ('/friends/request',json ={
'recipient':'alice147'}).status_code ==200 ,
'apos desbloquear, pedido de amizade volta a passar')

# Purga de conta: bloqueios proprios saem no reset/delete; bloqueio
# de terceiro contra quem exclui sai na exclusao (nao herda homonimo).
from blueprints .user import (# noqa: E402
_ACCOUNT_PURGE_COMMON ,_ACCOUNT_PURGE_DELETE_ONLY )
check (('user_blocks','blocker')in _ACCOUNT_PURGE_COMMON 
and ('user_blocks','blocked')in _ACCOUNT_PURGE_DELETE_ONLY ,
'purga de conta limpa user_blocks (reset preserva bloqueio alheio)')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):',errors )
    sys .exit (1 )
print ('TODOS OS TESTES PASSARAM')
