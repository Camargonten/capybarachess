"""Beta 294: pedido de amizade pendente, sem aceite automatico."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('DATABASE_PATH', '/tmp/test294-friend.db')
if os.path.exists(os.environ['DATABASE_PATH']):
    os.unlink(os.environ['DATABASE_PATH'])
from xadrez import create_app
from tests._csrf_client import install
erros = []
def check(c, m):
    if not c: erros.append(m)
app = install(create_app()); app.config['TESTING'] = True
ana = app.test_client(); bia = app.test_client()
ana.post('/register', json={'username':'ana294','password':'Capy!294xyz'})
bia.post('/register', json={'username':'bia294','password':'Capy!294xyz'})
r = ana.post('/friends/request', json={'recipient':'bia294'})
check(r.status_code == 200 and not r.get_json().get('accepted'), 'pedido pendente')
# reciproco nao aceita sozinho
r = bia.post('/friends/request', json={'recipient':'ana294'})
check(r.status_code == 200 and not r.get_json().get('accepted'), 'reciproco nao aceita')
check('bia294' not in ana.get('/friends').get_json()['friends'], 'ainda nao amigos')
# notificacao persistida (destinatario loga depois)
notes = bia.get('/notifications').get_json()['notifications']
check(any(n.get('sender') == 'ana294' for n in notes), 'notificacao persistida')
check('ana294' in bia.get('/friends').get_json()['incoming'], 'pendente na caixa')
# duplicado tratado
check(ana.post('/friends/request', json={'recipient':'bia294'}).status_code == 400,
      'duplicado recusado')
# recusar limpa sem amizade
r = bia.post('/friends/respond', json={'sender':'ana294','accept':False})
check(r.status_code == 200, 'recusa ok')
check('ana294' not in bia.get('/friends').get_json()['incoming'], 'recusa limpa')
check('bia294' not in ana.get('/friends').get_json()['friends'], 'sem amizade apos recusa')
print('ERROS:', erros or 'nenhum')
sys.exit(1 if erros else 0)
