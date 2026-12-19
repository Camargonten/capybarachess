"""Integracao 4 (4a rodada, frente C): cache do overview + COUNT sem JOIN.

Sobe o jogo de verdade (SQLite temporario, dados e segredo ficticios)
e prova, contando as consultas que a rota executa:
- overview: agregados recalculados 1 vez por janela de ~12 s (poll do
  painel e 15 s); dentro da janela, numero novo no banco ainda nao
  aparece (expiracao curta, sem invalidacao); expirada a janela,
  recalcula. Autenticacao/nonce rodam ANTES do cache (assinatura
  errada e replay sao 401 mesmo com cache quente) e db_latency_ms e
  medido fresco (SELECT 1) em toda chamada, acerto ou nao.
- concorrencia: 8 chamadas simultaneas com cache expirado recalculam
  1 vez so (lock + double-check), todas 200 com o mesmo total.
- players: COUNT sem LEFT JOIN de presenca quando o filtro nao
  depende dela (all/busca/banned/desconhecido); online/inactive
  mantem o JOIN. Totais iguais aos de antes, inclusive busca+banned.
  Ressalva: presenca gemea legada (BLOB) inflava o COUNT com JOIN;
  sem JOIN o total e o de usuarios de verdade.
- sort coins/rating NAO muda de semantica (clamp em zero / NULL=400):
  ordenar direto pelo indice mudaria a ordem (provado na frente C).
"""
import contextlib
import datetime
import hashlib
import hmac
import os
import sqlite3
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-integracao4-0123456789abcdef'

falhas = []


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    if not ok:
        falhas.append(name)


