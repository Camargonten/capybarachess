"""Beta 126 (revisao continua 15 min): fila da Beta 125.

- Falas de personalidade dos bots nos 7 idiomas (300#267 fechado):
  ru/de/hi caiam no ingles; campo emoji morto removido.
- PGN do replay com newline corrompido: White/Black injetavam
  cabecalho falso e Termination derrubava o replay com 500.
- Puzzles mate3 que terminavam em mate em 2 (linha cooperativa):
  4 linhas trocadas pela defesa mais resistente (5 lances) e
  guarda de comprimento em test_puzzles/gerador.
- Pausar Estudos pausa tambem os timers da licao/resposta
  (300#289 fechado); funcoes mortas removidas (300#230 parcial).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta128.db python3 tests/test_beta128_audit.py
"""
import io ,json ,os ,re ,sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()

tpl =read ('templates','index.html','index.html')
studies_js =read ('static','capybara-studies.js')
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js')and f'?v={ASSET_V}'in tpl ,
'SW/assets beta128')
check ('body.beta-focus #connection-toast'in tpl ,
'regra CSS do Gabriel preservada')

# 1. Falas dos bots: 12 bots x (start+catch) x 7 idiomas.
block =tpl [tpl .index ('const botPersonalities'):tpl .index ('const botEventLines')]
for lang in ('pt','en','es','fr','ru','de','hi'):
    check (block .count (lang +":'")==26 ,
    f'botPersonalities {lang } em 26 falas ({block .count (lang +chr (58 )+chr (39 ))})')
check ('emoji:'not in block ,'campo emoji morto removido (300#267)')
check ('function toggleBotList'not in tpl 
and 'function syncBotSelection'not in tpl ,
'funcoes mortas removidas (300#230 parcial)')

# 2. Estudos: timers pausaveis (300#289).
check ('function scheduleStudyTimer'in studies_js 
and 'function pauseStudyTimers'in studies_js 
and 'function resumeStudyTimers'in studies_js ,
'timers de Estudos pausaveis existem')
check ('replyTimer'not in studies_js and 'gambitTimer'not in studies_js ,
'sem setTimeout solto de resposta/licao')
pause_fn =studies_js [studies_js .index ('function pause()'):]
check ('pauseStudyTimers()'in pause_fn [:200 ],'pause() congela os timers')
check (studies_js .count ('resumeStudyTimers()')>=3 ,
'open()/visibilitychange retomam os timers')

# 3. Puzzles mate: linha exige todos os lances do tema.
import chess ,chess .pgn 
raw =read ('static','capybara-puzzles.js')
puzzles =json .loads (raw [raw .index ('['):raw .rindex (']')+1 ])
for theme ,plies in (('mate1',1 ),('mate2',3 ),('mate3',5 )):
    bad =[p ['id']for p in puzzles 
    if p ['theme']==theme and len (p ['moves'])!=plies ]
    check (not bad ,f'{theme }: todas as linhas com {plies } lances ({bad })')
fixed ={'mate3-05':['a4a7','d3d2','c1d2','d8e8','b3g8'],
'mate3-08':['f7c4','a4a3','e8e2','h7h6','e2a2'],
'mate3-14':['d5b3','b1a1','h2h1','c2c1q','h1c1'],
'mate3-18':['c7h2','e1d1','c8b8','d1e1','b8b1']}
for puz in puzzles :
    if puz ['id']in fixed :
        board =chess .Board (puz ['fen'])
        legal =True 
        for uci in puz ['moves']:
            move =chess .Move .from_uci (uci )
            if move not in board .legal_moves :
                legal =False 
                break 
            board .push (move )
        check (puz ['moves']==fixed [puz ['id']]and legal 
        and board .is_checkmate (),
        f"{puz ['id']}: linha resistente legal e mate no fim")

        # 4. PGN do replay com dados corrompidos (HTTP + banco).
import xadrez 
from _csrf_client import install 
from core .db import get_db 
from core .security import limiter 
app =install (xadrez .app );app .testing =True 
START ='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'

def client (u ):
    c =app .test_client ();c .get ('/auth/config');limiter ._requests .clear ()
    r =c .post ('/register',json ={'username':u ,'password':'Trilha!987'})
    assert r .status_code ==200 ,(u ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

ana =client ('b126_ana')
evil_black ='Evil\n[Result "0-1"]'
evil_reason ='Fim\r\n[Result "0-1"] "aspas" \\ barra \x00 fim'
history =json .dumps ([{'uci':'e2e4'},{'uci':'e7e5'},{'uci':'g1f3'}])
with get_db ()as c :
    c .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,winner,termination_reason,fen,history,turn,created_at) "
    "VALUES ('b126pgn','b126_ana',?,'b126_ana','pvp','resigned','white',"
    "?,?,?,'b','2026-12-11 10:00:00')",
    (evil_black ,evil_reason ,START ,history ))
    # Controle: partida limpa continua com PGN normal.
    c .execute (
    "INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
    "status,winner,termination_reason,fen,history,turn,created_at) "
    "VALUES ('b126ok','b126_ana','b126_bia','b126_ana','pvp','resigned',"
    "'white','Desistencia.',?,?, 'b','2026-12-11 10:00:00')",
    (START ,history ))

limiter ._requests .clear ()
r =ana .get ('/game/b126pgn/replay')
check (r .status_code ==200 ,f'replay com newline corrompido nao e 500 ({r .status_code })')
pgn =(r .get_json ()or {}).get ('pgn','')
check (pgn .count ('[Result ')==1 and '[Result "1-0"]'in pgn ,
'PGN sem cabecalho Result injetado')
check ('\x00'not in pgn and 'aspas'in pgn ,
'PGN sem controle NUL, motivo preservado legivel')
parsed =chess .pgn .read_game (io .StringIO (pgn ))
check (parsed is not None and parsed .headers .get ('Result')=='1-0'
and parsed .headers .get ('White')=='b126_ana',
'PGN exportado volta a ser lido (round-trip)')
limiter ._requests .clear ()
r =ana .get ('/game/b126ok/replay')
ok_pgn =(r .get_json ()or {}).get ('pgn','')
check (r .status_code ==200 and '[Black "b126_bia"]'in ok_pgn 
and '[Termination "Desistencia."]'in ok_pgn ,
'replay limpo inalterado (controle)')

# 5. HTTP vivo.
limiter ._requests .clear ()
r =ana .get ('/health')
check (r .status_code ==200 and f'{APP_VERSION}'in r .get_data (as_text =True ),
'health beta128')
check (ana .get ('/').status_code ==200 ,'home 200')

print ()
if errors :
    print (f'{len (errors )} FALHA(S)');sys .exit (1 )
print ('beta128 ok')
