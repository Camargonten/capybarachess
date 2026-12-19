"""Beta 145: empate reclamavel + SEE-lite na heuristica, chave de
reuso por relogio/ocorrencia, backoff do resgate do bot (500#171),
boot sem N+1 de clubes e selos agregados (500#214), seletores CSS
reais/alvos 44px (300#292/295, 500#499 parciais) e trava i18n
(500#497/300#300 parciais).

Reproduzido antes: relogio em 99 com dama a mais, lance de dama que
entregava a reivindicacao dos 50 lances saia "melhor"; Qxd5 em peao
defendido saia "excelente"; resgate do bot com motor falhando era
chamado a cada poll; boot fazia 1-3 consultas por clube saudavel.
DATABASE_PATH=/tmp/beta147.db python3 tests/test_beta147.py
"""
import os 
import sqlite3 
import sys 
import time 

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
# re-travado ciclo 3: import _versao fora dos parenteses (SyntaxError) e antes do uso
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')

# --- Avaliacao: empate reclamavel (50 lances/tripla) ----------------
import chess # noqa: E402
from core .analysis import (# noqa: E402
PRECISION_VERSION ,_build_contexts ,_claimable_draw ,
_evaluation_reuse_key ,_heuristic_evaluation ,_position_features ,
classify_move ,effective_loss )

check (PRECISION_VERSION ==88 ,'PRECISION_VERSION 12 invalida cache antigo')


def context_of (fen ,uci ,board =None ):
    board =board or chess .Board (fen )
    move =chess .Move .from_uci (uci )
    after =board .copy ()
    after .push (move )
    return _build_contexts (
    [board ,after ],[move ],[uci ],
    [_heuristic_evaluation (board ),_heuristic_evaluation (after )],
    [_position_features (board ),_position_features (after )],[None ])[0 ]


FEN_W ='6k1/8/Q7/8/8/8/7P/6K1 w - - 99 80'
ev =_heuristic_evaluation (chess .Board (FEN_W ))
check (ev ['candidates'][0 ]['uci']=='h2h3'
and ev ['candidates'][0 ]['cp']==1000 ,
'relogio 99: lance de peao (zera relogio) e o melhor')
check (all (c ['cp']==0 for c in ev ['candidates'][2 :]),
'lances que entregam reivindicacao dos 50 valem empate')
ctx =context_of (FEN_W ,'a6a1')
check (effective_loss (ctx )>=30.0 and classify_move (ctx )=='capivara',
'entregar reivindicacao ganhando e capivara')
ctx =context_of (FEN_W ,'h2h3')
check (ctx .rank ==1 and classify_move (ctx )=='melhor',
'manter a vitoria e o melhor')
# Quem esta perdendo e pode reivindicar: mover em vez de reivindicar perde.
ctx =context_of ('6k1/8/Q7/8/8/8/7P/6K1 b - - 100 80','g8h8')
check (ctx .expected_best >=50.0 and effective_loss (ctx )>=30.0 ,
'posicao reclamavel perdendo tem piso de empate')
# Tripla: completar a 3a ocorrencia entrega a reivindicacao.
board =chess .Board ('6k1/8/Q7/8/8/8/8/6K1 w - - 0 1')
for uci in 'a6a7 g8h8 a7a6 h8g8 a6a7 g8h8'.split ():
    board .push_uci (uci )
check (not _claimable_draw (board ),'antes da tripla nao e reclamavel')
ctx =context_of (None ,'a7a6',board =board )
check (ctx .expected_played <=50.0 and classify_move (ctx )=='capivara',
'completar tripla ganhando e capivara')
# Mate em 1 com relogio 99 continua mate (precedencia).
ev =_heuristic_evaluation (
chess .Board ('6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 99 80'))
check (ev ['candidates'][0 ]['mate']==1 ,'mate em 1 vence reivindicacao')

# --- Avaliacao: SEE-lite de capturas --------------------------------
ev =_heuristic_evaluation (
chess .Board ('6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1'))
check (ev ['candidates'][0 ]['cp']==700 
and all (c ['uci']!='d1d5'for c in ev ['candidates']),
'Qxd5 em peao defendido sai do topo (SEE-lite)')
ctx =context_of ('6k1/8/4p3/3p4/8/8/8/3Q2K1 w - - 0 1','d1d5')
check (classify_move (ctx )=='capivara','pendurar a dama e capivara')
# Captura de peca indefesa continua boa.
ev =_heuristic_evaluation (
chess .Board ('6k1/8/8/3p4/8/8/8/3Q2K1 w - - 0 1'))
check (ev ['candidates'][0 ]['uci']=='d1d5'
and ev ['candidates'][0 ]['cp']==900 ,
'capturar peao indefeso segue no topo')
# Troca igual defendida nao e punida como pendurada.
ctx =context_of ('2k5/8/4p3/3n4/2P5/2N5/8/6K1 w - - 0 1','c3d5')
check (classify_move (ctx )!='capivara',
'troca igual defendida nao vira capivara')

