"""Beta 348: latencia segura + QA provados (QA-A1/A3/A4, QA-B1/B2).

Latencia: 1 conexao por requisicao (hook+rota, contextos sequenciais),
leitura pura sem commit, gzip no /sw.js, Estudos baixando em paralelo
com execucao na ordem. QA: timeout do /move com payload completo,
senha = nick+simbolo recusada (normalizacao simetrica), bug com
status ' open ' no filtro, itens duplos do painel derivados do
catalogo (Junina/Sakura desabilitados p/ admin) e mortos removidos
(cancelReplayAnalysis + rota analysis/cancel, preview_outcomes,
user_opted_out_direct_challenges, virtualPieceAt).

Banco descartavel proprio; painel ao lado (../capybara-admin ou
CAPYBARA_ADMIN_DIR), senao a parte do painel pula com motivo.
Uso: python3 tests/test_beta348_latencia_qa.py
"""
import gzip
import hashlib
import hmac
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
SECRET = 'segredo-teste-beta348-aleatorio-0123456789abcdef'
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


def signed(c, method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else b''
    idem = str(uuid.uuid4()) if body is not None else ''
    ts, nonce = str(int(time.time())), uuid.uuid4().hex + 'abcd1234'
    bh = hashlib.sha256(raw).hexdigest()
    canon = '\n'.join(['v1', method, path, 'Gabriel', 'owner',
                       '127.0.0.1', idem, ts, nonce, bh])
    sig = hmac.new(SECRET.encode(), canon.encode(),
                   hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': 'Gabriel', 'X-Admin-Role': 'owner',
               'X-Operator-IP': '127.0.0.1', 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    return c.open(path, method=method, data=raw, headers=headers)


def main():
    import core.db as dbmod
    from core.db import get_db, release_request_db, _sql_is_write
    from xadrez import app
    from _csrf_client import install
    from core.security import limiter
    install(app)

    # --- detector de escrita (conservador) ---
    check('SELECT e leitura', not _sql_is_write('SELECT * FROM users'))
    check('WITH..SELECT e leitura',
          not _sql_is_write('WITH v AS (SELECT 1) SELECT * FROM v'))
    check('WITH..INSERT e escrita',
          _sql_is_write('WITH v AS (SELECT 1) INSERT INTO t SELECT * FROM v'))
    check('UPDATE e escrita', _sql_is_write('UPDATE users SET coins=1'))
    check('BEGIN IMMEDIATE e escrita', _sql_is_write('BEGIN IMMEDIATE'))
    check('advisory lock e escrita (trava sai no commit)',
          _sql_is_write('SELECT pg_advisory_xact_lock(1)'))
    # Volta do juiz 348 (J3): os 4 que escapavam do detector.
    check('pg_try_advisory_* e escrita',
          _sql_is_write('SELECT pg_try_advisory_xact_lock(1)')
          and _sql_is_write('SELECT pg_try_advisory_lock(1)'))
    check('set_config e escrita',
          _sql_is_write("SELECT set_config('a.b', 'c', true)"))
    check('SELECT INTO e escrita',
          _sql_is_write('SELECT * INTO nova_tabela FROM users'))
    check('SELECT FOR SHARE e escrita (trava de leitura)',
          _sql_is_write('SELECT * FROM users FOR SHARE')
          and _sql_is_write('SELECT * FROM users FOR UPDATE')
          and _sql_is_write('SELECT * FROM users FOR NO KEY UPDATE')
          and _sql_is_write('SELECT * FROM users FOR KEY SHARE'))
    check('comentario nao esconde verbo',
          _sql_is_write('-- oi\n/* x */ DELETE FROM t'))
    check('lixo e escrita (fail-closed)', _sql_is_write('???'))

    # --- senha = nick + simbolo (QA-A4) ---
    from blueprints.auth import _password_equals_nick
    check('nick com _ + simbolo casa',
          _password_equals_nick('mesmo_qaa!', 'mesmo_qaa'))
    check('nick com ponto/espaco casa',
          _password_equals_nick('Ana Maria!7', 'ana.maria')
          is False and _password_equals_nick('anamaria!', 'ana maria'))
    check('senha diferente nao casa',
          not _password_equals_nick('outra-senha!9', 'mesmo_qaa'))

    c = app.test_client()
    limiter._requests.clear()
    r = c.post('/register', json={'username': 'mesmo_qaa',
                                  'password': 'mesmo_qaa!'})
    check('cadastro senha=nick+simbolo recusado', r.status_code == 400)
    limiter._requests.clear()
    r = c.post('/register', json={'username': 'alice348',
                                  'password': 'Alice!348pass'})
    check('cadastro normal ok', r.status_code == 200)
    limiter._requests.clear()
    r = c.post('/account/password',
               json={'current_password': 'Alice!348pass',
                     'new_password': 'alice348!'})
    check('troca p/ senha=nick+simbolo recusada', r.status_code == 400)

    # --- conexao unica + leitura sem commit ---
    orig = dbmod.get_db_connection
    opened = [0]

    def counting():
        opened[0] += 1
        return orig()

    dbmod.get_db_connection = counting
    try:
        for route in ('/missions?badge=1', '/missions', '/auth/me',
                      '/notifications', '/shop/catalog'):
            limiter._requests.clear()
            opened[0] = 0
            resp = c.get(route)
            check(f'{route}: 1 conexao (hook+rota)',
                  resp.status_code == 200 and opened[0] == 1)
    finally:
        dbmod.get_db_connection = orig

    with app.app_context():
        with get_db() as c1:
            c1.execute('SELECT 1').fetchone()
        check('leitura pura: sem commit e conexao segue p/ reuso',
              not c1._dirty and not c1._closed)
        with get_db() as c2:
            check('contexto sequencial reusa a mesma conexao', c2 is c1)
            try:
                with get_db() as inner:
                    check('contexto aninhado abre conexao propria',
                          inner is not c2)
                    inner.execute(
                        "UPDATE users SET coins = 999999 "
                        "WHERE username = 'alice348'")
                    raise RuntimeError('boom')
            except RuntimeError:
                pass
            coins = c2.execute(
                "SELECT coins FROM users WHERE username = 'alice348'"
            ).fetchone()['coins']
            check('rollback do aninhado nao encosta no de fora',
                  coins != 999999)
        with get_db() as c3:
            c3.execute("UPDATE users SET coins = 4242 "
                       "WHERE username = 'alice348'")
        fresh = dbmod.get_db_connection()
        try:
            coins = fresh.execute(
                "SELECT coins FROM users WHERE username = 'alice348'"
            ).fetchone()['coins']
        finally:
            fresh.close()
        check('escrita commita na saida do contexto (visivel fora)',
              coins == 4242)
        try:
            with get_db() as c4:
                c4.execute("UPDATE users SET coins = 1111 "
                           "WHERE username = 'alice348'")
                raise RuntimeError('boom')
        except RuntimeError:
            pass
        with get_db() as c5:
            coins = c5.execute(
                "SELECT coins FROM users WHERE username = 'alice348'"
            ).fetchone()['coins']
        check('excecao faz rollback da escrita', coins == 4242)
    check('teardown fecha a conexao da requisicao', c1._closed)

    # --- release_request_db (volta do juiz 348, J1) ---
    with app.app_context():
        check('release sem conexao e no-op', release_request_db() is False)
        with get_db() as cr:
            cr.execute('SELECT 1').fetchone()
            check('release dentro de contexto ativo e no-op',
                  release_request_db() is False and not cr._closed)
        check('release devolve a conexao de leitura',
              release_request_db() is True and cr._closed)
        check('release repetido e no-op', release_request_db() is False)
        with get_db() as cr2:
            check('proximo contexto abre conexao nova', cr2 is not cr)
            cr2.execute("UPDATE users SET coins = 777 "
                        "WHERE username = 'alice348'")
        # Escrita ja commitou na saida do contexto; suja de novo fora
        # de contexto p/ provar que release commita em vez de perder.
        cr2.execute("UPDATE users SET coins = 888 "
                    "WHERE username = 'alice348'")
        check('release com escrita pendente commita e fecha',
              cr2._dirty and release_request_db() is True and cr2._closed)
        fresh = dbmod.get_db_connection()
        try:
            coins = fresh.execute(
                "SELECT coins FROM users WHERE username = 'alice348'"
            ).fetchone()['coins']
        finally:
            fresh.close()
        check('escrita do release visivel fora', coins == 888)

    # --- gzip no /sw.js ---
    ident = c.get('/sw.js')
    gz = c.get('/sw.js', headers={'Accept-Encoding': 'gzip'})
    check('/sw.js gzip menor e fiel',
          gz.headers.get('Content-Encoding') == 'gzip'
          and len(gz.data) < len(ident.data)
          and gzip.decompress(gz.data) == ident.data)
    check('/sw.js mantem no-store e escopo',
          'no-store' in gz.headers.get('Cache-Control', '')
          and gz.headers.get('Service-Worker-Allowed') == '/')

    # --- Estudos em paralelo, ordem de execucao preservada ---
    tpl = (ROOT / 'templates/index.html/index.html').read_text(
        encoding='utf-8')
    trecho = tpl.split('function loadStudiesScripts()')[1][:1600]
    check('Estudos baixa em paralelo (Promise.all)',
          'Promise.all' in trecho and 'fetch(src)' in trecho)
    check('Estudos executa puzzles -> gambits -> studies',
          trecho.index('capybara-puzzles')
          < trecho.index('capybara-gambits')
          < trecho.index('capybara-studies'))

    # --- timeout no /move com payload completo (QA-A1) ---
    import blueprints.game as game_module
    game_module.get_bot_move_fide = lambda board, rating, **kw: (
        next(iter(board.legal_moves)).uci(), 1)
    with get_db() as conn:
        conn.execute("UPDATE users SET google_sub = 'sub-alice348', "
                     "calibrated = 1 WHERE username = 'alice348'")

    def bot_game():
        limiter._requests.clear()
        created = c.post('/game/create', json={
            'mode': 'bot', 'color': 'white', 'time_control': '60,0',
            'bot_number': 1, 'bot_rating': 500,
            'rated': False}).get_json()
        return created.get('game_id') or created.get('id')

    gid = bot_game()
    with get_db() as conn:
        conn.execute('UPDATE games SET black_time = -1.0, '
                     'last_move_time = ? WHERE id = ?',
                     (time.time(), gid))
    limiter._requests.clear()
    data = c.post(f'/game/{gid}/move', json={'move': 'e2e4'}).get_json()
    check('timeout do bot: success/fen/historico/relogios/moedas',
          data.get('success') is True and data.get('status') == 'timeout'
          and data.get('winner') == 'white'
          and data.get('black_time') == 0.0
          and isinstance(data.get('white_time'), (int, float))
          and data.get('fen') and isinstance(data.get('history'), list)
          and 'earned_coins' in data and data.get('game_over') is True)

    gid = bot_game()
    with get_db() as conn:
        conn.execute('UPDATE games SET white_time = 1.0, '
                     'last_move_time = ? WHERE id = ?',
                     (time.time() - 30, gid))
    limiter._requests.clear()
    data = c.post(f'/game/{gid}/move', json={'move': 'e2e4'}).get_json()
    check('timeout do lado da vez: payload completo, relogio 0',
          data.get('success') is True and data.get('status') == 'timeout'
          and data.get('winner') == 'black'
          and data.get('white_time') == 0.0 and data.get('fen'))

    # --- conexao devolvida durante espera/motor (volta do juiz, J1) ---
    # Sonda dentro do mock: estado da requisicao sem conexao E toda
    # conexao aberta nesta requisicao ja fechada/devolvida. Depois,
    # a gravacao de cada rota (cache/assisted/INSERT) confere igual.
    opened_conns = []
    probes = {}
    probe_name = ['']

    def tracking_conn():
        conn = orig()
        opened_conns.append(conn)
        return conn

    def probe(name):
        from flask import g, has_app_context
        state = (getattr(g, '_capybara_db_state', None)
                 if has_app_context() else None)
        probes[name] = bool(
            state is not None and state.get('conn') is None
            and opened_conns
            and all(conn._closed for conn in opened_conns))

    def finish(game_id):
        with get_db() as conn:
            conn.execute("UPDATE games SET status = 'timeout' "
                         "WHERE id = ?", (game_id,))

    orig_strict = game_module._bot_move_strict
    orig_lock = game_module._acquire_analysis_lock
    import core.analysis as analysis_module
    orig_analyze_game = analysis_module.analyze_game
    orig_analyze_position = analysis_module.analyze_position

    def fake_strict(board, rating, **kw):
        probe(probe_name[0])
        return next(iter(board.legal_moves)).uci(), 1

    def fake_lock(game_id, timeout=None):
        probe('analise-espera-trava')
        return orig_lock(game_id)

    def fake_analyze_game(moves_uci):
        probe('analise-calculo')
        return {'moves': [], 'sonda_j1': True}

    def fake_analyze_position(board):
        probe('analysis-position')
        return {'cp': 0, 'mate': None, 'best_uci': 'e2e4'}

    game_module._bot_move_strict = fake_strict
    game_module._acquire_analysis_lock = fake_lock
    analysis_module.analyze_game = fake_analyze_game
    analysis_module.analyze_position = fake_analyze_position
    dbmod.get_db_connection = tracking_conn
    try:
        # Criacao com bot de brancas: pensa sem conexao, INSERT grava.
        probe_name[0] = 'criacao-bot-brancas'
        opened_conns.clear()
        limiter._requests.clear()
        resp = c.post('/game/create', json={
            'mode': 'bot', 'color': 'black', 'time_control': '60,0',
            'bot_number': 1, 'bot_rating': 500, 'rated': False})
        created = resp.get_json() or {}
        check('criacao bot brancas: sem conexao no pensamento',
              resp.status_code == 200
              and probes.get('criacao-bot-brancas') is True)
        check('criacao bot brancas: partida gravada com o lance',
              len(created.get('history') or []) == 1
              and created.get('status') == 'active')
        finish(created.get('game_id'))

        # Restore com lance do bot pendente.
        probe_name[0] = 'restore-lance-bot'
        opened_conns.clear()
        limiter._requests.clear()
        resp = c.post('/game/restore', json={
            'history': ['e2e4'], 'bot_number': 1, 'color': 'white',
            'time_control': '60,0', 'white_time': 60, 'black_time': 30,
            'saved_at': int(time.time() * 1000)})
        restored = resp.get_json() or {}
        check('restore: sem conexao no pensamento do bot',
              resp.status_code == 200
              and probes.get('restore-lance-bot') is True)
        with get_db() as conn:
            row = conn.execute(
                'SELECT history, restored FROM games WHERE id = ?',
                (restored.get('game_id'),)).fetchone()
        check('restore: partida gravada com lance do bot',
              row is not None and row['restored'] == 1
              and len(json.loads(row['history'])) == 2)
        finish(restored.get('game_id'))

        # Dica (bot_move): pensa sem conexao, assisted grava depois.
        gid = bot_game()
        probe_name[0] = 'dica-bot-move'
        opened_conns.clear()
        limiter._requests.clear()
        resp = c.post('/bot_move', json={'game_id': gid})
        check('dica: sem conexao no pensamento',
              resp.status_code == 200
              and probes.get('dica-bot-move') is True
              and (resp.get_json() or {}).get('move'))
        with get_db() as conn:
            assisted = conn.execute(
                'SELECT assisted FROM games WHERE id = ?',
                (gid,)).fetchone()['assisted']
        check('dica: assisted gravado depois do calculo', assisted == 1)
        finish(gid)

        # analysis/position: calcula sem conexao, assisted grava.
        # Bot oficial nasce classico (bullet) e bloquearia a analise;
        # treino sem classic_mode e o caso permitido.
        gid = bot_game()
        with get_db() as conn:
            conn.execute("UPDATE games SET classic_mode = '' "
                         "WHERE id = ?", (gid,))
        opened_conns.clear()
        limiter._requests.clear()
        resp = c.post('/analysis/position', json={
            'fen': 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR '
                   'w KQkq - 0 1'})
        check('analysis/position: sem conexao no calculo',
              resp.status_code == 200
              and probes.get('analysis-position') is True)
        with get_db() as conn:
            assisted = conn.execute(
                'SELECT assisted FROM games WHERE id = ?',
                (gid,)).fetchone()['assisted']
        check('analysis/position: assisted gravado depois',
              assisted == 1)
        finish(gid)

        # Analise da partida: sem conexao esperando a trava E
        # calculando; cache grava depois.
        gid = bot_game()
        with get_db() as conn:
            conn.execute(
                "UPDATE games SET status = 'timeout', history = ? "
                "WHERE id = ?",
                (json.dumps([{'uci': 'e2e4', 'san': 'e4', 'turn': 'w'},
                             {'uci': 'e7e5', 'san': 'e5', 'turn': 'b'}]),
                 gid))
        opened_conns.clear()
        limiter._requests.clear()
        resp = c.post(f'/game/{gid}/analysis', json={})
        check('analise: sem conexao esperando a trava',
              resp.status_code == 200
              and probes.get('analise-espera-trava') is True)
        check('analise: sem conexao durante o calculo',
              probes.get('analise-calculo') is True
              and (resp.get_json() or {}).get('cached') is False)
        with get_db() as conn:
            cache = conn.execute(
                'SELECT payload FROM game_analysis WHERE game_id = ?',
                (gid,)).fetchone()
        check('analise: cache gravado depois do calculo',
              cache is not None
              and json.loads(cache['payload']).get('sonda_j1') is True)
    finally:
        game_module._bot_move_strict = orig_strict
        game_module._acquire_analysis_lock = orig_lock
        analysis_module.analyze_game = orig_analyze_game
        analysis_module.analyze_position = orig_analyze_position
        dbmod.get_db_connection = orig

    # --- bug status com espacos (QA-B2) ---
    with get_db() as conn:
        for status in (' open ', 'open', 'resolved', '   '):
            conn.execute(
                'INSERT INTO bug_reports (username, title, description, '
                'status) VALUES (?, ?, ?, ?)',
                ('alice348', f'bug {status!r}', 'desc', status))
    limiter._requests.clear()
    resp = signed(c, 'GET', '/admin-api/bugs?status=open')
    body = resp.get_json()
    check("filtro open acha ' open ' e '   ' (total 3)",
          resp.status_code == 200 and body.get('total') == 3)
    limiter._requests.clear()
    resp = signed(c, 'GET', '/admin-api/overview')
    check('overview open_bugs bate com o filtro (3)',
          resp.status_code == 200
          and resp.get_json().get('reports', {}).get('open_bugs') == 3)

    # --- mortos removidos (QA-A3) ---
    import core.rating as rating
    check('preview_outcomes removido',
          not hasattr(rating, 'preview_outcomes'))
    check('user_opted_out_direct_challenges removido',
          not hasattr(dbmod, 'user_opted_out_direct_challenges'))
    check('cancelReplayAnalysis/virtualPieceAt fora do template',
          'cancelReplayAnalysis' not in tpl.split('Beta 348')[0][-200:]
          and 'function cancelReplayAnalysis' not in tpl
          and 'function virtualPieceAt' not in tpl
          and 'analysis/cancel' not in tpl.replace(
              'a rota\n        // /analysis/cancel saiu junto', ''))
    limiter._requests.clear()
    r = c.post(f'/game/{gid}/analysis/cancel', json={})
    check('rota analysis/cancel removida (404)', r.status_code == 404)

    # --- painel: itens duplos derivados (QA-B1) ---
    painel = Path(os.environ.get('CAPYBARA_ADMIN_DIR')
                  or ROOT.parent / 'capybara-admin')
    if not (painel / 'app.py').is_file():
        print('pula painel: nao encontrado ao lado do jogo')
    else:
        snippet = r'''
import os, re, sys
sys.path.insert(0, os.getcwd())
import app as m
assert len(m.DUAL_CATALOG_IDS) == 18, m.DUAL_CATALOG_IDS
for item in ('frame_junina', 'banner_sakura', 'skin_junina',
             'frame_rio'):
    assert item in m.DUAL_CATALOG_IDS, item
with m.app.test_request_context('/'):
    from flask import render_template
    catalog = [i for i in m.CATALOG_ITEMS if i[2] == 'camarcoin']
    html = render_template(
        'admin_portal.html', logged_in=True, error='',
        operator='admin1', role='admin', daily_limit=5000,
        csrf_token='x', catalog_items=catalog,
        itens_duplos=m.DUAL_CATALOG_IDS, can_team=False)
for item in ('frame_junina', 'banner_sakura', 'skin_junina',
             'frame_sakura', 'frame_rio'):
    opt = re.search(r'<option value="%s"[^>]*>' % item, html).group(0)
    assert 'data-dual="1"' in opt and 'disabled' in opt, (item, opt)
opt = re.search(r'<option value="frame_oak"[^>]*>', html).group(0)
assert 'disabled' not in opt and 'data-dual' not in opt, opt
print('painel ok')
'''
        env = dict(os.environ,
                   GAME_API_URL='https://example.invalid',
                   ADMIN_API_SECRET=SECRET,
                   ADMIN_OWNER_USER='Gabriel',
                   ADMIN_OWNER_PASSWORD='rio azul corre devagar 47',
                   ADMIN_ALLOW_NO_2FA='true',
                   ADMIN_COOKIE_SECURE='false',
                   ADMIN_SECRET_KEY='chave-teste-348-aleatoria-0123456789ab')
        out = subprocess.run([sys.executable, '-c', snippet],
                             cwd=painel, env=env, capture_output=True,
                             text=True, timeout=60)
        check('painel: Junina/Sakura duplos desabilitados p/ admin',
              out.returncode == 0 and 'painel ok' in out.stdout)
        if out.returncode != 0:
            print(out.stdout, out.stderr)

    print(f'test_beta348_latencia_qa: ok ({CHECKS} checks)')


if __name__ == '__main__':
    main()
