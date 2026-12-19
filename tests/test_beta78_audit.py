"""Beta 78: auditoria profunda (guerras de clube, dados corrompidos, corridas).

Bugs reproduzidos antes da correção:
- clube entrava em duas guerras ativas (declare não via pendente como club_b
  e o aceite não reconferia ocupação);
- rating NULL / calib2_games texto / calib1_results podre / progress de
  missão texto derrubavam a liquidação com 500 e travavam o fim da partida;
- _grant_mission_items gravava inventário absoluto sem guarda (apagava item
  de promo concorrente no PostgreSQL);
- resgate do bot comparava o JSON bruto do histórico (linha legada nunca
  era resgatada);
- resign/claim_draw/draw_offer(bot) sem guarda last_move_time (liquidavam
  sobre posição velha se o resgate commitava no meio, no PostgreSQL);
- /analysis/position: conta alternativa analisava a posição de partida
  ranqueada ativa de outra conta (oráculo);
- tradutor PG: julianday qualificado/sem multiplicador e MIN/MAX escalar
  com parâmetro não traduziam;
- replay com glifos de transporte (⏮⏭ têm apresentação emoji), notificações
  sem trava em voo e erro apagando a lista, claim de timeout sem trava.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta79.db python3 tests/test_beta79_audit.py
"""
import json 
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import chess # noqa: E402
import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
import blueprints .game as game_mod # noqa: E402
import blueprints .user as user_mod # noqa: E402
import core .rating as rating_mod # noqa: E402
from core .db import get_db # noqa: E402
from core .db_postgres import translate_sql # noqa: E402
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
PASSWORD ='<redacted>'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def make_user (name ):
    limiter ._requests .clear ()
    client =app .test_client ()
    assert client .post ('/register',json ={'username':name ,'password':PASSWORD }).status_code ==200 ,name 
    return client 


def sql (sql_text ,params =()):
    with get_db ()as conn :
        return conn .execute (sql_text ,params ).fetchall ()


        # --- 1. Guerra de clube: um clube, uma guerra ------------------------------
ana =make_user ('ana78')
enzo =make_user ('enzo78')
duda =make_user ('duda78')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 9000")
limiter ._requests .clear ()
club_a =ana .post ('/clubs/create',json ={'name':'Clube Alfa 78','badge_id':2 }).get_json ()['club_id']
club_b =enzo .post ('/clubs/create',json ={'name':'Clube Beta 78','badge_id':3 }).get_json ()['club_id']
club_d =duda .post ('/clubs/create',json ={'name':'Clube Delta 78','badge_id':4 }).get_json ()['club_id']

limiter ._requests .clear ()
war1 =ana .post (f'/clubs/{club_a }/wars',json ={'opponent_club_id':club_b ,'duration_hours':24 })
check (war1 .status_code ==200 ,'A declara guerra contra B')
war1_id =war1 .get_json ()['war_id']
limiter ._requests .clear ()
war2 =duda .post (f'/clubs/{club_d }/wars',json ={'opponent_club_id':club_b ,'duration_hours':24 })
check (war2 .status_code ==409 ,'D não declara contra B com guerra pendente para B (409)')
if war2 .status_code ==200 :
    war2_id =war2 .get_json ()['war_id']
    limiter ._requests .clear ()
    enzo .post (f'/clubs/{club_b }/wars/{war1_id }/respond',json ={'accept':True })
    limiter ._requests .clear ()
    enzo .post (f'/clubs/{club_b }/wars/{war2_id }/respond',json ={'accept':True })
    active_b =sql ("SELECT COUNT(*) c FROM club_wars WHERE status='active' AND (club_a=? OR club_b=?)",(club_b ,club_b ))[0 ]['c']
    check (active_b ==1 ,f'B fica em uma única guerra ativa (veio {active_b })')
else :
    limiter ._requests .clear ()
    accepted =enzo .post (f'/clubs/{club_b }/wars/{war1_id }/respond',json ={'accept':True })
    check (accepted .status_code ==200 ,'B aceita a guerra de A')
    active_b =sql ("SELECT COUNT(*) c FROM club_wars WHERE status='active' AND (club_a=? OR club_b=?)",(club_b ,club_b ))[0 ]['c']
    check (active_b ==1 ,'B em uma única guerra ativa após aceite normal')

    # --- 2. Dados corrompidos não derrubam a liquidação ------------------------
try :
    result =rating_mod .compute_update ('abc','x','x','y',1.0 )
    check (isinstance (result ,dict )and 'new_rating'in result ,'compute_update saneia rating/base/calib2 corrompidos')
except Exception as exc :# noqa: BLE001
    check (False ,f'compute_update saneia rating/base/calib2 corrompidos ({type (exc ).__name__ })')