def signed_headers(path):
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = '\n'.join(['v1', 'GET', path, 'Gabriel', 'owner',
                           '203.0.113.9', '', ts, nonce,
                           hashlib.sha256(b'').hexdigest()])
    sig = hmac.new(SECRET.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest()
    return {'X-Admin-Operator': 'Gabriel', 'X-Admin-Role': 'owner',
            'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': ts,
            'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig}


def signed(client, path):
    return client.open(path, method='GET', headers=signed_headers(path))


class ConnEspiao:
    """Proxy de conexao: registra o SQL executado e delega o resto."""

    def __init__(self, real, registro):
        self._real = real
        self._registro = registro

    def execute(self, sql, params=()):
        self._registro.append(str(sql))
        return self._real.execute(sql, params)

    def __getattr__(self, nome):
        return getattr(self._real, nome)


def run():
    tmp = tempfile.mkdtemp()
    os.environ.update(DATABASE_PATH=f'{tmp}/t.db', ADMIN_API_SECRET=SECRET,
                      ADMIN_OWNER_USER='Gabriel', APP_ENV='test')
    os.environ.pop('DATABASE_URL', None)
    from xadrez import app
    import blueprints.admin_api as admin_api
    c = app.test_client()
    conn = sqlite3.connect(f'{tmp}/t.db')
    now = datetime.datetime.now(datetime.timezone.utc)
    fmt = lambda d: d.strftime('%Y-%m-%d %H:%M:%S')  # noqa: E731
    velho = fmt(now - datetime.timedelta(days=30))

    rows = [
        ('gemeo', 'Gemeo', 10, 400, velho, 0, ''),
        ('banido_perm', 'Banido Perm', 10, 400, velho, 1, ''),
        ('banido_futuro', 'Banido Futuro', 10, 400, velho, 1,
         fmt(now + datetime.timedelta(days=2))),
        ('ban_vencido', 'Ban Vencido', 10, 400, velho, 1,
         fmt(now - datetime.timedelta(days=1))),
        # sort: saldo negativo empata com zero (clamp); rating NULL = 400
        ('negativo', 'Negativo', -500, 500, velho, 0, ''),
        ('zerado', 'Zerado', 0, None, velho, 0, ''),
        ('positivo', 'Positivo', 100, 300, velho, 0, ''),
    ] + [(f'comum{i}', f'Comum {i}', i, 400, velho, 0, '')
         for i in range(5)]
    conn.executemany(
        "INSERT INTO users (username, display_name, password, coins,"
        " rating, last_login, is_banned, ban_expires_at)"
        " VALUES (?, ?, 'x', ?, ?, ?, ?, ?)", rows)
    conn.execute("INSERT INTO user_presence VALUES ('gemeo', ?)",
                 (fmt(now),))
    conn.commit()
    total0 = len(rows)  # 12

    # Espiao de SQL na rota (auth tambem passa por aqui; os marcadores
    # abaixo sao exclusivos das consultas medidas).
    sqls = []
    get_db_real = admin_api.get_db

    @contextlib.contextmanager
    def get_db_espiao():
        with get_db_real() as real:
            yield ConnEspiao(real, sqls)

    admin_api.get_db = get_db_espiao

    def agg_overview():
        return sum(1 for s in sqls if 'total_coins' in s)

    def select1():
        return sum(1 for s in sqls if s.strip() == 'SELECT 1')

    def expirar_cache():
        cache = getattr(admin_api, '_overview_cache', None)
        if isinstance(cache, dict):
            cache['expires'] = 0.0
        return cache is not None

    check('TTL do overview e 12s',
          getattr(admin_api, '_OVERVIEW_TTL_SECONDS', None) == 12)

    # --- overview: 1 recalculo por janela, SELECT 1 sempre fresco ---
    expirar_cache()
    sqls.clear()
    respostas = [signed(c, '/admin-api/overview') for _ in range(3)]
    check('overview 3x 200 ok', all(
        r.status_code == 200 and r.get_json()['ok'] for r in respostas))
    check('overview total inicial',
          respostas[0].get_json()['users']['total'] == total0)
    check('overview agregados calculados 1 vez em 3 chamadas',
          agg_overview() == 1)
    check('db_latency_ms fresco: SELECT 1 em toda chamada',
          select1() == 3 and all(
              'db_latency_ms' in r.get_json() for r in respostas))

    # Dentro da janela: usuario novo ainda nao aparece (expiracao
    # curta documentada, sem invalidacao nas escritas).
    conn.execute(
        "INSERT INTO users (username, display_name, password, coins,"
        " rating, last_login, is_banned, ban_expires_at)"
        " VALUES ('novo', 'Novo', 'x', 0, 400, '', 0, '')")
    conn.commit()
    sqls.clear()
    r = signed(c, '/admin-api/overview')
    check('dentro da janela serve o cache (total antigo)',
          r.get_json()['users']['total'] == total0 and agg_overview() == 0)
    check('acerto de cache tambem mede SELECT 1', select1() == 1)

    # Janela expirada: recalcula e o numero novo aparece.
    tinha_cache = expirar_cache()
    sqls.clear()
    r = signed(c, '/admin-api/overview')
    check('apos expirar recalcula com total novo',
          tinha_cache and r.get_json()['users']['total'] == total0 + 1
          and agg_overview() == 1)

    # --- autenticacao/nonce ANTES do cache (cache quente agora) ---
    r = c.open('/admin-api/overview', method='GET')
    check('sem assinatura com cache quente = 401', r.status_code == 401)
    headers = signed_headers('/admin-api/overview')
    r1 = c.open('/admin-api/overview', method='GET', headers=headers)
    r2 = c.open('/admin-api/overview', method='GET', headers=headers)
    check('replay de nonce com cache quente = 401',
          r1.status_code == 200 and r2.status_code == 401)
    ruins = signed_headers('/admin-api/overview')
    ruins['X-Admin-Signature'] = '0' * 64
    r = c.open('/admin-api/overview', method='GET', headers=ruins)
    check('assinatura errada com cache quente = 401',
          r.status_code == 401)

    # --- concorrencia: expirado, 8 simultaneas, 1 recalculo so ---
    expirar_cache()
    sqls.clear()
    resultados = []

    def chama():
        cliente = app.test_client()
        resp = signed(cliente, '/admin-api/overview')
        resultados.append((resp.status_code,
                           resp.get_json()['users']['total']))

    threads = [threading.Thread(target=chama) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    check('8 simultaneas: todas 200, mesmo total',
          len(resultados) == 8 and all(
              s == 200 and tot == total0 + 1 for s, tot in resultados))
    check('8 simultaneas: agregados calculados 1 vez so',
          agg_overview() == 1)
    check('8 simultaneas: SELECT 1 fresco p/ cada uma', select1() == 8)

    # --- players: COUNT sem JOIN inutil, totais iguais ---
    # Presenca gemea legada (BLOB): com JOIN o COUNT inflava (+1);
    # sem JOIN o total e o de usuarios de verdade (13).
    conn.execute("INSERT INTO user_presence VALUES (CAST('gemeo' AS BLOB), ?)",
                 (fmt(now),))
    conn.commit()
    total = total0 + 1

    def players(path):
        sqls.clear()
        resp = signed(c, path)
        counts = [s for s in sqls
                  if s.strip().upper().startswith('SELECT COUNT')]
        return resp, counts

    casos = [
        # (caminho, total esperado, COUNT pode ter JOIN de presenca?)
        ('/admin-api/players', total, False),
        ('/admin-api/players?busca=comum', 5, False),
        ('/admin-api/players?filter=banned', 2, False),
        ('/admin-api/players?filter=banned&busca=banido', 2, False),
        ('/admin-api/players?filter=desconhecido', total, False),
        ('/admin-api/players?filter=online', None, True),
        ('/admin-api/players?filter=inactive', total - 1, True),
    ]
    for path, esperado, pode_join in casos:
        resp, counts = players(path)
        dados = resp.get_json()
        nome = path.split('?', 1)[-1] if '?' in path else 'all'
        check(f'players {nome}: 200 e 1 COUNT',
              resp.status_code == 200 and len(counts) == 1)
        if esperado is not None:
            check(f'players {nome}: total {esperado}',
                  dados['total'] == esperado)
        if pode_join:
            check(f'players {nome}: COUNT mantem JOIN de presenca',
                  counts and 'user_presence' in counts[0])
        else:
            check(f'players {nome}: COUNT sem JOIN de presenca',
                  counts and 'user_presence' not in counts[0])
    resp, _ = players('/admin-api/players?filter=online')
    check('players online: gemeo aparece',
          'gemeo' in [p['username'] for p in resp.get_json()['players']])

    # --- sort coins/rating: semantica antiga intacta (sem indice) ---
    d = signed(c, '/admin-api/players?sort=coins&per_page=200').get_json()
    ordem = [p['username'] for p in d['players']
             if p['username'] in ('positivo', 'negativo', 'zerado')]
    check('sort coins: negativo empata com zero (clamp, desempate id)',
          ordem == ['positivo', 'negativo', 'zerado'])
    d = signed(c, '/admin-api/players?sort=rating&per_page=200').get_json()
    ordem = [p['username'] for p in d['players']
             if p['username'] in ('positivo', 'negativo', 'zerado')]
    check('sort rating: NULL vale 400',
          ordem == ['negativo', 'zerado', 'positivo'])

    admin_api.get_db = get_db_real
    conn.close()
    if falhas:
        print(f'\n{len(falhas)} FALHA(S): {falhas}')
        raise SystemExit(1)
    print('\nTUDO OK')


if __name__ == '__main__':
    run()
