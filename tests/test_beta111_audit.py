"""Beta 111 (revisão contínua 15 min): auditoria profunda — motor/análise/segurança.

Correções provadas aqui (reproduzidas antes na sonda /tmp/probe111.py
sobre a base Beta 110):
1. MELHORIAS_300 #183/#184/#186: motor reutilizado que falha ao
   reconfigurar era entregue assim mesmo (morto ou com
   UCI_LimitStrength preso) e o timeout pedido era ignorado no reuso.
   Agora descarta, cria novo uma vez e aplica o timeout no checkout;
   falha ao limitar memória na criação não vira motor "healthy".
2. #185/#187/#189: skill_level/random_move_chance mortos fora do
   perfil; lance aleatório de emergência sempre com log; clamp ±400
   do elo_expected explicado.
3. #197/#198/#199/#200: criticality não reserva refinamento para
   posição terminal; orçamento de partida de 1 lance não é mais 8 s;
   avaliação refinada propaga para ocorrências repetidas da posição;
   retry/refinamento com log.
4. #203/#204: linha gigante do banco de aberturas é pulada (não
   descarta o banco); posição inicial é Livro.
5. #205/#206/#209: rate limiter em relógio monotônico, deque com
   expiração O(expirados) e evicção que poupa chave recente;
   validate_username recusa '...', '---', '-ana-', 'a..b' e homóglifo
   de outro alfabeto misturado.
6. #177/#178/#212: ADM_PROMO_CODE colidindo com código público grita
   no log (sem entregar unlock_all); CLAN_BADGES sem icon morto nem
   badge_icon no payload; poda de sessões mantém 12 de verdade.

Rode contra banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta111.db python3 tests/test_beta111_audit.py
"""
import os ,sys ,gzip ,tempfile ,logging 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import chess ,chess .engine 
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter ,validate_username ,InMemoryRateLimiter 
from core import opening_book as ob 
import core .engine as E 
from core .engine import get_bot_strength_profile ,elo_expected ,stockfish_engine 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
from core .analysis import MoveContext ,_criticality_scores ,analyze_game 
from core .auth_sessions import issue_remember_token ,_MAX_SESSIONS_PER_USER 
from core .constants import CLAN_BADGES 

app =_install (xadrez .app );errors =[]
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()

check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'shell-{SW_V}'in read ('static','sw.js'),'SW v112')

# --- #209 username -------------------------------------------------------
for bad in ['...','---','___','-ana-','.ana.','a..b','a--b','аna','a_b-']:
    check (validate_username (bad )is False ,f'#209 recusa {bad !r }')
for good in ['ana','joão','a_b-c.d','Gabriel 123','李雷雷','анна']:
    check (validate_username (good )is True ,f'#209 aceita {good !r } (controle)')
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'...','password':'Capy!9876'})
check (r .status_code ==400 ,f'#209 cadastro "..." recusado ({r .status_code })')
limiter ._requests .clear ()
r =app .test_client ().post ('/register',json ={'username':'joa\u0303o111','password':'Capy!9876'})
check (r .status_code ==200 and r .get_json ()['username']=='joão111',
f"#209 cadastro NFD normaliza p/ NFC ({r .status_code })")
limiter ._requests .clear ()
r =app .test_client ().post ('/login',json ={'username':'joa\u0303o111','password':'Capy!9876'})
check (r .status_code ==200 ,f'#209 login NFD acha a conta NFC ({r .status_code })')

# --- #204/#203 livro ------------------------------------------------------
check (ob .book_info (chess .Board ())is not None ,'#204 posição inicial é Livro')
with tempfile .TemporaryDirectory ()as d :
    p =os .path .join (d ,'book.gz')
    with gzip .open (p ,'wt')as f :
        f .write ('x'*5000 +'\n')
        b =chess .Board ();b .push_san ('e4')
        f .write (b .epd ()+'\tB00\tKing Pawn\n')
    old =ob ._DATA_PATH ;ob ._DATA_PATH =ob .Path (p );ob ._positions =None ;ob ._named =None 
    stats =ob .opening_book_stats ()
    check (stats ['loaded']and ob .book_info (b )=={'eco':'B00','name':'King Pawn'},
    '#203 linha gigante pulada, resto do banco carrega')
    ob ._DATA_PATH =old ;ob ._positions =None ;ob ._named =None ;ob ._load ()

    # --- #185/#189 perfil/elo -------------------------------------------------
check (sorted (get_bot_strength_profile (1500 ))==['level','rating','think_time_ms'],
'#185 perfil sem skill_level/random_move_chance mortos')
check (abs (elo_expected (1000 ,100000 )-elo_expected (1000 ,1400 ))<1e-12 
and 0 <elo_expected (1000 ,100000 )<0.1 ,'#189 clamp ±400 satura sem zerar')

# --- #183/#184/#186 pool --------------------------------------------------
class FakeEngine :
    def __init__ (self ,fail =False ):
        self .fail =fail ;self .timeout =99 ;self .configured =None ;self .quit_called =False 
    def configure (self ,options ):
        if self .fail :raise RuntimeError ('morto')
        self .configured =options 
    def quit (self ):self .quit_called =True 
    class protocol :
        class transport :
            @staticmethod 
            def get_extra_info (_k ):return None 

