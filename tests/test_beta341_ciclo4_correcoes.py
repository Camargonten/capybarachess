"""Beta 341 Ciclo 4: correcoes finais (cred obrigatorio, pacote, campos).

Prova, com segredos ficticios e SQLite temporario (sem rede):
1. Funcionario sem X-Admin-Cred-Version (v1) e recusado na leitura
   e na escrita; com header (v2) executa; dono e login seguem v1.
2. admin_api.py nao tem _verify_totp fail-open: o caminho real e
   _totp_counter, que recusa segredo vazio/curto/corrompido.
3. scripts/package_beta.py nao deixa vazar chave, settings.json,
   cobertura, log nem backup.zip -- sem barrar dado legitimo
   (opening_book.tsv.gz, .env.example).
4. Overview/detalhe nao calculam mais os campos que o painel
   descartava (daily_14d, generated_at_utc, burst, bans, gifts,
   bio, inventory, country_code, id, last_login).
"""
import hashlib
import hmac
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-de-teste-0123456789abcdef'

_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_PATH=f'{_tmp}/t.db', ADMIN_API_SECRET=SECRET,
    ADMIN_OWNER_USER='Gabriel', APP_ENV='test')
os.environ.pop('DATABASE_URL', None)

CHECKS = 0


def check(name, ok):
    global CHECKS
    CHECKS += 1
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def test_pacote():
    spec = importlib.util.spec_from_file_location(
        'package_beta', ROOT / 'scripts' / 'package_beta.py')
    pacote = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pacote)
    proibidos = [
        'chave.pem', 'pasta/CHAVE.PEM', 'chave.key', 'x.keystore',
        'x.jks', 'x.p12', 'x.pfx', 'settings.json',
        '.vscode/settings.json', '.idea/workspace.xml', '.coverage',
        '.coverage.host.123', 'htmlcov/index.html',
        '.pytest_cache/v/cache', 'app.log', 'backup.zip', 'a/bak.zip',
        'arquivo.bak', 'arquivo.bak2', 'sbom.cdx.json', 'capybara.db',
        '.env', '.env.local', 'modulo.pyc', '__pycache__/x.py',
    ]
    for caminho in proibidos:
        check(f'pacote barra {caminho}', pacote.is_forbidden(caminho))
    permitidos = [
        'app.py', '.env.example', 'static/portal.js',
        'core/data/opening_book.tsv.gz', 'tests/test_beta341_x.py',
        'templates/index.html',
    ]
    for caminho in permitidos:
        check(f'pacote permite {caminho}',
              not pacote.is_forbidden(caminho))
    entradas = [arc for _, arc in pacote.iter_package_files(str(ROOT))]
    vazados = [e for e in entradas
               if pacote.is_forbidden(e.split('/', 1)[1])]
    check('pacote real sem proibido na lista', vazados == [])
    check('pacote real mantem opening_book',
          any(e.endswith('core/data/opening_book.tsv.gz')
              for e in entradas))


def test_totp_fail_closed():
    from blueprints import admin_api
    check('admin_api sem _verify_totp fail-open',
          not hasattr(admin_api, '_verify_totp'))
    for segredo, codigo in [('', '000000'), (None, '000000'),
                            ('ABC', '000000'), ('!!!!', '000000'),
                            ('JBSWY3DPEHPK3PXP', ''),
                            ('JBSWY3DPEHPK3PXP', None),
                            ('JBSWY3DPEHPK3PXP', 'abcdef')]:
        check(f'_totp_counter recusa {segredo!r}/{codigo!r}',
              admin_api._totp_counter(segredo, codigo) is None)


from xadrez import app  # noqa: E402

jc = app.test_client()
conn = sqlite3.connect(f'{_tmp}/t.db')
conn.execute("INSERT INTO users (username,password,coins) "
             "VALUES ('alvo','x',100)")
conn.commit()


