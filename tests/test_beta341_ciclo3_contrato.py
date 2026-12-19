"""Beta 341 Ciclo 3: contrato status/cred_version painel x jogo.

Prova, com segredos ficticios e SQLite temporario (sem rede):
1. Status por rota: sucesso e SO o status esperado + ok is True
   (201 so na criacao de presente; 200 nas demais rotas admin).
   201/302 indevido, 200 sem ok e ok="true" viram erro no painel,
   nunca sucesso falso. GETs do jogo agora levam ok=true.
2. Sessao do painel vinculada a cred_version (header assinado v2):
   apos reset de senha/2FA, a chamada da sessao antiga nao executa
   (403 session_expired), sem esperar o poll de /auth/status.
   Adulterar/remover o header quebra a assinatura (401).
3. Docstrings com contrato + "Acesso:" nas 17 rotas de admin_api.py.
4. Placeholders do jogo tao rigidos quanto os do painel: prefixo,
   sufixo, disfarce (leet/confusivel/acento) e aspas aninhadas sao
   recusados tambem configurando so o jogo.
"""
import ast
import base64
import hashlib
import hmac
import importlib.util
import json
import os
import sqlite3
import struct
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
def _painel_dir():
    # CAPYBARA_ADMIN_DIR manda; senao layout entregue (painel/ ao lado
    # de jogo/) ou pasta irma capybara-admin. Sem painel (checkout so
    # do jogo no CI), a suite pula com motivo claro em vez de quebrar
    # ou passar verde falso.
    env = os.environ.get('CAPYBARA_ADMIN_DIR')
    candidatos = [Path(env)] if env else [
        ROOT.parents[1] / 'painel' / 'capybara-admin',
        ROOT.parent / 'capybara-admin']
    for cand in candidatos:
        if (cand / 'app.py').is_file():
            return cand
    return None

_painel = _painel_dir()
if _painel is None:
    print('SKIP test_beta341_ciclo3_contrato: capybara-admin ausente '
          'neste checkout (defina CAPYBARA_ADMIN_DIR)')
    raise SystemExit(0)
PAINEL_APP = _painel / 'app.py'
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-de-teste-0123456789abcdef'

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_PATH=f'{_tmp}/t.db', ADMIN_API_SECRET=SECRET,
    ADMIN_OWNER_USER='Gabriel', APP_ENV='test',
    GAME_API_URL='http://127.0.0.1:5000',
    ADMIN_OWNER_PASSWORD='senha-fake-longa-do-dono-123',
    ADMIN_TOTP_SECRET=base64.b32encode(b'12345678901234567890').decode(),
    ADMIN_SECRET_KEY='chave-fake-painel-0123456789abcdef', ADMIN_COOKIE_SECURE='false')
os.environ.pop('DATABASE_URL', None)
os.environ.pop('ADMIN_ALLOW_NO_2FA', None)

CHECKS = 0


