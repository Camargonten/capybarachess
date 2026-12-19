"""Beta 112 (revisão contínua 15 min): auditoria banco/sessões.

Correções provadas aqui (reproduzidas antes na sonda /tmp/probe112.py
sobre a base Beta 111):
1. MELHORIAS_300 #210: has_uci_format/has_valid_fen dizem o que
   conferem (UCI só formato — 'e2e2' passa; FEN formato+validade);
   nomes antigos seguem como apelidos.
2. #213: login não apaga expirados de todo mundo nem poda linha a
   linha — expirados só do próprio usuário, poda num DELETE só,
   teto de 12 mantido.
3. #214: establish emite o remember-token ANTES de mutar a sessão;
   falha na emissão deixa a sessão anterior intacta.
4. #215: predecessor de rotação é marcado (rotated_at); logout apaga
   predecessor marcado e poupa token normal vencendo em <=60 s.
5. #217: curas legadas de calibração viram migração única
   (schema_migrations); base sem marcador roda uma vez e marca.
6. #218: índice único pulado por duplicado legado avisa no log.
7. #219: tradutor PostgreSQL não reescreve dentro de literal nem
   comentário; código continua traduzindo (controles).
8. #220: tabela serial nova invalida o cache de tradução (INSERT
   ganha RETURNING) e o pool nunca devolve conexão sem checar.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta112.db python3 tests/test_beta112_audit.py
"""
import os ,sys ,logging ,threading 
from datetime import timedelta 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db ,init_db 
from core import auth_sessions as A 
from core .security import has_uci_format ,has_valid_fen ,validate_uci_move ,validate_fen 
from core .db_postgres import translate_sql ,PostgresPool 
import core .db_postgres as PG 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js'),'SW v112')

# --- #210 nomes honestos ---------------------------------------------------
check (has_uci_format ('e2e4')and has_uci_format ('a7a8q'),'#210 UCI formato válido (controle)')
check (has_uci_format ('e2e2')is True ,'#210 UCI só formato: e2e2 passa (legalidade é do tabuleiro)')
check (has_uci_format ('z9z9')is False and has_uci_format (None )is False ,'#210 UCI formato inválido recusado')
check (has_valid_fen ('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'),'#210 FEN inicial válida (controle)')
check (has_valid_fen ('8/8/8/8/8/8/8/8 w - - 0 1')is False ,'#210 FEN sem reis inválida')
check (validate_uci_move is has_uci_format and validate_fen is has_valid_fen ,'#210 apelidos de compatibilidade')

# --- #213/#215 sessões ------------------------------------------------------
with get_db ()as c :
    for u in ('ana112','bia112'):
        c .execute ("INSERT INTO users (username,password) VALUES (?,?)",(u ,'pbkdf2:x'))
    c .execute ("INSERT INTO auth_sessions (token_hash,username,created_at,expires_at,last_used_at) VALUES ('oldbia112','bia112','2020-01-01 00:00:00','2020-01-02 00:00:00','2020-01-01 00:00:00')")
    c .execute ("INSERT INTO auth_sessions (token_hash,username,created_at,expires_at,last_used_at) VALUES ('oldana112','ana112','2020-01-01 00:00:00','2020-01-02 00:00:00','2020-01-01 00:00:00')")
    for i in range (15 ):
        c .execute ("INSERT INTO auth_sessions (token_hash,username,created_at,expires_at,last_used_at) VALUES (?,?, '2026-01-01 00:00:00','2030-01-01 00:00:00','2026-01-01 00:00:00')",(f'h112_{i :02d}','ana112'))
tok =A .issue_remember_token ('ana112')
with get_db ()as c :
    check (c .execute ("SELECT COUNT(*) n FROM auth_sessions WHERE token_hash='oldbia112'").fetchone ()['n']==1 ,
    '#213 expirado de outra usuária não é apagado no login alheio')
    check (c .execute ("SELECT COUNT(*) n FROM auth_sessions WHERE token_hash='oldana112'").fetchone ()['n']==0 ,
    '#213 expirado próprio é apagado (controle)')
    check (c .execute ("SELECT COUNT(*) n FROM auth_sessions WHERE username='ana112'").fetchone ()['n']==12 ,
    '#213 teto de 12 mantido após poda em lote')
