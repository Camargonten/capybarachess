"""Ciclo 5 (front): itens 1-10 da implementacao front.

Comportamento via node extraindo funcoes reais do template
(Bermuda merge, records de clube, limpeza de estudos, fila com
confirmacao, trava de recuperacao, presente premium) + estatico
(pentacoin no login, suites (a), prints P1, bump beta344).
Sem servidor, sem rede.
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
BETA_CSS = (ROOT / "static" / "capybara-beta.css").read_text(
    encoding="utf-8")
BETA_JS = (ROOT / "static" / "capybara-beta.js").read_text(
    encoding="utf-8")
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")


def function_body(name, async_fn=False):
    marker = f"{'async ' if async_fn else ''}function {name}("
    start = HTML.index(marker)
    ends = [e for e in (HTML.find("\n        function ", start + 10),
                        HTML.find("\n        async function ", start + 10))
            if e != -1]
    return HTML[start:min(ends) if ends else len(HTML)]


def run_node(script):
    result = subprocess.run(["node", "-e", script],
                            capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise AssertionError(
            f"node falhou:\n{result.stdout}\n{result.stderr}")
    return result.stdout


HELPERS = """
        function safeId(v){const n=Number(v);return Number.isSafeInteger(n)&&n>0?n:0;}
        function safeNum(v){const n=Number(v);return Number.isFinite(n)?n:0;}
        function safeArray(v){return Array.isArray(v)?v.filter(x=>x&&typeof x==='object'):[];}
        let sessionGeneration = 0;
        const assert = require('assert');
