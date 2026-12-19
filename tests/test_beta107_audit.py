"""Beta 107 (revisão contínua 15 min): auditoria profunda — frontend/payload.

Correções provadas aqui (todas reproduzidas antes da correção pela sonda
/tmp/probe105_front.py sobre a base Beta 106; a sonda /tmp/probe107.py
afirma o comportamento corrigido):
1. MELHORIAS_300 #58: o poll de 800 ms devolvia o histórico inteiro a cada
   consulta (91% do payload numa partida de 80 lances). Agora o cliente
   manda ?history_len=N e o servidor devolve lista vazia +
   history_unchanged quando nada mudou; divergente/inválido volta integral.
2. MELHORIAS_300 #59: o lock de análise esperava para sempre (o gunicorn
   matava a requisição aos 60 s sem resposta). Agora espera no máximo 50 s
   (orçamento da análise é 42 s); sem vaga, 503 para tentar de novo, com a
   referência do registro limpa no timeout.
3. MELHORIAS_300 #63: search_users reimplementava o escape de LIKE inline.
   Agora usa o helper único _like_escape (curinga literal não vira curinga).
4. MELHORIAS_300 #64: busca acentuada falhava no SQLite ('joão' não achava
   'JOÃO Costa'). Segunda passada sem acento (dobra NFKD + filtro em
   Python sobre candidatos pela primeira letra) completa até 10.
5. MELHORIAS_300 #65: partida encerrada com winner NULL virava 'aborted'
   no histórico e derrota nas estatísticas. Agora é 'unknown' (novo campo
   stats.unknown) e a derrota real segue derrota.
6. MELHORIAS_300 #81: o payload extra do clube carregava TODOS os membros
   (até 5.000), anulando o LIMIT 500 do detalhe. A lista agora é cortada
   em 500, com members_total/members_truncated; os agregados (recordes,
   rankings, totais) continuam sobre todos os membros.

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta108.db python3 tests/test_beta108_audit.py
"""
import os ,sys ,json ,re ,time ,threading ,random 
sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .dirname (os .path .abspath (__file__ )))
import xadrez 
from _csrf_client import install as _install 
from core .db import get_db 
from core .security import limiter 
import blueprints .game as game_mod 
import blueprints .social as social_mod 
import chess 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

app =_install (xadrez .app );errors =[];PASSWORD ='Capy!9876'
def check (c ,l ):
    print (('ok   'if c else 'FALHA'),l )
    if not c :errors .append (l )
def read (*parts ):
    with open (os .path .join (os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))),*parts ),encoding ='utf-8')as f :
        return f .read ()
def reg (name ):
    limiter ._requests .clear ();c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PASSWORD })
    assert r .status_code ==200 ,(name ,r .status_code ,r .get_json ())
    limiter ._requests .clear ();return c 

    # Versão beta108 (config, SW, assets) e dicionários sem duplicar.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'cache do SW v107')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta108')
html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6): dicionarios em static/i18n/
sw_versions =set (re .findall (r"\?v=(beta\d+)",read ('static','sw.js')))
html_versions =set (re .findall (r"\?v=(beta\d+)",html ))
check (sw_versions ==html_versions =={ASSET_V},
f'versões do precache do SW iguais às do template ({sorted (sw_versions )} x {sorted (html_versions )})')
check (f'?v={ASSET_V}'in html ,f'assets ?v={ASSET_V}')
check ('history_len=${currentGameHistory.length}'in html ,'polls mandam history_len (300#58)')
check ("unknown: 'Sem resultado'"in html ,'rótulo unknown no perfil (300#65)')
lines =html .split ('\n')
fstart =next (i for i ,l in enumerate (lines )if 'const featurePhrases'in l )
heads ={}
_busca =next (i for i ,l in enumerate (lines )if 'const featurePhrases = {'in l )# Beta 293: blocos em ordem no texto reconstruido
for lang in ('en','es','fr','ru','de','hi'):
# Beta 289 final (500#497): featurePhrases cresceu, janela maior
    heads [lang ]=next (i for i in range (_busca ,_busca +14000 )if re .match (rf'\s*{lang }: \{{',lines [i ]));_busca =heads [lang ]+1 
order =['en','es','fr','ru','de','hi']
def block_keys (a ,b ):
    seen ={}
    dups =0 
    kre =re .compile (r"""^\s*(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")\s*:""")
    for i in range (a ,b ):
        m =kre .match (lines [i ])
        if not m :continue 
        k =m .group (1 )if m .group (1 )is not None else m .group (2 )
        if k in seen :dups +=1 
        seen [k ]=i 
    return seen ,dups 
