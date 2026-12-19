"""Beta 340/341: regressao de seguranca da API interna assinada.

Sobe o jogo de verdade (test client, SQLite temporario, dados ficticios) e
prova as falhas corrigidas: sem assinatura/cargo nao vira dono, assinatura
adulterada/expirada/repetida e recusada, 2FA nao reusa, teto diario vale
para os tres tipos e cancelar nao devolve cota, tipos estritos, equipe
idempotente e limite por operador.
"""
import base64
import hashlib
import hmac
import json
import os
import sqlite3
import struct
import sys
import tempfile
import time
import urllib.parse
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-beta340-0123456789abcdef'


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def totp(key):
    d = hmac.new(base64.b32decode(key), struct.pack('>Q', int(time.time() // 30)),
                 hashlib.sha1).digest()
    return f"{(struct.unpack('>I', d[d[-1] & 15:(d[-1] & 15) + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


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
           idem=None, operator_ip='203.0.113.9', timestamp=None, nonce=None,
           tamper=False, cred='auto'):
    raw = json.dumps(body).encode() if body is not None else b''
    idem = idem if idem is not None else (str(uuid.uuid4()) if body is not None else '')
    ts = str(timestamp if timestamp is not None else int(time.time()))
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
    if cred is None:
        canonical = '\n'.join(['v1', method, path, operator, role, operator_ip,
                               idem, ts, nonce, hashlib.sha256(raw).hexdigest()])
    else:
        canonical = '\n'.join(['v2', method, path, operator, role, str(cred),
                               operator_ip, idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    sig = hmac.new(os.environ.get('ADMIN_API_SECRET', SECRET).encode(), canonical.encode(), hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': operator_ip, 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    if tamper:
        raw = raw.replace(b'24', b'720', 1)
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

    ban = {'reason': 'teste', 'confirm_username': 'alvo', 'duration_hours': 0}
    r = c.post('/admin-api/players/alvo/ban', json=ban,
               headers={'X-Admin-Api-Key': SECRET})
    check('segredo no cabecalho nao autentica mais', r.status_code == 401)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', operator='invasor',
                     role='owner', body=ban)
    check('cargo de dono forjado recusado', r.status_code == 403)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', role='readonly', body=ban)
    check('dono com cargo readonly recusado', r.status_code == 403)
    r, headers, raw = signed(c, 'POST', '/admin-api/players/alvo/ban',
                             body={**ban, 'duration_hours': 24})
    check('ban assinado do dono', r.status_code == 200)
    r = c.open('/admin-api/players/alvo/ban', method='POST', data=raw, headers=headers)
    check('replay da mesma chamada recusado', r.status_code == 401)
    row = conn.execute("SELECT ip_address FROM admin_audit_log WHERE action='ban_player'").fetchone()
    check('auditoria grava IP do operador', row and row['ip_address'] == '203.0.113.9')
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/unban',
                     body={'confirm_username': 'alvo'})
    check('desban assinado', r.status_code == 200)

    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban',
                     body={**ban, 'duration_hours': 10 ** 12})
    check('duracao absurda recusada sem 500', r.status_code == 400)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban',
                     body={**ban, 'duration_hours': '24'}, tamper=False)
    check('duracao texto recusada', r.status_code == 400)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban',
                     body={**ban, 'duration_hours': 24}, tamper=True)
    check('corpo adulterado recusado', r.status_code == 401)
    r, _, _ = signed(c, 'GET', '/admin-api/overview',
                     timestamp=int(time.time()) - 3600)
    check('assinatura expirada recusada', r.status_code == 401)

    # Placeholder do .env.example nao vale como segredo, mesmo assinado certo
    os.environ['ADMIN_API_SECRET'] = 'troque-por-um-segredo-longo-e-aleatorio'
    r, _, _ = signed(c, 'GET', '/admin-api/overview')
    check('placeholder de segredo recusado 401 generico', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = '"troque-por-um-segredo-longo-e-aleatorio"'
    r, _, _ = signed(c, 'GET', '/admin-api/overview')
    check('placeholder entre aspas recusado', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = 'Troque_Por_Um_Segredo_Longo_E_Aleatorio'
    r, _, _ = signed(c, 'GET', '/admin-api/overview')
    check('placeholder capitalizado recusado', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = 'troque-por-um-segredo-longo-e-aleatório'
    r, _, _ = signed(c, 'GET', '/admin-api/overview')
    check('placeholder acentuado recusado', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = SECRET

    # Equipe: idempotencia, nome do dono, senha curta, is_active texto
    team = {'username': 'maria', 'role': 'support', 'password': 'senha-forte-123',
            'daily_gift_limit': 300}
    key = str(uuid.uuid4())
    r, _, _ = signed(c, 'POST', '/admin-api/team', body=team, idem=key)
    maria_totp = r.get_json().get('totp_secret', '')
    check('equipe criada', r.status_code == 200 and maria_totp)
    hash1 = conn.execute("SELECT password_hash FROM admin_users WHERE username='maria'").fetchone()[0]
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={**team, 'password': 'outra-senha-456'}, idem=key)
    hash2 = conn.execute("SELECT password_hash FROM admin_users WHERE username='maria'").fetchone()[0]
    # Beta 342: mesma chave com payload diferente = 409 visivel (antes
    # devolvia o sucesso antigo em silencio); senha/2FA nao trocam.
    check('mesma chave, payload diferente = 409 sem trocar senha/2FA',
          r.status_code == 409 and not r.get_json().get('totp_secret') and hash1 == hash2)
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={**team, 'username': 'gabriel'})
    check('membro com nome do dono recusado', r.status_code == 400)
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={**team, 'username': 'joao', 'password': 'curta123'})
    check('senha de equipe curta recusada', r.status_code == 400)
    r, _, _ = signed(c, 'POST', '/admin-api/team/maria/status',
                     body={'is_active': 'false'})
    check('is_active texto recusado', r.status_code == 400)
    check('maria continua ativa',
          conn.execute("SELECT is_active FROM admin_users WHERE username='maria'").fetchone()[0] == 1)

    # 2FA de funcionario nao reusa
    code = totp(maria_totp)
    verify = {'username': 'maria', 'password': 'senha-forte-123', 'totp': code}
    r, _, _ = signed(c, 'POST', '/admin-api/auth/verify', operator='maria',
                     role='readonly', body=verify)
    check('login funcionario', r.status_code == 200)
    r, _, _ = signed(c, 'POST', '/admin-api/auth/verify', operator='maria',
                     role='readonly', body=verify)
    check('replay do codigo 2FA recusado', r.status_code == 401)

    # Teto diario: cancelar nao devolve cota
    gift = {'gift_type': 'camarcoins', 'amount': 200, 'confirm_username': 'alvo',
            'message': 'oi', 'valid_days': 30}
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     operator='maria', role='support', body=gift)
    gid = r.get_json().get('gift_id')
    check('presente suporte dentro do teto', r.status_code == 201)
    r, _, _ = signed(c, 'POST', f'/admin-api/gifts/{gid}/cancel', body={})
    check('dono cancela', r.status_code == 200)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts',
                     operator='maria', role='support', body=gift)
    check('cancelar nao devolve cota diaria', r.status_code == 403)

    # Reenvio conta contra o teto do dia (sem contar ele mesmo duas vezes)
    conn.execute(
        "INSERT INTO player_gifts (recipient,gift_type,item_id,amount,message,"
        "sent_by,status,expires_at) VALUES ('alvo','camarcoins','',200,'oi',"
        "'maria','expired','2020-01-01 00:00:00')")
    conn.commit()
    expired_id = conn.execute("SELECT MAX(id) AS i FROM player_gifts").fetchone()['i']
    r, _, _ = signed(c, 'POST', f'/admin-api/gifts/{expired_id}/resend',
                     operator='maria', role='support', body={})
    check('reenvio acima do teto do dia recusado', r.status_code == 403)
    conn.execute("DELETE FROM player_gifts WHERE sent_by='maria' AND status='cancelled'")
    conn.commit()
    rkey = str(uuid.uuid4())
    r, _, _ = signed(c, 'POST', f'/admin-api/gifts/{expired_id}/resend',
                     operator='maria', role='support', body={}, idem=rkey)
    check('reenvio dentro do teto', r.status_code == 200)
    r, _, _ = signed(c, 'POST', f'/admin-api/gifts/{expired_id}/resend',
                     operator='maria', role='support', body={}, idem=rkey)
    check('reenvio repetido e idempotente', r.status_code == 200)

    # Admin: teto diario de pentacoins/itens e cancelar presente do dono
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={'username': 'admin1', 'role': 'admin',
                           'password': 'senha-forte-123', 'daily_gift_limit': 25000})
    check('admin criado', r.status_code == 200)
    penta = {'gift_type': 'pentacoins', 'amount': 50, 'confirm_username': 'alvo',
             'message': 'oi', 'valid_days': 30}
    codes = [signed(c, 'POST', '/admin-api/players/alvo/gifts', operator='admin1',
                    role='admin', body=penta)[0].status_code for _ in range(3)]
    check('teto diario de pentacoins', codes == [201, 201, 403])
    item = {'gift_type': 'item', 'amount': 1, 'item_id': 'frame_oak',
            'confirm_username': 'alvo', 'message': 'oi', 'valid_days': 30}
    codes = [signed(c, 'POST', '/admin-api/players/alvo/gifts', operator='admin1',
                    role='admin', body=item)[0].status_code for _ in range(11)]
    check('teto diario de itens', codes[:10] == [201] * 10 and codes[10] == 403)
    big = {'gift_type': 'camarcoins', 'amount': 999999, 'confirm_username': 'alvo',
           'message': 'oi', 'valid_days': 30}
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', body=big)
    big_id = r.get_json().get('gift_id')
    r, _, _ = signed(c, 'POST', f'/admin-api/gifts/{big_id}/cancel',
                     operator='admin1', role='admin', body={})
    check('admin nao cancela presente grande do dono', r.status_code == 403)

    # Somente leitura: lista sim, detalhe nao
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={'username': 'leitor', 'role': 'readonly',
                           'password': 'senha-forte-123', 'daily_gift_limit': 0})
    r, _, _ = signed(c, 'GET', '/admin-api/players', operator='leitor', role='readonly')
    check('readonly lista jogadores', r.status_code == 200)
    r, _, _ = signed(c, 'GET', '/admin-api/players/alvo', operator='leitor', role='readonly')
    check('readonly sem detalhe do jogador', r.status_code == 403)
    r, _, _ = signed(c, 'GET', '/admin-api/auth/status', operator='leitor', role='readonly')
    check('status devolve cargo do banco',
          r.status_code == 200 and r.get_json()['role'] == 'readonly')

    # Ban vencido e presente pendente vencido nao contam
    conn.execute("UPDATE users SET is_banned=1, ban_expires_at='2020-01-01 00:00:00' WHERE username='alvo'")
    conn.execute("UPDATE player_gifts SET expires_at='2020-01-01 00:00:00' WHERE status='pending'")
    conn.commit()
    r, _, _ = signed(c, 'GET', '/admin-api/overview')
    check('ban vencido nao conta', r.get_json()['users']['banned'] == 0)
    check('pendente vencido nao conta', r.get_json()['economy']['pending_gifts'] == 0)
    r, _, _ = signed(c, 'GET', '/admin-api/players')
    check('jogador nao aparece banido',
          [p['is_banned'] for p in r.get_json()['players'] if p['username'] == 'alvo'] == [False])

    # Nick com espaco/acento: assinatura confere com a rota codificada
    conn.execute("INSERT INTO users (username,password,coins) VALUES ('zé teste','x',0)")
    conn.commit()
    path = '/admin-api/players/' + urllib.parse.quote('zé teste', safe='') + '/ban'
    r, _, _ = signed(c, 'POST', path,
                     body={'reason': 't', 'confirm_username': 'zé teste',
                           'duration_hours': 24})
    check('nick com espaco/acento assina e bane', r.status_code == 200)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', body=ban, idem='')
    check('escrita sem idempotencia recusada', r.status_code == 400)

    # Reenvio de pilha antiga conta contra o teto de hoje
    old_ids = []
    for _ in range(3):
        conn.execute(
            "INSERT INTO player_gifts (recipient,gift_type,item_id,amount,message,"
            "sent_by,status,expires_at,created_at) VALUES ('alvo','pentacoins','',50,"
            "'oi','outro','expired','2020-01-01 00:00:00','2020-01-01 00:00:00')")
        old_ids.append(conn.execute("SELECT MAX(id) AS i FROM player_gifts").fetchone()['i'])
    conn.commit()
    # admin1 ja usou 100 pentacoins hoje: nenhum reenvio passa
    codes = [signed(c, 'POST', f'/admin-api/gifts/{i}/resend', operator='admin1',
                    role='admin', body={})[0].status_code for i in old_ids]
    check('reenvio antigo nao fura teto diario', codes == [403, 403, 403])

    # Admin nao desfaz banimento permanente do dono
    conn.execute("UPDATE users SET is_banned=1, ban_expires_at='' WHERE username='alvo'")
    conn.commit()
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/unban', operator='admin1',
                     role='admin', body={'confirm_username': 'alvo'})
    check('admin nao desbane permanente', r.status_code == 403)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', operator='admin1',
                     role='admin',
                     body={'reason': 't', 'confirm_username': 'alvo', 'duration_hours': 24})
    check('admin nao re-bane por cima do permanente', r.status_code == 403)
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/unban',
                     body={'confirm_username': 'alvo'})
    check('dono desbane permanente', r.status_code == 200)

    # Mesma chave de idempotencia em rotas diferentes nao se apaga
    shared = str(uuid.uuid4())
    r1, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', body=gift, idem=shared)
    r2, _, _ = signed(c, 'POST', '/admin-api/players/alvo/gifts', body=gift, idem=shared)
    check('mesma chave mesma rota nao duplica',
          r1.status_code == 201 and r2.status_code == 201
          and r1.get_json()['gift_id'] == r2.get_json()['gift_id'])

    # Payload estranho nao vira 500
    r, _, _ = signed(c, 'GET', '/admin-api/overview', timestamp='²')
    check('timestamp estranho recusado sem 500', r.status_code == 401)
    r, _, _ = signed(c, 'POST', '/admin-api/gifts/99999999999999999999/cancel', body={})
    check('gift_id gigante sem 500', r.status_code == 404)

    # Co-dono (funcionario owner) nao gere equipe nem eleva o proprio teto
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={'username': 'codono', 'role': 'owner',
                           'password': 'senha-forte-123', 'daily_gift_limit': 100})
    check('co-dono criado pelo dono', r.status_code == 200)
    r, _, _ = signed(c, 'POST', '/admin-api/team', operator='codono', role='owner',
                     body={'username': 'codono', 'role': 'owner',
                           'password': 'senha-forte-123', 'daily_gift_limit': 1000000})
    check('co-dono nao eleva o proprio teto', r.status_code == 403)
    r, _, _ = signed(c, 'POST', '/admin-api/auth/verify', operator='maria',
                     role='readonly',
                     body={'username': 'maria', 'password': 'senha-forte-123',
                           'totp': '١٢٣٤٥٦'})
    check('TOTP nao-ASCII sem 500', r.status_code == 401)

    # Equipe nao duplica por caixa; auditoria antiga e encontrada
    r, _, _ = signed(c, 'POST', '/admin-api/team',
                     body={'username': 'MARIA', 'role': 'admin',
                           'password': 'senha-forte-123', 'daily_gift_limit': 1})
    check('equipe nao duplica por caixa', r.status_code == 400)
    for i in range(205):
        conn.execute("INSERT INTO admin_audit_log (operator_name,action,target_user) "
                     "VALUES ('Gabriel','ruido',?)", (f'outro{i}',))
    conn.execute("INSERT INTO admin_audit_log (operator_name,action,target_user) "
                 "VALUES ('Gabriel','antigo','alvo_antigo')")
    conn.commit()
    r, _, _ = signed(c, 'GET', '/admin-api/audit?target=alvo_antigo')
    check('auditoria encontra registro antigo',
          r.status_code == 200 and any(x['action'] == 'antigo' for x in r.get_json()['logs']))

    # Trocar credencial sobe a versao (sessao aberta do funcionario cai)
    r, _, _ = signed(c, 'GET', '/admin-api/auth/status', operator='maria', role='support')
    v1 = r.get_json()['cred_version']
    signed(c, 'POST', '/admin-api/team',
           body={'username': 'maria', 'role': 'support',
                 'password': 'nova-senha-12345', 'daily_gift_limit': 300})
    r, _, _ = signed(c, 'GET', '/admin-api/auth/status', operator='maria', role='support')
    check('cred_version sobe ao salvar membro', r.get_json()['cred_version'] == v1 + 1)
    # Co-dono nao bane permanente
    r, _, _ = signed(c, 'POST', '/admin-api/players/alvo/ban', operator='codono',
                     role='owner',
                     body={'reason': 't', 'confirm_username': 'alvo', 'duration_hours': 0})
    check('co-dono nao bane permanente', r.status_code == 403)
    # Item ja possuido nao consome o presente
    r = c.post('/register', json={'username': 'dono_item',
                                  'password': 'Zebra#Azul9182',
                                  'terms_accepted': True})
    assert r.status_code == 200, r.get_json()
    conn.execute("UPDATE users SET inventory='[\"frame_oak\"]' WHERE username='dono_item'")
    conn.execute("INSERT INTO player_gifts (recipient,gift_type,item_id,amount,message,"
                 "sent_by,status,expires_at) VALUES ('dono_item','item','frame_oak',1,'oi',"
                 "'Gabriel','pending','2099-01-01 00:00:00')")
    conn.commit()
    owned_id = conn.execute("SELECT MAX(id) AS i FROM player_gifts").fetchone()['i']
    import re as _re
    html = c.get('/').get_data(as_text=True)
    token = _re.search(r'name="csrf-token" content="([^"]+)"', html)
    headers = {'X-CSRF-Token': token.group(1)} if token else {}
    r = c.post(f'/player-gifts/{owned_id}/claim', headers=headers)
    status = conn.execute("SELECT status FROM player_gifts WHERE id=?",
                          (owned_id,)).fetchone()[0]
    check('item ja possuido nao consome presente',
          r.status_code == 409 and status == 'pending')

    # Limite por operador: maria estoura o login, outro operador nao
    # senha vazia: recusa rapida, o balde por operador e o que conta
    wrong = {'username': 'maria', 'password': '', 'totp': '000000'}
    c2 = app.test_client()  # sem cookie de jogador (CSRF global nao interfere)
    codes = [signed(c2, 'POST', '/admin-api/auth/verify', operator='maria',
                    role='readonly', body=wrong)[0].status_code for _ in range(35)]
    check('limite de login por operador', 429 in codes)
    r, _, _ = signed(c2, 'POST', '/admin-api/auth/verify', operator='leitor',
                     role='readonly',
                     body={'username': 'leitor', 'password': '', 'totp': '000000'})
    check('outro operador nao divide o balde', r.status_code == 401)

    print('test_beta340_admin_security: OK')


if __name__ == '__main__':
    run()
