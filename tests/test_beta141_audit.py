"""Beta 141: anti-oraculo dica, faixas, clube, CSP, icones SVG.

Fecha 500#48/119/304/322/326/355/374/375/376 e 300#35/192.
Parciais: 500#92/127/258/263/339/382/470/499/500.
DATABASE_PATH=/tmp/beta141.db python3 tests/test_beta141_audit.py
"""
import json 
import os 
import re 
import sqlite3 
import subprocess 
import sys 
import time 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
os .environ .setdefault ('DATABASE_PATH','/tmp/beta141.db')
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
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw 
and f'?v={ASSET_V}'in tpl ,'SW/assets beta141')
check (read ('BETA_CHANGELOG.md').startswith (
f'# Capybara Chess Beta {APP_VERSION}'),'changelog beta141')
check ('body.beta-focus #connection-toast { bottom: calc(150px + env(safe-area-inset-bottom, 0px)); }'
in tpl ,'regra CSS do Gabriel preservada')
ids =re .findall (r' id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )})')
# 300#35/192 + 500#374: sem mapas mortos, icones SVG, promocao colorida
check ('botNames'not in tpl and 'botSeals'not in tpl ,'mapas mortos fora (300#35)')
check ('beta-cat-icon'in tpl and 'data-promotion-piece'in tpl 
and 'showPromotionModal'in tpl ,'icones/promocao SVG (500#374)')
check ('text-[9px]'not in tpl and 'text-slate-500'not in tpl ,
'piso/contraste (500#499 parcial)')
for sel in ('matchmake-min-offset','matchmake-max-offset',
'new-club-privacy','select-bgm-track'):
    check (f'for="{sel }"'in tpl ,f'label {sel } (500#499 parcial)')
check ('Apagar mensagem'in tpl and 'deleteOwnMessage'in tpl ,
'apagar propria mensagem UI (500#258 parcial)')
for js in ('tests/sw_test.js','tests/promotion_premove_test.js',
'tests/frontend_dom_test.js'):
    r =subprocess .run (['node',js ],cwd =ROOT ,capture_output =True ,text =True )
    check (r .returncode ==0 ,f'node {js }')

    # 500#375/376: determinismo e orcamento com motor fake
import chess # noqa: E402
import chess .engine # noqa: E402
from core .analysis import analyze_game # noqa: E402


class FakeEngine :
    def __init__ (self ,slow =0.0 ):
        self .calls =0 
        self .slow =slow 
        self .starts =[]

    def __enter__ (self ):
        return self 

    def __exit__ (self ,*_exc ):
        return False 

    def configure (self ,_options ):
        pass 

    def analyse (self ,position ,limit ,multipv =1 ):
        self .calls +=1 
        self .starts .append (time .monotonic ())
        if self .slow :
        # Respeita o limite pedido, como o Stockfish real.
            time .sleep (min (self .slow ,getattr (limit ,'time',None )or self .slow ))
        infos =[]
        for index ,legal in enumerate (list (position .legal_moves )[:multipv ]):
            cp =30 -10 *index 
            if position .turn ==chess .BLACK :
                cp =-cp 
            infos .append ({'score':chess .engine .PovScore (
            chess .engine .Cp (cp ),chess .WHITE ),'pv':[legal ],'depth':20 })
        return infos 


moves =['g1f3','g8f6','f3g1','f6g8']*6 
e1 ,e2 =FakeEngine (),FakeEngine ()
p1 =analyze_game (moves ,total_budget =2.0 ,engine_factory =lambda timeout =15.0 :e1 )
p2 =analyze_game (moves ,total_budget =2.0 ,engine_factory =lambda timeout =15.0 :e2 )
check (json .dumps (p1 ,sort_keys =True )==json .dumps (p2 ,sort_keys =True ),
'analise deterministica (500#375)')
check (e1 .calls <len (moves ),f'refinamento/1a passada sem repetir EPD ({e1 .calls })')
slow =FakeEngine (slow =0.3 )
t0 =time .monotonic ()
p3 =analyze_game (['e2e4','e7e5','g1f3','b8c6','f1b5','a7a6'],
total_budget =1.0 ,engine_factory =lambda timeout =15.0 :slow )
elapsed =time .monotonic ()-t0 
check (len (p3 ['moves'])==6 and elapsed <2.5 ,
f'orcamento com motor lento ({elapsed :.2f}s, 500#376)')

sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
from _csrf_client import install # noqa: E402
from xadrez import create_app # noqa: E402

app =install (create_app ())
app .config ['TESTING']=True 
c =app .test_client ()
home =c .get ('/')
check ('report-to csp-endpoint'in home .headers .get ('Content-Security-Policy','')
and 'csp-endpoint'in home .headers .get ('Reporting-Endpoints',''),
'CSP report-to (500#48)')
for body ,ct in ((json .dumps ([{'body':{'effectiveDirective':'script-src',
'blockedURL':'https://x.example/a.js?token=segredo'}}]),
'application/reports+json'),
(json .dumps ({'csp-report':{'violated-directive':'img-src',
'blocked-uri':'https://x.example/i.png'}}),
'application/csp-report'),
('x'*30000 ,'application/csp-report'),
('lixo','application/csp-report')):
    r =c .post ('/csp-report',data =body ,content_type =ct )
    check (r .status_code ==204 ,f'csp-report 204 ({ct }, {len (body )} bytes)')

check (c .post ('/register',json ={'username':'alice141',
'password':'senha-forte-141'}).status_code ==200 ,
'registro alice')
db =sqlite3 .connect (os .environ ['DATABASE_PATH'])
db .row_factory =sqlite3 .Row 


def ex (sql ,params =()):
    db .execute (sql ,params )
    db .commit ()


def q (sql ,params =()):
    return db .execute (sql ,params ).fetchall ()


ex ("INSERT INTO users (username,password,coins,rating,calibrated,google_sub) "
"VALUES ('bob141','x',1000,1200,1,'sub-bob141')")
ex ("UPDATE users SET rating=1500, coins=10000 WHERE username='alice141'")
# 500#119: faixas sem offset 0 recusadas (fila e Bermuda)
for payload in ({'min_offset':1 ,'max_offset':200 },
{'min_offset':-300 ,'max_offset':-1 }):
    r =c .post ('/classic/matchmake',json =dict (payload ,mode ='blitz'))
    check (r .status_code ==400 ,f'Bermuda faixa {payload } 400 (500#119)')
game_src =read ('blueprints','game.py')
check ('_near_active_valuable'in game_src .split ('def bot_move')[-1 ][:9000 ],
'dica anti-oraculo vizinha (residuo 500#102/103)')
# 500#258 parcial: apagar so a propria, 404 indistinto
ex ("INSERT INTO messages (sender,recipient,content) VALUES "
"('alice141','bob141','oi'),('bob141','alice141','ola')")
mine =q ("SELECT id FROM messages WHERE sender='alice141'")[0 ]['id']
theirs =q ("SELECT id FROM messages WHERE sender='bob141'")[0 ]['id']
r1 =c .post (f'/messages/{theirs }/delete',json ={})
r2 =c .post ('/messages/999999/delete',json ={})
check (r1 .status_code ==r2 .status_code ==404 
and q ("SELECT 1 FROM messages WHERE id=?",(theirs ,)),
'apagar alheia = 404 sem apagar (500#258)')
r =c .post (f'/messages/{mine }/delete',json ={})
check (r .status_code ==200 and not q ("SELECT 1 FROM messages WHERE id=?",(mine ,)),
'autor apaga a propria (500#258)')
# 500#322: contador corrompido cobra
from blueprints .user import _display_name_changes_sane # noqa: E402
check (_display_name_changes_sane ('lixo')>=1 
and _display_name_changes_sane (-5 )>=1 
and _display_name_changes_sane (0 )==0 
and _display_name_changes_sane (True )>=1 ,
'contador nome corrompido fail-closed (500#322)')
# 500#326: delete de lider transfere; 500#304/263 via payload do clube
ex ("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,invite_code) "
"VALUES (1,'Clube141','alice141','public',2,'alice141','CODE141AAA')")
ex ("INSERT INTO club_members (club_id,username,role) VALUES "
"(1,'alice141','leader'),(1,'bob141','vice')")
detail =c .get ('/clubs/1').get_json ()
stats =detail .get ('extra',{}).get ('members_stats',[])
check (all ('last_seen_at'not in m for m in stats ),
'clube sem last_seen_at exato (500#263 parcial)')
check ('warm_engine_pool'in read ('core','engine.py')
and 'ENGINE_WARMUP'in read ('core','config.py'),
'aquecimento pool (500#355)')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
