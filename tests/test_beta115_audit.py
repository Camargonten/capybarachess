"""Beta 115 (revisão contínua 15 min): G2 + 3 auditorias somente-leitura.

G2: history_unchanged exige assinatura (tamanho igual divergente volta
integral; sem assinatura idem). SEGURANCA #19 Retry-After real e #45
CSRF limpo no logout. Jogo: identidade BLOB (CAST), status desconhecido
fail-closed, fila ranqueada liquida bandeira, settle terminal, takeback
sem tempos, auto-abort por paridade, selo/espectador/revanche BLOB.
Social: guerra/ban/presente BLOB, estorno clampado, expiração
fail-closed, teto diário de guerra, reset anti-farm de Estudos, missão
NULL, claim com coins texto, username BLOB. Frontend: escapeHtml nulo,
numéricos safeNum, clubes com catch/guardas, Estudos pausa, card da
loja por teclado, materialSig com idioma.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta115.db python3 tests/test_beta115_audit.py
"""
import datetime ,json ,os ,shutil ,subprocess ,sys ,time 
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
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,'SW/assets beta115')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
check ('history_sig=${historySignature(currentGameHistory)}'in tpl ,'G2 poll manda assinatura')
check ("String(value ?? '')"in tpl ,'escapeHtml nulo vira vazio')
check ('role="button" tabindex="0"'in tpl and 'previewShopItem'in tpl ,'card da loja por teclado')
check ('Erro de conexão. Tente de novo.'in tpl 
and tpl .count ('Erro de conexão. Tente de novo.')>=7 ,'frase nova nos 7 idiomas')
check ('CapybaraStudies.pause()'in tpl ,'Estudos pausa fora do lobby')
check ('fresh !== null'in read ('static','capybara-beta.js'),'CSRF limpo sem sessão (JS)')
check ('materialSig'in read ('static','capybara-beta.js')
and "L('Capturadas por você: ')"in read ('static','capybara-beta.js'),
'materialSig inclui idioma')

node =shutil .which ('node')
check (node is not None ,'node disponível')
if node :
    script =r'''
const fs=require('fs');const R=process.argv[1];
const tpl=fs.readFileSync(R+'/templates/index.html/index.html','utf8');
let fails=0;const ok=(c,l)=>{console.log((c?'ok   ':'FALHA')+' [node] '+l);if(!c)fails++;};
eval(tpl.match(/function historySignature\(history\) \{[\s\S]*?\n        \}/)[0]);
ok(historySignature([{uci:'e2e4',san:'e4',turn:'w'},{uci:'e7e5',san:'e5',turn:'b'}])==='ebe40539',
   'G2 assinatura JS == Python');
ok(historySignature([])==='811c9dc5','G2 assinatura vazia');
eval(tpl.match(/function escapeHtml\(value\) \{[\s\S]*?\n        \}/)[0]);
ok(escapeHtml(null)===''&&escapeHtml(undefined)===''&&escapeHtml('<b>')==='&lt;b&gt;',
   'escapeHtml nulo/vazio e escape (controle)');
process.exit(fails?1:0);
'''
    proc =subprocess .run ([node ,'-e',script ,ROOT ],capture_output =True ,text =True ,timeout =60 )
    print (proc .stdout ,end ='')
    if proc .stderr :print (proc .stderr ,end ='')
    check (proc .returncode ==0 ,'prova Node (assinatura/escapeHtml)')

import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter ,InMemoryRateLimiter 
from blueprints .game import _history_signature ,first_move_seconds_left ,_clocks_after_history 
app =install (xadrez .app );app .testing =True 
PW ='Trilha!987'
def reg (u ):
    limiter ._requests .clear ();c =app .test_client ();c .get ('/auth/config')
    r =c .post ('/register',json ={'username':u ,'password':PW })
    limiter ._requests .clear ()
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    return c 
def coins (u ):
    with get_db ()as conn :
        return conn .execute ('SELECT coins FROM users WHERE CAST(username AS TEXT)=?',(u ,)).fetchone ()[0 ]
