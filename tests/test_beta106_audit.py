"""Beta 106 (revisão contínua 15 min): auditoria profunda — social/clubes.

Correções provadas aqui (todas reproduzidas antes da correção na sonda
/tmp/probe105_social.py, que passava a afirmar o comportamento com bug):
1. MELHORIAS_300 #69: a varredura de expirados do /notifications só
   expirava presentes/rematches do usuário atual. Agora é global (o
   throttle de 60 s segue) e o estorno continua guardado por rowcount.
2. MELHORIAS_300 #70: aceitar o presente de um remetente deixava o
   mesmo item pendente de outro remetente e as moedas dele travadas até
   7 dias (ou até responder e levar 409). Agora as duplicatas pendentes
   são devolvidas na hora do aceite — e também no ramo "já possui".
3. MELHORIAS_300 #76: badge_id em BLOB (b'2') não casava a chave int do
   CLAN_BADGES — lista e detalhe devolviam badge_id 2 com nome/ícone do
   brasão 1. A busca usa o id saneado (_safe_int).
4. MELHORIAS_300 #80: voltar a private_password sem senha nova reativava
   o hash antigo em silêncio. Troca de privacidade PARA senha exige senha
   nova; reenviar a privacidade atual segue sem senha (nada muda).
5. MELHORIAS_300 #82: visitante via checkins/weekly_report zerados sendo
   total do clube. O total agora soma o valor real do banco; os valores
   por membro seguem zerados para visitante (Beta 72: interno).
6. MELHORIAS_300 #84: sair/expulso não cancelava desafios/convites/
   pedidos abertos — o desafio do ex-membro seguia aceitável e o convite
   dele seguia válido. Agora leave/kick cancelam os itens abertos.
7. MELHORIAS_300 #85: desafio de clube aceitava modo incompatível com o
   ritmo ('bullet 1800,0' criava partida de 30 min rotulada bullet).
   Criação e aceite exigem modo == categoria do ritmo (classic segue a
   regra Bermuda dos CLASSIC_MODES).
8. MELHORIAS_300 #87: não-membro recebia "Você saiu do clube." com 200;
   líder com leader em BLOB saía pelo ramo comum, sem sucessão. Agora
   não-membro leva 404 e o líder é comparado decodificado.
9. MELHORIAS_300 #105: is_leader comparava leader cru — líder BLOB não
   se via líder na lista nem no detalhe. Decodificado nos dois.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,datetime 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .social as social_mod 

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def reg (name ,google =False ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    if google :
        with get_db ()as conn :
            conn .execute ("UPDATE users SET google_sub = ? WHERE username = ?",(f'g-{name }',name ))
    with get_db ()as conn :
        conn .execute ("UPDATE users SET coins = 10000 WHERE username = ?",(name ,))
    limiter ._requests .clear ();return c 
def post (c ,path ,js ):
    limiter ._requests .clear ();return c .post (path ,json =js )
def get (c ,path ):
    limiter ._requests .clear ();return c .get (path )
def coins (name ):
    with get_db ()as conn :
        return conn .execute ("SELECT coins FROM users WHERE username = ?",(name ,)).fetchone ()[0 ]
def befriend (a ,b ):
    with get_db ()as conn :
        conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES (?, ?, 'accepted')",(a ,b ))
def abort_game (gid ):
    with get_db ()as conn :
        conn .execute ("UPDATE games SET status='aborted' WHERE id=?",(gid ,))

alice =reg ('alice106',google =True );bob =reg ('bob106',google =True )
carol =reg ('carol106',google =True );dave =reg ('dave106',google =True )
erin =reg ('erin106',google =True );frank =reg ('frank106',google =True )
grace =reg ('grace106',google =True );heidi =reg ('heidi106',google =True )
ivan =reg ('ivan106');judy =reg ('judy106',google =True );ken =reg ('ken106',google =True )
for a ,b in (('alice106','dave106'),('carol106','dave106'),('erin106','dave106')):
    befriend (a ,b )

    # ============ #69: varredura global de expirados ============================
old =(datetime .datetime .utcnow ()-datetime .timedelta (days =8 )).strftime ('%Y-%m-%d %H:%M:%S')
with get_db ()as conn :
    conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee, created_at) "
    "VALUES ('alice106','bob106','banner_pawn','',20,50,?)",(old ,))
    conn .execute ("INSERT INTO rematch_requests (game_id, requester, opponent, created_at) "
    "VALUES ('g69','alice106','bob106',?)",(old ,))
coins_before =coins ('alice106')
social_mod ._last_notification_sweep =0 
r =get (carol ,'/notifications')
with get_db ()as conn :
    g69 =conn .execute ("SELECT status FROM gift_requests WHERE sender='alice106' AND recipient='bob106'").fetchone ()[0 ]
    rm69 =conn .execute ("SELECT status FROM rematch_requests WHERE game_id='g69'").fetchone ()[0 ]
check (r .status_code ==200 and g69 =='expired'and rm69 =='expired'and coins ('alice106')==coins_before +70 ,
f"#69 terceiro (carol) expira presente/rematch alheio (gift {g69 }, rematch {rm69 }, coins {coins ('alice106')})")
social_mod ._last_notification_sweep =0 
r =get (bob ,'/notifications')
check (r .status_code ==200 and coins ('alice106')==coins_before +70 ,
f"#69 segunda varredura nao estorna de novo (coins {coins ('alice106')})")

# ============ #70: duplicata devolvida no aceite ============================
coins70_before =(coins ('alice106'),coins ('carol106'))
r1 =post (alice ,'/gifts',{'recipient':'dave106','item_id':'banner_pawn','message':''})
r2 =post (carol ,'/gifts',{'recipient':'dave106','item_id':'banner_pawn','message':''})
with get_db ()as conn :
    rows70 =conn .execute ("SELECT id, sender, status FROM gift_requests WHERE recipient='dave106' AND item_id='banner_pawn' ORDER BY id").fetchall ()
gid_a =[r for r in rows70 if r ['sender']=='alice106'][0 ]['id']
gid_c =[r for r in rows70 if r ['sender']=='carol106'][0 ]['id']
check (r1 .status_code ==200 and r2 .status_code ==200 and len (rows70 )==2 ,
f"#70 dois envios do mesmo item pendente aceitos ({r1 .status_code }/{r2 .status_code })")
r =post (dave ,'/gifts/respond',{'gift_id':gid_a ,'accept':True })
with get_db ()as conn :
    inv =conn .execute ("SELECT inventory FROM users WHERE username='dave106'").fetchone ()[0 ]
    st_c =conn .execute ("SELECT status FROM gift_requests WHERE id=?",(gid_c ,)).fetchone ()[0 ]
check (r .status_code ==200 and 'banner_pawn'in (inv or '')and st_c =='declined'
and coins ('carol106')==coins70_before [1 ],
f"#70 aceitar o de alice devolve o de carol na hora (status {st_c }, carol {coins ('carol106')})")
r =post (dave ,'/gifts/respond',{'gift_id':gid_c ,'accept':True })
check (r .status_code ==404 ,
f"#70 duplicata devolvida nao e mais respondavel ({r .status_code })")
# Ramo "já possui": duas duplicatas pendentes inseridas à mão (o envio
# normal recusa quando o destinatário já tem o item).
with get_db ()as conn :
    conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee) "
    "VALUES ('carol106','dave106','banner_pawn','',20,50)")
    conn .execute ("INSERT INTO gift_requests (sender, recipient, item_id, message, item_price, fee) "
    "VALUES ('erin106','dave106','banner_pawn','',20,50)")
    rows70b =conn .execute ("SELECT id, sender FROM gift_requests WHERE recipient='dave106' AND item_id='banner_pawn' AND status='pending' ORDER BY id").fetchall ()
gid_c2 =[r for r in rows70b if r ['sender']=='carol106'][0 ]['id']
gid_e2 =[r for r in rows70b if r ['sender']=='erin106'][0 ]['id']
c_before ,e_before =coins ('carol106'),coins ('erin106')
# Simula o débito que o envio faria (o INSERT manual não debita).
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = coins - 70 WHERE username IN ('carol106','erin106')")
r =post (dave ,'/gifts/respond',{'gift_id':gid_c2 ,'accept':True })
with get_db ()as conn :
    st_e =conn .execute ("SELECT status FROM gift_requests WHERE id=?",(gid_e2 ,)).fetchone ()[0 ]
check (r .status_code ==409 and st_e =='declined'and coins ('carol106')==c_before 
and coins ('erin106')==e_before ,
f"#70 ramo 'já possui' devolve as demais duplicatas (409, erin {st_e }, carol {coins ('carol106')}, erin {coins ('erin106')})")

# ============ #76: badge_id BLOB ===========================================
r =post (alice ,'/clubs/create',{'name':'Clube Sonda 76','description':'t','badge_id':2 ,'privacy':'public'})
club76 =(r .get_json ()or {}).get ('club_id')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET badge_id = ? WHERE id = ?",(b'2',club76 ))
r =get (alice ,'/clubs/list')
row76 =[c for c in (r .get_json ()or {}).get ('clubs',[])if c ['id']==club76 ]
r2 =get (alice ,f'/clubs/{club76 }')
det76 =(r2 .get_json ()or {}).get ('club',{})
check (row76 and row76 [0 ]['badge_id']==2 and row76 [0 ]['badge_name']=='Lâminas Cruzadas',
f"#76 lista com BLOB: badge_id {row76 [0 ]['badge_id']if row76 else None }, nome {row76 [0 ]['badge_name']if row76 else None }")
check (det76 .get ('badge_id')==2 and det76 .get ('badge_name')=='Lâminas Cruzadas',
f"#76 detalhe com BLOB: badge_id {det76 .get ('badge_id')}, nome {det76 .get ('badge_name')}")

# ============ #80: voltar a private_password exige senha nova ===============
r =post (alice ,'/clubs/create',{'name':'Clube Sonda 80','description':'t','badge_id':1 ,
'privacy':'private_password','password':'Senha1234'})
club80 =(r .get_json ()or {}).get ('club_id')
r =post (alice ,f'/clubs/{club80 }/settings',{'privacy':'public'})
check (r .status_code ==200 ,f"#80 virar publico ({r .status_code })")
r2 =post (alice ,f'/clubs/{club80 }/settings',{'privacy':'private_password'})
check (r2 .status_code ==400 ,
f"#80 voltar a private_password sem senha nova: {r2 .status_code } (era 200 com hash antigo)")
r3 =post (alice ,f'/clubs/{club80 }/settings',{'privacy':'private_password','password':'OutraSenha9'})
check (r3 .status_code ==200 and (r3 .get_json ()or {}).get ('success')is True ,
f"#80 voltar com senha nova ({r3 .status_code })")
r =post (bob ,'/clubs/join',{'club_id':club80 ,'password':'OutraSenha9'})
r_bad =post (carol ,'/clubs/join',{'club_id':club80 ,'password':'Senha1234'})
check (r .status_code ==200 and r_bad .status_code ==403 ,
f"#80 so a senha NOVA vale no join (nova {r .status_code }, antiga {r_bad .status_code })")
r4 =post (alice ,f'/clubs/{club80 }/settings',{'privacy':'private_password'})
check (r4 .status_code ==200 ,
f"#80 reenviar a privacidade atual sem senha segue ok ({r4 .status_code })")

# ============ #82: visitante ve totais reais do clube =======================
r =post (alice ,'/clubs/create',{'name':'Clube Sonda 82','description':'t','badge_id':1 ,'privacy':'public'})
club82 =(r .get_json ()or {}).get ('club_id')
post (bob ,'/clubs/join',{'club_id':club82 })
r =post (bob ,f'/clubs/{club82 }/checkin',{})
check (r .status_code ==200 ,f"#82 check-in do membro ({r .status_code })")
rv =get (carol ,f'/clubs/{club82 }')
rm =get (alice ,f'/clubs/{club82 }')
ev ,em =(rv .get_json ()or {}).get ('extra',{}),(rm .get_json ()or {}).get ('extra',{})
vb =[m for m in ev .get ('members_stats',[])if m ['username']=='bob106']
mb =[m for m in em .get ('members_stats',[])if m ['username']=='bob106']
check (vb and vb [0 ]['checkins']==0 and ev .get ('weekly_report',{}).get ('checkins')==0 ,# Beta 138 (500#229): visitante nao ve relatorio interno
f"#82 visitante: checkins do membro segue 0 (privado), weekly_report {ev .get ('weekly_report',{}).get ('checkins')}")
miss_v =[m for m in ev .get ('missions',[])if m ['key']=='checkins']
check (miss_v and miss_v [0 ]['progress']==0 ,# Beta 138 (500#229)
f"#82 visitante: missao checkins progress {miss_v [0 ]['progress']if miss_v else None } (total real 1)")
check (mb and mb [0 ]['checkins']==1 and em .get ('weekly_report',{}).get ('checkins')==1 ,
f"#82 membro: checkins bob {mb [0 ]['checkins']if mb else None }, weekly_report {em .get ('weekly_report',{}).get ('checkins')}")

# ============ #84: sair/expulso cancela itens abertos =======================
r =post (alice ,'/clubs/create',{'name':'Clube Sonda 84','description':'t','badge_id':1 ,'privacy':'public'})
club84 =(r .get_json ()or {}).get ('club_id')
post (bob ,'/clubs/join',{'club_id':club84 })
post (carol ,'/clubs/join',{'club_id':club84 })
r =post (alice ,f'/clubs/{club84 }/members/role',{'username':'bob106','role':'coleader'})
check (r .status_code ==200 ,f"#84 bob vira colider ({r .status_code })")
r =post (bob ,f'/clubs/{club84 }/challenge',{'time_control':'180,2','mode':'blitz'})
ch84 =(r .get_json ()or {}).get ('challenge_id')
r =post (bob ,f'/clubs/{club84 }/invite',{'username':'erin106'})
inv84 =(r .get_json ()or {}).get ('invite_id')
check (r .status_code ==200 and ch84 and inv84 ,f"#84 desafio {ch84 } e convite {inv84 } criados por bob")
r =post (carol ,f'/clubs/{club84 }/challenge',{'time_control':'180,2','mode':'blitz'})
ch84c =(r .get_json ()or {}).get ('challenge_id')
r =post (bob ,f'/clubs/{club84 }/leave',{})
with get_db ()as conn :
    st_ch =conn .execute ("SELECT status FROM club_challenges WHERE id=?",(ch84 ,)).fetchone ()[0 ]
    st_inv =conn .execute ("SELECT status FROM club_invites WHERE id=?",(inv84 ,)).fetchone ()[0 ]
check (r .status_code ==200 and st_ch =='cancelled'and st_inv =='cancelled',
f"#84 apos sair: desafio {st_ch }, convite {st_inv } (leave {r .status_code })")
r =post (erin ,f'/clubs/invites/{inv84 }/respond',{'accept':True })
check (r .status_code ==404 ,
f"#84 convite cancelado nao e mais aceitavel ({r .status_code })")
r =post (alice ,f'/clubs/{club84 }/accept_challenge',{'challenge_id':ch84 })
check (r .status_code in (400 ,409 ),
f"#84 desafio cancelado nao e aceitavel ({r .status_code })")
r =post (alice ,f'/clubs/{club84 }/members/kick',{'username':'carol106'})
with get_db ()as conn :
    st_chc =conn .execute ("SELECT status FROM club_challenges WHERE id=?",(ch84c ,)).fetchone ()[0 ]
check (r .status_code ==200 and st_chc =='cancelled',
f"#84 apos expulsar: desafio da carol {st_chc } (kick {r .status_code })")

# ============ #85: modo incompativel com o ritmo ============================
r =post (frank ,'/clubs/create',{'name':'Clube Sonda 85','description':'t','badge_id':1 ,'privacy':'public'})
club85 =(r .get_json ()or {}).get ('club_id')
post (grace ,'/clubs/join',{'club_id':club85 })
post (heidi ,'/clubs/join',{'club_id':club85 })
r =post (frank ,f'/clubs/{club85 }/challenge',{'time_control':'1800,0','mode':'bullet'})
check (r .status_code ==400 ,
f"#85 desafio bullet 1800,0 recusado na criacao ({r .status_code })")
r =post (frank ,f'/clubs/{club85 }/challenge',{'time_control':'60,0','mode':'rapid'})
check (r .status_code ==400 ,
f"#85 desafio rapid 60,0 recusado na criacao ({r .status_code })")
r =post (frank ,f'/clubs/{club85 }/challenge',{'time_control':'60,0','mode':'bullet'})
ch85 =(r .get_json ()or {}).get ('challenge_id')
check (r .status_code ==200 and ch85 ,
f"#85 desafio bullet 60,0 criado ({r .status_code }, id {ch85 })")
r =post (grace ,f'/clubs/{club85 }/accept_challenge',{'challenge_id':ch85 })
gid85 =(r .get_json ()or {}).get ('game_id')
with get_db ()as conn :
    g85 =conn .execute ("SELECT time_initial, rated, classic_mode FROM games WHERE id=?",(gid85 ,)).fetchone ()if gid85 else None 
check (r .status_code ==200 and g85 and g85 [0 ]==60 ,
f"#85 bullet 60,0 aceito: game time_initial {g85 [0 ]if g85 else None }")
abort_game (gid85 )
r =post (frank ,f'/clubs/{club85 }/challenge',{'time_control':'1800,0','mode':'rapid'})
ch85b =(r .get_json ()or {}).get ('challenge_id')
r =post (heidi ,f'/clubs/{club85 }/accept_challenge',{'challenge_id':ch85b })
gid85b =(r .get_json ()or {}).get ('game_id')
with get_db ()as conn :
    g85b =conn .execute ("SELECT time_initial FROM games WHERE id=?",(gid85b ,)).fetchone ()if gid85b else None 
check (r .status_code ==200 and g85b and g85b [0 ]==1800 ,
f"#85 rapid 1800,0 aceito: game time_initial {g85b [0 ]if g85b else None }")
abort_game (gid85b )
# Legado: desafio divergente já gravado no banco é recusado no aceite.
with get_db ()as conn :
    cur =conn .cursor ()
    cur .execute ("INSERT INTO club_challenges (club_id, creator, time_control, mode, status) "
    "VALUES (?, 'frank106', '1800,0', 'bullet', 'open')",(club85 ,))
    ch85leg =cur .lastrowid 
r =post (grace ,f'/clubs/{club85 }/accept_challenge',{'challenge_id':ch85leg })
check (r .status_code ==400 ,
f"#85 desafio legado divergente recusado no aceite ({r .status_code })")

# ============ #87/#105: sair sem ser membro; lider BLOB ====================
r =post (ivan ,f'/clubs/{club84 }/leave',{})
with get_db ()as conn :
    mc87 =conn .execute ("SELECT member_count FROM clubs WHERE id=?",(club84 ,)).fetchone ()[0 ]
check (r .status_code ==404 and (r .get_json ()or {}).get ('message')!='Você saiu do clube.',
f"#87 nao-membro leva 404 (veio {r .status_code }, member_count {mc87 })")
r =post (judy ,'/clubs/create',{'name':'Clube Sonda 87','description':'t','badge_id':1 ,'privacy':'public'})
club87 =(r .get_json ()or {}).get ('club_id')
post (ken ,'/clubs/join',{'club_id':club87 })
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET leader = ? WHERE id = ?",(b'judy106',club87 ))
r =get (judy ,f'/clubs/{club87 }')
det87 =(r .get_json ()or {}).get ('club',{})
rl =get (judy ,'/clubs/list')
row87 =[c for c in (rl .get_json ()or {}).get ('clubs',[])if c ['id']==club87 ]
check (det87 .get ('is_leader')is True and row87 and row87 [0 ]['is_leader']is True ,
f"#87/#105 lider BLOB se ve lider (detalhe {det87 .get ('is_leader')}, lista {row87 [0 ]['is_leader']if row87 else None })")
r =post (judy ,f'/clubs/{club87 }/leave',{})
with get_db ()as conn :
    lead87 =conn .execute ("SELECT leader FROM clubs WHERE id=?",(club87 ,)).fetchone ()[0 ]
    roles87 =conn .execute ("SELECT username, role FROM club_members WHERE club_id=?",(club87 ,)).fetchall ()
    judy_mem =conn .execute ("SELECT 1 FROM club_members WHERE club_id=? AND username='judy106'",(club87 ,)).fetchone ()
check (r .status_code ==200 and lead87 =='ken106'and judy_mem is None 
and any (x ['role']=='leader'and x ['username']=='ken106'for x in roles87 ),
f"#87 lider BLOB sai com sucessao: leader {lead87 !r }, cargos {[(x ['username'],x ['role'])for x in roles87 ]}")

# ============ versão beta108 ================================================
import re # noqa: E402
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as fh :
        return fh .read ()
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta108')
html =read ('templates','index.html','index.html')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v107')
sw_versions =set (re .findall (r"\?v=(beta\d+)",read ('static','sw.js')))
html_versions =set (re .findall (r"\?v=(beta\d+)",html ))
check (sw_versions ==html_versions =={ASSET_V},
f'versões do precache do SW iguais às do template ({sorted (sw_versions )} x {sorted (html_versions )})')

print ()
print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
