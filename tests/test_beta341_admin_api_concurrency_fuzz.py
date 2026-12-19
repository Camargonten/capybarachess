"""Beta 341: concorrencia real + fuzz da API interna (/admin-api).

Sobe o jogo de verdade (test client, SQLite temporario, dados e segredos
ficticios) e prova, sob paralelismo com barreira de largada:
- replay de nonce/HMAC simultaneo executa uma vez so;
- idempotencia simultanea cria um presente so, com a mesma resposta;
- tetos diarios (camarcoins/pentacoins/itens) nao furam em paralelo;
- codigo TOTP simultaneo passa uma vez so e rajada de login errado
  responde 401/429, nunca 500 (hash fora da trava + semaforo);
- ban/desban, cancelar/resgatar, reenviar/cancelar e desativar/enviar
  serializam sem duplicar efeito nem contador;
- fuzz de JSON/tipos/unicode/tamanho nao vira 500 nem bypass:
  surrogate/NUL/bidi, chave duplicada, NaN, aninhamento profundo,
  corpo gigante, confirmacao nao-exata, campo extra de privilegio.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3
import struct
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-beta341-0123456789abcdef'


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def totp(key):
    digest = hmac.new(base64.b32decode(key),
                      struct.pack('>Q', int(time.time() // 30)),
                      hashlib.sha1).digest()
    pos = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


# Versao de credencial rastreada por funcionario (Ciclo 4): o jogo
# exige X-Admin-Cred-Version de funcionario; o helper acompanha a
# versao como o painel faria apos login/criacao/reset/status.
_CRED_VERSIONS = {}


def _registrar_cred(method, path, body, resp):
    rota = path.split('?', 1)[0]
    try:
        dados = resp.get_json(silent=True) or {}
    except Exception:
        dados = {}
    if resp.status_code != 200 or not isinstance(dados, dict):
        return
    if method == 'POST' and rota == '/admin-api/team' \
            and dados.get('totp_secret') and isinstance(body, dict):
        nome = body.get('username')
        if nome:
            _CRED_VERSIONS[nome] = _CRED_VERSIONS.get(nome, 0) + 1
    elif method == 'POST' and rota.startswith('/admin-api/team/') \
            and rota.endswith('/status'):
        nome = rota[len('/admin-api/team/'):-len('/status')]
        _CRED_VERSIONS[nome] = _CRED_VERSIONS.get(nome, 1) + 1
    elif rota.endswith('/auth/verify') and isinstance(
            dados.get('cred_version'), int) and isinstance(body, dict):
        if body.get('username'):
            _CRED_VERSIONS[body['username']] = dados['cred_version']


def signed(client, method, path, operator='Gabriel', role='owner', body=None,
           raw=None, idem=None, nonce=None, operator_ip='203.0.113.9',
           sign_idem=None, sign_ip=None, cred='auto'):
    if raw is None:
        raw = json.dumps(body).encode() if body is not None else b''
    if idem is None:
        idem = str(uuid.uuid4()) if method == 'POST' else ''
    timestamp = str(int(time.time()))
    nonce = nonce or uuid.uuid4().hex
    # Ciclo 4: funcionario assina v2 com a cred_version da sessao
    # (header obrigatorio no jogo); dono e login seguem v1 sem
    # header. cred='auto' usa a versao rastreada, cred=None forca
    # v1 (teste de recusa) e inteiro explicito assina essa versao.
    rota = path.split('?', 1)[0]
    if cred == 'auto':
        dono = os.environ.get('ADMIN_OWNER_USER', 'Gabriel')
        cred = None if (operator.casefold() == dono.casefold()
                        or rota.endswith('/auth/verify')) \
            else _CRED_VERSIONS.get(operator, 1)
    _ip = sign_ip if sign_ip is not None else operator_ip
    _idem = sign_idem if sign_idem is not None else idem
    if cred is None:
        canonical = '\n'.join([
            'v1', method, path, operator, role, _ip, _idem,
            timestamp, nonce, hashlib.sha256(raw).hexdigest()])
    else:
        canonical = '\n'.join([
            'v2', method, path, operator, role, str(cred), _ip, _idem,
            timestamp, nonce, hashlib.sha256(raw).hexdigest()])
    signature = hmac.new(SECRET.encode(), canonical.encode(),
                         hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': operator_ip, 'X-Admin-Timestamp': timestamp,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': signature,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    resp = client.open(path, method=method, data=raw, headers=headers)
    _registrar_cred(method, path, body, resp)
    return resp, headers, raw


def run():
    tmp = tempfile.mkdtemp()
    os.environ.update(DATABASE_PATH=f'{tmp}/t.db', ADMIN_API_SECRET=SECRET,
                      ADMIN_OWNER_USER='Gabriel', APP_ENV='test')
    os.environ.pop('DATABASE_URL', None)
    from xadrez import app
    c = app.test_client()
    conn = sqlite3.connect(f'{tmp}/t.db')
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT INTO users (username,password,coins) VALUES ('alvo','x',100)")
    conn.commit()

    def parallel(fn, n):
        barrier = threading.Barrier(n)

        def wrap(i):
            client = app.test_client()
            barrier.wait()
            return fn(client, i)

        with ThreadPoolExecutor(max_workers=n) as pool:
            return list(pool.map(wrap, range(n)))

    def make_team(username, role, limit):
        r, _, _ = signed(c, 'POST', '/admin-api/team', body={
            'username': username, 'role': role,
            'password': 'senha-forte-123', 'daily_gift_limit': limit})
        assert r.status_code == 200, (username, r.get_json())
        return r.get_json()['totp_secret']

    maria_totp = make_team('maria', 'support', 300)
    make_team('admin1', 'admin', 25000)
    make_team('sup2', 'support', 300)
    make_team('sup3', 'support', 300)
    make_team('dono2', 'owner', 1000000)
    totp_secret = make_team('totpuser', 'readonly', 0)
    gift = {'gift_type': 'camarcoins', 'amount': 100,
            'confirm_username': 'alvo', 'message': 'oi', 'valid_days': 30}

    # ------------------------------------------------------------------
    # Fuzz estrutural: nada 500, nada executa pela metade
    # ------------------------------------------------------------------
    deep = b'{"x":' + b'{"a":' * 1000 + b'1' + b'}' * 1000 + b'}'
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', raw=deep)
    check('JSON aninhado 1000 niveis recusado sem 500', r.status_code == 400)
    big = json.dumps({'reason': 'x' * 100000, 'confirm_username': 'alvo',
                      'duration_hours': 24}).encode()
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', raw=big)
    check('corpo gigante recusado sem 500', r.status_code == 413)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', raw=(
        b'{"gift_type":"camarcoins","amount":10,"amount":999999,'
        b'"confirm_username":"alvo","valid_days":30}'))
    check('chave duplicada nao faz o ultimo valor vencer', r.status_code == 400)
    for name, raw in [
            ('NaN', b'{"gift_type":"camarcoins","amount":NaN,'
                    b'"confirm_username":"alvo","valid_days":30}'),
            ('Infinity', b'{"gift_type":"camarcoins","amount":Infinity,'
                         b'"confirm_username":"alvo","valid_days":30}'),
            ('inteiro de 5000 digitos',
             b'{"gift_type":"camarcoins","amount":1' + b'0' * 5000 +
             b',"confirm_username":"alvo","valid_days":30}'),
            ('utf8 invalido', b'{"reason":"\xff\xfe"}'),
            ('array no corpo', b'[1,2,3]'),
            ('texto no corpo', b'"oi"'),
            ('null no corpo', b'null')]:
        r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', raw=raw)
        check(f'corpo {name} recusado sem 500', r.status_code == 400)
    check('nenhum presente do fuzz estrutural',
          conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0] == 0)

    # Tipos errados e numeros especiais no presente
    for name, body in [
            ('amount bool', {**gift, 'amount': True}),
            ('amount float', {**gift, 'amount': 100.0}),
            ('amount texto', {**gift, 'amount': '100'}),
            ('amount lista', {**gift, 'amount': [100]}),
            ('amount objeto', {**gift, 'amount': {'v': 100}}),
            ('amount null', {**gift, 'amount': None}),
            ('valid_days bool', {**gift, 'valid_days': True}),
            ('valid_days texto', {**gift, 'valid_days': '30'}),
            ('gift_type lista', {**gift, 'gift_type': ['camarcoins']}),
            ('gift_type largura total', {**gift, 'gift_type': 'ｃａｍａｒｃｏｉｎｓ'}),
            ('confirm com espacos', {**gift, 'confirm_username': '  alvo  '}),
            ('confirm homoglifo', {**gift, 'confirm_username': 'аlvo'}),
            ('confirm lista', {**gift, 'confirm_username': ['alvo']}),
            ('item amount -999', {'gift_type': 'item', 'amount': -999,
                                  'item_id': 'frame_oak',
                                  'confirm_username': 'alvo', 'valid_days': 30}),
            ('item amount 2', {'gift_type': 'item', 'amount': 2,
                               'item_id': 'frame_oak',
                               'confirm_username': 'alvo', 'valid_days': 30}),
            ('moeda com item_id lixo', {**gift, 'item_id': 'lixo<script>'}),
            ('mensagem surrogate', {**gift, 'message': 'x\ud800y'}),
            ('mensagem NUL', {**gift, 'message': 'a\x00b'}),
            ('mensagem bidi', {**gift, 'message': 'oi \u202einvertido'}),
            ('mensagem gigante', {**gift, 'message': 'x' * 5000})]:
        r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', body=body)
        check(f'presente {name} recusado', r.status_code == 400)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     body={**gift, 'message': 'Parabéns! 🎁👨‍👩‍👧 café'})
    check('mensagem com acento/emoji/ZWJ aceita', r.status_code == 201)

    # Campo extra nao eleva privilegio nem muda o efeito
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban',
                     operator='maria', role='support',
                     body={'reason': 't', 'confirm_username': 'alvo',
                           'duration_hours': 24, 'role': 'owner',
                           'is_admin': True})
    # Cargo barra antes do corpo (403); campo extra em rota permitida
    # recusa 400 abaixo (Beta 342, antes ignorava).
    check('extra role/is_admin nao deixa suporte banir', r.status_code == 403)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     operator='maria', role='support',
                     body={**gift, 'amount': 600, 'role': 'owner'})
    check('extra role recusado sem furar teto do suporte', r.status_code == 400)

    # Ban/desban: texto invalido nao grava nem executa
    for name, reason in [('surrogate', 'x\ud800'), ('NUL', 'a\x00b'),
                         ('gigante', 'x' * 5000), ('lista', ['t'])]:
        r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban',
                         body={'reason': reason, 'confirm_username': 'alvo',
                               'duration_hours': 24})
        check(f'ban motivo {name} recusado', r.status_code == 400)
    check('alvo nao foi banido pelo fuzz',
          conn.execute("SELECT is_banned FROM users WHERE username='alvo'")
          .fetchone()[0] == 0)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/unban',
                     body={'reason': ['x'], 'confirm_username': 'alvo'})
    check('desban motivo invalido nao usa padrao calado', r.status_code == 400)

    # Equipe: nome/senha/limite fora do formato
    for name, body in [
            ('username 51 chars', {'username': 'a' * 51, 'role': 'support',
                                   'password': 'senha-forte-123',
                                   'daily_gift_limit': 10}),
            ('username com espacos', {'username': ' novo1 ', 'role': 'support',
                                      'password': 'senha-forte-123',
                                      'daily_gift_limit': 10}),
            ('username unicode', {'username': 'josé', 'role': 'support',
                                  'password': 'senha-forte-123',
                                  'daily_gift_limit': 10}),
            ('senha surrogate', {'username': 'novo1', 'role': 'support',
                                 'password': 'senha\ud800forte123',
                                 'daily_gift_limit': 10}),
            ('senha NUL', {'username': 'novo1', 'role': 'support',
                           'password': 'senha\x00forte123',
                           'daily_gift_limit': 10}),
            ('limite float', {'username': 'novo1', 'role': 'support',
                              'password': 'senha-forte-123',
                              'daily_gift_limit': 10.0}),
            ('limite bool', {'username': 'novo1', 'role': 'support',
                             'password': 'senha-forte-123',
                             'daily_gift_limit': True})]:
        r, _, _ = signed(c, 'POST', '/admin-api/team', body=body)
        check(f'equipe {name} recusada sem 500', r.status_code == 400)
    check('nenhum funcionario do fuzz criado',
          conn.execute("SELECT COUNT(*) FROM admin_users WHERE username "
                       "LIKE 'novo1' OR username LIKE 'aaa%'").fetchone()[0] == 0)
    r, _, _ = signed(c, 'POST', '/admin-api/team/maria/status',
                     body={'is_active': 1})
    check('is_active inteiro recusado', r.status_code == 400)

    # Login: tipos errados sao erro generico, sem 500
    for name, body in [
            ('totp inteiro', {'username': 'maria',
                              'password': 'senha-forte-123', 'totp': 123456}),
            ('totp digitos unicode', {'username': 'maria',
                                      'password': 'senha-forte-123',
                                      'totp': '١٢٣٤٥٦'}),
            ('senha surrogate', {'username': 'maria',
                                 'password': 'senha\ud800', 'totp': '000000'}),
            ('username com espacos', {'username': ' maria ',
                                      'password': 'senha-forte-123',
                                      'totp': '000000'})]:
        r, _, _ = signed(c, 'POST', '/admin-api/auth/verify',
                         operator='maria', role='readonly', body=body)
        check(f'login {name} generico sem 500', r.status_code == 401)

    # Headers/query/rota fora do formato
    long_key = 'k' * 120
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', body=gift,
                     idem=long_key + 'AAAA', sign_idem=long_key)
    check('idempotencia >120 nao trunca nem colide', r.status_code == 401)
    r, _, _ = signed(c, 'GET', '/admin-api/overview',
                     operator_ip='1' * 65, sign_ip='1' * 64)
    check('IP do operador >64 nao trunca', r.status_code == 401)
    r, _, _ = signed(c, 'GET', '/admin-api/audit?target=a%00b')
    check('auditoria filtro com NUL recusado', r.status_code == 400)
    r, _, _ = signed(c, 'GET', '/admin-api/players?busca=' + 'a' * 5000)
    check('busca gigante recusada', r.status_code == 400)
    r, _, _ = signed(c, 'GET', '/admin-api/players/a%00b')
    check('detalhe nick com NUL sem 500', r.status_code == 404)
    r, _, _ = signed(c, 'POST', '/admin-api/team/a%00b/status',
                     body={'is_active': False})
    check('status nick com NUL sem 500', r.status_code == 404)
    r, _, _ = signed(c, 'PUT', '/admin-api/overview', body={})
    check('metodo errado sem 500', r.status_code == 405)
    r, _, _ = signed(c, 'POST', '/admin-api/gifts/-1/cancel', body={})
    # Rota inexistente cai no tratador global (redirect HTML, ver
    # relatorio): o que importa aqui e nao executar nem dar 500.
    check('gift_id negativo sem 500 nem efeito',
          r.status_code in (302, 404))

    # ------------------------------------------------------------------
    # Concorrencia: nonce, idempotencia, tetos, TOTP
    # ------------------------------------------------------------------
    raw = json.dumps(gift).encode()
    idem = str(uuid.uuid4())
    nonce = uuid.uuid4().hex
    timestamp = str(int(time.time()))
    # dono2 e funcionario (co-dono): chamada capturada e v2, com a
    # cred_version da sessao dentro da assinatura (Ciclo 4).
    canonical = '\n'.join(['v2', 'POST', '/admin-api/players/alvo/gifts',
                           'dono2', 'owner', '1', '203.0.113.9', idem,
                           timestamp, nonce,
                           hashlib.sha256(raw).hexdigest()])
    headers = {'X-Admin-Operator': 'dono2', 'X-Admin-Role': 'owner',
               'X-Admin-Cred-Version': '1',
               'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': timestamp,
               'X-Admin-Nonce': nonce, 'Content-Type': 'application/json',
               'X-Idempotency-Key': idem,
               'X-Admin-Signature': hmac.new(
                   SECRET.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest()}
    before = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    codes = parallel(lambda cl, i: cl.open(
        '/admin-api/players/alvo/gifts', method='POST', data=raw,
        headers=headers).status_code, 16)
    after = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    check('replay simultaneo da chamada capturada: 1 passa, 15 recusados',
          sorted(codes) == [201] + [401] * 15 and after - before == 1)

    key = str(uuid.uuid4())
    before = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    res = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/players/alvo/gifts', operator='dono2',
        role='owner', body=gift, idem=key)[0], 16)
    after = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    check('idempotencia simultanea: 1 presente, mesma resposta p/ todos',
          all(r.status_code == 201 for r in res)
          and len({r.get_json()['gift_id'] for r in res}) == 1
          and after - before == 1)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     operator='dono2', role='owner',
                     body={**gift, 'amount': 777}, idem=key)
    # Beta 342: mesma chave com payload diferente = 409 (antes
    # devolvia a 1a operacao em silencio).
    check('mesma chave com outro payload = 409',
          r.status_code == 409)

    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/players/alvo/gifts', operator='sup2',
        role='support', body=gift)[0].status_code, 12)
    total = conn.execute("SELECT COALESCE(SUM(amount),0) FROM player_gifts "
                         "WHERE sent_by='sup2'").fetchone()[0]
    check('teto diario camarcoins sob paralelismo (300)',
          sorted(codes) == [201] * 3 + [403] * 9 and total == 300)

    penta = {'gift_type': 'pentacoins', 'amount': 50,
             'confirm_username': 'alvo', 'message': 'oi', 'valid_days': 30}
    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/players/alvo/gifts', operator='admin1',
        role='admin', body=penta)[0].status_code, 8)
    total = conn.execute("SELECT COALESCE(SUM(amount),0) FROM player_gifts "
                         "WHERE sent_by='admin1' AND gift_type='pentacoins'"
                         ).fetchone()[0]
    check('teto diario pentacoins sob paralelismo (100)',
          sorted(codes) == [201] * 2 + [403] * 6 and total == 100)

    item = {'gift_type': 'item', 'amount': 1, 'item_id': 'frame_oak',
            'confirm_username': 'alvo', 'message': 'oi', 'valid_days': 30}
    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/players/alvo/gifts', operator='admin1',
        role='admin', body=item)[0].status_code, 16)
    total = conn.execute("SELECT COUNT(*) FROM player_gifts WHERE "
                         "sent_by='admin1' AND gift_type='item'").fetchone()[0]
    check('teto diario itens sob paralelismo (10)',
          sorted(codes) == [201] * 10 + [403] * 6 and total == 10)

    code = totp(totp_secret)
    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/auth/verify', operator='totpuser',
        role='readonly', body={'username': 'totpuser',
                               'password': 'senha-forte-123',
                               'totp': code})[0].status_code, 12)
    check('mesmo codigo TOTP simultaneo passa uma vez so',
          codes.count(200) == 1 and set(codes) <= {200, 401, 429})

    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/auth/verify', operator='admin1',
        role='readonly', body={'username': 'admin1',
                               'password': 'errada-123456',
                               'totp': '000000'})[0].status_code, 32)
    check('rajada de login errado: 401/429, nunca 500',
          set(codes) <= {401, 429} and 401 in codes)

    codes = parallel(lambda cl, i: signed(
        cl, 'GET', '/admin-api/overview')[0].status_code, 32)
    check('overview simultaneo sem 500', codes == [200] * 32)

    # ------------------------------------------------------------------
    # Concorrencia: banimento, revogacao, equipe
    # ------------------------------------------------------------------
    def ban_or_unban(cl, i):
        if i % 2:
            return signed(cl, 'POST', '/admin-api/players/alvo/ban',
                          body={'reason': 't', 'confirm_username': 'alvo',
                                'duration_hours': 24})[0].status_code
        return signed(cl, 'POST', '/admin-api/players/alvo/unban',
                      body={'confirm_username': 'alvo'})[0].status_code

    bans_before = conn.execute('SELECT COUNT(*) FROM player_bans').fetchone()[0]
    codes = parallel(ban_or_unban, 16)
    bans_after = conn.execute('SELECT COUNT(*) FROM player_bans').fetchone()[0]
    check('ban/desban simultaneos serializam (8 bans registrados)',
          codes == [200] * 16 and bans_after - bans_before == 8)
    signed(c, 'POST', '/admin-api/players/alvo/unban',
           body={'confirm_username': 'alvo'})

    def perm_or_unban(cl, i):
        if i % 2:
            return signed(cl, 'POST', '/admin-api/players/alvo/ban',
                          body={'reason': 't', 'confirm_username': 'alvo',
                                'duration_hours': 0})[0].status_code
        return signed(cl, 'POST', '/admin-api/players/alvo/unban',
                      operator='admin1', role='admin',
                      body={'confirm_username': 'alvo'})[0].status_code

    codes = parallel(perm_or_unban, 12)
    row = conn.execute("SELECT is_banned, ban_expires_at FROM users "
                       "WHERE username='alvo'").fetchone()
    check('ban permanente do dono vence desban de admin simultaneo',
          set(codes) <= {200, 403} and row[0] == 1 and row[1] == '')
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/unban',
                     operator='admin1', role='admin',
                     body={'confirm_username': 'alvo'})
    check('admin nao desbane permanente depois da corrida',
          r.status_code == 403)
    signed(c, 'POST', '/admin-api/players/alvo/unban',
           body={'confirm_username': 'alvo'})

    def disable_or_gift(cl, i):
        if i == 0:
            return ('disable', signed(
                cl, 'POST', '/admin-api/team/sup3/status',
                body={'is_active': False})[0].status_code)
        return ('gift', signed(
            cl, 'POST', '/admin-api/players/alvo/gifts', operator='sup3',
            role='support', body={**gift, 'amount': 10})[0].status_code)

    res = parallel(disable_or_gift, 9)
    sent = conn.execute("SELECT COALESCE(SUM(amount),0) FROM player_gifts "
                        "WHERE sent_by='sup3'").fetchone()[0]
    check('desativar x enviar simultaneo: so o que linearizou antes vale',
          ('disable', 200) in res
          and all(code in (201, 403) for kind, code in res if kind == 'gift')
          and sent == 10 * sum(1 for kind, code in res
                                if kind == 'gift' and code == 201))
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     operator='sup3', role='support',
                     body={**gift, 'amount': 10})
    check('desativado nao envia depois', r.status_code == 403)

    # Revogacao em voo: versao de credencial mudou entre autenticar e
    # escrever -> a reconferencia dentro da trava recusa.
    from blueprints import admin_api
    from core.db import get_db
    current = conn.execute("SELECT cred_version FROM admin_users "
                           "WHERE username='maria'").fetchone()[0]
    with app.test_request_context('/admin-api/players/alvo/gifts'):
        with get_db() as db:
            stale = {'operator': 'maria', 'role': 'support',
                     'daily_gift_limit': 300, 'cred_version': current + 99,
                     'cred_version_header': current + 99}
            check('credencial trocada em voo recusa a escrita',
                  admin_api._revalidate_ctx(db, stale) is not None)
            fresh = {'operator': 'maria', 'role': 'support',
                     'daily_gift_limit': 300, 'cred_version': current,
                     'cred_version_header': current}
            check('credencial atual passa na reconferencia',
                  admin_api._revalidate_ctx(db, fresh) is None)
            db.rollback()

    make_team('equipe1', 'support', 100)
    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/team', body={
            'username': 'equipe1', 'role': 'support',
            'password': 'senha-forte-123',
            'daily_gift_limit': 100})[0].status_code, 8)
    row = conn.execute("SELECT COUNT(*), MAX(cred_version) FROM admin_users "
                       "WHERE username='equipe1'").fetchone()
    check('salvar equipe simultaneo: 1 linha, versao sobe 1 por sucesso',
          set(codes) <= {200, 429} and row[0] == 1
          and row[1] == 1 + codes.count(200))

    codes = parallel(lambda cl, i: signed(
        cl, 'POST', '/admin-api/team', body={
            'username': 'NovoUser' if i == 0 else 'novouser',
            'role': 'support', 'password': 'senha-forte-123',
            'daily_gift_limit': 10})[0].status_code, 2)
    total = conn.execute("SELECT COUNT(*) FROM admin_users WHERE "
                         "LOWER(username)='novouser'").fetchone()[0]
    check('equipe nao duplica por caixa sob paralelismo',
          total == 1 and set(codes) <= {200, 400, 429})

    # ------------------------------------------------------------------
    # Concorrencia: presente x resgate/cancelamento/reenvio
    # ------------------------------------------------------------------
    r = c.post('/register', json={'username': 'jogador1',
                                  'password': 'Zebra#Azul9182',
                                  'terms_accepted': True})
    assert r.status_code == 200, r.get_json()
    html = c.get('/').get_data(as_text=True)
    token = re.search(r'name="csrf-token" content="([^"]+)"', html)
    cookie = c.get_cookie('session')
    claim_headers = {'X-CSRF-Token': token.group(1)} if token else {}

    def claim(cl, gift_id):
        if cookie:
            cl.set_cookie('session', cookie.value)
        return cl.post(f'/player-gifts/{gift_id}/claim',
                       headers=claim_headers).status_code

    def insert_gift(amount, status='pending', expires='2099-01-01 00:00:00'):
        conn.execute(
            "INSERT INTO player_gifts (recipient,gift_type,item_id,amount,"
            "message,sent_by,status,expires_at,created_at) VALUES "
            "('jogador1','camarcoins','',?,'oi','Gabriel',?,?,"
            "'2020-01-01 00:00:00')", (amount, status, expires))
        conn.commit()
        return conn.execute('SELECT MAX(id) FROM player_gifts').fetchone()[0]

    gid = insert_gift(500)
    coins0 = conn.execute("SELECT coins FROM users WHERE "
                          "username='jogador1'").fetchone()[0]
    codes = parallel(lambda cl, i: claim(cl, gid), 16)
    coins1 = conn.execute("SELECT coins FROM users WHERE "
                          "username='jogador1'").fetchone()[0]
    check('resgate simultaneo credita uma vez so',
          sorted(codes) == [200] + [409] * 15 and coins1 - coins0 == 500)

    gid = insert_gift(700)
    coins0 = coins1

    def cancel_or_claim(cl, i):
        if i % 2:
            return ('cancel', signed(
                cl, 'POST', f'/admin-api/gifts/{gid}/cancel',
                body={})[0].status_code)
        return ('claim', claim(cl, gid))

    res = parallel(cancel_or_claim, 16)
    status = conn.execute('SELECT status FROM player_gifts WHERE id=?',
                          (gid,)).fetchone()[0]
    coins1 = conn.execute("SELECT coins FROM users WHERE "
                          "username='jogador1'").fetchone()[0]
    wins = [kind for kind, code in res if code == 200]
    check('cancelar x resgatar: um vencedor, saldo coerente',
          len(wins) == 1
          and status == ('claimed' if wins == ['claim'] else 'cancelled')
          and coins1 - coins0 == (700 if wins == ['claim'] else 0))

    gid = insert_gift(10, status='expired', expires='2020-01-01 00:00:00')

    def resend_or_cancel(cl, i):
        if i % 2:
            return ('resend', signed(
                cl, 'POST', f'/admin-api/gifts/{gid}/resend',
                body={})[0].status_code)
        return ('cancel', signed(
            cl, 'POST', f'/admin-api/gifts/{gid}/cancel',
            body={})[0].status_code)

    res = parallel(resend_or_cancel, 12)
    row = conn.execute('SELECT status, amount FROM player_gifts WHERE id=?',
                       (gid,)).fetchone()
    check('reenviar x cancelar: 1 reenvio, valor original intacto',
          [code for kind, code in res
           if kind == 'resend'].count(200) == 1
          and row[1] == 10 and row[0] in ('pending', 'cancelled'))

    # Linha corrompida nao credita nem reabre
    gid = insert_gift(999999999)
    coins0 = conn.execute("SELECT coins FROM users WHERE "
                          "username='jogador1'").fetchone()[0]
    code = claim(app.test_client(), gid)
    coins1 = conn.execute("SELECT coins FROM users WHERE "
                          "username='jogador1'").fetchone()[0]
    check('presente corrompido gigante nao credita sem 500',
          code == 409 and coins1 == coins0)
    conn.execute("UPDATE player_gifts SET status='expired' WHERE id=?", (gid,))
    conn.commit()
    # Cliente limpo, como o painel: o principal tem cookie de jogador
    # e o CSRF global barraria a chamada assinada.
    r, _, _ = signed(app.test_client(), 'POST',
                     f'/admin-api/gifts/{gid}/resend', body={})
    check('presente corrompido gigante nao reenvia', r.status_code == 409)

    print('test_beta341_admin_api_concurrency_fuzz: OK')


if __name__ == '__main__':
    run()
