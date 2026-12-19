"""Beta 102 (revisão contínua 15 min): auditoria profunda.

Correções provadas aqui (todas reproduzidas antes na Beta 101):
1. `status` da partida em BLOB/texto nas rotas de escrita: resign,
   claim_draw, draw_offer, takeback, claim_timeout e join por link
   comparavam o valor cru com 'active'/'waiting' e recusavam partida
   válida ("não está ativa") ou, no resign, derrubavam o jsonify com
   HTTP 500 (fresh em BLOB). Agora _as_text na leitura das rotas,
   CAST(status AS TEXT) na guarda do resign e fresh decodificado.
2. Participante em BLOB no claim_timeout (white_user/black_user crus)
   era recusado como não-participante (403 indevido); decodificado.
3. Join por link: white/black/creator/creator_color crus; decodificados.
   E os perfis Bermuda eram criados ANTES de validar status/
   participante (MELHORIAS_300 #13) — agora só depois da validação.
4. Família social: status da guerra de clubes e winner do torneio em
   BLOB (empate em BLOB virava vitória das pretas nos pontos).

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
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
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
    cols =dict (id =gid ,white_user ='alice102',black_user ='bob102',creator_user ='alice102',
    creator_color ='white',game_type ='pvp',time_initial =180 ,time_increment =2 ,
    white_time =180.0 ,black_time =180.0 ,last_move_time =time .time (),fen =START ,
    history ='[]',turn ='w',status ='active',bot_number =0 ,bot_rating =500 ,
    bot_seal ='',classic_mode ='',classic_bot_number =0 ,rated =0 ,
    created_at ='2026-12-01 10:00:00',updated_at ='2026-12-01 10:05:00')
    cols .update (kw )
    with get_db ()as conn :
        conn .execute (f"INSERT INTO games ({','.join (cols )}) VALUES ({','.join ('?'*len (cols ))})",tuple (cols .values ()))
B =sqlite3 .Binary 
alice =reg ('alice102');bob =reg ('bob102');carol =reg ('carol102')

# --- 1) resign com status BLOB liquida de verdade (era 400; depois 500) ---
ins ('p102a',status =B (b'active'))
r =alice .post ('/game/p102a/resign',json ={'username':'alice102'})
check (r .status_code ==200 and r .get_json ().get ('success'),f'resign status BLOB 200 ({r .status_code })')
with get_db ()as conn :
    row =conn .execute ("SELECT status, winner FROM games WHERE id='p102a'").fetchone ()
check (row ['status']=='resigned'and row ['winner']=='black',f'resign BLOB liquidou ({row ["status"]}/{row ["winner"]})')

# --- 2) claim_draw com status BLOB chega na regra (não "não está ativa") ---
ins ('p102b',status =B (b'active'))
r =alice .post ('/game/p102b/claim_draw',json ={'username':'alice102'})
check (r .status_code ==400 and 'repetiu'in (r .get_json ()or {}).get ('error',''),f'claim_draw BLOB na regra ({r .status_code } {r .get_json ()})')

# --- 3) draw_offer com status BLOB nunca é 500 (guarda SQL fecha: 409) ---
ins ('p102c',status =B (b'active'))
r =bob .post ('/game/p102c/draw_offer',json ={'username':'bob102','action':'offer'})
check (r .status_code !=500 ,f'draw_offer BLOB sem 500 ({r .status_code })')

# --- 4) takeback com status BLOB chega na regra de lance ---
ins ('p102d',status =B (b'active'))
r =alice .post ('/game/p102d/takeback',json ={'username':'alice102','action':'request'})
check (r .status_code ==400 and 'nenhum lance'in (r .get_json ()or {}).get ('error',''),f'takeback BLOB na regra ({r .status_code })')

# --- 5) claim_timeout com status BLOB: 200 "não expirou" (era 400) ---
ins ('p102e',status =B (b'active'))
r =alice .post ('/game/p102e/claim_timeout',json ={'username':'alice102'})
check (r .status_code ==200 and r .get_json ().get ('success')is False ,f'claim_timeout BLOB 200 ({r .status_code } {r .get_json ()})')

# --- 6) claim_timeout com white_user BLOB: participante reconhecido ---
ins ('p102f',white_user =B (b'alice102'))
r =alice .post ('/game/p102f/claim_timeout',json ={'username':'alice102'})
check (r .status_code ==200 ,f'claim_timeout white BLOB 200 ({r .status_code })')

# --- 7) join por link com status BLOB 'waiting' (data fresca) entra ---
# Beta 114: as guardas em CAST enxergam as partidas ativas em BLOB da
# criadora; fecha as legadas do fixture p/ o join testar só o waiting.
with get_db ()as conn :
    conn .execute ("UPDATE games SET status='resigned' WHERE id LIKE 'p102%'")
ins ('p102g',status =B (b'waiting'),game_type ='bot',black_user ='Bot:1',
created_at =time .strftime ('%Y-%m-%d %H:%M:%S',time .gmtime ()))
r =carol .post ('/game/p102g/join',json ={'username':'carol102'})
check (r .status_code ==200 and r .get_json ().get ('success'),f'join waiting BLOB 200 ({r .status_code } {r .get_json ()})')

# --- 8) /move com status BLOB joga normalmente ---
ins ('p102h',status =B (b'active'))
r =alice .post ('/game/p102h/move',json ={'username':'alice102','move':'e2e4'})
check (r .status_code ==200 ,f'move status BLOB 200 ({r .status_code })')

# --- 9) estrutural: sem status cru restante nas rotas ---
gsrc =read ('blueprints','game.py')
check ("status = row['status']"not in gsrc and "row['status'] =="not in gsrc 
and "row['status'] !="not in gsrc and "row['status'] not in"not in gsrc ,
'game.py sem status cru')
ssrc =read ('blueprints','social.py')
check ("war['status'] =="not in ssrc and "war['status'] !="not in ssrc and "r['winner'] =="not in ssrc ,
'social.py sem guerra/winner crus')

# --- 10) MELHORIAS_300 #13: ensure do join só após validar status/criador ---
join_src =gsrc [gsrc .index ("def game_join"):]
creator_ret =join_src .index ('"waiting": True')
ensure_at =join_src .index ('ensure_bermuda_profiles(conn, username, CLASSIC_MODES)')
check (ensure_at >creator_ret ,'join: perfis Bermuda só depois da validação (#13)')

# --- 11) versão beta108 ---
check (f"APP_VERSION = '{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta108')
sw =read ('static','sw.js');tpl =read ('templates','index.html','index.html')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw ,'SW v103 + precache beta108')
check (f'?v={ASSET_V}'in tpl ,f'template ?v={ASSET_V}')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('BETA102 OK')