def game (gid ,white ,black ,status ='active',fen =None ,hist =None ,turn ='w',
rated =0 ,gtype ='pvp',winner =None ,ti =180 ,wt =180.0 ,bt =180.0 ,lmt =None ):
    with get_db ()as conn :
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
        " rated, status, winner, fen, history, turn, time_initial, time_increment,"
        " white_time, black_time, last_move_time) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (gid ,white ,black ,white if isinstance (white ,str )else 'x',gtype ,rated ,
        status ,winner ,
        fen or 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
        json .dumps (hist or []),turn ,ti ,0 ,wt ,bt ,
        time .time ()if lmt is None else lmt ))

        # SEG #19 Retry-After real
lim =InMemoryRateLimiter ()
for _ in range (3 ):
    lim .is_allowed ('k',3 ,60 )
ra =lim .retry_after ('k',3 ,60 )
check (1 <=ra <=60 ,f'SEG19 retry_after na janela ({ra })')
check (lim .retry_after ('livre',3 ,60 )==0 ,'SEG19 chave livre = 0')

# SEG #45 header CSRF vazio sem sessão, presente logado
anon =app .test_client ()
r =anon .get ('/auth/config')
check (r .headers .get ('X-CSRF-Token')=='','SEG45 anon header CSRF vazio')
ca =reg ('ana115');cb =reg ('bia115')
r =ca .get ('/auth/config')
check (bool (r .headers .get ('X-CSRF-Token')),'SEG45 logado header CSRF presente')

# G2 assinatura no /state
hist2 =[{'uci':'e2e4','san':'e4','turn':'w'},{'uci':'e7e5','san':'e5','turn':'b'}]
fen2 ='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
game ('g115sig','ana115','bia115',fen =fen2 ,hist =hist2 )
sig =_history_signature (hist2 )
limiter ._requests .clear ()
d =ca .get (f'/game/g115sig/state?username=ana115&history_len=2&history_sig={sig }').get_json ()
check (d ['history_unchanged']is True and d ['history']==[],'G2 mesma assinatura omite histórico')
limiter ._requests .clear ()
d =ca .get ('/game/g115sig/state?username=ana115&history_len=2&history_sig=deadbeef').get_json ()
check (d ['history_unchanged']is False and len (d ['history'])==2 ,
'G2 mesmo tamanho divergente volta integral')
limiter ._requests .clear ()
d =ca .get ('/game/g115sig/state?username=ana115&history_len=2').get_json ()
check (d ['history_unchanged']is False and len (d ['history'])==2 ,
'G2 sem assinatura (cliente antigo) volta integral')

# Identidade BLOB: /game/active enxerga; status xyz fail-closed
with get_db ()as conn :
    conn .execute ("UPDATE games SET white_user=CAST('ana115' AS BLOB) WHERE id='g115sig'")
limiter ._requests .clear ()
r =ca .get ('/game/active?username=ana115')
check (r .get_json ().get ('game_id')=='g115sig','identidade BLOB aparece em /game/active')
game ('g115xyz','ana115','bia115',status ='xyz',fen =fen2 ,hist =hist2 )
limiter ._requests .clear ()
check (ca .get ('/game/g115xyz/replay').status_code ==409 ,'status xyz replay 409')
limiter ._requests .clear ()
check (ca .post ('/game/g115xyz/analysis',json ={}).status_code ==409 ,'status xyz análise 409')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='g-ana' WHERE username='ana115'")
limiter ._requests .clear ()
check (ca .post ('/game/g115xyz/rematch',json ={}).status_code ==409 ,'status xyz revanche 409')

