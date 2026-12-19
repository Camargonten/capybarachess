"""Beta 343/342: integracao da terceira rodada (achados provados).

Prova, com dados/segredos ficticios: claim de item fora do catalogo,
ban_reason fora da lista p/ readonly, ban fechando desafio waiting e
fila, re-ban sem encurtar nem duplicar linha ativa, segredo em
motivo/mensagem recusado, idempotencia com payload diferente = 409,
segredo fraco recusado, desativado derruba sessao (session_expired),
teto diario por cargo, claim expirado = 410, reenvio de pendente
vencido, desbanir livre sem auditoria nova e painel (senha do dono
minima, TOTP de tutorial, JSON estrito, paginacao no proxy).
Sem painel no checkout: pula a parte do painel com motivo claro.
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
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
SECRET = 'segredo-fake-beta343-0123456789abcdef'
_tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_PATH=f'{_tmp}/t.db', ADMIN_API_SECRET=SECRET,
                  ADMIN_OWNER_USER='Gabriel', APP_ENV='test')
os.environ.pop('DATABASE_URL', None)

CHECKS = 0


def check(name, ok):
    global CHECKS
    CHECKS += 1
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def signed(c, method, path, operator='Gabriel', role='owner', body=None,
           idem=None, cred=None, secret=SECRET):
    raw = json.dumps(body).encode() if body is not None else b''
    idem = (idem or str(uuid.uuid4())) if body is not None else ''
    ts, nonce = str(int(time.time())), uuid.uuid4().hex + 'abcd1234'
    bh = hashlib.sha256(raw).hexdigest()
    if cred is None:
        canon = '\n'.join(['v1', method, path, operator, role, '127.0.0.1',
                           idem, ts, nonce, bh])
    else:
        canon = '\n'.join(['v2', method, path, operator, role, str(cred),
                           '127.0.0.1', idem, ts, nonce, bh])
    sig = hmac.new(secret.encode(), canon.encode(), hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': '127.0.0.1', 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    return c.open(path, method=method, data=raw, headers=headers)


def totp(key):
    digest = hmac.new(base64.b32decode(key),
                      struct.pack('>Q', int(time.time() // 30)),
                      hashlib.sha1).digest()
    pos = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


def run_jogo():
    from xadrez import app
    from _csrf_client import install
    install(app)
    c = app.test_client()
    conn = sqlite3.connect(f'{_tmp}/t.db')
    conn.row_factory = sqlite3.Row
    for nome in ('alvo', 'vitima'):
        conn.execute("INSERT INTO users (username,password,coins,inventory) "
                     "VALUES (?,'x',100,'[]')", (nome,))
    conn.commit()

    # Equipe: readonly + support com limite acima do teto recusado.
    r = signed(c, 'POST', '/admin-api/team', body={
        'username': 'leitor', 'role': 'readonly',
        'password': 'senha-forte-123', 'daily_gift_limit': 0})
    check('equipe readonly criada', r.status_code == 200)
    leitor_totp = r.get_json()['totp_secret']
    r = signed(c, 'POST', '/admin-api/team', body={
        'username': 'ajudante1', 'role': 'support',
        'password': 'senha-forte-123', 'daily_gift_limit': 100000})
    check('limite diario acima do teto do cargo recusado',
          r.status_code == 400)
    r = signed(c, 'POST', '/admin-api/team', body={
        'username': 'ajudante1', 'role': 'support',
        'password': 'ajudante1', 'daily_gift_limit': 100})
    check('senha igual ao usuario recusada', r.status_code == 400)
    r = signed(c, 'POST', '/admin-api/team', body={
        'username': 'ajudante1', 'role': 'support',
        'password': 'senha-forte-123', 'daily_gift_limit': 2000})
    check('support no teto do cargo criado', r.status_code == 200)

    # Ban com segredo no motivo: recusado sem gravar.
    r = signed(c, 'POST', '/admin-api/players/alvo/ban', body={
        'duration_hours': 24, 'confirm_username': 'alvo',
        'reason': 'cole aqui token: abcdefgh12345678'})
    check('motivo com segredo recusado', r.status_code == 400)
    check('alvo nao banido pelo motivo com segredo',
          conn.execute("SELECT is_banned FROM users WHERE username='alvo'")
          .fetchone()[0] == 0)

    # Desafio waiting + fila do alvo, depois ban longo e re-ban curto.
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, "
        "status, game_type) VALUES ('desafio1', NULL, NULL, 'alvo', "
        "'waiting', 'pvp')")
    conn.execute(
        "INSERT INTO ranked_queue (username, rating, time_control, status) "
        "VALUES ('alvo', 1000, '5,0', 'waiting')")
    conn.commit()
    ban_key = str(uuid.uuid4())
    r = signed(c, 'POST', '/admin-api/players/alvo/ban', idem=ban_key, body={
        'duration_hours': 720, 'confirm_username': 'alvo',
        'reason': 'motivo ficticio longo'})
    check('ban 720h ok', r.status_code == 200)
    prazo_longo = r.get_json()['expires_at']
    check('desafio waiting do banido abortado',
          conn.execute("SELECT status FROM games WHERE id='desafio1'")
          .fetchone()[0] == 'aborted')
    check('fila ranqueada do banido limpa',
          conn.execute("SELECT COUNT(*) FROM ranked_queue "
                       "WHERE username='alvo'").fetchone()[0] == 0)
    r = signed(c, 'POST', '/admin-api/players/alvo/ban', idem=ban_key, body={
        'duration_hours': 24, 'confirm_username': 'alvo',
        'reason': 'outro motivo'})
    check('mesma chave, payload diferente = 409', r.status_code == 409)
    r = signed(c, 'POST', '/admin-api/players/alvo/ban', body={
        'duration_hours': 24, 'confirm_username': 'alvo',
        'reason': 're-ban curto'})
    check('re-ban nao encurta o prazo vigente',
          r.status_code == 200
          and r.get_json()['expires_at'] == prazo_longo)
    check('uma linha ativa de ban',
          conn.execute("SELECT COUNT(*) FROM player_bans "
                       "WHERE username='alvo' AND is_active=1")
          .fetchone()[0] == 1)
    antes = conn.execute(
        "SELECT before_val FROM admin_audit_log WHERE action='ban_player' "
        "ORDER BY id DESC LIMIT 1").fetchone()[0]
    check('auditoria do re-ban guarda o antes completo',
          'prazo=' in antes and 'motivo=' in antes)

    # Readonly nao ve ban_reason na lista.
    r = signed(c, 'POST', '/admin-api/auth/verify', operator='leitor',
               role='readonly', body={'username': 'LEITOR',
                                      'password': 'senha-forte-123',
                                      'totp': totp(leitor_totp)})
    check('login equipe caixa-insensivel', r.status_code == 200)
    r = signed(c, 'GET', '/admin-api/players', operator='leitor',
               role='readonly', cred=1)
    linhas = {p['username']: p for p in r.get_json()['players']}
    check('readonly sem ban_reason na lista',
          r.status_code == 200 and linhas['alvo']['ban_reason'] == ''
          and linhas['alvo']['is_banned'] is True)

    # Desativado derruba sessao na hora (session_expired).
    r = signed(c, 'POST', '/admin-api/team/leitor/status',
               body={'is_active': False})
    check('desativar leitor ok', r.status_code == 200)
    r = signed(c, 'GET', '/admin-api/players', operator='leitor',
               role='readonly', cred=1)
    check('desativado recebe session_expired',
          r.status_code == 403
          and r.get_json().get('code') == 'session_expired')

    # Segredo fraco repetido recusado (401 generico).
    os.environ['ADMIN_API_SECRET'] = 'a' * 40
    r = signed(c, 'GET', '/admin-api/overview', secret='a' * 40)
    check('segredo fraco repetido recusado 401', r.status_code == 401)
    os.environ['ADMIN_API_SECRET'] = SECRET

    # Presente: mensagem com segredo, claim fora do catalogo, expirado.
    r = signed(c, 'POST', '/admin-api/players/vitima/gifts', body={
        'gift_type': 'camarcoins', 'amount': 10, 'item_id': '',
        'message': 'senha: ficticia12345', 'confirm_username': 'vitima',
        'valid_days': 30})
    check('mensagem com segredo recusada', r.status_code == 400)
    cur = conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, item_id, amount, "
        "message, sent_by, status, expires_at) VALUES ('jogador1','item',"
        "'item_inventado_xyz',1,'oi','Gabriel','pending',"
        "'2999-01-01 00:00:00')")
    gid_inventado = cur.lastrowid
    cur = conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, item_id, amount, "
        "message, sent_by, status, expires_at) VALUES ('jogador1',"
        "'camarcoins','',10,'oi','Gabriel','expired',"
        "'2020-01-01 00:00:00')")
    gid_expirado = cur.lastrowid
    cur = conn.execute(
        "INSERT INTO player_gifts (recipient, gift_type, item_id, amount, "
        "message, sent_by, status, expires_at) VALUES ('jogador1',"
        "'camarcoins','',10,'oi','Gabriel','pending',"
        "'2020-01-01 00:00:00')")
    gid_pendente_vencido = cur.lastrowid
    conn.commit()
    jogador = app.test_client()
    r = jogador.post('/register', json={'username': 'jogador1',
                                        'password': 'senha-forte-123',
                                        'terms_accepted': True})
    assert r.status_code == 200, r.get_json()
    r = jogador.post(f'/player-gifts/{gid_inventado}/claim', json={})
    check('claim de item fora do catalogo = 409', r.status_code == 409)
    check('inventario intacto apos claim inventado',
          conn.execute("SELECT inventory FROM users "
                       "WHERE username='jogador1'").fetchone()[0] == '[]')
    r = jogador.post(f'/player-gifts/{gid_expirado}/claim', json={})
    check('claim expirado varrido = 410', r.status_code == 410)
    r = signed(c, 'POST', f'/admin-api/gifts/{gid_pendente_vencido}/resend',
               body={})
    check('reenvio de pendente vencido nao varrido ok',
          r.status_code == 200)

    # Desbanir livre: 200 sem auditoria nova.
    n_audit = conn.execute(
        "SELECT COUNT(*) FROM admin_audit_log "
        "WHERE action='unban_player'").fetchone()[0]
    r = signed(c, 'POST', '/admin-api/players/vitima/unban',
               body={'confirm_username': 'vitima'})
    check('desbanir livre 200 sem auditoria nova',
          r.status_code == 200 and conn.execute(
              "SELECT COUNT(*) FROM admin_audit_log "
              "WHERE action='unban_player'").fetchone()[0] == n_audit)
    conn.close()


def run_painel():
    env = os.environ.get('CAPYBARA_ADMIN_DIR')
    candidatos = [Path(env)] if env else [
        ROOT.parents[1] / 'painel' / 'capybara-admin',
        ROOT.parent / 'capybara-admin']
    painel_dir = next((d for d in candidatos
                       if (d / 'app.py').is_file()), None)
    if painel_dir is None:
        print('SKIP painel: capybara-admin ausente neste checkout '
              '(defina CAPYBARA_ADMIN_DIR)')
        return
    import importlib.util
    os.environ.update(
        GAME_API_URL='http://127.0.0.1:5000',
        ADMIN_OWNER_PASSWORD='senha-fake-dono-123456',
        ADMIN_TOTP_SECRET='MNQXA6LCMFZGCLLGNFRXI2LDNFXS2MTGMEWXIZLTORSS2MBR',
        ADMIN_SECRET_KEY='chave-fake-painel-0123456789abcdef',
        ADMIN_COOKIE_SECURE='false')
    spec = importlib.util.spec_from_file_location(
        'painel_beta343', painel_dir / 'app.py')
    panel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(panel)
    check('painel: segredo fraco detectado',
          panel._weak_secret('a' * 40)
          and panel._weak_secret('0123456789' * 4)
          and not panel._weak_secret(SECRET))
    check('painel: TOTP de tutorial e placeholder',
          panel._real_secret('JBSWY3DPEHPK3PXP') == '')
    check('painel: segredo em texto detectado',
          panel._contains_secret('token: abcdefgh12345678')
          and not panel._contains_secret('token de login quebrou'))
    # JSON estrito + paginacao no proxy de presentes/auditoria.
    calls = []

    def fake_call(method, path, body=None, idem_key='', **kw):
        calls.append(path)
        if path.startswith('/admin-api/gifts'):
            return ({'ok': True, 'gifts': [], 'page': 2, 'per_page': 150,
                     'has_next': True}, 200)
        return ({'ok': True, 'logs': [], 'page': 3, 'per_page': 200,
                 'has_next': False}, 200)

    panel._call_game_api = fake_call
    c = panel.app.test_client()
    now = time.time()
    with c.session_transaction() as s:
        s.update(operator='Gabriel', role='owner', login_at=now,
                 last_seen=now, is_owner_account=True,
                 cred_fp=panel._owner_cred_fp(),
                 sid='sid-beta343-teste', role_checked_at=now,
                 cred_version=None, daily_limit=None,
                 csrf_token='csrf-fake')
    r = c.get('/api/gifts?page=2&per_page=150')
    check('painel: presentes repassa page/per_page e has_next',
          r.status_code == 200 and r.get_json()['has_next'] is True
          and 'page=2' in calls[-1])
    r = c.get('/api/audit?target=alvo&operator=maria&page=3')
    check('painel: auditoria repassa filtro/pagina e has_next',
          r.status_code == 200 and 'operator=maria' in calls[-1]
          and 'page=3' in calls[-1])
    r = c.post('/api/players/alvo/ban',
               data='{"duration_hours":24,"duration_hours":0,'
                    '"reason":"x","confirm_username":"alvo"}',
               content_type='application/json',
               headers={'X-CSRF-Token': 'csrf-fake',
                        'X-Idempotency-Key': 'idem-fake-1'})
    check('painel: JSON com chave duplicada = 400', r.status_code == 400)
    r = c.post('/api/team', json={
        'username': 'x' * 51, 'role': 'admin',
        'password': 'senha-forte-123', 'daily_gift_limit': 1},
        headers={'X-CSRF-Token': 'csrf-fake',
                 'X-Idempotency-Key': 'idem-fake-2'})
    check('painel: username acima do limite recusa sem truncar',
          r.status_code == 400)


if __name__ == '__main__':
    run_jogo()
    run_painel()
    print(f'test_beta343_integracao: OK ({CHECKS} checks)')