"""


class Ciclo5FrontTest(unittest.TestCase):
    def test_1_pentacoin_login_e_reset(self):
        self.assertIn("userData.pentacoins = safeNum(data.pentacoins)",
                      function_body("completeLogin"))
        self.assertIn("coins: 100, pentacoins: 0", HTML)  # inicial
        self.assertIn("coins: 100, pentacoins: 0, seal:", HTML)  # logout

    def test_2_estudos_limpeza_minuscula_e_excluir(self):
        script = HELPERS + """
        const removed = [];
        function safeStorageRemove(k){ removed.push(k); }
        """ + function_body("clearUserLocalData").split(
                "\n        let soundEnabled")[0] + """
        clearUserLocalData('AnaMaria');
        assert.ok(removed.includes('capybara-studies-v1:anamaria'));
        assert.ok(removed.includes('capybara-studies-v1:AnaMaria'));
        console.log('estudos ok');
        """
        self.assertIn("estudos ok", run_node(script))
        body = function_body("deleteMyAccount", async_fn=True)
        self.assertIn("clearUserLocalData(owner)", body)  # Ciclo 16: dono capturado
        self.assertIn("clearUserLocalData(userData.username)",
                      function_body("logout", async_fn=True))

    def test_3_suites_a_hash_e_zindex(self):
        self.assertEqual(HTML.count("authMeUrl()"), 4)
        self.assertEqual(HTML.count("fetch('/auth/me'"), 1)
        self.assertIn("--z-ban-notice: 99999;", BETA_CSS)
        self.assertIn("z-index:var(--z-ban-notice)", HTML)
        self.assertNotIn("z-index:99999", HTML)

    def test_4_clubes_records_e_limpeza_tutorial(self):
        script = HELPERS + """
        let userData = { username: 'bob', display_name: 'Bob',
            coins: 0, active_banner: '' };
        let activeClubId = 1;
        function uiToast() {}
        function localizeStaticPhrase(s) { return s; }
        function updateLobbyUI() {}
        let activeClubPayload = { club: { id: 1, member_count: 2 },
            members: [{ username: 'ana', role: 'leader' },
                { username: 'bob', role: 'member' }],
            join_requests: [{ username: 'novo', display_name: 'Novo' }],
            messages: [],
            extra: { feed: [], top_contributors: [],
                internal_ranking: [], study_ranking: [],
                hall_of_fame: [], bans: [], missions: [],
                members_stats: [{ username: 'bob', contribution: 0,
                    donated: 0, checkins: 0 }],
                records: { top_donor: 'ana',
                    top_donor_display_name: 'Ana',
                    most_checkins: 'ana', average_rating: 700,
                    best_rating: 900 } } };
        """ + function_body("applyClubActionPatch") + """
        const origin = { clubId: 1, username: 'bob', generation: 0 };
        const extra = activeClubPayload.extra;
        // doar: parcial do back troca o top_donor
        assert.strictEqual(applyClubActionPatch('/clubs/1/donate',
            { amount: 500000 }, { success: true, coins: 1,
                donated: 5000, contribution: 51,
                records: { top_donor: 'bob',
                    top_donor_display_name: 'Bob' } }, origin), true);
        assert.strictEqual(extra.records.top_donor, 'bob');
        assert.strictEqual(extra.records.average_rating, 700);
        // check-in: most_checkins; tipo errado ignorado campo a campo
        applyClubActionPatch('/clubs/1/checkin', {},
            { success: true, checkins: 4, xp: 1,
                records: { most_checkins: 'bob',
                    best_rating: 'lixo', top_donor: 42 } }, origin);
        assert.strictEqual(extra.records.most_checkins, 'bob');
        assert.strictEqual(extra.records.best_rating, 900);
        assert.strictEqual(extra.records.top_donor, 'bob');
        // back velho sem records: nao quebra nem apaga
        applyClubActionPatch('/clubs/1/donate', { amount: 100 },
            { success: true, coins: 1, donated: 5100 }, origin);
        assert.strictEqual(extra.records.top_donor, 'bob');
        // kick: completo volta ao anterior + media nova
        applyClubActionPatch('/clubs/1/members/kick',
            { username: 'bob' }, { success: true, banned: false,
                username: 'bob', member_count: 1,
                records: { top_donor: 'ana', average_rating: 900,
                    best_rating: 900 } }, origin);
        assert.strictEqual(extra.records.top_donor, 'ana');
        assert.strictEqual(extra.records.average_rating, 900);
        // aprovar: media/best sobem
        applyClubActionPatch('/clubs/1/join_requests/respond',
            { username: 'novo', accept: true },
            { success: true, member_count: 2, username: 'novo',
                accepted: true,
                member: { username: 'novo', role: 'member' },
                member_stats: { username: 'novo', contribution: 0 },
                records: { average_rating: 1450, best_rating: 2000 } },
            origin);
        assert.strictEqual(extra.records.average_rating, 1450);
        assert.strictEqual(extra.records.best_rating, 2000);
        console.log('records ok');
        """
        self.assertIn("records ok", run_node(script))
        self.assertNotIn("tutorial-screen", BETA_JS)
        self.assertIn("classList.toggle('beta-no-nav', inAuth);", BETA_JS)
        self.assertNotIn("openTutorialDestination", HTML)

    def test_5_fila_confirma_e_nao_reentra(self):
        script = HELPERS + """
        let userData = { username: 'ana' };
        let matchActive = true, spectatorMode = false;
        let activeGameMeta = { gameType: 'pvp' };
        let preMatchTimeControl = '180,2';
        let rankedQueuePollInterval = null;
        let rankedJoinInFlight = false;
        let rankedJoinInFlightGeneration = -1;  // Ciclo 15
        function sessionStillCurrent(u, g) {
            return userData.username === u && sessionGeneration === g; }
        let confirmAnswer = false, confirmCalls = 0, joins = [];
        function requireGoogleForOnline() { return true; }
        function localizeStaticPhrase(s) { return s; }
        async function uiConfirm() { confirmCalls++; return confirmAnswer; }
        function pollRankedQueue() {}
        function openRankedGame() {}
        const els = {};
        global.document = { getElementById: id => els[id] ||= {
            innerText: '', value: '0',
            classList: { add() {}, remove() {} } } };
        global.fetch = async (url, opts) => {
            joins.push(JSON.parse(opts.body));
            return { ok: true, status: 200,
                json: async () => ({ status: 'waiting', rating: 400 }) };
        };
        """ + function_body("joinRankedQueue", async_fn=True) + """
        (async () => {
            // PvP ativo + recusar: nenhum join sai
            assert.strictEqual(await joinRankedQueue(), false);
            assert.strictEqual(joins.length, 0);
            assert.strictEqual(confirmCalls, 1);
            // PvP ativo + confirmar: join com consentimento
            confirmAnswer = true;
            assert.strictEqual(await joinRankedQueue(), true);
            assert.strictEqual(joins.length, 1);
            assert.strictEqual(joins[0].confirm_resign_active_pvp, true);
            clearInterval(rankedQueuePollInterval);
            console.log('fila ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("fila ok", run_node(script))
        self.assertIn("uiToast(localizeStaticPhrase("
                      "'Você saiu da fila ranqueada.'))", HTML)
        pagehide = HTML[HTML.index("window.addEventListener('pagehide', () => {\n            if (!rankedQueuePollInterval)"):]
        self.assertIn("rankedQueueCancelled = true", pagehide[:600])
        self.assertIn("clearInterval(rankedQueuePollInterval)",
                      pagehide[:600])

    def test_6_recuperacao_trava_e_confirmacao(self):
        body = function_body("generateRecoveryCode", async_fn=True)
        self.assertIn("if (recoveryCodeInFlight && "
                      "recoveryCodeBusyGeneration === generation) return;",
                      body)  # Ciclo 16: busy por geracao
        self.assertIn("invalida o código anterior", body)
        self.assertIn('id="btn-revoke-recovery"', HTML)
        self.assertIn("const busy = recoveryCodeInFlight && "
                      "recoveryCodeBusyGeneration === sessionGeneration",
                      HTML)  # Ciclo 16: busy da conta anterior nao trava
        self.assertIn("rev.disabled = busy || !recoveryCodeExists", HTML)

    def test_7_presente_moeda_e_nome_completo(self):
        body = function_body("sendGift", async_fn=True)
        self.assertIn("por {total} Pentacoin?", body)
        self.assertIn("por {total} Camarcoins?", body)
        self.assertIn("currency: penta ? 'pentacoins' : 'camarcoins'",
                      body)
        self.assertIn("giftItemFullName", body)
        script = HELPERS + """
        const shopCatalog = [['skin_rio', 'Pecas Rio da Capivara', 540]];
        function localizeStaticPhrase(s) { return s; }
        function pentaItemName(id) { return 'truncado'; }
        """ + function_body("giftItemFullName") + """
        assert.strictEqual(giftItemFullName('skin_rio'),
            'Pecas Rio da Capivara');
        assert.strictEqual(giftItemFullName('skin_penta_void'),
            'truncado');
        console.log('presente ok');
        """
        self.assertIn("presente ok", run_node(script))

    def test_8_bermuda_merge_e_mostrar_mais(self):
        script = HELPERS + function_body("mergeClassicRankPage") + """
        const cached = { bots: Array.from({length: 120}, (_, i) =>
                ({ number: i + 1, rating: 2000 - i, rank: i + 1 })),
            players: [], bots_next_offset: 120,
            players_next_offset: 0, bots_total: 700 };
        const fresh = { bots: [{ number: 999, rating: 2100, rank: 1 },
                ...Array.from({length: 59}, (_, i) =>
                    ({ number: i + 1, rating: 2000 - i, rank: i + 2 }))],
            players: [], bots_next_offset: 60,
            players_next_offset: 0, bots_total: 700 };
        const m = mergeClassicRankPage(cached, fresh);
        assert.strictEqual(m.bots.length, 120);
        assert.strictEqual(new Set(m.bots.map(b => b.number)).size, 120);
        assert.strictEqual(m.bots[0].number, 999);
        assert.notStrictEqual(m.bots[60].number, 60);
        assert.strictEqual(m.bots[60].rank, 61);
        assert.strictEqual(m.bots_next_offset, 120);
        console.log('bermuda ok');
        """
        self.assertIn("bermuda ok", run_node(script))
        body = function_body("loadMoreClassicRanking")
        self.assertIn("merged.bots_next_offset = page.bots.length", body)
        self.assertNotIn(": page.bots_total;\n                        } else",
                         body.replace("page.bots.length", "X", 1)
                         if False else body.split("page.bots.length")[0])

    def test_9_prints_p1(self):
        # partida desktop: grade 2 colunas + quebra de texto
        self.assertIn("#in-game-controls { display: grid;", BETA_CSS)
        self.assertIn("white-space: normal;", BETA_CSS)
        # tutorial passo 4 nao nasce rolado + selects min-w-0
        self.assertIn("areaTopVisible", HTML)
        self.assertIn('id="ranked-min-offset"', HTML)
        self.assertRegex(HTML, r'id="ranked-min-offset"[^>]*min-w-0')
        # preco duplo: alternativa, isolado LTR
        self.assertIn('dir="ltr"', HTML)
        self.assertIn("localizeStaticPhrase('ou')", HTML)
        # checkboxes acessibilidade 44px
        labels = re.findall(
            r'<label class="flex min-h-\[44px\][^"]*">\s*'
            r'<input type="checkbox" id="(?:toggle-|cfg-toggle-)',
            HTML)
        self.assertGreaterEqual(len(labels), 10)
        # glifos de xadrez fora dos pontos apontados
        for glyph in ("♟", "♘", "♛", "pieceGlyphs"):
            self.assertNotIn(glyph, HTML, glyph)
        self.assertIn("skinPieceFallback", HTML)
        # sair/trocar neutro, Google so com vinculo
        self.assertIn("googleAuthEnabled && userData.google_linked",
                      HTML)
        self.assertIn("googleAuthEnabled && data.google_linked", HTML)
        # clubes: Explorar uma vez so
        self.assertEqual(HTML.count(">Explorar</button>"), 1)
        # missoes
        self.assertNotIn("Missões Offline", HTML)
        self.assertIn("bg-amber-400", HTML.split('id="btn-claim-all"')[1][:300])
        # placeholder senha curto + regra sob o campo
        self.assertIn("'Senha', '#01 ou nick exato'", HTML)
        self.assertIn('id="auth-password-rule"', HTML)
        # adesivos sem truncar
        self.assertIn("break-words text-center text-xs leading-tight",
                      HTML)
        # arte: outline valido, sem clip-path no avatar
        self.assertNotIn("outline: 3px wavy", BETA_CSS)
        frost = [ln for ln in BETA_CSS.splitlines()
                 if "frame_penta_frost" in ln][0]
        self.assertNotIn("clip-path:", frost)

    def test_10_cache_beta344_sem_subir_versao(self):  # Ciclo 12: so CSS c11->c12; Ciclo 9 bump CSS/i18n/studies (beta.js segue c7)
        self.assertIn("/static/capybara-beta.js?v=beta348", HTML)
        for asset in ("capybara-beta.css",):
            self.assertIn(f"/static/{asset}?v=beta348", HTML, asset)
        # Ciclo 9 front: studies subiu p/ c9 (re-fatia do teto)
        self.assertIn("/static/capybara-studies.js?v=beta348", HTML)
        self.assertIn("/static/i18n/en.js?v=beta348", HTML)
        self.assertIn("'.js?v=beta348'", HTML)
        self.assertIn("'/static/capybara-beta.js?v=beta348'", SW)
        self.assertIn("'/static/capybara-beta.css?v=beta348'", SW)
        self.assertIn("'/static/i18n/en.js?v=beta348'", SW)
        self.assertIn("beta${beta}", SW)
        self.assertIn("capybara-beta-shell-v348'", SW)
        self.assertNotIn("beta339", HTML)  # mescla: sem pin antigo


if __name__ == "__main__":
    unittest.main()
