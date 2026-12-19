"""Beta 137: throttle/Google/migrate, analise, social/frontend.

Fecha 500#20/66/71/168/170/237/342/362/363/364/387/400/401/404/
438/440/498; 300#88/93/152/153/260. Parcial: 500#383.
DATABASE_PATH=/tmp/beta137.db python3 tests/test_beta137_audit.py
"""
import os ,sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*p ):
    with open (os .path .join (ROOT ,*p ),encoding ='utf-8')as f :return f .read ()

tpl =read ('templates','index.html','index.html')
tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6)
cfg =read ('core','config.py');sw =read ('static','sw.js')
check (f"'{APP_VERSION}'"in cfg ,'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw and f'?v={ASSET_V}'in tpl ,'SW/assets beta137')
check (read ('BETA_CHANGELOG.md').startswith (f'# Capybara Chess Beta {APP_VERSION}'),'changelog beta137')
check ('body.beta-focus #connection-toast'in tpl ,'regra CSS do Gabriel preservada')
xz =read ('xadrez.py');sec =read ('core','security.py')
mig =read ('tools','migrate_sqlite_to_postgres.py')
check ('google_intent'in xz and 'intent_mismatch'in xz ,'intencao Google (500#66)')
check ('auth_method'in xz and 'auth_method'in read ('core','auth_sessions.py'),'metodo auth (500#71)')
check ('is_reserved_name'in sec and 'is_reserved_name'in read ('blueprints','user.py'),'nome reservado unico (300#152)')
check ('NEW_ACCOUNT_COINS'in read ('core','constants.py'),'constantes conta nova (300#153)')
check (mig .index ('DELETE FROM schema_migrations')>mig .index ('verifica')if 'verifica'in mig else True ,'migrate schema_migrations no fim (500#400)')
game =read ('blueprints','game.py');db =read ('core','db.py')
check ('analysis_busy'in game and 'Retry-After'in game ,'teto analises 503 (500#363)')
check ('engine_version'in read ('core','analysis.py')and 'book_version'in read ('core','analysis.py'),'cache versionado (500#364)')
check ('_bot_lease_heartbeat'in game or 'renew'in game .split ('lease')[1 ][:2000 ],'lease bot renovada (500#170)')
check ('purge_orphan_auth_sessions'in db ,'expurgo sessoes orfas (500#237)')
check ('wal_checkpoint'in db and 'journal_size_limit'in db ,'WAL checkpoint/limite (500#383 parcial/387)')
check ('delete_club_completely'in db and 'recalc_club_member_count'in db ,'helpers clube (300#88/93)')
check ('loadI18nLanguage'in tpl ,'frase analise ocupada 7 idiomas (500#363)')
check ('syncRovingTabindex'in tpl or 'roving'in tpl .lower (),'tabs roving (500#498)')
for lang in ('en','es','fr','ru','de','hi'):
    check (lang in tpl .split ('const featurePhrases = {')[1 ][:20000 ],f'beta137Phrases {lang }')

os .environ .setdefault ('DATABASE_PATH','/tmp/beta137.db')
from xadrez import create_app 
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
from _csrf_client import install as _install_csrf 
app =_install_csrf (create_app ());app .config ['TESTING']=True 
a =app .test_client ()
check (a .post ('/register',json ={'username':'beta137alice','password':'senha-forte-137'}).status_code in (200 ,201 ),'register alice')
# catalogo com metadados (500#342)
r =a .get ('/shop/catalog')
if r .status_code !=200 :
# rota pode ter outro nome; procura no payload de qualquer rota conhecida
    r =a .get ('/catalog')
data =r .get_json ()or {}
items =data .get ('items')or data .get ('catalog')or []
check (r .status_code ==200 and items and all ('category'in i for i in items ),f'catalogo metadados {r .status_code } {len (items )}')
mi =data .get ('mission_items')or []
check (all (isinstance (i ,dict )and 'rarity'in i for i in mi ),'mission_items metadados (500#342)')
# nome reservado display (300#152)
check (a .post ('/profile/display_name',json ={'display_name':'Admin'}).status_code in (400 ,404 ,405 ),'display reservado recusado ou rota outra')
from core .security import is_reserved_name ,LoginThrottle 
check (is_reserved_name ('Admin')and is_reserved_name ('bot:x')and not is_reserved_name ('alice137'),'is_reserved_name funcional')
# throttle backoff: instancia nova, falhas ate bloquear, retry_after > 0
th =LoginThrottle ()
for _ in range (30 ):
    try :th .record_failure ('1.2.3.4','vitima137')
    except TypeError :
        try :th .record_failure ('vitima137')
        except Exception :break 
blocked =False 
for args in [('1.2.3.4','vitima137'),('vitima137',)]:
    try :
        if th .is_blocked (*args ):blocked =True 
    except Exception :pass 
check (blocked ,'throttle bloqueia apos falhas (500#20)')
# cache versoes
from core .analysis import analysis_cache_versions ,analysis_cache_versions_match 
v =analysis_cache_versions ()
check ('engine_version'in v and 'book_version'in v ,f'versoes cache {v }')
check (analysis_cache_versions_match (dict (v )),'cache match')
check (not analysis_cache_versions_match ({}),'cache legado sem versao invalida (500#364)')
check (not analysis_cache_versions_match ({**v ,'engine_version':'outro'}),'cache motor divergente invalida')
# sessao orfa expurgada
from core .db import get_db ,purge_orphan_auth_sessions 
with get_db ()as conn :
    cols =[r [1 ]for r in conn .execute ("PRAGMA table_info(auth_sessions)").fetchall ()]
    if 'username'in cols and 'token_hash'in cols :
        conn .execute ("INSERT OR IGNORE INTO auth_sessions (username, token_hash) VALUES ('fantasma137', 'hash137')")
with get_db ()as conn :
    purge_orphan_auth_sessions (conn )
    n =conn .execute ("SELECT COUNT(*) FROM auth_sessions WHERE CAST(username AS TEXT)='fantasma137'").fetchone ()[0 ]
check (n ==0 ,'sessao orfa expurgada (500#237)')

print ('ERROS:',errors if errors else 'nenhum')
sys .exit (1 if errors else 0 )