en_keys =None 
for idx ,lang in enumerate (order ):
    a =heads [lang ]
    b =heads [order [idx +1 ]]if idx +1 <len (order )else next (i for i in range (a +1000 ,a +4000 )if lines [i ]in ('            },','        };'))
    ks ,dups =block_keys (a ,b )
    check (dups ==0 ,f'featurePhrases.{lang } sem chaves duplicadas ({dups })')
    if lang =='en':en_keys =ks 
    else :check (all (k in ks for k in en_keys ),f'featurePhrases.{lang } tem todas as chaves do en ({len (ks )} vs {len (en_keys )})')
    check (any (lines [i ].startswith ("                'Sem resultado'")for i in range (a ,b )),
    f"frase nova no {lang }: 'Sem resultado'")

alice =reg ('alice107');bob =reg ('bob107')

# Partida PvP com 80 meios-lances para o /state (#58) e a análise (#59).
random .seed (7 )
board =chess .Board ();hist =[]
while len (hist )<80 and not board .is_game_over ():
    mv =random .choice (list (board .legal_moves ))
    hist .append ({'san':board .san (mv ),'uci':mv .uci (),
    'turn':'w'if board .turn ==chess .WHITE else 'b'})
    board .push (mv )
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, rated, classic_mode, status, winner, fen, history, turn,"
    " time_initial, time_increment, white_time, black_time, last_move_time, created_at)"
    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
    ('beta108','alice107','bob107','alice107','white','pvp',0 ,'',
    'active',None ,board .fen (),json .dumps (hist ),
    'w'if board .turn ==chess .WHITE else 'b',300 ,0 ,300.0 ,300.0 ,time .time ()))
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, rated, classic_mode, status, winner, termination_reason, fen, history, turn,"
    " time_initial, time_increment, white_time, black_time, last_move_time, created_at)"
    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
    ('beta108ana','alice107','bob107','alice107','white','pvp',0 ,'',
    'checkmate','white','Xeque-mate!',board .fen (),json .dumps (hist ),'b',
    300 ,0 ,300.0 ,300.0 ,time .time ()))

    # #58: histórico condicional no /state.
def state (qs =''):
    limiter ._requests .clear ()
    r =alice .get (f'/game/beta108/state?username=alice107{qs }')
    assert r .status_code ==200 ,(qs ,r .status_code ,r .get_json ())
    return r ,r .get_json ()
r ,d =state ()
full =len (r .get_data ())
check (len (d ['history'])==80 and d ['history_len']==80 and d ['history_unchanged']is False ,
'sem history_len o /state devolve o histórico integral')
sig107 =d .get ('history_sig','')
r ,d =state (f'&history_len=80&history_sig={sig107 }')# Beta 115: exige assinatura
small =len (r .get_data ())
check (d ['history']==[]and d ['history_unchanged']is True and small <full //3 ,# Beta 294: /state leva nome/capa/moldura
f'poll sem mudança devolve histórico vazio e payload curto ({small } de {full } bytes)')
r ,d =state ('&history_len=79')
check (len (d ['history'])==80 and d ['history_unchanged']is False ,
'history_len divergente devolve o histórico integral')
r ,d =state ('&history_len=abc')
check (len (d ['history'])==80 and d ['history_unchanged']is False ,
'history_len inválido devolve o histórico integral (sem 500)')
r ,d =state ('&history_len=-1')
check (len (d ['history'])==80 and d ['history_unchanged']is False ,
'history_len negativo devolve o histórico integral')

# #59: lock de análise com prazo + 503 quando não há vaga.
held =game_mod ._acquire_analysis_lock ('beta108-lock')
check (held is not None ,'lock de análise adquirido')
t0 =time .monotonic ();got =[]
th =threading .Thread (target =lambda :got .append (
game_mod ._acquire_analysis_lock ('beta108-lock',timeout =0.2 )))
th .start ();th .join ()
check (got ==[None ]and time .monotonic ()-t0 <5 ,
'segundo acquire estoura o prazo com None em vez de travar')
check ('beta108-lock'in game_mod ._analysis_locks ,
'timeout alheio não some com o registro do titular')
game_mod ._release_analysis_lock ('beta108-lock',held )
check ('beta108-lock'not in game_mod ._analysis_locks ,
'registro some ao liberar o último titular')
again =game_mod ._acquire_analysis_lock ('beta108-lock',timeout =0.2 )
check (again is not None ,'lock reutilizável após liberar')
game_mod ._release_analysis_lock ('beta108-lock',again )
orig =game_mod ._acquire_analysis_lock 
game_mod ._acquire_analysis_lock =lambda game_id ,timeout =50.0 :None 
try :
    limiter ._requests .clear ()
    r =alice .post ('/game/beta108ana/analysis',json ={})
    check (r .status_code ==503 and 'andamento'in (r .get_json ()or {}).get ('error',''),
    'sem vaga na análise, 503 para tentar de novo (sem travar)')