# --- Avaliacao: chave de reuso --------------------------------------
low =chess .Board ('6k1/8/Q7/8/8/8/7P/6K1 w - - 10 80')
mid =chess .Board ('6k1/8/Q7/8/8/8/7P/6K1 w - - 14 80')
high =chess .Board ('6k1/8/Q7/8/8/8/7P/6K1 w - - 99 80')
check (_evaluation_reuse_key (low ,1 )==_evaluation_reuse_key (mid ,1 ),
'relogio baixo reusa como antes')
check (_evaluation_reuse_key (low ,1 )!=_evaluation_reuse_key (high ,1 ),
'relogio alto nao reusa avaliacao comum')
check (_evaluation_reuse_key (low ,1 )==_evaluation_reuse_key (low ,3 ),
'ocorrencia nao separa a mesma posicao (tripla vai nos contextos)')

# --- 500#171: backoff do resgate do bot -----------------------------
from blueprints .game import (# noqa: E402
_bot_rescue_allowed ,_bot_rescue_backoff ,_bot_rescue_failed ,
_bot_rescue_succeeded )

_bot_rescue_backoff .clear ()
now =time .monotonic ()
check (_bot_rescue_allowed ('g1',now =now ),'sem falha resgate liberado')
_bot_rescue_failed ('g1',now =now )
check (not _bot_rescue_allowed ('g1',now =now +0.5 ),# Beta 298: base 1s
'falha agenda backoff (poll seguinte nao chama motor)')
check (_bot_rescue_allowed ('g1',now =now +1.1 ),
'backoff base de 1s vence (Beta 298)')
_bot_rescue_failed ('g1',now =now +1.1 )
check (not _bot_rescue_allowed ('g1',now =now +2.5 ),
'segunda falha dobra o atraso (2s)')
check (_bot_rescue_allowed ('g1',now =now +3.2 ),'atraso dobrado vence')
_bot_rescue_succeeded ('g1')
check (_bot_rescue_allowed ('g1',now =now )and 'g1'not in _bot_rescue_backoff ,
'sucesso limpa o backoff')
_bot_rescue_failed ('g2',low_clock =True ,now =now )
check (_bot_rescue_allowed ('g2',now =now +1.1 ),
'relogio baixo limita backoff a 1s (Beta 298)')
check ('_bot_rescue_allowed(game_id)'in read ('blueprints','game.py'),
'resgate do /state respeita o backoff')

# --- 500#214: selos agregados + clubes sem N+1 ----------------------
from core .db import revoke_unearned_seals # noqa: E402

conn =sqlite3 .connect (':memory:')
conn .row_factory =sqlite3 .Row 
conn .execute ('CREATE TABLE games (game_type TEXT, bot_seal TEXT, '
'restored INTEGER, assisted INTEGER, status TEXT, '
'white_user TEXT, black_user TEXT, winner TEXT)')
conn .execute ('CREATE TABLE achievements (username TEXT, seal TEXT)')
for i in range (3 ):
    conn .execute ("INSERT INTO games VALUES ('bot','selo-a',0,0,"
    "'checkmate','ana','Bot: X','white')")
for i in range (2 ):
    conn .execute ("INSERT INTO games VALUES ('bot','selo-b',0,0,"
    "'checkmate','ana','Bot: Y','white')")
    # Vitoria restaurada/assistida/abortada nao conta para o selo-b.
conn .execute ("INSERT INTO games VALUES ('bot','selo-b',1,0,"
"'checkmate','ana','Bot: Y','white')")
conn .execute ("INSERT INTO games VALUES ('bot','selo-b',0,1,"
"'checkmate','ana','Bot: Y','white')")
conn .execute ("INSERT INTO games VALUES ('bot','selo-b',0,0,"
"'aborted','ana','Bot: Y','white')")
conn .execute ("INSERT INTO achievements VALUES ('ana','selo-a')")
conn .execute ("INSERT INTO achievements VALUES ('ana','selo-b')")
revoke_unearned_seals (conn )
kept =[row [0 ]for row in conn .execute ('SELECT seal FROM achievements')]
check (kept ==['selo-a'],'selo com 3 vitorias fica, com 2 sai (agregado)')
db_src =read ('core','db.py')
check ('NOT EXISTS ('in db_src and 'SELECT id, leader FROM clubs WHERE'in db_src ,
'boot so cura clubes com lider fora dos membros')
check ('SELECT COUNT(*) FROM games g'not in db_src ,
'sem COUNT correlacionado por selo no boot')

# --- Frontend: seletores reais, alvos 44px, trava i18n --------------
css =read ('static','capybara-beta.css')
# Beta 297: content-visibility saiu das linhas de rank (ancoragem
# de rolagem brigava com o toque no celular); missoes mantem.
check ('#missions-list > *'in css 
and '#online-ranking-list > *, #classic-ranking-list > *'in css ,
'content-visibility so nas missoes; rank sem (Beta 297)')
check ('#ranking-list'not in css and '#shop-grid'not in css ,
'seletores mortos fora do CSS')
check ('#btn-focus, #btn-hint { min-height: 44px; }'in css ,
'Foco/Dica com alvo de 44px')
check ('min-height: 44px; padding: 6px 10px; border-radius: 999px'in css ,
'chip de variante de gambito com 44px')
html =read ('templates','index.html','index.html')
check ('body.beta-focus #connection-toast'in html ,
'regra CSS do toast em modo foco preservada')
check (os .path .exists (os .path .join (ROOT ,'tests','i18n_coverage_test.js')),
'teste de cobertura i18n existe')
check ('node tests/i18n_coverage_test.js'
in read ('.github','workflows','deploy.yml'),
'CI roda o teste de cobertura i18n')

print ()
if errors :
    print ('FALHOU:',len (errors ))
    sys .exit (1 )
print ('test_beta147 ok')
