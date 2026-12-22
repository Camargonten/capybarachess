"""Ciclo 7 (front): Estudos/Kids/ABC multi-aba (dono declarado,
409, reler-e-fundir, listener, anti-ressurreicao), adversarial
(DM/cache entre contas, Coletar tudo com resumo, pentacoin na tela,
pagehide 409, pacotes com retry) e fiacao da arte c7 + icones.

Comportamento via node extraindo funcoes reais + estrutural.
Sem servidor, sem rede, compra real desligada.
"""
import json
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
STUDIES = (ROOT / "static" / "capybara-studies.js").read_text(
    encoding="utf-8")
KIDS = (ROOT / "static" / "capybara-kids.js").read_text(encoding="utf-8")
ABC = (ROOT / "static" / "capybara-abc.js").read_text(encoding="utf-8")
BETA_JS = (ROOT / "static" / "capybara-beta.js").read_text(encoding="utf-8")
BETA_CSS = (ROOT / "static" / "capybara-beta.css").read_text(encoding="utf-8")
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")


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
        function translateFeaturePhrase(p, vars){
          return p.replace(/\\{(\\w+)\\}/g, (m,k)=>String(vars[k] ?? m));}
        const assert = require('assert');
"""


class Ciclo7EstudosTest(unittest.TestCase):
    def _studies_script(self, extra):
        parts = ["safeIndex", "safeSeconds", "safeAttempts",
                 "sanitizeState", "readDiskState", "mergeDiskState",
                 "loadState", "saveState", "convergeFromDisk",
                 "noteSessionMismatch", "isSessionMismatch",
                 "fetchWithTimeout", "buildStudyBatches",
                 "syncStudyProgress", "runStudySync", "pullStudyProgress"]
        body = "\n".join(js_function(STUDIES, n) for n in parts)
        return HELPERS + """
        let currentUser = 'Ana';
        let mismatchNotices = 0;
        const store = new Map();
        global.localStorage = {
          getItem: k => store.has(k) ? store.get(k) : null,
          setItem: (k,v) => store.set(k, String(v)),
          removeItem: k => store.delete(k),
        };
        const THEMES = ['attack','mate'];
        let state = null, stateKey = '', stateOwner = '';
        let stateDiskExisted = false, stateDeletedOwner = '';
        let sessionMismatchFor = '', currentTheme = 'attack';
        let currentPuzzle = null;
        let syncTimer = null, pullRetryTimer = null;
        let confirmed = {user:'', solved:{}, gambit:{}, fast:{}};
        let seededForUser = '', pulledForUser = '';
        let pullInFlight = null, pullInFlightUser = '';
        let lastPullFailAt = 0, lastPullFailUser = '';
        let syncInFlight = false, syncInFlightUser = '', syncDirty = false;
        function appState(){ return {username: currentUser, language:'pt',
          onSessionMismatch: () => { mismatchNotices++; }}; }
        function $(id){ return null; }
        function showMenu(){} function renderThemes(){}
        function solvedCount(){ return 0; } function puzzlesFor(){ return []; }
        """ + body + extra

    def test_1_estudos_fusao_e_anti_ressurreicao(self):
        script = self._studies_script("""
        store.set('capybara-studies-v1:ana', JSON.stringify({
          solved:{p1:true,p2:true}, revealed:{}, elapsedById:{p1:10,p2:20},
          attemptsById:{p2:3}, indexByTheme:{attack:5}, gambitIndexById:{},
          gambitSolved:{}, gambitLessonDone:{}, gambitRevealed:{}, theme:'attack'}));
        loadState();
        // outra aba avancou no disco; esta aba tem memoria velha
        const disk = JSON.parse(store.get('capybara-studies-v1:ana'));
        disk.solved.p9 = true; disk.solved.p3 = true;
        disk.elapsedById.p4 = 30; disk.attemptsById.p4 = 7;
        disk.indexByTheme.attack = 7;
        store.set('capybara-studies-v1:ana', JSON.stringify(disk));
        state.solved.p4 = true; state.revealed.p3 = true;
        state.elapsedById.p4 = 12; state.attemptsById.p4 = 2;
        saveState();
        const saved = JSON.parse(store.get('capybara-studies-v1:ana'));
        for (const id of ['p1','p2','p3','p4','p9'])
          assert(saved.solved[id], 'uniao ' + id);
        assert(!saved.revealed.p3, 'resolvido vence revelado');
        assert.strictEqual(saved.elapsedById.p4, 12, 'fast: menor positivo');
        assert.strictEqual(saved.attemptsById.p4, 7, 'tentativas no maximo');
        assert.strictEqual(saved.indexByTheme.attack, 7, 'disco vence indice');
        assert.deepStrictEqual(confirmed.solved, {}, 'disco nao entra no confirmed');
        state.indexByTheme.attack = 9;
        saveState(true);
        assert.strictEqual(JSON.parse(store.get('capybara-studies-v1:ana'))
          .indexByTheme.attack, 9, 'navegacao explicita vence');
        // logout em outra aba apaga a chave: aba velha nao ressuscita
        store.delete('capybara-studies-v1:ana');
        state.solved.p10 = true;
        saveState();
        assert(!store.has('capybara-studies-v1:ana'), 'nao ressuscita');
        // troca de conta nesta aba: dono divergiu, nao grava
        currentUser = 'Bia';
        saveState();
        assert(!store.has('capybara-studies-v1:ana'));
        assert(!store.has('capybara-studies-v1:bia'));
        console.log('ok');
        """)
        self.assertIn("ok", run_node(script))

    def test_2_estudos_dono_409_post_e_get(self):
        script = self._studies_script("""
        (async () => {
          store.set('capybara-studies-v1:ana', JSON.stringify({
            solved:{p1:true}, revealed:{}, elapsedById:{}, attemptsById:{},
            indexByTheme:{}, gambitIndexById:{}, gambitSolved:{},
            gambitLessonDone:{}, gambitRevealed:{}, theme:'attack'}));
          loadState();
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          seededForUser = 'Ana';
          const calls = [];
          global.fetch = (url, opts) => {
            calls.push({url, opts});
            return Promise.resolve({ok:false, status:409,
              json: async () => ({success:false,
                code:'session_owner_mismatch'})});
          };
          runStudySync('Ana');
          await new Promise(r => setTimeout(r, 30));
          assert.strictEqual(calls.length, 1);
          assert.strictEqual(JSON.parse(calls[0].opts.body).username, 'Ana',
            'POST declara dono');
          assert.deepStrictEqual(confirmed.solved, {}, '409 nao marca ack');
          assert.strictEqual(sessionMismatchFor, 'ana');
          assert.strictEqual(mismatchNotices, 1, 'avisa/recarregar');
          syncStudyProgress(true);
          await new Promise(r => setTimeout(r, 30));
          assert.strictEqual(calls.length, 1, 'sync parado apos 409');
          // GET declara dono so na query (Ciclo 8) e 409 nao semeia
          sessionMismatchFor = ''; seededForUser = '';
          confirmed = {user:'', solved:{}, gambit:{}, fast:{}};
          const seeded = await pullStudyProgress();
          assert.strictEqual(seeded, false);
          const get = calls[calls.length - 1];
          assert(get.url.includes('username=Ana'), 'GET ?username=');
          assert(!get.opts || !get.opts.headers ||
                 !('X-Capybara-Owner' in get.opts.headers),
                 'GET sem header do dono (nick nao-ASCII)');
          assert.strictEqual(seededForUser, '', '409 nao semeia');
          assert.deepStrictEqual(confirmed.solved, {});
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def _kids_abc_script(self, source, kind):
        parts = ["bridge", "storageKey", "legacyStorageKey",
                 "loadProgress", "mergeDiskProgress", "readDiskProgress",
                 "ownerMatchesBridge", "noteSessionMismatch",
                 "saveProgress", "convergeFromDisk", "fetchWithTimeout",
                 "syncProgressToServer", "loadProgressFromServer"]
        if kind == "kids":
            parts.insert(parts.index("syncProgressToServer"), "syncPayload")
        body = "\n".join(js_function(source, n) for n in parts)
        initial = ("{done:{pawn:true},stars:{pawn:3},sound:true,memoryDone:false}"
                   if kind == "kids" else "{done:{board:true}}")
        external = ("{done:{pawn:true,king:true},stars:{pawn:3,king:3},sound:false,memoryDone:true}"
                    if kind == "kids" else "{done:{board:true,endgame:true}}")
        memory_add = ("progress.done.queen = true; progress.stars.queen = 1;"
                      if kind == "kids" else "progress.done.clock = true;")
        return HELPERS + f"""
        let currentUser = 'Ana';
        let mismatchNotices = 0;
        const store = new Map();
        const calls = [];
        const window = {{
          __capybaraStudyState: () => ({{username: currentUser, language:'pt',
            onSessionMismatch: () => {{ mismatchNotices++; }}}}),
          localStorage: {{
            getItem: k => store.has(k) ? store.get(k) : null,
            setItem: (k,v) => store.set(k, String(v)),
            removeItem: k => store.delete(k),
          }},
          fetch: (url, opts) => {{
            calls.push({{url, opts}});
            return Promise.resolve({{ok:true, status:200,
              json: async () => ({{}})}});
          }},
          addEventListener: () => {{}},
        }};
        let progress = null, state = null, view = null;
        let progressOwner = '', progressDiskExisted = false;
        let progressDeletedOwner = '', sessionMismatchFor = '';
        function renderMap(){{}} function renderIndex(){{}}
        {body}
        (async () => {{
          store.set('capybara-{kind}-v1:ana', JSON.stringify({initial}));
          loadProgress();
          // outra aba avancou; memoria velha grava por cima -> funde
          store.set('capybara-{kind}-v1:ana', JSON.stringify({external}));
          {memory_add}
          saveProgress();
          const saved = JSON.parse(store.get('capybara-{kind}-v1:ana'));
          assert(saved.done.{'king' if kind=='kids' else 'endgame'}, 'uniao disco');
          assert(saved.done.{'queen' if kind=='kids' else 'clock'}, 'uniao memoria');
          {'assert.strictEqual(saved.stars.king, 3); assert.strictEqual(saved.sound, false, "som do disco vence"); assert(saved.memoryDone);' if kind=='kids' else ''}
          await new Promise(r => setTimeout(r, 20));
          const post = calls.find(c => c.opts && c.opts.method === 'POST');
          assert(post, 'postou');
          assert.strictEqual(JSON.parse(post.opts.body).username, 'Ana',
            'POST declara dono');
          // logout outra aba: chave apagada nao ressuscita
          store.delete('capybara-{kind}-v1:ana');
          saveProgress();
          assert(!store.has('capybara-{kind}-v1:ana'), 'nao ressuscita');
          // troca de conta sem reload: memoria da Ana nao vaza p/ Bia
          currentUser = 'Bia';
          calls.length = 0;
          loadProgressFromServer();
          syncProgressToServer();
          saveProgress();
          await new Promise(r => setTimeout(r, 20));
          assert.strictEqual(calls.length, 0, 'online/sync da anterior nao posta');
          assert(!store.has('capybara-{kind}-v1:bia'), 'nao grava na Bia');
          // GET da Bia declara dono; 409 nao funde nem posta
          loadProgress();
          window.fetch = (url, opts) => {{
            calls.push({{url, opts}});
            return Promise.resolve({{ok:false, status:409,
              json: async () => ({{code:'session_owner_mismatch'}})}});
          }};
          loadProgressFromServer();
          await new Promise(r => setTimeout(r, 20));
          assert(calls[0].url.includes('username=Bia'), 'GET ?username=');
          assert(!calls[0].opts || !calls[0].opts.headers ||
                 !('X-Capybara-Owner' in calls[0].opts.headers),
                 'GET sem header do dono (nick nao-ASCII)');
          assert.strictEqual(calls.length, 1, '409 nao reposta');
          assert.strictEqual(sessionMismatchFor, 'bia');
          assert.strictEqual(mismatchNotices, 1);
          console.log('ok');
        }})().catch(e => {{ console.error(e); process.exit(1); }});
        """

    def test_3_kids_multi_aba(self):
        self.assertIn("ok", run_node(self._kids_abc_script(KIDS, "kids")))

    def test_4_abc_multi_aba(self):
        self.assertIn("ok", run_node(self._kids_abc_script(ABC, "abc")))

    def test_5_listeners_e_reset(self):
        for source, name in ((STUDIES, "studies"), (KIDS, "kids"),
                             (ABC, "abc")):
            self.assertIn("addEventListener('storage'", source, name)
            self.assertIn("addEventListener('pageshow'", source, name)
            self.assertIn("function reset()", source, name)
            self.assertIn("reset: reset", source, name)
            self.assertIn("session_owner_mismatch", source, name)
            self.assertNotIn("X-Capybara-Owner", source, name)  # Ciclo 8: dono so na query
        # template: reset antes de apagar + ping entre abas
        logout = tpl_function("logout", async_fn=True)
        self.assertLess(logout.index("resetLearningModules()"),
                        logout.index("clearUserLocalData("))
        self.assertIn("publishAuthPing('')", logout)
        self.assertIn("clearAccountCaches()", logout)
        login = tpl_function("completeLogin")
        self.assertIn("clearAccountCaches()", login)
        self.assertIn("resetLearningModules()", login)
        self.assertIn("publishAuthPing(data.username)", login)
        self.assertIn("BroadcastChannel('capybara-auth-v1')", HTML)
        self.assertIn("capybara-auth-ping-v1", HTML)
        self.assertIn("session-stale-banner", HTML)


class Ciclo7AdversarialTest(unittest.TestCase):
    def test_6_dm_e_cache_limpos_na_troca(self):
        script = HELPERS + """
        const elements = {};
        function el(id){ return elements[id] ||= {
          innerHTML:'x', textContent:'x', value:'oi', disabled:false,
          dataset:{signature:'sig'}, classList:{add(){},remove(){}},
          removeAttribute(){}}; }
        global.document = { getElementById: el };
        let selectedFriend = 'amigo-da-ana';
        let friendChatPollInterval = setInterval(()=>{}, 10000);
        const dmMessageTexts = new Map([[1,'segredo']]);
        let messagesInFlight = true;
        let achievements = ['selo'], lastUnlockedAchievementIds = ['x'];
        let achievementsData = {seals:['s'], diplomas:[{key:'d'}],
          showcase:['s'], seal_progress:{}, seal_required:3};
        let achievementsLoadedOnce = true, achievementsFetchInFlight = {};
        let achievementsFetchOwner = 'Ana', missionsFetchInFlight = {};
        let missionsFetchOwner = 'Ana', claimBusyKey = 'd';
        let showcaseBusy = true, missionClaimBusy = true;
        function updateBlockButtons(){}
        """ + tpl_function("clearDmChat") + tpl_function("clearAccountCaches") + """
        clearAccountCaches();
        assert.strictEqual(selectedFriend, null);
        assert.strictEqual(friendChatPollInterval, null);
        assert.strictEqual(dmMessageTexts.size, 0);
        assert.strictEqual(messagesInFlight, false);
        assert.strictEqual(el('chat-messages').innerHTML, '');
        assert.strictEqual(el('chat-title').innerText, '');
        assert.strictEqual(el('chat-input').value, '');
        assert.deepStrictEqual(achievements, []);
        assert.deepStrictEqual(achievementsData.diplomas, []);
        assert.strictEqual(achievementsLoadedOnce, false);
        assert.strictEqual(missionsFetchInFlight, null);
        assert.strictEqual(el('btn-claim-all').disabled, true);
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))

    def test_7_dm_tardia_da_conta_anterior_nao_renderiza(self):
        script = HELPERS + """
        const box = {innerHTML:'', dataset:{signature:''}, scrollTop:0,
                     scrollHeight:0};
        const elements = {'chat-messages': box,
          'chat-title': {innerText:'', setAttribute(){}},
          'chat-friend-banner': {classList:{add(){},remove(){}},
                                 removeAttribute(){}}};
        global.document = { getElementById: id => elements[id] };
        let selectedFriend = 'amigo';
        let userData = {username:'Ana'};
        let sessionGeneration = 0;
        let messagesInFlight = false;
        let dmServerSig = '', dmServerSigKey = '';  // Ciclo 15: estado da assinatura DM
        const dmMessageTexts = new Map();
        function sessionStillCurrent(u,g){
          return userData.username === u && sessionGeneration === g; }
        function translateFeaturePhrase(p){ return p; }
        function validBannerId(){ return false; }
        function shopItemImageUrl(){ return ''; }
        function stickerHtml(){ return ''; }
        let resolveFetch;
        global.fetch = () => new Promise(res => { resolveFetch = res; });
        """ + tpl_function("loadMessages") + """
        (async () => {
          loadMessages();
          userData = {username:'Bia'}; sessionGeneration++;
          selectedFriend = null;
          resolveFetch({json: async () => ({messages:[
            {id:1, sender:'amigo', content:'segredo da Ana'}]})});
          await new Promise(r => setTimeout(r, 20));
          assert.strictEqual(box.innerHTML, '', 'DM da Ana nao renderiza');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("ok", run_node(script))

    def test_8_fetch_missoes_tem_dono(self):
        script = HELPERS + """
        let userData = {username:'Ana'};
        let sessionGeneration = 0;
        let missionsFetchInFlight = null, missionsFetchOwner = '';
        function sessionStillCurrent(u,g){
          return userData.username === u && sessionGeneration === g; }
        const urls = []; const resolvers = [];
        global.fetch = url => { urls.push(url);
          return new Promise(res => resolvers.push(res)); };
        """ + tpl_function("fetchMissionsData") + """
        (async () => {
          const first = fetchMissionsData();
          userData = {username:'Bia'}; sessionGeneration++;
          const second = fetchMissionsData();
          assert.strictEqual(urls.length, 1, 'espera a da Ana acabar');
          resolvers[0]({ok:true, json: async () => ({missions:['ana']})});
          assert.deepStrictEqual((await first).missions, ['ana']);
          await new Promise(r => setTimeout(r, 10));
          assert.strictEqual(urls.length, 2, 'busca a da Bia');
          assert(urls[1].includes('username=Bia'));
          resolvers[1]({ok:true, json: async () => ({missions:['bia']})});
          assert.deepStrictEqual((await second).missions, ['bia']);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("ok", run_node(script))

    def test_9_coletar_tudo_resumo_e_pentacoin(self):
        script = HELPERS + """
        const button = {disabled:true, textContent:'', innerHTML:'',
          classList:{_set:new Set(['hidden']),
            toggle(c,force){ force ? this._set.add(c) : this._set.delete(c); },
            add(c){ this._set.add(c); }, contains(c){ return this._set.has(c); }}};
        const feedback = {className:'', textContent:''};
        global.document = { getElementById: id =>
          id === 'btn-claim-all' ? button : feedback };
        let userData = {username:'Ana', coins:0, pentacoins:0};
        let sessionGeneration = 0;
        let inventory = [];
        function sessionStillCurrent(u,g){
          return userData.username === u && sessionGeneration === g; }
        function updateLobbyUI(){} function loadMissions(){}
        function normalizeInventory(v){ return v; }
        function renderPlaylist(){}
        global.fetch = () => Promise.resolve({ok:true, json: async () => ({
          coins: 1100, count:2, reward:1100, pentacoins:2,
          pentacoins_granted:2, items:[]})});
        """ + tpl_function("rdCoinHtml") + "\n" \
            + tpl_function("updateClaimAllButton") + "\n" \
            + tpl_function("claimAllMissions") + """
        (async () => {
          // so diaria pronta / so diploma: resumo habilita com total certo
          updateClaimAllButton([], {count:1, reward:8, classic_count:0,
            daily_count:1, diploma_count:0});
          assert.strictEqual(button.disabled, false);
          assert(button.innerHTML.includes('(1)'));
          assert(button.innerHTML.includes('+8'));
          assert.strictEqual(button.classList.contains('hidden'), false,
            'Beta 345: heroi visivel com recompensa');
          updateClaimAllButton([], {count:2, reward:1100, classic_count:0,
            daily_count:0, diploma_count:2});
          assert(button.innerHTML.includes('(2)'));
          assert(button.innerHTML.includes('+1100'));
          updateClaimAllButton([], {count:0, reward:0});
          assert.strictEqual(button.disabled, true);
          assert.strictEqual(button.classList.contains('hidden'), true,
            'Beta 345: sem recompensa o botao some');
          claimAllMissions(button);
          await new Promise(r => setTimeout(r, 20));
          assert.strictEqual(userData.pentacoins, 2, 'saldo pentacoin na tela');
          assert(feedback.textContent.includes('(+2 Pentacoin)'));
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("ok", run_node(script))

    def test_10_pacotes_erro_http_tenta_de_novo(self):
        script = HELPERS + """
        let shopPacksLoaded = false, shopPacksServer = null;
        const rendered = [];
        function renderShopPacks(p){ rendered.push(p); }
        let attempt = 0;
        global.fetch = () => {
          attempt++;
          if (attempt === 1) return Promise.resolve({ok:false, status:500,
            json: async () => ({error:'x'})});
          return Promise.resolve({ok:true, status:200,
            json: async () => ({packs:[{id:'p1'}]})});
        };
        """ + tpl_function("loadShopPacks") + """
        (async () => {
          loadShopPacks();
          await new Promise(r => setTimeout(r, 20));
          assert.strictEqual(shopPacksLoaded, false, 'erro HTTP nao trava');
          loadShopPacks();
          await new Promise(r => setTimeout(r, 20));
          assert.strictEqual(attempt, 2, 'tentou de novo');
          assert.strictEqual(shopPacksLoaded, true);
          assert.deepStrictEqual(shopPacksServer, [{id:'p1'}]);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("ok", run_node(script))

    def test_11_pagehide_409_e_claims_com_dono(self):
        start = HTML.index("rankedLeavePagehidePending")
        segment = HTML[start:start + 4000]
        self.assertIn("already_matched", segment)
        self.assertIn("/matchmaking/ranked/status", segment)
        self.assertIn("openRankedGame(data.game_id)", segment)
        for name in ("claimMission", "claimAllMissions",
                     "claimDailyMission", "claimDiploma",
                     "loadAchievementsArea", "loadMissions"):
            body = tpl_function(name)
            self.assertIn("sessionStillCurrent(", body, name)
        self.assertIn("data.pentacoins != null",
                      tpl_function("claimDiploma"))
        self.assertIn("claim_all_summary", HTML)


class Ciclo7ArteTest(unittest.TestCase):
    def test_12_fiacao_c7(self):
        for marker in (
                "/static/avatars/capivara_king.svg?v=beta349",
                "capivara_king.svg?v=beta349",
                "?v=beta349`;  // Ciclo 15: capas refeitas",
                "/static/camargo-bust.svg?v=beta349",
                "object-cover object-right",
                "/static/capybara-beta.js?v=beta349",
                "/static/capybara-beta.css?v=beta349",  # Ciclo 12: molduras classicas/capas
                "/static/capybara-studies.js?v=beta349",  # Ciclo 9 front
                "/static/capybara-kids.js?v=beta349",
                "/static/capybara-abc.js?v=beta349",
                "/static/i18n/en.js?v=beta349"):
            self.assertIn(marker, HTML, marker)
        for name in ("capivara_king", "pirate", "sailor", "governor",
                     "emperor", "pedro", "erick", "rafachess", "camargo",
                     "gm_legend", "bot_generic"):
            self.assertIn(f"/static/avatars/{name}.svg?v=beta349", HTML,
                          name)
        # paleta inline unificada; Kids mantem corpo inteiro
        self.assertNotIn('fill="#748da3"', HTML)
        self.assertNotIn('fill="#7f97ab"', HTML)
        self.assertIn('fill="#5b84ad" stroke="#33506e"', HTML)
        self.assertIn('fill="#6d97bd" stroke="#33506e"', HTML)
        self.assertIn("camargo-guide.svg?v=beta349", KIDS)
        self.assertIn("camargo-bust.svg?v=beta349", BETA_JS)
        self.assertIn(".object-right { object-position: right; }", BETA_CSS)
        # precache SW
        for marker in ("'/static/camargo-bust.svg?v=beta349'",
                       "`/static/avatars/${id}.svg?v=beta349`",
                       "'banner_rook','banner_king','banner_grandmaster'",
                       "`/static/banners/${id}.svg?v=beta349`",  # Ciclo 15: capas refeitas
                       "'/static/capybara-beta.js?v=beta349'",
                       "'/static/capybara-kids.js?v=beta349'",
                       "'/static/i18n/en.js?v=beta349'",
                       "'/static/camargo-guide.svg?v=beta349'"):
            self.assertIn(marker, SW, marker)
        self.assertTrue((ROOT / "static" / "camargo-bust.svg").exists())

    def test_13_icones_inline(self):
        # acessibilidade: simbolo universal nos 2 lugares
        self.assertIn("M5.5 10.5Q12 12.5 18.5 10.5", HTML)
        self.assertIn("M5.5 10.5Q12 12.5 18.5 10.5", BETA_JS)
        # suporte headset != guia bussola
        support = [l for l in HTML.splitlines() if 'id="menu-support"' in l][0]
        guide = [l for l in HTML.splitlines() if 'id="menu-guide"' in l][0]
        self.assertIn("M4 12a8 8 0 0 1 16 0", support)
        self.assertIn("M12 5L14.5 12L12 19L9.5 12Z", guide)
        self.assertNotEqual(support.split("<svg")[1], guide.split("<svg")[1])
        # bots cabecinha de robo; kids capivara; abc letra A
        bots = [l for l in HTML.splitlines() if 'id="menu-bots"' in l][0]
        self.assertIn('<rect x="5" y="7" width="14" height="12" rx="3"/>',
                      bots)
        self.assertIn('<rect x="16" y="26" width="16" height="9" rx="3"/>',
                      HTML)
        self.assertIn("M8 40L20 8L32 40M13 29h14", HTML)
        # brasoes 1 (capivara) e 6 (escudo+torre)
        badge = tpl_function("clubBadgeSvg")
        self.assertIn('<rect x="8" y="13" width="8" height="5" rx="1.5"/>',
                      badge)
        self.assertIn("M9 17V10h2V8h2v2h2v7z", badge)

    def test_14_frase_nova_10_idiomas(self):
        phrase = "Sessão trocada em outra aba; recarregue a página."
        self.assertIn(f"localizeStaticPhrase('{phrase}')", HTML)
        for lang in ("en", "es", "fr", "ru", "de", "hi", "zh", "uk",
                     "tr", "ar"):
            txt = (ROOT / "static" / "i18n" / f"{lang}.js").read_text(
                encoding="utf-8")
            data = json.loads(
                txt.split(f"window.__capybaraI18n.{lang}=", 1)[1]
                .rstrip().rstrip(";"))
            merged = {}
            for section in data.values():
                merged.update(section)
            self.assertIn(phrase, merged, lang)
            self.assertTrue(merged[phrase].strip(), lang)


if __name__ == "__main__":
    unittest.main()
