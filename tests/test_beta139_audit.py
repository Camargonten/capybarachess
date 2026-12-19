"""Beta 139: clube/guerra, anti-oraculo, familia de sessao, infra.

Fecha 500#35/103/303/307/308/314/317/332/381/446/451 e 300#190/191/221.
Parciais: 500#92 (CodeQL), 500#382 (backup SQLite), 500#406 (commit da
fonte exigido no rebuild), 500#497 (Intl data/plural), 300#300 (SW).
DATABASE_PATH=/tmp/beta140.db python3 tests/test_beta140_audit.py
"""
import datetime 
import gzip 
import hashlib 
import json 
import os 
import sqlite3 
import subprocess 
import sys 
import tempfile 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
os .environ .setdefault ('DATABASE_PATH','/tmp/beta140.db')
for suf in ('','-wal','-shm'):
    try :
        os .remove (os .environ ['DATABASE_PATH']+suf )
    except FileNotFoundError :
        pass 

errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


tpl =read ('templates','index.html','index.html')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw 
and f'?v={ASSET_V}'in tpl ,'SW/assets beta140')
check (read ('BETA_CHANGELOG.md').startswith (
f'# Capybara Chess Beta {APP_VERSION}'),'changelog beta140')
check ('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }'
in tpl ,'regra CSS do Gabriel preservada')
import re 
ids =re .findall (r' id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )})')

# 300#190/191: legado de analise fora
analysis =read ('core','analysis.py')
check ('def is_sacrifice'not in analysis and 'def classify('not in analysis 
and "'sacrifice'"not in analysis and 'phase:'not in analysis ,
'legado analise fora (300#190/191)')

# 300#221: fallback + stub chess.js, CSP com fallback exato
check ('__capybaraChessJsMissing'in tpl 
and 'chess.js@0.10.2/chess.js'in tpl 
and 'chess.js@0.10.2/chess.js'in read ('core','security.py'),
'fallback chess.js + stub (300#221)')
# 500#446/451/497 frontend
check ('rookAt(7)'in tpl and "t.type === 'k'"in tpl ,'premove impossivel filtrado (500#446)')
check ('const tappedSquare = square;'in tpl ,'finishTap solta na casa final (500#451)')
check ('formatDateIntl'in tpl and 'pluralCategoryIntl'in tpl 
and 'formatNumberIntl(price)'in tpl ,'Intl data/plural/numero (500#497 parcial)')

# Infra: ignores, CI, CodeQL, healthcheck, env
check ('*.keystore'in read ('.gitignore')and '*.pem'in read ('.dockerignore')
and '.env.*'in read ('.dockerignore'),'segredos fora git/docker')
deploy =read ('.github','workflows','deploy.yml')
check ('for f in static/*.js'in deploy and 'scripts deployment'in deploy 
and 'node tests/sw_test.js'in deploy 
and 'if-no-files-found: error'in deploy ,'CI syntax/SW/SBOM')
check ('codeql-action'in read ('.github','workflows','codeql.yml'),
'CodeQL no CI (500#92 parcial)')
check ('HEALTHCHECK'in read ('Dockerfile'),'HEALTHCHECK container')
check ('ALLOWED_HOSTS'in read ('.env.example')
and 'SECRET_KEY_FALLBACKS'in read ('render.yaml'),'contrato env')
check ('ProxyFix incondicional'not in read ('SEGURANCA.md'),
'SEGURANCA atualizado')

# 500#406: rebuild exige commit da fonte
check ('--source-commit'in read ('tools','build_opening_book.py')
and 'BOOK_SOURCE'in read ('core','opening_book.py'),
'livro origem reproduzivel (500#406 parcial)')

# 500#381: loader conta linha gigante no teto
import core .opening_book as ob 
with tempfile .TemporaryDirectory ()as tmp :
    fake =os .path .join (tmp ,'livro-fake.gz')
    with gzip .open (fake ,'wt',encoding ='utf-8')as fh :
        fh .write ('x'*5000 +'\n')# gigante pulada
        fh .write ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -\n')
    old_path ,old_pos ,old_named ,old_fail =(
    ob ._DATA_PATH ,ob ._positions ,ob ._named ,ob ._failed_at )
    try :
        from pathlib import Path 
        ob ._DATA_PATH =Path (fake )
        ob ._positions =ob ._named =None 
        ob ._failed_at =0.0 
        ob ._load ()
        check (ob ._positions is not None and len (ob ._positions )>=1 ,
        'livro: gigante pulada, valida carrega (500#381)')
        # 100001 linhas gigantes: teto fisico dispara, livro desativa
        with gzip .open (fake ,'wt',encoding ='utf-8')as fh :
            for _ in range (100_001 ):
                fh .write ('x'*4100 +'\n')
        ob ._positions =ob ._named =None 
        ob ._failed_at =0.0 
        ob ._load ()
        check (ob ._positions is None ,'livro: teto de linhas fisicas (500#381)')
    finally :
        ob ._DATA_PATH ,ob ._positions ,ob ._named ,ob ._failed_at =(
        old_path ,old_pos ,old_named ,old_fail )

        # 500#382 parcial: backup SQLite testavel
