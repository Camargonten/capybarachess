"""Beta 85: texto/infinito corrompido em colunas inteiras não pode virar 500.

Bugs reproduzidos antes da correção (auditoria da rodada da Beta 85):

1. `core/rating.py` — `calibration_games` em TEXTO ('abc') derrubava a
   liquidação da 1ª calibração com TypeError no `>=`: 500 em loop a cada
   fim de partida de bot oficial. Agora saneia e cura a linha podre.
2. `blueprints/user.py` `/classic/matchmake` — rating de bot em texto
   fazia MAX(rating) devolver texto e a comparação estourar TypeError.
3. `blueprints/user.py` `/missions` — `mission_awards.mission_id` em
   texto derrubava as comparações `>=` (tela de missões em 500).
4. `blueprints/social.py` — SUM de guerra corrompido virava Infinity:
   troféu pago ao clube errado e JSON inválido. Agora `_finite_float`.
5. `_safe_int` (5 cópias) deixava inteiro gigante passar e ele estourava
   OverflowError no float() das liquidações; `expected_score` e
   `elo_expected` idem. Agora magnitude absurda volta ao padrão.
6. Frontend (estrutural): toast de conexão sem tradução, botão vazio do
   tutorial, poll de amigos com rejeição sem tratamento, onclick com
   escapeHtml em string JS, botões × sem aria-label e 11 frases que
   voltavam em português nos outros idiomas.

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
from core .rating import _safe_int as rating_safe_int ,compute_update ,expected_score # noqa: E402
from core .security import limiter # noqa: E402
from blueprints .user import _safe_int as user_safe_int # noqa: E402
from blueprints .social import _club_war_scores ,_finite_float ,_safe_int as social_safe_int # noqa: E402
from blueprints .game import _safe_int as game_safe_int # noqa: E402
from core .auth_sessions import _safe_int as session_safe_int # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='senha-teste-85'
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
    # --- 2. Matchmake com rating de bot em texto --------------------------------
c =client ()
register (c ,'match85')
r =c .post ('/classic/matchmake',json ={'mode':'blitz'})
check (r .status_code ==200 ,'matchmake inicial cria perfil/bots (HTTP %s)'%r .status_code )
with get_db ()as conn :
    conn .execute ("UPDATE classic_bots SET rating = 'abc' WHERE username = 'match85' AND mode = 'blitz' AND bot_number = 1")
    conn .execute ("UPDATE classic_profiles SET rating = 2900 WHERE username = 'match85' AND mode = 'blitz'")
r =c .post ('/classic/matchmake',json ={'mode':'blitz','min_offset':0 ,'max_offset':10 })
check (r .status_code in (200 ,404 ),# Beta 92: CAST no span — sem bot na janela estreita, 404 tratável (nunca 500)
'matchmake fora da janela com bot podre não derruba (HTTP %s)'%r .status_code )

# --- 3. Missões com mission_id em texto --------------------------------------
with get_db ()as conn :
    conn .execute ("INSERT INTO mission_awards (username, mission_id) VALUES ('match85', 'abc')")
r =c .get ('/missions')
check (r .status_code ==200 ,'GET /missions com mission_id texto responde 200 (HTTP %s)'%r .status_code )

# --- 4. Placar de guerra finito ----------------------------------------------
check (_finite_float (float ('inf'))==0.0 and _finite_float ('1e999')==0.0 
and _finite_float (2.5 )==2.5 and _finite_float (None )==0.0 ,
'_finite_float saneia inf/texto e preserva valor válido')
with get_db ()as conn :
    conn .execute (
    "INSERT INTO club_war_games (war_id, game_id, points_a, points_b, white_user, black_user, winner) "
    "VALUES (999001, 'war85', ?, 1.0, 'match85', 'calib85', 'white')",('9'*5000 ,))
    score_a ,score_b ,scored =_club_war_scores (conn ,999001 )
    check (score_a ==0.0 and score_b ==1.0 and scored ==1 ,
    'placar de guerra com SUM infinito volta a 0.0 (%s x %s)'%(score_a ,score_b ))
check ("'season_points': max(0.0, _finite_float(season))"in read ('blueprints','social.py'),# Beta 118: piso 0
'season_points do clube usa _finite_float (sem Infinity no JSON)')

# --- 5. _safe_int gigante nas 5 cópias + helpers ------------------------------
for name ,fn in [('rating',rating_safe_int ),('user',user_safe_int ),('social',social_safe_int ),
('game',game_safe_int ),('auth_sessions',session_safe_int )]:
    check (fn (GIANT ,7 )==7 and fn ('abc',7 )==7 and fn (123 ,7 )==123 and fn (-5 ,7 )==-5 ,
    '_safe_int de %s saneia gigante/texto e preserva válidos'%name )
check (rating_safe_int (10 **15 ,7 )==10 **15 and rating_safe_int (10 **15 +1 ,7 )==7 ,
'limite do _safe_int é 10^15')
check (0.0 <expected_score (400 ,GIANT )<1.0 and 0.0 <expected_score (GIANT ,400 )<1.0 ,
'expected_score com gigante não estoura')
upd =compute_update (GIANT ,400 ,10 ,GIANT ,1.0 )
check (upd ['new_rating']==410 ,'compute_update com rating/oponente gigantes conclui (delta %s)'%upd ['delta'])
check (0.0 <elo_expected (GIANT ,400 )<1.0 and 0.0 <elo_expected ('abc',400 )<1.0 ,
'elo_expected com gigante/texto não estoura')

# --- 6. Frontend (estrutural) -------------------------------------------------
index =read ('templates','index.html','index.html')
index =__import__ ('i18n_fonte').com_dicionarios (index )# Beta 293 (item 6)
check ("toast.innerText = localizeStaticPhrase(message);"in index ,
'toast de conexão traduz pelo idioma escolhido')
check ('<button id="guide-next" type="button" onclick="nextTutorialStep()">Próximo</button>'in index
and 'id="tutorial-screen"'not in index ,# Ciclo 4: tela morta removida, guia e o #guide-tour
'botão do guia tem texto (não é barra vazia)')
check (index .count ("loadFriendActiveGames().catch(() => {})")==3 ,# Beta 294: +aba Amigos
'poll de amigos sem rejeição sem tratamento nos 3 intervalos')
check ("enterClubGame('${inlineArg(entry.game_id)}')"in index 
and "openGameReplay('${inlineArg(gameRecord.game_id)}')"in index ,
'onclick de partida usa inlineArg (encodeURIComponent + aspa simples, Beta 113)')
check (f"emptyStateHtml('/static/empty/empty_dormindo.svg?v={ASSET_V}', 'Nenhuma notificação nova.'"in index
and 'escapeHtml(label)'in index ,
'estado vazio de notificações traduzido (emptyStateHtml localiza)')
check ('aria-label="${escapeHtml(localizeStaticPhrase(\'Excluir mensagem\'))}"'in index 
and 'aria-label="${escapeHtml(localizeStaticPhrase(\'Fechar enquete\'))}"'in index 
and 'aria-label="${escapeHtml(localizeStaticPhrase(b.name))}"'in index ,# Beta 118: brasao localizado
'botões só-ícone de clube com aria-label')
for phrase in ['Modo offline ativo.','Modo offline ativo. O servidor online não está disponível.',
'PGN copiado!','Proposta de empate recusada.','Não foi possível trocar a senha.',
'Não foi possível remover a foto.','Nenhuma notificação nova.','Exclusivo de missão',
'Continuar o guia','Excluir mensagem','Fechar enquete']:
    check (index .count ("'%s':"%phrase )>=6 ,'frase nos 6 idiomas: %s'%phrase [:44 ])

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v85')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta86')

if errors :
    print ('\n%d FALHA(S):'%len (errors ))
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('\nbeta86 ok')
