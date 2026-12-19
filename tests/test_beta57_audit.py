"""Beta 57: corrida entre o poll /state e os fins de partida com trava por jogo.

Bug profundo: os encerramentos (/resign, /claim_draw, /draw_offer,
/claim_timeout, /move, takeback) tomam a trava por recurso
``game:{id}`` (advisory lock no PostgreSQL), mas o poll /state NÃO toma
trava nenhuma — ele liquida timeout/resgate/aborto com UPDATEs guardados
(Betas 53/54). No PostgreSQL (READ COMMITTED), um poll do adversário pode
liquidar o timeout ENTRE a leitura e o UPDATE de um /resign simultâneo:
o UPDATE antigo do resign (``WHERE id = ?``, sem guarda de status)
sobrescrevia o fim já liquidado e pagava moedas para os DOIS vencedores
— o do timeout e o da desistência — deixando ``winner`` da desistência
com rating liquidado pelo timeout. Reproduzido na sequência exata de
SQL (resign lê 'active' -> /state liquida o timeout -> UPDATE antigo do
resign sobrescreve e paga de novo). No SQLite o BEGIN IMMEDIATE serializa
e o bug não aparece por HTTP.

Correção (mesmo padrão da Beta 54): todo UPDATE que encerra/altera a
partida e dispara liquidação passa a exigir ``status = 'active'`` (e,
onde a leitura já existe, ``last_move_time`` conferido), com ``rowcount``
conferido: se outra requisição já encerrou, nada liquida de novo e a
resposta relê o estado verdadeiro do banco.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta57.db python3 tests/test_beta57_audit.py
"""
import os 
import sys 
import time 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from blueprints .game import award_pvp_coins # noqa: E402
from core .db import get_db # noqa: E402
from core .rating import settle_pvp_ratings # noqa: E402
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
PASSWORD ='senha-beta57'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (name ):
    c =client ()
    assert c .post ('/register',json ={'username':name ,'password':PASSWORD }).status_code ==200 
    with get_db ()as conn :
        conn .execute (
        "UPDATE users SET google_sub = ?, google_email = ? WHERE username = ?",
        (f'sub-{name }',f'{name }@example.com',name ))
    return c 


HISTORY_10 ='[{"uci": "e2e4", "san": "e2e4", "turn": "w"}, {"uci": "e7e5", "san": "e7e5", "turn": "b"}, {"uci": "g1f3", "san": "g1f3", "turn": "w"}, {"uci": "b8c6", "san": "b8c6", "turn": "b"}, {"uci": "f1b5", "san": "f1b5", "turn": "w"}, {"uci": "a7a6", "san": "a7a6", "turn": "b"}, {"uci": "b5a4", "san": "b5a4", "turn": "w"}, {"uci": "g8f6", "san": "g8f6", "turn": "b"}, {"uci": "e1g1", "san": "e1g1", "turn": "w"}, {"uci": "f8e7", "san": "f8e7", "turn": "b"}]'# Beta 72: moedas PvP so pagam com >=10 meios-lances


def insert_pvp_game (game_id ,white ,black ,last_move_time ):
# Beta 135: FEN abaixo e o que o historico legal de 10 meios-lances alcanca.
    with get_db ()as conn :
        conn .execute ("""
            INSERT INTO games (
                id, white_user, black_user, creator_user, creator_color, game_type,
                time_initial, time_increment, white_time, black_time, last_move_time,
                fen, history, turn, status, rated
            ) VALUES (?, ?, ?, ?, 'white', 'pvp', 180, 2, 180, 180, ?,
                      'r1bqk2r/1pppbppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 w kq - 4 6',                      ?, 'w', 'active', 1)
        """,(game_id ,white ,black ,white ,last_move_time ,HISTORY_10 ))


alice =register ('alice57')
register ('bob57')