with tempfile .TemporaryDirectory ()as tmp :
    src =os .path .join (tmp ,'origem.db')
    dst =os .path .join (tmp ,'backup.db')
    conn =sqlite3 .connect (src )
    conn .execute ('CREATE TABLE t (v TEXT)')
    conn .execute ("INSERT INTO t VALUES ('capivara')")
    conn .commit ();conn .close ()
    sys .path .insert (0 ,os .path .join (ROOT ,'scripts'))
    import backup_sqlite 
    digest =backup_sqlite .backup (
    backup_sqlite .Path (src ),backup_sqlite .Path (dst ))
    conn =sqlite3 .connect (dst )
    check (conn .execute ('SELECT v FROM t').fetchone ()[0 ]=='capivara'
    and conn .execute ('PRAGMA integrity_check').fetchone ()[0 ]=='ok',
    'backup sqlite integro (500#382 parcial)')
    conn .close ()
    sidecar =open (dst +'.sha256',encoding ='utf-8').read ()
    check (digest in sidecar 
    and digest ==hashlib .sha256 (open (dst ,'rb').read ()).hexdigest (),
    'backup sidecar sha256')
    try :
        backup_sqlite .backup (backup_sqlite .Path (src ),backup_sqlite .Path (dst ))
        check (False ,'backup nao sobrescreve')
    except FileExistsError :
        check (True ,'backup nao sobrescreve')

        # --- Funcional: clube/guerra/missao/anti-oraculo/familia ---
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
c =app .test_client ()
check (c .post ('/register',json ={'username':'alice139',
'password':'senha-forte-139'}).status_code ==200 ,
'registro alice')
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


for user in ('bob139','carol139'):
    ex ("INSERT INTO users (username,password,coins,rating,calibrated,google_sub) "
    "VALUES (?,?,1000,400,1,?)",(user ,'x','sub-'+user ))
ex ("UPDATE users SET google_sub='sub-alice', coins=10000 WHERE username='alice139'")
now =datetime .datetime .now (datetime .timezone .utc ).replace (tzinfo =None )
fmt ='%Y-%m-%d %H:%M:%S'
old =(now -datetime .timedelta (days =30 )).strftime (fmt )
ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code,weekly_goal) "
"VALUES (1,'Clube139','alice139','public',2,'alice139','CODE139AAA',10)")
ex ("INSERT INTO club_members (club_id,username,role,checkins) VALUES "
"(1,'alice139','leader',99),(1,'bob139','member',0)")
for i in range (30 ):
    ex ("INSERT INTO club_messages (club_id,sender,content,sent_at) VALUES (1,'alice139',?,?)",
    (f'old{i }',old ))
extra =c .get ('/clubs/1').get_json ()['extra']
check (extra ['weekly_report']['messages']==0 
and extra ['weekly_report']['checkins']==0 
and all (m ['progress']==0 for m in extra ['missions'][1 :]),
'missoes clube so semana corrente (500#303)')

ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code) "
"VALUES (2,'Clube139B','bob139','public',1,'bob139','CODE139BBB')")
ex ("INSERT INTO club_members (club_id,username,role) VALUES (2,'bob139','leader')")
starts =(now -datetime .timedelta (days =40 )).strftime (fmt )
ends =(now +datetime .timedelta (days =1 )).strftime (fmt )
ex ("INSERT INTO club_wars (id,club_a,club_b,status,starts_at,ends_at,created_at,created_by) "
"VALUES (1,1,2,'active',?,?,?,'alice139')",(starts ,ends ,starts ))
ex ("INSERT INTO club_war_members (war_id,club_id,username) VALUES (1,1,'alice139'),(1,2,'bob139')")
hist =json .dumps ([{'uci':'e2e4'}]*20 )# Beta 143 (500#316): rendicao na guerra exige 20 meios-lances
fen ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
ex ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,history,fen,updated_at,created_at) "
"VALUES ('g-active','alice139','bob139','alice139','pvp','active','white',?,?,?,?)",
(hist ,fen ,now .strftime (fmt ),now .strftime (fmt )))
past =(now -datetime .timedelta (days =35 )).strftime (fmt )
ex ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,winner,history,fen,updated_at,created_at) "
"VALUES ('g-old','alice139','bob139','alice139','pvp','resigned','white',?,?,?,?)",
(hist ,fen ,past ,past ))
extra =c .get ('/clubs/1').get_json ()['extra']
war_games =[dict (r )for r in q (
'SELECT game_id, counted_at FROM club_war_games ORDER BY game_id')]
check ([g ['game_id']for g in war_games ]==['g-old'],
'guerra so partida encerrada (500#314)')
check (war_games and war_games [0 ]['counted_at']==past 
and extra ['season_points']==0.0 ,
'counted_at = fim da partida (500#308)')