# Fila ranqueada liquida bandeira do adversário (não vira desistência)
# Beta 121: a vez do FEN vence o campo turn; bandeira das pretas exige
# FEN com pretas a jogar (antes o fixture divergia e valia o campo).
game ('g115flag','ana115','bia115',fen =fen2 .replace (' w ',' b '),hist =hist2 ,turn ='b',rated =1 ,
bt =1.0 ,lmt =time .time ()-3600 )
limiter ._requests .clear ()
r =ca .post ('/matchmaking/ranked/join',json ={'time_control':'180,2','confirm_resign_active_pvp':True })  # Ciclo 5: confirmacao explicita
check (r .status_code ==200 ,'fila join ok')
with get_db ()as conn :
    row =conn .execute ("SELECT status, winner FROM games WHERE id='g115flag'").fetchone ()
    ratings ={x [0 ]:x [1 ]for x in conn .execute (
    "SELECT username, rating FROM users WHERE username IN ('ana115','bia115')")}
check (row [0 ]=='timeout'and row [1 ]=='white',f"bandeira liquidada na fila ({row [0 ]}/{row [1 ]})")
check (ratings ['ana115']>ratings ['bia115'],'rating premia quem venceu por tempo')

# Settle terminal: afogamento não vira timeout
game ('g115stale','ana115','bia115',fen ='7k/5Q2/6K1/8/8/8/8/8 b - - 0 1',
hist =hist2 ,turn ='b',bt =1.0 ,lmt =time .time ()-3600 )
limiter ._requests .clear ()
r =ca .post ('/game/g115stale/draw_offer',json ={'username':'ana115','action':'offer'})
with get_db ()as conn :
    row =conn .execute ("SELECT status, winner FROM games WHERE id='g115stale'").fetchone ()
check (row [1 ]=='draw'and row [0 ]!='timeout',f"afogamento liquida empate ({row [0 ]}/{row [1 ]})")

# Takeback sem tempos não devolve relógio cheio; primeiro lance por paridade
check (_clocks_after_history (hist2 ,180 ,5 ,7 )==(5.0 ,7.0 ),'takeback mantém relógios atuais')
check (_clocks_after_history ([{'uci':'e2e4','white_time':170 ,'black_time':175 }],180 ,5 ,7 )
==(170.0 ,175.0 ),'takeback com tempos restaura (controle)')
check (first_move_seconds_left ([{'uci':'e2e4'},{'uci':'e7e5'}],'w',
time .time ()-30 ,'active')is None ,
'auto-abort não dispara com 2 lances sem turn')
check (first_move_seconds_left ([],'w',time .time ()-30 ,'active')is not None ,
'auto-abort segue valendo sem lance (controle)')

# Selo com BLOB + espectador amigo BLOB
from blueprints .game import award_bot_seal_if_earned 
with get_db ()as conn :
    for i in range (3 ):
        conn .execute (
        "INSERT INTO games (id, white_user, black_user, creator_user, game_type,"
        " status, winner, bot_seal, fen, history, turn) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (f'g115seal{i }',b'ana115','Bot: X','ana115','bot','checkmate',
        b'white',b'C','r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6','[{"uci": "e2e4"}, {"uci": "e7e5"}, {"uci": "g1f3"}, {"uci": "b8c6"}, {"uci": "f1b5"}, {"uci": "a7a6"}, {"uci": "b5a4"}, {"uci": "g8f6"}, {"uci": "e1g1"}, {"uci": "f8e7"}]','w'))# Beta 141: selo exige 10 meios-lances ou mate
        # Beta 349: sem teto diario; a terceira vitoria do fixture
        # fica ontem so como dado antigo (conta igual).
    conn .execute ("UPDATE games SET updated_at = datetime('now', '-1 day') "
    "WHERE id = 'g115seal2'")
    ok_seal =award_bot_seal_if_earned (conn ,'ana115','C')
check (ok_seal ,'selo conta vitórias com BLOB')
cc =reg ('amigo115')
with get_db ()as conn :
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES (?,?, 'accepted')",
    (b'amigo115','ana115'))
