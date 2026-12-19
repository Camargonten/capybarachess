"""Beta 341: auditoria de seguranca do painel legado (blueprints/admin.py).

Sobe o jogo de verdade (test client, SQLite temporario, dados ficticios)
e prova as falhas corrigidas: overview nao era 500 por coluna inexistente
(game_aborts.created_at, mission_awards.amount, message_reports.status),
limit=inf nao derruba, admin em BLOB nao fica invisivel, membro da equipe
desativado/support/readonly nao usa o legado como porta dos fundos,
sessao so de remember (sem login recente) nao abre o painel, escrita de
bug preserva nota, exige tipo certo e grava auditoria, filtro de bugs
vale antes do LIMIT (spam nao esconde critico antigo), relato nao grava
segredo/controle nem tipo errado e alts do mesmo IP dividem o teto.
"""
import os
import sqlite3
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
    os.environ.update(DATABASE_PATH=f'{tmp}/t.db',
                      ADMIN_OWNER_USER='DonoTeste', APP_ENV='test')
    os.environ.pop('DATABASE_URL', None)
    from xadrez import app
    from _csrf_client import install
    from core.constants import MISSION_DEFINITIONS
    install(app)
    conn = sqlite3.connect(f'{tmp}/t.db')
    conn.row_factory = sqlite3.Row

    def reg(name):
        c = app.test_client()
        r = c.post('/register', json={
            'username': name, 'password': 'senha-forte-123',
            'terms_accepted': True})
        assert r.status_code == 200, (name, r.status_code, r.get_json())
        return c

    admin = reg('adminlegado')
    user = reg('jogador1')
    user2 = reg('jogador2')
    # Integracao 1 (B1): nick do dono e reservado no cadastro; a conta
    # do dono e a antiga, semeada direto (como a real ja existente).
    from core.security import hash_password
    conn.execute("INSERT INTO users (username, password, coins) VALUES "
                 "('DonoTeste', ?, 0)", (hash_password('senha-forte-123'),))
    conn.commit()
    dono = app.test_client()
    assert dono.post('/login', json={'username': 'DonoTeste',
                     'password': 'senha-forte-123'}).status_code == 200
    conn.execute("UPDATE users SET is_admin=1 WHERE username IN "
                 "('adminlegado', 'DonoTeste')")
    conn.commit()
    # Beta 342 (L2): is_admin solto, fora da equipe, NAO abre o legado.
    check('is_admin fora da equipe barrado no legado',
          admin.get('/admin/api/users').status_code == 403
          and admin.get('/admin').status_code == 403)
    conn.execute("INSERT INTO admin_users (username, password_hash, role, "
                 "is_active) VALUES ('AdminLegado', 'x', 'admin', 1)")
    conn.commit()

    # --- portas basicas: anonimo, nao-admin, CSRF, origem, cache ---
    anon = app.test_client()
    check('anonimo overview/pagina 401',
          anon.get('/admin/api/overview').status_code == 401
          and anon.get('/admin').status_code == 401)
    check('nao-admin overview/users/bugs/pagina 403',
          user.get('/admin/api/overview').status_code == 403
          and user.get('/admin/api/users').status_code == 403
          and user.get('/admin/api/bugs').status_code == 403
          and user.get('/admin').status_code == 403)
    raw = app.test_client()
    raw.post('/login', json={'username': 'adminlegado',
                             'password': 'senha-forte-123'})
    raw._csrf_token = ''
    check('escrita sem CSRF 403',
          raw.post('/admin/api/bugs/1/status',
                   json={'status': 'open'}).status_code == 403)
    check('escrita cross-site 403',
          admin.post('/admin/api/bugs/1/status', json={'status': 'open'},
                     headers={'Origin': 'https://evil.example',
                              'Sec-Fetch-Site': 'cross-site'}).status_code == 403)
    check('resposta sensivel no-store',
          admin.get('/admin/api/users').headers.get('Cache-Control') == 'no-store')

    # --- overview: colunas que nao existiam derrubavam tudo (500) ---
    mission = MISSION_DEFINITIONS[0]
    conn.execute("INSERT INTO game_aborts (game_id, username) "
                 "VALUES ('g1', 'jogador1')")
    conn.execute("INSERT INTO mission_awards (username, mission_id, game_id) "
                 "VALUES ('jogador1', ?, NULL)", (mission.id,))
    # Mescla 344 (ciclo 8): emissao conta missao RESGATADA
    # (missions.claimed >= 1), nao so a conclusao em mission_awards.
    conn.execute("INSERT INTO missions (username, mission_id, claimed) "
                 "VALUES ('jogador1', ?, 1)", (mission.id,))
    conn.execute("INSERT INTO message_reports "
                 "(message_id, reporter, reported_user, content_snapshot, reason) "
                 "VALUES (1, 'jogador1', 'jogador2', 'oi', 'spam')")
    conn.commit()
    r = admin.get('/admin/api/overview')
    check('overview admin 200 (era 500)', r.status_code == 200)
    data = r.get_json()
    check('aborts_24h conta aborted_at', data['games']['aborts_24h'] == 1)
    check('coins_from_missions pela definicao',
          data['economy']['coins_from_missions'] == mission.reward)
    check('message_reports pendente = total (sem coluna status)',
          data['reports']['message_reports_total'] == 1
          and data['reports']['message_reports_pending'] == 1)

    # --- limit absurdo e admin em BLOB ---
    check('limit=inf/1e999 nao e 500',
          admin.get('/admin/api/users?limit=inf').status_code == 200
          and admin.get('/admin/api/users?limit=1e999').status_code == 200)
    conn.execute(
        "INSERT INTO users (username, password, coins, is_admin, display_name, "
        "presence_invisible) VALUES (?, 'x', 5, ?, ?, ?)",
        (sqlite3.Binary(b'fantasma'), sqlite3.Binary(b'1'),
         sqlite3.Binary(b'Ghost'), 'False'))
    conn.commit()
    r = admin.get('/admin/api/users?q=fantasma')
    ghost = r.get_json()['users'][0]
    check('admin BLOB visivel e decodificado',
          ghost['username'] == 'fantasma' and ghost['display_name'] == 'Ghost'
          and ghost['is_admin'] is True and ghost['invisible'] is False)
    r = admin.get('/admin/api/overview')
    check('contagem de admins inclui BLOB',
          r.get_json()['users']['admins'] == 3)

    # --- equipe: desativado/support/readonly nao usa o legado ---
    conn.execute("UPDATE admin_users SET role='readonly', is_active=0 "
                 "WHERE username='AdminLegado'")
    conn.commit()
    check('membro desativado/readonly barrado no legado (caixa difere)',
          admin.get('/admin/api/users').status_code == 403
          and admin.get('/admin').status_code == 403)
    conn.execute("UPDATE admin_users SET role='support', is_active=1 "
                 "WHERE username='AdminLegado'")
    conn.commit()
    check('support ativo barrado no legado',
          admin.get('/admin/api/overview').status_code == 403)
    conn.execute("UPDATE admin_users SET role='admin' "
                 "WHERE username='AdminLegado'")
    conn.commit()
    check('admin ativo da equipe usa o legado',
          admin.get('/admin/api/users').status_code == 200)
    conn.execute("DELETE FROM admin_users WHERE username='AdminLegado'")
    conn.execute("INSERT INTO admin_users (username, password_hash, role, "
                 "is_active) VALUES ('DonoTeste', 'x', 'readonly', 0)")
    conn.commit()
    # Integracao 1 (B9): membro-sombra com nome do dono barra tambem
    # o legado (igual a API interna), ate a linha ser removida.
    check('membro-sombra barra dono no legado',
          dono.get('/admin/api/users').status_code == 403)
    conn.execute("DELETE FROM admin_users WHERE username='DonoTeste'")
    conn.commit()
    check('sem sombra dono volta ao legado',
          dono.get('/admin/api/users').status_code == 200)

    # --- sessao so de remember (sem auth_time) nao abre painel ---
    cur = conn.execute(
        "INSERT INTO bug_reports (username, title, description, status, "
        "admin_notes, resolved_by) VALUES ('jogador1', 'Bug alvo', "
        "'desc valida', 'resolved', 'nota importante', 'adminlegado')")
    bid = cur.lastrowid
    conn.commit()
    with admin.session_transaction() as sess:
        sess.pop('auth_time', None)
    check('sem login recente: leitura/escrita/pagina 403',
          admin.get('/admin/api/overview').status_code == 403
          and admin.get('/admin/api/bugs').status_code == 403
          and admin.post(f'/admin/api/bugs/{bid}/status',
                         json={'status': 'open'}).status_code == 403
          and admin.get('/admin').status_code == 403)
    admin = app.test_client()
    r = admin.post('/login', json={'username': 'adminlegado',
                                   'password': 'senha-forte-123'})
    # Relogin sozinho nao basta: precisa voltar p/ a equipe ativa.
    check('relogin sem equipe continua barrado', r.status_code == 200
          and admin.get('/admin/api/users').status_code == 403)
    conn.execute("INSERT INTO admin_users (username, password_hash, role, "
                 "is_active) VALUES ('AdminLegado', 'x', 'admin', 1)")
    conn.commit()
    check('equipe ativa restaura acesso',
          admin.get('/admin/api/users').status_code == 200)

    # --- escrita de bug: ordem, tipos, nota, auditoria, id gigante ---
    check('nao-admin nao tem oraculo 400x403',
          user.post(f'/admin/api/bugs/{bid}/status',
                    json={'status': 'lixo'}).status_code == 403)
    check('status tipo errado 400',
          admin.post(f'/admin/api/bugs/{bid}/status',
                     json={'status': ['open']}).status_code == 400)
    check('admin_notes tipo errado 400',
          admin.post(f'/admin/api/bugs/{bid}/status',
                     json={'status': 'open',
                           'admin_notes': ['x']}).status_code == 400)
    check('id gigante 404 sem 500',
          admin.post('/admin/api/bugs/99999999999999999999999/status',
                     json={'status': 'open'}).status_code == 404)
    audit_before = conn.execute(
        "SELECT COUNT(*) FROM admin_audit_log").fetchone()[0]
    r = admin.post(f'/admin/api/bugs/{bid}/status',
                   json={'status': 'investigating'})
    row = conn.execute("SELECT status, admin_notes, resolved_by "
                       "FROM bug_reports WHERE id=?", (bid,)).fetchone()
    check('mudar so status preserva nota',
          r.status_code == 200 and row['status'] == 'investigating'
          and row['admin_notes'] == 'nota importante'
          and row['resolved_by'] == '')
    audit = conn.execute(
        "SELECT operator_name, action, before_val, after_val, ip_address "
        "FROM admin_audit_log ORDER BY id DESC LIMIT 1").fetchone()
    check('escrita grava auditoria com operador/antes/depois/IP',
          conn.execute("SELECT COUNT(*) FROM admin_audit_log").fetchone()[0]
          == audit_before + 1
          and audit['operator_name'] == 'adminlegado'
          and audit['action'] == 'bug_status'
          and audit['before_val'] == 'resolved'
          and audit['after_val'] == 'investigating'
          and audit['ip_address'])
    r = admin.post(f'/admin/api/bugs/{bid}/status',
                   json={'status': 'resolved', 'admin_notes': 'corrigido'})
    check('segunda escrita audita de novo sem colidir',
          r.status_code == 200
          and conn.execute("SELECT COUNT(*) FROM admin_audit_log").fetchone()[0]
          == audit_before + 2)

    # --- filtro de bugs antes do LIMIT; busca sem curinga; sem UA ---
    conn.execute("INSERT INTO bug_reports (username, title, description, "
                 "status, severity, user_agent) VALUES ('jogador1', "
                 "'CRITICO-ANTIGO-XYZ 100% real', 'desc', 'open', "
                 "'critical', 'AparelhoSecreto/1.0')")
    for i in range(205):
        conn.execute("INSERT INTO bug_reports (username, title, description, "
                     "status, severity) VALUES ('jogador1', ?, 'desc', "
                     "'resolved', 'low')", (f'spam {i}',))
    conn.commit()
    r = admin.get('/admin/api/bugs?q=CRITICO-ANTIGO-XYZ')
    check('busca acha critico antigo apos 205 novos',
          r.get_json()['total'] == 1)
    check('user_agent nao vaza na lista',
          'user_agent' not in r.get_json()['bugs'][0]
          and b'AparelhoSecreto' not in r.data)
    r = admin.get('/admin/api/bugs?status=open&severity=critical')
    check('filtro status/severidade antes do LIMIT',
          r.get_json()['total'] == 1)
    r = admin.get('/admin/api/bugs?q=%25')
    check('q=% e texto literal, nao curinga',
          r.get_json()['total'] == 1)

    # --- relato do jogador: tipo, segredo, controle, teto por IP ---
    # Contagem do balde por IP (10/min): 3 relatos aqui + 7 do alt.
    r = user.post('/bug-reports', json={
        'title': 'Relogio parou', 'description': 'descricao valida aqui',
        'category': 'clock', 'severity': 'high', 'page_context': 'lobby'})
    check('relato valido 201', r.status_code == 201)
    r = user.post('/bug-reports', json={
        'title': ['a', 'b', 'c'], 'description': {'x': 'y' * 10}})
    check('titulo/descricao tipo errado 400', r.status_code == 400)
    r = user.post('/bug-reports', json={
        'title': 'Titulo\x1b[31m\u202eevil',
        'description': 'password field broken; senha: ficticia123 '
                       'token=abc123ficticio Bearer abcdef1234567890'})
    check('relato com segredo/controle aceito saneado', r.status_code == 201)
    row = conn.execute("SELECT title, description FROM bug_reports "
                       "WHERE id=?", (r.get_json()['id'],)).fetchone()
    check('controle/bidi removidos do titulo',
          '\x1b' not in row['title'] and '\u202e' not in row['title'])
    check('segredo nao gravado em claro; frase legitima preservada',
          'ficticia123' not in row['description']
          and 'abc123ficticio' not in row['description']
          and 'abcdef1234567890' not in row['description']
          and 'password field broken' in row['description'])
    codes = [user2.post('/bug-reports', json={
        'title': f'alt spam {i} titulo',
        'description': 'descricao valida'}).status_code for i in range(7)]
    check('alt do mesmo IP consome o mesmo teto (7 relatos)',
          codes == [201] * 7)
    r = user.post('/bug-reports', json={
        'title': 'mais um relato', 'description': 'descricao valida'})
    check('11o relato do mesmo IP em 1min: 429', r.status_code == 429)

    # --- pagina do painel tem rate-limit proprio ---
    codes = [admin.get('/admin').status_code for _ in range(61)]
    check('GET /admin limitado (429 apos teto)', 429 in codes)

    print('test_beta341_legacy_admin_security: OK')


if __name__ == '__main__':
    run()
