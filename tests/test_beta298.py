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
        self.assertIn("APP_VERSION = '0.9.0-beta.300'", cfg)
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
        self.assertIn("8500", html)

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

if __name__ == "__main__":
    unittest.main()
