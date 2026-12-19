"""Beta 64: débitos/escritas de saldo e inventário sob BEGIN IMMEDIATE
atropelados por gasto concorrente com trava por escopo.

Contexto: no SQLite tudo serializa (BEGIN IMMEDIATE é a trava de escrita),
mas no PostgreSQL ``begin_scoped_transaction`` toma um advisory lock POR
ESCOPO (``user:{username}``, ``game:{id}``...), enquanto ``BEGIN IMMEDIATE``
vira a trava global 724001. Um endpoint com a trava global NÃO serializa
contra um endpoint com trava por escopo da mesma conta. Três caminhos
escreviam saldo/inventário confiando na leitura anterior:

1. ``/gifts`` (enviar presente): o débito guardado (``coins >= total``) ia
   sem conferir o ``rowcount``. Se a compra (trava ``user:``) drenasse o
   saldo entre a leitura e o débito no PostgreSQL, o UPDATE casava 0
   linhas e o presente era criado mesmo assim — item de graça.
   Correção: débito só vale com ``rowcount == 1``; senão rollback + 400.
2. ``/profile/name``: o débito da troca de nome ia SEM guarda de saldo
   (``coins = coins - ?`` puro) e sem rowcount. Com o saldo drenado no
   meio, o nome trocava e o saldo ia a negativo. Correção: guarda
   ``coins >= ?`` no UPDATE + rowcount conferido.
3. ``/redeem_promo`` (tipo coins): gravava o saldo ABSOLUTO lido antes
   (``coins = ?`` com o valor da leitura + prêmio). Um gasto concorrente
   entre a leitura e a escrita era apagado — a compra saía de graça.
   Correção: crédito atômico (``coins = coins + ?``).
4. ``/gifts/respond`` (aceitar): o inventário era gravado ANTES do UPDATE
   de aceite, que ia sem conferir rowcount — presente já respondido por
   outro caminho entregava o item de novo. Correção: reivindicar antes
   (``rowcount == 1``), como nos ramos de recusa/expirado da Beta 59.
5. Inventário lido-e-gravado (aceite de presente e resgate de missão)
   usava a trava global, que não serializa contra a trava ``user:`` da
   compra no PostgreSQL: um sobrescrevia o inventário do outro e o item
   pago sumia. Correção: os três passam a usar a trava ``user:{username}``
   da compra (no SQLite é o mesmo BEGIN IMMEDIATE).

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta64.db python3 tests/test_beta64_audit.py
"""
import os 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='SenhaBeta64!'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return c 


def set_coins (username ,coins ):
    with get_db ()as conn :
        conn .execute ("UPDATE users SET coins = ? WHERE username = ?",(coins ,username ))


def get_coins (username ):
    with get_db ()as conn :
        return conn .execute ("SELECT coins FROM users WHERE username = ?",(username ,)).fetchone ()[0 ]


        # --- A: sequência antiga x nova nos três débitos/créditos -----------------
        # Reproduz na sequência exata de SQL o atropelo com um gasto concorrente
        # (compra com trava por escopo) entre a leitura e a escrita.
