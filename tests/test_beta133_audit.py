"""Beta 133 (revisao continua): social/jogo/analise/frontend.

500#109 resgate proporcional; #210 limpeza retry; #247 fantasma
amizade/mensagem; #248 convite/pedido ja-membro consome; #276
sucessao/transferencia sem fantasma; #319 chat guerra elenco/ativa;
#327 google_sub saneado; #331 item missao conferido; #351 configure
fallback; #369 livro EPD canonico; #426 titulo atividade escapado
(ja corrigido); #427 avatar allowlist; #432 restore teto fisico;
#448 captura ponteiro; #449 pointercancel restaura; #460 poll
backoff; #474 lazy ranking/loja; #475 online/offline revalida.
300#154 imports mortos + lint CI. Novos: guerra/ranking BLOB,
missoes nao-participante, tradutor PG MIN(CAST), gerador analise.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta133.db python3 tests/test_beta133_audit.py
"""
import os ,sys ,json ,time ,gzip ,tempfile ,subprocess 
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
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta133')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
# Frontend estrutural
check ('function safeAvatarUrl'in tpl and tpl .count ('safeAvatarUrl(')>=6 ,
'avatar allowlist nos pontos de exibicao (500#427)')
check ('setPointerCapture(event.pointerId)'in tpl ,'drag captura ponteiro (500#448)')
check ("dragState.el.style.transition = 'transform 180ms"in tpl and 'if (dragState.active) clearSelectedSquare();'in tpl ,
'pointercancel restaura transicao/selecao (500#449)')
check ('pvpPollNextAt'in tpl and 'spectatorPollNextAt'in tpl and 'Math.min(5000'in tpl ,
'poll PvP/espectador com backoff (500#460)')
check (tpl .count ('loading="lazy" decoding="async"')>=4 ,'ranking/loja lazy (500#474)')
check ("addEventListener('offline', scheduleOnlineCheck)"in tpl and 'lastOnlineAnnounced'in tpl ,
'online/offline revalida sem spam (500#475)')
check ('escapeHtml(a.day)'in tpl and 'safeNum(a.games)'in tpl ,
'titulo atividade clube escapado (500#426)')
check (subprocess .run ([sys .executable ,os .path .join (ROOT ,'scripts','check_dead_imports.py')],
capture_output =True ).returncode ==0 ,'imports mortos zero (300#154)')
check ('check_dead_imports.py'in read ('.github','workflows','deploy.yml'),'lint no CI (300#154)')

from core .security import google_sub_sane 
check (not google_sub_sane ('0')and not google_sub_sane ('false')and not google_sub_sane ('')
and not google_sub_sane (None )and not google_sub_sane ('ab')and not google_sub_sane ('nan')and google_sub_sane ('g87')and google_sub_sane ('123456789012345678901')
and google_sub_sane (b'sub-Ana133'),'google_sub saneado (500#327)')

from core .analysis import expected_white ,analyze_game ,_configure_analysis_engine 
check (expected_white (10 **400 ,0 )==50.0 ,'expected_white cp gigante sem Overflow')
_consumed =[0 ]
def _gen ():
    for _i in range (100000 ):
        _consumed [0 ]+=1 
        yield 'e2e4'
try :
    analyze_game (_gen ());_gen_ok =False 
except ValueError :
    _gen_ok =_consumed [0 ]<=1001 
check (_gen_ok ,f'analyze_game nao consome gerador inteiro ({_consumed [0 ]})')
class _EngineRecusa :
    def __init__ (self ):self .calls =[]
    def configure (self ,opts ):
        self .calls .append (opts )
        if 'Threads'in opts :raise RuntimeError ('sem Threads')
_eng =_EngineRecusa ();_configure_analysis_engine (_eng )
# Beta 289 final (500#352): Threads/Hash adaptativos ao pool (1/32 com 2+ slots)
check (_eng .calls ==[{'Threads':1 ,'Hash':32 ,'UCI_LimitStrength':False },
{'UCI_LimitStrength':False }],'configure analise com fallback (500#351)')

from core import opening_book as OB 
import chess 
with tempfile .TemporaryDirectory ()as td :
    _p =os .path .join (td ,'book.tsv.gz')
    with gzip .open (_p ,'wt')as _f :
        _f .write ('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3\tC20\tTeste EP\n')
    _old =(OB ._DATA_PATH ,OB ._positions ,OB ._named ,OB ._failed_at )
    OB ._DATA_PATH =OB .Path (_p );OB ._positions =None ;OB ._named =None ;OB ._failed_at =0.0 
    _b =chess .Board ();_b .push_uci ('e2e4')
    check (OB .book_info (_b )is not None ,'livro EPD canonico casa consulta (500#369)')
    OB ._DATA_PATH ,OB ._positions ,OB ._named ,OB ._failed_at =_old 

