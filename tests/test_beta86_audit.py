"""Beta 86: resíduos da auditoria da Beta 85 corrigidos.

Bugs reproduzidos antes da correção:

1. Rating em TEXTO no banco vazava como string nos payloads de leitura
   (ranking online, perfil do jogador, busca de usuários, ranking
   clássico e matchmake) — o cliente espera número.
2. Resgate de missão com `completed`/`claimed` em texto ('abc') ficava
   preso: a pré-checagem comparava cru e a guarda `completed = 1` do
   UPDATE nunca casava — 409 eterno, sem duplicar, mas sem nunca pagar.
3. `sync_study_progress` gravava progresso/prêmio de missão sem guarda
   de rowcount — dois syncs concorrentes (PostgreSQL, trava por escopo)
   podiam duplicar `mission_awards`.
4. Upgrade de vagas do cofre do clube gravava o teto absoluto de
   `max_members` sem guarda — upgrade concorrente era perdido.
5. `apply_fide_rating_update` (core/engine.py) era código morto sem
   chamadores, importado em 3 arquivos.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta86.db python3 tests/test_beta86_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .engine import elo_expected # noqa: E402
from core .security import limiter # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Senha86!x'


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


    # --- 1. Rating em texto não vaza nos payloads --------------------------------
ca =client ()
register (ca ,'audit86a')
cb =client ()
register (cb ,'audit86b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET rating = 'abc' WHERE username = 'audit86b'")
limiter ._requests .clear ()
r =ca .get ('/ranking/online?username=audit86a')
data =r .get_json ()or {}
entry =next ((x for x in data .get ('ranking',[])if x ['username']=='audit86b'),None )
check (r .status_code ==200 and entry and entry ['rating']==400 ,
'ranking online devolve rating saneado (400) para linha podre: %s'%(entry ,))
r =ca .get ('/players/audit86b')
check (r .status_code ==200 and (r .get_json ()or {}).get ('rating')==400 ,
'perfil do jogador devolve rating saneado (HTTP %s)'%r .status_code )
r =ca .get ('/users/search?query=audit86b')
users =(r .get_json ()or {}).get ('users',[])
check (r .status_code ==200 and users and users [0 ]['rating']==400 ,
'busca de usuários devolve rating saneado: %s'%(users ,))
r =cb .get ('/classic/ranking?mode=blitz')
data =r .get_json ()or {}
players =data .get ('players')or []
mine =next ((p for p in players if p ['name']=='audit86b'),None )
check (r .status_code ==200 and mine and mine ['rating']==400 ,
'ranking clássico devolve rating saneado do jogador: %s'%(mine ,))
social_src =read ('blueprints','social.py')
check (social_src .count ("_safe_int(row['rating'], 400)")>=2 
and "_safe_int(player['rating'], 400)"in social_src 
and "_safe_int(r['rating'], CLUB_RATING_FALLBACK)"in social_src ,# Beta 180: mesmo 400 nomeado
'payloads de amigos/membros do clube saneiam o rating (estrutural)')

# --- 2. Resgate de missão com completed/claimed em texto ----------------------
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('audit86a', 41)")
    conn .execute (
    "UPDATE missions SET completed = 'abc', claimed = 'xyz', progress = 999 "
    "WHERE username = 'audit86a' AND mission_id = 41")
    coins_before =conn .execute ("SELECT coins FROM users WHERE username = 'audit86a'").fetchone ()['coins']
limiter ._requests .clear ()
r =ca .post ('/missions/claim',json ={'mission_id':41 })
check (r .status_code ==200 and r .get_json ().get ('success'),
'claim com completed texto paga a missão (HTTP %s %s)'%(r .status_code ,r .get_json ()))
with get_db ()as conn :
    row =conn .execute ("SELECT claimed FROM missions WHERE username = 'audit86a' AND mission_id = 41").fetchone ()
    coins_after =conn .execute ("SELECT coins FROM users WHERE username = 'audit86a'").fetchone ()['coins']
check (row ['claimed']==1 and coins_after ==coins_before +10 ,
'claim gravou claimed=1 e creditou 10 moedas uma vez (%s -> %s)'%(coins_before ,coins_after ))
r =ca .post ('/missions/claim',json ={'mission_id':41 })
check (r .status_code ==400 ,'segundo claim não paga de novo (HTTP %s)'%r .status_code )
# claim_all com texto podre em outra missão
with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('audit86a', 42)")
    conn .execute (
    "UPDATE missions SET completed = 'abc', claimed = 0, progress = 999 WHERE username = 'audit86a' AND mission_id = 42")
limiter ._requests .clear ()
r =ca .post ('/missions/claim_all',json ={})
check (r .status_code ==200 and (r .get_json ()or {}).get ('count')==1 ,
'claim_all encontra missão com completed texto (HTTP %s %s)'%(r .status_code ,r .get_json ()))

# --- 3. sync de Estudos com guarda de prêmio ----------------------------------
cc =client ()
register (cc ,'audit86c')
with get_db ()as conn :
    conn .execute ("INSERT INTO study_solved (username, puzzle_id, theme) VALUES ('audit86c', 'seed86', 'attack')")
    conn .execute ("INSERT OR IGNORE INTO missions (username, mission_id) VALUES ('audit86c', 41)")
    conn .execute (
    "UPDATE missions SET progress = 'abc', completed = 'abc', claimed = 0 "
    "WHERE username = 'audit86c' AND mission_id = 41")
limiter ._requests .clear ()
r =cc .post ('/studies/progress',json ={'solved_ids':[],'gambit_ids':[],'fast_ids':[]})
check (r .status_code ==200 and 41 in (r .get_json ()or {}).get ('newly_completed',[]),
'sync completa a missão 41 mesmo com linha podre (HTTP %s)'%r .status_code )
r =cc .post ('/studies/progress',json ={'solved_ids':[],'gambit_ids':[],'fast_ids':[]})
with get_db ()as conn :
    awards =conn .execute (
    "SELECT COUNT(*) AS n FROM mission_awards WHERE username = 'audit86c' AND mission_id = 41").fetchone ()['n']
check (awards ==1 ,'mission_awards da missão 41 registrado uma única vez (%s)'%awards )
check ("COALESCE(CAST(progress AS INTEGER), 0) = ?"in read ('blueprints','user.py'),# Beta 115
'sync grava progresso guardado pelos valores lidos (estrutural)')

# --- 4. Upgrade de vagas do cofre guardado + rollback --------------------------
cd =client ()
register (cd ,'audit86d')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username = 'audit86d'")
limiter ._requests .clear ()
r =cd .post ('/clubs/create',json ={'name':'Clube Audit86','description':'','badge_id':1 ,'privacy':'public'})
check (r .status_code ==200 ,'clube criado para o teste do cofre (HTTP %s %s)'%(r .status_code ,r .get_json ()))
club_id =(r .get_json ()or {}).get ('club_id')or (r .get_json ()or {}).get ('id')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET treasury = 400, max_members = 50 WHERE id = ?",(club_id ,))
    before =dict (conn .execute ("SELECT max_members FROM clubs WHERE id = ?",(club_id ,)).fetchone ())
r =cd .post ('/clubs/%s/treasury/upgrade'%club_id ,json ={'kind':'slots'})
with get_db ()as conn :
    after =dict (conn .execute ("SELECT max_members, treasury FROM clubs WHERE id = ?",(club_id ,)).fetchone ())
check (r .status_code ==400 and after ['max_members']==before ['max_members']and after ['treasury']==400 ,
'upgrade sem saldo faz rollback do teto (HTTP %s %s)'%(r .status_code ,after ))
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET treasury = 2000 WHERE id = ?",(club_id ,))
r =cd .post ('/clubs/%s/treasury/upgrade'%club_id ,json ={'kind':'slots'})
with get_db ()as conn :
    after =dict (conn .execute ("SELECT max_members, treasury FROM clubs WHERE id = ?",(club_id ,)).fetchone ())
check (r .status_code ==200 and after ['max_members']==60 and after ['treasury']==1500 ,
'upgrade de vagas soma 10 e debita 500 (HTTP %s %s)'%(r .status_code ,after ))
r =cd .post ('/clubs/%s/treasury/upgrade'%club_id ,json ={'kind':'slots'})
with get_db ()as conn :
    after =dict (conn .execute ("SELECT max_members, treasury FROM clubs WHERE id = ?",(club_id ,)).fetchone ())
check (r .status_code ==200 and after ['max_members']==70 ,
'segundo upgrade soma sobre o teto atual (HTTP %s %s)'%(r .status_code ,after ))
check ("CAST(max_members AS INTEGER) = ?"in social_src ,
'upgrade de vagas grava guardado pelo teto lido (estrutural)')
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET max_members = 'abc', treasury = 2000 WHERE id = ?",(club_id ,))
r =cd .post ('/clubs/%s/treasury/upgrade'%club_id ,json ={'kind':'slots'})
with get_db ()as conn :
    after =dict (conn .execute ("SELECT max_members FROM clubs WHERE id = ?",(club_id ,)).fetchone ())
check (r .status_code ==200 and after ['max_members']==60 ,
'upgrade cura teto em texto podre para 60 (HTTP %s %s)'%(r .status_code ,after ))

# --- 5. Código morto removido ---------------------------------------------------
engine_src =read ('core','engine.py')
check ('def apply_fide_rating_update('not in engine_src ,
'apply_fide_rating_update removido do core/engine.py')
check ('apply_fide_rating_update'not in read ('xadrez.py')
and 'apply_fide_rating_update'not in read ('blueprints','game.py')
and 'apply_fide_rating_update'not in read ('blueprints','user.py'),
'imports do código morto removidos dos 3 arquivos')
check (0.0 <elo_expected (400 ,600 )<1.0 ,'elo_expected (em uso) continua funcionando')
check ("_finite_float(r['pts'])"in social_src ,
'pontos de guerra do membro usam _finite_float (estrutural)')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')

print ()
if errors :
    print ('FALHOU: %d verificações'%len (errors ))
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 86: todas as verificações passaram.')
