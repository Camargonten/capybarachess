"""Rodada 354/355 (C): moderacao/Marco Civil + loja virtual.

Banco descartavel novo:
    DATABASE_PATH=/tmp/beta355.db python3 tests/test_beta355_moderation_shop.py
"""
import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('ADMIN_API_SECRET',
                      'segredo-teste-' + 'x9K2' * 12)
os.environ.setdefault('ADMIN_OWNER_USER', 'dono355')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
SENHA = 'Teste#1234'
_ip = [0]


def client():
    _ip[0] += 1
    c = app.test_client()
    c.environ_base['REMOTE_ADDR'] = f'10.8.0.{_ip[0]}'
    return c


def birthdate_years_ago(years):
    today = date.today()
    try:
        born = today.replace(year=today.year - years)
    except ValueError:
        born = today.replace(year=today.year - years, day=28)
    return born.isoformat()


def register(name, years=30, coins=None, penta=None):
    c = client()
    resp = c.post('/register', json={
        'username': name, 'password': SENHA,
        'birthdate': birthdate_years_ago(years),
        'terms_accepted': True, 'terms_version': TERMS_VERSION,
        'privacy_accepted': True, 'privacy_version': PRIVACY_VERSION})
    assert resp.status_code in (200, 201), (name, resp.status_code,
                                           resp.get_json())
    if coins is not None or penta is not None:
        with get_db() as conn:
            conn.execute(
                'UPDATE users SET coins = ?, pentacoins = ? '
                'WHERE username = ?',
                (coins or 0, penta or 0, name))
            conn.commit()
    return c


def db(sql, params=()):
    with get_db() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def db_exec(sql, params=()):
    with get_db() as conn:
        conn.execute(sql, params)
        conn.commit()


def admin_call(method, path, operator='dono355', role='owner',
               body=None, idem=None):
    raw = json.dumps(body).encode() if body is not None else b''
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    idem = idem or uuid.uuid4().hex
    body_hash = hashlib.sha256(raw).hexdigest()
    if role == 'owner':
        canonical = '\n'.join(['v1', method, path, operator, role, '',
                               idem, ts, nonce, body_hash])
        headers = {}
    else:
        canonical = '\n'.join(['v2', method, path, operator, role, '1',
                               '', idem, ts, nonce, body_hash])
        headers = {'X-Admin-Cred-Version': '1'}
    sig = hmac.new(os.environ['ADMIN_API_SECRET'].encode(),
                   canonical.encode(), hashlib.sha256).hexdigest()
    headers.update({
        'X-Admin-Operator': operator, 'X-Admin-Role': role,
        'X-Admin-Timestamp': ts, 'X-Admin-Nonce': nonce,
        'X-Admin-Signature': sig, 'X-Idempotency-Key': idem,
        'Content-Type': 'application/json'})
    c = client()
    return c.open(path, method=method, data=raw, headers=headers)


# --- paginas publicas / creditos ---
pub = client()
r = pub.get('/denunciar')
check(r.status_code == 200 and '24 horas' in r.get_data(as_text=True),
      '/denunciar publica com prazos')
r = pub.get('/creditos')
texto = r.get_data(as_text=True)
check(r.status_code == 200 and 'cburnett' in texto
      and 'personagens fictícios' in texto
      and 'títulos internos do jogo' in texto,
      '/creditos publica com NOTICE/cburnett/bots ficticios/selos internos')
r = pub.get('/termos')
texto = r.get_data(as_text=True)
check('grooming' in texto and 'Camarcoins' in texto
      and 'Todos os direitos reservados' not in texto,
      'termos conduta/moedas sem rodape contraditorio')

# --- usuarios base ---
alice = register('alice355', coins=5000, penta=20)
bob = register('bob355', coins=5000, penta=20)
carol = register('carol355', coins=5000)
r = alice.post('/account/child/create', json={
    'username': 'crianca355', 'password': SENHA,
    'birthdate': birthdate_years_ago(8), 'guardian_consent': True,
    'pin': '1234', 'terms_accepted': True,
    'terms_version': TERMS_VERSION, 'privacy_accepted': True,
    'privacy_version': PRIVACY_VERSION})