from core import db as DB 
class _BadConn :
    def execute (self ,*a ):raise RuntimeError ('db caiu')
DB ._last_chat_purge =0.0 ;DB ._last_queue_cleanup =0.0 
try :DB .cleanup_ephemeral_sessions (_BadConn ())
except RuntimeError :pass 
check (DB ._last_chat_purge ==0.0 and DB ._last_queue_cleanup ==0.0 ,
'limpeza falhada nao marca timestamp (500#210)')
_calls =[0 ]
class _OkConn :
    def execute (self ,*a ):_calls [0 ]+=1 
DB .cleanup_ephemeral_sessions (_OkConn ())
check (_calls [0 ]>=4 and DB ._last_chat_purge >0 ,'retry imediato da limpeza executa (500#210)')

from core .db_postgres import translate_sql 
check ('LEAST(CAST(expires_at AS TEXT), %s)'in translate_sql (
'UPDATE t SET expires_at = MIN(CAST(expires_at AS TEXT), ?) WHERE id = ?').sql ,
'tradutor PG MIN(CAST) vira LEAST')
check ('MAX(CAST(rating AS INTEGER))'in translate_sql (
'SELECT MAX(CAST(rating AS INTEGER)) FROM t').sql ,'agregado MAX(CAST) intacto')

import xadrez 
from core .db import get_db 
from core .security import limiter 
from _csrf_client import install as _install 
app =_install (xadrez .app )
PW ='senha-teste-133'
def reg (name ):
    c =app .test_client ()
    c .post ('/register',json ={'username':name ,'password':PW })
    with get_db ()as conn :
        conn .execute ("UPDATE users SET google_sub=?, google_email=?, calibrated=1 WHERE username=?",
        (f'sub-{name }',f'{name }@example.com',name ))
    return c 
ana ,bia ,caio =reg ('Ana133'),reg ('Bia133'),reg ('Caio133')
limiter ._requests .clear ()

# 500#247 fantasma: pedido de amizade + mensagem
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Fantasma133','Ana133','pending')")
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Fantasma133','Bia133','accepted')")
r =ana .post ('/friends/respond',json ={'sender':'Fantasma133','accept':True })
with get_db ()as conn :
    st =conn .execute ("SELECT status FROM friend_requests WHERE sender='Fantasma133' AND recipient='Ana133'").fetchone ()['status']
check (r .status_code ==404 and st =='expired',f'amizade fantasma expira ({r .status_code }/{st }) (500#247)')
r =bia .post ('/messages',json ={'recipient':'Fantasma133','content':'oi'})
check (r .status_code ==403 ,f'mensagem p/ fantasma recusada ({r .status_code }) (500#247)')

# desafio direto de fantasma nao aceita (500#247) e notificacao
# expirada nao aparece acionavel na caixa (500#248)
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO direct_challenges (sender, recipient, time_control, status) VALUES ('Fantasma133','Ana133','180,2','pending')")
    ghost_challenge =cur .lastrowid 
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status, created_at) VALUES ('Bia133','Ana133','pending', datetime('now','-31 days'))")
    conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, item_price, fee, status, created_at) VALUES ('Bia133','Ana133','skin_capy',100,50,'pending', datetime('now','-8 days'))")
limiter ._requests .clear ()
r =ana .post ('/challenges/direct/respond',json ={'challenge_id':ghost_challenge ,'accept':True })
check (r .status_code in (403 ,404 ),f'desafio fantasma nao aceita ({r .status_code }) (500#247)')
r =ana .get ('/notifications')
_payload =r .get_json ()or {}
check (not _payload .get ('notifications')and not _payload .get ('gifts'),
'notificacoes expiradas fora da caixa (500#248)')

