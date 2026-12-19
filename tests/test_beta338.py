"""Beta 338: jogo + capybara-admin de verdade, por HTTP, em banco temporario.

CAPYBARA_ADMIN_DIR aponta para o painel (padrao: pasta ao lado do jogo).
Expectativas atualizadas na Beta 340/341: CSRF tambem no login do painel,
duracao de banimento valida (24h), confirmacao do nick no desbanimento,
cookie Secure desligado so no teste local em http e ADMIN_OWNER_USER
configurado nos dois lados.
"""
import base64, hashlib, hmac, os, re, struct, subprocess, sys, tempfile, time
from pathlib import Path
import requests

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

ADMIN = _painel_dir()
G, A = 'http://127.0.0.1:5471', 'http://127.0.0.1:5472'
SECRET, TOTP, PW = ('segredo-ficticio-beta338-0123456789abcdef',
                    'MNQXA6LCMFZGCLLGNFRXI2LDNFXS2MTGMEWXIZLTORSS2MBR', 'Zebra#Azul9182')


def totp(key):
    d = hmac.new(base64.b32decode(key), struct.pack('>Q', int(time.time() // 30)), hashlib.sha1).digest()
    return f"{(struct.unpack('>I', d[d[-1] & 15:(d[-1] & 15) + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


def csrf(s, base):
    # Mescla 344 (ciclo 15): meta do jogo vai vazia (HTML cacheado);
    # token fresco vem no header X-CSRF-Token. Painel segue na meta.
    r = s.get(base + '/')
    token = r.headers.get('X-CSRF-Token')
    if token:
        return token
    return re.search(r'name="csrf-token" content="([^"]+)"', r.text).group(1)


def panel(user, password, code):
    s = requests.Session()
    token = re.search(r'name="csrf_token" value="([^"]+)"', s.get(A + '/login').text).group(1)
    r = s.post(A + '/login', data={'operator': user, 'password': password,
                                   'totp': code, 'csrf_token': token},
               allow_redirects=False)
    if r.status_code == 302:
        s.headers['X-CSRF-Token'] = csrf(s, A)
    return s, r


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def run():
    if ADMIN is None:
        print('SKIP test_beta338: capybara-admin ausente neste checkout '
              '(defina CAPYBARA_ADMIN_DIR); jogo+painel nao conferidos')
        return
    tmp = tempfile.mkdtemp()
    env = dict(os.environ, DATABASE_PATH=f'{tmp}/t.db', ADMIN_API_SECRET=SECRET, GAME_API_URL=G,
               ADMIN_OWNER_PASSWORD='dono-senha-123', ADMIN_TOTP_SECRET=TOTP, ADMIN_OWNER_USER='Gabriel', ADMIN_COOKIE_SECURE='false', APP_ENV='test')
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
        check('desativada perde acesso na hora', m.get(A + '/api/players').status_code in (401, 403))

        ban = {'reason': 'teste', 'confirm_username': 'ana_teste', 'duration_hours': 24}
        check('ban', owner.post(A + '/api/players/ana_teste/ban', json=ban).status_code == 200)
        login = {'username': 'ana_teste', 'password': PW}
        check('banido nao entra', requests.post(G + '/login', json=login).status_code == 403)
        check('desban', owner.post(A + '/api/players/ana_teste/unban', json={'confirm_username': 'ana_teste'}).status_code == 200)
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
