"""Ciclo 6 (front): estudos offline P1/P2, adesivos na guerra,
contratos do back (leave 409, Google fresco, sino, Bermuda
expandido), adversarial P2 (loja, presente dual, bot com PvP,
clubActionBusy) e fiacao da arte (molduras, minerais, vazios,
favicon, precache beta344, re-travado c7).

Comportamento via node extraindo funcoes reais + estrutural.
Sem servidor, sem rede, compra real desligada.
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
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
KIDS = (ROOT / "static" / "capybara-kids.js").read_text(encoding="utf-8")
ABC = (ROOT / "static" / "capybara-abc.js").read_text(encoding="utf-8")
STUDIES = (ROOT / "static" / "capybara-studies.js").read_text(
    encoding="utf-8")


def tpl_function(name, async_fn=False):
    marker = f"{'async ' if async_fn else ''}function {name}("
    start = HTML.index(marker)
    ends = [e for e in (HTML.find("\n        function ", start + 10),
                        HTML.find("\n        async function ", start + 10))
            if e != -1]
    return HTML[start:min(ends) if ends else len(HTML)]


def js_function(source, name):
    marker = f"  function {name}("
    start = source.index(marker)
    end = source.find("\n  function ", start + 10)
    return source[start:end if end != -1 else len(source)]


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
        function escapeHtml(v){return String(v ?? '').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));}
        function localizeStaticPhrase(p){return p;}
        const assert = require('assert');
"""


