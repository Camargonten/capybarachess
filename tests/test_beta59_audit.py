"""Beta 59: responder pedido de amizade sem trava apagava a amizade aceita.

Bug reproduzido na sequência exata de SQL (mesmo estilo da Beta 57): o
``/friends/respond`` lia o pedido ``pending`` e depois aceitava ou recusava
SEM transação e SEM guarda de status no UPDATE/DELETE. Duas respostas ao
mesmo tempo (duplo toque, duas abas) liam ``pending`` nas duas: a que
aceitava gravava ``accepted`` e a que recusava apagava a linha — as duas
respondiam sucesso e a amizade sumia.

Correção: BEGIN IMMEDIATE (serializa também no PostgreSQL, via advisory
lock) e UPDATE/DELETE só sobre ``status = 'pending'`` com ``rowcount``
conferido; a segunda resposta recebe 404 "já respondido".

De quebra, o mesmo princípio nos dois caminhos irmãos: o UPDATE final do
aceite de desafio direto ganha a guarda ``pending`` + rollback (como o
aceite de clube já fazia), e o estorno de moedas do presente (varredura de
expirados e os três ramos do responder) só sai quando o UPDATE reivindicou
o presente (``rowcount == 1``).

Conferido e OK nesta rodada (sem alteração): o cadastro já está protegido
contra a corrida de caixa — além do UNIQUE, existe o índice único funcional
``users_username_lower_unique`` sobre ``LOWER(username)`` e o IntegrityError
vira 409 (reproduzido na sequência de SQL: o segundo INSERT é rejeitado).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta59.db python3 tests/test_beta59_audit.py
"""
import os 
import sys 
import threading 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db ,get_db_connection # noqa: E402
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
PASSWORD ='Senha59!forte'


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


def friend_status (sender ,recipient ):
    with get_db ()as conn :
        row =conn .execute (
        "SELECT status FROM friend_requests WHERE sender = ? AND recipient = ?",
        (sender ,recipient )).fetchone ()
    return row ['status']if row else None 


    # --- A: sequência antiga reproduzida no SQL (aceitar + recusar apaga) -------
c1 =get_db_connection ()
c2 =get_db_connection ()
for conn ,name in ((c1 ,'Seq59a'),(c2 ,'Seq59b')):
    conn .execute (
    "INSERT INTO users (username, password, coins, rating) VALUES (?, 'x', 100, 400)",
    (name ,))
    conn .commit ()
c1 .execute (
"INSERT INTO friend_requests (sender, recipient, status) VALUES ('Seq59a', 'Seq59b', 'pending')")
c1 .commit ()
for conn in (c1 ,c2 ):
    row =conn .execute (
    "SELECT 1 FROM friend_requests WHERE sender = ? AND recipient = ? AND status = 'pending'",
    ('Seq59a','Seq59b')).fetchone ()
    assert row ,'setup: pedido pending deveria existir nas duas leituras'
c1 .execute (
"UPDATE friend_requests SET status = 'accepted' WHERE sender = ? AND recipient = ?",
('Seq59a','Seq59b'))
c1 .commit ()
c2 .execute (
"DELETE FROM friend_requests WHERE sender = ? AND recipient = ?",
('Seq59a','Seq59b'))
c2 .commit ()
check (friend_status ('Seq59a','Seq59b')is None ,
'A1: sequência antiga (sem guarda) — recusar depois de aceitar apaga a amizade')
c1 .close ()
c2 .close ()

# --- B: fluxo HTTP normal — aceitar uma vez, segunda resposta 404 -----------
alice =register (client (),'Alice59')
bob =register (client (),'Bob59')
limiter ._requests .clear ()
r =alice .post ('/friends/request',json ={'recipient':'Bob59'})
check (r .status_code ==200 ,f'B1: pedido de amizade enviado (status={r .status_code })')

limiter ._requests .clear ()
r =bob .post ('/friends/respond',json ={'sender':'Alice59','accept':True })
check (r .status_code ==200 and friend_status ('Alice59','Bob59')=='accepted',
f'B2: aceitar grava accepted (status={r .status_code }, estado={friend_status ("Alice59","Bob59")})')

limiter ._requests .clear ()
r =bob .post ('/friends/respond',json ={'sender':'Alice59','accept':False })
check (r .status_code ==404 and friend_status ('Alice59','Bob59')=='accepted',
f'B3: recusar depois de aceitar → 404 e amizade intacta (status={r .status_code })')

# --- C: recusar uma vez, segunda resposta 404 --------------------------------
carol =register (client (),'Carol59')
dave =register (client (),'Dave59')
limiter ._requests .clear ()
assert carol .post ('/friends/request',json ={'recipient':'Dave59'}).status_code ==200 
limiter ._requests .clear ()
r =dave .post ('/friends/respond',json ={'sender':'Carol59','accept':False })
# Beta 120: recusa mantem linha declined (cooldown de reenvio).
check (r .status_code ==200 and friend_status ('Carol59','Dave59')=='declined',
f'C1: recusar grava declined (status={r .status_code })')
limiter ._requests .clear ()
r =dave .post ('/friends/respond',json ={'sender':'Carol59','accept':True })
check (r .status_code ==404 and friend_status ('Carol59','Dave59')=='declined',
f'C2: aceitar depois de recusar → 404, sem ressuscitar (status={r .status_code })')