assert r.status_code == 201, (r.status_code, r.get_json())
crianca = client()
r = crianca.post('/login', json={'username': 'crianca355',
                                 'password': SENHA})
assert r.status_code == 200, (r.status_code, r.get_json())

# amizade alice<->bob p/ DM/presente
r = alice.post('/friends/request', json={'recipient': 'bob355'})
check(r.status_code == 200, 'pedido amizade')
r = bob.post('/friends/respond',
             json={'sender': 'alice355', 'accept': True})
check(r.status_code == 200, 'aceite amizade')

# --- DM + denuncia autorizada/idempotente/404 ---
r = bob.post('/messages', json={'sender': 'bob355', 'recipient': 'alice355',
                                'content': 'mensagem ofensiva teste'})
check(r.status_code == 200, f'DM enviada ({r.status_code} {r.get_json()})')
msg_id = db('SELECT id FROM messages ORDER BY id DESC LIMIT 1')[0]['id']
r = alice.post('/moderation/reports', json={
    'target_type': 'dm', 'target_id': msg_id,
    'category': 'child_safety', 'detail': 'teste'})
data = r.get_json() or {}
check(r.status_code == 201 and data.get('protocol', '').startswith('MOD-')
      and data.get('priority') == 'p0',
      f'denuncia DM p0 com protocolo ({r.status_code} {data})')
protocolo = data.get('protocol')
r = alice.post('/moderation/reports', json={
    'target_type': 'dm', 'target_id': msg_id,
    'category': 'child_safety'})
check((r.get_json() or {}).get('already_reported') is True
      and (r.get_json() or {}).get('protocol') == protocolo,
      'denuncia repetida idempotente')
r = carol.post('/moderation/reports', json={
    'target_type': 'dm', 'target_id': msg_id, 'category': 'other'})
check(r.status_code == 404, 'terceiro sem acesso = 404')
r = bob.post('/moderation/reports', json={
    'target_type': 'dm', 'target_id': msg_id, 'category': 'other'})
check(r.status_code == 404, 'autor nao denuncia a si = 404')
r = alice.get('/moderation/reports/mine')
mine = (r.get_json() or {}).get('reports') or []
check(mine and 'snapshot' not in mine[0],
      'minhas denuncias sem snapshot')
# alias antigo
r = bob.post('/messages', json={'sender': 'bob355', 'recipient': 'alice355',
                                'content': 'outra mensagem'})
msg2 = db('SELECT id FROM messages ORDER BY id DESC LIMIT 1')[0]['id']
r = alice.post(f'/messages/{msg2}/report', json={'reason': 'spam'})
check(r.status_code == 200 and (r.get_json() or {}).get('protocol'),
      'alias antigo grava moderation_reports')

# perfil: campo limpo na decisao (abaixo, via admin)
db_exec("UPDATE users SET bio = 'bio ofensiva' WHERE username = 'bob355'")
r = alice.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'bob355', 'field': 'bio',
    'category': 'harassment'})
perfil_id = (r.get_json() or {}).get('id')
check(r.status_code == 201 and perfil_id, f'denuncia de perfil ({r.status_code} {r.get_json()})')

# --- crianca/kids_lock barrados (guarda B) ---
r = crianca.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'bob355', 'field': 'bio',
    'category': 'other'})
check(r.status_code in (200, 201),
      'crianca PODE denunciar (juiz 2 item 5)')
r = crianca.post('/shop/quote', json={'item': 'banner_pawn'})
check(r.status_code == 403
      and (r.get_json() or {}).get('error_code') == 'kids_restricted',
      'crianca barrada na loja (quote)')
r = crianca.post('/purchase', json={'item': 'banner_pawn'})
check(r.status_code == 403, 'crianca barrada na compra')
r = crianca.post('/gifts/quote', json={
    'recipient': 'alice355', 'item_id': 'banner_pawn'})
check(r.status_code == 403, 'crianca barrada em presente')

