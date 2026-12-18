"""Beta 338: jogo + capybara-admin de verdade, por HTTP, em banco temporario.

CAPYBARA_ADMIN_DIR aponta para o painel (padrao: pasta ao lado do jogo).
"""
import base64, hashlib, hmac, os, re, struct, subprocess, sys, tempfile, time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
ADMIN = Path(os.environ.get('CAPYBARA_ADMIN_DIR') or ROOT.parent / 'capybara-admin')
G, A = 'http://127.0.0.1:5471', 'http://127.0.0.1:5472'
SECRET, TOTP, PW = 's' * 40, 'JBSWY3DPEHPK3PXP', 'Zebra#Azul9182'


def totp(key):
    d = hmac.new(base64.b32decode(key), struct.pack('>Q', int(time.time() // 30)), hashlib.sha1).digest()
    return f"{(struct.unpack('>I', d[d[-1] & 15:(d[-1] & 15) + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


def csrf(s, base):
    return re.search(r'name="csrf-token" content="([^"]+)"', s.get(base + '/').text).group(1)


def panel(user, password, code):
    s = requests.Session()
    r = s.post(A + '/login', data={'operator': user, 'password': password, 'totp': code}, allow_redirects=False)
    if r.status_code == 302:
        s.headers['X-CSRF-Token'] = csrf(s, A)
    return s, r


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def run():
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, DATABASE_PATH=f'{tmp}/t.db', ADMIN_API_SECRET=SECRET, GAME_API_URL=G,
               ADMIN_OWNER_PASSWORD='dono-senha-123', ADMIN_TOTP_SECRET=TOTP)
    env.pop('DATABASE_URL', None)
    procs = [subprocess.Popen([sys.executable, 'app.py'], cwd=d, env=dict(env, PORT=u[-4:]),
                              stdout=open(f'{tmp}/{u[-4:]}.log', 'w'), stderr=subprocess.STDOUT)
             for d, u in ((ROOT, G), (ADMIN, A))]
    try:
        for url in (G + '/health', A + '/health'):
            for _ in range(60):
                try:
                    requests.get(url, timeout=1)
                    break
                except requests.RequestException:
                    time.sleep(0.5)
        p = requests.Session()
        body = {'username': 'ana_teste', 'password': PW, 'terms_accepted': True}
        check('cadastro', p.post(G + '/register', json=body).status_code == 200)
        owner, r = panel('Gabriel', 'dono-senha-123', totp(TOTP))
        check('login do dono', r.status_code == 302)
        gift = lambda s, n: s.post(A + '/api/players/ana_teste/gifts', json={
            'gift_type': 'camarcoins', 'amount': n, 'confirm_username': 'ana_teste'})
        check('presente', gift(owner, 100).status_code == 201)
        r = p.get(G + '/notifications?username=ana_teste')
        check('notificacoes mostram presente', r.status_code == 200 and r.json()['admin_gifts'])
        url = G + f"/player-gifts/{r.json()['admin_gifts'][0]['id']}/claim"
        h = {'X-CSRF-Token': csrf(p, G)}
        check('resgate', p.post(url, headers=h).status_code == 200)
        check('resgate duplo recusado', p.post(url, headers=h).status_code == 409)

        r = owner.post(A + '/api/team', json={'username': 'maria', 'password': 'senha-forte-123',
                                              'role': 'support', 'daily_gift_limit': 300})
        key = r.json().get('totp_secret', '')
        check('equipe criada com 2FA', r.status_code == 200 and key)
        check('sem codigo nao entra', panel('maria', 'senha-forte-123', '')[1].status_code == 200)
        m, r = panel('maria', 'senha-forte-123', totp(key))
        check('funcionario entra com 2FA', r.status_code == 302)
        check('dentro do limite', gift(m, 200).status_code == 201)
        check('acima do limite diario', gift(m, 200).status_code == 403)
        owner.post(A + '/api/team/maria/status', json={'is_active': False})
        check('desativada perde acesso na hora', m.get(A + '/api/players').status_code == 403)

        ban = {'reason': 'teste', 'confirm_username': 'ana_teste', 'duration_hours': 1}
        check('ban', owner.post(A + '/api/players/ana_teste/ban', json=ban).status_code == 200)
        login = {'username': 'ana_teste', 'password': PW}
        check('banido nao entra', requests.post(G + '/login', json=login).status_code == 403)
        check('desban', owner.post(A + '/api/players/ana_teste/unban', json={}).status_code == 200)
        check('volta a entrar', requests.post(G + '/login', json=login).status_code == 200)

        for _ in range(5):
            panel('Gabriel', 'errada', '000000')
        check('bloqueio apos 5 erros', panel('Gabriel', 'dono-senha-123', totp(TOTP))[1].status_code == 200)
        print('test_beta338: OK')
    finally:
        for proc in procs:
            proc.terminate()


if __name__ == '__main__':
    run()
