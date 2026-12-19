"""Beta 104 (revisão contínua 15 min): auditoria profunda.

Correções provadas aqui (todas reproduzidas antes da correção):
1. MELHORIAS_300 #12: fila ranqueada com 25 partidas legadas ativas só
   encerrava 20 (LIMIT sem ORDER BY) e enfileirava com 5 vivas. Agora
   processa em lotes das mais antigas até zerar (teto de 10 lotes).
2. MELHORIAS_300 #14: join em partida contra bot devolvia spectator a
   convidado/terceiro, mas o /state exige amizade e recusava a tela.
   Join de bot só para os jogadores/criador (403 aos demais).
3. MELHORIAS_300 #16: revanche descartava classic_mode (Bermuda virava
   amistosa). Agora preserva o modo (rated segue 0, casual online).
4. MELHORIAS_300 #22: restore aceitava relógio bool (True=1.0) e zero com
   partida cronometrada, e o piso de 5 s ressuscitava bandeira caída.
   Bool/não-finito/<=0 (com relógio) é 400; sem piso inflado.
5. MELHORIAS_300 #23: convidado criava partida de bot mas não abortava a
   própria (guarda global de sessão + rota exigiam conta); cancelar
   desafio waiting consumia a cota diária de abortos. Agora o convidado
   do cookie aborta a própria e waiting não consome cota.
6. MELHORIAS_300 #28: calib_base_rating gigante (10^15) travava a
   calibração 2 — o jogador nunca perdia pontos. Base fora de
   (0, 10000] volta ao rating atual.
7. MELHORIAS_300 #27 (estrutural): games_played soma com COALESCE nos
   dois UPDATEs Bermuda e o teto da migração clássica alinha com
   CALIB2_GAMES (10, não 5). No schema atual games_played é NOT NULL —
   o NULL só existiria em banco legado/PostgreSQL antigo.
8. MELHORIAS_300 #17: a dica aceitava 'rating' do cliente (motor até
   3000 numa partida de bot 500) e entregava o lance mesmo se a posição
   mudasse durante o cálculo. Força vem do bot_rating gravado e a
   marcação exige o mesmo FEN do início (mudou = 400).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,time 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
import blueprints .game as game_mod 
from core .rating import compute_update 

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*p ):
    return open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*p ),encoding ='utf-8').read ()
def reg (name ,google =False ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    if google :
        with get_db ()as conn :
            conn .execute ("UPDATE users SET google_sub = ? WHERE username = ?",(f'g-{name }',name ))
    limiter ._requests .clear ();return c 
def abort_all (name ):
    with get_db ()as conn :
        conn .execute ("UPDATE games SET status = 'aborted' WHERE white_user = ? OR black_user = ?",(name ,name ))

alice =reg ('alice104',google =True );bob =reg ('bob104',google =True );carol =reg ('carol104')

# --- 1) #12: fila com 25 legadas encerra todas ------------------------------
with get_db ()as conn :
    for i in range (25 ):
        conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number,rated,created_at,updated_at) VALUES (?,?,?,?,?,'bot',180,2,180,180,?,?,'[]','w','active',1,500,'','',0,0,?,'2026-01-01 00:00:00')",
        (f'leg104-{i }','alice104','Bot: X','alice104','white',time .time (),START ,'2026-01-01 00:00:00'))
limiter ._requests .clear ()
r =alice .post ('/matchmaking/ranked/join',json ={'time_control':'180,2'})
with get_db ()as conn :
    remaining =conn .execute ("SELECT COUNT(*) n FROM games WHERE status IN ('active','waiting') AND (white_user='alice104' OR black_user='alice104')").fetchone ()[0 ]
check (r .status_code ==200 and remaining ==0 ,
f'#12 fila encerra as 25 legadas (join {r .status_code }, restam {remaining })')
abort_all ('alice104')

# --- 2) #14: join de bot só para jogadores ----------------------------------
limiter ._requests .clear ()
r =alice .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'bot_rating':501 ,'rated':False })# Beta 294: treino personalizado (oficial vale Bermuda, sem dica)
bot_gid =r .get_json ()['game_id']
guest =app .test_client ()
r_guest =guest .post (f'/game/{bot_gid }/join',json ={})
r_carol =carol .post (f'/game/{bot_gid }/join',json ={})
r_owner =alice .post (f'/game/{bot_gid }/join',json ={})
# Beta 159 (500#142): terceiro logado entra como espectador livre;
# convidado anonimo segue no 404 anti-oraculo (500#145).
check (r_guest .status_code ==404 and r_carol .status_code ==200 
and (r_carol .get_json ()or {}).get ('player_color')=='spectator',
f'#14 anonimo 404 e terceiro espectador em bot ({r_guest .status_code }/{r_carol .status_code })')
check (r_owner .status_code ==200 and (r_owner .get_json ()or {}).get ('player_color')=='white',
f'#14 dono segue entrando na própria partida de bot ({r_owner .status_code })')
abort_all ('alice104')

# --- 3) #16: revanche preserva classic_mode ---------------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id,white_user,black_user,creator_user,creator_color,game_type,time_initial,time_increment,white_time,black_time,last_move_time,fen,history,turn,status,winner,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number,rated) VALUES ('orig104','alice104','bob104','alice104','white','pvp',180,2,180,180,?,?,'[]','w','resigned','white',0,500,'','blitz',0,0)",
    (time .time (),START ))
    conn .execute ("INSERT INTO rematch_requests (game_id,requester,opponent) VALUES ('orig104','alice104','bob104')")
    rid =conn .execute ("SELECT id FROM rematch_requests WHERE game_id='orig104'").fetchone ()[0 ]
limiter ._requests .clear ()
r =bob .post ('/game/rematch/respond',json ={'request_id':rid ,'accept':True })
new_mode =None 
if r .status_code ==200 :
    with get_db ()as conn :
        new_mode =conn .execute ("SELECT classic_mode FROM games WHERE id=?",(r .get_json ()['game_id'],)).fetchone ()[0 ]
check (r .status_code ==200 and new_mode =='blitz',
f'#16 revanche Bermuda preserva classic_mode (veio {new_mode !r })')
abort_all ('alice104');abort_all ('bob104')

# --- 4) #22: restore com relógio bool/zero ----------------------------------
dave =reg ('dave104')
for label ,wt ,expect in (('bool',True ,(400 ,)),('zero',0 ,(400 ,)),('ok',150.5 ,(200 ,503 ))):
    limiter ._requests .clear ()
    r =dave .post ('/game/restore',json ={'history':['e2e4'],'bot_number':1 ,'color':'white',
    'time_control':'180,2','white_time':wt ,'black_time':180 })
    # Beta 290: restore de bot oficial (selo) sem Stockfish responde
    # 503 em vez de lance aleatorio disfarcado; com motor, 200.
    check (r .status_code in expect ,f'#22 restore relógio {label } -> {expect } (veio {r .status_code })')
    abort_all ('dave104')

    # --- 5) #23: convidado aborta a própria; waiting não consome cota -----------
limiter ._requests .clear ()
g2 =app .test_client ()
r =g2 .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'bot_rating':501 ,'rated':False })# Beta 294: treino personalizado (oficial vale Bermuda, sem dica)
guest_gid =(r .get_json ()or {}).get ('game_id')
r_abort =g2 .post (f'/game/{guest_gid }/abort',json ={})if guest_gid else None 
check (r_abort is not None and r_abort .status_code ==200 ,
f'#23 convidado aborta a própria partida de bot ({None if r_abort is None else r_abort .status_code })')
limiter ._requests .clear ()
r =alice .post ('/game/create',json ={'mode':'pvp','color':'random','time_control':'180,2',
'bot_number':1 ,'bot_rating':501 ,'rated':False })# Beta 294: treino personalizado (oficial vale Bermuda, sem dica)
wait_gid =(r .get_json ()or {}).get ('game_id')
with get_db ()as conn :
    aborts_before =conn .execute ("SELECT COUNT(*) n FROM game_aborts WHERE username='alice104'").fetchone ()[0 ]
r_abort2 =alice .post (f'/game/{wait_gid }/abort',json ={})if wait_gid else None 
with get_db ()as conn :
    aborts_after =conn .execute ("SELECT COUNT(*) n FROM game_aborts WHERE username='alice104'").fetchone ()[0 ]
check (r_abort2 is not None and r_abort2 .status_code ==200 and aborts_after ==aborts_before 
and (r_abort2 .get_json ()or {}).get ('remaining')==7 -aborts_before ,
f'#23 cancelar waiting não consome cota (aborts {aborts_before }->{aborts_after }, remaining {(r_abort2 .get_json ()or {}).get ("remaining")if r_abort2 else None })')

# --- 6) #28: calib_base gigante não trava a derrota -------------------------
res =compute_update (400 ,10 **15 ,0 ,400 ,0.0 )
check (res ['delta']<0 and res ['base_rating']==400 ,
f'#28 base gigante volta ao rating (delta {res ["delta"]}, base {res ["base_rating"]})')
res_ok =compute_update (400 ,400 ,0 ,400 ,1.0 )
check (res_ok ['delta']>0 ,f'#28 base normal segue intacta (vitória delta {res_ok ["delta"]})')

# --- 7) #27 estrutural -------------------------------------------------------
rating_src =read ('core','rating.py')
check (rating_src .count ('COALESCE(games_played, 0) + 1')==3 ,
'#27 games_played soma com COALESCE nos UPDATEs Bermuda/online')
db_src =read ('core','db.py')
check ('MIN(games_played, 10)'in db_src and 'MIN(games_played, 5)'not in db_src ,
'#27 teto da migração clássica = CALIB2_GAMES (10)')

# --- 8) #17: dica usa rating do banco e FEN reconferido ----------------------
abort_all ('alice104')
limiter ._requests .clear ()
r =alice .post ('/game/create',json ={'mode':'bot','color':'white','time_control':'180,2',
'bot_number':1 ,'bot_rating':501 ,'rated':False })# Beta 294: treino personalizado (oficial vale Bermuda, sem dica)
hint_gid =r .get_json ()['game_id']
seen ={}
original =game_mod .get_bot_move_fide 
def fake (board ,rating ,remaining_time =None ,**kw ):
    seen ['rating']=rating 
    return ('e2e4',5 )
game_mod .get_bot_move_fide =fake 
try :
    limiter ._requests .clear ()
    r =alice .post ('/bot_move',json ={'game_id':hint_gid ,'rating':3000 })
    check (r .status_code ==200 and seen .get ('rating')==501 ,
    f'#17 dica usa bot_rating do banco, não o do cliente (motor {seen .get ("rating")})')
    def fake2 (board ,rating ,remaining_time =None ,**kw ):
        with get_db ()as conn :
            conn .execute ("UPDATE games SET fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1' WHERE id=?",(hint_gid ,))
        return ('e2e4',5 )
    game_mod .get_bot_move_fide =fake2 
    # Beta 135 (500#104): a 1a dica ficou no cache curto e a repetida na
    # mesma posicao nao chama o motor (logo nao ha janela p/ o FEN mudar
    # durante o calculo; a guarda final e o UPDATE por status/FEN).
    # Limpa o cache p/ este check seguir provando a guarda do calculo.
    game_mod ._hint_cache .clear ()
    with get_db ()as conn :
        conn .execute ("UPDATE games SET fen=?, turn='w', status='active', assisted=0 WHERE id=?",(START ,hint_gid ))
    limiter ._requests .clear ()
    r =alice .post ('/bot_move',json ={'game_id':hint_gid ,'rating':500 })
    check (r .status_code ==400 ,
    f'#17 dica com FEN mudado durante o cálculo é recusada (veio {r .status_code })')
finally :
    game_mod .get_bot_move_fide =original 

    # --- 9) versão beta108 --------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta108')
html =read ('templates','index.html','index.html')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :print (' -',e )
    sys .exit (1 )
print ('tudo ok')