# --- loja: quote obrigatorio, idempotencia, ledger, desfazer ---
r = alice.post('/purchase', json={'item': 'banner_pawn'})
check(r.status_code == 409
      and (r.get_json() or {}).get('code') == 'confirmation_required',
      'compra sem quote = 409 confirmation_required')
r = alice.post('/shop/quote', json={'item': 'banner_pawn'})
quote = (r.get_json() or {}).get('quote') or {}
check(r.status_code == 200 and quote.get('nature') == 'permanent'
      and quote.get('balance_before') == 5000
      and quote.get('balance_after') == 5000 - quote.get('total', 0),
      f'quote permanente saldo antes/depois ({quote})')
payload = {'item': 'banner_pawn', 'currency': 'camarcoins',
           'quote_token': quote.get('quote_token'),
           'idempotency_key': 'compra-teste-1'}
r = alice.post('/purchase', json=payload)
compra = r.get_json() or {}
check(r.status_code == 200 and compra.get('purchase_id'),
      f'compra com quote ({r.status_code} {compra})')
saldo1 = db("SELECT coins FROM users WHERE username='alice355'")[0]['coins']
r = alice.post('/purchase', json=payload)
check((r.get_json() or {}).get('already_processed') is True
      and db("SELECT coins FROM users WHERE username='alice355'"
             )[0]['coins'] == saldo1,
      'duplo clique nao debita 2x')
r = alice.post('/shop/quote', json={'item': 'util_name_voucher'})
q2 = (r.get_json() or {}).get('quote') or {}
check(q2.get('nature') == 'charge' and q2.get('cap') == 3,
      'quote consumivel com teto')
r = alice.get('/wallet/ledger')
ledger = r.get_json() or {}
kinds = [e['kind'] for e in ledger.get('entries') or []]
check('purchase' in kinds and 'opening' in kinds,
      f'extrato com purchase+opening ({kinds})')
check(any(p.get('can_undo') for p in ledger.get('purchases') or []),
      'extrato marca compra desfazivel')
r = alice.post(f"/shop/purchases/{compra['purchase_id']}/undo",
               json={})
check(r.status_code == 200
      and db("SELECT coins FROM users WHERE username='alice355'"
             )[0]['coins'] == 5000,
      'desfazer devolve moedas')
r = alice.post(f"/shop/purchases/{compra['purchase_id']}/undo",
               json={})
check(r.status_code == 409, 'desfazer 1x so')

# pacotes R$ escondidos + checkout 503
r = alice.get('/shop/catalog')
packs = (r.get_json() or {}).get('packs') or {}
check(packs.get('items') == [] and not packs.get('enabled'),
      'payload pacotes items [] desligado')
r = alice.post('/shop/packs/camar_500/checkout', json={})
check(r.status_code == 503, 'checkout segue 503')

# --- presente com quote total+taxa + idempotencia ---
r = alice.post('/gifts', json={'recipient': 'bob355',
                               'item_id': 'banner_knight'})
check(r.status_code == 409, 'presente sem quote = 409')
r = alice.post('/gifts/quote', json={'recipient': 'bob355',
                                     'item_id': 'banner_knight',
                                     'currency': 'camarcoins'})
gq = (r.get_json() or {}).get('quote') or {}
check(r.status_code == 200 and gq.get('fee') == 50
      and gq.get('total') == gq.get('price', 0) + 50,
      f'quote presente total+taxa ({gq})')
gift_payload = {'recipient': 'bob355', 'item_id': 'banner_knight',
                'currency': 'camarcoins', 'message': 'parabens',
                'quote_token': gq.get('quote_token'),
                'idempotency_key': 'presente-teste-1'}
r = alice.post('/gifts', json=gift_payload)
check(r.status_code == 200, f'presente enviado ({r.status_code})')
saldo_gift = db("SELECT coins FROM users WHERE username='alice355'"
                )[0]['coins']
r = alice.post('/gifts', json=gift_payload)
check(db("SELECT coins FROM users WHERE username='alice355'"
         )[0]['coins'] == saldo_gift,
      'presente repetido nao debita 2x')
gift_id = db('SELECT id FROM gift_requests ORDER BY id DESC LIMIT 1'
             )[0]['id']
