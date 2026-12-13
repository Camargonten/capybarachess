"""Beta 176 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: bloqueio, silencio e preferencias de
privacidade (opt-out de desafio direto e presenca invisivel) em
blueprints/social.py. Os tetos de bloqueio/mute (500 por conta,
antes soltos no meio do arquivo como _USER_BLOCKS_MAX/_USER_MUTES_MAX)
e os rate limits das 10 rotas (escrita 20, leitura/lista 60, janela
de 60 s reusando SOCIAL_RATE_WINDOW_SECONDS) viraram 7 constantes
nomeadas comentadas numa fonte so, com os MESMOS valores; o AST
normalizado (constantes substituidas pelos valores, definicoes
removidas) e identico ao baseline da Beta 175. O item 100 segue
aberto: restam clubes nao-economicos, guerras e demais blueprints.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram e exercita as fronteiras nas rotas reais com banco
descartavel (teto de 500 dos dois lados, lista limitada ao teto,
re-bloquear no teto idempotente, bloqueio desfazendo amizade e
desafio pendente, mute sem desfazer amizade, preferencia so com
bool de verdade, opt-out/invisivel expirando convite pendente,
valor corrompido da preferencia lendo ligado (fail-closed), rate limits batendo na requisicao
seguinte e anonimo recusado sem oraculo).

DATABASE_PATH=~/workspace/capybara-chess/beta176-backend.db \\
    python3 tests/test_beta176_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta176-backend.db'))
DB_PATH = os.environ['DATABASE_PATH']
if 'beta271' in os.path.basename(DB_PATH):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(DB_PATH + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- auditoria estatica: valores, usos, nenhum literal antigo ---------
social_src = read('blueprints', 'social.py')
ESPERADAS = {
    'USER_BLOCKS_MAX': 500,
    'USER_MUTES_MAX': 500,
    'USER_BLOCK_ACTION_RATE_LIMIT': 20,
    'USER_MUTE_ACTION_RATE_LIMIT': 20,
    'PRIVACY_LIST_RATE_LIMIT': 60,
    'PRIVACY_PREFERENCE_READ_RATE_LIMIT': 60,
    'PRIVACY_PREFERENCE_WRITE_RATE_LIMIT': 20,
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) >= 2, f'{nome} usada alem da definicao')
check(social_src.count('USER_BLOCK_ACTION_RATE_LIMIT') == 3,
      'teto de escrita do bloqueio em bloquear/desbloquear + definicao')
check(social_src.count('USER_MUTE_ACTION_RATE_LIMIT') == 3,
      'teto de escrita do mute em silenciar/dessilenciar + definicao')
check(social_src.count('PRIVACY_LIST_RATE_LIMIT') == 3,
      'teto das listas em bloqueados/silenciados + definicao')
check(social_src.count('PRIVACY_PREFERENCE_READ_RATE_LIMIT') == 3,
      'teto de leitura das preferencias em opt-out/invisivel + def.')
check(social_src.count('PRIVACY_PREFERENCE_WRITE_RATE_LIMIT') == 3,
      'teto de escrita das preferencias em opt-out/invisivel + def.')
check(social_src.count('USER_BLOCKS_MAX') == 3,
      'teto de bloqueios em escrita/lista + definicao')
check(social_src.count('USER_MUTES_MAX') == 3,
      'teto de mutes em escrita/lista + definicao')
for literal in ('_USER_BLOCKS_MAX', '_USER_MUTES_MAX'):
    check(literal not in social_src,
          f'definicao solta antiga fora do dominio: {literal}')

import blueprints.social as social_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.SOCIAL_RATE_WINDOW_SECONDS == 60,
      'janela reusada da Beta 175 segue 60 s')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


anon = app.test_client()
limpa_limites()
for metodo, rota, corpo in (
        ('POST', '/users/block', {'username': 'x'}),
        ('POST', '/users/unblock', {'username': 'x'}),
        ('GET', '/users/blocked', None),
        ('POST', '/users/mute', {'username': 'x'}),
        ('POST', '/users/unmute', {'username': 'x'}),
        ('GET', '/users/muted', None),
        ('GET', '/challenges/direct/opt-out', None),
        ('POST', '/challenges/direct/opt-out', {'opt_out': True}),
        ('GET', '/presence/invisible', None),
        ('POST', '/presence/invisible', {'invisible': True})):
    r = getattr(anon, metodo.lower())(rota, json=corpo) \
        if corpo is not None else getattr(anon, metodo.lower())(rota)
    check(r.status_code == 401,
          f'anonimo em {metodo} {rota} -> 401 (={r.status_code})')

alice = app.test_client()
bob = app.test_client()
carol = app.test_client()
limpa_limites()
for cliente, nome in ((alice, 'alice176'), (bob, 'bob176'),
                      (carol, 'carol176')):
    check(cliente.post('/register', json={
        'username': nome, 'password': 'senha-forte-176'}).status_code == 200,
        f'registro {nome}')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


# Bloqueio: si mesmo e inexistente recusam sem gravar; bloquear
# desfaz amizade/pedido e recusa desafio pendente do par; repetir
# e idempotente; desbloquear e idempotente e so tira o proprio.
limpa_limites()
r = alice.post('/users/block', json={'username': 'alice176'})
check(r.status_code == 400, 'bloquear a si mesmo recusado')
r = alice.post('/users/block', json={'username': 'ninguem176'})
check(r.status_code == 404, 'bloquear inexistente e 404')
ex("INSERT INTO friend_requests (sender,recipient,status) VALUES "
   "('alice176','bob176','accepted')")
ex("INSERT INTO direct_challenges (sender,recipient,status) VALUES "
   "('bob176','alice176','pending')")
r = alice.post('/users/block', json={'username': 'bob176'})
check(r.status_code == 200 and r.get_json()['blocked'] is True
      and um("SELECT COUNT(*) FROM friend_requests WHERE "
             "sender='alice176' AND recipient='bob176'") == 0
      and um("SELECT status FROM direct_challenges WHERE "
             "sender='bob176' AND recipient='alice176'") == 'declined',
      'bloquear desfaz amizade e recusa desafio pendente do par')
r = alice.post('/users/block', json={'username': 'bob176'})
check(r.status_code == 200
      and um("SELECT COUNT(*) FROM user_blocks WHERE "
             "blocker='alice176' AND blocked='bob176'") == 1,
      're-bloquear e idempotente (uma linha so)')
r = bob.post('/users/unblock', json={'username': 'alice176'})
check(r.status_code == 200
      and um("SELECT COUNT(*) FROM user_blocks WHERE "
             "blocker='alice176'") == 1,
      'desbloquear nao tira o bloqueio do outro')
d = alice.get('/users/blocked').get_json()
check(d['blocked'] == ['bob176'], 'lista de bloqueados so a propria')
r = alice.post('/users/unblock', json={'username': 'bob176'})
check(r.status_code == 200 and r.get_json()['blocked'] is False,
      'desbloquear funciona')
r = alice.post('/users/unblock', json={'username': 'bob176'})
check(r.status_code == 200, 'desbloquear de novo e idempotente')

# Teto de 500 bloqueios: o 501o novo barra com 429, re-bloquear quem
# ja esta na lista no teto segue idempotente e a lista para em 500
# mesmo com 505 linhas legadas.
for i in range(505):
    ex("INSERT OR IGNORE INTO user_blocks (blocker,blocked) VALUES "
       "('alice176', ?)", (f'bloq176_{i}',))
limpa_limites()
r = alice.post('/users/block', json={'username': 'carol176'})
check(r.status_code == 429
      and um("SELECT COUNT(*) FROM user_blocks WHERE "
             "blocker='alice176' AND blocked='carol176'") == 0,
      'bloqueio alem do teto de 500 barra sem gravar')
ex("INSERT OR IGNORE INTO users (username,password) VALUES "
   "('bloq176_0','x')")
r = alice.post('/users/block', json={'username': 'bloq176_0'})
check(r.status_code == 200, 're-bloquear no teto segue idempotente')
d = alice.get('/users/blocked').get_json()
check(len(d['blocked']) == 500, 'lista de bloqueados limitada a 500')
ex("DELETE FROM user_blocks WHERE blocker='alice176'")

# Mute: si mesmo/inexistente recusam; silenciar NAO desfaz amizade
# (isso e o bloqueio); repetir e dessilenciar sao idempotentes.
limpa_limites()
r = alice.post('/users/mute', json={'username': 'alice176'})
check(r.status_code == 400, 'silenciar a si mesmo recusado')
r = alice.post('/users/mute', json={'username': 'ninguem176'})
check(r.status_code == 404, 'silenciar inexistente e 404')
ex("INSERT INTO friend_requests (sender,recipient,status) VALUES "
   "('alice176','bob176','accepted')")
r = alice.post('/users/mute', json={'username': 'bob176'})
check(r.status_code == 200 and r.get_json()['muted'] is True
      and um("SELECT COUNT(*) FROM friend_requests WHERE "
             "sender='alice176' AND recipient='bob176' "
             "AND status='accepted'") == 1,
      'silenciar nao desfaz a amizade')
r = alice.post('/users/mute', json={'username': 'bob176'})
check(r.status_code == 200
      and um("SELECT COUNT(*) FROM user_mutes WHERE "
             "muter='alice176' AND muted='bob176'") == 1,
      're-silenciar e idempotente (uma linha so)')
d = alice.get('/users/muted').get_json()
check(d['muted'] == ['bob176'], 'lista de silenciados so a propria')
r = alice.post('/users/unmute', json={'username': 'bob176'})
check(r.status_code == 200 and r.get_json()['muted'] is False,
      'dessilenciar funciona')
r = alice.post('/users/unmute', json={'username': 'bob176'})
check(r.status_code == 200, 'dessilenciar de novo e idempotente')

# Teto de 500 mutes: o 501o novo barra, re-silenciar no teto segue
# idempotente e a lista para em 500 mesmo com 505 linhas legadas.
for i in range(505):
    ex("INSERT OR IGNORE INTO user_mutes (muter,muted) VALUES "
       "('alice176', ?)", (f'mudo176_{i}',))
limpa_limites()
r = alice.post('/users/mute', json={'username': 'carol176'})
check(r.status_code == 429
      and um("SELECT COUNT(*) FROM user_mutes WHERE "
             "muter='alice176' AND muted='carol176'") == 0,
      'mute alem do teto de 500 barra sem gravar')
ex("INSERT OR IGNORE INTO users (username,password) VALUES "
   "('mudo176_0','x')")
r = alice.post('/users/mute', json={'username': 'mudo176_0'})
check(r.status_code == 200, 're-silenciar no teto segue idempotente')
d = alice.get('/users/muted').get_json()
check(len(d['muted']) == 500, 'lista de silenciados limitada a 500')
ex("DELETE FROM user_mutes WHERE muter='alice176'")

# Preferencias: so bool de verdade e so o campo conhecido; ligar
# opt-out/invisivel expira convite pendente recebido; valor
# corrompido na conta nao vira preferencia ligada nem 500.
limpa_limites()
for rota, campo in (('/challenges/direct/opt-out', 'opt_out'),
                    ('/presence/invisible', 'invisible')):
    d = alice.get(rota).get_json()
    check(d[campo] is False, f'{campo} comeca desligado')
    for corpo in ({campo: 'true'}, {campo: 1}, {campo: True, 'x': 1},
                  {}):
        r = alice.post(rota, json=corpo)
        check(r.status_code == 400,
              f'{campo} recusa corpo invalido {corpo}')
ex("INSERT INTO direct_challenges (sender,recipient,status) VALUES "
   "('carol176','alice176','pending')")
r = alice.post('/challenges/direct/opt-out', json={'opt_out': True})
check(r.status_code == 200
      and alice.get('/challenges/direct/opt-out').get_json()['opt_out']
      is True
      and um("SELECT status FROM direct_challenges WHERE "
             "sender='carol176' AND recipient='alice176'") == 'expired',
      'ligar opt-out expira convite pendente recebido')
r = alice.post('/challenges/direct/opt-out', json={'opt_out': False})
check(r.status_code == 200, 'desligar opt-out funciona')
ex("INSERT INTO direct_challenges (sender,recipient,status) VALUES "
   "('carol176','alice176','pending')")
r = alice.post('/presence/invisible', json={'invisible': True})
check(r.status_code == 200
      and alice.get('/presence/invisible').get_json()['invisible']
      is True
      and um("SELECT COUNT(*) FROM direct_challenges WHERE "
             "sender='carol176' AND recipient='alice176' "
             "AND status='pending'") == 0,
      'ligar invisivel expira convite pendente recebido')
r = alice.post('/presence/invisible', json={'invisible': False})
check(r.status_code == 200, 'desligar invisivel funciona')
ex("UPDATE users SET direct_challenges_opt_out='lixo', "
   "presence_invisible='lixo' WHERE username='alice176'")
limpa_limites()
check(alice.get('/challenges/direct/opt-out').get_json()['opt_out']
      is True, 'opt-out corrompido le como ligado (fail-closed)')
check(alice.get('/presence/invisible').get_json()['invisible']
      is True, 'invisivel corrompido le como ligado (fail-closed)')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post('/users/block', json={
    'username': 'ninguem176'}).status_code for _ in range(21)]
check(codigos[:20] == [404] * 20 and codigos[20] == 429,
      'bloquear: 20 passam, o 21o e 429')
limpa_limites()
codigos = [alice.post('/users/mute', json={
    'username': 'ninguem176'}).status_code for _ in range(21)]
check(codigos[:20] == [404] * 20 and codigos[20] == 429,
      'silenciar: 20 passam, o 21o e 429')
limpa_limites()
codigos = [alice.post('/challenges/direct/opt-out', json={
    'opt_out': False}).status_code for _ in range(21)]
check(codigos[:20] == [200] * 20 and codigos[20] == 429,
      'gravar preferencia: 20 passam, a 21a e 429')
limpa_limites()
codigos = [alice.get('/users/blocked').status_code for _ in range(61)]
check(codigos[:60] == [200] * 60 and codigos[60] == 429,
      'lista de bloqueados: 60 passam, a 61a e 429')
limpa_limites()
codigos = [alice.get('/presence/invisible').status_code
           for _ in range(61)]
check(codigos[:60] == [200] * 60 and codigos[60] == 429,
      'ler preferencia: 60 passam, a 61a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
