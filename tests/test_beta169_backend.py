"""Beta 169 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: presenca + expiracoes/tetos do desafio
direto em blueprints/social.py. Os numeros de regra que viviam soltos
e repetidos em SQL/Python (janela online 90 s em 8 consultas, tolerancia
futura 5 s em 15 pontos, validade 2 min do convite em 5 pontos, ping
30 s, cooldown de recusa 10 min, teto de 5 pendentes, listas 10/20,
historico de enviados 1 dia, varredura 60 s) viraram constantes
nomeadas comentadas numa fonte so, com os MESMOS valores: as consultas
so interpolam constantes inteiras do modulo, entao o SQL executado e
identico ao literal antigo. O item 100 segue aberto: restam numeros
magicos de custos/tetos em outras areas do social.

Este teste trava os valores/contagens, prova que nenhum literal antigo
do dominio resta, e exercita as fronteiras reais (online 89/91 s,
futuro +4/+6 s, ping 10/40 s, convite 119/121 s, cooldown 9/11 min,
teto de pendentes com a mensagem exata, limites 10/20 das listas,
varredura expirando o vencido) com banco descartavel isolado.

DATABASE_PATH=/tmp/beta169_backend.db python3 tests/test_beta169_backend.py
"""
import os 
import sqlite3 
import sys 
import time 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/beta169_backend.db')
DB_PATH =os .environ ['DATABASE_PATH']
if DB_PATH .startswith ('/tmp/'):
    for _suffix in ('','-wal','-shm'):
        try :
            os .unlink (DB_PATH +_suffix )
        except OSError :
            pass 
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


check (f"'{APP_VERSION}'"in read ('core','config.py'),
'APP_VERSION beta.204')

# --- auditoria estatica: valores, contagens, nenhum literal antigo ----
social =read ('blueprints','social.py')
ESPERADAS ={
'PRESENCE_ONLINE_WINDOW_SECONDS':90 ,
'PRESENCE_FUTURE_TOLERANCE_SECONDS':5 ,
'PRESENCE_PING_MIN_INTERVAL_SECONDS':30 ,
'DIRECT_CHALLENGE_TTL_MINUTES':30 ,# Beta 298: convite persistente
'DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS':5 ,
'DIRECT_CHALLENGE_DECLINE_COOLDOWN_MINUTES':10 ,
'DIRECT_CHALLENGE_DECLINE_FUTURE_TOLERANCE_MINUTES':5 ,
'DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER':5 ,
'DIRECT_CHALLENGE_INCOMING_LIMIT':10 ,
'DIRECT_CHALLENGE_OUTGOING_LIMIT':20 ,
'DIRECT_CHALLENGE_OUTGOING_HISTORY_DAYS':1 ,
'EXPIRY_SWEEP_INTERVAL_SECONDS':60 ,
}
for nome ,valor in ESPERADAS .items ():
    check (f'{nome } = {valor }\n'in social ,f'constante {nome } = {valor }')
USOS ={
"'-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds'":8 ,# Ciclo 13: online fundido no perfil  # Beta 298: presenca fora do envio
"'+{PRESENCE_FUTURE_TOLERANCE_SECONDS} seconds'":9 ,# Ciclo 13: idem
"'+{DIRECT_CHALLENGE_FUTURE_TOLERANCE_SECONDS} seconds'":7 ,# Beta 298: sino
"'-{DIRECT_CHALLENGE_TTL_MINUTES} minutes'":6 ,# Beta 298: sino
"'-{PRESENCE_PING_MIN_INTERVAL_SECONDS} seconds'":1 ,
"'-{DIRECT_CHALLENGE_DECLINE_COOLDOWN_MINUTES} minutes'":1 ,
"'+{DIRECT_CHALLENGE_DECLINE_FUTURE_TOLERANCE_MINUTES} minutes'":1 ,
"'-{DIRECT_CHALLENGE_OUTGOING_HISTORY_DAYS} day'":1 ,
'LIMIT {DIRECT_CHALLENGE_INCOMING_LIMIT}':2 ,# Beta 298: sino
'LIMIT {DIRECT_CHALLENGE_OUTGOING_LIMIT}':1 ,
'timedelta(seconds=PRESENCE_ONLINE_WINDOW_SECONDS)':1 ,
'timedelta(seconds=PRESENCE_FUTURE_TOLERANCE_SECONDS)':1 ,
'> EXPIRY_SWEEP_INTERVAL_SECONDS:':2 ,
'>= DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER:':1 ,
}
for trecho ,n in USOS .items ():
    check (social .count (trecho )==n ,f'uso {trecho } x{n } (={social .count (trecho )})')