r = bob.post('/moderation/reports', json={
    'target_type': 'gift', 'target_id': gift_id, 'category': 'spam'})
check(r.status_code == 201, f'denuncia recado de presente ({r.status_code} {r.get_json()})')

# --- admin-api: papeis, fila, decisao, recurso ---
db_exec("INSERT OR IGNORE INTO admin_users "
        "(username, password_hash, role, cred_version) "
        "VALUES ('sup355', 'x', 'support', 1)")
db_exec("INSERT OR IGNORE INTO admin_users "
        "(username, password_hash, role, cred_version) "
        "VALUES ('adm355', 'x', 'admin', 1)")
r = admin_call('GET', '/admin-api/moderation/reports?status=open',
               operator='sup355', role='support')
reports = (r.get_json() or {}).get('reports') or []
check(r.status_code == 200 and reports
      and reports[0]['priority'] == 'p0',
      'fila ordenada p0 primeiro (support lista)')
p0_id = reports[0]['id']
r = admin_call('GET', f'/admin-api/moderation/reports/{p0_id}',
               operator='sup355', role='support')
detalhe = (r.get_json() or {}).get('report') or {}
check(detalhe.get('snapshot_hidden') is True
      and not detalhe.get('snapshot'),
      'support nao ve snapshot child_safety')
r = admin_call('POST', f'/admin-api/moderation/reports/{p0_id}/decide',
               operator='sup355', role='support',
               body={'action': 'hide', 'reason': 'teste'})
check(r.status_code == 403, 'support nao decide p0')
r = admin_call('POST', f'/admin-api/moderation/reports/{p0_id}/decide',
               operator='adm355', role='admin',
               body={'action': 'hide', 'reason': 'teste'})
check(r.status_code == 403, 'admin nao decide child_safety')
r = admin_call('POST', f'/admin-api/moderation/reports/{p0_id}/decide',
               body={'action': 'hide', 'reason': 'conteudo removido'})
check(r.status_code == 200, 'owner oculta child_safety')
r = alice.get('/messages?user=alice355&friend=bob355')
msgs = (r.get_json() or {}).get('messages') or []
check(all(m.get('id') != msg_id for m in msgs),
      'mensagem oculta some da leitura DM')
r = admin_call('POST', f'/admin-api/moderation/reports/{p0_id}/decide',
               body={'action': 'restore', 'reason': 'revisao'})
check(r.status_code == 409,
      'decidir de novo apos decidido = 409 (juiz 2 item 6)')
r = alice.get('/messages?user=alice355&friend=bob355')
msgs = (r.get_json() or {}).get('messages') or []
check(all(m.get('id') != msg_id for m in msgs),
      'mensagem oculta continua oculta apos 409')

# limpar campo perfil + advertencia + restricao
r = admin_call('POST',
               f'/admin-api/moderation/reports/{perfil_id}/decide',
               operator='adm355', role='admin',
               body={'action': 'clear_field', 'reason': 'bio ofensiva'})
check(r.status_code == 200
      and db("SELECT bio FROM users WHERE username='bob355'"
             )[0]['bio'] == '',
      'clear_field limpa bio')
r = bob.post('/messages', json={'sender': 'bob355', 'recipient': 'alice355',
                                'content': 'de novo'})
msg3 = db('SELECT id FROM messages ORDER BY id DESC LIMIT 1')[0]['id']
r = alice.post('/moderation/reports', json={
    'target_type': 'dm', 'target_id': msg3, 'category': 'harassment'})
rep3 = (r.get_json() or {}).get('id')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep3}/decide',
               operator='adm355', role='admin',
               body={'action': 'restrict', 'restriction_kind': 'dm',
                     'duration_hours': 24, 'reason': 'assedio'})
check(r.status_code == 200, f'admin restringe DM rep={rep3} ({r.status_code} {r.get_json()})')
r = bob.post('/messages', json={'sender': 'bob355', 'recipient': 'alice355',
                                'content': 'bloqueado?'})
check(r.status_code == 403
      and (r.get_json() or {}).get('error_code') == 'moderation_restricted',
      'restricao DM bloqueia envio')