# --- D: aceitar e recusar ao mesmo tempo — só uma resposta vence -------------
eve =register (client (),'Eve59')
frank1 =register (client (),'Frank59')
frank2 =client ()
limiter ._requests .clear ()
r =frank2 .post ('/login',json ={'username':'Frank59','password':PASSWORD })
assert r .status_code ==200 ,('login Frank59 (2ª sessão)',r .status_code )
limiter ._requests .clear ()
assert eve .post ('/friends/request',json ={'recipient':'Frank59'}).status_code ==200 
limiter ._requests .clear ()

resultados ={}
barreira =threading .Barrier (2 )


def responder (cli ,accept ,chave ):
    barreira .wait ()
    resp =cli .post ('/friends/respond',json ={'sender':'Eve59','accept':accept })
    resultados [chave ]=resp .status_code 


t1 =threading .Thread (target =responder ,args =(frank1 ,True ,'aceitar'))
t2 =threading .Thread (target =responder ,args =(frank2 ,False ,'recusar'))
t1 .start ()
t2 .start ()
t1 .join ()
t2 .join ()
estado =friend_status ('Eve59','Frank59')
vencedores =[k for k ,v in resultados .items ()if v ==200 ]
check (len (vencedores )==1 and sorted (resultados .values ())==[200 ,404 ],
f'D1: corrida aceitar×recusar tem um só vencedor ({resultados })')
check (estado ==('accepted'if vencedores ==['aceitar']else 'declined'),
f'D2: estado final coerente com o vencedor (estado={estado })')

# --- E: guardas estruturais nos caminhos irmãos ------------------------------
social =read ('blueprints','social.py')
trecho_amizade =social [social .index ("def respond_friend_request"):]
trecho_amizade =trecho_amizade [:trecho_amizade .index ("@social_bp.route('/friends',")]
check ('_lock_social_pair'in trecho_amizade # Beta 298: trava do par, nao global
and trecho_amizade .count ("AND CAST(status AS TEXT) = 'pending'")==5 # Beta 133: + expira fantasma
and 'claimed.rowcount != 1'in trecho_amizade ,
'E1: /friends/respond com trava e guarda pending nos dois ramos')
check ("WHERE id = ? AND CAST(status AS TEXT) = 'pending'"in social # Beta 115
and 'claimed_challenge.rowcount != 1'in social ,
'E2: aceite de desafio direto com guarda pending + rollback')
check (social .count ('claimed_gift.rowcount == 1')==1 
and social .count ('claimed_expired.rowcount != 1')==1 # Beta 128: 404 sem reivindicar
and social .count ('claimed_declined.rowcount != 1')==1 # Beta 128: 404 sem reivindicar
and social .count ('claimed_owned.rowcount != 1')==1 ,# Beta 128: 404 sem reivindicar
'E3: estorno de presente só sai com a reivindicação confirmada (4 pontos)')

# --- F: cadastro simultâneo com caixa diferente já está protegido ----------
# Sequência do /register em duas conexões: os dois SELECTs LOWER passam,
# mas o índice único funcional users_username_lower_unique rejeita o
# segundo INSERT (o cadastro traduz o IntegrityError em 409).
from core .db import IntegrityError # noqa: E402

c1 =get_db_connection ()
c2 =get_db_connection ()
for conn ,nome in ((c1 ,'Reg59'),(c2 ,'reg59')):
    livre =conn .execute (
    "SELECT 1 FROM users WHERE LOWER(username) = LOWER(?)",(nome ,)).fetchone ()
    assert livre is None 
c1 .execute (
"INSERT INTO users (username, password, coins, rating, calibrated, is_admin, country_code, country_locked) "
"VALUES ('Reg59', 'x', 100, 400, 1, 0, '', 0)")
c1 .commit ()
try :
    c2 .execute (
    "INSERT INTO users (username, password, coins, rating, calibrated, is_admin, country_code, country_locked) "
    "VALUES ('reg59', 'x', 100, 400, 1, 0, '', 0)")
    c2 .commit ()
    rejeitou =False 
except IntegrityError :
    c2 .rollback ()
    rejeitou =True 
check (rejeitou and friend_status ('Reg59','ninguem')is None ,
'F1: índice LOWER rejeita o segundo cadastro simultâneo (caixa diferente)')
with get_db ()as conn :
    n =conn .execute (
    "SELECT COUNT(*) AS n FROM users WHERE LOWER(username) = 'reg59'").fetchone ()['n']
check (n ==1 ,f'F2: exatamente uma conta Reg59/reg59 no banco (veio {n })')
c1 .close ()
c2 .close ()

# --- versão -------------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 59 OK')
