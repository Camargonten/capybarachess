"""Beta 159 (backend): decisoes de Gabriel em 2026-12-11 23:06.

1) Desafio direto EXIGE amizade (500#244): nao-amigo online recebe
   erro claro 403 sem convite criado; amigo passa; bloqueio,
   opt-out e invisivel seguem com o 404 indistinto de offline
   (conferidos antes da amizade, sem oraculo); aceite sem amizade
   (convite legado/amizade desfeita) nao vira partida, recusar
   segue livre.
2) Espectador livre (500#142/#145): qualquer pessoa logada descobre
   (lista ao vivo), entra (join), assiste (state ativa e encerrada
   no poll final) e reve (replay) qualquer partida, sem amizade;
   analise de terceiro segue so leitura de cache (500#150).
   Guardas que ficam: anonimo nao assiste, 'waiting' nao e vitrine,
   encerrada pelo join segue 404 p/ terceiro, invisivel fora da
   descoberta, bloqueio esconde da descoberta.

DATABASE_PATH=/tmp/b159back.db python3 tests/test_beta159_backend.py
"""
import os 
import sqlite3 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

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


check (f"'{APP_VERSION}'"in read ('core','config.py'),
'APP_VERSION beta.204 (integrador sobe)')

from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
clients ={}
for name in ('alice159','bob159','carol159','dave159'):
    c =app .test_client ()
    check (c .post ('/register',json ={
    'username':name ,'password':'senha-forte-159'}).status_code ==200 ,
    f'registro {name }')
    clients [name ]=c 
alice ,bob ,carol ,dave =(clients [n ]for n in 
('alice159','bob159','carol159','dave159'))
anon =app .test_client ()
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


for name in clients :
    ex ("UPDATE users SET google_sub=? WHERE username=?",(f'sub-{name }',name ))
    ex ("INSERT INTO user_presence (username) VALUES (?)",(name ,))

FEN ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
ERRO_AMIZADE =('Desafio direto é só entre amigos. '
'Adicione este jogador como amigo para desafiar.')

# --- 500#244: desafio direto exige amizade ---------------------------
r =bob .post ('/challenges/direct',json ={'recipient':'alice159'})
check (r .status_code ==403 and r .get_json ().get ('error')==ERRO_AMIZADE ,
f'nao-amigo online recebe erro claro 403 ({r .status_code }) (500#244)')
check (not q ("SELECT 1 FROM direct_challenges WHERE sender='bob159'"),
'nao-amigo nao cria convite')
# Pedido pendente nao conta como amizade.
ex ("INSERT INTO friend_requests (sender, recipient, status) "
"VALUES ('bob159', 'alice159', 'pending')")
r =bob .post ('/challenges/direct',json ={'recipient':'alice159'})
check (r .status_code ==403 ,'amizade pendente nao basta (500#244)')
ex ("UPDATE friend_requests SET status='accepted' "
"WHERE sender='bob159' AND recipient='alice159'")
r =bob .post ('/challenges/direct',json ={'recipient':'alice159'})
check (r .status_code ==200 and r .get_json ().get ('challenge_id'),
'amigo confirmado desafia (500#244)')
bob .post ('/challenges/direct/cancel',
json ={'challenge_id':r .get_json ()['challenge_id']})

# Opt-out/invisivel/bloqueio seguem 404 indistinto, mesmo sem amizade
# (conferidos antes: nao viram oraculo nem vazam a preferencia).
ex ("UPDATE users SET direct_challenges_opt_out=1 WHERE username='carol159'")
r_opt =bob .post ('/challenges/direct',json ={'recipient':'carol159'})
r_off =bob .post ('/challenges/direct',json ={'recipient':'ninguem159'})
check (r_opt .status_code ==404 and r_opt .get_json ()==r_off .get_json (),
'opt-out de nao-amigo segue 404 de offline (500#244)')
ex ("UPDATE users SET direct_challenges_opt_out=0, presence_invisible=1 "
"WHERE username='carol159'")
r_inv =bob .post ('/challenges/direct',json ={'recipient':'carol159'})
# Beta 298: invisivel nao barra mais o envio (convite persistente
# p/ amigo); nao-amigo invisivel recebe o mesmo 403 de amizade de
# qualquer nao-amigo, sem revelar a invisibilidade.
check (r_inv .status_code ==403 and 'amigos'in r_inv .get_json ().get ('error',''),
'invisivel nao-amigo: 403 de amizade, sem oraculo (Beta 298)')
ex ("UPDATE users SET presence_invisible=0 WHERE username='carol159'")
ex ("INSERT INTO user_blocks (blocker, blocked) VALUES ('carol159', 'bob159')")
r_blk =bob .post ('/challenges/direct',json ={'recipient':'carol159'})
check (r_blk .status_code ==404 and r_blk .get_json ()==r_off .get_json (),
'bloqueio de nao-amigo segue 404 de offline (500#244)')
ex ("DELETE FROM user_blocks WHERE blocker='carol159'")

# Aceite sem amizade nao vira partida; recusar segue livre.
ex ("INSERT INTO direct_challenges (sender, recipient, time_control) "
"VALUES ('carol159', 'dave159', '180,2')")
legacy_id =q ("SELECT id FROM direct_challenges "
"WHERE sender='carol159' AND recipient='dave159'")[0 ]['id']
r =dave .post ('/challenges/direct/respond',
json ={'challenge_id':legacy_id ,'accept':True })
check (r .status_code ==403 and r .get_json ().get ('error')==ERRO_AMIZADE ,
'aceite de convite legado sem amizade recusado (500#244)')
check (not q ("SELECT 1 FROM games WHERE white_user IN ('carol159','dave159') "
"AND black_user IN ('carol159','dave159')"),
'aceite sem amizade nao cria partida')
r =dave .post ('/challenges/direct/respond',
json ={'challenge_id':legacy_id ,'accept':False })
check (r .status_code ==200 and r .get_json ().get ('status')=='declined',
'recusar convite sem amizade segue livre')

