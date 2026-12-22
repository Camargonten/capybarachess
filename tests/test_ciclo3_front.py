"""Ciclo 3 (front): checks estaticos dos itens provados nos relatorios
ciclo3-adversarial (P4/P9/P16), ciclo3-caca-nova (1,3,4,5,6,7,P3) e
ciclo3-prints (P1/P2). Sem servidor: le o template, o CSS e os i18n.
"""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "capybara-beta.css").read_text(encoding="utf-8")
LANGS = ["en", "es", "fr", "ru", "de", "hi", "zh", "uk", "tr", "ar"]


def function_body(name):
    start = HTML.index(f"function {name}(")
    nxt = HTML.find("\n        function ", start + 10)
    nxt_async = HTML.find("\n        async function ", start + 10)
    ends = [e for e in (nxt, nxt_async) if e != -1]
    return HTML[start:min(ends) if ends else len(HTML)]


class Ciclo3FrontTest(unittest.TestCase):
    def test_recovery_some_no_logout_e_troca(self):
        logout = function_body("logout")
        self.assertIn("clearRecoverySecrets()", logout)
        self.assertIn("updateRecoveryCodeStatus(null)", logout)
        helper = function_body("clearRecoverySecrets")
        for field in ("recovery-current-password", "recovery-code",
                      "recovery-new-password"):
            self.assertIn(field, helper)
        self.assertIn("dismissRecoveryCode()", helper)
        # login de outra conta tambem limpa antes do status novo
        self.assertIn("clearRecoverySecrets()", function_body("completeLogin"))
        # reset com sucesso limpa antes do reload
        self.assertIn("clearRecoverySecrets()", function_body("submitRecoveryReset"))

    def test_preferencias_sem_username_e_com_aviso(self):
        self.assertNotIn("postProfileSettings({ username:", HTML)
        for field in ("colorblind_mode", "skip_animation",
                      "confirm_moves"):
            self.assertIn(f"postProfileSettings({{ {field}", HTML)
        body = function_body("postProfileSettings")
        self.assertIn("delete clean.username", body)
        self.assertIn("if (!res.ok) throw", body)
        self.assertIn("Não foi possível salvar a preferência", body)

    def test_presente_administracao_feedback_real(self):
        self.assertNotIn("showToast", HTML)
        self.assertNotIn("refreshAccountSummary", HTML)
        body = function_body("claimAdminGift")
        self.assertIn("uiToast(localizeStaticPhrase('Presente resgatado com sucesso!')", body)
        self.assertIn("'error'", body)
        self.assertIn("updateLobbyUI()", body)
        self.assertIn("fetch(authMeUrl()", body)  # Ciclo 5: resgate com hash do avatar

    def test_historico_mostrar_mais_offset(self):
        self.assertIn("loadMoreProfileHistory", HTML)
        self.assertIn("?offset=${offset}", HTML)
        self.assertIn("profileHistoryOffset = data.history.length", HTML)
        self.assertIn("data.history.length >= 25", HTML)
        self.assertIn("rows.length < 25", HTML)

    def test_adesivos_grade_mobile(self):
        self.assertIn('#friends-screen .grid[id^="sticker-panel-"]', CSS)
        self.assertIn("grid-template-columns: repeat(4, minmax(0, 1fr))", CSS)
        self.assertIn("overflow-y: auto", CSS)

    def test_esqueci_senha_rola(self):
        body = function_body("toggleRecoveryPanel")
        self.assertIn("scrollIntoView({ block: 'nearest'", body)
        self.assertIn('id="auth-forgot" type="button" aria-expanded="false"', HTML)

    def test_ranking_busca_sem_corte(self):
        self.assertIn('id="rank-search-input"', HTML)
        trecho = HTML[HTML.index('id="rank-search-input"'):][:600]
        self.assertIn("min-w-0 flex-1", trecho)
        self.assertIn("shrink-0 whitespace-nowrap", trecho)

    def test_tutorial_passo2_capivarao_e_sem_rolagem_a_toa(self):
        self.assertIn('#bot-list .bot-card[data-bot-index="0"]', HTML)
        self.assertIn('data-bot-index="${index}"', HTML)
        body = function_body("positionGuideCapy")
        self.assertIn("partlyVisible", body)
        self.assertIn("visibleBottom", body)

    def test_contraste_emerald_sky_orange(self):
        for trecho in ("button.bg-emerald-600", "#047857", "#065f46",
                       "button.bg-sky-600", "#0369a1", "#075985",
                       "button.bg-orange-600", "#c2410c", "#9a3412"):
            self.assertIn(trecho, CSS)
        # branco sobre os tons escolhidos >= 4,5:1
        def contraste(hexcor):
            rgb = [int(hexcor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
                   for c in rgb]
            lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
            return 1.05 / (lum + 0.05)
        for cor in ("#047857", "#065f46", "#0369a1", "#075985",
                    "#c2410c", "#9a3412"):
            self.assertGreaterEqual(contraste(cor), 4.5, cor)

    def test_restaurar_preferencias_completo(self):
        body = function_body("resetLocalPreferences")
        for chave in ("capybara-animations",):
            self.assertIn(chave, body)
        # Rodada 350: chaves de musica limpas no boot, nao no restaurar.
        self.assertNotIn("capybara-music", body)
        self.assertIn("capybara-playlist-names", HTML)

    def test_acessibilidade_foco_aria(self):
        self.assertIn('id="notifications-panel" role="dialog" tabindex="-1"', HTML)
        self.assertIn("panel.focus({ preventScroll: true })", HTML)
        self.assertIn("toggle.focus({ preventScroll: true })", HTML)
        self.assertIn('id="review-menu-toggle"', HTML)
        self.assertIn('aria-expanded="false" aria-controls="review-menu"', HTML)
        self.assertIn("toggleReviewMenu(false)", HTML)
        self.assertIn("button.setAttribute('aria-current', 'true')", HTML)

    def test_logout_falho_nao_queima_geracao_nem_fila(self):
        body = function_body("logout")
        # leave aguardado antes do logout; geracao so depois do ok
        self.assertLess(body.index("ranked/leave"), body.index("fetch('/logout'"))
        self.assertLess(body.index("if (!_logoutRes || !_logoutRes.ok)"),
                        body.index("sessionGeneration++"))
        self.assertIn("joinRankedQueue()", body)  # logout falho volta p/ fila

    def test_skin_sem_localstorage_morto(self):
        self.assertNotIn("localStorage.setItem('capybara-opponent-skin'", HTML)
        self.assertIn("localStorage.removeItem('capybara-opponent-skin')", HTML)

    def test_i18n_frases_do_ciclo3_nos_10_idiomas(self):
        frases = ["Mostrar mais", "Presente resgatado com sucesso!",
                  "Capas", "Molduras", "Peças", "Reportar Bug",
                  "Pesquisar", "Senha atual", "Entrar com outra conta",
                  "Sair / trocar de conta", "Presente da Administração:",
                  "Não foi possível salvar a preferência. Tente de novo."]
        for lang in LANGS:
            texto = (ROOT / "static" / "i18n" / f"{lang}.js").read_text(encoding="utf-8")
            for frase in frases:
                chave = json.dumps(frase, ensure_ascii=False)
                self.assertRegex(texto, re.escape(chave) + r"\s*:",
                                 f"{lang} sem {frase!r}")


if __name__ == "__main__":
    unittest.main()
