"""Beta 342 frente C: paginacao/desempenho da API interna + saldos grandes.

Sobe o jogo de verdade (SQLite temporario, dados ficticios, segredo
ficticio) e prova: contrato antigo sem page/per_page, paginas sem
sobreposicao, overview no SQL igual a regra antiga (inclusive linha
corrompida), busca literal, pagina invalida = 400 limpo, indices
novos no boot e saldo grande sem perda de precisao / sem 500.
"""
import datetime
import hashlib
import hmac
import json
import os
import sqlite3
import sys
import tempfile
import time
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-frente-c-0123456789abcdef'


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def signed(client, path):
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = '\n'.join(['v1', 'GET', path, 'Gabriel', 'owner',
                           '203.0.113.9', '', ts, nonce,
                           hashlib.sha256(b'').hexdigest()])
    sig = hmac.new(SECRET.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest()
    return client.open(path, method='GET', headers={
        'X-Admin-Operator': 'Gabriel', 'X-Admin-Role': 'owner',
        'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': ts,
        'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig})


def run():
    tmp = tempfile.mkdtemp()
    os.environ.update(DATABASE_PATH=f'{tmp}/t.db', ADMIN_API_SECRET=SECRET,
                      ADMIN_OWNER_USER='Gabriel', APP_ENV='test')
    os.environ.pop('DATABASE_URL', None)
    from xadrez import app
    from blueprints.admin_api import _safe_int
    c = app.test_client()
    conn = sqlite3.connect(f'{tmp}/t.db')
    conn.row_factory = sqlite3.Row
    now = datetime.datetime.now(datetime.timezone.utc)
    fmt = lambda d: d.strftime('%Y-%m-%d %H:%M:%S')  # noqa: E731

    # 260 jogadores comuns + casos de borda da regra antiga.
    rows = []
    for i in range(260):
        seen = fmt(now - datetime.timedelta(seconds=i * 3600))
        rows.append((f'jogador{i:03d}', f'Jogador {i}', i * 10, i % 7,
                     400 + i, seen, 0, ''))
    rows += [
        # online agora, ban temporario vencido (nao conta banido)
        ('online1', 'Online Um', 50, 1, 900, fmt(now), 1,
         fmt(now - datetime.timedelta(days=1))),
        # ban permanente (sem prazo) e ban futuro: contam
        ('banido1', 'Banido Um', -500, 0, 500, fmt(now), 1, ''),
        ('banido2', 'Banido Dois', 10, 0, 500, fmt(now), 1,
         fmt(now + datetime.timedelta(days=2))),
        # prazo corrompido = permanente (regra antiga); nunca acessou
        ('banido3', 'Banido Tres', 10, 0, 500, 'lixo', 1, 'ontem'),
        # nunca acessou, sem ban
        ('fantasma', 'Fantasma', 0, 0, 400, '', 0, ''),
        # saldo gigante exato (2**53+1): float perderia o +1
        ('rico', 'Rico', 9007199254740993, 9007199254740993, 400,
         fmt(now), 0, ''),
        # busca literal: % e _ no nick nao sao curinga
        ('cem%por', 'Cem', 1, 0, 400, fmt(now), 0, ''),
        ('cemXpor', 'Cem X', 1, 0, 400, fmt(now), 0, ''),
    ]
    conn.executemany(
        "INSERT INTO users (username, display_name, password, coins,"
        " pentacoins, rating, last_login, is_banned, ban_expires_at)"
        " VALUES (?, ?, 'x', ?, ?, ?, ?, ?, ?)", rows)
    # presenca corrompida cai para last_login; presenca valida vence
    conn.execute("INSERT INTO user_presence VALUES ('online1', 'lixo')")
    conn.execute("INSERT INTO user_presence VALUES ('fantasma', ?)",
                 (fmt(now - datetime.timedelta(days=30)),))
    for i in range(320):
        conn.execute(
            "INSERT INTO player_gifts (recipient, gift_type, amount,"
            " sent_by, status, expires_at, created_at) VALUES"
            " ('caixa1', 'camarcoins', 10, 'Gabriel', 'pending', ?, ?)",
            (fmt(now + datetime.timedelta(days=10)), fmt(now)))
    for i in range(450):
        conn.execute(
            "INSERT INTO admin_audit_log (operator_name, action,"
            " target_user) VALUES ('Gabriel', 'teste', ?)",
            (f'alvo{i % 5}',))
    conn.commit()

    # indices novos criados no boot
    idx = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index'")}
    for name in ('player_gifts_status_expires_cast_idx',
                 'admin_audit_operator_id_cast_idx',
                 'games_created_cast_idx', 'users_coins_bigint_idx'):
        check(f'indice {name}', name in idx)

    # --- overview: SQL == regra antiga calculada a mao ---
    r = signed(c, '/admin-api/overview')
    d = r.get_json()
    if r.status_code != 200:
        print('overview status', r.status_code, r.get_data(as_text=True)[:500])
    check('overview 200 ok', r.status_code == 200 and d['ok'])
    total = len(rows)
    exp_coins = sum(max(0, r_[2]) for r_ in rows)
    exp_penta = sum(max(0, r_[3]) for r_ in rows)
    check('overview total', d['users']['total'] == total)
    check('overview banidos efetivos', d['users']['banned'] == 3)
    check('overview online (presenca lixo cai p/ login)',
          d['users']['online_now'] >= 5)
    check('overview soma exata em texto',
          d['economy']['total_coins_str'] == str(exp_coins)
          and d['economy']['total_pentacoins_str'] == str(exp_penta))

    # --- players: contrato antigo + paginacao ---
    r = signed(c, '/admin-api/players')
    d = r.get_json()
    check('players padrao total+200', d['total'] == total
          and len(d['players']) == 200 and d['has_next'] is True)
    r2 = signed(c, '/admin-api/players?page=2&per_page=200')
    d2 = r2.get_json()
    nomes1 = [p['username'] for p in d['players']]
    nomes2 = [p['username'] for p in d2['players']]
    check('pagina 2 completa sem sobrepor',
          len(nomes2) == total - 200 and not set(nomes1) & set(nomes2)
          and d2['has_next'] is False and d2['total_pages'] == 2)
    r3 = signed(c, '/admin-api/players?page=99&per_page=200')
    check('pagina alem do fim vazia com total',
          r3.get_json()['players'] == [] and r3.get_json()['total'] == total)
    for bad in ('page=0', 'page=-1', 'page=1.5', 'page=abc',
                'per_page=0', 'per_page=1e3', 'page=9999999999'):
        r = signed(c, f'/admin-api/players?{bad}')
        check(f'players {bad} = 400 limpo', r.status_code == 400)
    r = signed(c, '/admin-api/players?per_page=9999')
    check('per_page acima do teto corta em 200',
          len(r.get_json()['players']) == 200)

    # ordenacoes e filtros no SQL
    d = signed(c, '/admin-api/players?sort=coins&per_page=3').get_json()
    check('sort coins rico primeiro exato',
          d['players'][0]['username'] == 'rico'
          and d['players'][0]['coins'] == 9007199254740993
          and d['players'][0]['coins_str'] == '9007199254740993')
    d = signed(c, '/admin-api/players?sort=rating&per_page=1').get_json()
    check('sort rating', d['players'][0]['rating'] == 900)
    d = signed(c, '/admin-api/players?filter=banned').get_json()
    check('filter banned', d['total'] == 3)
    d = signed(c, '/admin-api/players?filter=online').get_json()
    check('filter online inclui fallback de presenca',
          'online1' in [p['username'] for p in d['players']])
    d = signed(c, '/admin-api/players?busca=cem%25por').get_json()
    check('busca % literal', [p['username'] for p in d['players']]
          == ['cem%por'])
    d = signed(c, '/admin-api/players?busca=JOGADOR25').get_json()
    check('busca substring caixa alta', d['total'] == 10)

    # --- gifts/audit: contrato antigo + pagina 2 ---
    d = signed(c, '/admin-api/gifts').get_json()
    check('gifts padrao 150+has_next',
          len(d['gifts']) == 150 and d['has_next'] is True)
    d2 = signed(c, '/admin-api/gifts?page=3&per_page=150').get_json()
    check('gifts pagina 3 resto', len(d2['gifts']) == 20
          and d2['has_next'] is False)
    ids = [g['id'] for g in d['gifts']]
    check('gifts ordem id desc', ids == sorted(ids, reverse=True))
    d = signed(c, '/admin-api/audit').get_json()
    check('audit padrao 200+has_next',
          len(d['logs']) == 200 and d['has_next'] is True)
    d2 = signed(c, '/admin-api/audit?page=3&per_page=200').get_json()
    check('audit pagina 3 resto', len(d2['logs']) == 50
          and d2['has_next'] is False)
    d = signed(c, '/admin-api/audit?target=alvo1&per_page=5').get_json()
    check('audit filtro+pagina', len(d['logs']) == 5
          and all(x['target_user'] == 'alvo1' for x in d['logs']))
    r = signed(c, '/admin-api/gifts?page=abc')
    check('gifts page invalida 400', r.status_code == 400)
    r = signed(c, '/admin-api/audit?per_page=-5')
    check('audit per_page invalida 400', r.status_code == 400)

    # --- caixa do jogador paginada ---
    caixa = app.test_client()
    r = caixa.post('/register', json={'username': 'caixa1',
                                      'password': 'Zebra#Azul9182',
                                      'terms_accepted': True})
    assert r.status_code == 200, r.get_json()
    d = caixa.get('/player-gifts').get_json()
    check('player-gifts teto 200+has_next',
          len(d['gifts']) == 200 and d['has_next'] is True)
    d = caixa.get('/player-gifts?page=2&per_page=200').get_json()
    check('player-gifts pagina 2', len(d['gifts']) == 120
          and d['has_next'] is False)

    # --- saldos grandes ---
    check('_safe_int exato int/Decimal/texto',
          _safe_int(9007199254740993) == 9007199254740993
          and _safe_int(Decimal('9007199254740993')) == 9007199254740993
          and _safe_int('9007199254740993') == 9007199254740993
          and _safe_int('12.9') == 12 and _safe_int(None, 7) == 7
          and _safe_int(True, 7) == 7 and _safe_int(float('nan'), 7) == 7)
    # resgate que cruzaria o teto int4: 409 limpo, presente pendente
    teto = app.test_client()
    r = teto.post('/register', json={'username': 'teto1',
                                     'password': 'Zebra#Azul9182',
                                     'terms_accepted': True})
    assert r.status_code == 200, r.get_json()
    conn.execute("UPDATE users SET coins = 2147483647"
                 " WHERE username = 'teto1'")
    cur = conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, amount,"
        " sent_by, status, expires_at, created_at) VALUES"
        " ('teto1', 'camarcoins', 100, 'Gabriel', 'pending', ?, ?)",
        (fmt(now + datetime.timedelta(days=10)), fmt(now)))
    conn.commit()
    import re
    # Mescla 344 (ciclo 15): token CSRF vem no header, meta vazia.
    _home = teto.get('/')
    token = _home.headers.get('X-CSRF-Token')
    headers = {'X-CSRF-Token': token} if token else {}
    r = teto.post(f'/player-gifts/{cur.lastrowid}/claim', json={},
                  headers=headers)
    check('resgate no teto int4 = 409 sem 500', r.status_code == 409)
    st = conn.execute("SELECT status FROM player_gifts WHERE id = ?",
                      (cur.lastrowid,)).fetchone()[0]
    check('presente continua pendente', st == 'pending')
    print('test_beta342_paginacao: OK')


if __name__ == '__main__':
    run()