game ('g115spec','ana115','bia115',fen =fen2 ,hist =hist2 )
limiter ._requests .clear ()
check (cc .get ('/game/g115spec/state?username=amigo115').status_code ==200 ,
'espectador amigo com sender BLOB entra')

# Presente: estorno clampado + expiração lixo + status BLOB
cs ,cd =reg ('rem115'),reg ('dst115')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=1000 WHERE username='rem115'")
    conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, item_price, fee, status, created_at)"
    " VALUES ('rem115','dst115','banner_pawn',1000000,-500,CAST('pending' AS BLOB),'lixo')")
    gid =conn .execute ("SELECT id FROM gift_requests WHERE sender='rem115'").fetchone ()[0 ]
limiter ._requests .clear ()
r =cd .post ('/gifts/respond',json ={'gift_id':gid ,'accept':False })
from core .constants import SHOP_ITEMS 
check (r .status_code ==410 ,'presente created_at lixo expira (fail-closed)')
check (coins ('rem115')==1000 +SHOP_ITEMS ['banner_pawn'],
f"estorno clampado ao preço real ({coins ('rem115')})")

# Ban BLOB não deixa entrar; convite lixo expira
cl =reg ('lider115')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins=5000 WHERE username='lider115'")
r =cl .post ('/clubs/create',json ={'name':'Clube 115','privacy':'public'})
club =r .get_json ()['club_id']
cn =reg ('banido115')
with get_db ()as conn :
    conn .execute ("INSERT INTO club_bans (club_id, username, banned_by) VALUES (?,?,?)",
    (club ,b'banido115','lider115'))
limiter ._requests .clear ()
check (cn .post ('/clubs/join',json ={'club_id':club }).status_code ==403 ,'ban em BLOB barra entrada')
with get_db ()as conn :
    conn .execute ("INSERT INTO club_invites (club_id, inviter, invitee, status, created_at)"
    " VALUES (?,?,?,?, 'lixo')",(club ,'lider115','banido115',b'pending'))
    inv =conn .execute ("SELECT id FROM club_invites WHERE club_id=?",(club ,)).fetchone ()[0 ]
limiter ._requests .clear ()
check (cn .post (f'/clubs/invites/{inv }/respond',json ={'accept':True }).status_code ==410 ,
'convite created_at lixo expira')

# Guerra BLOB sincroniza/encerra; teto diário de troféu
from blueprints .social import _club_sync_club_wars ,_club_finish_war 
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (name, leader, privacy) VALUES ('Rival 115','lider115','public')")
    rival =conn .execute ("SELECT id FROM clubs WHERE name='Rival 115'").fetchone ()[0 ]
    conn .execute ("INSERT INTO club_wars (club_a, club_b, status, created_by, created_at, ends_at)"
    " VALUES (?,?,CAST('active' AS BLOB),'lider115',CURRENT_TIMESTAMP,'2000-01-01 00:00:00')",
    (club ,rival ))
    _club_sync_club_wars (conn ,(club ,))
    st =conn .execute ("SELECT CAST(status AS TEXT) FROM club_wars WHERE club_a=?",(club ,)).fetchone ()[0 ]
check (st in ('finished','cancelled'),f'guerra ativa BLOB encerra no sync ({st })')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET trophies=5 WHERE id=?",(club ,))
    conn .execute ("INSERT INTO club_wars (club_a, club_b, status, winner_club_id, created_by, finished_at)"
    " VALUES (?,?,'finished',?,'lider115',CURRENT_TIMESTAMP)",(club ,rival ,club ))
    conn .execute ("INSERT INTO club_wars (club_a, club_b, status, created_by, starts_at, ends_at)"
    " VALUES (?,?,'active','lider115',CURRENT_TIMESTAMP,datetime('now','+1 day'))",(club ,rival ))
    war2 =conn .execute ("SELECT * FROM club_wars WHERE status='active' ORDER BY id DESC").fetchone ()
    for i in range (2 ):
        conn .execute ("INSERT INTO club_war_games (war_id, game_id, points_a, points_b, white_user, black_user, winner)"
        " VALUES (?,?,1,0,'lider115','rival115','white')",(war2 ['id'],f'wg115-{i }'))
    _club_finish_war (conn ,war2 ,club )
    trophies =conn .execute ("SELECT trophies FROM clubs WHERE id=?",(club ,)).fetchone ()[0 ]