with get_db ()as conn :
    for u in ('Saldo64A','Saldo64B','Saldo64C'):
        conn .execute ("DELETE FROM users WHERE username = ?",(u ,))
        conn .execute (
        "INSERT INTO users (username, password, coins, rating, inventory) VALUES (?, 'x', 100, 400, '[]')",(u ,))

        # A1: presente — débito guardado sem rowcount (antigo) x com rowcount (novo)
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = coins - 100 WHERE username = 'Saldo64A' AND coins >= 100")
    old_debit =conn .execute (
    "UPDATE users SET coins = coins - ? WHERE username = ? AND coins >= ?",(100 ,'Saldo64A',100 ))
    check (old_debit .rowcount ==0 ,
    'sequência antiga do presente: débito casava 0 linhas e o código inseria mesmo assim')
    # caminho novo: 0 linhas -> rollback, nenhum presente criado (estrutural em C)

    # A2: troca de nome — UPDATE sem guarda (antigo) deixava saldo negativo
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = coins - 100 WHERE username = 'Saldo64B' AND coins >= 100")
    conn .execute (
    "UPDATE users SET display_name = 'Nome64', display_name_changes = 2, coins = coins - ? WHERE username = ?",
    (100 ,'Saldo64B'))
    saldo =conn .execute ("SELECT coins FROM users WHERE username = 'Saldo64B'").fetchone ()[0 ]
    check (saldo ==-100 ,f'sequência antiga do nome: saldo final {saldo } (negativo)')
    conn .execute ("UPDATE users SET coins = 0 WHERE username = 'Saldo64B'")
    new_name =conn .execute (
    "UPDATE users SET display_name = 'Nome64', display_name_changes = 2, coins = coins - ? WHERE username = ? AND coins >= ?",
    (100 ,'Saldo64B',100 ))
    check (new_name .rowcount ==0 ,'guarda nova do nome: sem saldo o UPDATE não casa')

    # A3: promo — escrita absoluta (antiga) apagava o gasto; atômica (nova) soma
with get_db ()as conn :
    lido =conn .execute ("SELECT coins FROM users WHERE username = 'Saldo64C'").fetchone ()[0 ]
    conn .execute ("UPDATE users SET coins = coins - 50 WHERE username = 'Saldo64C' AND coins >= 50")
    conn .execute ("UPDATE users SET coins = ? WHERE username = ?",(lido +200 ,'Saldo64C'))
    saldo =conn .execute ("SELECT coins FROM users WHERE username = 'Saldo64C'").fetchone ()[0 ]
    check (saldo ==300 ,f'sequência antiga do promo: saldo {saldo } (gasto de 50 apagado)')
    conn .execute ("UPDATE users SET coins = 50 WHERE username = 'Saldo64C'")
    conn .execute ("UPDATE users SET coins = coins + ? WHERE username = ?",(200 ,'Saldo64C'))
    saldo =conn .execute ("SELECT coins FROM users WHERE username = 'Saldo64C'").fetchone ()[0 ]
    check (saldo ==250 ,f'crédito atômico do promo: saldo {saldo } (gasto preservado)')

    # --- B: fluxos HTTP normais continuam funcionando -------------------------
alice =register (client (),'Presente64A')
bob =register (client (),'Presente64B')
with get_db ()as conn :
    conn .execute (
    "INSERT INTO friend_requests (sender, recipient, status) VALUES ('Presente64A', 'Presente64B', 'accepted')")
set_coins ('Presente64A',1000 )

limiter ._requests .clear ()
r =alice .post ('/gifts',json ={'recipient':'Presente64B','item_id':'frame_bronze','message':'oi'})
check (r .status_code ==200 ,f'enviar presente válido (veio {r .status_code })')
with get_db ()as conn :
    gift =conn .execute (
    "SELECT id, status FROM gift_requests WHERE sender = 'Presente64A' AND recipient = 'Presente64B' ORDER BY id DESC LIMIT 1").fetchone ()
check (gift is not None and gift ['status']=='pending','presente criado pendente')
saldo_alice =get_coins ('Presente64A')
check (saldo_alice <1000 ,f'remetente debitado ({saldo_alice })')

limiter ._requests .clear ()
r =bob .post ('/gifts/respond',json ={'gift_id':gift ['id'],'accept':True })
check (r .status_code ==200 ,f'aceitar presente (veio {r .status_code })')
limiter ._requests .clear ()
r =bob .post ('/gifts/respond',json ={'gift_id':gift ['id'],'accept':True })
check (r .status_code ==404 ,f'responder de novo ao mesmo presente recusado (veio {r .status_code })')

