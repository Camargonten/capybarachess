import os
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_rel(rel_path):
    with open(os.path.join(REPO, rel_path), "r", encoding="utf-8") as f:
        return f.read()


class TestBeta305Fixes(unittest.TestCase):
    def test_version_and_docs_present(self):
        cfg = read_rel("core/config.py")
        self.assertIn("APP_VERSION = '0.9.0-beta.305'", cfg)
        docs = read_rel("docs/REQUISITOS_BETA305.md")
        self.assertIn("REQ-305-01", docs)
        self.assertIn("REQ-305-06", docs)
        self.assertIn("[x]", docs)

    def test_bot_game_stale_cleanup_and_session_creation(self):
        game_py = read_rel("blueprints/game.py")
        self.assertIn("_cleanup_stale_bot_games", game_py)
        html = read_rel("templates/index.html/index.html")
        self.assertIn("?v=beta305", html)
        idx_bot = html.index("function createBotGameSession")
        bot_block = html[idx_bot:idx_bot + 4200]
        self.assertIn("credentials: 'same-origin'", bot_block)
        self.assertIn("btn-start-bot", bot_block)
        self.assertIn("uiToast", bot_block)

    def test_shop_equip_and_preview_fixes(self):
        user_py = read_rel("blueprints/user.py")
        idx_eq = user_py.index("def profile_equip")
        eq_block = user_py[idx_eq:idx_eq + 3000]
        self.assertNotIn("COALESCE(CAST(inventory AS TEXT)", eq_block)

        html = read_rel("templates/index.html/index.html")
        self.assertIn("id=\"shop-preview-skin-inline\"", html)
        idx_equip_js = html.index("function equipItem")
        equip_block = html[idx_equip_js:idx_equip_js + 1500]
        self.assertIn("previewShopItem(selectedShopItem)", equip_block)
        self.assertIn("updateLobbyUI()", equip_block)
        self.assertIn("playEffect('equip')", equip_block)

    def test_music_stops_on_background_and_freeze(self):
        html = read_rel("templates/index.html/index.html")
        idx_bg = html.index("function pauseMusicForBackground")
        bg_block = html[idx_bg:idx_bg + 1200]
        self.assertIn("stopPlaylistWebFallback()", bg_block)
        self.assertIn("audioContext.suspend()", bg_block)
        self.assertIn("addEventListener('freeze'", html)

    def test_papyrus_diplomas_glass_vitrine_3d_and_sfx(self):
        css = read_rel("static/capybara-custom.css")
        for cls in [
            ".diploma-papyrus",
            ".papyrus-comum",
            ".papyrus-raro",
            ".papyrus-epico",
            ".papyrus-lendario",
            ".papyrus-locked",
            ".glass-vitrine-case",
            ".glass-vitrine-sheen",
            ".vitrine-slot-lit",
            ".vitrine-slot-locked",
            ".vitrine-shadow-silhouette",
            ".card-3d",
            ".btn-3d",
        ]:
            self.assertIn(cls, css)

        html = read_rel("templates/index.html/index.html")
        self.assertIn("function papyrusDiplomaHtml", html)
        self.assertIn("glass-vitrine-case", html)
        self.assertIn("Bloqueado na sombra", html)
        for sfx in ["'coin'", "'diploma'", "'equip'", "'showcase'", "'tab'", "'error'"]:
            self.assertIn(sfx, html)


if __name__ == "__main__":
    unittest.main()