# --- 500#142/#145: espectador livre ----------------------------------
ex ("INSERT INTO games (id, white_user, black_user, creator_user, status, "
"game_type, fen, history, turn, created_at, updated_at) VALUES "
"('live159', 'alice159', 'bob159', 'alice159', 'active', 'pvp', ?, "
"'[]', 'w', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",(FEN ,))
ex ("INSERT INTO games (id, white_user, black_user, creator_user, status, "
"game_type, fen, history, turn, created_at, updated_at) VALUES "
"('bot159', 'alice159', 'Bot:3', 'alice159', 'active', 'bot', ?, "
"'[]', 'w', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",(FEN ,))
ex ("INSERT INTO games (id, white_user, black_user, creator_user, status, "
"game_type, fen, history, turn, created_at, updated_at) VALUES "
"('wait159', 'alice159', NULL, 'alice159', 'waiting', 'pvp', ?, "
"'[]', 'w', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",(FEN ,))

# carol nao e amiga de ninguem: descobre, entra e assiste.
games =carol .get ('/friends/active_games').get_json ()['games']
ids =[g ['game_id']for g in games ]
check ('live159'in ids and 'bot159'in ids and 'wait159'not in ids ,
f'descoberta livre sem amizade, waiting fora ({ids }) (500#142)')
r =carol .get ('/game/live159/state')
check (r .status_code ==200 
and r .get_json ().get ('player_color')=='spectator',
'state de ativa sem amizade e espectador (500#142)')
r =carol .get ('/game/bot159/state')
check (r .status_code ==200 
and r .get_json ().get ('player_color')=='spectator',
'state de bot ativa sem amizade e espectador (500#142)')
r =carol .post ('/game/live159/join',json ={})
check (r .status_code ==200 and r .get_json ().get ('player_color')=='spectator',
'join de PvP ativa sem amizade e espectador (500#145)')
r =carol .post ('/game/bot159/join',json ={})
check (r .status_code ==200 and r .get_json ().get ('player_color')=='spectator',
'join de bot ativa sem amizade e espectador (500#145)')
# Sem Google vinculado tambem assiste (so jogar exige Google).
ex ("UPDATE users SET google_sub=NULL WHERE username='carol159'")
r =carol .post ('/game/live159/join',json ={})
check (r .status_code ==200 and r .get_json ().get ('player_color')=='spectator',
'espectador sem Google assiste; Google e p/ jogar')
ex ("UPDATE users SET google_sub='sub-carol159' WHERE username='carol159'")

# Guardas: anonimo nao assiste; waiting nao e vitrine.
check (anon .get ('/game/live159/state').status_code ==404 ,
'anonimo nao assiste pelo state (404 indistinto, 500#145)')
check (anon .post ('/game/live159/join',json ={}).status_code ==404 ,
'anonimo nao assiste pelo join (404 indistinto, 500#145)')
check (carol .get ('/game/wait159/state').status_code ==404 ,
'waiting segue so do criador no state (404 p/ terceiro)')

# Invisivel fora da descoberta (mas partida segue assistivel por link:
# espectador livre; invisivel esconde presenca, nao a partida).
ex ("UPDATE users SET presence_invisible=1 WHERE username='alice159'")
ids =[g ['game_id']for g in 
carol .get ('/friends/active_games').get_json ()['games']]
check ('live159'not in ids and 'bot159'not in ids ,
'invisivel fora da descoberta livre (500#263)')
ex ("UPDATE users SET presence_invisible=0 WHERE username='alice159'")

# Bloqueio esconde da descoberta nos dois sentidos.
ex ("INSERT INTO user_blocks (blocker, blocked) VALUES ('carol159', 'alice159')")
ids =[g ['game_id']for g in 
carol .get ('/friends/active_games').get_json ()['games']]
check ('live159'not in ids ,'quem bloqueou nao ve a partida na descoberta')
ex ("DELETE FROM user_blocks WHERE blocker='carol159'")
ex ("INSERT INTO user_blocks (blocker, blocked) VALUES ('alice159', 'carol159')")
ids =[g ['game_id']for g in 
carol .get ('/friends/active_games').get_json ()['games']]
check ('live159'not in ids ,'quem foi bloqueado nao ve a partida na descoberta')
ex ("DELETE FROM user_blocks WHERE blocker='alice159'")

# Encerrada: state (poll final) e replay livres p/ logado; join 404.
ex ("UPDATE games SET status='resigned', winner='white', "
"history=? WHERE id='live159'",
('[{"uci": "e2e4"}, {"uci": "e7e5"}]',))
r =carol .get ('/game/live159/state')
check (r .status_code ==200 and r .get_json ().get ('status')=='resigned',
'poll final do espectador nao quebra ao encerrar (500#142)')
r =carol .get ('/game/live159/replay')
check (r .status_code ==200 and len (r .get_json ().get ('moves')or [])==2 ,
'replay livre p/ logado sem amizade (500#142)')
check (carol .post ('/game/live159/join',json ={}).status_code ==404 ,
'join de encerrada segue 404 p/ terceiro (500#145)')
# Analise de terceiro sem cache: nao dispara calculo (500#150).
r =carol .post ('/game/live159/analysis',json ={})
check (r .status_code ==409 ,
f'analise de terceiro sem cache nao calcula ({r .status_code }) (500#150)')

print (f'\n{len (errors )} falhas'if errors else '\nTODOS OK')
sys .exit (1 if errors else 0 )
