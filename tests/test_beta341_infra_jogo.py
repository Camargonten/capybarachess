"""Ciclo 2 (auditoria Beta 340/341): infra/docs do jogo.

Trava as correcoes provadas antes/depois nesta rodada:
- JSON profundo demais em rota comum do jogo era 500 (RecursionError
  no parser global); agora a guarda de profundidade do xadrez.py
  devolve 400 antes do parser, sem barrar chaves dentro de strings.
- Rota inexistente de /admin-api (e /player-gifts) devolvia redirect
  HTML 302; agora devolve 404 JSON como as demais APIs, e pagina
  inexistente continua redirecionando para a home.
- render.yaml nao desfaz a separacao sessao/remember da Beta 144
  (sessao 30 dias, remember 180).
- CI audita o lock com hashes (o que vai para producao) com
  pip-audit pinado, nao as diretas sem pin.
- DEPLOY.md/DOCUMENTATION.md com os numeros reais do
  Dockerfile/Procfile (32 threads, max-requests 10000).
"""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


def run():
    tmp = tempfile.mkdtemp()
    os.environ.update(DATABASE_PATH=f'{tmp}/t.db', APP_ENV='test')
    os.environ.pop('DATABASE_URL', None)
    from xadrez import _json_body_too_deep, create_app
    app = create_app()
    c = app.test_client()

    # --- guarda global de profundidade do JSON ---
    fundo = b'{"a":' * 20000 + b'1' + b'}' * 20000
    r = c.post('/login', data=fundo, content_type='application/json')
    check('JSON 20000 niveis em /login -> 400 (era 500)',
          r.status_code == 400 and r.is_json)
    r = c.post('/login', data=b'[' * 20000 + b']' * 20000,
               content_type='application/json')
    check('lista 20000 niveis em /login -> 400 (era 500)',
          r.status_code == 400)
    no_teto = b'{"a":' * 32 + b'1' + b'}' * 32
    r = c.post('/login', data=no_teto, content_type='application/json')
    check('JSON exatamente no teto (32) passa da guarda',
          r.status_code == 401)  # chegou ao login: nick nao existe
    acima = b'{"a":' * 33 + b'1' + b'}' * 33
    r = c.post('/login', data=acima, content_type='application/json')
    check('JSON um nivel acima do teto (33) -> 400',
          r.status_code == 400)
    r = c.post('/login', data=b'{"username":"' + b'{' * 5000
               + b'","password":"x"}', content_type='application/json')
    check('chaves dentro de string nao contam profundidade',
          r.status_code == 401)
    r = c.post('/login', data=b'{"username":"\\"' + b'[' * 5000
               + b'","password":"x"}', content_type='application/json')
    check('aspa escapada nao fecha a string da varredura',
          r.status_code == 401)
    r = c.post('/login', json={'username': 'ninguem', 'password': 'x'})
    check('login normal segue 401', r.status_code == 401)
    check('health segue 200', c.get('/health').status_code == 200)
    r = c.post('/csp-report', data=b'[' * 7000 + b']' * 7000,
               content_type='application/csp-report')
    check('csp-report profundo e descartado com 204, sem 500',
          r.status_code == 204)
    check('_json_body_too_deep: corpo raso nao e profundo',
          not _json_body_too_deep(b'{"a":[1,{"b":2}]}'))
    check('_json_body_too_deep: fechamentos sobrando nao negativam',
          not _json_body_too_deep(b'}}]]' * 100 + b'{"a":1}'))

    # --- /admin-api e /player-gifts sao API (404 JSON) ---
    r = c.get('/admin-api/inexistente')
    check('/admin-api/inexistente -> 404 JSON (era 302 HTML)',
          r.status_code == 404 and r.is_json)
    r = c.get('/admin-api')
    check('/admin-api (sem barra) -> 404 JSON',
          r.status_code == 404 and r.is_json)
    r = c.get('/player-gifts/inexistente')
    check('/player-gifts/inexistente -> 404 JSON',
          r.status_code == 404 and r.is_json)
    r = c.post('/admin-api/health')
    check('metodo errado na API interna -> 405 JSON',
          r.status_code == 405 and r.is_json)
    r = c.get('/rota-inexistente-pagina')
    check('pagina inexistente continua 302 para a home',
          r.status_code == 302)

    # --- render.yaml: sessao/remember separados ---
    render = (ROOT / 'render.yaml').read_text(encoding='utf-8')
    check('render.yaml SESSION_LIFETIME_DAYS=30',
          re.search(r'SESSION_LIFETIME_DAYS\s*\n\s*value:\s*"30"',
                    render) is not None)
    check('render.yaml REMEMBER_LIFETIME_DAYS=180',
          re.search(r'REMEMBER_LIFETIME_DAYS\s*\n\s*value:\s*"180"',
                    render) is not None)

    # --- CI: pip-audit pinado auditando o lock ---
    workflow = (ROOT / '.github/workflows/deploy.yml').read_text(
        encoding='utf-8')
    check('CI instala pip-audit pinado',
          re.search(r'pip install pip-audit==\d+\.\d+\.\d+',
                    workflow) is not None)
    check('CI audita requirements.lock.txt',
          'pip-audit -r requirements.lock.txt' in workflow)
    check('CI nao audita mais so as diretas',
          'pip-audit -r requirements.txt' not in workflow)

    # --- docs com os numeros reais do Dockerfile/Procfile ---
    dockerfile = (ROOT / 'Dockerfile').read_text(encoding='utf-8')
    procfile = (ROOT / 'Procfile').read_text(encoding='utf-8')
    check('Dockerfile/Procfile: 32 threads e max-requests 10000',
          '--threads 32' in dockerfile and '--threads 32' in procfile
          and '--max-requests 10000' in dockerfile
          and '--max-requests 10000' in procfile)
    deploy = (ROOT / 'DEPLOY.md').read_text(encoding='utf-8')
    check('DEPLOY.md sem 64 threads velho',
          '64 threads' not in deploy and '--threads 64' not in deploy)
    check('DEPLOY.md com 32 threads', '32 threads' in deploy)
    doc = (ROOT / 'DOCUMENTATION.md').read_text(encoding='utf-8')
    check('DOCUMENTATION.md sem ~1500 velho', '~1500' not in doc)
    check('DOCUMENTATION.md com max-requests 10000',
          '--max-requests 10000' in doc)
    check('DOCUMENTATION.md manda auditar o lock',
          'pip-audit -r requirements.lock.txt' in doc)

    print('\ntudo ok')


if __name__ == '__main__':
    run()
