"""Beta 108 (revisão contínua 15 min): auditoria profunda — clubes.

Correções provadas aqui (todas reproduzidas antes da correção na sonda
/tmp/probe108.py sobre a base Beta 107; o item 104 já estava corrigido
desde a Beta 100 e é fechado com a evidência deste teste):
1. MELHORIAS_300 #103: o feed do clube gravava detail em BLOB como
   "b'Clube X'" (str(bytes) no _club_event). Agora decodifica.
2. MELHORIAS_300 #104: status do torneio e my_role em BLOB no detalhe
   (já decodificados desde a Beta 100; conferido aqui).
3. MELHORIAS_300 #106: settings comparava privacy/featured crus —
   colíder reenviando a privacidade atual (BLOB no banco) levava 403 e
   destaque obsoleto em BLOB quebrava o salvar com 400.
4. MELHORIAS_300 #107: autor com sender em BLOB não apagava a própria
   mensagem (403). Agora decodifica antes de comparar.
5. MELHORIAS_300 #108: convites sem teto e lista do jogador escondendo
   antigos (LIMIT 20). Teto de 50 pendentes por clube, expiração dos
   velhos do clube todo e lista com 50.
6. MELHORIAS_300 #110: enquete aceitava opções repetidas, acumulava
   abertas sem teto e nunca expirava. Duplicada é 400, teto de 5
   abertas e expiração em 30 dias (voto e payload).
7. MELHORIAS_300 #111: evento sem teto e com data absurda (ano 9999);
   RSVP ilimitado no payload. Teto de 20 futuros, no máximo ~1 ano à
   frente e lista going cortada em 100 com going_count.
8. MELHORIAS_300 #112: torneio nunca virava 'finished'. Vencido vira
   finished (detalhe e criação) e há teto de 3 ativos.
9. MELHORIAS_300 #114: guerra pending com created_at corrompido nunca
   expirava e bloqueava os dois clubes para sempre; idem ativa com
   ends_at corrompido. Ambos encerram/expiram na sincronização.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,datetime ,re 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .social as social_mod 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(name ,r .status_code ,r .get_json ())
    with get_db ()as conn :
        conn .execute ("UPDATE users SET coins = 100000 WHERE username = ?",(name ,))
    limiter ._requests .clear ();return c 
def post (c ,path ,js ):
    limiter ._requests .clear ();return c .post (path ,json =js )
def get (c ,path ):
    limiter ._requests .clear ();return c .get (path )
def sql (q ,args =()):
    with get_db ()as conn :
        return conn .execute (q ,args ).fetchall ()
def one (q ,args =()):
    rows =sql (q ,args )
    return rows [0 ][0 ]if rows else None 
def club_of (c ,name ):
    r =post (c ,'/clubs/create',{'name':name ,'description':'t','badge_id':1 ,'privacy':'public'})
    assert r .status_code ==200 ,(name ,r .status_code ,r .get_json ())
    return r .get_json ()['club_id']

    # Versão beta108 (config, SW, assets).
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v108')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta108')
html =read ('templates','index.html','index.html')
sw_versions =set (re .findall (r"\?v=(beta\d+)",read ('static','sw.js')))
html_versions =set (re .findall (r"\?v=(beta\d+)",html ))
check (sw_versions ==html_versions =={ASSET_V},
f'versões do precache do SW iguais às do template ({sorted (sw_versions )} x {sorted (html_versions )})')
check ('going_count'in html ,'#111 cliente usa going_count')

alice =reg ('alice108');bob =reg ('bob108');carol =reg ('carol108')
dave =reg ('dave108');erin =reg ('erin108')
club_a =club_of (alice ,'Clube Alfa 108')
club_b =club_of (bob ,'Clube Beta 108')
post (bob ,'/clubs/join',{'club_id':club_a })

# ============ #103: feed não grava "b'...'" ================================
sql ("UPDATE clubs SET name = CAST('Clube Beta 108' AS BLOB) WHERE id = ?",(club_b ,))
r =post (alice ,f'/clubs/{club_a }/wars',{'opponent_club_id':club_b ,'duration_hours':24 })
detail =one ("SELECT detail FROM club_events WHERE club_id = ? AND kind = 'war_declared'",(club_a ,))
check (r .status_code ==200 and detail =='Clube Beta 108',
f"#103 detail decodificado no feed (veio {detail !r })")
war_id =r .get_json ()['war_id']

# ============ #114: pending com created_at corrompido expira ===============
sql ("UPDATE club_wars SET created_at = 'lixo' WHERE id = ?",(war_id ,))
r =post (alice ,f'/clubs/{club_a }/wars',{'opponent_club_id':club_b ,'duration_hours':24 })
st_old =one ("SELECT status FROM club_wars WHERE id = ?",(war_id ,))
# Beta 120: expiracao tambem entra no cooldown de 1h do par (500#311);
# redeclarar na hora e 409, apos o cooldown volta a declarar.
check (st_old =='expired'and r .status_code ==409 ,
f'#114 pendente corrompida expira e entra em cooldown (velha {st_old }, nova {r .status_code })')
sql ("UPDATE club_wars SET finished_at = datetime('now','-2 hours') WHERE id = ?",(war_id ,))
r =post (alice ,f'/clubs/{club_a }/wars',{'opponent_club_id':club_b ,'duration_hours':24 })
check (r .status_code ==200 ,f'#114 apos cooldown declara de novo ({r .status_code })')
war2 =r .get_json ()['war_id']
# Controle: pendente legítima continua bloqueando.
r =post (alice ,f'/clubs/{club_a }/wars',{'opponent_club_id':club_b ,'duration_hours':24 })
check (r .status_code ==409 ,f'#114 controle: pendente legitima bloqueia ({r .status_code })')
# Ativa com ends_at corrompido encerra na sincronização.
sql ("UPDATE club_wars SET status = 'active', starts_at = '2020-01-01 00:00:00', "
"ends_at = 'lixo' WHERE id = ?",(war2 ,))
r =get (alice ,f'/clubs/{club_a }')
st2 =one ("SELECT status FROM club_wars WHERE id = ?",(war2 ,))
check (r .status_code ==200 and st2 in ('finished','cancelled'),
f'#114 ativa com ends_at corrompido encerra (status {st2 })')

# ============ #104: status do torneio / my_role em BLOB ====================
sql ("INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, status, created_by) "
"VALUES (?, 'Torneio 104', '2020-01-01 00:00:00', '2999-01-01 00:00:00', CAST('open' AS BLOB), 'alice108')",
(club_a ,))
sql ("UPDATE club_members SET role = CAST('leader' AS BLOB) WHERE club_id = ? AND username = 'alice108'",(club_a ,))
r =get (alice ,f'/clubs/{club_a }')
extra =r .get_json ()['extra']
check (r .status_code ==200 and extra ['tournaments'][0 ]['status']=='open'
and extra ['my_role']=='leader',
f"#104 detalhe com BLOB ok (status {extra ['tournaments'][0 ]['status']!r }, my_role {extra ['my_role']!r })")
sql ("UPDATE club_members SET role = 'leader' WHERE club_id = ? AND username = 'alice108'",(club_a ,))

# ============ #112: torneio vencido vira finished + teto de ativos =========
sql ("UPDATE club_tournaments SET ends_at = '2020-01-02 00:00:00', status = 'open' WHERE club_id = ?",(club_a ,))
r =get (alice ,f'/clubs/{club_a }')
tour =r .get_json ()['extra']['tournaments'][0 ]
st_t =one ("SELECT status FROM club_tournaments WHERE club_id = ?",(club_a ,))
check (tour ['status']=='finished'and st_t =='finished',
f"#112 torneio vencido finished no payload e no banco ({tour ['status']}/{st_t })")
codes =[post (alice ,f'/clubs/{club_a }/tournaments',{'name':f'T{i }','days':7 }).status_code 
for i in range (5 )]
check (codes ==[200 ,200 ,200 ,409 ,409 ],f'#112 teto de 3 torneios ativos ({codes })')

# ============ #106: settings com privacy/featured em BLOB ==================
post (alice ,f'/clubs/{club_a }/members/role',{'username':'bob108','role':'coleader'})
sql ("UPDATE clubs SET privacy = CAST('public' AS BLOB) WHERE id = ?",(club_a ,))
r =post (bob ,f'/clubs/{club_a }/settings',{'privacy':'public','description':'nova desc'})
check (r .status_code ==200 ,
f'#106 colider reenvia privacy atual em BLOB sem 403 ({r .status_code } {r .get_json ()})')
# Controle: colíder mudando a privacidade continua barrado.
r =post (bob ,f'/clubs/{club_a }/settings',{'privacy':'private_approval'})
check (r .status_code ==403 ,f'#106 controle: colider mudando privacy leva 403 ({r .status_code })')
sql ("UPDATE clubs SET privacy = 'public', featured_member = CAST('fantasma108' AS BLOB) WHERE id = ?",(club_a ,))
r =post (alice ,f'/clubs/{club_a }/settings',{'featured_member':'fantasma108','description':'outra'})
check (r .status_code ==200 ,
f'#106 destaque obsoleto em BLOB reenviado nao quebra ({r .status_code } {r .get_json ()})')

# ============ #107: autor com sender em BLOB apaga a própria ===============
post (carol ,'/clubs/join',{'club_id':club_a })
post (carol ,f'/clubs/{club_a }/message',{'content':'oi clube'})
mid =one ("SELECT id FROM club_messages WHERE club_id = ? AND sender = 'carol108'",(club_a ,))
sql ("UPDATE club_messages SET sender = CAST('carol108' AS BLOB) WHERE id = ?",(mid ,))
r =post (carol ,f'/clubs/{club_a }/messages/{mid }/delete',{})
gone =one ("SELECT COUNT(*) FROM club_messages WHERE id = ?",(mid ,))
check (r .status_code ==200 and gone ==0 ,
f'#107 autor apaga a propria com sender BLOB ({r .status_code }, restantes {gone })')
# Controle: membro comum não apaga mensagem alheia.
post (alice ,f'/clubs/{club_a }/message',{'content':'do lider'})
mid2 =one ("SELECT id FROM club_messages WHERE club_id = ? AND sender = 'alice108' ORDER BY id DESC",(club_a ,))
r =post (carol ,f'/clubs/{club_a }/messages/{mid2 }/delete',{})
check (r .status_code ==403 ,f'#107 controle: membro nao apaga alheia ({r .status_code })')

# ============ #108: teto de convites + lista sem esconder ==================
for i in range (55 ):
    sql ("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'alice108', ?)",
    (club_a ,f'convidado{i }'))
r =post (alice ,f'/clubs/{club_a }/invite',{'username':'erin108'})
check (r .status_code ==409 ,f'#108 teto de 50 convites pendentes por clube ({r .status_code })')
# Velhos expiram e liberam o teto.
old =(datetime .datetime .utcnow ()-datetime .timedelta (days =40 )).strftime ('%Y-%m-%d %H:%M:%S')
sql ("UPDATE club_invites SET created_at = ? WHERE club_id = ? AND status = 'pending'",(old ,club_a ))
r =post (alice ,f'/clubs/{club_a }/invite',{'username':'erin108'})
check (r .status_code ==200 ,f'#108 convites velhos expiram e liberam ({r .status_code })')
for i in range (25 ):
    sql ("INSERT INTO club_invites (club_id, inviter, invitee) VALUES (?, 'alice108', 'dave108')",
    (club_b ,))
r =get (dave ,'/clubs/invites/me')
check (len (r .get_json ()['invites'])==25 ,
f"#108 lista mostra os 25 convites (veio {len (r .get_json ()['invites'])})")

# ============ #110: enquete duplicada/teto/expiração =======================
r =post (alice ,f'/clubs/{club_a }/polls',{'question':'Q?','options':['Sim','sim',' SIM ']})
check (r .status_code ==400 ,f'#110 opcoes duplicadas recusadas ({r .status_code })')
codes =[post (alice ,f'/clubs/{club_a }/polls',{'question':f'Q{i }?','options':['A','B']}).status_code 
for i in range (6 )]
check (codes ==[200 ,200 ,200 ,200 ,200 ,409 ],f'#110 teto de 5 enquetes abertas ({codes })')
pid =one ("SELECT id FROM club_polls WHERE club_id = ? ORDER BY id DESC LIMIT 1",(club_a ,))
sql ("UPDATE club_polls SET created_at = ? WHERE id = ?",(old ,pid ))
r =post (bob ,f'/clubs/{club_a }/polls/{pid }/vote',{'option_index':0 })
st_p =one ("SELECT status FROM club_polls WHERE id = ?",(pid ,))
check (r .status_code ==400 and st_p =='closed',
f'#110 voto em enquete de 40 dias recusado e ela fecha ({r .status_code }, {st_p })')
r =get (alice ,f'/clubs/{club_a }')
polls_payload ={p ['id']:p ['status']for p in r .get_json ()['extra']['polls']}
check (polls_payload .get (pid )=='closed',
f'#110 payload mostra enquete expirada como closed ({polls_payload .get (pid )})')
# Controle: voto em enquete nova funciona; status em BLOB também.
pid2 =one ("SELECT id FROM club_polls WHERE club_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1",(club_a ,))
sql ("UPDATE club_polls SET status = CAST('open' AS BLOB) WHERE id = ?",(pid2 ,))
r =post (bob ,f'/clubs/{club_a }/polls/{pid2 }/vote',{'option_index':1 })
check (r .status_code ==200 ,f'#110 controle: voto com status BLOB funciona ({r .status_code })')

# ============ #111: evento teto/data + RSVP cortado ========================
r =post (alice ,f'/clubs/{club_a }/events',{'title':'Futuro distante','starts_at':'9999-01-01 10:00:00'})
check (r .status_code ==400 ,f'#111 evento ano 9999 recusado ({r .status_code })')
future =(datetime .datetime .utcnow ()+datetime .timedelta (days =30 )).strftime ('%Y-%m-%d %H:%M:%S')
for i in range (25 ):
    sql ("INSERT INTO club_calendar_events (club_id, title, starts_at, created_by) VALUES (?, ?, ?, 'alice108')",
    (club_a ,f'E{i }',future ))
r =post (alice ,f'/clubs/{club_a }/events',{'title':'Mais um','starts_at':future })
check (r .status_code ==409 ,f'#111 teto de 20 eventos futuros ({r .status_code })')
# RSVP: lista cortada em 100, total em going_count, i_am_going fora da lista.
club_c =club_of (erin ,'Clube Gama 108')
soon =(datetime .datetime .utcnow ()+datetime .timedelta (days =1 )).strftime ('%Y-%m-%d %H:%M:%S')
r =post (erin ,f'/clubs/{club_c }/events',{'title':'Encontro','starts_at':soon })
eid =r .get_json ()['event_id']
for i in range (150 ):
    sql ("INSERT OR IGNORE INTO club_event_rsvps (event_id, username, status) VALUES (?, ?, 'going')",
    (eid ,f'rsvp{i :03d}'))
sql ("INSERT OR IGNORE INTO club_event_rsvps (event_id, username, status) VALUES (?, 'erin108', 'going')",
(eid ,))
r =get (erin ,f'/clubs/{club_c }')
ev =r .get_json ()['extra']['events'][0 ]
check (len (ev ['going'])==100 and ev ['going_count']==151 and ev ['i_am_going']is True ,
f"#111 going cortado em 100 com total 151 e i_am_going True "
f"({len (ev ['going'])}/{ev ['going_count']}/{ev ['i_am_going']})")

print ()
print ('FALHAS:',errors if errors else 'nenhuma')
if errors :
    sys .exit (1 )
print ('BETA108 OK')
