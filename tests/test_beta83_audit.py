"""Beta 83: inteiro gigante em string não pode virar HTTP 500.

Bugs reproduzidos antes da correção:

1. `parse_bounded_integer` (core/security.py) fazia `int(value)` de
   string com mais de 4300 dígitos sem capturar o ValueError do limite
   do Python — HTTP 500 em ~30 endpoints (ex.: /missions/claim com
   mission_id gigante) em vez de 400 "inválido".
2. `parse_request_integer` (blueprints/game.py) tinha o mesmo defeito:
   POST /game/create com bot_number gigante -> 500 em vez de 400.
3. Aceite de desafio direto (`respond_direct_challenge`) lia o ritmo
   gravado com int() cru: time_control corrompido com inteiro de 400
   dígitos passava no int() e estourava OverflowError no float() do
   INSERT — 500 e convite nunca reivindicado. Agora passa por
   parse_time_control (faixa 10-7200/0-60) com fallback (180, 2),
   como o caminho de clube.
4. Frontend (estrutural): relógio de partida de 100 ms escrevia no DOM
   com a aba escondida; /missions era buscado por três funções com
   travas separadas (ou nenhuma), disparando 2-3 GETs simultâneos.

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
from core .security import limiter ,parse_bounded_integer # noqa: E402
from blueprints .game import parse_request_integer # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='Senha83Teste!'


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


BIG ='9'*5000 

# 1) Função: inteiro gigante em string volta None, nunca ValueError.
check (parse_bounded_integer (BIG ,1 ,100 )is None ,'parse_bounded_integer gigante -> None')
check (parse_bounded_integer ('-'+BIG ,1 ,100 )is None ,'parse_bounded_integer gigante negativo -> None')
check (parse_bounded_integer ('42',1 ,100 )==42 ,'parse_bounded_integer normal segue ok')
check (parse_bounded_integer (42 ,1 ,100 )==42 ,'parse_bounded_integer int segue ok')

# 2) Função: idem no parser de corpo do game.py.
check (parse_request_integer ({'x':BIG },'x',0 )is None ,'parse_request_integer gigante -> None')
check (parse_request_integer ({'x':'7'},'x',0 )==7 ,'parse_request_integer normal segue ok')

# 1b) HTTP: /missions/claim com mission_id gigante -> 400, não 500.
ca =register (client (),'Gigante83a')
r =ca .post ('/missions/claim',json ={'mission_id':BIG })
check (r .status_code ==400 ,f'/missions/claim gigante -> 400 (veio {r .status_code })')

# 2b) HTTP: /game/create com bot_number gigante -> 400, não 500.
r =ca .post ('/game/create',json ={'mode':'bot','color':'white',
'bot_number':BIG ,'bot_rating':500 })
check (r .status_code ==400 ,f'/game/create bot_number gigante -> 400 (veio {r .status_code })')

# 3) HTTP: aceite de desafio direto com ritmo corrompido gigante não
# estoura no float() — cai no ritmo padrão e cria a partida.
cb =register (client (),'Gigante83b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET google_sub = 'sub-' || username WHERE username IN ('Gigante83a', 'Gigante83b')")
    # Beta 159 (500#244): aceite de desafio direto exige amizade.
    conn .execute ("INSERT INTO friend_requests (sender, recipient, status) VALUES ('Gigante83a', 'Gigante83b', 'accepted')")
    cur =conn .execute (
    "INSERT INTO direct_challenges (sender, recipient, time_control) VALUES (?, ?, ?)",
    ('Gigante83a','Gigante83b','1'+'0'*400 +',2'))
    challenge_id =cur .lastrowid 
    conn .commit ()
r =cb .post ('/challenges/direct/respond',json ={'challenge_id':challenge_id ,'accept':True })
check (r .status_code ==200 ,f'aceite com ritmo gigante -> 200 (veio {r .status_code }: {r .get_data (as_text =True )[:120 ]})')
with get_db ()as conn :
    game =conn .execute (
    "SELECT time_initial, time_increment FROM games WHERE white_user IN ('Gigante83a','Gigante83b') "
    "AND black_user IN ('Gigante83a','Gigante83b') AND status = 'active'").fetchone ()
check (game is not None and game ['time_initial']==180 and game ['time_increment']==2 ,
'partida criada com ritmo padrão 180,2')

# 3b) Fluxo normal intacto: convite com ritmo válido usa o ritmo dele.
# (encerra a partida anterior — o aceite recusa quem já está em ativa)
with get_db ()as conn :
    conn .execute ("UPDATE games SET status = 'finished' WHERE status = 'active'")
    conn .commit ()
with get_db ()as conn :
    cur =conn .execute (
    "INSERT INTO direct_challenges (sender, recipient, time_control) VALUES (?, ?, '300,3')",
    ('Gigante83a','Gigante83b'))
    challenge_id2 =cur .lastrowid 
    conn .commit ()
r =cb .post ('/challenges/direct/respond',json ={'challenge_id':challenge_id2 ,'accept':True })
check (r .status_code ==200 ,f'aceite com ritmo válido -> 200 (veio {r .status_code })')
with get_db ()as conn :
    game2 =conn .execute (
    "SELECT time_initial, time_increment FROM games WHERE status = 'active' AND time_initial = 300").fetchone ()
check (game2 is not None and game2 ['time_increment']==3 ,'ritmo válido 300,3 preservado')

# 4) Estrutural frontend: relógio pula o DOM com aba escondida e as três
# buscas de /missions compartilham fetchMissionsData.
html =read ('templates','index.html','index.html')
check ('if (document.hidden || !clockEnabled) return 1000;'in html and 'advanceClocks();'in html ,# Beta 151: cadencia adaptativa
'relógio de 100 ms não escreve no DOM com aba escondida')
check (html .count ("fetch(`/missions?username=")==1 and 'function fetchMissionsData()'in html ,
'uma única busca compartilhada ao /missions')
check ('fetchMissionsData()'in html .split ('function loadMissions()')[1 ].split ('function ')[0 ],
'loadMissions usa a busca compartilhada')

# Versão.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta86')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v83')

print ('\n%d falhas'%len (errors ))
sys .exit (1 if errors else 0 )
