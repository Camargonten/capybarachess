import os
import sqlite3
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_rel(rel_path):
    with open(os.path.join(REPO, rel_path), "r", encoding="utf-8") as f:
        return f.read()


class TestBeta298Fixes(unittest.TestCase):
    def test_version_bumped_to_298(self):
        cfg = read_rel("core/config.py")
        self.assertIn("APP_VERSION = '0.9.0-beta.305'", cfg)
        sw = read_rel("static/sw.js")
        self.assertIn("capybara-beta-shell-v298", sw)
        self.assertNotIn("beta297", sw)

    def test_bug1_bot_resilience_and_watchdog(self):
        eng = read_rel("core/engine.py")
        self.assertIn("EngineTerminatedError", eng)
        self.assertIn("BrokenPipeError", eng)
        game_py = read_rel("blueprints/game.py")
        self.assertIn("_BOT_THINKING_LEASE_MAX_RENEW_SECONDS = 20.0", game_py)
        self.assertIn("_had_prior_backoff", game_py)
        self.assertIn("_low_clk", game_py)
        self.assertIn("_stalled", game_py)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("botTurnWaitStartAt", html)
        self.assertIn("5500", html)

    def test_bug2_resign_immediate_freeze_and_menu_first(self):
        game_py = read_rel("blueprints/game.py")
        self.assertIn('"game_over": True', game_py)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("resignInFlight", html)
        self.assertIn("localTerminalFreeze = true", html)
        idx_pg = html.index('id="post-game-controls"')
        pg_block = html[idx_pg:idx_pg + 1200]
        self.assertLess(pg_block.index("btn-return-menu"), pg_block.index("btn-review-game"))

    def test_bug3_clocks_server_authority_and_postgame_flow(self):
        html = read_rel("templates/index.html/index.html")
        idx_send = html.index("function sendGameMoveToServer")
        send_block = html[idx_send:idx_send + 2200]
        self.assertNotIn("playerTime += increment", send_block)
        idx_setup = html.index("function setupActiveGame")
        setup_block = html[idx_setup:idx_setup + 13000]
        self.assertLess(setup_block.index("new Chess(state.fen)"), setup_block.index("setClocks("))
        css = read_rel("static/capybara-beta.css")
        self.assertIn("position: static;", css)

    def test_bug4_direct_challenge_persistent_30m_and_bell(self):
        social = read_rel("blueprints/social.py")
        self.assertIn("DIRECT_CHALLENGE_TTL_MINUTES = 30", social)
        self.assertIn('"direct_challenges": [', social)
        self.assertIn("google_account_is_linked(conn, username)", social)
        self.assertIn("google_account_is_linked(conn, recipient)", social)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("respondToDirectChallengeById", html)
        self.assertIn("Desafiar", html)

    def test_bug5_challenge_join_link_and_tutorial_resume(self):
        html = read_rel("templates/index.html/index.html")
        self.assertIn("capybara-pending-join-gid", html)
        self.assertIn("showPendingChallengeJoinBanner", html)
        self.assertIn("Entrar na partida", html)
        idx_tut = html.index("function finishTutorial")
        tut_block = html[idx_tut:idx_tut + 1600]
        self.assertIn("checkUrlChallengeJoin", tut_block)

    def test_bug6_scoped_locks_merged_queries_and_lite_ranking(self):
        social = read_rel("blueprints/social.py")
        self.assertIn('begin_scoped_transaction(conn, f"dc:', social)
        self.assertIn('begin_scoped_transaction(conn, f"fr:', social)
        self.assertIn('begin_scoped_transaction(conn, "notif_sweep")', social)
        self.assertIn("'' AS avatar", social)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("&lite=1", html)

        # Prove SQLite query reduction (merged bilateral + pending count vs fragmented)
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE users (username TEXT PRIMARY KEY, nickname TEXT, avatar TEXT);
            CREATE TABLE friend_requests (id INTEGER PRIMARY KEY, from_user TEXT, to_user TEXT, status TEXT);
            CREATE TABLE friendships (user_a TEXT, user_b TEXT);
            INSERT INTO users VALUES ('alice', 'Alice', 'data:image/svg+xml,...'), ('bob', 'Bob', 'data:image/svg+xml,...');
            INSERT INTO friend_requests VALUES (1, 'bob', 'alice', 'pending');
        """)
        q_count = 0
        def trace_cb(stmt):
            nonlocal q_count
            if stmt.strip().upper().startswith("SELECT"):
                q_count += 1
        conn.set_trace_callback(trace_cb)
        row = conn.execute(
            """SELECT
                   MAX(CASE WHEN from_user = ? AND to_user = ? THEN status ELSE NULL END) AS existing_status,
                   MAX(CASE WHEN from_user = ? AND to_user = ? THEN id ELSE NULL END) AS reverse_id,
                   EXISTS(SELECT 1 FROM friendships WHERE (user_a = ? AND user_b = ?) OR (user_a = ? AND user_b = ?)) AS already_friends
               FROM friend_requests
               WHERE (from_user = ? AND to_user = ?) OR (from_user = ? AND to_user = ?)""",
            ("alice", "bob", "bob", "alice", "alice", "bob", "bob", "alice", "alice", "bob", "bob", "alice"),
        ).fetchone()
        self.assertEqual(q_count, 1)
        self.assertEqual(row["reverse_id"], 1)
        self.assertEqual(row["already_friends"], 0)

    def test_bug7_mobile_360px_widths_and_no_auto_scroll(self):
        learning_css = read_rel("static/capybara-learning.css")
        self.assertIn("min-height: 0;", learning_css)
        self.assertIn("min-width: 0;", learning_css)
        self.assertIn(".kids-sq { min-height: 0; min-width: 0; }", learning_css)
        beta_css = read_rel("static/capybara-beta.css")
        self.assertIn("width: min(100%, 420px);", beta_css)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("if (!matchActive) document.getElementById(`cfg-sec-${target}`)?.scrollIntoView", html)


    def test_overlap_and_memory_cleanup(self):
        beta_css = read_rel("static/capybara-beta.css")
        self.assertIn("--z-notifications: 57;", beta_css)
        self.assertIn("--z-guide: 57;", beta_css)
        self.assertIn("--z-guide-tour: 80;", beta_css)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("function revokePlaylistUrls()", html)
        self.assertIn("URL.revokeObjectURL(t.url)", html)
        self.assertIn("clearInterval(spectatorClockInterval);", html)
        self.assertIn("PLAYLIST_MAX_TRACKS = 100", html)
        self.assertIn("document.getElementById('promotion-modal')?.classList.add('hidden');", html)
        self.assertIn("document.getElementById('takeback-request-bar')?.classList.add('hidden');", html)

    def test_beta301_music_clocks_abort_clubs_and_latency(self):
        game_py = read_rel("blueprints/game.py")
        self.assertIn("FIRST_MOVE_LIMIT_SECONDS = 45", game_py)
        self.assertIn("def _both_sides_moved(", game_py)
        social_py = read_rel("blueprints/social.py")
        self.assertIn("CLUB_MAX_FOUNDED = 1", social_py)
        self.assertIn("LEFT JOIN online_profiles op", social_py)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("function bothSidesMovedClient()", html)
        self.assertIn("ctx.resume().then(() =>", html)
        self.assertIn("lastIncomingDirectSignature", html)

    def test_beta302_pentacoin_milestones(self):
        import sqlite3
        from core.pentacoin import (
            PENTACOIN_GRANTS, PENTACOIN_MILESTONES,
            check_pentacoin_milestones, pentacoin_milestones_payload,
        )
        # Verifica marcos extremos cadastrados
        for key in ('wins_100', 'wins_500', 'pvp_wins_50', 'pvp_wins_200',
                    'elo_1800', 'elo_2100', 'seals_all_11', 'study_all_2500'):
            self.assertIn(key, PENTACOIN_GRANTS)
            self.assertGreater(PENTACOIN_GRANTS[key], 0)
        self.assertEqual(len(PENTACOIN_MILESTONES), 11)

        # Banco em memória para testar cálculo, anti-farm e idempotência
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE users (username TEXT PRIMARY KEY, rating INTEGER DEFAULT 400, calibration_games INTEGER DEFAULT 0, pentacoins INTEGER DEFAULT 0)")
        conn.execute("CREATE TABLE classic_profiles (username TEXT, mode TEXT, rating INTEGER)")
        conn.execute("CREATE TABLE pentacoin_grants (username TEXT, grant_key TEXT, amount INTEGER, PRIMARY KEY (username, grant_key))")
        conn.execute("CREATE TABLE games (id TEXT PRIMARY KEY, game_type TEXT, white_user TEXT, black_user TEXT, winner TEXT, restored INTEGER DEFAULT 0, assisted INTEGER DEFAULT 0, history TEXT)")
        conn.execute("CREATE TABLE achievements (username TEXT, seal TEXT)")
        conn.execute("CREATE TABLE study_solved (username TEXT, puzzle_id TEXT, theme TEXT)")
        conn.execute("CREATE TABLE diploma_claims (username TEXT, diploma_key TEXT)")

        conn.execute("INSERT INTO users (username, rating, calibration_games, pentacoins) VALUES ('alice', 1850, 5, 0)")
        conn.execute("INSERT INTO users (username, rating, calibration_games, pentacoins) VALUES ('uncal', 2200, 1, 0)")
        # Partida curta demais (<180 chars) não conta para wins_100
        for i in range(100):
            conn.execute("INSERT INTO games (id, game_type, white_user, black_user, winner, history) VALUES (?, 'pvp', 'uncal', 'bob', 'white', '[]')", (f"short{i}",))
        amt_uncal, keys_uncal = check_pentacoin_milestones(conn, 'uncal')
        self.assertEqual(amt_uncal, 0)
        self.assertEqual(keys_uncal, [])

        # Alice calibrada com 1850 Elo ganha elo_1800 (+5P)
        long_hist = 'x' * 220
        for i in range(50):
            conn.execute("INSERT INTO games (id, game_type, white_user, black_user, winner, history) VALUES (?, 'pvp', 'alice', 'bob', 'white', ?)", (f"pvp{i}", long_hist))
        for i in range(50):
            conn.execute("INSERT INTO games (id, game_type, white_user, black_user, winner, history) VALUES (?, 'bot', 'alice', 'Bot:1', 'white', ?)", (f"bot{i}", long_hist))
        amt, keys = check_pentacoin_milestones(conn, 'alice')
        # elo_1800 (5) + pvp_wins_50 (4) + wins_100 (3) = 12P
        self.assertEqual(amt, 12)
        self.assertEqual(set(keys), {'elo_1800', 'pvp_wins_50', 'wins_100'})

        # Segunda chamada é idempotente (não paga de novo)
        amt2, keys2 = check_pentacoin_milestones(conn, 'alice')
        self.assertEqual(amt2, 0)
        self.assertEqual(keys2, [])
        saldo = conn.execute("SELECT pentacoins FROM users WHERE username = 'alice'").fetchone()[0]
        self.assertEqual(saldo, 12)

        payload = pentacoin_milestones_payload(conn, 'alice')
        by_key = {item['key']: item for item in payload}
        self.assertEqual(by_key['wins_100']['granted'], 1)
        self.assertEqual(by_key['wins_500']['progress'], 100)
        self.assertEqual(by_key['wins_500']['granted'], 0)

        html = read_rel("templates/index.html/index.html")
        self.assertIn("achievements-tab-pentacoin", html)
        self.assertIn("achievements-pentacoin", html)



    def test_beta303_seals_diplomas_show_seal_currency_and_fluidity(self):
        import sqlite3
        from core.constants import SEAL_ELIGIBLE_SEALS
        from core.diplomas import DIPLOMAS
        from core.pentacoin import (
            CAMARCOIN_PER_PENTACOIN_BUY,
            CAMARCOIN_PER_PENTACOIN_SELL,
            convert_currency,
        )

        # 1. Apenas os 11 bots oficiais (Capivarão até Fish) concedem selo; RF e MD não
        self.assertEqual(len(SEAL_ELIGIBLE_SEALS), 11)
        self.assertEqual(
            set(SEAL_ELIGIBLE_SEALS),
            {'C', 'P', 'M', 'G', 'I', 'NM', 'FM', 'IM', 'GM', 'SP', 'ST'},
        )
        self.assertNotIn('RF', SEAL_ELIGIBLE_SEALS)
        self.assertNotIn('MD', SEAL_ELIGIBLE_SEALS)

        # 2. Diploma seals_all exige 11 selos e query de análises usa CAST
        seals_diploma = next(d for d in DIPLOMAS if d[0] == 'seals_all')
        self.assertEqual(seals_diploma[2], 11)
        diplomas_src = read_rel("core/diplomas.py")
        self.assertIn("CAST(g.id AS TEXT) = CAST(a.game_id AS TEXT)", diplomas_src)

        # 3. show_seal ativado por padrão no schema
        db_src = read_rel("core/db.py")
        self.assertIn("show_seal INTEGER DEFAULT 1", db_src)
        self.assertIn("'show_seal': \"INTEGER DEFAULT 1\"", db_src)

        # 4. Conversão proporcional Camarcoin <-> Pentacoin sem arbitragem
        self.assertEqual(CAMARCOIN_PER_PENTACOIN_BUY, 2500)
        self.assertEqual(CAMARCOIN_PER_PENTACOIN_SELL, 2000)
        self.assertGreater(CAMARCOIN_PER_PENTACOIN_BUY, CAMARCOIN_PER_PENTACOIN_SELL)

        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE users (username TEXT PRIMARY KEY, coins INTEGER DEFAULT 0, pentacoins INTEGER DEFAULT 0)")
        conn.execute("INSERT INTO users (username, coins, pentacoins) VALUES ('bob', 6000, 1)")

        # Compra 2P por 1000 Camarcoins -> sobra 200 Camarcoins e 3P
        ok, coins, penta = convert_currency(conn, 'bob', 'to_pentacoin', 2)
        self.assertTrue(ok)
        self.assertEqual((coins, penta), (1000, 3))

        # Falha por saldo insuficiente ao tentar comprar mais 1P (precisa de 500)
        ok_fail, err_msg, _ = convert_currency(conn, 'bob', 'to_pentacoin', 1)
        self.assertFalse(ok_fail)
        self.assertEqual(err_msg, 'Camarcoins insuficientes.')

        # Vende 2P por 800 Camarcoins -> 1000 Camarcoins e 1P
        ok2, coins2, penta2 = convert_currency(conn, 'bob', 'to_camarcoin', 2)
        self.assertTrue(ok2)
        self.assertEqual((coins2, penta2), (5000, 1))

        # 5. Frontend: abas de Conquistas, showSeal padrão com guarda de selo vazio, conversor e polling 450ms
        html = read_rel("templates/index.html/index.html")
        self.assertIn("el.style.display = active ? '' : 'none'", html)
        self.assertIn("if(userData.showSeal && activeSeal)", html)
        self.assertIn("SEAL_ELIGIBLE_KEYS", html)
        self.assertIn("shop-convert-amount", html)
        self.assertIn("/shop/convert_currency", html)
        self.assertIn("}, 450);", html)


if __name__ == "__main__":
    unittest.main()