class Ciclo6EstudosTest(unittest.TestCase):
    def test_1_clear_apaga_kids_abc_duas_caixas(self):
        script = HELPERS + """
        const removed = [];
        function safeStorageRemove(k){ removed.push(k); }
        function safeStorageGet(){ return null; }
        global.document = { getElementById: () => ({ checked: false }) };
        global.navigator = { languages: ['pt'] };
        global.localStorage = { getItem: () => null };
        """ + tpl_function("clearUserLocalData") + """
        clearUserLocalData('Ana');
        for (const k of ['capybara-kids-v1:ana','capybara-kids-v1:Ana',
                'capybara-abc-v1:ana','capybara-abc-v1:Ana',
                'capybara-studies-v1:ana','capybara-coords-best:Ana',
                'capybara-tutorial-Ana','capybara-tutorial-progress-Ana'])
            assert(removed.includes(k), k);
        assert(!removed.some(k => k.includes('maria')));
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))

    def _kids_abc_script(self, source, kind):
        parts = ["bridge", "storageKey", "legacyStorageKey",
                 "loadProgress", "fetchWithTimeout",
                 "syncProgressToServer", "loadProgressFromServer"]
        if kind == "kids":
            parts.insert(5, "syncPayload")
        body = "\n".join(js_function(source, n) for n in parts)
        return HELPERS + f"""
        let currentUser = 'Ana';
        const store = new Map();
        const posts = [];
        let getResponder = null;
        const window = {{
          __capybaraStudyState: () => ({{ username: currentUser, language: 'pt' }}),
          localStorage: {{
            getItem: k => store.has(k) ? store.get(k) : null,
            setItem: (k, v) => store.set(k, String(v)),
            removeItem: k => store.delete(k),
          }},
          fetch: (url, opts) => {{
            if (opts && opts.method === 'POST') {{
              posts.push(JSON.parse(opts.body));
              return Promise.resolve({{ ok: true, json: async () => ({{}}) }});
            }}
            return getResponder();
          }},
          addEventListener: () => {{}},
        }};
        let progress = null;
        let state = null;
        let view = null;
        function renderMap() {{}}
        function renderIndex() {{}}
        {body}
        (async () => {{
          // migracao caixa crua -> minuscula sem perder progresso
          store.set('capybara-{kind}-v1:Ana', JSON.stringify(
            {kind == "kids" and "{done:{pawn:true},stars:{pawn:3},sound:true,memoryDone:true}" or "{done:{board:true}}"}));
          loadProgress();
          assert(store.has('capybara-{kind}-v1:ana'), 'chave minuscula');
          assert(!store.has('capybara-{kind}-v1:Ana'), 'legada apagada');
          assert.strictEqual(storageKey(), 'capybara-{kind}-v1:ana');
          // GET da conta anterior nao funde nem posta na nova
          let resolveGet;
          getResponder = () => new Promise(res => {{ resolveGet = res; }});
          loadProgressFromServer();
          currentUser = 'Bia';
          progress = {kind == "kids" and "{stars:{},done:{},sound:true,memoryDone:false}" or "{done:{}}"};
          posts.length = 0;
          resolveGet({{ ok: true, json: async () => (
            {kind == "kids" and "{kids:{done:['king'],stars:{king:3}}}" or "{abc:{done:['endgame']}}"}
          ) }});
          await new Promise(r => setTimeout(r, 20));
          assert.deepStrictEqual(progress.done, {{}}, 'nao fundiu');
          assert.strictEqual(posts.length, 0, 'nao postou');
          assert(!store.has('capybara-{kind}-v1:bia'), 'nao gravou na Bia');
          console.log('ok');
        }})().catch(e => {{ console.error(e); process.exit(1); }});
        """

    def test_2_kids_migracao_e_dono(self):
        self.assertIn("ok", run_node(self._kids_abc_script(KIDS, "kids")))

    def test_3_abc_migracao_e_dono(self):
        self.assertIn("ok", run_node(self._kids_abc_script(ABC, "abc")))

    def test_4_timeout_online_e_retry(self):
        for source, name in ((KIDS, "kids"), (ABC, "abc"),
                             (STUDIES, "studies")):
            self.assertIn("function fetchWithTimeout", source, name)
            self.assertIn("12000", source, name)
            self.assertIn("addEventListener('online'", source, name)
        self.assertIn("fetchWithTimeout('/studies/progress', {", STUDIES)
        # Ciclo 8: GET declara dono so na query (header nao-ASCII
        # quebrava o fetch); 409 nao funde.
        self.assertIn("'/studies/progress?username=' + "
                      "encodeURIComponent(username)", STUDIES)
        self.assertNotIn("X-Capybara-Owner", STUDIES)
        self.assertIn("pullRetryTimer", STUDIES)
        # ack Kids/ABC so limpa a propria chave
        self.assertIn("lastSyncedKey === key", KIDS)
        self.assertIn("lastSyncedKey === key", ABC)

    def test_5_pull_nao_arranca_e_gambito_honesto(self):
        self.assertIn("menuView.classList.contains('hidden')", STUDIES)
        self.assertIn("renderThemes();", STUDIES)
        self.assertIn("accepted: null", STUDIES)
        self.assertIn("offlineJudge", STUDIES)
        # 11 idiomas com a frase do juiz offline
        self.assertEqual(STUDIES.count("offlineJudge:"), 11)
        verdict = js_function(STUDIES, "judgeGambitAlternative")
        script = HELPERS + """
        class Chess { constructor(fen){} move(m){ return m; } fen(){ return 'x w'; } }
        function analysePosition(fen, cb){ cb(null); }
        var GAMBIT_TOLERANCE_CP = 40; var MATE_FOR_PLAYER = 90000;
        function whiteScore(r){ return 0; }
        """ + verdict + """
        judgeGambitAlternative('x w', 'e2e4', v => {
          assert.strictEqual(v.accepted, null);
          console.log('ok');
        });
        """
        self.assertIn("ok", run_node(script))


class Ciclo6GuerraTest(unittest.TestCase):
    def test_6_adesivo_guerra_front(self):
        war = tpl_function("renderClubWar")
        self.assertIn('id="sticker-btn-war"', war)
        self.assertIn('id="sticker-panel-war"', war)
        self.assertIn("absolute left-0 right-0 z-20", war)
        self.assertIn("stickerHtml(m.content, 'sm')", war)
        self.assertIn('id="club-war-messages"', war)
        self.assertIn("refreshStickerButtons();", war)
        self.assertIn("warNearBottom", war)
        self.assertIn("#sticker-panel-war { position: absolute; bottom: calc(100% + 0.5rem); }",
                      BETA_CSS)
        refresh = tpl_function("refreshStickerButtons")
        self.assertIn("'war'", refresh)
        self.assertIn("current_war?.status === 'active'", refresh)
        send = tpl_function("sendSticker")
        self.assertIn("chat === 'war'", send)
        self.assertIn("chat === 'game'", send)
        self.assertIn("/wars/${safeId(war.id)}/message", send)

    def test_7_send_sticker_war_payload_sem_sender(self):
        script = HELPERS + """
        const STICKERS = { rei: ['/x.svg', 'GG'] };
        function stickerIdOf(c){ const m=/^\\[sticker:([a-z0-9_]{1,32})\\]$/.exec(String(c??'').trim()); return m && STICKERS[m[1]] ? m[1] : ''; }
        let selectedFriend = null, activeClubId = 7, currentGameId = 'g1';
        let activeClubExtra = { current_war: { id: 9, status: 'active' } };
        let userData = { username: 'ana' };
        let sessionGeneration = 1, chatBusy = false, chatPollPending = false;
        function chatAvailable(){ return true; }
        function loadMessages(){}
        function pollGameChat(){}
        let patched = null;
        function clubPatchOrReload(url, body, data, origin){ patched = {url, body, origin}; }
        const calls = [];
        global.fetch = (url, opts) => { calls.push({url, body: JSON.parse(opts.body)});
          return Promise.resolve({ ok: true, json: async () => ({success:true}) }); };
        global.document = { getElementById: () => null };
        global.alert = () => {};
        """ + tpl_function("stickerHtml") + tpl_function("sendSticker") + """
        assert(stickerHtml('[sticker:rei]', 'sm').includes('h-10 w-10'));
        assert(stickerHtml('[sticker:rei]').includes('h-16 w-16'));
        assert.strictEqual(stickerHtml('oi', 'sm'), '');
        sendSticker('war', 'rei');
        setTimeout(() => {
          assert.strictEqual(calls.length, 1);
          assert.strictEqual(calls[0].url, '/clubs/7/wars/9/message');
          assert.deepStrictEqual(calls[0].body, { sticker: 'rei' });
          assert(patched && patched.origin.clubId === 7);
          // guerra pending nao envia
          activeClubExtra.current_war.status = 'pending';
          sendSticker('war', 'rei');
          assert.strictEqual(calls.length, 1);
          console.log('ok');
        }, 20);
        """
        self.assertIn("ok", run_node(script))


class Ciclo6ContratosTest(unittest.TestCase):
    def test_8_leave_409_abre_partida(self):
        body = tpl_function("leaveRankedQueue")
        self.assertIn("already_matched", body)
        self.assertIn("openRankedGame(data.game_id)", body)
        script = HELPERS + """
        let rankedQueueCancelled = false, rankedQueuePollInterval = 1;
        let userData = { username: 'ana' }; let sessionGeneration = 2;
        function sessionStillCurrent(u, g){ return u === 'ana' && g === 2; }
        const statusEl = { innerText: '' };
        const cancelEl = { classList: { add(){}, remove(){} } };
        global.document = { getElementById: id =>
          id === 'ranked-queue-status' ? statusEl : cancelEl };
        let opened = null;
        function openRankedGame(id){ opened = id; }
        function uiToast(){}
        global.fetch = () => Promise.resolve({ status: 409,
          json: async () => ({ code: 'already_matched', game_id: 'g9' }) });
        """ + body + """
        leaveRankedQueue(true);
        setTimeout(() => {
          assert.strictEqual(opened, 'g9');
          assert(statusEl.innerText.includes('já pareou'));
          assert.strictEqual(rankedQueueCancelled, false);
          console.log('ok');
        }, 20);
        """
        self.assertIn("ok", run_node(script))

    def test_9_google_reauth_e_sino_moeda(self):
        self.assertIn('id="btn-google-reauth-recovery"', HTML)
        self.assertIn("google_linked && !userData.google_fresh", HTML)
        self.assertIn("recovery_proof_required", HTML)
        self.assertIn("userData.google_fresh = Boolean(data.google_fresh)",
                      HTML)
        self.assertIn("gift.currency === 'pentacoins'", HTML)
        self.assertIn("gift.total != null", HTML)
        self.assertIn("${giftTotal} ${giftCurrency}", HTML)

    def test_10_bermuda_revalida_extras(self):
        self.assertIn("function revalidateClassicExtras", HTML)
        self.assertIn("revalidateClassicExtras(classicMode, username, generation)",
                      HTML)
        script = HELPERS + """
        const CLASSIC_RANK_PAGE_SIZE = 60;
        const CLASSIC_PLAYERS_PAGE_SIZE = 20;
        const classicRankRevalidate = {};
        let userData = { username: 'ana' };
        function sessionStillCurrent(){ return true; }
        function classicRankingUrl(mode, bo, bl, po, pl){
          return `/x?bo=${bo}&bl=${bl}&po=${po}&pl=${pl}`; }
        function classicRankPageState(data, limit, owner){
          return { ...data, legacy: false, _owner: owner,
            bots_next_offset: 0, players_next_offset: 0 }; }
        const bots = Array.from({length: 120}, (_, i) =>
          ({ number: i + 1, rating: 2000 - i, rank: i + 1 }));
        const classicRankCache = { blitz: { legacy: false, _owner: 'ana',
          bots, players: [], player: {}, bots_total: 711,
          players_total: 0, bots_next_offset: 120,
          players_next_offset: 0 } };
        let rendered = null;
        function renderClassicRankingData(data){ rendered = data; }
        global.fetch = url => {
          assert(url.includes('bo=60'), url);
          const fresh = Array.from({length: 60}, (_, i) =>
            ({ number: 61 + i, rating: 3000 - i, rank: 61 + i }));
          return Promise.resolve({ ok: true, json: async () => ({
            bots: fresh, players: [], player: {}, bots_total: 711,
            players_total: 0 }) });
        };
        """ + tpl_function("revalidateClassicExtras") + """
        revalidateClassicExtras('blitz', 'ana', 1);
        setTimeout(() => {
          const list = classicRankCache.blitz.bots;
          assert.strictEqual(list.length, 120);
          assert.strictEqual(list[60].rating, 3000, 'extra revalidado');
          assert.strictEqual(list[60].rank, 61);
          assert(rendered);
          console.log('ok');
        }, 20);
        """
        self.assertIn("ok", run_node(script))


class Ciclo6AdversarialTest(unittest.TestCase):
    def test_11_loja_pacotes_servidor_e_preco_idioma(self):
        body = tpl_function("loadShopPacks")
        self.assertIn("renderShopPacks(shopPacksServer)", body)
        self.assertIn("shopPacksServer = data.packs", body)
        self.assertNotIn("renderShopPacks(null)", body)
        packs = tpl_function("renderShopPacks")
        self.assertIn("localeTag()", packs)
        self.assertNotIn("NumberFormat('pt-BR'", packs)
        script = HELPERS + """
        let currentLanguage = 'en';
        function localeTag(){ return 'en-US'; }
        function formatNumberIntl(v){ return String(v); }
        const SHOP_PACKS_FALLBACK = [['camar_500','camarcoins',500,490]];
        const listEl = { innerHTML: '' };
        global.document = { getElementById: () => listEl };
        """ + packs + """
        renderShopPacks({ items: [{ id: 'x', currency: 'camarcoins',
          amount: 500, price_cents: 7990 }] });
        assert(listEl.innerHTML.includes('R$79.90'), listEl.innerHTML);
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))

    def test_12_presente_dual_escolhivel(self):
        script = HELPERS + """
        let giftCategory = 'banners';
        const shopCatalog = [['banner_rio','Rio',450],
                             ['banner_pawn','Peao',100],
                             ['banner_penta_void','Void',12]];
        const PENTA_CATALOG = [['banner_rio',5],['banner_penta_void',12]];
        const DUAL_PRICE_ITEMS = new Set(['banner_rio']);
        function isPentaItem(id){ return PENTA_CATALOG.some(([p]) => p === id); }
        function giftItemFullName(id){ return id; }
        """ + tpl_function("giftCatalogItems") + """
        const banners = giftCatalogItems();
        assert(banners.some(([id,,price,,cur]) =>
          id === 'banner_rio' && price === 450 && cur === 'camarcoins'));
        assert(!banners.some(([id]) => id === 'banner_penta_void'));
        giftCategory = 'premium';
        const premium = giftCatalogItems();
        assert(premium.some(([id,,price,,cur]) =>
          id === 'banner_rio' && price === 5 && cur === 'pentacoins'));
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))
        self.assertIn("giftSelectedCurrency === 'pentacoins'", HTML)
        self.assertIn("currency: penta ? 'pentacoins' : 'camarcoins'", HTML)

    def test_13_bot_pvp_avisa_e_clube_ocupado(self):
        body = tpl_function("createBotGameSession", async_fn=True)
        self.assertIn("partida online ativa", body)
        self.assertIn("activeGameMeta.gameType !== 'bot'", body)
        club = tpl_function("clubAction")
        self.assertIn("clubActionBusy", club)
        self.assertIn("uiToast(localizeStaticPhrase('Atualizando…'), 'warn')",
                      club)


class Ciclo6ArteTest(unittest.TestCase):
    def test_14_molduras_overlay_26(self):
        # Mescla 344: 26 molduras no cache uniforme beta344
        # (grupos antigos c8/c9/c10/c11/c12 somados).
        frames = re.findall(
            r"\.frame-(frame_[a-z_]+)::after \{ background: "
            r"url\('/static/frames/(frame_[a-z_]+)\.svg\?v=beta348'\)"
            r" center / contain no-repeat; \}",
            BETA_CSS)
        self.assertEqual(len(frames), 26)
        self.assertEqual(
            {fname for _cls, fname in frames},
            {"frame_junina", "frame_sakura", "frame_bronze",
             "frame_steel", "frame_rio", "frame_cafe",
             "frame_penta_prism", "frame_penta_void",
             "frame_penta_storm", "frame_penta_bloom",
             "frame_penta_ember", "frame_penta_aurora",
             "frame_penta_nebula", "frame_penta_ocean",
             "frame_penta_frost", "frame_penta_solar",
             "frame_oak", "frame_royal", "frame_ruby",
             "frame_emerald", "frame_sapphire", "frame_obsidian",
             "frame_crown", "frame_pantanal", "frame_carnaval",
             "frame_marble"})
        for cls, fname in frames:
            self.assertEqual(cls, fname)
            self.assertTrue((ROOT / "static" / "frames"
                             / f"{fname}.svg").exists(), fname)
        self.assertIn(".frame-wrap[class] { position: relative;", BETA_CSS)
        self.assertIn("inset: -7%", BETA_CSS)
        # sem borda/outline antigos nas regras de moldura
        for line in (HTML + BETA_CSS).splitlines():
            if ".frame-frame_" in line and "::after" not in line:
                self.assertNotIn("border:", line, line)
                self.assertNotIn("outline:", line, line)
        script = HELPERS + tpl_function("frameClassOf") \
            .replace("function frameClassOf",
                     "const FRAME_IDS_PLACEHOLDER = 0;\n        function frameClassOf", 1)
        # frameClassOf depende do Set definido antes dele no template
        start = HTML.index("const FRAME_IDS")
        end = HTML.index("function applyFrameClass")
        script = HELPERS + HTML[start:end] + """
        assert.strictEqual(frameClassOf('frame_rio'),
          'frame-wrap frame-frame_rio');
        assert.strictEqual(frameClassOf('frame_penta_void'),
          'frame-wrap frame-frame_penta_void');
        assert.strictEqual(frameClassOf('frame_lixo'), '');
        assert.strictEqual(frameClassOf('x" onload="y'), '');
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))
        # pontos fiados
        for marker in ("applyFrameClass(wrap, identity.frame)",
                       "applyFrameClass(wrap, userData.active_frame)",
                       "applyFrameClass(avatarWrap, data.active_frame)",
                       "applyFrameClass(previewWrap, isFrame ? id : '')",
                       "frameClassOf(detail.active_frame)",
                       "frameClassOf(pl.active_frame)",
                       "frameClassOf(player.active_frame)",
                       "frameClassOf(m.active_frame)",
                       "frameClassOf(id)"):
            self.assertIn(marker, HTML, marker)

    def test_15_minerais_vazios_favicon(self):
        mineral = tpl_function("mineralSvg")
        # Ciclo 9: minerais refeitos (capivara) -> c9 na URL templada
        self.assertIn("/static/minerals/mineral_${id}.svg?v=beta348",
                      mineral)
        self.assertNotIn("<polygon", mineral)
        for cat in ("super_brilhante", "brilhante", "excelente",
                    "melhor", "bom", "ok", "imprecisao", "erro",
                    "gafe", "capivara", "livro"):
            self.assertTrue((ROOT / "static" / "minerals"
                             / f"mineral_{cat}.svg").exists(), cat)
        # bN preto morto; vazios ilustrados pelo mapeamento
        self.assertNotIn("emptyStateHtml('/static/pieces/", HTML)
        for icon in ("empty_procurando", "empty_dormindo",
                     "empty_tabuleiro", "empty_caixa", "empty_amigos"):
            self.assertIn(f"/static/empty/{icon}.svg?v=beta348", HTML)
            self.assertTrue((ROOT / "static" / "empty"
                             / f"{icon}.svg").exists(), icon)
        self.assertIn("capybara-icon-small.svg?v=beta348", HTML)

    def test_16_precache_e_cache_c9_coerente(self):  # Ciclo 12: CSS/capas/10 molduras c12, penta c11, skins c10; Ciclo 9: tocados c9, kids/abc c8, beta.js c7
        self.assertIn("/static/capybara-beta.js?v=beta348", HTML)
        self.assertIn("/static/capybara-beta.css?v=beta348", HTML)
        for asset in ("capybara-kids.js", "capybara-abc.js"):
            self.assertIn(f"/static/{asset}?v=beta348", HTML, asset)
        # Ciclo 9 front: studies subiu p/ c9 (re-fatia do teto)
        self.assertIn("/static/capybara-studies.js?v=beta348", HTML)
        self.assertIn("'/static/capybara-beta.js?v=beta348'", SW)
        self.assertIn("'/static/capybara-beta.css?v=beta348'", SW)
        self.assertIn("'/static/i18n/en.js?v=beta348'", SW)
        for asset in ("capybara-kids.js", "capybara-abc.js"):
            self.assertIn(f"'/static/{asset}?v=beta348'", SW, asset)
        self.assertIn("/static/i18n/en.js?v=beta348", HTML)
        self.assertIn("beta${beta}", SW)
        self.assertIn("capybara-beta-shell-v348'", SW)
        # Ciclo 12: lista c6 de molduras esvaziou e saiu do SW
        self.assertNotIn("/static/frames/${id}.svg?v=beta339c6", SW)
        self.assertIn("/static/frames/${id}.svg?v=beta348", SW)  # Ciclo 12: 10 classicas + marble
        self.assertIn("'/static/frames/frame_junina.svg?v=beta348'", SW)
        self.assertIn("/static/frames/${id}.svg?v=beta348", SW)
        self.assertIn("/static/frames/${id}.svg?v=beta348", SW)  # Ciclo 10: 6 molduras penta refeitas
        self.assertIn("/static/frames/${id}.svg?v=beta348", SW)  # Ciclo 11: 4 restantes
        self.assertIn("/static/minerals/mineral_${id}.svg?v=beta348", SW)
        self.assertIn("/static/empty/empty_${id}.svg?v=beta348", SW)
        self.assertIn("/static/banners/${id}.svg?v=beta348", SW)  # Ciclo 15: capas refeitas
        self.assertIn("/static/skins/${skin}/wN.svg?v=beta348", SW)  # Ciclo 10: skins penta + capas refeitas; Ciclo 9: skins Sakura/BR
        self.assertIn("capybara-icon-small.svg?v=beta348", SW)
        # poda preserva Estudos baixados
        self.assertIn("capybara-studies.js", SW.split("pruneRuntimeCache")[1])


if __name__ == "__main__":
    unittest.main()
