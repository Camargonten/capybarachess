"""Beta 93: resíduos BLOB em campos de texto + corrida de retry do /move.

Backend (todos reproduzidos por HTTP antes da correção):
1. classic_mode/bot_seal/fen em BLOB derrubavam /state com 500 a cada poll.
2. white_user em BLOB: draw_offer 500; resign 500 APÓS o UPDATE (rollback
   deixava a partida ativa — desistir impossível).
3. created_at em BLOB: replay 500.
4. rated em BLOB b'0': anti-oráculo super-bloqueava treino amigável (409).
5. Fila ranqueada: min/max em BLOB zerava queued_at a cada re-join.
6. Rating negativo do adversário distorcia a liquidação (+20 em vez de +100).
7. Doação ao cofre com coins em texto 'abc' cunhava moedas (cofre +100, saldo -100).
8. Upgrade do cofre com treasury em texto 'abc' saía de graça (cofre -500).
9. Selo em BLOB (/auth/me), bio em BLOB (/players), nome de clube em BLOB
   (/clubs/list): 500 no jsonify.
10. Senha com surrogate solitário (JSON \\ud800): 500 no register/login.
11. inventory NULL: desequipar impossível para sempre (409 eterno).

Frontend (estrutural):
12. Retry do /move captura o gameId (não posta UCI antigo na partida nova).
13. createBot/createPvp com guarda gameEntrySeq.
14. Chats restauram o texto digitado quando o envio falha; clubAction com
    trava de duplo clique; _rankTimer desligado fora do lobby/logout;
    frame corrompido validado antes de virar classe CSS.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta93.db python3 tests/test_beta93_audit.py
"""
import os 
import sqlite3 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter ,password_meets_policy # noqa: E402
from core .rating import compute_update # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Capy!9876'
B =sqlite3 .Binary 
START_FEN ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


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
    return r 


def fresh_bot_game (c ,rated =False ):
    limiter ._requests .clear ()
    r =c .post ('/game/create',json ={'mode':'bot','color':'white','bot_number':1 ,
    'bot_rating':500 ,'rated':rated ,'time_control':'180,2'})
    assert r .status_code ==200 ,(r .status_code ,r .get_json ())
    return r .get_json ()['game_id']


def corrupt_game (game_id ,**cols ):
    with get_db ()as conn :
        for k ,v in cols .items ():
            conn .execute (f"UPDATE games SET {k } = ? WHERE id = ?",(v ,game_id ))


            # --- versão ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW cache v93')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'SW precache beta93')

# --- 6 (unitário): adversário com rating negativo curado para 400 ---
check (compute_update (400 ,400 ,0 ,-500 ,1.0 )['delta']==compute_update (400 ,400 ,0 ,400 ,1.0 )['delta'],
'rating do adversário negativo curado (delta igual ao de 400)')
check (not password_meets_policy ('abc\x01\ud800xyz!'),'policy rejeita senha com surrogate (Beta 93-10)')

a =client ()
register (a ,'audit93a')
gid =fresh_bot_game (a )

# --- 1: BLOB em textos da partida não derruba o /state ---
for col ,val ,label in [
('classic_mode',B (b'blitz'),'classic_mode BLOB'),
('bot_seal',B (b'C'),'bot_seal BLOB'),
('fen',B (START_FEN .encode ()),'fen BLOB'),
('winner',B (b'white'),'winner BLOB'),
('termination_reason',B (b'x'),'termination_reason BLOB'),
]:
    corrupt_game (gid ,**{col :val })
    limiter ._requests .clear ()
    r =a .get (f'/game/{gid }/state?username=audit93a')
    check (r .status_code ==200 ,f'/state 200 com {label } (era 500)')
    corrupt_game (gid ,**{col :START_FEN if col =='fen'else (''if col !='winner'else None )})

    # /move com fen em BLOB responde erro tratável, nunca 500
corrupt_game (gid ,fen =B (START_FEN .encode ()))
limiter ._requests .clear ()
r =a .post (f'/game/{gid }/move',json ={'username':'audit93a','move':'e2e4'})
check (r .status_code in (200 ,400 ,409 ),f'/move com fen BLOB sem 500 (veio {r .status_code })')
corrupt_game (gid ,fen =START_FEN )

# --- 2: white_user em BLOB não trava draw_offer nem resign ---
corrupt_game (gid ,white_user =B (b'Bot: X'),black_user ='audit93a',turn ='b')
limiter ._requests .clear ()
r =a .post (f'/game/{gid }/draw_offer',json ={'username':'audit93a','action':'offer'})
check (r .status_code ==200 ,f'draw_offer com white_user BLOB sem 500 (veio {r .status_code })')
# se o empate foi aceito, a partida encerrou — o resign abaixo só vale se ativa
with get_db ()as conn :
    status =conn .execute ("SELECT status FROM games WHERE id = ?",(gid ,)).fetchone ()['status']