r = bob.get('/moderation/sanctions/mine')
sancoes = (r.get_json() or {}).get('sanctions') or []
check(sancoes and sancoes[0].get('can_appeal'),
      'sancao visivel com recurso')
sanction_id = sancoes[0]['id']
r = bob.post('/moderation/appeals', json={
    'sanction_id': sanction_id, 'reason': 'foi engano'})
check(r.status_code == 201, f'recurso criado ({r.status_code} {r.get_json()})')
r = bob.post('/moderation/appeals', json={
    'sanction_id': sanction_id, 'reason': 'de novo'})
check((r.get_json() or {}).get('already_appealed') is True,
      'recurso 1 por sancao')
r = admin_call('GET', '/admin-api/moderation/appeals?status=pending',
               operator='adm355', role='admin')
appeals = (r.get_json() or {}).get('appeals') or []
check(appeals, 'admin lista recursos')
r = admin_call('POST',
               f"/admin-api/moderation/appeals/{appeals[0]['id']}/decide",
               operator='adm355', role='admin',
               body={'decision': 'revoke', 'reason': 'engano confirmado'})
check(r.status_code == 200, 'recurso revoga sancao')
r = bob.post('/messages', json={'sender': 'bob355', 'recipient': 'alice355',
                                'content': 'voltei'})
check(r.status_code == 200, 'restricao revogada libera DM')

# selo menor + presente oficial p/ crianca bloqueado
r = admin_call('GET', '/admin-api/players/crianca355')
player = (r.get_json() or {}).get('player') or {}
check(player.get('is_child_account') is True
      and player.get('age_band')
      and 'password' not in player and 'google_sub' not in player,
      f'selo menor sem segredo ({sorted(player)})')
r = admin_call('POST', '/admin-api/players/crianca355/gifts',
               body={'gift_type': 'camarcoins', 'amount': 10,
                     'confirm_username': 'crianca355'})
check(r.status_code == 403, f'presente oficial crianca ({r.status_code} {r.get_json()})')

# ban temporario admin / permanente so owner + recurso banido
r = carol.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'bob355', 'field': 'bio',
    'category': 'other'})
db_exec("UPDATE users SET bio = 'x' WHERE username = 'bob355'")
r = carol.post('/moderation/reports', json={
    'target_type': 'profile', 'target_id': 'bob355', 'field': 'bio',
    'category': 'spam'})
rep_ban = (r.get_json() or {}).get('id')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep_ban}/decide',
               operator='adm355', role='admin',
               body={'action': 'ban', 'duration_hours': 0,
                     'reason': 'teste'})
check(r.status_code == 403, 'admin nao bane permanente')
r = admin_call('POST', f'/admin-api/moderation/reports/{rep_ban}/decide',
               operator='adm355', role='admin',
               body={'action': 'ban', 'duration_hours': 24,
                     'reason': 'reincidencia'})
check(r.status_code == 200
      and db("SELECT is_banned FROM users WHERE username='bob355'"
             )[0]['is_banned'] == 1,
      'admin bane temporario')
banido = client()
r = banido.post('/moderation/appeals', json={
    'username': 'bob355', 'password': SENHA,
    'reason': 'peco revisao'})
check(r.status_code == 201, f'banido recorre ({r.status_code} {r.get_json()})')
r = client().post('/moderation/appeals', json={
    'username': 'bob355', 'password': 'errada#123',
    'reason': 'x'})
check(r.status_code == 401, 'senha errada no recurso = generico')
r = admin_call('GET', '/admin-api/moderation/appeals?status=pending')
appeals = (r.get_json() or {}).get('appeals') or []
ban_appeal = [a for a in appeals if a['username'] == 'bob355'][0]
r = admin_call('POST',
               f"/admin-api/moderation/appeals/{ban_appeal['id']}/decide",
               body={'decision': 'revoke', 'reason': 'revisado'})
check(r.status_code == 200
      and db("SELECT is_banned FROM users WHERE username='bob355'"
             )[0]['is_banned'] == 0,
      'recurso revogado desbane')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('test_beta355_moderation_shop ok')
