"""Ciclo 8 (front/Estudos): quota/401 com aviso 1x/sessao, teto
diario com re-fatia, retry unico do dreno (429/rede/5xx), re-pull
com TTL ~120 s, badge/diploma imediato, botao retry offline de
Estudos, header do dono fora (nick > U+00FF) e latch limpo no
reset (A->B->A). Comportamento via node extraindo funcoes reais
+ estrutural/i18n/cache. Sem servidor, sem rede, compra real
desligada.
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
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")

PHRASES = [
    "Sem espaço no aparelho para salvar o progresso. Libere espaço "
    "para não perder o que você resolver.",
    "Sua sessão expirou. Entre de novo para o progresso de Estudos "
    "ser salvo na conta.",
    "Você atingiu o limite diário de Estudos que a conta recebe. "
    "O resto fica salvo no aparelho e sobe depois.",
]


def tpl_function(name):
    marker = f"function {name}("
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
        const assert = require('assert');
        const realSetTimeout = setTimeout;
        const sleep = ms => new Promise(r => realSetTimeout(r, ms));
        function resp(status, body, headers) {
          return { ok: status >= 200 && status < 300, status,
            headers: { get: k => (headers || {})[k] || null },
            json: async () => body };
        }
"""


class Ciclo8EstudosTest(unittest.TestCase):
    def _script(self, extra):
        parts = ["safeIndex", "safeSeconds", "safeAttempts",
                 "sanitizeState", "readDiskState", "mergeDiskState",
                 "loadState", "saveState", "convergeFromDisk",
                 "noteSessionMismatch", "isSessionMismatch",
                 "fetchWithTimeout", "buildStudyBatches",
                 "syncStudyProgress", "runStudySync", "pullStudyProgress",
                 "open", "reset"]
        body = "\n".join(js_function(STUDIES, n) for n in parts)
        return HELPERS + """
        let currentUser = 'Ana';
        let notices = [], synced = [], mismatchNotices = 0;
        const store = new Map();
        let quotaOnSet = false;
        global.localStorage = {
          getItem: k => store.has(k) ? store.get(k) : null,
          setItem: (k, v) => {
            if (quotaOnSet) {
              const e = new Error('quota'); e.name = 'QuotaExceededError';
              throw e;
            }
            store.set(k, String(v));
          },
          removeItem: k => store.delete(k),
        };
        const THEMES = ['attack', 'mate'];
        let state = null, stateKey = '', stateOwner = '';
        let stateDiskExisted = false, stateDeletedOwner = '';
        let sessionMismatchFor = '', currentTheme = 'attack';
        let currentPuzzle = null, puzzleActive = false;
        let syncTimer = null, pullRetryTimer = null;
        let confirmed = {user:'', solved:{}, gambit:{}, fast:{}};
        let seededForUser = '', pulledForUser = '', seededAt = 0;
        let pullInFlight = null, pullInFlightUser = '';
        let lastPullFailAt = 0, lastPullFailUser = '';
        let syncInFlight = false, syncInFlightUser = '', syncDirty = false;
        let syncRetryTimer = null, syncRetryUsed = false;
        // timers falsos p/ retry/TTL sem esperar de verdade
        let timers = [];
        global.setTimeout = (fn, ms) => {
          const t = {fn, ms, id: timers.length + 1,
                     cleared: false, fired: false};
          timers.push(t); return t.id;
        };
        global.clearTimeout = id => {
          const t = timers.find(x => x.id === id);
          if (t) t.cleared = true;
        };
        function pendingTimers(ms) {
          return timers.filter(t => t.ms === ms && !t.cleared && !t.fired);
        }
        function fireTimers(ms) {
          pendingTimers(ms).forEach(t => { t.fired = true; t.fn(); });
        }
        function appState(){ return {username: currentUser, language:'pt',
          onSessionMismatch: () => { mismatchNotices++; },
          onStudyNotice: kind => { notices.push(kind); },
          onStudySynced: info => { synced.push(info); }}; }
        function $(id){
          return { classList: { contains: () => true } };
        }
        function showMenu(){} function renderThemes(){}
        function resumeStudyTimers(){} function startTimer(){}
        function pauseStudyTimers(){} function stopStudyTimers(){}
        function solvedCount(){ return 0; } function puzzlesFor(){ return []; }
        function seedDisk(solved, elapsed) {
          store.set('capybara-studies-v1:ana', JSON.stringify({
            solved: solved || {}, revealed: {},
            elapsedById: elapsed || {}, attemptsById: {},
            indexByTheme: {}, gambitIndexById: {}, gambitSolved: {},
            gambitLessonDone: {}, gambitRevealed: {}, theme: 'attack'}));
          loadState();
        }
        """ + body + extra

    def test_1_quota_e_401_aviso_sem_perder_local(self):
        script = self._script("""
        (async () => {
          seedDisk({p0: true}, {});
          state.solved.p1 = true;
          quotaOnSet = true;
          saveState();
          assert.deepStrictEqual(notices, ['quota'], 'quota avisa');
          assert(state.solved.p1, 'memoria preservada');
          assert(!JSON.parse(store.get('capybara-studies-v1:ana'))
            .solved.p1, 'disco intacto');
          quotaOnSet = false;
          // POST 401: avisa auth, sem ack, sem retry, local intacto
          confirmed = {user:'Ana', solved:{p0:true}, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          const calls = [];
          global.fetch = (url, opts) => {
            calls.push({url, opts});
            return Promise.resolve(resp(401, {error: 'login'}));
          };
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(calls.length, 1);
          assert.deepStrictEqual(notices, ['quota', 'auth']);
          assert(!confirmed.solved.p1, '401 nao marca ack');
          assert.strictEqual(pendingTimers(20000).length, 0,
            '401 fora do retry');
          assert(state.solved.p1, 'local nao apagado');
          // GET 401: avisa, nao semeia, sem header do dono
          seededForUser = ''; seededAt = 0;
          confirmed = {user:'', solved:{}, gambit:{}, fast:{}};
          lastPullFailAt = 0; lastPullFailUser = '';
          const seeded = await pullStudyProgress();
          assert.strictEqual(seeded, false);
          assert.deepStrictEqual(notices, ['quota', 'auth', 'auth']);
          const get = calls[calls.length - 1];
          assert(get.url.includes('username=Ana'), 'dono na query');
          assert(!get.opts || !get.opts.headers ||
            !get.opts.headers['X-Capybara-Owner'], 'sem header dono');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_2_teto_refatia_e_avisa(self):
        script = self._script("""
        (async () => {
          const solved = {}, elapsed = {};
          for (let i = 0; i < 100; i++) {
            solved['p' + i] = true; elapsed['p' + i] = 999;
          }
          seedDisk(solved, elapsed);
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          const bodies = [];
          global.fetch = (url, opts) => {
            bodies.push(JSON.parse(opts.body));
            if (bodies.length === 1) return Promise.resolve(resp(400, {
              code: 'study_daily_limit', remaining: 50,
              fast_remaining: 0}));
            return Promise.resolve(resp(200, {newly_completed: [41]}));
          };
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2, 'repostou re-fatiado');
          assert.strictEqual(bodies[1].solved_ids.length, 50,
            'coube no restante');
          assert.strictEqual(Object.keys(confirmed.solved).length, 50,
            'ack so do que entrou');
          assert.deepStrictEqual(notices, ['limit'], 'avisa 1x no modulo');
          assert.strictEqual(synced.length, 1);
          assert.strictEqual(synced[0].acked, 50);
          assert.deepStrictEqual(synced[0].newly_completed, [41]);
          assert.strictEqual(synced[0].complete, false);
          assert.strictEqual(pendingTimers(20000).length, 0,
            'teto fora do retry');
          // fast estourado: reposta sem fast, solved entra
          const solved2 = {}, elapsed2 = {};
          for (let i = 0; i < 20; i++) {
            solved2['q' + i] = true; elapsed2['q' + i] = 10;
          }
          seedDisk(solved2, elapsed2);
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          bodies.length = 0; notices = [];
          global.fetch = (url, opts) => {
            bodies.push(JSON.parse(opts.body));
            if (bodies.length === 1) return Promise.resolve(resp(400, {
              code: 'study_daily_limit', remaining: 20,
              fast_remaining: 0}));
            return Promise.resolve(resp(200, {}));
          };
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies[1].solved_ids.length, 20);
          assert.deepStrictEqual(bodies[1].fast_ids, [], 'sem fast');
          assert.strictEqual(Object.keys(confirmed.solved).length, 20);
          assert.deepStrictEqual(confirmed.fast, {},
            'fast fica delta orfao');
          // remaining 0: nao reposta, nao marca, avisa
          seedDisk({r1: true}, {r1: 999});
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          bodies.length = 0; notices = [];
          global.fetch = (url, opts) => {
            bodies.push(JSON.parse(opts.body));
            return Promise.resolve(resp(400, {
              code: 'study_daily_limit', remaining: 0,
              fast_remaining: 0}));
          };
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 1, 'sem repost vazio');
          assert.deepStrictEqual(confirmed.solved, {});
          assert.deepStrictEqual(notices, ['limit']);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_3_retry_unico_429_rede_5xx(self):
        script = self._script("""
        (async () => {
          const solved = {}, elapsed = {};
          for (let i = 0; i < 250; i++) {
            solved['p' + i] = true; elapsed['p' + i] = 999;
          }
          seedDisk(solved, elapsed);
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          let calls = 0;
          global.fetch = () => {
            calls++;
            if (calls === 2) return Promise.resolve(
              resp(429, {}, {'Retry-After': '2'}));
            return Promise.resolve(resp(200,
              calls === 1 ? {newly_completed: [41]} : {}));
          };
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(calls, 2, 'para no 429');
          assert.strictEqual(Object.keys(confirmed.solved).length, 100);
          assert.strictEqual(pendingTimers(2000).length, 1,
            'retry respeita Retry-After');
          fireTimers(2000);
          await sleep(30);
          assert.strictEqual(calls, 4, 'retoma e drena o resto');
          assert.strictEqual(Object.keys(confirmed.solved).length, 250);
          assert(synced.some(s => s.newly_completed.includes(41)),
            'diploma do lote 1 avisado');
          // 5xx: 1 retry so; segunda falha nao agenda outro
          seedDisk({s1: true}, {s1: 999});
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          timers = []; calls = 0;
          global.fetch = () => { calls++;
            return Promise.resolve(resp(503, {})); };
          syncStudyProgress(true);
          fireTimers(0);
          await sleep(30);
          assert.strictEqual(calls, 1);
          assert.strictEqual(pendingTimers(20000).length, 1);
          fireTimers(20000);
          await sleep(30);
          assert.strictEqual(calls, 2, 'retry rodou');
          assert.strictEqual(pendingTimers(20000).length, 0,
            'sem segundo retry automatico');
          // rede: retry agendado, troca de conta cancela
          timers = []; calls = 0;
          global.fetch = () => { calls++;
            return Promise.reject(new Error('offline')); };
          syncStudyProgress(true);
          fireTimers(0);
          await sleep(30);
          assert.strictEqual(pendingTimers(20000).length, 1);
          currentUser = 'Bia';
          fireTimers(20000);
          await sleep(30);
          assert.strictEqual(calls, 1, 'retry da conta anterior nao roda');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_4_repull_ttl_uniao_e_ack_em_voo(self):
        script = self._script("""
        (async () => {
          let fakeNow = 1000000;
          Date.now = () => fakeNow;
          seedDisk({}, {});
          let serverIds = ['p1'];
          const gets = [];
          global.fetch = (url, opts) => {
            gets.push({url, opts});
            return Promise.resolve(resp(200, {
              solved_ids: serverIds, gambit_ids: [], fast_ids: []}));
          };
          assert.strictEqual(await pullStudyProgress(), true);
          assert.strictEqual(gets.length, 1);
          const confirmedRef = confirmed;
          serverIds = ['p1', 'p999'];
          fakeNow += 119999;
          assert.strictEqual(await pullStudyProgress(), true);
          assert.strictEqual(gets.length, 1, 'TTL nao venceu: nao busca');
          fakeNow += 1;
          currentPuzzle = {id: 'puzzle-em-andamento'};
          assert.strictEqual(await pullStudyProgress(), true);
          assert.strictEqual(gets.length, 2, 'TTL venceu: repuxa');
          assert.strictEqual(confirmed, confirmedRef,
            'uniao no mesmo objeto confirmed');
          assert(confirmed.solved.p999 && state.solved.p999,
            'outro aparelho entrou');
          assert.strictEqual(currentPuzzle.id, 'puzzle-em-andamento',
            'puzzle intacto');
          // abrir apos TTL tambem repuxa
          serverIds = ['p1', 'p999', 'p1000'];
          fakeNow += 120000;
          open();
          await sleep(30);
          assert.strictEqual(gets.length, 3, 'open repuxa apos TTL');
          assert(state.solved.p1000);
          // re-pull com sync em voo pula e nao quebra o ack
          state.solved.p2000 = true;
          fakeNow += 120000;
          let releasePost;
          global.fetch = (url, opts) => {
            if (opts && opts.method === 'POST') {
              return new Promise(r => { releasePost = () =>
                r(resp(200, {})); });
            }
            gets.push({url, opts});
            return Promise.resolve(resp(200, {
              solved_ids: serverIds, gambit_ids: [], fast_ids: []}));
          };
          runStudySync('Ana');
          await sleep(10);
          assert.strictEqual(syncInFlight, true);
          const getsBefore = gets.length;
          assert.strictEqual(await pullStudyProgress(), true);
          assert.strictEqual(gets.length, getsBefore,
            'sem re-pull durante sync');
          releasePost();
          await sleep(30);
          assert(confirmed.solved.p2000, 'ack em voo marcou');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_5_latch_reset_a_b_a(self):
        script = self._script("""
        (async () => {
          seedDisk({p1: true}, {p1: 999});
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          noteSessionMismatch('Ana');
          assert.strictEqual(sessionMismatchFor, 'ana');
          reset();
          assert.strictEqual(sessionMismatchFor, '', 'latch limpa');
          // volta como Ana sem reload: semeia e drena de novo
          loadState();
          const calls = [];
          global.fetch = (url, opts) => {
            calls.push({url, opts});
            if (opts && opts.method === 'POST') {
              return Promise.resolve(resp(200, {}));
            }
            return Promise.resolve(resp(200, {
              solved_ids: [], gambit_ids: [], fast_ids: []}));
          };
          syncStudyProgress(true);
          fireTimers(0);
          await sleep(50);
          assert(calls.some(c => c.opts && c.opts.method === 'POST'),
            'A->B->A volta a sincronizar');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))


class Ciclo8KidsAbcTest(unittest.TestCase):
    def _script(self, source, kind):
        parts = ["bridge", "storageKey", "legacyStorageKey",
                 "loadProgress", "mergeDiskProgress", "readDiskProgress",
                 "ownerMatchesBridge", "noteSessionMismatch",
                 "saveProgress", "convergeFromDisk", "fetchWithTimeout",
                 "syncProgressToServer", "loadProgressFromServer",
                 "reset"]
        if kind == "kids":
            parts.insert(parts.index("syncProgressToServer"), "syncPayload")
        body = "\n".join(js_function(source, n) for n in parts)
        initial = ("{done:{pawn:true},stars:{pawn:3},sound:true,"
                   "memoryDone:false}"
                   if kind == "kids" else "{done:{board:true}}")
        new_id = "king" if kind == "kids" else "clock"
        return HELPERS + f"""
        let currentUser = 'Ana';
        let notices = [], synced = [], mismatchNotices = 0;
        const store = new Map();
        const calls = [];
        let quotaOnSet = false;
        let fetchImpl = () => Promise.resolve(resp(200, {{}}));
        const window = {{
          __capybaraStudyState: () => ({{username: currentUser,
            language: 'pt',
            onSessionMismatch: () => {{ mismatchNotices++; }},
            onStudyNotice: kind => {{ notices.push(kind); }},
            onStudySynced: info => {{ synced.push(info); }}}}),
          localStorage: {{
            getItem: k => store.has(k) ? store.get(k) : null,
            setItem: (k, v) => {{
              if (quotaOnSet) {{
                const e = new Error('quota');
                e.name = 'QuotaExceededError'; throw e;
              }}
              store.set(k, String(v));
            }},
            removeItem: k => store.delete(k),
          }},
          fetch: (url, opts) => {{
            calls.push({{url, opts}});
            return fetchImpl(url, opts);
          }},
          addEventListener: () => {{}},
        }};
        let progress = null, state = null, view = null;
        let progressOwner = '', progressDiskExisted = false;
        let progressDeletedOwner = '', sessionMismatchFor = '';
        function renderMap(){{}} function renderIndex(){{}}
        function stopSpeech(){{}} function stopDemo(){{}}
        {body}
        (async () => {{
          store.set('capybara-{kind}-v1:ana', JSON.stringify({initial}));
          loadProgress();
          // quota ao gravar: avisa, memoria fica, sync ainda tenta
          progress.done.{new_id} = true;
          quotaOnSet = true;
          saveProgress();
          await sleep(30);
          assert.deepStrictEqual(notices, ['quota'], 'quota avisa');
          assert(progress.done.{new_id}, 'memoria preservada');
          assert(synced.length >= 1 && synced[0].acked >= 1,
            'POST ok avisa badge');
          quotaOnSet = false;
          // POST 401: avisa auth, sem ack (lastSyncedKey limpo)
          notices = []; calls.length = 0;
          progress.done.extra = true;
          fetchImpl = () => Promise.resolve(resp(401, {{}}));
          saveProgress();
          await sleep(30);
          assert.deepStrictEqual(notices, ['auth'], '401 POST avisa');
          assert.strictEqual(lastSyncedKey, '', 'sem ack no 401');
          assert(progress.done.extra, 'local intacto');
          // GET 401 com nick > U+00FF: sem header, query declara
          notices = []; calls.length = 0;
          currentUser = 'łukasz';
          loadProgress();
          loadProgressFromServer();
          await sleep(30);
          assert.deepStrictEqual(notices, ['auth'], '401 GET avisa');
          assert.strictEqual(calls.length, 1, '401 nao reposta');
          assert(calls[0].url.includes(
            'username=' + encodeURIComponent('łukasz')), 'dono na query');
          assert(!calls[0].opts || !calls[0].opts.headers ||
            !calls[0].opts.headers['X-Capybara-Owner'],
            'sem header nao-ASCII');
          // latch: mismatch trava, reset limpa, volta a postar
          noteSessionMismatch('łukasz');
          assert.strictEqual(sessionMismatchFor, 'łukasz');
          reset();
          assert.strictEqual(sessionMismatchFor, '', 'latch limpa');
          currentUser = 'Ana';
          loadProgress();
          progress.done.depois = true;
          calls.length = 0;
          fetchImpl = () => Promise.resolve(resp(200, {{}}));
          saveProgress();
          await sleep(30);
          assert(calls.some(c => c.opts && c.opts.method === 'POST'),
            'A->B->A volta a sincronizar');
          console.log('ok');
        }})().catch(e => {{ console.error(e); process.exit(1); }});
        """

    def test_6_kids_quota_401_header_latch(self):
        self.assertIn("ok", run_node(self._script(KIDS, "kids")))

    def test_7_abc_quota_401_header_latch(self):
        self.assertIn("ok", run_node(self._script(ABC, "abc")))


class Ciclo8TemplateTest(unittest.TestCase):
    def test_8_aviso_1x_sessao_e_badge_imediato(self):
        body = (tpl_function("handleStudyNotice") + "\n" +
                tpl_function("handleStudySynced")
                .split("window.__capybaraStudyState")[0])
        script = HELPERS + """
        let userData = {username: 'Ana'};
        const studyNoticeShownFor = {};
        let toasts = [], badgeRefreshes = 0, achievementsLoads = 0;
        function localizeStaticPhrase(p) { return p; }
        function uiToast(msg, kind) { toasts.push({msg, kind}); }
        function refreshMenuBadges() { badgeRefreshes++; }
        function loadAchievementsArea() { achievementsLoads++; }
        """ + body + """
        handleStudyNotice('quota');
        handleStudyNotice('quota');
        handleStudyNotice('auth');
        handleStudyNotice('auth');
        handleStudyNotice('limit');
        handleStudyNotice('limit');
        assert.strictEqual(toasts.length, 3, '1x por tipo/sessao');
        // pull ok (sem ack): libera auth, nao busca badge
        handleStudySynced({acked: 0, newly_completed: [], pull: true});
        assert.strictEqual(badgeRefreshes, 0);
        assert.strictEqual(achievementsLoads, 0);
        handleStudyNotice('auth');
        assert.strictEqual(toasts.length, 4, 'nova expiracao avisa');
        // dreno com diploma novo: badge imediato + libera teto
        handleStudySynced({acked: 50, newly_completed: [41],
                           complete: true});
        assert.strictEqual(badgeRefreshes, 1);
        assert.strictEqual(achievementsLoads, 1);
        handleStudyNotice('limit');
        assert.strictEqual(toasts.length, 5);
        // outra conta na mesma sessao avisa de novo
        userData.username = 'Bia';
        handleStudyNotice('quota');
        assert.strictEqual(toasts.length, 6);
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))

    def test_9_badge_conquistas_sem_zerar_missoes(self):
        body = (tpl_function("updateMenuBadges") + "\n" +
                tpl_function("refreshMenuBadges") + "\n" +
                tpl_function("loadAchievementsArea"))
        script = HELPERS + """
        let userData = {username: 'Ana'};
        let lastMissionsClaimable = null;
        let achievements = [], lastUnlockedAchievementIds = [];
        let achievementsData = {seals: [], diplomas: [], showcase: [],
          seal_progress: {}, seal_required: 3};
        let achievementsFetchInFlight = null, achievementsFetchOwner = '';
        let achievementsLoadedOnce = false, achievementsTab = 'diplomas';
        let sessionGeneration = 1;
        const badges = {};
        function safeArray(v) {
          return Array.isArray(v)
            ? v.filter(x => x && typeof x === 'object') : [];
        }
        function safeStringArray(v) {  // Beta 345: selos/vitrine
          return Array.isArray(v)
            ? v.filter(x => typeof x === 'string' && x) : [];
        }
        function safeNum(v) {
          const n = Number(v); return Number.isFinite(n) ? n : 0;
        }
        function setMenuBadge(id, n) { badges[id] = n; }
        function loadSeenAchievements() { return new Set(); }
        function saveSeenAchievements() {}
        function markAchievementsSeen() {}
        function diplomaText() { return {loading: '...', loadError: 'x',
          retry: 'y'}; }
        function renderAchievementsArea() {}
        function sessionStillCurrent() { return true; }
        function localizeStaticPhrase(p) { return p; }
        function uiToast() {}
        const document = { getElementById: id => ({
          classList: { contains: () => true }, innerHTML: '' }) };
        global.fetch = url => Promise.resolve(resp(200, {
          seals: [], showcase: [], seal_progress: {}, seal_required: 3,
          diplomas: [{key: 'd1', completed: true, claimed: false}]}));
        """ + body + """
        (async () => {
          updateMenuBadges(null, 3);
          assert.strictEqual(badges['menu-missions-badge'], 3);
          await loadAchievementsArea();
          assert.strictEqual(badges['menu-missions-badge'], 3,
            'missoes nao zera');
          assert.strictEqual(badges['menu-achievements-badge'], 1,
            'diploma novo acende sem abrir a area');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("ok", run_node(script))

    def test_10_estrutural_cache_retry_i18n(self):
        # ponte expoe os dois canais
        self.assertIn("onStudyNotice: handleStudyNotice", HTML)
        self.assertIn("onStudySynced: handleStudySynced", HTML)
        # botao retry offline de Estudos igual Kids/ABC (44 px)
        self.assertIn("themes.dataset.retryFn = 'studies'", HTML)
        self.assertIn("learningAreaError('study-themes')", HTML)
        self.assertIn("rootEl.dataset.retryFn === 'studies'", HTML)
        self.assertIn("min-h-[44px]", tpl_function("learningAreaError"))
        # header do dono fora dos 3 modulos; latch limpa nos resets
        for source, name in ((STUDIES, "studies"), (KIDS, "kids"),
                             (ABC, "abc")):
            self.assertNotIn("X-Capybara-Owner", source, name)
            self.assertIn("sessionMismatchFor = '';", source, name)
            self.assertIn("onStudyNotice", source, name)
            self.assertIn("onStudySynced", source, name)
        # cache coerente nos assets tocados (studies/i18n c9 no
        # ciclo 9; kids/abc seguem c8)
        for ref in ("capybara-studies.js?v=beta350",
                    "capybara-kids.js?v=beta350",
                    "capybara-abc.js?v=beta350",
                    "i18n/en.js?v=beta350",
                    "i18n/' + active + '.js?v=beta350",
                    "i18n/' + lang + '.js?v=beta350"):
            self.assertIn(ref, HTML, ref)
        for ref in ("capybara-kids.js?v=beta350",
                    "capybara-abc.js?v=beta350",
                    "i18n/en.js?v=beta350",
                    "beta${beta}"):
            self.assertIn(ref, SW, ref)
        for stale in ("capybara-studies.js?v=beta339c8",
                      "capybara-studies.js?v=beta339c7",
                      "capybara-kids.js?v=beta339c7",
                      "capybara-abc.js?v=beta339c7",
                      "i18n/en.js?v=beta339c7",
                      "i18n/en.js?v=beta339c8"):
            self.assertNotIn(stale, HTML, stale)
            self.assertNotIn(stale, SW, stale)
        # frases novas nos 10 idiomas, uniao 1594 -> 1597;
        # arte ciclo 8: +3 Junina -> 1600; ciclo 9: +3 Sakura -> 1603
        for lang in ("en", "es", "fr", "de", "ru", "hi",
                     "zh", "uk", "tr", "ar"):
            raw = (ROOT / "static" / "i18n" / f"{lang}.js").read_text(
                encoding="utf-8")
            obj = json.loads(raw[raw.index("={") + 1:].rstrip().rstrip(";"))
            union = set(obj["page"]) | set(obj["additional"]) | \
                set(obj["feature"])
            self.assertEqual(len(union), 1650, lang)  # Beta 348: re-travado (346 botoes/termos, 347 anti-rolagem, 348 material/gambitos)
            for phrase in PHRASES:
                self.assertIn(phrase, union, (lang, phrase[:30]))
                translated = (obj["page"].get(phrase) or
                              obj["additional"].get(phrase) or
                              obj["feature"].get(phrase))
                self.assertTrue(translated and translated != phrase,
                                (lang, phrase[:30]))


if __name__ == "__main__":
    unittest.main()