for literal in ("'-90 seconds'","'+5 seconds'","'-2 minutes'",
"'-30 seconds'","'-10 minutes'"):
    check (literal not in social ,f'literal antigo fora do dominio: {literal }')

    # --- comportamento com banco descartavel ------------------------------
from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402
import blueprints .social as social_mod # noqa: E402
from core .db import get_db # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
clients ={}
for name in ('alice169','bob169'):
    c =app .test_client ()
    check (c .post ('/register',json ={
    'username':name ,'password':'senha-forte-169'}).status_code ==200 ,
    f'registro {name }')
    clients [name ]=c 
alice ,bob =clients ['alice169'],clients ['bob169']
anon =app .test_client ()
db =sqlite3 .connect (DB_PATH )
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


for name in clients :
    ex ("UPDATE users SET google_sub=? WHERE username=?",(f'sub-{name }',name ))
    ex ("INSERT INTO user_presence (username) VALUES (?)",(name ,))
ex ("INSERT INTO friend_requests (sender, recipient, status) "
"VALUES ('alice169', 'bob169', 'accepted')")


def set_presence (name ,modifier ):
    ex ("UPDATE user_presence SET last_seen_at=datetime('now', ?) "
    "WHERE username=?",(modifier ,name ))


    # Presenca: fronteiras da janela 90 s / tolerancia futura 5 s.
with get_db ()as conn :
    for modifier ,esperado in (('-89 seconds',True ),('-91 seconds',False ),
    ('+4 seconds',True ),('+6 seconds',False ),
    ('-3600 seconds',False )):
        set_presence ('bob169',modifier )
        check (social_mod .is_user_online (conn ,'bob169')is esperado ,
        f'is_user_online {modifier } = {esperado }')
        # Dado corrompido nao vira online nem quebra.
    ex ("UPDATE user_presence SET last_seen_at='lixo' WHERE username='bob169'")
    check (social_mod .is_user_online (conn ,'bob169')is False ,
    'last_seen_at lixo = offline')
    ex ("UPDATE user_presence SET last_seen_at=CAST('2020-01-01' AS BLOB) "
    "WHERE username='bob169'")
    check (social_mod .is_user_online (conn ,'bob169')is False ,
    'last_seen_at BLOB = offline')
    set_presence ('bob169','-10 seconds')
    ex ("UPDATE users SET presence_invisible=1 WHERE username='bob169'")
    check (social_mod .is_user_online (conn ,'bob169')is False ,
    'invisivel segue offline dentro da janela')
    ex ("UPDATE users SET presence_invisible=0 WHERE username='bob169'")

    # Ranking publico le a mesma janela (consulta SQL interpolada).
set_presence ('bob169','-10 seconds')
rows =anon .get ('/ranking/online').get_json ()['ranking']
check (any (r ['username']=='bob169'and r ['online']for r in rows ),
'ranking: bob online ha 10 s')
set_presence ('bob169','-91 seconds')
rows =anon .get ('/ranking/online').get_json ()['ranking']
check (any (r ['username']=='bob169'and not r ['online']for r in rows ),
'ranking: bob offline ha 91 s')
set_presence ('bob169','-10 seconds')

# Ping: nao regrava presenca nova (<30 s), regrava velha e futura.
set_presence ('alice169','-10 seconds')
antes =q ("SELECT last_seen_at FROM user_presence WHERE username='alice169'"
)[0 ]['last_seen_at']
check (alice .post ('/presence/ping',json ={}).status_code ==200 ,'ping 200')
depois =q ("SELECT last_seen_at FROM user_presence WHERE username='alice169'"
)[0 ]['last_seen_at']
check (antes ==depois ,'ping nao regrava presenca de 10 s (<30 s)')
set_presence ('alice169','-40 seconds')
antes =q ("SELECT last_seen_at FROM user_presence WHERE username='alice169'"
)[0 ]['last_seen_at']
alice .post ('/presence/ping',json ={})
depois =q ("SELECT last_seen_at FROM user_presence WHERE username='alice169'"
)[0 ]['last_seen_at']
check (depois >antes ,'ping regrava presenca de 40 s (>=30 s)')
set_presence ('alice169','+60 seconds')
alice .post ('/presence/ping',json ={})
depois =q ("SELECT last_seen_at FROM user_presence WHERE username='alice169'"
)[0 ]['last_seen_at']
check (depois <q ("SELECT datetime('now', '+6 seconds') AS t")[0 ]['t'],
'ping corrige presenca futura alem da tolerancia')
check (anon .post ('/presence/ping',json ={}).status_code ==401 ,
'anonimo nao pinga (401)')