def signed(method, path, operator='Gabriel', role='owner', body=None,
           cred=None):
    """Chamada assinada como o painel: v2 com cred, v1 sem."""
    raw = json.dumps(body).encode() if body is not None else b''
    idem = str(uuid.uuid4()) if method == 'POST' else ''
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
    if cred is None:
        canonical = '\n'.join(['v1', method, path, operator, role,
                               '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    else:
        canonical = '\n'.join(['v2', method, path, operator, role,
                               str(cred), '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce,
               'X-Admin-Signature': hmac.new(
                   SECRET.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest(),
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    return jc.open(path, method=method, data=raw, headers=headers)


def test_cred_obrigatorio_e_campos():
    r = signed('POST', '/admin-api/team', body={
        'username': 'func4', 'role': 'admin',
        'password': 'senha-forte-123', 'daily_gift_limit': 25000})
    check('dono v1 cria funcionario (200+ok)',
          r.status_code == 200 and r.get_json()['ok'] is True)
    # Login segue v1 sem header (senha errada = 401 generico, nao
    # recusa de contrato): prova que a rota nao exige o header.
    r = signed('POST', '/admin-api/auth/verify', operator='func4',
               role='readonly',
               body={'username': 'func4', 'password': 'errada-123456',
                     'totp': '000000'})
    check('login v1 sem header chega na conferencia (401 generico)',
          r.status_code == 401)
    # Funcionario v1: leitura e escrita recusadas, sem gravar.
    r = signed('GET', '/admin-api/overview', operator='func4',
               role='admin')
    check('funcionario v1 leitura recusada',
          r.status_code == 403
          and r.get_json().get('code') == 'session_expired')
    gift = {'gift_type': 'camarcoins', 'amount': 10, 'item_id': '',
            'confirm_username': 'alvo', 'message': 'oi',
            'valid_days': 30}
    r = signed('POST', '/admin-api/players/alvo/gifts',
               operator='func4', role='admin', body=gift)
    gravados = conn.execute(
        'SELECT COUNT(*) FROM player_gifts').fetchone()[0]
    check('funcionario v1 escrita recusada sem gravar',
          r.status_code == 403 and gravados == 0)
    # Funcionario v2 com a versao atual executa.
    r = signed('POST', '/admin-api/players/alvo/gifts',
               operator='func4', role='admin', body=gift, cred=1)
    check('funcionario v2 presente executa (201)',
          r.status_code == 201)
    # Dono v1 segue lendo; overview sem os campos descartados.
    r = signed('GET', '/admin-api/overview')
    dados = r.get_json()
    check('dono v1 overview 200+ok',
          r.status_code == 200 and dados['ok'] is True)
    check('overview sem daily_14d/generated_at_utc/burst',
          'daily_14d' not in dados['games']
          and 'generated_at_utc' not in dados
          and 'burst' not in dados)
    check('overview mantem o que o painel exibe',
          set(dados['games']) == {'live_count', 'ranked_queue',
                                  'games_24h'}
          and set(dados['users']) == {'total', 'online_now',
                                      'active_24h', 'inactive_7d_plus',
                                      'banned'})
    # Lista de jogadores intacta (a remocao de campos foi do detalhe).
    r = signed('GET', '/admin-api/players')
    check('lista de jogadores 200+ok com alvo',
          r.status_code == 200 and r.get_json()['ok'] is True
          and [p['username'] for p in r.get_json()['players']]
          == ['alvo'])
    # Detalhe: so os 12 campos que o painel exibe (10 + gemeos *_str).
    r = signed('GET', '/admin-api/players/alvo')
    dados = r.get_json()
    check('detalhe 200+ok sem bans/gifts',
          r.status_code == 200 and dados['ok'] is True
          and 'bans' not in dados and 'gifts' not in dados)
    check('detalhe so com os 12 campos do painel',
          set(dados['player']) == {
              'username', 'display_name', 'coins', 'pentacoins',
              'coins_str', 'pentacoins_str',
              'rating', 'is_admin', 'is_banned', 'ban_reason',
              'ban_expires_at', 'last_seen_at'})


def run():
    test_pacote()
    test_totp_fail_closed()
    test_cred_obrigatorio_e_campos()
    print(f'OK test_beta341_ciclo4_correcoes ({CHECKS} checks)')


if __name__ == '__main__':
    run()