# 500#327 google_sub '0' nao da bandeira
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='0', country_code='', country_locked=0 WHERE username='Caio133'")
r =caio .post ('/auth/country/detect',json ={})
check (r .status_code ==403 ,f'google_sub 0 sem bandeira ({r .status_code }) (500#327)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='sub-Caio133' WHERE username='Caio133'")

    # Clube: sucessao/transferencia/canonicalizacao/convite/pedido/guerra
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO clubs (name, leader, member_count) VALUES ('Clube133','Ana133',4)")
    club_id =cur .lastrowid 
    for user ,role in [('Ana133','leader'),('Fantasma133','vice'),
    ('Bia133','member'),('Caio133','member')]:
        conn .execute ("INSERT INTO club_members (club_id, username, role) VALUES (?,?,?)",
        (club_id ,user ,role ))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/members/role',json ={'username':'caio133','role':'coleader'})
check (r .status_code ==200 ,f'cargo alvo caixa diferente ({r .status_code })')
r =ana .post (f'/clubs/{club_id }/members/mute',json ={'username':'CAIO133','hours':1 })
check (r .status_code ==200 ,f'mute alvo caixa diferente ({r .status_code })')
r =ana .post (f'/clubs/{club_id }/members/transfer',json ={'username':'Fantasma133'})
check (r .status_code ==404 ,f'transferir p/ fantasma recusado ({r .status_code }) (500#276)')
# convite/pedido ja-membro consomem (500#248)
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO club_invites (club_id, inviter, invitee, status) VALUES (?,?,?,'pending')",
    (club_id ,'Ana133','Bia133'))
    invite_id =cur .lastrowid 
    conn .execute ("INSERT INTO club_join_requests (club_id, username, status) VALUES (?,?, 'pending')",
    (club_id ,'Caio133'))
limiter ._requests .clear ()
r =bia .post (f'/clubs/invites/{invite_id }/respond',json ={'accept':True })
with get_db ()as conn :
    ist =conn .execute ("SELECT status FROM club_invites WHERE id=?",(invite_id ,)).fetchone ()['status']
check (r .status_code ==200 and ist =='accepted',f'convite ja-membro consome ({r .status_code }/{ist }) (500#248)')
r =ana .post (f'/clubs/{club_id }/join_requests/respond',json ={'username':'Caio133','accept':True })
with get_db ()as conn :
    jst =conn .execute ("SELECT status FROM club_join_requests WHERE club_id=? AND username='Caio133'",
    (club_id ,)).fetchone ()['status']
check (r .status_code ==200 and jst =='accepted',f'pedido ja-membro consome ({r .status_code }/{jst }) (500#248)')
# guerra: pendente e nao-elenco nao postam; ativa+elenco posta (500#319)
with get_db ()as conn :
    cur =conn .execute ("INSERT INTO clubs (name, leader, member_count) VALUES ('Rival133','Caio133',1)")
    rival_id =cur .lastrowid 
    cur =conn .execute ("INSERT INTO club_wars (club_a, club_b, status, created_by) VALUES (?,?, 'pending','Ana133')",
    (club_id ,rival_id ))
    war_id =cur .lastrowid 
    conn .execute ("INSERT INTO club_war_members (war_id, club_id, username) VALUES (?,?, 'Ana133')",
    (war_id ,club_id ))
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/wars/{war_id }/message',json ={'content':'antes da guerra'})
check (r .status_code ==404 ,f'chat guerra pendente recusado ({r .status_code }) (500#319)')
with get_db ()as conn :
    conn .execute ("UPDATE club_wars SET status='active' WHERE id=?",(war_id ,))
r =bia .post (f'/clubs/{club_id }/wars/{war_id }/message',json ={'content':'torcida'})
check (r .status_code ==404 ,f'chat guerra nao-elenco recusado ({r .status_code }) (500#319)')
r =ana .post (f'/clubs/{club_id }/wars/{war_id }/message',json ={'content':'boa guerra'})
check (r .status_code ==200 ,f'chat guerra elenco ativa ok ({r .status_code }) (500#319)')
# sucessao: lider sai, vice fantasma nao herda (500#276)
limiter ._requests .clear ()
r =ana .post (f'/clubs/{club_id }/leave',json ={})
with get_db ()as conn :
    leader =conn .execute ("SELECT leader FROM clubs WHERE id=?",(club_id ,)).fetchone ()['leader']
check (r .status_code ==200 and leader in ('Bia133','Caio133'),
f'sucessao pula fantasma ({r .status_code }/{leader }) (500#276)')

# 500#331 item de missao: trigger simula escrita que apaga o item
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO missions (username, mission_id, progress, completed, claimed) VALUES ('Ana133',31,999,1,0)")
    coins_before =conn .execute ("SELECT coins FROM users WHERE username='Ana133'").fetchone ()['coins']
    conn .execute ("CREATE TRIGGER trg133 AFTER UPDATE OF inventory ON users "
    "WHEN NEW.username='Ana133' BEGIN "
    "UPDATE users SET inventory='[]' WHERE username='Ana133'; END")