if status =='active':
    limiter ._requests .clear ()
    r =a .post (f'/game/{gid }/resign',json ={'username':'audit93a'})
    check (r .status_code ==200 ,f'resign com white_user BLOB sem 500 (veio {r .status_code })')
    with get_db ()as conn :
        status =conn .execute ("SELECT status FROM games WHERE id = ?",(gid ,)).fetchone ()['status']
    check (status !='active','resign liquidou de verdade (status saiu de active)')
else :
    check (True ,'resign não aplicável (partida já encerrada pelo empate acima)')

    # --- 3: replay com created_at em BLOB ---
gid2 =fresh_bot_game (a )
corrupt_game (gid2 ,status ='resigned',winner ='white',created_at =B (b'2026-12-10 17:00:00'))
limiter ._requests .clear ()
r =a .get (f'/game/{gid2 }/replay')
check (r .status_code ==200 ,f'replay com created_at BLOB sem 500 (veio {r .status_code })')

# --- 4: rated BLOB b'0' não super-bloqueia o anti-oráculo ---
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='sub-a93', google_email='a93@example.com' WHERE username='audit93a'")
gid3 =fresh_bot_game (a ,rated =False )
corrupt_game (gid3 ,rated =B (b'0'),classic_mode ='')# Beta 294: bot oficial nasce Bermuda; amistosa zera
limiter ._requests .clear ()
r =a .post ('/analysis/position',json ={'fen':'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'})
check (r .status_code in (200 ,503 ),f'analysis_position amigável com rated BLOB b0 não bloqueada (veio {r .status_code }; 503=motor ocupado local)')
corrupt_game (gid3 ,rated =0 )