def check(name, ok):
    global CHECKS
    CHECKS += 1
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def totp(key):
    digest = hmac.new(base64.b32decode(key),
                      struct.pack('>Q', int(time.time() // 30)),
                      hashlib.sha1).digest()
    pos = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


# ---------------------------------------------------------------- painel
spec = importlib.util.spec_from_file_location('painel_app', PAINEL_APP)
panel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(panel)
REAL_CALL = panel._call_game_api
reply = [({'ok': True}, 200)]
calls = []


def fake_call(method, path, body=None, idem_key='', **kw):
    calls.append((method, path, body, kw))
    return reply[0]


panel._call_game_api = fake_call


def painel_client(role='owner', operator='Gabriel', owner_account=True,
                  cred_version=None, role_checked_at=None):
    c = panel.app.test_client()
    now = time.time()
    with c.session_transaction() as s:
        s.update(operator=operator, role=role, login_at=now, last_seen=now,
                 is_owner_account=owner_account,
                 sid=f'sid-{operator}-{time.time_ns()}',
                 role_checked_at=now if role_checked_at is None
                 else role_checked_at,
                 cred_version=cred_version, daily_limit=None,
                 cred_fp=panel._owner_cred_fp() if owner_account else None,
                 csrf_token='csrf-ficticio')
    return c


H = {'X-CSRF-Token': 'csrf-ficticio', 'X-Idempotency-Key': 'idem-ficticia-1'}


def test_status_painel():
    acoes = [
        ('ban', '/api/players/alvo/ban', 200,
         {'duration_hours': 24, 'reason': 'motivo ficticio',
          'confirm_username': 'alvo'}),
        ('unban', '/api/players/alvo/unban', 200,
         {'confirm_username': 'alvo'}),
        ('presente', '/api/players/alvo/gifts', 201,
         {'gift_type': 'camarcoins', 'amount': 10,
          'confirm_username': 'alvo'}),
        ('reenviar', '/api/gifts/7/resend', 200, {}),
        ('cancelar', '/api/gifts/7/cancel', 200, {}),
        ('salvar equipe', '/api/team', 200,
         {'username': 'novo1', 'role': 'admin',
          'password': 'senha-fake-1', 'daily_gift_limit': 1}),
        ('status equipe', '/api/team/novo1/status', 200,
         {'is_active': False}),
    ]
    for nome, url, esperado, payload in acoes:
        outro = 200 if esperado == 201 else 201
        casos = [(({'ok': True, 'gift_id': 7}, esperado), esperado),
                 (({'ok': True}, outro), 502),
                 (({'ok': True}, 302), 502),
                 (({}, esperado), 502),
                 (({'ok': 'true'}, esperado), 502),
                 (({'error': 'recusado'}, 403), 403),
                 (({'error': 'interno'}, 401), 502)]
        for resposta, status in casos:
            reply[0] = resposta
            r = painel_client(operator=f'op-{time.time_ns()}').post(
                url, json=payload, headers=H)
            check(f'painel {nome}: jogo {resposta[1]} '
                  f'ok={resposta[0].get("ok")!r} -> {status}',
                  r.status_code == status)
    leituras = [
        ('overview', '/api/overview', {'ok': True, 'users': {}}),
        ('players', '/api/players', {'ok': True, 'players': [], 'total': 0}),
        ('detalhe', '/api/players/alvo', {'ok': True, 'player': {}}),
        ('presentes', '/api/gifts', {'ok': True, 'gifts': []}),
        ('auditoria', '/api/audit', {'ok': True, 'logs': []}),
        ('equipe', '/api/team', {'ok': True, 'team': []}),
    ]
    for nome, url, sucesso in leituras:
        casos = [((sucesso, 200), 200),
                 (({'ok': True}, 201), 502),
                 (({'error': 'x'}, 201), 502),
                 (({'error': 'x'}, 302), 502),
                 (({}, 200), 502),
                 (({'ok': 'true'}, 200), 502),
                 (({'error': 'nao achou'}, 404), 404),
                 (({'error': 'interno'}, 401), 502)]
        for resposta, status in casos:
            reply[0] = resposta
            r = painel_client(operator=f'op-{time.time_ns()}').get(url)
            check(f'painel GET {nome}: jogo {resposta[1]} -> {status}',
                  r.status_code == status)


def test_sessao_painel():
    # Funcionario sem cred_version na sessao reloga, sem chamar o jogo.
    calls.clear()
    reply[0] = ({'ok': True}, 200)
    c = painel_client(role='admin', operator='func1', owner_account=False,
                      cred_version=None)
    r = c.get('/api/overview')
    check('painel: sessao funcionario sem cred_version expira',
          r.status_code == 401 and calls == [])
    # Credencial trocada: jogo responde 403 session_expired, painel
    # revoga o cookie na hora (proxima chamada ja e 401).
    c = painel_client(role='admin', operator='func1', owner_account=False,
                      cred_version=1)
    reply[0] = ({'error': 'Seu acesso mudou. Entre de novo.',
                 'code': 'session_expired'}, 403)
    r = c.post('/api/players/alvo/gifts',
               json={'gift_type': 'camarcoins', 'amount': 10,
                     'confirm_username': 'alvo'}, headers=H)
    check('painel: 403 session_expired do jogo vira 401',
          r.status_code == 401
          and r.get_json().get('code') == 'session_expired')
    reply[0] = ({'ok': True}, 200)
    check('painel: cookie revogado nao volta', c.get('/api/overview').status_code == 401)
    # Poll: cred_version divergente com ok derruba; ok texto nao e sucesso.
    c = painel_client(role='admin', operator='func1', owner_account=False,
                      cred_version=1, role_checked_at=0)
    reply[0] = ({'ok': True, 'role': 'admin', 'cred_version': 2}, 200)
    check('painel: poll com cred_version nova derruba sessao',
          c.get('/api/overview').status_code == 401)
    c = painel_client(role='admin', operator='func1', owner_account=False,
                      cred_version=1, role_checked_at=0)
    reply[0] = ({'ok': 'true', 'role': 'admin', 'cred_version': 1}, 200)
    check('painel: poll ok="true" nao confirma sessao (502 na leitura)',
          c.get('/api/overview').status_code == 502)


def test_login_painel():
    for store in (panel._login_fails, panel._login_account_fails,
                  panel._login_ip_attempts):
        store.clear()

    def tentar(resposta):
        reply[0] = resposta
        calls.clear()
        c = panel.app.test_client()
        c.get('/login')
        with c.session_transaction() as s:
            csrf = s['csrf_token']
        r = c.post('/login', data={'csrf_token': csrf, 'operator': 'func1',
                                   'password': 'senha-fake-1',
                                   'totp': '123456'})
        return c, r

    _, r = tentar(({'ok': 'true', 'username': 'func1', 'role': 'admin',
                    'cred_version': 1}, 200))
    check('painel login: ok="true" nao entra', r.status_code == 200)
    _, r = tentar(({'ok': True, 'username': 'func1', 'role': 'admin',
                    'cred_version': '1'}, 200))
    check('painel login: cred_version texto nao cria sessao sem vinculo',
          r.status_code == 200)
    _, r = tentar(({'ok': True, 'username': 'func1', 'role': 'admin',
                    'cred_version': 1}, 201))
    check('painel login: 201 indevido nao entra', r.status_code == 200)
    c, r = tentar(({'ok': True, 'username': 'func1', 'role': 'admin',
                    'daily_gift_limit': 100, 'cred_version': 3}, 200))
    with c.session_transaction() as s:
        cred = s.get('cred_version')
    check('painel login: 200+ok entra e guarda cred_version',
          r.status_code == 302 and cred == 3)
    check('painel login: verify vai sem vinculo de sessao anterior',
          calls and calls[-1][3].get('cred_version') is None)


def test_assinatura_painel():
    panel._call_game_api = REAL_CALL
    captured = []

    class Resp:
        status = 200

        def read(self, n=-1):
            return b'{"ok": true}'

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    orig_open = panel._OPENER.open
    panel._OPENER.open = lambda req, timeout=None: (captured.append(req), Resp())[1]
    try:
        from flask import session
        with panel.app.test_request_context(
                '/', environ_base={'REMOTE_ADDR': '203.0.113.9'}):
            session.update(operator='func1', role='admin', cred_version=2)
            data, code = panel._call_game_api('GET', '/admin-api/overview')
        check('painel assina: funcionario chama com sucesso mock',
              (data, code) == ({'ok': True}, 200))
        req = captured[-1]
        headers = {k.lower(): v for k, v in req.headers.items()}
        check('painel assina: header cred_version da sessao',
              headers.get('x-admin-cred-version') == '2')
        canonical = '\n'.join([
            'v2', 'GET', '/admin-api/overview', 'func1', 'admin', '2',
            '203.0.113.9', '', headers['x-admin-timestamp'],
            headers['x-admin-nonce'], hashlib.sha256(b'').hexdigest()])
        expected = hmac.new(SECRET.encode(), canonical.encode(),
                            hashlib.sha256).hexdigest()
        check('painel assina: assinatura v2 cobre a versao',
              headers.get('x-admin-signature') == expected)
        with panel.app.test_request_context(
                '/', environ_base={'REMOTE_ADDR': '203.0.113.9'}):
            session.update(operator='Gabriel', role='owner',
                           cred_version=None)
            panel._call_game_api('GET', '/admin-api/overview')
        headers = {k.lower(): v for k, v in captured[-1].headers.items()}
        canonical = '\n'.join([
            'v1', 'GET', '/admin-api/overview', 'Gabriel', 'owner',
            '203.0.113.9', '', headers['x-admin-timestamp'],
            headers['x-admin-nonce'], hashlib.sha256(b'').hexdigest()])
        expected = hmac.new(SECRET.encode(), canonical.encode(),
                            hashlib.sha256).hexdigest()
        check('painel assina: dono sem header, canonico v1',
              'x-admin-cred-version' not in headers
              and headers.get('x-admin-signature') == expected)
        antes = len(captured)
        with panel.app.test_request_context(
                '/', environ_base={'REMOTE_ADDR': '203.0.113.9'}):
            session.update(operator='func1', role='admin',
                           cred_version='2')
            _, code = panel._call_game_api('GET', '/admin-api/overview')
        check('painel assina: cred_version quebrada nao chama sem vinculo',
              code == 502 and len(captured) == antes)
    finally:
        panel._OPENER.open = orig_open
        panel._call_game_api = fake_call


# ------------------------------------------------------------------ jogo
from xadrez import app  # noqa: E402

jc = app.test_client()
conn = sqlite3.connect(f'{_tmp}/t.db')
conn.execute("INSERT INTO users (username,password,coins) VALUES ('alvo','x',100)")
conn.commit()


def signed(method, path, operator='Gabriel', role='owner', body=None,
           cred=None, sign_cred='same', secret=SECRET):
    """Chamada assinada como o painel: v2 com cred, v1 sem."""
    raw = json.dumps(body).encode() if body is not None else b''
    idem = str(uuid.uuid4()) if method == 'POST' else ''
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
    versao = cred if sign_cred == 'same' else sign_cred
    if versao is None:
        canonical = '\n'.join(['v1', method, path, operator, role,
                               '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    else:
        canonical = '\n'.join(['v2', method, path, operator, role,
                               str(versao), '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    sig = hmac.new(secret.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    return jc.open(path, method=method, data=raw, headers=headers)


GIFT = {'gift_type': 'camarcoins', 'amount': 10, 'item_id': '',
        'confirm_username': 'alvo', 'message': 'oi', 'valid_days': 30}


def test_jogo_contrato_e_cred():
    r = signed('POST', '/admin-api/team', body={
        'username': 'func1', 'role': 'admin',
        'password': 'senha-forte-123', 'daily_gift_limit': 25000})
    check('jogo: cria func1 (200+ok)',
          r.status_code == 200 and r.get_json()['ok'] is True)
    totp1 = r.get_json()['totp_secret']
    r = signed('POST', '/admin-api/auth/verify', operator='func1',
               role='readonly',
               body={'username': 'func1', 'password': 'senha-forte-123',
                     'totp': totp(totp1)})
    check('jogo: login devolve cred_version 1',
          r.status_code == 200 and r.get_json()['cred_version'] == 1)
    for path in ('/admin-api/health', '/admin-api/overview',
                 '/admin-api/players', '/admin-api/players/alvo',
                 '/admin-api/gifts', '/admin-api/audit',
                 '/admin-api/team', '/admin-api/auth/status'):
        r = signed('GET', path)
        check(f'jogo: GET {path} 200+ok',
              r.status_code == 200 and r.get_json().get('ok') is True)
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT, cred=1)
    check('jogo: presente sessao atual (201+ok)',
          r.status_code == 201 and r.get_json()['ok'] is True)
    # Dono reseta senha/2FA: cred_version sobe para 2.
    r = signed('POST', '/admin-api/team', body={
        'username': 'func1', 'role': 'admin',
        'password': 'outra-senha-forte-456', 'daily_gift_limit': 25000})
    check('jogo: reset pelo dono (200+ok)', r.status_code == 200)
    totp2 = r.get_json()['totp_secret']
    antes = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT, cred=1)
    depois = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    check('jogo: presente sem relogar apos reset nao executa',
          r.status_code == 403
          and r.get_json().get('code') == 'session_expired'
          and depois == antes)
    for path in ('/admin-api/overview', '/admin-api/auth/status',
                 '/admin-api/players'):
        r = signed('GET', path, operator='func1', role='admin', cred=1)
        check(f'jogo: leitura {path} sem relogar recusada',
              r.status_code == 403
              and r.get_json().get('code') == 'session_expired')
    # Adulterar a versao no header sem reassinar quebra a assinatura.
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT, cred=1, sign_cred=2)
    check('jogo: header adulterado -> 401', r.status_code == 401)
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT, cred=None, sign_cred=2)
    check('jogo: remover header da chamada v2 -> 401', r.status_code == 401)
    for formato in ('0', '01', '-1', 'abc', '1.0', '99999999999999999999'):
        r = signed('GET', '/admin-api/overview', operator='func1',
                   role='admin', cred=formato)
        check(f'jogo: cred_version formato {formato!r} -> 401',
              r.status_code == 401)
    # Dono nao tem cred_version; login nao carrega vinculo.
    r = signed('GET', '/admin-api/overview', cred=1)
    check('jogo: dono com header de funcionario -> 403',
          r.status_code == 403)
    r = signed('POST', '/admin-api/auth/verify', operator='func1',
               role='readonly', cred=2,
               body={'username': 'func1',
                     'password': 'outra-senha-forte-456',
                     'totp': totp(totp2)})
    check('jogo: login com header de sessao anterior -> 401',
          r.status_code == 401)
    # Relogar com a credencial nova vincula a versao atual.
    r = signed('POST', '/admin-api/auth/verify', operator='func1',
               role='readonly',
               body={'username': 'func1',
                     'password': 'outra-senha-forte-456',
                     'totp': totp(totp2)})
    check('jogo: relogin devolve cred_version 2',
          r.status_code == 200 and r.get_json()['cred_version'] == 2)
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT, cred=2)
    check('jogo: presente apos relogar executa (201)',
          r.status_code == 201)
    # Ciclo 4: header obrigatorio para funcionario -- chamada v1 sem
    # vinculo (painel antigo) e recusada na leitura e na escrita,
    # sem gravar; dono e login seguem v1 (provados acima).
    r = signed('GET', '/admin-api/overview', operator='func1', role='admin')
    check('jogo: funcionario v1 sem header recusado (leitura)',
          r.status_code == 403
          and r.get_json().get('code') == 'session_expired')
    antes = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    r = signed('POST', '/admin-api/players/alvo/gifts', operator='func1',
               role='admin', body=GIFT)
    depois = conn.execute('SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    check('jogo: funcionario v1 sem header recusado (escrita, sem gravar)',
          r.status_code == 403
          and r.get_json().get('code') == 'session_expired'
          and depois == antes)
    # Segunda trava dentro da escrita.
    from blueprints import admin_api
    from core.db import get_db
    with app.test_request_context('/admin-api/players/alvo/gifts'):
        with get_db() as db:
            stale = {'operator': 'func1', 'role': 'admin',
                     'daily_gift_limit': 25000, 'cred_version': 2,
                     'cred_version_header': 1}
            resultado = admin_api._revalidate_ctx(db, stale)
            check('jogo: _revalidate_ctx barra versao de sessao antiga',
                  resultado is not None and resultado[1] == 403
                  and resultado[0].get_json().get('code')
                  == 'session_expired')
            fresh = {**stale, 'cred_version_header': 2}
            check('jogo: _revalidate_ctx aceita versao atual',
                  admin_api._revalidate_ctx(db, fresh) is None)
            sem_header = {k: v for k, v in fresh.items()
                          if k != 'cred_version_header'}
            resultado = admin_api._revalidate_ctx(db, sem_header)
            check('jogo: _revalidate_ctx barra funcionario sem header',
                  resultado is not None and resultado[1] == 403
                  and resultado[0].get_json().get('code')
                  == 'session_expired')
            db.rollback()


def test_placeholders_jogo():
    variantes = [
        ('sufixo', 'troque-por-um-segredo-longo-e-aleatorio-123'),
        ('prefixo', 'x-troque-por-um-segredo-longo-e-aleatorio'),
        ('leet', 'tr0que-p0r-um-segredo-longo-e-aleatorio-123'),
        ('acento+sufixo', 'troque-por-um-segredo-longo-e-aleatório-123'),
        ('defina+sufixo', 'defina-uma-senha-longa-so-sua-123456789'),
        ('mesmo-segredo+sufixo', 'mesmo-segredo-configurado-no-jogo-2026'),
        ('base32+sufixo', 'BASE32_DO_SEU_AUTENTICADOR-123456789'),
        ('confusivel cirilico', 'trоque-por-um-segredo-longo-e-aleatorio-1'),
    ]
    for nome, segredo in variantes:
        os.environ['ADMIN_API_SECRET'] = segredo
        r = signed('GET', '/admin-api/overview', secret=segredo)
        check(f'jogo placeholder {nome} -> 401 generico', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = \
        '\'"troque-por-um-segredo-longo-e-aleatorio-123"\''
    r = signed('GET', '/admin-api/overview',
               secret='troque-por-um-segredo-longo-e-aleatorio-123')
    check('jogo placeholder aspas aninhadas+sufixo -> 401',
          r.status_code == 401)
    # Byte invalido no ambiente vira surrogate na leitura (environb).
    os.environb[b'ADMIN_API_SECRET'] = b'segredo-fake-\xff-0123456789ab'
    r = signed('GET', '/admin-api/overview', secret='x' * 40)
    check('jogo segredo com surrogate -> 401 (nao 500)',
          r.status_code == 401)
    for nome, segredo in [
            ('legitimo com palavra secret',
             'secret-ficticio-aleatorio-0123456789abcdef'),
            ('legitimo comum',
             'minha-senha-longa-e-aleatoria-ficticia-123')]:
        os.environ['ADMIN_API_SECRET'] = segredo
        r = signed('GET', '/admin-api/overview', secret=segredo)
        check(f'jogo {nome} aceito (200)', r.status_code == 200)
    os.environ['ADMIN_API_SECRET'] = SECRET


def test_docstrings():
    tree = ast.parse((ROOT / 'blueprints' / 'admin_api.py').read_text())
    rotas = [n for n in tree.body if isinstance(n, ast.FunctionDef) and any(
        isinstance(d, ast.Call) and getattr(d.func, 'attr', None) == 'route'
        for d in n.decorator_list)]
    check('admin_api: 17 rotas', len(rotas) == 17)
    for n in rotas:
        doc = ast.get_docstring(n) or ''
        check(f'docstring {n.name}: contrato + Acesso:',
              'Acesso:' in doc
              and len(doc.split('Acesso:')[0].strip()) >= 10
              and 'acesso: publico' not in doc.lower())


def run():
    test_docstrings()
    test_status_painel()
    test_sessao_painel()
    test_login_painel()
    test_assinatura_painel()
    test_jogo_contrato_e_cred()
    test_placeholders_jogo()
    print(f'OK test_beta341_ciclo3_contrato ({CHECKS} checks)')


if __name__ == '__main__':
    run()