limiter ._requests .clear ()
r =ana .post ('/missions/claim',json ={'mission_id':31 })
with get_db ()as conn :
    m =conn .execute ("SELECT claimed FROM missions WHERE username='Ana133' AND mission_id=31").fetchone ()
    coins_after =conn .execute ("SELECT coins FROM users WHERE username='Ana133'").fetchone ()['coins']
    conn .execute ("DROP TRIGGER trg133")
check (r .status_code ==409 and m ['claimed']==0 and coins_after ==coins_before ,
f'item sumido nao consome claim ({r .status_code }) (500#331)')
r =ana .post ('/missions/claim',json ={'mission_id':31 })
check (r .status_code ==200 and 'skin_capy'in (r .get_json ()or {}).get ('inventory',[]),
f'retry entrega item ({r .status_code }) (500#331)')

# ranking gemea BLOB nao duplica
limiter ._requests .clear ()
r1 =ana .get ('/classic/ranking?username=Ana133&language=pt&mode=blitz')
n1 =len ((r1 .get_json ()or {}).get ('bots',[]))
with get_db ()as conn :
    conn .execute ("INSERT INTO classic_bots (username, bot_number, mode, name_pt, name_en, name_es, name_fr, rating, style) "
    "SELECT username, CAST(bot_number AS BLOB), mode, name_pt, name_en, name_es, name_fr, rating, style "
    "FROM classic_bots WHERE username='Ana133' AND mode='blitz' AND bot_number=1")
limiter ._requests .clear ()
r2 =ana .get ('/classic/ranking?username=Ana133&language=pt&mode=blitz')
n2 =len ((r2 .get_json ()or {}).get ('bots',[]))
check (n1 >0 and n2 ==n1 ,f'ranking gemea BLOB nao duplica ({n1 }->{n2 })')

# 500#432 restore teto fisico
duda =reg ('Duda133')
limiter ._requests .clear ()
r =duda .post ('/game/restore',json ={'history':[],'bot_number':1 ,'time_control':'60,0',# Beta 292: restore so ritmo pronto
'color':'white','white_time':9999 ,'black_time':9999 })
gid =(r .get_json ()or {}).get ('game_id')
clocks =None 
if gid :
    with get_db ()as conn :
        row =conn .execute ("SELECT white_time, black_time FROM games WHERE id=?",(gid ,)).fetchone ()
        clocks =(row ['white_time'],row ['black_time'])
        conn .execute ("UPDATE games SET status='aborted' WHERE id=?",(gid ,))
check (r .status_code ==200 and clocks and clocks [0 ]<=60 and clocks [1 ]<=60 ,
f'restore relogio teto fisico ({r .status_code }/{clocks }) (500#432)')

# 500#109 resgate proporcional: espera 3s desconta ~3s, nao 5s
fen ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
with get_db ()as conn :
    conn .execute ("INSERT INTO games (id,creator_user,white_user,black_user,fen,history,status,turn,game_type,rated,time_initial,time_increment,white_time,black_time,last_move_time,bot_rating) "
    "VALUES ('resc133','Duda133','Bot: X','Duda133',?,?,'active','w','bot',0,180,0,15,180,?,500)",
    (fen ,json .dumps ([{'uci':'e2e4','turn':'w'},{'uci':'e7e5','turn':'b'}]),
    time .time ()-3 ))
import blueprints .game as game_mod 
_orig =game_mod ._bot_move_strict 
game_mod ._bot_move_strict =lambda *a ,**k :('g1f3',3000 )# Beta 295: desconto = think_ms, nao ausencia
try :
    limiter ._requests .clear ()
    r =duda .get ('/game/resc133/state')
finally :
    game_mod ._bot_move_strict =_orig 
with get_db ()as conn :
    wt =conn .execute ("SELECT white_time FROM games WHERE id='resc133'").fetchone ()['white_time']
check (11.0 <wt <12.6 ,f'resgate desconta espera real (white_time={wt }) (500#109)')

# missoes nao-participante nao creditam
with get_db ()as conn :
    before =conn .execute ("SELECT COUNT(*) AS n FROM missions WHERE username='Bia133'").fetchone ()['n']
    result =game_mod .update_bot_missions_for_result (
    conn ,'bot','Bia133','Bot: X',500 ,180 ,2 ,'white','checkmate',
    [{'uci':'e2e4','turn':'w'}],game_id ='resc133')
    after =conn .execute ("SELECT COUNT(*) AS n FROM missions WHERE username='Bia133'").fetchone ()['n']
check (result ==[]and after ==before ,'missoes nao-participante recusadas')

print ('FALHAS:',errors )if errors else print ('beta133 ok')
sys .exit (1 if errors else 0 )