check (A .authenticate_remember_token (tok )=='ana112','#213 token novo autentica (controle)')

# predecessor marcado vs token normal vencendo logo
soon =A ._stamp (A ._now ()+timedelta (seconds =30 ))
with get_db ()as c :
    c .execute ("INSERT INTO auth_sessions (token_hash,username,created_at,expires_at,last_used_at) VALUES ('normal112','ana112','2026-01-01 00:00:00',?,'2026-01-01 00:00:00')",(soon ,))
A .rotate_remember_token (tok )
with get_db ()as c :
    row =c .execute ("SELECT rotated_at, expires_at FROM auth_sessions WHERE token_hash=?",(A ._hash (tok ),)).fetchone ()
check (row ['rotated_at']is not None ,'#215 rotação marca rotated_at')
check (row ['expires_at']<=A ._stamp (A ._now ()+timedelta (seconds =61 )),'#215 graça de 60 s mantida')
A .revoke_rotated_predecessors ('ana112')
with get_db ()as c :
    check (c .execute ("SELECT COUNT(*) n FROM auth_sessions WHERE token_hash=?",(A ._hash (tok ),)).fetchone ()['n']==0 ,
    '#215 logout apaga predecessor marcado')
    check (c .execute ("SELECT COUNT(*) n FROM auth_sessions WHERE token_hash='normal112'").fetchone ()['n']==1 ,
    '#215 token normal vencendo em 30 s sobrevive ao logout de outro aparelho')

    # --- #214 sessão intacta se emissão falhar ---------------------------------
with app .test_request_context ('/'):
    from flask import session 
    session ['marcador']='anon'
    orig =A .issue_remember_token 
    A .issue_remember_token =lambda u ,**kw :(_ for _ in ()).throw (RuntimeError ('falha token'))
    try :
        A .establish_authenticated_session ('ana112')
        raised =False 
    except RuntimeError :
        raised =True 
    A .issue_remember_token =orig 
    check (raised and dict (session )=={'marcador':'anon'},
    '#214 falha ao emitir token não muta a sessão')
    A .establish_authenticated_session ('ana112',fresh_authentication =True )
    check (session .get ('username')=='ana112'and 'auth_time'in session ,
    '#214 establish normal segue funcionando (controle)')

    # --- #219 tradutor ----------------------------------------------------------
check (translate_sql ("SELECT 'CURRENT_TIMESTAMP' AS x, ? AS y").sql ==
"SELECT 'CURRENT_TIMESTAMP' AS x, %s AS y",'#219 literal CURRENT_TIMESTAMP intacto')
check (translate_sql ("SELECT 'MIN(1, 2) COLLATE NOCASE' AS x").sql ==
"SELECT 'MIN(1, 2) COLLATE NOCASE' AS x",'#219 literal MIN/COLLATE intacto')
check ('?'not in translate_sql ("SELECT * FROM t -- pergunta ?\nWHERE a = ?").sql .replace ('%s',''),
'#219 ? em comentário não vira parâmetro')
check (translate_sql ("SELECT /* CURRENT_TIMESTAMP ? */ ?").sql .strip ()=='SELECT   %s',
'#219 comentário de bloco removido sem traduzir dentro')
check (translate_sql ("SELECT 'a--b /* c */' AS x").sql =="SELECT 'a--b /* c */' AS x",
'#219 marcador de comentário dentro de literal preservado')
check ("to_char(timezone('utc', now())"in translate_sql ("SELECT CURRENT_TIMESTAMP").sql ,
'#219 CURRENT_TIMESTAMP de código traduz (controle)')
check ('LEAST(1, 2)'in translate_sql ("SELECT MIN(1, 2)").sql ,'#219 MIN escalar de código traduz (controle)')
check ("interval '2 minute'"in translate_sql (
"SELECT * FROM t WHERE created_at >= datetime('now', '-2 minutes')").sql ,
'#219 datetime(now) traduz (controle)')
check ('LOWER(username) = LOWER(%s)'in translate_sql (
"SELECT * FROM users WHERE username = ? COLLATE NOCASE").sql ,
'#219 COLLATE de código traduz (controle)')
check ("ESCAPE '\\'"in translate_sql (
"SELECT * FROM users WHERE username LIKE ? ESCAPE '\\' COLLATE NOCASE").sql ,
'#219 LIKE/ESCAPE traduz (controle)')