# --- A) Reprodução da sequência antiga (SQL exato pré-Beta 57) -------------
insert_pvp_game ('beta57-race','alice57','bob57',time .time ()-200 )
with get_db ()as conn :
# 1) /resign lê a partida ativa e decide winner='white' (bob desiste).
    row =conn .execute ("SELECT status, winner FROM games WHERE id = 'beta57-race'").fetchone ()
    check (row ['status']=='active','A0: resign lê partida ativa')
    # 2) No meio, o poll /state do bob liquida o timeout das brancas
    #    (UPDATE guardado da Beta 54) e paga o vencedor do tempo.
    claimed =conn .execute (
    "UPDATE games SET status = 'timeout', winner = 'black', "
    "termination_reason = 'Tempo esgotado!', white_time = 0, "
    "updated_at = CURRENT_TIMESTAMP "
    "WHERE id = 'beta57-race' AND status = 'active' AND last_move_time = ?",
    (row ['last_move_time']if 'last_move_time'in row .keys ()else time .time ()-200 ,))
    # last_move_time lido acima pode não vir no SELECT parcial; relê exato:
    if claimed .rowcount !=1 :
        lmt =conn .execute ("SELECT last_move_time FROM games WHERE id = 'beta57-race'").fetchone ()['last_move_time']
        claimed =conn .execute (
        "UPDATE games SET status = 'timeout', winner = 'black', "
        "termination_reason = 'Tempo esgotado!', white_time = 0, "
        "updated_at = CURRENT_TIMESTAMP "
        "WHERE id = 'beta57-race' AND status = 'active' AND last_move_time = ?",
        (lmt ,))
    check (claimed .rowcount ==1 ,'A1: /state liquida o timeout (UPDATE guardado casa)')
    settle_pvp_ratings (conn ,'beta57-race','alice57','bob57','black')
    award_pvp_coins (conn ,'beta57-race','alice57','bob57','black',180 ,2 ,'bob57')
    # 3) UPDATE antigo do /resign (sem guarda de status) sobrescrevia o fim
    #    e o award pagava o outro vencedor também.
    old_resign =conn .execute (
    "UPDATE games SET status = 'resigned', winner = 'white', "
    "termination_reason = 'Vitória das Brancas por desistência de bob57.', "
    "updated_at = CURRENT_TIMESTAMP WHERE id = 'beta57-race'")
    award_pvp_coins (conn ,'beta57-race','alice57','bob57','white',180 ,2 ,'alice57')
    check (old_resign .rowcount ==1 ,
    'A2: UPDATE antigo do resign sobrescrevia o timeout já liquidado')
    awards =conn .execute (
    "SELECT username, amount FROM game_coin_awards WHERE game_id = 'beta57-race' ORDER BY username"
    ).fetchall ()
    paid ={r ['username']:r ['amount']for r in awards }
    final =conn .execute ("SELECT status, winner FROM games WHERE id = 'beta57-race'").fetchone ()
    alice_rating =conn .execute ("SELECT rating FROM users WHERE username = 'alice57'").fetchone ()['rating']
    check (paid .get ('alice57',0 )>0 and paid .get ('bob57',0 )>0 ,
    f'A3: bug reproduzido — os dois vencedores receberam moedas ({paid })')
    check (final ['status']=='resigned'and final ['winner']=='white'and alice_rating <400 ,
    f'A4: winner final = desistência, mas rating liquidou o timeout ({alice_rating })')

    # --- B) Guardas estruturais da correção ------------------------------------
src =read ('blueprints','game.py')


def region (start_marker ,end_marker ):
    i =src .index (start_marker )
    j =src .index (end_marker ,i )if end_marker else len (src )
    return src [i :j ]


resign_src =region ('def game_resign','def game_claim_draw')
check ("CAST(status AS TEXT) = 'active'"in resign_src and 'rowcount'in resign_src ,# Beta 102: CAST casa BLOB
'B1: /resign exige status active e confere rowcount antes de liquidar')

claim_draw_src =region ('def game_claim_draw','def game_draw_offer')
check ('rowcount'in claim_draw_src ,
'B2: /claim_draw confere rowcount do UPDATE guardado antes de liquidar')

draw_src =region ('def game_draw_offer',"PGN_RESULTS")
check (draw_src .count ("AND CAST(status AS TEXT) = 'active'")>=2 and 'rowcount'in draw_src ,
'B3: /draw_offer (bot e PvP) exige active e confere rowcount ao aceitar')

claim_timeout_src =region ('def game_claim_timeout',"def bot_move")
# Beta 162 (300#39): a guarda mudou para o helper unico
# _settle_flag_timeout; a rota chama o helper e trata claimed=False.
_flag_helper_src =region ('def _settle_flag_timeout',
'def _settle_expired_clock')
check ('_settle_flag_timeout('in claim_timeout_src 
and "CAST(status AS TEXT) = 'active'"in _flag_helper_src 
and 'COALESCE(last_move_time'in _flag_helper_src 
and 'claimed.rowcount < 1'in _flag_helper_src ,
'B4: /claim_timeout exige active+last_move_time e confere rowcount')

