"""Beta 175 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: presentes, amigos e mensagens diretas
em blueprints/social.py (taxa do presente 50, recado 200, validade
7 dias, tetos de pendentes 20/50 e caixa 50; pedido de amizade com
validade 30 dias, cooldown de recusa 24 h, tetos 20/50, caixa 50,
lista 500; mensagem de 500 caracteres, pagina 50, denuncia com
motivo 200 e fila do admin 100; rate limits de cada rota na janela
de 60 s). Viraram 34 constantes nomeadas comentadas numa fonte so,
com os MESMOS valores; o SQL executado e identico (interpolacao de
constantes inteiras do modulo). O item 100 segue aberto: restam
clubes nao-economicos, guerras, bloqueio/silencio e demais
blueprints. Textos de erro com o numero escrito seguem literais
(traducoes), como antes.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram e exercita as fronteiras nas rotas reais com banco
descartavel (recado/mensagem/motivo no teto e um acima, taxa exata
e estorno unico, presente vencido/futuro/ilegivel, tetos de
pendentes dos dois lados, cooldown de recusa, pedido vencido,
caixas e paginas nos limites, rating/relogio corrompidos, rate
limits batendo na requisicao seguinte e anonimo recusado).

DATABASE_PATH=/tmp/beta175_backend.db python3 tests/test_beta175_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta175_backend.db')
DB_PATH = os.environ['DATABASE_PATH']
if DB_PATH.startswith('/tmp/') or '.tmp-' in DB_PATH:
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
    'SOCIAL_RATE_WINDOW_SECONDS': 60,
    'SOCIAL_READ_RATE_LIMIT': 60,
    'GIFT_SEND_RATE_LIMIT': 8,
    'GIFT_ACTION_RATE_LIMIT': 15,
    'GIFT_MESSAGE_MAX_CHARS': 200,
    'GIFT_FEE_COINS': 50,
    'GIFT_TTL_DAYS': 7,
    'GIFT_FUTURE_TOLERANCE_DAYS': 1,
    'GIFT_MAX_PENDING_PER_SENDER': 20,
    'GIFT_MAX_PENDING_PER_RECIPIENT': 50,
    'GIFT_INBOX_LIMIT': 50,
    'GIFT_INVENTORY_WRITE_ATTEMPTS': 10,
    'FRIEND_REQUEST_SEND_RATE_LIMIT': 10,
    'FRIEND_ACTION_RATE_LIMIT': 15,
    'FRIEND_REQUEST_TTL_DAYS': 30,
    'FRIEND_REQUEST_FUTURE_TOLERANCE_DAYS': 1,
    'FRIEND_DECLINE_COOLDOWN_HOURS': 24,
    'FRIEND_MAX_PENDING_SENT': 20,
    'FRIEND_MAX_PENDING_RECEIVED': 50,
    'FRIEND_INBOX_LIMIT': 50,
    'FRIENDS_LIST_LIMIT': 500,
    'FRIEND_RATING_FALLBACK': 400,
    'ACTIVE_GAMES_DISCOVERY_LIMIT': 20,
    'ACTIVE_GAMES_FUTURE_TOLERANCE_DAYS': 1,
    'ACTIVE_GAMES_TIME_INITIAL_FALLBACK': 180,
    'ACTIVE_GAMES_TIME_INCREMENT_FALLBACK': 2,
    'DIRECT_MESSAGE_RATE_LIMIT': 90,
    'DIRECT_MESSAGE_MAX_CHARS': 500,
    'DIRECT_MESSAGE_PAGE_LIMIT': 50,
    'DIRECT_MESSAGE_ACTION_RATE_LIMIT': 30,
    'DIRECT_MESSAGE_REPORT_RATE_LIMIT': 10,
    'DIRECT_MESSAGE_REPORT_REASON_MAX_CHARS': 200,
    'MESSAGE_REPORTS_QUEUE_LIMIT': 100,
    'MESSAGE_REPORTS_QUEUE_RATE_LIMIT': 30,
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) >= 2, f'{nome} usada alem da definicao')
check(social_src.count('SOCIAL_RATE_WINDOW_SECONDS') == 69,  # Beta 179: +16 rotas chat/desafio/enquete/evento/torneio/export
      'janela de 60s nas 14 rotas do dominio + 10 do dominio da '
      'Beta 176 + mencao no comentario + definicao')
check(social_src.count('GIFT_TTL_DAYS') == 5,
      'validade do presente na varredura/caixa/janela/resposta + def.')
check(social_src.count('FRIEND_REQUEST_TTL_DAYS') == 7,
      'validade do pedido em 6 pontos + definicao')
check(social_src.count('DIRECT_MESSAGE_MAX_CHARS') == 4,
      'teto da mensagem em envio/edicao/snapshot + definicao')
for literal in ("max_requests=8, window_seconds=60",
                "len(data.get('message', '')) > 200",
                "    fee = 50\n",
                "gr.created_at AS TEXT) BETWEEN datetime('now', '-7 days')",
                "fr.created_at AS TEXT) BETWEEN datetime('now', '-30 days')",
                "_pending_sender >= 20", "_pending_recipient >= 50",
                "gift['created_at'], days=7", "reverse['created_at'], days=30",
                "existing['created_at'], days=30", "req['created_at'], days=30",
                "for _attempt in range(GAME_MISSION_PROGRESS_RETRY_ATTEMPTS):",
                "_dt_friend.timedelta(hours=24)",
                "_safe_int(pending_sent) >= 20",
                "_safe_int(pending_received) >= 50",
                "LIMIT 500\n", "LIMIT 20\n",
                "_safe_int(row['time_initial'], 180)",
                "_safe_int(row['time_increment'], 2)",
                "max_requests=90, window_seconds=60",
                "len(content) > 500", "len(reason) > 200",
                "['content'])[:500]",
                "DESC LIMIT 100",
                "CAST(id AS INTEGER) ASC LIMIT 50",
                "CAST(id AS INTEGER) DESC LIMIT 50"):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')

import blueprints.social as social_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')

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
        ('POST', '/gifts', {'recipient': 'x', 'item_id': 'banner_pawn'}),
        ('POST', '/gifts/respond', {'gift_id': 1, 'accept': True}),
        ('POST', '/gifts/cancel', {'gift_id': 1}),
        ('POST', '/friends/request', {'recipient': 'x'}),
        ('POST', '/friends/respond', {'sender': 'x', 'accept': True}),
        ('GET', '/friends', None),
        ('GET', '/friends/active_games', None),
        ('GET', '/notifications', None),
        ('POST', '/messages', {'recipient': 'x', 'content': 'oi'}),
        ('GET', '/messages?friend=x', None),
        ('POST', '/messages/1/delete', {}),
        ('POST', '/messages/1/edit', {'content': 'oi'}),
        ('POST', '/messages/1/report', {})):
    r = getattr(anon, metodo.lower())(rota, json=corpo) \
        if corpo is not None else getattr(anon, metodo.lower())(rota)
    check(r.status_code == 401,
          f'anonimo em {metodo} {rota} -> 401 (={r.status_code})')
r = anon.get('/admin/message-reports')
check(r.status_code in (401, 404),
      f'anonimo na fila de denuncias sem oraculo (={r.status_code})')

alice = app.test_client()
bob = app.test_client()
carol = app.test_client()
limpa_limites()
for cliente, nome in ((alice, 'alice175'), (bob, 'bob175'),
                      (carol, 'carol175')):
    check(cliente.post('/register', json={
        'username': nome, 'password': 'senha-forte-175'}).status_code == 200,
        f'registro {nome}')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


ex("UPDATE users SET coins=100000 WHERE username LIKE '%175'")
ex("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")

# Amizade alice-bob pelo fluxo real.
limpa_limites()
check(alice.post('/friends/request',
                 json={'recipient': 'bob175'}).status_code == 200,
      'pedido de amizade enviado')
check(bob.post('/friends/respond',
               json={'sender': 'alice175', 'accept': True}).status_code == 200,
      'pedido de amizade aceito')

# Presente: recado no teto cobra preco+taxa exatos; um acima recusa
# sem cobrar; nao-amigo recusa; duplicado pendente recusa.
limpa_limites()
saldo0 = um("SELECT coins FROM users WHERE username='alice175'")
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_pawn',
                               'message': 'x' * 201})
check(r.status_code == 400
      and um("SELECT coins FROM users WHERE username='alice175'") == saldo0,
      'recado de 201 recusado sem cobrar')
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_pawn',
                               'message': 'x' * 200})
d = r.get_json()
check(r.status_code == 200 and d['total_charged'] == 80
      and um("SELECT coins FROM users WHERE username='alice175'")
      == saldo0 - 80,
      f'recado de 200 aceito, cobra 30+50=80 (Beta 294) ({d})')
gift1 = d['gift_id']
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_pawn'})
check(r.status_code == 409, 'presente duplicado pendente recusado')
r = alice.post('/gifts', json={'recipient': 'carol175',
                               'item_id': 'banner_rook'})
check(r.status_code == 403, 'presente p/ nao-amigo recusado')

# Cancelamento estorna uma vez so; segundo e 404 sem estorno duplo.
limpa_limites()
r = alice.post('/gifts/cancel', json={'gift_id': gift1})
d = r.get_json()
check(r.status_code == 200 and d['refunded'] == 80
      and um("SELECT coins FROM users WHERE username='alice175'") == saldo0,
      f'cancelamento estorna os 80 exatos ({d})')
r = alice.post('/gifts/cancel', json={'gift_id': gift1})
check(r.status_code == 404
      and um("SELECT coins FROM users WHERE username='alice175'") == saldo0,
      'segundo cancelamento e 404 sem estorno duplo')
r = bob.post('/gifts/cancel', json={'gift_id': gift1})
check(r.status_code == 404, 'destinatario nao cancela presente alheio')

# Aceite entrega o item; recusa estorna.
limpa_limites()
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_pawn'})
gift2 = r.get_json()['gift_id']
r = bob.post('/gifts/respond', json={'gift_id': gift2, 'accept': True})
check(r.status_code == 200
      and 'banner_pawn' in um(
          "SELECT inventory FROM users WHERE username='bob175'"),
      'aceite entrega o item ao inventario')
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_rook'})
gift3 = r.get_json()['gift_id']
saldo1 = um("SELECT coins FROM users WHERE username='alice175'")
r = bob.post('/gifts/respond', json={'gift_id': gift3, 'accept': False})
check(r.status_code == 200
      and um("SELECT coins FROM users WHERE username='alice175'")
      == saldo1 + 310,
      'recusa estorna preco+taxa (260+50, Beta 294)')

# Presente vencido (8 dias), futuro distante e data ilegivel expiram
# na resposta com estorno unico; dentro da validade (6 dias) aceita.
for rotulo, quando in (('vencido ha 8 dias', "datetime('now','-8 days')"),
                       ('futuro alem da tolerancia',
                        "datetime('now','+2 days')"),
                       ('data ilegivel', "'lixo'")):
    ex("INSERT INTO gift_requests (sender,recipient,item_id,message,"
       "item_price,fee,status,created_at) VALUES ('alice175','bob175',"
       f"'banner_knight','',50,50,'pending',{quando})")
    gid = um("SELECT MAX(id) FROM gift_requests")
    saldo = um("SELECT coins FROM users WHERE username='alice175'")
    limpa_limites()
    r = bob.post('/gifts/respond', json={'gift_id': gid, 'accept': True})
    check(r.status_code == 410
          and um("SELECT coins FROM users WHERE username='alice175'")
          == saldo + 100
          and um("SELECT status FROM gift_requests WHERE id=?", (gid,))
          == 'expired',
          f'presente {rotulo} expira com estorno unico')
    r = bob.post('/gifts/respond', json={'gift_id': gid, 'accept': True})
    check(r.status_code == 404
          and um("SELECT coins FROM users WHERE username='alice175'")
          == saldo + 100,
          f'presente {rotulo} nao estorna de novo')

# Tetos de pendentes: 20 do remetente e 50 do destinatario barram.
ex("DELETE FROM gift_requests WHERE status='pending'")
for i in range(20):
    ex("INSERT INTO gift_requests (sender,recipient,item_id,message,"
       "item_price,fee,status) VALUES ('alice175','bob175',?, '',10,50,"
       "'pending')", (f'item_fake_{i}',))
limpa_limites()
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_queen'})
check(r.status_code == 429, 'teto de 20 pendentes do remetente barra')
ex("DELETE FROM gift_requests WHERE status='pending'")
for i in range(50):
    ex("INSERT INTO gift_requests (sender,recipient,item_id,message,"
       "item_price,fee,status) VALUES (?, 'bob175','banner_queen','',"
       "10,50,'pending')", (f'fake175_{i}',))
r = alice.post('/gifts', json={'recipient': 'bob175',
                               'item_id': 'banner_queen'})
check(r.status_code == 429, 'teto de 50 pendentes do destinatario barra')
# Caixa de presentes mostra no maximo 50, mesmo com 55 pendentes.
for i in range(50, 55):
    ex("INSERT INTO users (username,password) VALUES (?, 'x')",
       (f'fake175_{i}',))
    ex("INSERT INTO gift_requests (sender,recipient,item_id,message,"
       "item_price,fee,status) VALUES (?, 'bob175','banner_queen','',"
       "10,50,'pending')", (f'fake175_{i}',))
for i in range(50):
    ex("INSERT OR IGNORE INTO users (username,password) VALUES (?, 'x')",
       (f'fake175_{i}',))
limpa_limites()
r = bob.get('/notifications')
check(r.status_code == 200 and len(r.get_json()['gifts']) == 50,
      'caixa de presentes limitada a 50')
ex("DELETE FROM gift_requests WHERE status='pending'")

# Amizade: cooldown de recusa (recente barra, 25 h libera), pedido
# vencido nao trava o par, resposta a vencido expira sem amizade.
ex("INSERT INTO friend_requests (sender,recipient,status,created_at) "
   "VALUES ('carol175','alice175','declined',datetime('now','-1 hour'))")
limpa_limites()
r = carol.post('/friends/request', json={'recipient': 'alice175'})
check(r.status_code == 429, 'repedido dentro do cooldown de 24h barra')
ex("UPDATE friend_requests SET created_at=datetime('now','-25 hours') "
   "WHERE sender='carol175' AND recipient='alice175'")
r = carol.post('/friends/request', json={'recipient': 'alice175'})
check(r.status_code == 200, 'repedido apos 25h e aceito')
ex("UPDATE friend_requests SET status='pending',"
   "created_at=datetime('now','-31 days') "
   "WHERE sender='carol175' AND recipient='alice175'")
r = alice.post('/friends/respond',
               json={'sender': 'carol175', 'accept': True})
check(r.status_code == 404
      and um("SELECT status FROM friend_requests WHERE "
             "sender='carol175' AND recipient='alice175'") == 'expired',
      'responder pedido de 31 dias expira sem virar amizade')
r = carol.post('/friends/request', json={'recipient': 'alice175'})
check(r.status_code == 200, 'pedido vencido nao trava o par p/ sempre')

# Tetos de pedidos: 20 enviados e 50 recebidos barram; caixa de
# recebidos limitada a 50 mesmo com 55 pendentes validos.
ex("DELETE FROM friend_requests WHERE status='pending'")
for i in range(20):
    ex("INSERT INTO friend_requests (sender,recipient,status) VALUES "
       "('alice175', ?, 'pending')", (f'alvo175_{i}',))
limpa_limites()
r = alice.post('/friends/request', json={'recipient': 'carol175'})
check(r.status_code == 429, 'teto de 20 pedidos enviados barra')
ex("DELETE FROM friend_requests WHERE status='pending'")
for i in range(55):
    ex("INSERT OR IGNORE INTO users (username,password) VALUES (?, 'x')",
       (f'ped175_{i}',))
    ex("INSERT INTO friend_requests (sender,recipient,status) VALUES "
       "(?, 'alice175', 'pending')", (f'ped175_{i}',))
r = carol.post('/friends/request', json={'recipient': 'alice175'})
check(r.status_code == 429, 'teto de 50 pedidos recebidos barra')
r = alice.get('/friends')
d = r.get_json()
check(r.status_code == 200 and len(d['incoming']) == 50,
      'caixa de pedidos recebidos limitada a 50')
r = alice.get('/notifications')
check(len(r.get_json()['notifications']) == 50,
      'notificacoes de pedidos limitadas a 50')
ex("DELETE FROM friend_requests WHERE status='pending'")

# Rating corrompido do amigo volta ao padrao no payload.
ex("UPDATE users SET rating='lixo' WHERE username='bob175'")
limpa_limites()
d = alice.get('/friends').get_json()
detalhe = [x for x in d['friend_details']
           if x['username'] == 'bob175'][0]
check(detalhe['rating'] == 400,
      f"rating corrompido saneado p/ 400 (={detalhe['rating']})")
ex("UPDATE users SET rating=400 WHERE username='bob175'")

# Partidas ao vivo: teto de 20 e relogio corrompido saneado.
for i in range(25):
    ex("INSERT INTO games (id,white_user,black_user,creator_user,"
       "game_type,status,fen,history,time_initial,time_increment,"
       "updated_at) VALUES (?, 'alice175','bob175','alice175','pvp',"
       "'active','x','[]','lixo','lixo',CURRENT_TIMESTAMP)",
       (f'g175_{i}',))
limpa_limites()
d = carol.get('/friends/active_games').get_json()
check(len(d['games']) == 20, 'descoberta de partidas limitada a 20')
check(d['games'][0]['time_initial'] == 180
      and d['games'][0]['time_increment'] == 2,
      'relogio corrompido saneado p/ 180+2')
ex("DELETE FROM games WHERE id LIKE 'g175_%'")

# Mensagens: 500 aceita, 501 recusa (envio e edicao); pagina de 50
# com as ultimas; denuncia com motivo no teto e snapshot truncado.
limpa_limites()
r = alice.post('/messages', json={'sender': 'alice175',
                                  'recipient': 'bob175',
                                  'content': 'a' * 501})
check(r.status_code == 400, 'mensagem de 501 recusada')
r = alice.post('/messages', json={'sender': 'alice175',
                                  'recipient': 'bob175',
                                  'content': 'a' * 500})
check(r.status_code == 200, 'mensagem de 500 aceita')
mid = um("SELECT MAX(id) FROM messages")
r = alice.post(f'/messages/{mid}/edit', json={'content': 'b' * 501})
check(r.status_code == 400, 'edicao de 501 recusada')
r = alice.post(f'/messages/{mid}/edit', json={'content': 'b' * 500})
check(r.status_code == 200, 'edicao de 500 aceita')
r = alice.post('/messages', json={'sender': 'alice175',
                                  'recipient': 'carol175',
                                  'content': 'oi'})
check(r.status_code == 403, 'mensagem p/ nao-amigo recusada')
for i in range(55):
    ex("INSERT INTO messages (sender,recipient,content) VALUES "
       "('bob175','alice175',?)", (f'msg175_{i}',))
limpa_limites()
d = alice.get('/messages?friend=bob175&user=alice175').get_json()
check(len(d['messages']) == 50
      and d['messages'][-1]['content'] == 'msg175_54',
      'conversa devolve as ultimas 50')
primeiro = d['messages'][0]['id']
d2 = alice.get(f'/messages?friend=bob175&user=alice175&after={primeiro - 1}').get_json()
check(len(d2['messages']) == 50, 'pagina apos id limitada a 50')
ex("INSERT INTO messages (sender,recipient,content) VALUES "
   "('bob175','alice175',?)", ('c' * 600,))
mid2 = um("SELECT MAX(id) FROM messages")
limpa_limites()
r = alice.post(f'/messages/{mid2}/report',
               json={'reason': 'r' * 201})
check(r.status_code == 400, 'motivo de denuncia de 201 recusado')
r = alice.post(f'/messages/{mid2}/report',
               json={'reason': 'r' * 200})
check(r.status_code == 200
      and len(um("SELECT content_snapshot FROM message_reports "
                 "WHERE message_id=?", (mid2,))) == 500,
      'motivo de 200 aceito e snapshot truncado em 500')
r = bob.post(f'/messages/{mid2}/report', json={})
check(r.status_code == 404, 'autor nao denuncia a propria mensagem')

# Fila do admin limitada a 100; nao-admin recebe 404 sem oraculo.
for i in range(105):
    ex("INSERT OR IGNORE INTO message_reports (message_id,reporter,"
       "reported_user,content_snapshot,reason) VALUES (?, ?, 'bob175',"
       "'x','')", (900000 + i, f'rep175_{i}'))
ex("UPDATE users SET is_admin=1 WHERE username='alice175'")
limpa_limites()
r = alice.get('/admin/message-reports')
check(r.status_code == 200 and len(r.get_json()['reports']) == 100,
      'fila de denuncias limitada a 100')
r = bob.get('/admin/message-reports')
check(r.status_code == 404, 'nao-admin na fila recebe 404')
ex("UPDATE users SET is_admin=0 WHERE username='alice175'")

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post('/gifts', json={
    'recipient': 'ninguem175', 'item_id': 'banner_pawn'}).status_code
    for _ in range(9)]
check(codigos[:8] == [404] * 8 and codigos[8] == 429,
      'envio de presente: 8 passam, o 9o e 429')
limpa_limites()
codigos = [carol.post('/friends/request', json={
    'recipient': 'ninguem175'}).status_code for _ in range(11)]
check(codigos[:10] == [404] * 10 and codigos[10] == 429,
      'pedido de amizade: 10 passam, o 11o e 429')
limpa_limites()
codigos = [alice.post('/messages/999999/report',
                      json={}).status_code for _ in range(11)]
check(codigos[:10] == [404] * 10 and codigos[10] == 429,
      'denuncia: 10 passam, a 11a e 429')
limpa_limites()
codigos = [alice.post('/messages/999999/delete',
                      json={}).status_code for _ in range(31)]
check(codigos[:30] == [404] * 30 and codigos[30] == 429,
      'apagar mensagem: 30 passam, a 31a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