# presente sem saldo: recusado e nada é criado
set_coins ('Presente64A',0 )
limiter ._requests .clear ()
r =alice .post ('/gifts',json ={'recipient':'Presente64B','item_id':'frame_prata','message':''})
check (r .status_code ==400 ,f'presente sem saldo recusado (veio {r .status_code })')
with get_db ()as conn :
    pendentes =conn .execute (
    "SELECT COUNT(*) AS n FROM gift_requests WHERE sender = 'Presente64A' AND status = 'pending'").fetchone ()['n']
check (pendentes ==0 ,'presente recusado não cria linha pendente')

# troca de nome: primeira grátis, segunda cobra 100, sem saldo recusa
limiter ._requests .clear ()
r =alice .post ('/profile/name',json ={'display_name':'Alice64'})
check (r .status_code ==200 ,f'primeira troca de nome grátis (veio {r .status_code })')
set_coins ('Presente64A',50 )
limiter ._requests .clear ()
r =alice .post ('/profile/name',json ={'display_name':'Alice64B'})
check (r .status_code ==400 ,f'troca de nome sem saldo recusada (veio {r .status_code })')
check (get_coins ('Presente64A')==50 ,'saldo intacto após recusa da troca de nome')

# promo de moedas credita uma vez só
carol =register (client (),'Promo64')
set_coins ('Promo64',100 )
limiter ._requests .clear ()
r =carol .post ('/redeem_promo',json ={'code':'capybara123'})
check (r .status_code ==200 and get_coins ('Promo64')==200 ,
f'promo credita 100 atômico (veio {r .status_code }, saldo {get_coins ("Promo64")})')
limiter ._requests .clear ()
r =carol .post ('/redeem_promo',json ={'code':'capybara123'})
check (r .status_code ==400 ,f'promo repetido recusado (veio {r .status_code })')

# --- C: guardas estruturais ----------------------------------------------
social_py =read ('blueprints','social.py')
send_gift =social_py [social_py .index ("def send_gift()"):]
send_gift =send_gift [:send_gift .index ("def respond_gift()")]
check ('debit.rowcount != 1'in send_gift ,'envio de presente confere o rowcount do débito')

respond_gift =social_py [social_py .index ("def respond_gift()"):]
respond_gift =respond_gift [:respond_gift .index ("def send_friend_request()")]
check ('begin_scoped_transaction(conn, f"user:{recipient}")'in respond_gift ,
'resposta ao presente usa a trava por usuário da compra')
claim_pos =respond_gift .index ("claimed_accept")
grant_pos =respond_gift .index ("inventory.add(item_id)",claim_pos )# Beta 116 (S2): item_id decodificado uma vez
check (claim_pos <grant_pos and 'claimed_accept.rowcount != 1'in respond_gift ,
'aceite reivindica o presente antes de entregar o item')

user_py =read ('blueprints','user.py')
name_handler =user_py [user_py .index ("def update_profile_name()"):]
name_handler =name_handler [:name_handler .index ("def update_profile_bio()")]
# Beta 82: guarda/débito com COALESCE (saldo NULL não recusa nem a troca grátis)
check ('AND COALESCE(CAST(coins AS INTEGER), 0) >= ?'in name_handler and 'charged_name.rowcount != 1'in name_handler ,# Beta 92: CAST
'troca de nome com guarda de saldo e rowcount')
promo_handler =user_py [user_py .index ("def redeem_promo()"):]
promo_handler =promo_handler [:promo_handler .index ("def _mission_item_info")]
check ('coins = CASE WHEN COALESCE(CAST(coins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(coins AS INTEGER), 0) + ? END'in promo_handler ,'promo de moedas credita atômico')# Beta 82: COALESCE; Ciclo 10: clamp int4
for handler_name in ('def claim_mission():','def claim_all_missions():'):
    handler =user_py [user_py .index (handler_name ):]
    handler =handler [:1600 ]
    check ('begin_scoped_transaction(conn, f"user:{username}")'in handler ,
    f'{handler_name } usa a trava por usuário da compra')

    # --- D: versão beta64 em config, SW e assets ------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta64')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 64 OK')
