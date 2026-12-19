"""Regressao Beta 334: painel administrativo separado, bug_reports e telemetria."""
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def run():
    # 1) Verifica artefatos do painel separado
    assert (ROOT / 'blueprints' / 'admin.py').is_file(), 'blueprints/admin.py ausente'
    assert (ROOT / 'templates' / 'index.html' / 'admin.html').is_file(), 'admin.html ausente'
    assert (ROOT / 'static' / 'admin.css').is_file(), 'static/admin.css ausente'
    assert (ROOT / 'static' / 'admin.js').is_file(), 'static/admin.js ausente'

    xadrez_src = (ROOT / 'xadrez.py').read_text(encoding='utf-8')
    assert 'from blueprints.admin import admin_bp' in xadrez_src, 'admin_bp nao importado em xadrez.py'
    assert 'app.register_blueprint(admin_bp)' in xadrez_src, 'admin_bp nao registrado em xadrez.py'

    admin_src = (ROOT / 'blueprints' / 'admin.py').read_text(encoding='utf-8')
    for route in ("'/admin'", "'/admin/api/overview'", "'/admin/api/users'", "'/admin/api/bugs'", "'/bug-reports'"):
        assert route in admin_src, f'Rota {route} ausente em blueprints/admin.py'
    # Beta 342: legado exige dono do ambiente ou membro ativo da equipe
    # (is_admin solto nao abre mais); trava fica em _admin_access.
    assert '_admin_access' in admin_src and 'admin_users' in admin_src, \
        'Trava de equipe do legado ausente'

    # 2) Testa init_db() e tabela bug_reports em banco SQLite temporario
    fd, tmp_db = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    try:
        os.environ['DATABASE_PATH'] = tmp_db
        os.environ.pop('DATABASE_URL', None)
        import core.config as cfg
        cfg.DATABASE_PATH = tmp_db
        cfg.DATABASE_URL = ''
        cfg.USING_POSTGRES = False
        import types
        if 'werkzeug' not in sys.modules:
            try:
                import werkzeug.security  # noqa: F401
            except ImportError:
                wz = types.ModuleType('werkzeug')
                wzs = types.ModuleType('werkzeug.security')
                wzs.generate_password_hash = lambda pw: f'stub:{pw}'
                wz.security = wzs
                sys.modules['werkzeug'] = wz
                sys.modules['werkzeug.security'] = wzs
        if 'flask' not in sys.modules:
            try:
                import flask  # noqa: F401
            except ImportError:
                sec = types.ModuleType('core.security')
                sec.PASSWORD_HASH_METHOD = 'scrypt'
                sys.modules['core.security'] = sec
        import core.db as db
        db.DATABASE_PATH = tmp_db
        db.DATABASE_URL = ''
        db.USING_POSTGRES = False
        db.init_db()

        conn = sqlite3.connect(tmp_db)
        conn.row_factory = sqlite3.Row
        tbl = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='bug_reports'").fetchone()
        assert tbl is not None, 'Tabela bug_reports nao criada por init_db()'

        cur = conn.execute(
            "INSERT INTO bug_reports (username, category, severity, title, description, status) VALUES (?, ?, ?, ?, ?, 'open')",
            ('gabriel', 'clock', 'high', 'Teste relogio', 'Descricao detalhada do bug'),
        )
        bug_id = cur.lastrowid
        conn.commit()
        row = conn.execute('SELECT status, title FROM bug_reports WHERE id = ?', (bug_id,)).fetchone()
        assert row['status'] == 'open' and row['title'] == 'Teste relogio'
        conn.close()
    finally:
        if os.path.exists(tmp_db):
            os.remove(tmp_db)

    # 3) Testa formatacao de inatividade
    import datetime
    # Importa apenas helpers puros sem depender de Flask se ausente
    ns = {'datetime': datetime}
    lines = admin_src.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith('def _parse_utc_ts'))
    end = next(i for i, l in enumerate(lines) if l.startswith('def _safe_int'))
    exec('\n'.join(lines[start:end]), ns)
    assert ns['_format_inactivity'](10, True) == 'Online agora'
    assert ns['_format_inactivity'](None, False) == 'Nunca acessou'
    assert ns['_format_inactivity'](125, False) == '2m'
    assert ns['_format_inactivity'](3720, False) == '1h 2m'
    assert ns['_format_inactivity'](90000, False) == '1d 1h'
    assert ns['_parse_utc_ts']('2026-12-14 10:00:00') is not None

    print('test_beta334_admin: OK')


if __name__ == '__main__':
    run()
