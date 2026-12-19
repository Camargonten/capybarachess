"""Estudos de gambitos: dados, lições, exercícios e missões sincronizadas.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/gambits.db python3 tests/test_gambits.py
"""
import json 
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))

import chess # noqa: E402
import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client 
from core .constants import MISSION_DEFINITIONS # noqa: E402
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
PASSWORD ='Capy!9876'


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


raw =open (os .path .join (BASE_DIR ,'static','capybara-gambits.js'),encoding ='utf-8').read ().strip ()
gambits =json .loads (raw .removeprefix ('window.CAPYBARA_GAMBITS = ').removesuffix (';'))

check (len (gambits )==10 ,'existem 10 gambitos')
check ([g ['id']for g in gambits [:2 ]]==['kings','queens'],'começa por Gambito do Rei e da Dama')
check (all (len (g ['variants'])==10 for g in gambits ),'cada gambito tem 10 variantes/subvariantes')
check (all (len (g ['exercises'])==50 for g in gambits ),'cada gambito tem 50 exercícios')
check (sum (len (g ['exercises'])for g in gambits )==500 ,'total de 500 exercícios de gambitos')
all_ids =[e ['id']for g in gambits for e in g ['exercises']]
check (len (set (all_ids ))==500 ,'ids dos exercícios são únicos')

legal =True 
unique_positions =True 
for gambit in gambits :
    if len ({e ['fen']for e in gambit ['exercises']})!=50 :
        unique_positions =False 
    board =chess .Board ()
    try :
        for uci in gambit ['lesson']:
            board .push_uci (uci )
    except ValueError :
        legal =False 
    player_moves =[i for i in range (len (gambit ['lesson']))
    if (i %2 ==0 )==(gambit ['side']=='white')]
    if len (player_moves )not in (4 ,5 ):
        legal =False 
    for exercise in gambit ['exercises']:
        board =chess .Board (exercise ['fen'])
        if board .turn !=(chess .WHITE if gambit ['side']=='white'else chess .BLACK ):
            legal =False 
        try :
            for uci in exercise ['moves']:
                board .push_uci (uci )
        except ValueError :
            legal =False 
check (legal ,'lições e exercícios são sequências legais do lado do gambito')
check (unique_positions ,'posições dos exercícios não se repetem dentro do gambito')

gambit_missions =[mission for mission in MISSION_DEFINITIONS if 61 <=mission [0 ]<=80 ]
check (len (gambit_missions )==20 ,'existem 20 missões de gambitos')
check ([mission [0 ]for mission in gambit_missions ]==list (range (61 ,81 )),
'missões de gambitos usam ids 61 a 80')

limiter ._requests .clear ()
client =app .test_client ()
check (client .post ('/register',json ={'username':'gambit_alice','password':PASSWORD }).status_code ==200 ,
'registra conta de gambitos')
check (app .test_client ().post ('/studies/progress',json ={'gambit_ids':[]}).status_code ==401 ,
'sincronizar gambitos sem login retorna 401')

# 10 exercícios de cada gambito + todos os 50 do Gambito do Rei.
gambit_ids =[e ['id']for g in gambits for e in g ['exercises'][:10 ]]
gambit_ids +=[e ['id']for e in gambits [0 ]['exercises']]
limiter ._requests .clear ()
response =client .post ('/studies/progress',
json ={'solved_ids':[],'gambit_ids':gambit_ids +['gambit:kings:01','invalido']})
data =response .get_json ()or {}
check (response .status_code ==200 and data .get ('gambit_solved')==140 ,
'sincroniza 140 exercícios únicos de gambitos')
check (data .get ('by_gambit',{}).get ('kings')==50 ,'conta 50 do Gambito do Rei')
check (all (data .get ('by_gambit',{}).get (g ['id'])==(50 if g ['id']=='kings'else 10 )for g in gambits ),
'conta exercícios por gambito')
check (set (data .get ('newly_completed',[]))>={61 ,62 ,63 ,64 ,65 ,68 ,71 },
'completa missões de total, cada gambito e Gambito do Rei')

missions ={mission ['id']:mission for mission in client .get ('/missions').get_json ()['missions']}
check (missions [71 ]['progress']==50 and missions [71 ]['completed']==1 ,
'missão de completar o Gambito do Rei fica concluída')
check (missions [68 ]['progress']==10 and missions [68 ]['completed']==1 ,
'missão de 10 em cada gambito fica concluída')
check ('Gambitos'in missions [71 ].get ('earned_note',''),'missão de gambito mostra onde foi conquistada')

limiter ._requests .clear ()
again =client .post ('/studies/progress',json ={'solved_ids':[],'gambit_ids':gambit_ids }).get_json ()or {}
check (again .get ('gambit_solved')==140 and again .get ('newly_completed')==[],
'sincronizar de novo não duplica progresso nem missão')

limiter ._requests .clear ()
claimed =client .post ('/missions/claim',json ={'mission_id':61 })
check (claimed .status_code ==200 ,'resgata recompensa de missão de gambito')

html =open (os .path .join (BASE_DIR ,'templates','index.html','index.html'),encoding ='utf-8').read ()
check ('Estudos de gambitos'in html and f'capybara-gambits.js?v={ASSET_V}'in html ,
'página tem a parte Estudos de gambitos')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('gambitos ok')
