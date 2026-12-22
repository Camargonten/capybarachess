# Beta 294: calibracao 3 partidas qualquer bot + Rei da Lagoa + retroativo.
import itertools, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta294_calib.db')
from core.rating import compute_update, CALIB2_GAMES, retroactive_bermuda_settlement
from core.constants import OFFICIAL_BOTS, CLASSIC_MODES
fails=[]
def check(c,m):
    print(('OK  ' if c else 'FALHA ')+m)
    if not c: fails.append(m)
check(CALIB2_GAMES==3,'calibracao em 3 partidas')
# tabela 400 vs 500/1800/3000
for opp in (500,1800,3000):
    vals=[compute_update(400,400,0,opp,score)['new_rating']-400 for score in (1,.5,0)]
    print(f'400 vs {opp}: V{vals[0]:+d} E{vals[1]:+d} D{vals[2]:+d}')
    check(vals[0]>vals[1]>vals[2],f'ordem V>E>D vs {opp}')
check(compute_update(400,400,0,3000,1)['new_rating']>=compute_update(400,400,0,500,1)['new_rating'],'vencer forte >= vencer fraco')
check(compute_update(400,400,0,3000,0)['new_rating']>compute_update(400,400,0,500,0)['new_rating'],'perder p forte desce menos')
# todas sequencias 3 partidas bots/resultados coerentes
for bots in itertools.product((500,1800,3000),repeat=3):
    for scores in itertools.product((1,.5,0),repeat=3):
        r,base=400,400
        for i,(b,sc) in enumerate(zip(bots,scores)):
            out=compute_update(r,base,i,b,sc); r,base=out['new_rating'],out['base_rating']
        assert 100<=r<=4000,(bots,scores,r)
check(True,'todas 729 sequencias coerentes')
check((13,'Rei da Lagoa',1967,'MD') in OFFICIAL_BOTS,'Rei da Lagoa 1967 selo MD')
# retroativo idempotente
from xadrez import create_app
from tests._csrf_client import install
app=install(create_app()); c=app.test_client()
c.post('/register',json={'username':'retro294','password':'Capy!294xyz'})
from core.db import get_db_connection
conn=get_db_connection(); conn.row_factory=sqlite3.Row
conn.execute("INSERT INTO games (id,white_user,black_user,creator_user,game_type,time_initial,time_increment,status,winner,bot_number,bot_rating,bot_seal,classic_mode,classic_bot_number) VALUES ('retro1','retro294','bot','retro294','bot',600,5,'finished','white',11,3000,'ST','',0)")
conn.commit()
n=retroactive_bermuda_settlement(conn,CLASSIC_MODES); conn.commit()
row=conn.execute("SELECT rating FROM classic_profiles WHERE username='retro294' AND mode='rapid'").fetchone()
check(n>=1 and row and row[0]>400,f'retroativo Fish rapid sobe ({n},{row})')
n2=retroactive_bermuda_settlement(conn,CLASSIC_MODES)
row2=conn.execute("SELECT rating FROM classic_profiles WHERE username='retro294' AND mode='rapid'").fetchone()
check(row2[0]==row[0],'retroativo idempotente')
print('FALHAS',len(fails)); sys.exit(1 if fails else 0)