alice =make_user ('alice78')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = NULL, calib2_games = 'x', calib_base_rating = 'z' WHERE username = 'alice78'")
try :
    with get_db ()as conn :
        conn .execute ("BEGIN IMMEDIATE")
        rating_mod .settle_pvp_ratings (conn ,'game78null','alice78','enzo78','white')
    check (True ,'settle_pvp_ratings com rating NULL/texto não levanta')
except Exception as exc :# noqa: BLE001
    check (False ,f'settle_pvp_ratings com rating NULL/texto não levanta ({type (exc ).__name__ }: {exc })')

    # --- 3. _grant_mission_items preserva escrita concorrente -------------------
mission_with_item =next (iter (user_mod .MISSION_ITEM_BY_MISSION ))
item_id =user_mod .MISSION_ITEM_BY_MISSION [mission_with_item ]
promo_item ='promo78item'
with get_db ()as conn :
    conn .execute ("UPDATE users SET inventory = '[]' WHERE username = 'alice78'")
orig_parse =user_mod .parse_inventory 
injected ={'done':False ,'conn':None }


def parse_with_injection (raw ):
# Mesma conexão/transação: simula a escrita concorrente do promo que,
# no PostgreSQL, commitaria entre a leitura e a escrita do grant.
    if not injected ['done']and injected ['conn']is not None :
        injected ['done']=True 
        injected ['conn'].execute ("UPDATE users SET inventory = ? WHERE username = 'alice78'",
        (json .dumps ([promo_item ]),))
    return orig_parse (raw )


user_mod .parse_inventory =parse_with_injection 
try :
    with get_db ()as conn :
        conn .execute ("BEGIN IMMEDIATE")
        injected ['conn']=conn 
        user_mod ._grant_mission_items (conn ,'alice78',[mission_with_item ])
finally :
    user_mod .parse_inventory =orig_parse 
    injected ['conn']=None 
inv_final =json .loads (sql ("SELECT inventory FROM users WHERE username='alice78'")[0 ]['inventory']or '[]')
check (item_id in inv_final and promo_item in inv_final ,
f'inventário final preserva item concorrente e o da missão (veio {inv_final })')

# --- 4. Resgate do bot com histórico legado (JSON bruto diferente) ----------
player =make_user ('bruno78')
limiter ._requests .clear ()
made =player .post ('/game/create',json ={
'mode':'bot','bot_number':1 ,'bot_rating':500 ,
'time_control':'180,2','color':'white','rated':False })
assert made .status_code ==200 ,made .get_data (as_text =True )
gid =made .get_json ()['game_id']
limiter ._requests .clear ()
played =player .post (f'/game/{gid }/move',json ={'username':'bruno78','move':'e2e4'})
assert played .status_code ==200 ,played .get_data (as_text =True )
# Segundo lance do jogador (o bot responde no /move): assim o histórico
# truncado tem 3 meios-lances e não cai no aborto do primeiro lance.
limiter ._requests .clear ()
played2 =player .post (f'/game/{gid }/move',json ={'username':'bruno78','move':'g1f3'})
assert played2 .status_code ==200 ,played2 .get_data (as_text =True )
row =sql ("SELECT * FROM games WHERE id = ?",(gid ,))[0 ]
history =json .loads (row ['history'])
assert len (history )>=3 ,history 
# Volta a partida para logo após o 3º meio-lance (vez do bot), mas grava o
# histórico em formato de beta antiga: chaves reordenadas e espaços. O
# conteúdo normalizado é o mesmo; o texto bruto difere de json.dumps(...).
board =chess .Board ()
for item in history [:3 ]:
    board .push (chess .Move .from_uci (item ['uci']))
legacy_items =[]
for item in history [:3 ]:
    legacy_items .append ('{ "san" : %s, "turn" : %s, "uci" : %s, "white_time" : %s, "black_time" : %s }'%tuple (
    json .dumps (item [k ])for k in ('san','turn','uci','white_time','black_time')))
legacy ='[ '+', '.join (legacy_items )+' ]'
with get_db ()as conn :
    conn .execute ("UPDATE games SET fen = ?, history = ?, turn = 'b', last_move_time = ? WHERE id = ?",
    (board .fen (),legacy ,time .time ()-30 ,gid ))
limiter ._requests .clear ()
state =player .get (f'/game/{gid }/state?username=bruno78')
check (state .status_code ==200 ,'state do resgate legado responde 200')
state_json =state .get_json ()or {}
check (len (state_json .get ('history')or [])>=4 ,'bot resgata mesmo com JSON legado do histórico')

