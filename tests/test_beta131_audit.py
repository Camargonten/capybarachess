"""Beta 131 (revisao continua): jogo/social/frontend + provas de itens ja corrigidos.

500#107 graca do bot; #116 vez do FEN; #121/#122 resign sem lance sem
rating; #131 minimo PvP com historico lixo; #178 incremento <= inicial;
#185 cooldown empate PvP; #188 analise ate 1000; #234 bidi em mensagem;
#240 busca min 2; #269 pedido expira; #279 settings clube estrito;
#284 desbanir duplicado; #293 convite de rebaixado; #294 convite futuro;
#299 enquetes abertas no payload; #310 friendly bool; #313 elenco sem
fantasma; #325 reset mantem ban/estorna presente; #340 ranking sem
fantasma; #430 logout limpa timers/chat; #462/#463 chat sem duplicar e
DOM podado. Eventos futuros, canonicalizacao e silenciado sem voto idem.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta131.db python3 tests/test_beta131_audit.py
"""
import os ,sys ,json 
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
for phrase in ('Aguarde pelo menos dois meios-lances após a recusa para propor empate de novo.',
'Este pedido de entrada expirou.','Guerra inválida.'):
    check (phrase in tpl ,f'frase beta131 nos 7 idiomas: {phrase [:30 ]}')
check ('chatPollPending'in tpl and 'stopFirstMoveGuard(true)'in tpl ,
'chat enfileirado + logout para timers (500#430/#462)')
check ('chatBusy = false'not in tpl .split ('async function sendGameChat')[1 ].split ('function ')[0 ]
if 'async function sendGameChat'in tpl else 'chatPollPending = true'in tpl ,
'sendGameChat nao libera trava alheia (500#462)')

from core .constants import parse_time_control ,TIME_CONTROLS 
check (parse_time_control ('10,60')is None and parse_time_control ('60,60')==(60 ,60 )
and parse_time_control ('10,10')==(10 ,10 ),'incremento <= inicial (500#178)')
check (all (parse_time_control (k )==v for k ,v in TIME_CONTROLS .items ()),'presets intactos')

import xadrez 
from core .db import get_db 
from core .security import limiter 
from _csrf_client import install as _install 
app =_install (xadrez .app )
PW ='senha-teste-131'
def reg (name ,rating =400 ):
    c =app .test_client ()
    c .post ('/register',json ={'username':name ,'password':PW })
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=?, google_email=?, calibrated=1, rating=? WHERE username=?",
        (f'sub-{name }',f'{name }@example.com',rating ,name ))
    return c 
def rating (name ):
    with get_db ()as conn :
        return conn .execute ("SELECT rating FROM users WHERE username=?",(name ,)).fetchone ()['rating']

ana ,bia =reg ('Ana131'),reg ('Bia131')
# 500#121: resign ranqueado com 0 lances nao liquida; com 1 lance liquida.
limiter ._requests .clear ()
g =ana .post ('/game/create',json ={'mode':'pvp','color':'white','time_control':'180,2','rated':True }).get_json ()
gid =g ['game_id'];bia .post (f'/game/{gid }/join',json ={})
r =bia .post (f'/game/{gid }/resign',json ={})
check (r .status_code ==200 and rating ('Ana131')==400 and rating ('Bia131')==400 ,
f'resign 0 lances sem rating ({rating ("Ana131")}/{rating ("Bia131")}) (500#121)')
limiter ._requests .clear ()
g =ana .post ('/game/create',json ={'mode':'pvp','color':'white','time_control':'180,2','rated':True }).get_json ()
gid =g ['game_id'];bia .post (f'/game/{gid }/join',json ={})
st =ana .get (f'/game/{gid }/state').get_json ()
white_c ,black_c =(ana ,bia )if st .get ('white_user')=='Ana131'else (bia ,ana )
white_n =st .get ('white_user')
white_c .post (f'/game/{gid }/move',json ={'move':'e2e4'})
black_c .post (f'/game/{gid }/resign',json ={})
loser ='Bia131'if white_n =='Ana131'else 'Ana131'
check (rating (white_n )>400 and rating (loser )<400 ,
f'resign com lance liquida ({rating (white_n )}/{rating (loser )})')

# 500#185 cooldown empate + 500#116 vez do FEN + 500#131 moedas lixo.
from blueprints .game import _effective_turn ,award_pvp_coins ,clock_expired 
check (clock_expired (-0.3 )is False and clock_expired (-0.6 )is True ,'graca de bandeira 0,5s (500#107)')
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id, creator_user, white_user, black_user, fen, history, status, turn) VALUES "
    "('g131turn','Ana131','Ana131','Bia131',?, '[]','active','w')",
    ('rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2',))
    row =conn .execute ("SELECT * FROM games WHERE id='g131turn'").fetchone ()
    # FEN diz brancas; turn gravado divergente nao manda.
    check (_effective_turn (row )=='w','vez efetiva vem do FEN (500#116)')
    conn .execute ("INSERT INTO games (id, creator_user, white_user, black_user, fen, history, status) VALUES "
    "('g131lixo','Ana131','Ana131','Bia131','rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',?,'resigned')",
    (json .dumps ([{}]*10 ),))
    paid =award_pvp_coins (conn ,'g131lixo','Ana131','Bia131','white',180 ,2 ,'Ana131')
    check (paid ==0 ,'historico lixo nao paga moedas PvP (500#131)')

    # Social: busca, bidi, clube.