# --- #220 cache serial + pool ----------------------------------------------
check ('RETURNING'not in translate_sql ("INSERT INTO tabela112 (nome) VALUES (?)").sql ,
'#220 insert antes do create sem RETURNING (base)')
translate_sql ("CREATE TABLE tabela112 (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT)")
check ('RETURNING id'in translate_sql ("INSERT INTO tabela112 (nome) VALUES (?)").sql ,
'#220 insert depois do create ganha RETURNING (cache invalidado)')

class _Cur :
    def __enter__ (self ):return self 
    def __exit__ (self ,*a ):return False 
    def execute (self ,sql ):pass 
class _Raw :
    def __init__ (self ,closed ):self .closed =closed ;self .status =1 
    def cursor (self ):
        if self .closed :raise Exception ('dead')
        return _Cur ()
    def rollback (self ):pass 
class _FakePool :
    def __init__ (self ,raws ):self .raws =list (raws );self .closed_count =0 
    def getconn (self ):return self .raws .pop (0 )
    def putconn (self ,raw ,close =False ):
        if close :self .closed_count +=1 
def _pool (raws ):
    p =PostgresPool .__new__ (PostgresPool )
    p ._pool =_FakePool (raws );p ._last_used ={}
    p ._slots =threading .BoundedSemaphore (6 )
    return p 
try :
    _pool ([_Raw (1 )]*12 ).acquire ();raised =False 
except Exception :
    raised =True 
check (raised ,'#220 pool só com mortas levanta em vez de devolver morta')
p =_pool ([_Raw (1 ),_Raw (1 ),_Raw (1 ),_Raw (1 ),_Raw (0 )])
conn =p .acquire ()
check (conn ._raw .closed ==0 and p ._pool .closed_count ==4 ,
'#220 5ª conexão viva entregue após descartar 4 mortas (controle)')

# --- #217 migração única + #218 log -----------------------------------------
with get_db ()as c :
    c .execute ("DELETE FROM schema_migrations WHERE version='beta112_calibration_curas_v1'")
    c .execute ("INSERT INTO users (username,password,rating,calibrated,calib_base_rating) VALUES ('legado112','x',700,0,0)")
init_db ()
with get_db ()as c :
    row =c .execute ("SELECT calibrated, calib_base_rating FROM users WHERE username='legado112'").fetchone ()
    marker =c .execute ("SELECT 1 FROM schema_migrations WHERE version='beta112_calibration_curas_v1'").fetchone ()
check (row ['calibrated']==1 and row ['calib_base_rating']==700 and marker ,
'#217 base sem marcador roda a cura uma vez e marca')
with get_db ()as c :
    c .execute ("UPDATE users SET calibrated=0 WHERE username='legado112'")
init_db ()
with get_db ()as c :
    row =c .execute ("SELECT calibrated FROM users WHERE username='legado112'").fetchone ()
check (row ['calibrated']==0 ,'#217 com marcador, boot não repete a varredura legada')

records =[]
class _H (logging .Handler ):
    def emit (self ,r ):records .append (r .getMessage ())
logging .getLogger ('capybara_db').addHandler (_H ())
logging .getLogger ('capybara_db').setLevel (logging .WARNING )
with get_db ()as c :
    c .execute ('DROP INDEX IF EXISTS users_username_lower_unique')
    c .execute ("INSERT INTO users (username,password) VALUES ('ANA112','pbkdf2:x')")
init_db ()
check (any ('users_username_lower_unique'in m for m in records ),
'#218 índice pulado por duplicado avisa no log do boot')

print ('FALHAS:',len (errors ))
sys .exit (1 if errors else 0 )
