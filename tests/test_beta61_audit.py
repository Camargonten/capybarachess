"""Beta 61: reset/exclusão não limpavam study_solved; trava do /game/create.

Bugs reproduzidos antes da correção:

1. ``study_solved`` faltava nas listas de limpeza do ``/account/reset`` e
   do ``/account/delete``. Depois do reset, o próximo ``/studies/progress``
   recalculava as missões de Estudos/gambitos a partir das linhas
   sobreviventes: missões já resgatadas completavam de novo e pagavam as
   moedas outra vez (repetível a cada reset). Depois da exclusão, uma
   conta nova com o mesmo username herdava todo o progresso de Estudos.
   Correção: ``study_solved`` nas duas listas; no reset também entram os
   irmãos da mesma classe que faltavam (``club_messages``,
   ``club_challenges``, ``game_chat`` — o reset já apaga a participação
   em clubes, mas mensagens/desafios abertos ficavam).
2. O ``/game/create`` tomava a trava ``game:{id recém-gerado}`` — escopo
   que ninguém mais toma. No PostgreSQL (trava consultiva por escopo, ao
   contrário do BEGIN IMMEDIATE do SQLite) dois POSTs simultâneos liam o
   mesmo ``active_count`` e passavam do limite de 3 partidas ativas.
   Correção: trava ``user-games:{username}``, a mesma do ``/game/restore``.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta61.db python3 tests/test_beta61_audit.py
"""
import os 
import sys 
import threading 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
import blueprints .game as game_module # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from blueprints .user import _study_puzzle_themes # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-teste-61'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return c 


def login (c ,username ):
    r =c .post ('/login',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return c 


def coins_of (username ):
    with get_db ()as conn :
        return conn .execute (
        "SELECT coins FROM users WHERE username = ?",(username ,)).fetchone ()['coins']


def count_where (sql ,params =()):
    with get_db ()as conn :
        return conn .execute (sql ,params ).fetchone ()[0 ]


themes =_study_puzzle_themes ()
attack_id =next (pid for pid ,t in themes .items ()if t =='attack')

# --- A: reset não pode ressuscitar missões de Estudos nem pagar de novo ---
ca =register (client (),'ResetEstudos61')
r =ca .post ('/studies/progress',json ={'solved_ids':[attack_id ]})
check (r .status_code ==200 and 41 in r .get_json ().get ('newly_completed',[]),
'missão 41 completa ao resolver o 1º problema')
limiter ._requests .clear ()
r =ca .post ('/missions/claim',json ={'mission_id':41 })
check (r .status_code ==200 and coins_of ('ResetEstudos61')==110 ,
'resgate da missão 41 paga uma vez')
limiter ._requests .clear ()
# Mensagem de clube e de partida do usuário: reset também limpa (mesma classe).
with get_db ()as conn :
    conn .execute ("INSERT INTO club_messages (club_id, sender, content) VALUES (1, ?, 'oi')",
    ('ResetEstudos61',))
    conn .execute ("INSERT INTO game_chat (game_id, sender, message) VALUES ('x', ?, 'oi')",
    ('ResetEstudos61',))
    conn .execute ("INSERT INTO club_challenges (club_id, creator, time_control, mode, status) "
    "VALUES (1, ?, '180,2', 'blitz', 'open')",('ResetEstudos61',))
r =ca .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PASSWORD })
check (r .status_code ==200 ,'reset aceito')
limiter ._requests .clear ()
check (count_where ("SELECT COUNT(*) FROM study_solved WHERE username = 'ResetEstudos61'")>0 ,
'reset preserva study_solved anti-farm (Beta 115)')
check (count_where ("SELECT COUNT(*) FROM club_messages WHERE sender = 'ResetEstudos61'")==0 ,
'reset apaga club_messages do usuário')
check (count_where ("SELECT COUNT(*) FROM game_chat WHERE sender = 'ResetEstudos61'")==0 ,
'reset apaga game_chat do usuário')
check (count_where ("SELECT COUNT(*) FROM club_challenges WHERE creator = 'ResetEstudos61'")==0 ,
'reset apaga desafios de clube abertos do usuário')
check (coins_of ('ResetEstudos61')==100 ,'reset volta para 100 moedas')
login (ca ,'ResetEstudos61')
r =ca .post ('/studies/progress',json ={'solved_ids':[]})
body =r .get_json ()
check (body .get ('newly_completed')==[],
'sync vazia após reset não completa missão de novo (Beta 115 anti-farm)')
limiter ._requests .clear ()
r =ca .post ('/missions/claim',json ={'mission_id':41 })
check (r .status_code ==400 and coins_of ('ResetEstudos61')==100 ,
'missão 41 não paga de novo após o reset')

# --- B: excluir a conta não deixa herança para o próximo dono do nome ---
cb =register (client (),'Saiu61')
r =cb .post ('/studies/progress',json ={'solved_ids':[attack_id ]})
check (r .status_code ==200 and r .get_json ().get ('solved')==1 ,'conta antiga resolve 1 problema')
limiter ._requests .clear ()
r =cb .post ('/account/delete',json ={'confirmation':'Saiu61','password':PASSWORD })
check (r .status_code ==200 ,'exclusão aceita')
limiter ._requests .clear ()
check (count_where ("SELECT COUNT(*) FROM study_solved WHERE username = 'Saiu61'")==0 ,
'exclusão apaga study_solved')
cc =register (client (),'Saiu61')
r =cc .post ('/studies/progress',json ={'solved_ids':[]})
body =r .get_json ()
check (body .get ('solved')==0 and body .get ('newly_completed')==[],
'conta nova com o mesmo nome não herda Estudos')

# --- C: /game/create com trava por usuário (não por id recém-gerado) ---
src =read ('blueprints','game.py')
start =src .index ("def game_create():")
end =src .index ("@game_bp.route('/game/<game_id>/join'",start )
create_section =src [start :end ]
check ('begin_scoped_transaction(conn, f"user-games:{username}")'in create_section ,
'/game/create trava por usuário antes de contar partidas ativas')
check ('f"game:{game_id}"'not in create_section .split ('active_count')[0 ],
'/game/create não trava mais pelo id recém-gerado')

# Fluxo: 3 partidas ativas de bot, a 4ª criação é recusada com 409.
cd =register (client (),'CriaMuito61')
created =[]
for i in range (3 ):
    r =cd .post ('/game/create',json ={
    'mode':'bot','color':'white','time_control':'180,2',
    'bot_number':1 ,'bot_rating':500 ,'rated':True })
    limiter ._requests .clear ()
    check (r .status_code ==200 ,f'criação {i +1 } de bot aceita')
    created .append (r .get_json ()['game_id'])
r =cd .post ('/game/create',json ={
'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'bot_rating':500 ,'rated':True })
limiter ._requests .clear ()
check (r .status_code ==409 ,f'4ª partida ativa recusada (HTTP {r .status_code })')
n_active =count_where (
"SELECT COUNT(*) FROM games WHERE status = 'active' AND (white_user = 'CriaMuito61' OR black_user = 'CriaMuito61')")
check (n_active ==3 ,'continuam exatamente 3 partidas ativas')

# --- D: versão beta61 em config, SW e assets ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v63')

if errors :
    print (f'\nBeta 61: {len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 61: tudo certo.')
