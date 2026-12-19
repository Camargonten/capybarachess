"""Beta 58: tradutor PostgreSQL incompleto (busca de jogadores quebraria).

Bug latente reproduzido em `translate_sql` (sem precisar de um PostgreSQL
de verdade): a busca de jogadores usa
``username LIKE ? ESCAPE '\\' COLLATE NOCASE``. O tradutor só conhecia a
forma de igualdade (``coluna = ? COLLATE NOCASE``); a forma com LIKE
passava intacta e o PostgreSQL responderia "collation nocase does not
exist" — HTTP 500 na busca assim que a DATABASE_URL for configurada
(mesma classe do bug de julianday da Beta 54). O LIKE do SQLite também é
case-insensitive para ASCII por padrão, então só remover o COLLATE já
mudaria o comportamento; a tradução correta é LOWER() dos dois lados,
mantendo o ESCAPE.

Correção: padrão dedicado para LIKE com COLLATE NOCASE (com ou sem
ESCAPE) virando ``LOWER(col) LIKE LOWER(?) ESCAPE '\\'``. De quebra, o
MAX escalar de dois argumentos (simétrico ao MIN que já era traduzido)
passa a virar GREATEST; agregados MAX(coluna) ficam intactos.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta58.db python3 tests/test_beta58_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db_postgres import translate_sql # noqa: E402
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
PASSWORD ='Senha58!forte'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


    # --- A: tradução do LIKE com COLLATE NOCASE ---------------------------------
sql_busca =(
"SELECT u.id FROM users u WHERE u.username != ? AND "
"(u.username LIKE ? ESCAPE '\\' COLLATE NOCASE "
"OR u.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE)"
)
traduzido =translate_sql (sql_busca ).sql 
check ('COLLATE'not in traduzido .upper (),
f'A1: sem COLLATE residual na busca (traduzido={traduzido [:90 ]}...)')
check (traduzido .count ('LOWER(')==4 ,
f'A2: LOWER() dos dois lados nas duas colunas ({traduzido .count ("LOWER(")})')
check ("ESCAPE '\\'"in traduzido ,'A3: ESCAPE preservado na tradução')

traduzido_sem_escape =translate_sql (
"SELECT * FROM users WHERE username LIKE ? COLLATE NOCASE").sql 
check ('COLLATE'not in traduzido_sem_escape .upper ()
and 'LOWER(username) LIKE LOWER(%s)'in traduzido_sem_escape ,
f'A4: LIKE COLLATE sem ESCAPE também traduz ({traduzido_sem_escape })')

# Igualdade com COLLATE continua como antes.
traduzido_eq =translate_sql (
"SELECT id FROM users WHERE username = ? COLLATE NOCASE").sql 
check ('LOWER(username) = LOWER(%s)'in traduzido_eq ,
f'A5: igualdade COLLATE NOCASE intacta ({traduzido_eq })')

# --- B: MAX escalar simétrico ao MIN ----------------------------------------
traduzido_max =translate_sql (
"UPDATE classic_profiles SET calib2_games = MAX(games_played, 5) WHERE games_played > 0").sql 
check ('GREATEST(games_played, 5)'in traduzido_max ,
f'B1: MAX escalar vira GREATEST ({traduzido_max })')
traduzido_agg =translate_sql (
"SELECT MIN(rating) AS low, MAX(rating) AS high FROM classic_bots").sql 
check ('MAX(rating)'in traduzido_agg and 'MIN(rating)'in traduzido_agg ,
f'B2: agregados MIN/MAX de um argumento intactos ({traduzido_agg })')
traduzido_min =translate_sql (
"UPDATE classic_profiles SET calib2_games = MIN(games_played, 5)").sql 
check ('LEAST(games_played, 5)'in traduzido_min ,
f'B3: MIN escalar continua LEAST ({traduzido_min })')

# --- C: a consulta real da busca usa a forma traduzida -----------------------
social =read ('blueprints','social.py')
check ("LIKE ? ESCAPE"in social and "COLLATE NOCASE"in social ,
'C1: busca de jogadores usa LIKE ... COLLATE NOCASE (forma coberta)')

# --- D: busca funciona no SQLite (comportamento preservado) -----------------
buscador =client ()
assert buscador .post ('/register',json ={'username':'busca58','password':PASSWORD }).status_code ==200 
alvo =client ()
assert alvo .post ('/register',json ={'username':'Alvo58','password':PASSWORD }).status_code ==200 
limiter ._requests .clear ()
r =buscador .get ('/users/search?query=alv')
p =r .get_json ()or {}
nomes =[u .get ('username')for u in p .get ('users',[])]
check (r .status_code ==200 and 'Alvo58'in nomes ,
f'D1: busca por prefixo acha o jogador sem respeitar caixa (status={r .status_code }, achou={nomes })')

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v283')
check (f'?v={ASSET_V}'in read ('templates','index.html','index.html'),f'assets ?v={ASSET_V}')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 58 OK')
