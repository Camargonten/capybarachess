"""Beta 299: latencia — pedido de amizade fundido e escrita da
simulacao Bermuda so dos bots mudados.

1. POST /friends/request: existencia dos dois, bloqueio nos dois
   sentidos, amizade e tetos de pendentes numa consulta so (antes
   7 idas ao banco so nessas checagens; total 13 SQL medido na 298
   -> teto 9 aqui). Ordem e textos das respostas identicos,
   bloqueio mutuo devolve 'out' como o block_between da Beta 147.
2. simulate_classic_bots: UPDATE por lote (CASE) so dos bots cujo
   rating a simulacao mudou de verdade, com a mesma guarda por bot
   da Beta 65 (rating = valor lido no inicio). Antes: um UPDATE por
   bot (711) a cada rodada vencida (>=10 min) dentro da trava do
   ranking Bermuda.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
import core.db as dbmod  # noqa: E402
import blueprints.user as user_bp  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!299xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PW})
    if r.status_code == 409:  # rerun no mesmo banco local
        r = c.post('/login', json={'username': name, 'password': PW})
    assert r.status_code == 200, (name, r.status_code, r.data[:120])
    return c


# contagem de SQL (mesmo metodo da medicao das Betas 297/298)
_stats = {'sql': 0, 'queries': []}
_orig_get_conn = dbmod.get_db_connection


def _counting_conn():
    conn = _orig_get_conn()
    try:
        conn.set_trace_callback(
            lambda s: (_stats.__setitem__('sql', _stats['sql'] + 1),
                       _stats['queries'].append(s)))
    except Exception:
        pass
    return conn


dbmod.get_db_connection = _counting_conn


def counted(fn):
    _stats['sql'] = 0
    _stats['queries'] = []
    result = fn()
    return result, _stats['sql'], list(_stats['queries'])


def block(a, b):
    with get_db() as conn:
        conn.execute("INSERT INTO user_blocks (blocker, blocked) VALUES (?, ?)", (a, b))


def unblock(a, b):
    with get_db() as conn:
        conn.execute("DELETE FROM user_blocks WHERE blocker=? AND blocked=?", (a, b))


def friend_row(sender, recipient, status='pending', age_days=0):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO friend_requests (sender, recipient, status, created_at) "
            f"VALUES (?, ?, ?, datetime('now', '-{int(age_days)} days'))",
            (sender, recipient, status))


def clear_friend_rows(a, b):
    with get_db() as conn:
        conn.execute(
            "DELETE FROM friend_requests WHERE (sender=? AND recipient=?) "
            "OR (sender=? AND recipient=?)", (a, b, b, a))


# --- 1. pedido de amizade: comportamento identico, SQL fundido ---
ana = client('ana299')
bia = client('bia299')
cy = client('cy299')
dio = client('dio299')

r, sql_n, _ = counted(lambda: ana.post('/friends/request', json={'recipient': 'bia299'}))
check(r.status_code == 200 and (r.get_json() or {}).get('success') is True,
      f'pedido normal segue 200 ({r.status_code})')
check(sql_n <= 9, f'pedido de amizade fundido: {sql_n} SQL (298: 13)')

r = ana.post('/friends/request', json={'recipient': 'bia299'})
check(r.status_code == 400 and 'já enviado' in (r.get_json() or {}).get('error', ''),
      'pendente no mesmo sentido segue "Pedido já enviado"')

r = ana.post('/friends/request', json={'recipient': 'ninguem299'})
check(r.status_code == 404 and (r.get_json() or {}).get('error') == 'Usuário não encontrado.',
      'destinatario inexistente segue 404 generico')

# reverso pendente (par isolado): dio ja pediu p/ cy; cy pedir p/
# dio NAO aceita sozinho — fica pendente p/ aceitar/recusar (Beta 294)
clear_friend_rows('cy299', 'dio299')
friend_row('dio299', 'cy299', 'pending')
r = cy.post('/friends/request', json={'recipient': 'dio299'})
j = r.get_json() or {}
check(r.status_code == 200 and j.get('pending_incoming') is True and j.get('accepted') is False,
      'reverso pendente segue pending_incoming (nao aceita sozinho)')
clear_friend_rows('cy299', 'dio299')

# aceite e pedido de novo -> ja amigo
bia.post('/friends/respond', json={'sender': 'ana299', 'accept': True})
r = ana.post('/friends/request', json={'recipient': 'bia299'})
check(r.status_code == 400 and 'já é seu amigo' in (r.get_json() or {}).get('error', ''),
      'ja amigo segue 400')

# bloqueio: dio bloqueou cy -> cy ve 404 de inexistente; cy bloqueou
# dio -> cy ve invalido generico; mutuo -> invalido (precedencia out)
clear_friend_rows('cy299', 'dio299')
block('dio299', 'cy299')
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 404 and (r.get_json() or {}).get('error') == 'Usuário não encontrado.',
      'bloqueado pelo destinatario ve 404 indistinto')
block('cy299', 'dio299')
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 400 and (r.get_json() or {}).get('error') == 'Pedido de amizade inválido.',
      'bloqueio mutuo devolve o lado de quem bloqueou (Beta 147)')
unblock('cy299', 'dio299')
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 404, 'so o bloqueio do destinatario segue 404')
unblock('dio299', 'cy299')

# recusa recente -> 429; recusa velha (>24h) -> reativa a linha
friend_row('cy299', 'dio299', 'declined', age_days=0)
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 429 and 'recusado recentemente' in (r.get_json() or {}).get('error', ''),
      'recusa recente segue 429 de cooldown')
with get_db() as conn:
    conn.execute("UPDATE friend_requests SET created_at=datetime('now','-2 days') "
                 "WHERE sender='cy299' AND recipient='dio299'")
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 200, f'recusa velha reativa o pedido ({r.status_code})')
clear_friend_rows('cy299', 'dio299')

# teto de 20 pendentes enviados (contagem fundida)
for i in range(20):
    friend_row('cy299', f'alvo299_{i}', 'pending')
r = cy.post('/friends/request', json={'recipient': 'dio299'})
check(r.status_code == 429 and '20 pedidos' in (r.get_json() or {}).get('error', ''),
      'teto de 20 pendentes enviados segue 429')
with get_db() as conn:
    conn.execute("DELETE FROM friend_requests WHERE sender='cy299'")

# --- 2. simulacao Bermuda: so bots mudados, em lote, com guarda ---
eve = client('eve299')
r = eve.get('/classic/ranking?username=eve299&language=pt&mode=blitz')
check(r.status_code == 200, 'ranking Bermuda abre (semeia bots)')

with get_db() as conn:
    before = {row['bot_number']: row['rating'] for row in conn.execute(
        "SELECT bot_number, rating FROM classic_bots WHERE username='eve299' AND mode='blitz'")}
    conn.execute("UPDATE classic_profiles SET last_simulation=datetime('now','-1 day') "
                 "WHERE username='eve299' AND mode='blitz'")
# Ciclo 4 (c): limpa o cache peek de 30 s (Beta 331) apos voltar o relogio.
user_bp._CLASSIC_SIM_PEEK_CACHE.clear()
r, sql_n, queries = counted(
    lambda: eve.get('/classic/ranking?username=eve299&language=pt&mode=blitz'))
updates = [q for q in queries if q.lstrip().upper().startswith('UPDATE CLASSIC_BOTS')]
check(r.status_code == 200, 'ranking apos simulacao vencida responde 200')
check(sql_n < 120, f'simulacao vencida: {sql_n} SQL no total (298: 726)')
check(1 <= len(updates) <= 12, f'escrita em lote CASE: {len(updates)} UPDATEs (298: 711)')

with get_db() as conn:
    after = {row['bot_number']: row['rating'] for row in conn.execute(
        "SELECT bot_number, rating FROM classic_bots WHERE username='eve299' AND mode='blitz'")}
changed = [n for n in before if before[n] != after[n]]
check(0 < len(changed) < len(before),
      f'simulacao mexeu em {len(changed)} de {len(before)} bots')
check(all(200 <= v <= 3000 for v in after.values()), 'ratings seguem na faixa 200-3000')

# guarda da Beta 65 preservada no SQL gerado (rating inicial por bot)
user_src = read('blueprints', 'user.py')
check('rating = CASE bot_number' in user_src and '_changed_bots' in user_src,
      'guarda por bot mantida na escrita em lote')

# sem rodada vencida nao escreve nada
with get_db() as conn:
    conn.execute("UPDATE classic_profiles SET last_simulation=datetime('now','-1 minute') "
                 "WHERE username='eve299' AND mode='blitz'")
user_bp._CLASSIC_SIM_PEEK_CACHE.clear()
r, sql_n, queries = counted(
    lambda: eve.get('/classic/ranking?username=eve299&language=pt&mode=blitz'))
updates = [q for q in queries if 'UPDATE CLASSIC_BOTS' in q.upper()]
check(r.status_code == 200 and not updates and sql_n <= 15,
      f'ranking quente sem simulacao: {sql_n} SQL, 0 UPDATE de bots')

# simulação direta: bot mudado só no dict e gravado; igual nao e tocado
original_sim = user_bp._simulate_bot_matches
try:
    def fake_sim(ratings, matches, rng=None):
        ratings[5] = ratings[5] + 37
    user_bp._simulate_bot_matches = fake_sim
    with get_db() as conn:
        conn.execute("UPDATE classic_profiles SET last_simulation=datetime('now','-1 day') "
                     "WHERE username='eve299' AND mode='blitz'")
        base5 = conn.execute("SELECT rating FROM classic_bots WHERE username='eve299' "
                             "AND mode='blitz' AND bot_number=5").fetchone()['rating']
    user_bp._CLASSIC_SIM_PEEK_CACHE.clear()
    user_bp.simulate_classic_bots('eve299', 'blitz')
finally:
    user_bp._simulate_bot_matches = original_sim
with get_db() as conn:
    now5 = conn.execute("SELECT rating FROM classic_bots WHERE username='eve299' "
                        "AND mode='blitz' AND bot_number=5").fetchone()['rating']
check(now5 == base5 + 37, f'bot alterado na simulacao gravado ({base5} -> {now5})')

social_src = read('blueprints', 'social.py')
check('source_exists' in social_src and 'pending_received' in social_src,
      'checagens do pedido fundidas numa consulta')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
