"""Beta 84: OverflowError/infinito de dado corrompido não pode virar 500 nem loop.

Bugs reproduzidos antes da correção (auditoria da rodada da Beta 84):

1. `core/rating.py` — `calib1_results` com score inteiro gigante
   (400 dígitos) estourava OverflowError no `_safe_int(score*1000)/1000.0`
   da liquidação da 1ª calibração: HTTP 500 em loop, partida impossível
   de terminar. Agora `_safe_calib_score` saneia (válido: 0, 0.5, 1).
2. `core/engine.py` `get_bot_strength_profile(float('inf'))` ->
   OverflowError não tratado (o irmão `_pick_bot_move` já capturava).
3. `core/bot_identity.py` `classic_bot_country(float('inf'))` -> idem.
4. `core/analysis.py` — `_clamp`, `_finite_positive`, `_finite_clamp`,
   `_safe_count`, `expected_white(mate=inf)`, `overall_accuracy` e a
   alocação do refinamento faziam float()/int() sem OverflowError.
5. `core/db.py` `freeze_clocks_after_downtime` — heartbeat '1e999' vira
   inf sem exceção: downtime infinito somaria inf ao last_move_time de
   TODAS as partidas ativas no boot; inteiro gigante gravado derrubava
   o boot. Agora: não-finito ou downtime > 30 dias não congela nada.
6. Frontend (estrutural): selo cru em innerHTML (ranking online e
   cartão de bot), modo do desafio de clube cru, botão fechar sem
   aria-label, 4 frases ausentes dos dicionários (voltavam em PT) e
   replay/relógio do primeiro lance redesenhando com a aba escondida.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta86.db python3 tests/test_beta86_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .analysis import (# noqa: E402
_clamp ,_finite_clamp ,_finite_positive ,_safe_count ,expected_white ,
overall_accuracy ,
)
from core .bot_identity import classic_bot_country # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from core .db import get_db # noqa: E402
from core .engine import get_bot_strength_profile # noqa: E402
from core .security import limiter # noqa: E402

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-beta86-teste'
GIANT =10 **400 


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


    # Beta 155 (300#44): calibracao 1 removida do codigo; o cenario
    # antigo desta secao testava funcao morta atras de flag desligada.
    # --- 2/3. Perfil do bot e identidade com inf -------------------------------
check (get_bot_strength_profile (float ('inf'))['rating']==500 ,'perfil do bot com inf cai no piso 500')
check (get_bot_strength_profile (GIANT )['rating']==3000 ,'perfil do bot com inteiro gigante clampa em 3000')
check (classic_bot_country (float ('inf'))=='','identidade clássica com inf devolve neutro')
check (classic_bot_country (1 )!='','identidade clássica válida preservada')

# --- 4. Helpers da análise --------------------------------------------------
check (_clamp (GIANT ,0.0 ,1.0 )==0.0 ,'_clamp com inteiro gigante volta ao piso')
check (_finite_positive (GIANT ,2.0 )==2.0 ,'_finite_positive com gigante volta ao fallback')
check (_finite_clamp (GIANT ,0.0 ,100.0 ,5.0 )==5.0 ,'_finite_clamp com gigante volta ao fallback')
check (_safe_count (GIANT ,7 )==7 ,'_safe_count com gigante volta ao fallback')
check (expected_white (mate_white =float ('inf'))<100.0 ,'mate inf não estoura (trata como sem mate)')
check (overall_accuracy ([(GIANT ,1 ),(90.0 ,1.0 )])==90.0 ,'overall_accuracy ignora entrada gigante')

# --- 5. Freeze de relógios no boot -----------------------------------------
from core .db import freeze_clocks_after_downtime # noqa: E402

freeze84_lmt =time .time ()-7200 # Beta 89: epoch realista (a guarda nova só congela instante plausível)
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type, fen, history, turn, status, "
    "white_time, black_time, last_move_time, created_at) VALUES "
    "('freeze84', 'calib84', 'bot', 'calib84', 'white', 'bot', 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', "
    "'[]', 'w', 'active', 300, 300, ?, CURRENT_TIMESTAMP)",(freeze84_lmt ,))
    conn .execute ("INSERT OR REPLACE INTO server_state (key, value) VALUES ('last_heartbeat', '1e999')")
    conn .execute ("DELETE FROM server_state WHERE key = 'downtime_applied_for'")
check (freeze_clocks_after_downtime ()==0.0 ,"heartbeat '1e999' (inf) não congela relógios")
with get_db ()as conn :
    row =conn .execute ("SELECT last_move_time FROM games WHERE id = 'freeze84'").fetchone ()
    check (row ['last_move_time']==freeze84_lmt ,'last_move_time intacto após heartbeat inf')# Beta 89: epoch realista
    conn .execute ("INSERT OR REPLACE INTO server_state (key, value) VALUES ('last_heartbeat', ?)",
    ('9'*5000 ,))
    conn .execute ("DELETE FROM server_state WHERE key = 'downtime_applied_for'")
check (freeze_clocks_after_downtime ()==0.0 ,'heartbeat inteiro gigante (texto) não derruba o boot')
with get_db ()as conn :
    conn .execute ("INSERT OR REPLACE INTO server_state (key, value) VALUES ('last_heartbeat', ?)",
    (repr (time .time ()-3600 ),))
    conn .execute ("DELETE FROM server_state WHERE key = 'downtime_applied_for'")
frozen =freeze_clocks_after_downtime ()
with get_db ()as conn :
    row =conn .execute ("SELECT last_move_time FROM games WHERE id = 'freeze84'").fetchone ()
    check (3500 <frozen <3700 and freeze84_lmt +3500 <row ['last_move_time']<freeze84_lmt +3700 ,
    'downtime normal (~1h) segue congelando os relógios')# Beta 89: epoch realista

    # --- 6. Frontend (estrutural) ------------------------------------------------
html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6)
check ('escapeHtml(player.seal)'in html ,'selo do ranking online escapado no innerHTML')
check ("escapeHtml(seal)"in html ,'selo do cartão de bot escapado no innerHTML')
check ("escapeHtml(String(ch.mode || '').toUpperCase())"in html ,'modo do desafio de clube escapado no innerHTML')
check ('onclick="closeChallengeModal()" aria-label="Fechar"'in html ,
'botão fechar do desafio com aria-label')
for phrase in ('Confirmando o tempo do oponente…','Foto removida.',
'Resumo copiado para compartilhar.'):
    check (html .count ("'%s'"%phrase )>=6 ,'frase nos 6 idiomas: %s'%phrase [:30 ])
check ('if (document.hidden) return;  // Beta 84: aba escondida não avança a revisão'in html ,
'replay automático pausa com aba escondida')
check ('if (document.hidden) return;  // Beta 84: aba escondida não redesenha o cronômetro'in html ,
'tick do primeiro lance pausa com aba escondida')

# --- Versão -------------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v84')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta86')

print ()
if errors :
    print ('%d falhas'%len (errors ))
    sys .exit (1 )
print ('beta86 ok')