move_src =region ('def game_move','def game_resign')
check (move_src .count ("AND CAST(status AS TEXT) = 'active'")>=3 and move_src .count ('rowcount')>=3 ,
'B5: /move (timeouts e UPDATEs finais) guardado por status com rowcount')

takeback_src =region ('def game_takeback','def game_claim_timeout')
check ("AND CAST(status AS TEXT) = 'active'"in takeback_src ,
'B6: takeback só grava se a partida continua ativa')

join_src =region ('def ranked_queue_join','def ranked_queue_status')
check ('rowcount'in join_src .split ("auto_status = 'resigned'")[1 ][:6000 ],# Beta 115
'B7: desistência automática do join só liquida com o UPDATE confirmado')

# --- C) Fluxos HTTP normais continuam liquidando uma única vez -------------
# C1: resign normal em partida ranqueada.
insert_pvp_game ('beta57-resign','alice57','bob57',time .time ())
limiter ._requests .clear ()
r =alice .post ('/game/beta57-resign/resign',json ={})
p =r .get_json ()or {}
check (p .get ('winner')=='black'and p .get ('status')=='resigned',
f'C1: resign normal encerra como desistência (winner={p .get ("winner")})')
with get_db ()as conn :
    n_coins =conn .execute (
    "SELECT COUNT(*) AS n FROM game_coin_awards WHERE game_id = 'beta57-resign'").fetchone ()['n']
    n_rating =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = 'beta57-resign'").fetchone ()['n']
check (n_coins ==1 and n_rating ==2 ,
f'C1b: liquidação única (moedas={n_coins }, ratings={n_rating })')
limiter ._requests .clear ()
r2 =alice .post ('/game/beta57-resign/resign',json ={})
check (r2 .status_code ==400 ,'C1c: segundo resign é rejeitado sem liquidar de novo')

# C2: claim_timeout normal liquida uma vez; repetição devolve o fim sem pagar.
insert_pvp_game ('beta57-timeout','alice57','bob57',time .time ()-400 )
limiter ._requests .clear ()
r =alice .post ('/game/beta57-timeout/claim_timeout',json ={})
p =r .get_json ()or {}
check (p .get ('status')=='timeout'and p .get ('winner')=='black',
f'C2: claim_timeout normal encerra por tempo (winner={p .get ("winner")})')
limiter ._requests .clear ()
r =alice .post ('/game/beta57-timeout/claim_timeout',json ={})
p =r .get_json ()or {}
check (p .get ('status')=='timeout',
'C2b: claim_timeout repetido devolve o fim já liquidado, sem pagar de novo')
with get_db ()as conn :
    n_coins =conn .execute (
    "SELECT COUNT(*) AS n FROM game_coin_awards WHERE game_id = 'beta57-timeout'").fetchone ()['n']
check (n_coins ==1 ,f'C2c: moedas do timeout pagas uma vez ({n_coins })')

# C3: empate por proposta aceita liquida uma vez.
insert_pvp_game ('beta57-draw','alice57','bob57',time .time ())
limiter ._requests .clear ()
alice .post ('/game/beta57-draw/draw_offer',json ={'action':'offer'})
bob =client ()
limiter ._requests .clear ()
bob .post ('/login',json ={'username':'bob57','password':PASSWORD })
limiter ._requests .clear ()
r =bob .post ('/game/beta57-draw/draw_offer',json ={'action':'accept'})
p =r .get_json ()or {}
check (p .get ('status')=='draw_agreed',
f'C3: aceite de empate encerra como acordado (status={p .get ("status")})')
with get_db ()as conn :
    n_rating =conn .execute (
    "SELECT COUNT(*) AS n FROM game_rating_results WHERE game_id = 'beta57-draw'").fetchone ()['n']
check (n_rating ==2 ,f'C3b: rating do empate liquidado uma vez ({n_rating })')

# --- versão -----------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')

if errors :
    print (f'\n{len (errors )} falha(s): {errors }')
    sys .exit (1 )
print ('\nBeta 57 OK')