# --- 5: fila ranqueada preserva queued_at com min/max em BLOB ---
b =client ()
register (b ,'audit93b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub='sub-b93', google_email='b93@example.com', rating=400 WHERE username='audit93b'")
    conn .execute ("DELETE FROM ranked_queue WHERE username='audit93b'")
    conn .execute ("INSERT INTO ranked_queue (username, rating, min_rating, max_rating, time_control, status, queued_at, heartbeat_at) "
    # queued_at velho (5 min) mas heartbeat fresco: a limpeza da
    # fila apaga vaga com heartbeat >90 s antes da comparação.
    "VALUES ('audit93b', ?, ?, ?, '180,2', 'waiting', datetime('now','-5 minutes'), datetime('now'))",
    (400 ,B (b'300'),B (b'600')))
    before =conn .execute ("SELECT queued_at FROM ranked_queue WHERE username='audit93b'").fetchone ()['queued_at']
limiter ._requests .clear ()
r =b .post ('/matchmaking/ranked/join',json ={'time_control':'180,2','min_offset':-100 ,'max_offset':200 })
with get_db ()as conn :
    after =conn .execute ("SELECT queued_at FROM ranked_queue WHERE username='audit93b'").fetchone ()['queued_at']
check (r .status_code ==200 and before ==after ,'fila ranqueada preserva queued_at com min/max BLOB')

# --- 7/8: cofre com CAST (doação e upgrade não cunham moedas) ---
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username='audit93a'")
limiter ._requests .clear ()
r =a .post ('/clubs/create',json ={'name':'Clube Audit93','badge_id':1 ,'privacy':'public'})
check (r .status_code ==200 ,f'clube criado para o teste do cofre (veio {r .status_code })')
club_id =(r .get_json ()or {}).get ('club_id')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 'abc' WHERE username='audit93a'")
    conn .execute ("UPDATE clubs SET treasury = 0 WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =a .post (f'/clubs/{club_id }/donate',json ={'amount':100 })
with get_db ()as conn :
    coins =conn .execute ("SELECT coins FROM users WHERE username='audit93a'").fetchone ()['coins']
    treasury =conn .execute ("SELECT treasury FROM clubs WHERE id=?",(club_id ,)).fetchone ()['treasury']
check (r .status_code ==400 and treasury ==0 ,'doação com coins texto rejeitada sem cunhar (era cofre +100, saldo -100)')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET treasury = 'abc', max_members = 50 WHERE id=?",(club_id ,))
limiter ._requests .clear ()
r =a .post (f'/clubs/{club_id }/treasury/upgrade',json ={'kind':'slots'})
with get_db ()as conn :
    row =conn .execute ("SELECT treasury, max_members FROM clubs WHERE id=?",(club_id ,)).fetchone ()
check (r .status_code ==400 and row ['max_members']==50 ,'upgrade com treasury texto rejeitado sem sair grátis (era vagas grátis, cofre -500)')

# --- 9: payloads com texto em BLOB respondem 200 ---
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO achievements (username, seal) VALUES ('audit93a', ?)",(B (b'selo-blob'),))
limiter ._requests .clear ()
r =a .get ('/auth/me')
check (r .status_code ==200 and 'selo-blob'in str ((r .get_json ()or {}).get ('achievements')),'/auth/me com selo BLOB decodificado (era 500)')
with get_db ()as conn :
    conn .execute ("DELETE FROM achievements WHERE username='audit93a' AND seal = ?",(B (b'selo-blob'),))
    conn .execute ("UPDATE users SET bio = ? WHERE username='audit93a'",(B (b'bio blob'),))
limiter ._requests .clear ()
r =a .get ('/players/audit93a')
check (r .status_code ==200 and (r .get_json ()or {}).get ('bio')=='bio blob','/players com bio BLOB decodificada (era 500)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET bio = '' WHERE username='audit93a'")
    conn .execute ("UPDATE clubs SET name = ? WHERE id=?",(B (b'Clube Blob'),club_id ))
limiter ._requests .clear ()
r =a .get ('/clubs/list')
names =[c .get ('name')for c in ((r .get_json ()or {}).get ('clubs')or [])]
check (r .status_code ==200 and 'Clube Blob'in names ,'/clubs/list com nome BLOB decodificado (era 500)')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET name = 'Clube Audit93' WHERE id=?",(club_id ,))

    # --- 10: surrogate no register/login vira 400/401, nunca 500 ---
c =client ()
try :
    r =c .post ('/register',json ={'username':'audit93s','password':'abc\x01\ud800xyz!'})
    check (r .status_code ==400 ,f'register com surrogate rejeitado sem 500 (veio {r .status_code })')
except Exception as exc :# pragma: no cover
    check (False ,f'register com surrogate levantou {type (exc ).__name__ }')
limiter ._requests .clear ()
r =c .post ('/login',json ={'username':'audit93a','password':'abc\x01\ud800xyz!'})
check (r .status_code ==401 ,f'login com surrogate rejeitado sem 500 (veio {r .status_code })')

# --- 11: desequipar com inventory NULL funciona ---
with get_db ()as conn :
    conn .execute ("UPDATE users SET inventory = NULL, active_frame='frame_corrupt' WHERE username='audit93a'")
limiter ._requests .clear ()
r =a .post ('/profile/equip',json ={'slot':'frame'})
check (r .status_code ==200 and (r .get_json ()or {}).get ('active_frame')=='',
f'desequipar com inventory NULL funciona (veio {r .status_code }, era 409 eterno)')
with get_db ()as conn :
    conn .execute ("UPDATE users SET inventory = '[]', coins = 5000 WHERE username='audit93a'")

    # --- frontend estrutural (12-14) ---
html =read ('templates','index.html','index.html')
check ('gid !== currentGameId'in html
and html .count ('recoverPendingMove(moveUci, localMove, fenBeforeLocal, fenAfterLocal, attempt, gid, clientElapsedMs, isPremove, animDelayMs)')==2 ,
'retry do /move captura e confere o gameId (Beta 93-12, +premove/anim)')
check (html .count ('const entrySeq = ++gameEntrySeq;')>=2 ,'createBot/createPvp com gameEntrySeq (Beta 93-13)')
check ("if (!input.value) input.value = content;"in html ,# Beta 99: so restaura se o campo estiver vazio
'chats restauram o texto quando o envio falha (Beta 93-14)')
check ('let clubActionBusy = false;'in html ,'clubAction com trava de duplo clique (Beta 93-14)')
check ("if (id !== 'lobby-screen') clearInterval(window._rankTimer);"in html ,'_rankTimer desligado fora do lobby (Beta 93-14)')
check ("FRAME_IDS.has(frameId)"in html and "applyFrameClass(avatarWrap, data.active_frame)"in html ,'active_frame validado (whitelist FRAME_IDS, Ciclo 6) antes de virar classe (Beta 93-14)')
check ("COALESCE(CAST(rated AS INTEGER), 0)"in read ('blueprints','game.py'),'anti-oráculo com CAST em rated (Beta 93-4)')
check ('COALESCE(CAST(coins AS INTEGER), 0)'in read ('blueprints','social.py'),'doação ao cofre com CAST (Beta 93-7)')

print ()
if errors :
    print (f'{len (errors )} FALHA(S):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 93: todos os checks passaram.')
