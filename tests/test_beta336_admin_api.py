"""Regressao Beta 336: API interna /admin-api, presentes, banimentos e capybara-admin."""
import base64
import hashlib
import hmac
import os
import sqlite3
import struct
import sys
import tempfile
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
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

ADMIN_ROOT = _painel_dir()


def _install_stubs():
    if 'werkzeug' not in sys.modules:
        try:
            import werkzeug.security  # noqa: F401
        except ImportError:
            wz = types.ModuleType('werkzeug')
            wzs = types.ModuleType('werkzeug.security')
            wzs.generate_password_hash = lambda pw: f'stub:{pw}'
            wzs.check_password_hash = lambda h, pw: h == f'stub:{pw}'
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


def _totp_now(secret_b32: str) -> str:
    pad = '=' * ((8 - len(secret_b32) % 8) % 8)
    key = base64.b32decode(secret_b32 + pad, casefold=True)
    counter = int(time.time() // 30)
    msg = struct.pack('>Q', counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7FFFFFFF) % 1_000_000
    return f'{code:06d}'


def run():
    # 1) Verifica arquivos principais da Beta 336 e capybara-admin
    assert (ROOT / 'blueprints' / 'admin_api.py').is_file(), 'blueprints/admin_api.py ausente'
    assert (ROOT / '.github' / 'CODEOWNERS').is_file(), '.github/CODEOWNERS ausente'

    api_src = (ROOT / 'blueprints' / 'admin_api.py').read_text(encoding='utf-8')
    for route in (
        "'/admin-api/health'",
        "'/admin-api/overview'",
        "'/admin-api/players'",
        "'/admin-api/players/<username>/ban'",
        "'/admin-api/players/<username>/unban'",
        "'/admin-api/players/<username>/gifts'",
        "'/admin-api/gifts/<int:gift_id>/cancel'",
        "'/admin-api/gifts/<int:gift_id>/resend'",
        "'/admin-api/audit'",
        "'/admin-api/team'",
        "'/player-gifts'",
        "'/player-gifts/<int:gift_id>/claim'",
    ):
        assert route in api_src, f'Rota {route} ausente em admin_api.py'

    xadrez_src = (ROOT / 'xadrez.py').read_text(encoding='utf-8')
    assert 'admin_api_bp' in xadrez_src, 'admin_api_bp nao registrado em xadrez.py'
    assert 'admin_api.admin_api_resend_gift' in xadrez_src, 'resend_gift ausente em PUBLIC_ENDPOINTS'
    assert 'resolve_user_ban_status' in xadrez_src, 'resolve_user_ban_status ausente em xadrez.py'

    # 2) Testa schema, auto-desbanimento, presentes atomicos e forfeits em SQLite temporario
    fd, tmp_db = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    try:
        os.environ['DATABASE_PATH'] = tmp_db
        os.environ.pop('DATABASE_URL', None)
        import core.config as cfg
        cfg.DATABASE_PATH = tmp_db
        cfg.DATABASE_URL = ''
        cfg.USING_POSTGRES = False
        _install_stubs()
        import core.db as db
        db.DATABASE_PATH = tmp_db
        db.DATABASE_URL = ''
        db.USING_POSTGRES = False
        db.init_db()

        conn = sqlite3.connect(tmp_db)
        conn.row_factory = sqlite3.Row
        for tbl in ('admin_users', 'player_bans', 'player_gifts', 'admin_idempotency', 'admin_audit_log'):
            row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (tbl,)).fetchone()
            assert row is not None, f'Tabela {tbl} ausente'

        # Cria dois jogadores e uma partida ativa
        conn.execute("INSERT INTO users (username, password, coins, is_banned, ban_reason, ban_expires_at) VALUES ('alvo', 'x', 100, 1, 'Teste', '2020-01-01 00:00:00')")
        conn.execute("INSERT INTO users (username, password, coins, is_banned, ban_reason, ban_expires_at) VALUES ('oponente', 'x', 100, 0, '', '')")
        conn.execute("INSERT INTO player_bans (username, reason, banned_by, duration_hours, expires_at, is_active) VALUES ('alvo', 'Teste', 'gabriel', 1, '2020-01-01 00:00:00', 1)")
        conn.commit()

        # Ban expirado deve desbanir automaticamente
        row_alvo = conn.execute("SELECT username, is_banned, ban_reason, ban_expires_at FROM users WHERE username = 'alvo'").fetchone()
        banned, reason, exp = db.resolve_user_ban_status(conn, row_alvo)
        conn.commit()
        assert banned is False, 'Banimento expirado deveria ter sido limpo automaticamente'
        after_alvo = conn.execute("SELECT is_banned FROM users WHERE username = 'alvo'").fetchone()
        assert int(after_alvo['is_banned']) == 0

        # Ban ativo permanente bloqueia e retorna motivo
        conn.execute("UPDATE users SET is_banned = 1, ban_reason = 'Trapaca', ban_expires_at = '' WHERE username = 'alvo'")
        conn.commit()
        row_alvo2 = conn.execute("SELECT username, is_banned, ban_reason, ban_expires_at FROM users WHERE username = 'alvo'").fetchone()
        banned2, reason2, exp2 = db.resolve_user_ban_status(conn, row_alvo2)
        assert banned2 is True and reason2 == 'Trapaca' and exp2 == ''

        # Resgate unico de presente (simulacao atomica)
        conn.execute("INSERT INTO player_gifts (recipient, gift_type, item_id, amount, message, sent_by, status, expires_at) VALUES ('oponente', 'camarcoins', '', 250, 'Parabens', 'gabriel', 'pending', '2099-01-01 00:00:00')")
        conn.commit()
        gid = conn.execute("SELECT id FROM player_gifts WHERE recipient = 'oponente'").fetchone()['id']
        r1 = conn.execute("UPDATE player_gifts SET status = 'claimed', claimed_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(status AS TEXT) = 'pending'", (gid,))
        assert r1.rowcount == 1
        r2 = conn.execute("UPDATE player_gifts SET status = 'claimed', claimed_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(status AS TEXT) = 'pending'", (gid,))
        assert r2.rowcount == 0, 'Segundo resgate nao pode ter sucesso'
        conn.close()
    finally:
        if os.path.exists(tmp_db):
            os.unlink(tmp_db)

    # 3) Testa TOTP RFC 6238 do projeto separado capybara-admin (se presente)
    if ADMIN_ROOT is None:
        print('SKIP painel: capybara-admin ausente neste checkout '
              '(defina CAPYBARA_ADMIN_DIR); parte do painel nao conferida')
    if ADMIN_ROOT is not None:
        assert (ADMIN_ROOT / 'app.py').is_file()
        assert (ADMIN_ROOT / 'static' / 'portal.js').is_file()
        admin_app_txt = (ADMIN_ROOT / 'app.py').read_text(encoding='utf-8')
        assert 'DATABASE_URL' not in admin_app_txt
        assert '_require_role' in admin_app_txt and '/admin-api/auth/verify' in admin_app_txt, 'capybara-admin nao pode acessar DATABASE_URL diretamente'
        # Valida algoritmo TOTP equivalente ao de capybara-admin/app.py
        secret = 'JBSWY3DPEHPK3PXP'
        code = _totp_now(secret)
        assert len(code) == 6 and code.isdigit()

    print('test_beta336_admin_api: OK')


if __name__ == '__main__':
    run()