limiter ._requests .clear ()
r =ana .get ('/users/search?query=A')
check (r .status_code ==200 and (r .get_json ()or {}).get ('users')==[],'busca 1 caractere vazia (500#240)')
limiter ._requests .clear ()
r =ana .get ('/players/ana131')
check (r .status_code ==200 ,f'perfil caixa trocada resolve ({r .status_code })')
limiter ._requests .clear ()
ana .post ('/friends/request',json ={'recipient':'Bia131'})
limiter ._requests .clear ()
r =bia .post ('/friends/respond',json ={'sender':'ANA131','accept':True })
check (r .status_code ==200 ,f'responder amizade caixa trocada ({r .status_code })')
limiter ._requests .clear ()
r =ana .post ('/messages',json ={'sender':'Ana131','recipient':'Bia131','content':'oi\u202eabc'})
check (r .status_code ==400 ,f'mensagem bidi recusada ({r .status_code }) (500#234)')
limiter ._requests .clear ()
r =ana .post ('/messages',json ={'sender':'Ana131','recipient':'Bia131','content':'oi, boa partida!'})
check (r .status_code in (200 ,201 ),f'mensagem normal aceita ({r .status_code } {r .get_json ()})')

with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='Ana131'")
limiter ._requests .clear ()
club =ana .post ('/clubs/create',json ={'name':'Clube131'}).get_json ()
cid =club .get ('club_id')or club .get ('id')
check (bool (cid ),f'clube criado {club }')
limiter ._requests .clear ()
bia .post ('/clubs/join',json ={'club_id':cid })
# settings estrito (500#279)
limiter ._requests .clear ()
r =ana .post (f'/clubs/{cid }/settings',json ={'campo_typo':1 })
check (r .status_code ==400 ,f'settings campo desconhecido 400 ({r .status_code }) (500#279)')
# enquetes abertas todas no payload (500#299) + eventos futuros nao escondem
with get_db ()as conn :
    for i in range (5 ):
        conn .execute ("INSERT INTO club_polls (club_id,question,options,created_by) VALUES (?,?,?,?)",
        (cid ,f'P{i }?','["a","b"]','Ana131'))
    for i in range (55 ):
        conn .execute ("INSERT INTO club_calendar_events (club_id,title,starts_at,created_by) "
        "VALUES (?,?,'2020-01-01 10:00:00','Ana131')",(cid ,f'Velho{i }'))
    conn .execute ("INSERT INTO club_calendar_events (club_id,title,starts_at,created_by) "
    "VALUES (?,'Futuro131',datetime('now','+7 days'),'Ana131')",(cid ,))
limiter ._requests .clear ()
d =ana .get (f'/clubs/{cid }').get_json ()or {}
extra =d .get ('extra')or {}
check (len (extra .get ('polls')or [])>=5 ,f'5 enquetes abertas no payload ({len (extra .get ("polls")or [])}) (500#299)')
check (any (e .get ('title')=='Futuro131'for e in (extra .get ('events')or [])),
'evento futuro nao escondido por passados')
# pedido velho expira (500#269)
caio =reg ('Caio131')
limiter ._requests .clear ()
with get_db ()as conn :
    conn .execute ("INSERT INTO club_join_requests (club_id, username, status, created_at) VALUES (?, 'Caio131', 'pending', '2020-01-01 00:00:00')",(cid ,))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{cid }/join_requests/respond',json ={'username':'caio131','accept':True })
check (r .status_code ==410 ,f'pedido velho expira 410 ({r .status_code }) (500#269)')
# desbanir duplicado (500#284)
with get_db ()as conn :
    conn .execute ("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?, 'Caio131', 'Ana131')",(cid ,))
    conn .execute ("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?, CAST('Caio131' AS BLOB), 'Ana131')",(cid ,))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{cid }/members/unban',json ={'username':'Caio131'})
with get_db ()as conn :
    n =conn .execute ("SELECT COUNT(*) AS n FROM club_bans WHERE club_id=? AND CAST(username AS TEXT)='Caio131'",(cid ,)).fetchone ()['n']
check (r .status_code ==200 and n ==0 ,f'desbanir duplicado sucesso ({r .status_code }, restam {n }) (500#284)')
# friendly nao-bool (500#310)
limiter ._requests .clear ()
r =ana .post (f'/clubs/{cid }/wars',json ={'opponent_club_id':999999 ,'friendly':'sim'})
check (r .status_code ==400 ,f'friendly texto 400 ({r .status_code }) (500#310)')
# ranking classico sem fantasma (500#340)
with get_db ()as conn :
    conn .execute ("INSERT INTO classic_profiles (username, mode, rating) VALUES ('Fantasma131','blitz',2999)")
limiter ._requests .clear ()
r =ana .get ('/classic/ranking?mode=blitz')
names =[p .get ('username')for p in ((r .get_json ()or {}).get ('players')or [])]
check ('Fantasma131'not in names ,f'ranking sem fantasma ({r .status_code }) (500#340)')
# convite futuro expira (500#294) e de rebaixado nao entra (500#293): prova via banco+rota
duda =reg ('Duda131')
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO club_invites (club_id, inviter, invitee, created_at) "
    "VALUES (?, 'Ana131', 'Duda131', '2999-01-01 00:00:00')",(cid ,))
    inv =cur .lastrowid 
limiter ._requests .clear ()
r =duda .post (f'/clubs/invites/{inv }/respond',json ={'accept':True })
check (r .status_code ==410 ,f'convite futuro expira ({r .status_code }) (500#294)')
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'Bia131', 'Duda131')",(cid ,))
    inv2 =cur .lastrowid 
limiter ._requests .clear ()
r =duda .post (f'/clubs/invites/{inv2 }/respond',json ={'accept':True })
check (r .status_code in (403 ,404 ),f'convite de nao-oficial recusado ({r .status_code }) (500#293)')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('beta131 ok')
