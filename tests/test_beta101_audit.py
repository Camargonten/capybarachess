"""Beta 101 (revisão contínua 15 min): auditoria profunda.

Correções provadas aqui (todas reproduzidas antes na Beta 100):
1. `calibrated` em BLOB/texto truthy pulava a 1ª calibração
   (settle_bot_calibration) e semeava o Bermuda com o rating cheio
   (ensure_bermuda_profiles). Agora _safe_int nos três pontos.
2. Histórico do perfil: white_user/winner em BLOB sumiam da lista
   (WHERE cru) e invertiam lado/resultado; stats idem (CAST).
3. Guerra de clubes: winner/white_user em BLOB não pontuavam no sync
   (JOIN/IN crus) e empate em BLOB virava vitória das pretas no payload.
4. PGN: winner em BLOB virava '*' e TimeControl saía "b'180'+2".
5. Nota de missão: white_user em BLOB mostrava "b'alice'" e invertia
   vitória/derrota.
6. _settle_expired_clock (300#5): white/black/game_type crus liquidavam
   sem casar username (rating/moedas perdidos em silêncio); fresh BLOB
   derrubava o jsonify. Participante decodificado em claim_draw,
   draw_offer, takeback e resign (mesma família).
7. respond_rematch (300#15): sorted com NULL/BLOB levantava TypeError.
8. Frontend: toast 'PGN copiado!' fixo em português (chave já existia
   nos dicionários; faltava a forma curta em espanhol).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,time ,sqlite3 ,json 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
from core .rating import ensure_bermuda_profiles 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
HIST10 =json .dumps ([{'uci':u }for u in ['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6','b5a4','g8f6','e1g1','f8e7']])
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def root ():
    return os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
def read (*p ):
    return open (os .path .join (root (),*p ),encoding ='utf-8').read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 
def ins (gid ,**kw ):
    cols =dict (id =gid ,white_user ='alice101',black_user ='bob101',creator_user ='alice101',
    creator_color ='white',game_type ='pvp',time_initial =180 ,time_increment =2 ,
    white_time =180.0 ,black_time =180.0 ,last_move_time =time .time (),fen =START ,
    history ='[]',turn ='w',status ='finished',bot_number =0 ,bot_rating =500 ,
    bot_seal ='',classic_mode ='',classic_bot_number =0 ,rated =0 ,
    created_at ='2026-12-01 10:00:00',updated_at ='2026-12-01 10:05:00')
    cols .update (kw )
    with get_db ()as conn :
        conn .execute (f"INSERT INTO games ({','.join (cols )}) VALUES ({','.join ('?'*len (cols ))})",tuple (cols .values ()))

alice =reg ('alice101');bob =reg ('bob101');carol =reg ('carol101');dave =reg ('dave101')

# Beta 155 (300#44): calibracao 1 removida do codigo; o cenario
# antigo desta secao testava funcao morta atras de flag desligada.
rsrc =read ('core','rating.py')
check ("if user['calibrated']"not in rsrc and "user and user['calibrated']"not in rsrc ,'rating.py sem calibrated cru')

# --- 1b) seed Bermuda com calibrated BLOB b'0' = 400 ---
with get_db ()as conn :
    conn .execute ("UPDATE users SET calibrated=?, rating=900 WHERE username='dave101'",(sqlite3 .Binary (b'0'),))
    ensure_bermuda_profiles (conn ,'dave101',('bullet',))
    seed =conn .execute ("SELECT rating FROM classic_profiles WHERE username='dave101' AND mode='bullet'").fetchone ()['rating']
check (seed ==400 ,f'calibrated BLOB(b0): seed Bermuda 400 ({seed })')

# --- 2) perfil: histórico e stats com white_user/winner BLOB ---
ins ('p101c',white_user =sqlite3 .Binary (b'alice101'),winner =sqlite3 .Binary (b'white'))
limiter ._requests .clear ()
r =alice .get ('/players/alice101')
j =r .get_json ()or {}
hist =j .get ('history')or []
check (r .status_code ==200 and hist and hist [0 ].get ('result')=='win'and hist [0 ].get ('player_color')=='white'and hist [0 ].get ('opponent')=='bob101',
f'perfil BLOB: aparece como vitória de brancas ({r .status_code }, {hist [:1 ]})')
check ((j .get ('stats')or {}).get ('wins')==1 ,f"perfil BLOB: stats wins=1 ({j .get ('stats')})")

# --- 4) PGN replay ---
ins ('p101d',winner =sqlite3 .Binary (b'white'),time_initial =sqlite3 .Binary (b'180'))
limiter ._requests .clear ()
r =alice .get ('/game/p101d/replay')
j =r .get_json ()or {}
check ((j .get ('game')or {}).get ('result')=='1-0'and '180+2'in (j .get ('pgn')or '')and "b'180'"not in (j .get ('pgn')or ''),
'PGN BLOB: resultado 1-0 e TimeControl limpo')

# --- 5) nota de missão ---
with get_db ()as conn :
    conn .execute ("INSERT INTO mission_awards (username, mission_id, game_id, awarded_at) VALUES ('alice101', 1, 'p101c', '2026-12-01 10:05:00')")
limiter ._requests .clear ()
r =alice .get ('/missions')
m1 =next ((m for m in (r .get_json ()or {}).get ('missions',[])if m .get ('id')==1 ),{})
note =m1 .get ('earned_note')or ''
check ('bob101'in note and 'vitória'in note and "b'"not in note ,f'nota de missão BLOB correta ({note !r })')

# --- 3) guerra: payload (empate BLOB = 0.5) e sync (partida BLOB pontua) ---
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, founder) VALUES (9101, 'Clube A101', 'alice101', 'alice101')")
    conn .execute ("INSERT INTO clubs (id, name, leader, founder) VALUES (9102, 'Clube B101', 'bob101', 'bob101')")
    conn .execute ("INSERT INTO club_wars (id, club_a, club_b, status, friendly, created_by, created_at, starts_at, ends_at) VALUES (9101, 9101, 9102, 'active', 0, 'alice101', '2026-12-01 00:00:00', '2026-12-01 00:00:00', '2026-12-03 00:00:00')")
    conn .execute ("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, white_user, black_user, winner) VALUES (9101, 'p101d', 0.5, 0.5, 'alice101', 'bob101', ?)",(sqlite3 .Binary (b'draw'),))
    from blueprints .social import _club_war_payload ,_club_sync_war 
    war =conn .execute ("SELECT * FROM club_wars WHERE id=9101").fetchone ()
    stats ={s ['username']:s ['points']for s in _club_war_payload (conn ,war ,9101 ).get ('member_stats',[])}
check (stats .get ('alice101')==0.5 and stats .get ('bob101')==0.5 ,f'guerra payload: empate BLOB vale 0.5 para os dois ({stats })')

with get_db ()as conn :
    conn .execute ("INSERT INTO club_war_members (war_id, club_id, username) VALUES (9101, 9101, 'alice101')")
    conn .execute ("INSERT INTO club_war_members (war_id, club_id, username) VALUES (9101, 9102, 'bob101')")
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (9101, 'alice101', 'member')")
    conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (9102, 'bob101', 'member')")
    cols =dict (id ='p101g',white_user =sqlite3 .Binary (b'alice101'),black_user ='bob101',creator_user ='alice101',
    creator_color ='white',game_type ='pvp',time_initial =180 ,time_increment =2 ,
    white_time =180.0 ,black_time =180.0 ,last_move_time =time .time (),fen =START ,
    history =HIST10 ,turn ='w',status ='finished',bot_number =0 ,bot_rating =500 ,
    bot_seal ='',classic_mode ='',classic_bot_number =0 ,rated =0 ,winner =sqlite3 .Binary (b'white'),
    created_at ='2026-12-01 10:00:00',updated_at ='2026-12-01 10:05:00')
    conn .execute (f"INSERT INTO games ({','.join (cols )}) VALUES ({','.join ('?'*len (cols ))})",tuple (cols .values ()))
    war =conn .execute ("SELECT * FROM club_wars WHERE id=9101").fetchone ()
    _club_sync_war (conn ,war )
    row =conn .execute ("SELECT points_a, points_b, winner FROM club_war_games WHERE war_id=9101 AND game_id='p101g'").fetchone ()
check (row is not None and row ['points_a']==1.0 and row ['winner']=='white',f'guerra sync: partida BLOB pontua 1.0 ao clube A ({dict (row )if row else None })')

# --- 6) relógio expirado liquida com white_user BLOB (draw_offer do lado preto) ---
ins ('p101h',white_user =sqlite3 .Binary (b'alice101'),status ='active',winner =None ,rated =1 ,
white_time =1.0 ,black_time =180.0 ,last_move_time =time .time ()-1000 )
limiter ._requests .clear ()
r =bob .post ('/game/p101h/draw_offer',json ={'username':'bob101','action':'offer'})
j =r .get_json ()or {}
with get_db ()as conn :
    settled =conn .execute ("SELECT status, winner FROM games WHERE id='p101h'").fetchone ()
    recorded =conn .execute ("SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id='p101h' AND username='alice101'").fetchone ()['n']
check (r .status_code ==409 and settled ['status']=='timeout'and settled ['winner']=='black'and recorded >=1 ,
f'relógio expirado BLOB: liquida timeout com rating ({r .status_code }, {dict (settled )}, rating_rows={recorded })')

# --- 7) revanche com opponent BLOB não vira 500 no sorted ---
with get_db ()as conn :
    conn .execute ("INSERT INTO rematch_requests (id, game_id, requester, opponent, status, created_at) VALUES (9101, 'p101c', 'alice101', ?, 'pending', CURRENT_TIMESTAMP)",(sqlite3 .Binary (b'bob101'),))
limiter ._requests .clear ()
r =bob .post ('/game/rematch/respond',json ={'request_id':9101 ,'accept':True })
check (r .status_code !=500 ,f'revanche opponent BLOB: sem TypeError no sorted ({r .status_code })')
gsrc =read ('blueprints','game.py')
check ("sorted((_as_text(pair_row['requester'])"in gsrc ,'rematch: par ordenado decodificado (300#15)')

# --- 8) frontend: toast localizado + forma curta em espanhol ---
tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check ("localizeStaticPhrase('PGN copiado!')"in tpl ,'toast PGN copiado localizado')
check ("'PGN copiado!': '¡PGN copiado!'"in tpl ,'forma curta do PGN copiado em espanhol')

# --- versão ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw ,'SW v103 + precache beta108')
check (f'?v={ASSET_V}'in tpl ,f'template ?v={ASSET_V}')

print ()
if errors :
    print (f'BETA101 AUDIT FALHOU: {len (errors )}');sys .exit (1 )
print ('BETA101 AUDIT OK')