ex ("UPDATE club_wars SET status='finished', winner_club_id=999 WHERE id=1")
ex ("INSERT INTO club_war_games (war_id,game_id,points_a,points_b,white_user,black_user,winner) "
"VALUES (1,'g-fake',0,0,'mallory139','bob139','xyz')")
war =c .get ('/clubs/1').get_json ()['extra']['war_history'][0 ]
check (war ['winner_club_id']is None and war ['mvp']=='alice139'
and war ['head_to_head']=={'wins':0 ,'losses':0 ,'draws':0 }
and all (m ['username']!='mallory139'for m in war ['member_stats']),
'guerra vencedor/MVP invalido fora (500#317)')

for _ in range (13 ):
    ex ("INSERT INTO club_wars (club_a,club_b,status,created_at,starts_at,ends_at,created_by) "
    "VALUES (1,2,'pending',?,?,?,'alice139')",
    ((now -datetime .timedelta (days =3 )).strftime (fmt ),starts ,ends ))
c .get ('/clubs/1')
check (q ("SELECT COUNT(*) n FROM club_wars WHERE status='pending'")[0 ]['n']==0 ,
'sync de todas as guerras (500#307)')

# 500#103: analise sucessora bloqueada pela rota
import chess # noqa: E402
board =chess .Board ()
board .push_uci ('e2e4');board .push_uci ('e7e5')
ex ("INSERT INTO games (id,white_user,black_user,creator_user,game_type,status,history,fen,updated_at,created_at) "
"VALUES ('g-live','alice139','bob139','alice139','pvp','active','[]',?,?,?)",
(board .fen (),now .strftime (fmt ),now .strftime (fmt )))
successor =board .copy ()
successor .push_uci ('g1f3')
r =c .post ('/analysis/position',json ={'fen':successor .fen ()})
check (r .status_code ==409 ,'analise sucessora bloqueada (500#103)')
# Alice tem partida ativa (bloqueio da propria conta vale p/ qualquer
# posicao); a posicao inicial publica e conferida com conta sem
# partida ativa, que nao pode ser bloqueada so pela vizinhanca.
cc =app .test_client ()
with cc .session_transaction ()as sess :
    uid =q ("SELECT id, auth_version FROM users WHERE username='carol139'")[0 ]
    sess ['username']='carol139'
    sess ['user_id']=uid ['id']
    sess ['auth_version']=uid ['auth_version']or 1 
r =cc .post ('/analysis/position',json ={'fen':chess .Board ().fen ()})
check (r .status_code !=409 ,'posicao inicial publica nao bloqueia')
r =cc .post ('/analysis/position',json ={'fen':successor .fen ()})
check (r .status_code ==409 ,'sucessora bloqueia outra conta (500#103)')

# 500#332: claimed corrompido resgata uma vez
from core .constants import MISSION_DEFINITIONS # noqa: E402
mission =MISSION_DEFINITIONS [0 ]
ex ("INSERT INTO missions (username,mission_id,progress,completed,claimed) "
"VALUES ('alice139',?,?,1,'1_0')",(mission .id ,mission .target ))
r =c .post ('/missions/claim',json ={'mission_id':mission .id })
check (r .status_code ==200 ,"claim claimed='1_0' resgata (500#332)")
r =c .post ('/missions/claim',json ={'mission_id':mission .id })
check (r .status_code in (400 ,409 ),'claim nao duplica')

# 500#35: predecessor de outra familia sobrevive ao logout
from core .auth_sessions import (# noqa: E402
issue_remember_token ,revoke_rotated_predecessors ,_hash )
token_a =issue_remember_token ('alice139')
token_b =issue_remember_token ('alice139')
ex ("UPDATE auth_sessions SET rotated_at = ? WHERE token_hash IN (?, ?)",
(now .strftime (fmt ),_hash (token_a ),_hash (token_b )))
# token atual da familia A (rotacao): emite herdando familia de A
fam_a =q ('SELECT family_id FROM auth_sessions WHERE token_hash = ?',
(_hash (token_a ),))[0 ]['family_id']
token_a2 =issue_remember_token ('alice139',family_id =fam_a )
revoke_rotated_predecessors ('alice139',token_a2 )
left ={r ['token_hash']for r in q (
"SELECT token_hash FROM auth_sessions WHERE username='alice139'")}
check (_hash (token_a )not in left and _hash (token_b )in left 
and _hash (token_a2 )in left ,
'logout so predecessores da familia (500#35)')

print ('ERROS:',errors )if errors else print ('TODOS OK')
sys .exit (1 if errors else 0 )