bad =FakeEngine (fail =True );good =FakeEngine ()
orig_create =E ._create_pooled_engine 
E ._create_pooled_engine =lambda timeout :good 
while not E ._engine_pool .empty ():E ._engine_pool .get_nowait ()
E ._engine_pool .put_nowait (bad );E ._engine_pool_created =1 
try :
    with stockfish_engine (timeout =3.0 )as eng :
        check (eng is good and eng .timeout ==3.0 and eng .configured .get ('UCI_LimitStrength')is False ,
        '#186 motor morto descartado, novo entregue com timeout do checkout (#184)')
    check (bad .quit_called and E ._engine_pool_created ==1 ,'#186 descartado encerrado, contagem do pool íntegra')
    # reuso saudável: timeout novo aplicado no mesmo motor
    with stockfish_engine (timeout =7.0 )as eng :
        check (eng is good and eng .timeout ==7.0 ,'#184 timeout vale também no reuso saudável')
finally :
    E ._create_pooled_engine =orig_create 
    while not E ._engine_pool .empty ():E ._engine_pool .get_nowait ()
    E ._engine_pool_created =0 
    # #183: limitar memória falhando não é engolido
try :
    E ._limit_engine_memory (FakeEngine (fail =True ));raised =False 
except RuntimeError :
    raised =True 
check (raised ,'#183 falha ao limitar memória sobe (não vira healthy)')

# --- #197/#198/#199 análise ----------------------------------------------
ctx =MoveContext (expected_best =90 ,expected_played =70 ,expected_second =40 ,
rank =None ,mate_before =1 ,mate_after =0 )
scores =_criticality_scores ([ctx ],[{},{}],terminal_flags =[False ,True ])
check (scores [1 ]==0.0 and scores [0 ]>0 ,'#197 sem bônus de refinamento para posição terminal')
scores =_criticality_scores ([ctx ],[{},{}],terminal_flags =[False ,False ])
check (scores [1 ]>0 ,'#197 controle: posição seguinte não-terminal recebe bônus')

class CountingEngine :
    """Cp muda a cada chamada: refinamento é distinguível da 1ª passada."""
    def __init__ (self ):self .calls =0 
    def __enter__ (self ):return self 
    def __exit__ (self ,*_e ):return False 
    def configure (self ,_o ):pass 
    def analyse (self ,position ,_limit ,multipv =1 ):
        self .calls +=1 
        return [{'score':chess .engine .PovScore (chess .engine .Cp (10 *self .calls ),chess .WHITE ),
        'pv':[legal ],'depth':20 }
        for legal in list (position .legal_moves )[:multipv ]]

def uci_line (sans ):
    pos =chess .Board ()
    return [pos .push_san (s ).uci ()for s in sans .split ()]

eng =CountingEngine ()
result =analyze_game (['e2e4'],engine_factory =lambda timeout =15.0 :eng )
check (result ['analysis_budget_seconds']<8.0 ,
f"#198 orçamento de 1 lance proporcional ({result ['analysis_budget_seconds']}s, era 8s)")
# Posição inicial repete nos índices 0, 4, 8 (vai-e-volta de cavalos):
# cp das três ocorrências tem de ser o mesmo (refinado propagado).
eng =CountingEngine ()
result =analyze_game (uci_line ('Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1 Ng8'),
total_budget =4.0 ,engine_factory =lambda timeout =15.0 :eng )
cps =[result ['positions'][i ]['cp']for i in (0 ,4 ,8 )]
check (len (set (cps ))==1 ,f'#199 posição repetida com avaliação única consistente {cps }')

# --- #205/#206 rate limiter ----------------------------------------------
rl =InMemoryRateLimiter ()
check (all (rl .is_allowed ('k',3 ,60 )for _ in range (3 ))and not rl .is_allowed ('k',3 ,60 ),
'#206 limite segue valendo com deque')
check (rl .peek_count ('k',60 )==3 ,'#206 peek_count conta a janela')
import inspect ,core .security as S 
check ('time.monotonic()'in inspect .getsource (S .InMemoryRateLimiter .is_allowed )
and 'time.time()'not in inspect .getsource (S .LoginThrottle .record_failure ),
'#205 relógio monotônico nos dois limitadores')

# --- #212 poda de sessões --------------------------------------------------
with get_db ()as conn :
    conn .execute ("DELETE FROM auth_sessions WHERE username='pod111'")
for _ in range (_MAX_SESSIONS_PER_USER +3 ):
    issue_remember_token ('pod111')
    # Beta 120: graca de 60 s — rajada jovem passa do teto; envelhecidas,
    # a proxima emissao poda de volta ao teto.
with get_db ()as conn :
    conn .execute ("UPDATE auth_sessions SET created_at=datetime('now','-1 hour') WHERE username='pod111'")
issue_remember_token ('pod111')
with get_db ()as conn :
    n =conn .execute ("SELECT COUNT(*) c FROM auth_sessions WHERE username='pod111'").fetchone ()['c']
check (n ==_MAX_SESSIONS_PER_USER ,f'#212 poda mantém {_MAX_SESSIONS_PER_USER } sessões (ficou {n })')

# --- #177/#178 constantes/payload -----------------------------------------
check (all ('icon'not in v for v in CLAN_BADGES .values ()),'#178 CLAN_BADGES sem icon morto')
check ('badge_icon'not in read ('blueprints','social.py').replace ('badge_icon era',''),
'#178 badge_icon fora do payload')
check ('logger.error'in read ('core','constants.py')and 'colide'in read ('core','constants.py'),
'#177 colisão ADM_PROMO_CODE com log de erro')

# --- #187/#200 logs ---------------------------------------------------------
check ('logger.exception'in read ('core','engine.py'),'#187 lance aleatório de emergência com log')
check (read ('core','analysis.py').count ('logger.warning')>=2 ,'#200 retry/refinamento com log')

print ('FALHAS:',errors if errors else 'nenhuma')
sys .exit (1 if errors else 0 )