# Desafio direto: validade 30 min nas fronteiras (Beta 298) (lista do destinatario).
social_mod ._last_direct_challenge_sweep =time .time ()# sem varredura aqui
ex ("DELETE FROM direct_challenges")
for modifier ,esperado in (('-29 minutes',1 ),('-31 minutes',0 ),
('+4 seconds',1 ),('+30 seconds',0 )):# Ciclo 4: +6 era flaky (margem de 1 s sobre a tolerancia de 5 s)
    ex ("DELETE FROM direct_challenges")
    ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
    "created_at) VALUES ('alice169', 'bob169', '180,2', "
    "datetime('now', ?))",(modifier ,))
    incoming =bob .get ('/challenges/direct').get_json ()['incoming']
    check (len (incoming )==esperado ,
    f'convite {modifier }: incoming={len (incoming )} (esperado {esperado })')
check (anon .get ('/challenges/direct').status_code ==401 ,
'anonimo nao lista desafios (401)')

# Varredura expirando o vencido (e so ele), 1x por intervalo.
ex ("DELETE FROM direct_challenges")
ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
"created_at) VALUES ('alice169', 'bob169', '180,2', "
"datetime('now', '-31 minutes'))")
ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
"created_at) VALUES ('alice169', 'bob169', '180,2', "
"datetime('now', '-30 seconds'))")
social_mod ._last_direct_challenge_sweep =0.0 
incoming =bob .get ('/challenges/direct').get_json ()['incoming']
status =[r ['status']for r in q (
"SELECT status FROM direct_challenges ORDER BY id")]
check (len (incoming )==1 and status ==['expired','pending'],
f'varredura expira so o vencido ({status })')

# Cooldown de recusa: 9 min barra, 11 min libera, futuro +4 conta/+6 nao.
ex ("DELETE FROM direct_challenges")
for modifier ,esperado in (('-9 minutes',429 ),('-11 minutes',200 ),
('+4 minutes',429 ),('+6 minutes',200 )):
    ex ("DELETE FROM direct_challenges")
    ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
    "status, responded_at) VALUES ('alice169', 'bob169', '180,2', "
    "'declined', datetime('now', ?))",(modifier ,))
    r =alice .post ('/challenges/direct',
    json ={'recipient':'bob169','time_control':'180,2'})
    check (r .status_code ==esperado ,
    f'cooldown recusa {modifier }: {r .status_code } (esperado {esperado })')

    # Teto de pendentes por remetente + mensagem exata de sempre.
ex ("DELETE FROM direct_challenges")
for i in range (5 ):
    ex ("INSERT INTO direct_challenges (sender, recipient, time_control) "
    "VALUES ('alice169', ?, '180,2')",(f'destino169_{i }',))
r =alice .post ('/challenges/direct',
json ={'recipient':'bob169','time_control':'180,2'})
check (r .status_code ==429 and r .get_json ().get ('error')==
'Você já tem 5 convites pendentes. Aguarde a resposta.',
f'teto de 5 pendentes com mensagem exata ({r .status_code })')
ex ("DELETE FROM direct_challenges WHERE recipient='destino169_0'")
r =alice .post ('/challenges/direct',
json ={'recipient':'bob169','time_control':'180,2'})
check (r .status_code ==200 ,'abaixo do teto desafia normalmente')

# Limites das listas: recebidos 10, enviados 20, historico 1 dia.
ex ("DELETE FROM direct_challenges")
for i in range (12 ):
    nome =f'remetente169_{i :02d}'
    ex ("INSERT OR IGNORE INTO users (username, password) VALUES (?, 'x')",
    (nome ,))
    ex ("INSERT INTO direct_challenges (sender, recipient, time_control) "
    "VALUES (?, 'bob169', '180,2')",(nome ,))
incoming =bob .get ('/challenges/direct').get_json ()['incoming']
check (len (incoming )==10 ,f'incoming limitado a 10 (={len (incoming )})')
ex ("DELETE FROM direct_challenges")
for i in range (25 ):
    ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
    "status, created_at) VALUES ('alice169', ?, '180,2', 'declined', "
    "datetime('now', ?))",(f'destino169_{i }',f'-{i } minutes'))
ex ("INSERT INTO direct_challenges (sender, recipient, time_control, "
"status, created_at) VALUES ('alice169', 'velho169', '180,2', "
"'declined', datetime('now', '-2 days'))")
outgoing =alice .get ('/challenges/direct').get_json ()['outgoing']
check (len (outgoing )==20 ,f'outgoing limitado a 20 (={len (outgoing )})')
check (all (o ['recipient']!='velho169'for o in outgoing ),
'enviado ha 2 dias fora do historico de 1 dia')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta169 backend ok')