check (trophies ==5 ,'teto diário: segundo troféu em 24h não paga')

# Missão de Estudos NULL conclui; claim com coins texto; username BLOB
cu =reg ('estudo115')
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('estudo115', 41)")
    conn .execute ("UPDATE missions SET progress=NULL, completed=NULL WHERE username='estudo115' AND mission_id=41")
limiter ._requests .clear ()
# 1 problema válido qualquer (id real do catálogo de estudos)
import re as _re 
puzzles =read ('static','capybara-puzzles.js')
pid =_re .search (r'"id"\s*:\s*"([^"]+)"',puzzles ).group (1 )
r =cu .post ('/studies/progress',json ={'solved_ids':[pid ],'gambit_ids':[],'fast_ids':[]})
check (r .status_code ==200 ,'sync estudos ok')
with get_db ()as conn :
    prog =conn .execute ("SELECT progress FROM missions WHERE username='estudo115' AND mission_id=41").fetchone ()[0 ]
check (prog is not None and prog >=1 ,f'missão NULL curada no sync (progress={prog })')
with get_db ()as conn :
    conn .execute ("UPDATE missions SET completed=1, claimed=0, progress=999 WHERE username='estudo115' AND mission_id=41")
    conn .execute ("UPDATE users SET coins='100abc' WHERE username='estudo115'")
limiter ._requests .clear ()
r =cu .post ('/missions/claim',json ={'mission_id':41 })
from core .constants import MISSION_DEFINITIONS 
reward41 =next (m [3 ]for m in MISSION_DEFINITIONS if m [0 ]==41 )
check (r .status_code ==200 and coins ('estudo115')==100 +reward41 ,
f"claim com coins '100abc' credita certo ({coins ('estudo115')})")
with get_db ()as conn :
    conn .execute ("UPDATE users SET username=CAST('estudo115' AS BLOB), coins=1000 WHERE username='estudo115'")
limiter ._requests .clear ()
check (cu .post ('/purchase',json ={'item':'banner_pawn'}).status_code ==200 ,
'username BLOB compra (conta encontrada)')

# Reset preserva Estudos (anti-farm) e apaga o resto
cr =reg ('reset115')
with get_db ()as conn :
    conn .execute ("INSERT INTO study_solved (username, puzzle_id, theme) VALUES ('reset115',?,'mate1')",(pid ,))
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('reset115', 41)")
    conn .execute ("UPDATE missions SET progress=10, completed=1, claimed=1 WHERE username='reset115' AND mission_id=41")
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('reset115', 1)")
    conn .execute ("UPDATE missions SET progress=5, completed=1, claimed=1 WHERE username='reset115' AND mission_id=1")
limiter ._requests .clear ()
r =cr .post ('/account/reset',json ={'confirmation':'RESET_ACCOUNT','password':PW })
check (r .status_code ==200 ,'reset ok')
with get_db ()as conn :
    solved =conn .execute ("SELECT COUNT(*) FROM study_solved WHERE username='reset115'").fetchone ()[0 ]
    m41 =conn .execute ("SELECT claimed FROM missions WHERE username='reset115' AND mission_id=41").fetchone ()
    m1 =conn .execute ("SELECT COUNT(*) FROM missions WHERE username='reset115' AND mission_id=1").fetchone ()[0 ]
check (solved ==1 and m41 and m41 [0 ]==1 ,'reset preserva Estudos/missão de estudo (anti-farm)')
check (m1 ==0 ,'reset apaga missão comum (controle)')

print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
