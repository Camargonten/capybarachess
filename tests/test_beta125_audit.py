"""Beta 125 (revisao continua 15 min): auditoria profunda.

- Auto-abort de 20s nao preempta bandeira em ritmo personalizado <20s.
- Adiar mate forçado conta o lance jogado (mate_after +1).
- Livro corrompido tem cache negativo (nao relê a cada posicao).
- Clubes: gemea TEXT+BLOB nao paga meta semanal, nao dobra guerra
  (MVP/contribuicao/temporada), RSVP nem torneio; detalhe sem 500;
  check-in com membro gemeo paga XP.
- Frontend: sync Estudos em lotes, juiz com timeout/NaN/mate 0,
  uiDialog prende Tab, gesto por pointerId, guia respeita vibracao,
  selos/resumo traduzidos (300#246/#264/#272/#278/#290).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta125.db python3 tests/test_beta125_audit.py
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
beta_js =read ('static','capybara-beta.js')
studies_js =read ('static','capybara-studies.js')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta125')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# Frontend estrutural
check ("event.key !== 'Tab'"in tpl and 'focusable'in tpl ,'uiDialog prende Tab (300#264)')
check ('event.pointerId !== dragState.pointerId'in tpl 
and '_gesture.pointerId'in tpl ,'gesto por pointerId (300#246)')
check ('window.CapybaraBeta.vibrate(mood'in beta_js 
and 'navigator.vibrate(mood'not in beta_js ,'guia respeita vibracao (300#278)')
check ("L('Partida no Capybara Chess Beta')"in beta_js ,'resumo fallback traduzido (300#272)')
check ("translateFeaturePhrase('Selo Oficial {seal}'"in tpl 
and 'loadI18nLanguage'in tpl ,'tooltip dos selos traduzido')
check ('batches.push'in studies_js and 'slice(i, i + 100)'in studies_js ,
'sync Estudos em lotes de 100')
check ('AbortController'in studies_js and 'result.mate === 0'in studies_js 
and 'isFinite(bestForPlayer)'in studies_js ,'juiz timeout/mate0/NaN (300#290)')

# Mate adiado: mate_before=2, posicao seguinte mate em 2 restantes
# (total 3) => delay 1, piso de perda 1.6.
import chess 
from core .analysis import _build_contexts ,effective_loss 
boards =[chess .Board (),chess .Board ()]
boards [1 ].push_uci ('e2e4')
moves =[chess .Move .from_uci ('e2e4')]
evals =[
{'candidates':[{'uci':'e2e4','win_white':99.0 ,'mate':2 },
{'uci':'d2d4','win_white':90.0 ,'mate':None }],
'win_white':99.0 ,'mate':2 },
{'candidates':[],'win_white':99.0 ,'mate':2 },
]
feats =[{'legal_count':20 ,'tactical_count':0 ,'in_check':False ,'phase':'opening'}]
ctxs =_build_contexts (boards ,moves ,['e2e4'],evals ,feats ,[None ])
check (ctxs [0 ].mate_before ==2 and ctxs [0 ].mate_after ==3 ,
f'mate_after conta o lance jogado ({ctxs [0 ].mate_before }->{ctxs [0 ].mate_after })')
check (effective_loss (ctxs [0 ])>=1.6 ,'adiar mate em 2 p/ 3 tem piso de perda')
# Mate sofrido nao soma: antes -5, depois -5 (resistencia igual).
evals [0 ]['candidates'][0 ]['mate']=-5 
evals [0 ]['mate']=-5 
evals [1 ]['mate']=-5 
ctxs =_build_contexts (boards ,moves ,['e2e4'],evals ,feats ,[None ])
check (ctxs [0 ].mate_after ==-5 ,f'mate sofrido sem +1 ({ctxs [0 ].mate_after })')

# Livro corrompido: cache negativo.
import core .opening_book as book 
from pathlib import Path 
orig_path ,orig_pos ,orig_named =book ._DATA_PATH ,book ._positions ,book ._named 
try :
    bad =Path ('/tmp/beta125_book.tsv.gz')
    bad .write_bytes (b'nao e gzip'*100 )
    book ._DATA_PATH ,book ._positions ,book ._named ,book ._failed_at =bad ,None ,None ,0.0 
    check (book .book_info (chess .Board ())is None and book ._failed_at >0 ,
    'livro corrompido registra falha (cache negativo)')
    stamp =book ._failed_at 
    book .book_info (chess .Board ())
    check (book ._failed_at ==stamp ,'segunda chamada nao relê o arquivo')
finally :
    book ._DATA_PATH ,book ._positions ,book ._named ,book ._failed_at =orig_path ,orig_pos ,orig_named ,0.0 

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

ana =client ('b125_ana');bia =client ('b125_bia')

# 1. Ritmo 10+0 idle 21s: bandeira, nao aborto. Controle 60+0: aborto.
with get_db ()as c :
    for gid ,initial in (('b125fast',10 ),('b125slow',60 )):
        c .execute (
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,fen,history,turn,time_initial,time_increment,white_time,"
        "black_time,last_move_time,rated) VALUES (?, 'b125_ana','b125_bia',"
        "'b125_ana','pvp','active',?,'[]','w',?,0,?,?,?,1)",
        (gid ,START ,initial ,float (initial ),float (initial ),time .time ()-21 ))
limiter ._requests .clear ()
j =ana .get ('/game/b125fast/state').get_json ()
check (j ['status']=='timeout'and j ['winner']=='black',
f"10+0 idle 21s liquida bandeira ({j ['status']}/{j ['winner']})")
limiter ._requests .clear ()
j =ana .get ('/game/b125slow/state').get_json ()
check (j ['status']=='aborted',f"60+0 idle 21s aborta ({j ['status']})")

# 2. Clubes gemeos.
with get_db ()as c :
    club_a =c .execute ("INSERT INTO clubs (name,leader,privacy,weekly_goal,xp) "
    "VALUES ('Clube A125','b125_ana','public',5,0)").lastrowid 
    club_b =c .execute ("INSERT INTO clubs (name,leader,privacy) "
    "VALUES ('Clube B125','b125_bia','public')").lastrowid 
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b125_ana','leader')",(club_a ,))
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,CAST('b125_ana' AS BLOB),'leader')",(club_a ,))
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b125_bia','leader')",(club_b ,))
    # 1 partida PvP da semana entre membros, em 2 linhas gemeas:
    # participacoes reais = 2 (ana+bia? bia nao e do clube A) -> so ana = 1.
    for id_expr in ("'b125week'","CAST('b125week' AS BLOB)"):
        c .execute (
        "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
        "status,winner,fen,history,turn,updated_at) VALUES "
        f"({id_expr },'b125_ana','b125_bia','b125_ana','pvp','checkmate','white',"
        "?, '[\"e2e4\",\"e7e5\",\"g1f3\",\"b8c6\",\"f1b5\",\"a7a6\",\"b5a4\",\"g8f6\",\"e1g1\",\"f8e7\"]','b',CURRENT_TIMESTAMP)",(START ,))# Beta 146: idem 500#301
    war =c .execute ("INSERT INTO club_wars (club_a,club_b,status,starts_at,ends_at,"
    "score_a,score_b,created_by) VALUES (?,?,'active',"
    "datetime('now','-1 day'),datetime('now','+1 day'),1,0,'b125_ana')",
    (club_a ,club_b )).lastrowid 
    c .execute ("INSERT INTO club_war_members (war_id,club_id,username) VALUES (?,?,'b125_ana')",(war ,club_a ))
    c .execute ("INSERT INTO club_war_members (war_id,club_id,username) VALUES (?,?,'b125_bia')",(war ,club_b ))
    for id_expr in ("'b125week'","CAST('b125week' AS BLOB)"):
        c .execute ("INSERT INTO club_war_games (war_id,game_id,points_a,points_b,"
        "white_user,black_user,winner,counted_at) VALUES "
        f"(?,{id_expr },1,0,'b125_ana','b125_bia','white',CURRENT_TIMESTAMP)",(war ,))
    event =c .execute ("INSERT INTO club_calendar_events (club_id,title,starts_at,created_by) "
    "VALUES (?,'Treino',datetime('now','+1 day'),'b125_ana')",(club_a ,)).lastrowid 
    c .execute ("INSERT INTO club_event_rsvps (event_id,username,status) VALUES (?,'b125_ana','going')",(event ,))
    c .execute ("INSERT INTO club_event_rsvps (event_id,username,status) VALUES "
    "(?,CAST('b125_ana' AS BLOB),CAST('going' AS BLOB))",(event ,))
    # bia com status podre: POST going deve confirmar de verdade.
    c .execute ("INSERT INTO club_members (club_id,username,role) VALUES (?,'b125_bia','member')",(club_a ,))
    c .execute ("INSERT INTO club_event_rsvps (event_id,username,status) VALUES "
    "(?,'b125_bia',CAST('maybe' AS BLOB))",(event ,))
    tourney =c .execute ("INSERT INTO club_tournaments (club_id,name,starts_at,ends_at,status,created_by) "
    "VALUES (?,'T125',datetime('now','-1 day'),datetime('now','+1 day'),'open','b125_ana')",
    (club_a ,)).lastrowid 

limiter ._requests .clear ()
r =ana .get (f'/clubs/{club_a }')
check (r .status_code ==200 ,f'detalhe do clube sem 500 com gemeas ({r .status_code })')
detail =r .get_json ()
extra =detail .get ('extra')or detail 
# weekly: meta 3, participacoes reais 1 -> claim recusa.
limiter ._requests .clear ()
claim =ana .post (f'/clubs/{club_a }/goal/claim',json ={})
check (claim .status_code !=200 ,f'meta semanal nao paga com gemea ({claim .status_code })')
check (extra .get ('week_games')==4 ,f"week_games distinto ({extra .get ('week_games')})")
war_payload =extra .get ('current_war')or {}
stats ={s ['username']:s ['points']for s in war_payload .get ('member_stats',[])}
check (stats .get ('b125_ana')==1.0 ,f'MVP/stats sem dobrar ({stats })')
check (extra .get ('season_points')in (1 ,1.0 ),f"temporada sem dobrar ({extra .get ('season_points')})")
members ={m ['username']:m for m in extra .get ('members_stats',[])}
check (members .get ('b125_ana',{}).get ('contribution')==1.0 ,
f"contribuicao sem dobrar ({members .get ('b125_ana')})")
events =extra .get ('events')or []
ev =next ((e for e in events if e ['id']==event ),{})
check (ev .get ('going_count')==1 and ev .get ('going')==['b125_ana'],
f"RSVP sem dobrar ({ev .get ('going')}/{ev .get ('going_count')})")
tourneys =extra .get ('tournaments')or []
standings ={s ['username']:s ['points']for t in tourneys for s in t .get ('standings',[])}
check (standings .get ('b125_ana')==1.0 ,f'torneio sem dobrar ({standings })')
recent_ids =[g ['id']for g in extra .get ('recent_games',[])]
check (all (isinstance (i ,str )for i in recent_ids )and len (recent_ids )==len (set (recent_ids )),f'recent_games ids texto sem gemea ({recent_ids })')

# RSVP POST conserta status podre; check-in gemeo paga XP uma vez.
limiter ._requests .clear ()
r =bia .post (f'/clubs/{club_a }/events/{event }/rsvp',json ={'going':True })
check (r .status_code ==200 and r .get_json ().get ('going')is True ,'RSVP POST ok')
limiter ._requests .clear ()
detail =ana .get (f'/clubs/{club_a }').get_json ()
extra =detail .get ('extra')or detail 
ev =next ((e for e in extra .get ('events',[])if e ['id']==event ),{})
check (sorted (ev .get ('going',[]))==['b125_ana','b125_bia']and ev .get ('going_count')==2 ,
f"RSVP confirmado no payload ({ev .get ('going')})")
with get_db ()as c :
    xp_before =c .execute ("SELECT xp FROM clubs WHERE id=?",(club_a ,)).fetchone ()[0 ]
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_a }/checkin',json ={})
check (r .status_code ==200 ,f'check-in gemeo aceito ({r .status_code })')
with get_db ()as c :
    xp_after =c .execute ("SELECT xp FROM clubs WHERE id=?",(club_a ,)).fetchone ()[0 ]
check (xp_after ==xp_before +2 ,f'check-in paga +2 XP ({xp_before }->{xp_after })')
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_a }/checkin',json ={})
check (r .status_code ==409 ,'segundo check-in do dia recusa')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('beta125 ok')