finally :
    game_mod ._acquire_analysis_lock =orig 

    # #63/#64: busca com escape único e sem acento.
with get_db ()as conn :
    for uname ,disp in (('joao107','João Silva'),('joao2107','JOÃO Costa'),
    ('angela107','Ângela Souza'),('maria107','Maria')):
        conn .execute ("INSERT INTO users (username, display_name, password, rating) VALUES (?, ?, 'x', 400)",
        (uname ,disp ))
def search (q ):
    limiter ._requests .clear ()
    r =alice .get ('/users/search',query_string ={'query':q })
    assert r .status_code ==200 ,(q ,r .status_code )
    return [u ['username']for u in r .get_json ()['users']]
check ('joao107'in search ('joao')and 'joao2107'in search ('joao'),
"busca 'joao' sem acento acha 'João Silva' e 'JOÃO Costa'")
check ('joao2107'in search ('joão')and 'joao107'in search ('joão'),
"busca 'joão' com acento acha os dois Joãos")
check ('angela107'in search ('angela')and 'angela107'in search ('Ângela'),
"busca 'angela'/'Ângela' acha 'Ângela Souza'")
check ('maria107'not in search ('100%')and 'joao107'not in search ('%'),
'curinga literal não vira curinga SQL (escape único)')
src =read ('blueprints','social.py')
check ("contains = '%' + _like_escape(query) + '%'"in src ,'search_users usa _like_escape (300#63)')

# #65: winner NULL vira unknown, não aborto nem derrota.
with get_db ()as conn :
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, rated, classic_mode, status, winner, termination_reason, fen, history, turn,"
    " time_initial, time_increment, white_time, black_time, last_move_time, created_at)"
    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
    ('beta108b','alice107','bob107','alice107','white','pvp',0 ,'',
    'checkmate',None ,'Xeque-mate!',board .fen (),json .dumps (hist ),'b',300 ,0 ,300.0 ,300.0 ,time .time ()))
    conn .execute (
    "INSERT INTO games (id, white_user, black_user, creator_user, creator_color,"
    " game_type, rated, classic_mode, status, winner, termination_reason, fen, history, turn,"
    " time_initial, time_increment, white_time, black_time, last_move_time, created_at)"
    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)",
    ('beta108c','bob107','alice107','bob107','white','pvp',0 ,'',
    'resigned','white','Desistencia',board .fen (),json .dumps (hist ),'b',300 ,0 ,300.0 ,300.0 ,time .time ()))
limiter ._requests .clear ()
r =alice .get ('/players/alice107')
d =r .get_json ()
check (r .status_code ==200 and d ['stats']['played']==3 
and d ['stats']['wins']==1 and d ['stats']['unknown']==1 and d ['stats']['losses']==1 ,
f"stats com winner NULL: unknown=1, vitória real e derrota real intactas ({d ['stats']})")
by_id ={h ['game_id']:h ['result']for h in d ['history']}
check (by_id .get ('beta108b')=='unknown'and by_id .get ('beta108c')=='loss',
'histórico: xeque-mate sem vencedor é unknown; desistência do adversário é derrota')

# #81: payload extra do clube cortado em 500, agregados com todos.
with get_db ()as conn :
    conn .execute ("INSERT INTO clubs (id, name, leader, privacy, max_members) VALUES (1, 'Clube 107', 'alice107', 'public', 5000)")
    conn .execute ("INSERT INTO club_members (club_id, username, role, checkins) VALUES (1, 'alice107', 'leader', 0)")
    for i in range (504 ):
        u =f'membro107_{i :03d}'
        conn .execute ("INSERT INTO users (username, display_name, password, rating) VALUES (?, ?, 'x', ?)",
        (u ,u ,400 +(i %50 )))
        conn .execute ("INSERT INTO club_members (club_id, username, role, checkins) VALUES (1, ?, 'member', ?)",
        (u ,99 if i ==503 else 0 ))
with get_db ()as conn :
    club =conn .execute ("SELECT * FROM clubs WHERE id = 1").fetchone ()
    extra =social_mod ._club_extra_payload (conn ,club ,'alice107','leader')
check (len (extra ['members_stats'])==500 ,'members_stats cortado em 500')
check (extra ['members_total']==505 and extra ['members_truncated']is True ,
'members_total real (505) com members_truncated')
check (extra ['records']['most_checkins']=='membro107_503',
'agregados usam todos os membros (o último, fora do corte, lidera check-ins)')
check (extra ['records']['best_rating']==449 ,'best_rating sobre todos os membros')

print ()
print (('FALHAS: '+', '.join (errors ))if errors else 'BETA107 OK')
sys .exit (1 if errors else 0 )