# --- 5. Oráculo por conta alternativa ---------------------------------------
bob =make_user ('bob78')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub = 'g78bob' WHERE username = 'bob78'")
limiter ._requests .clear ()
pvp =bob .post ('/game/create',json ={'mode':'pvp','rated':True ,'time_control':'180,2','color':'white'})
check (pvp .status_code in (200 ,201 ),'partida ranqueada criada para o teste do oráculo')
if pvp .status_code in (200 ,201 ):
    pvp_id =pvp .get_json ()['game_id']
    carol =make_user ('carol78')
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub = 'g78carol' WHERE username = 'carol78'")
    limiter ._requests .clear ()
    joined =carol .post (f'/game/{pvp_id }/join',json ={})
    check (joined .status_code ==200 ,'segundo jogador ativa a ranqueada')
    # Um lance jogado: a posição inicial é pública (não bloqueia, Beta 78);
    # depois de e4, analisar a mesma posição vindo de outra conta é oráculo.
    # Online sorteia a cor: quem é brancas joga o primeiro lance.
    pvp_row =sql ("SELECT white_user, black_user FROM games WHERE id = ?",(pvp_id ,))[0 ]
    white_client ,white_name =(bob ,'bob78')if pvp_row ['white_user']=='bob78'else (carol ,'carol78')
    limiter ._requests .clear ()
    first_move =white_client .post (f'/game/{pvp_id }/move',json ={'username':white_name ,'move':'e2e4'})
    check (first_move .status_code ==200 ,f'primeiro lance da ranqueada jogado ({first_move .status_code })')
    fen_now =sql ("SELECT fen FROM games WHERE id = ?",(pvp_id ,))[0 ]['fen']
    dave =make_user ('dave78')
    limiter ._requests .clear ()
    oracle =dave .post ('/analysis/position',json ={'fen':fen_now })
    check (oracle .status_code ==409 ,f'conta alternativa não analisa posição de partida ativa (veio {oracle .status_code })')
    limiter ._requests .clear ()
    free =dave .post ('/analysis/position',json ={'fen':'8/8/8/8/8/8/8/K6k w - - 0 1'})
    check (free .status_code ==200 ,'posição sem partida ativa continua analisável')

    # --- 6. Guardas last_move_time nos fins -------------------------------------
game_py =read ('blueprints','game.py')
for label ,snippet in (
('resign guardado por last_move_time',"claimed = conn.execute(\"\"\"\n            UPDATE games SET status = 'resigned'"),
('claim_draw guardado por last_move_time',"claimed_draw = conn.execute("),
('draw_offer bot guardado por last_move_time',"claimed_bot_draw = conn.execute(")):
    idx =game_py .find (snippet )
    window =game_py [idx :idx +500 ]if idx >=0 else ''
    check ('COALESCE(last_move_time'in window ,label )

    # --- 7. Tradutor PostgreSQL --------------------------------------------------
t1 =translate_sql ("SELECT * FROM t WHERE julianday(q.queued_at) * 86400 > ?").sql 
check ('julianday'not in t1 .lower ()and 'EXTRACT(EPOCH'in t1 .upper (),'julianday qualificado traduz')
t2 =translate_sql ("SELECT julianday(created_at) FROM t").sql 
check ('julianday'not in t2 .lower ()and 'EXTRACT(EPOCH'in t2 .upper (),'julianday sem multiplicador traduz')
t3 =translate_sql ("SELECT MIN(rating, ?) FROM users").sql 
check ('LEAST'in t3 .upper (),'MIN escalar com parâmetro traduz para LEAST')
t4 =translate_sql ("SELECT MAX(rating, ?) FROM users").sql 
check ('GREATEST'in t4 .upper (),'MAX escalar com parâmetro traduz para GREATEST')
t5 =translate_sql ("SELECT MAX(rating) FROM users").sql 
check ('MAX(rating)'in t5 ,'MAX agregado de 1 argumento fica intacto')

# --- 8. Frontend --------------------------------------------------------------
tpl =read ('templates','index.html','index.html')
check ('⏮'not in tpl and '⏭'not in tpl ,'replay sem glifos com apresentação emoji')
replay_line =next ((line for line in tpl .splitlines ()if 'replayGo(0)'in line ),'')
check ('<svg'in replay_line ,'botão início do replay usa SVG')
check ('notificationsInFlight'in tpl ,'notificações com trava em voo')
check ('timeoutClaimInFlight'in tpl ,'claim de timeout com trava em voo')

# --- 9. Versão ------------------------------------------------------------------
config_py =read ('core','config.py')
check (f"'{APP_VERSION}'"in config_py ,'APP_VERSION beta.204')

if errors :
    raise SystemExit (f'Beta 78 audit: {len (errors )} falha(s): {errors }')
print ('Beta 78 audit: tudo ok')
