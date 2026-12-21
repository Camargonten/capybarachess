"""Ciclo 9 (front/Estudos): re-fatia do teto diario desconta os
fast do remaining total (P2 da auditoria adversarial: com 390/400
e lote 20 solved + 10 fast a re-fatia antiga repostava 20 > 10, o
servidor recusava de novo e nada entrava no dia). Par solved+fast
custa 2 vagas do remaining e 1 do fast_remaining; ack so do que
entrou, resto delta local, sem loop, aviso 1x. Comportamento via
node extraindo funcoes reais + estrutural/cache. Sem servidor, sem
rede, compra real desligada, tetos 400/150 intactos.
"""
import pathlib
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
STUDIES = (ROOT / "static" / "capybara-studies.js").read_text(
    encoding="utf-8")
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
USER_PY = (ROOT / "blueprints" / "user.py").read_text(encoding="utf-8")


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


class Ciclo9RefatiaTest(unittest.TestCase):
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
        global.localStorage = {
          getItem: k => store.has(k) ? store.get(k) : null,
          setItem: (k, v) => { store.set(k, String(v)); },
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
        function seedDisk(solved, elapsed, gambit) {
          // cenario novo do zero: sem isto a uniao disco+memoria
          // ressuscita ids do cenario anterior
          store.clear();
          state = null; stateKey = ''; stateOwner = '';
          stateDiskExisted = false; stateDeletedOwner = '';
          store.set('capybara-studies-v1:ana', JSON.stringify({
            solved: solved || {}, revealed: {},
            elapsedById: elapsed || {}, attemptsById: {},
            indexByTheme: {}, gambitIndexById: {},
            gambitSolved: gambit || {},
            gambitLessonDone: {}, gambitRevealed: {}, theme: 'attack'}));
          loadState();
        }
        // n solved p0..pn-1, os f primeiros fast (10 s), resto 999 s;
        // g gambitos. Devolve nada; confirmed zerado e semeado.
        function seedBatch(n, f, g) {
          const solved = {}, elapsed = {}, gambit = {};
          for (let i = 0; i < n; i++) {
            solved['p' + i] = true;
            elapsed['p' + i] = i < f ? 10 : 999;
          }
          for (let i = 0; i < (g || 0); i++) gambit['g' + i] = true;
          seedDisk(solved, elapsed, gambit);
          confirmed = {user:'Ana', solved:{}, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          notices = []; synced = []; timers = [];
        }
        // 1o POST: 400 study_daily_limit(remaining, fastRemaining);
        // re-fatia: 200 (ou 400 de novo se refuseAgain).
        function mockLimit(remaining, fastRemaining, refuseAgain) {
          const bodies = [];
          global.fetch = (url, opts) => {
            bodies.push(JSON.parse(opts.body));
            if (bodies.length === 1 || refuseAgain) {
              return Promise.resolve(resp(400, {
                code: 'study_daily_limit', remaining,
                fast_remaining: fastRemaining}));
            }
            return Promise.resolve(resp(200, {}));
          };
          return bodies;
        }
        function total(body) {
          return body.solved_ids.length + body.gambit_ids.length +
            body.fast_ids.length;
        }
        """ + body + extra

    def test_1_p2_390_de_400_entra_o_que_cabe(self):
        # Roteiro exato da auditoria: remaining=10, fast_remaining=150,
        # lote 20 solved + 10 fast. Antes: re-fatia 10+10=20 > 10,
        # recusada, nada entrava. Agora: 5 pares = 10, ack so deles.
        script = self._script("""
        (async () => {
          seedBatch(20, 10, 0);
          const bodies = mockLimit(10, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2, 'repostou 1x');
          assert.strictEqual(bodies[0].solved_ids.length, 20);
          assert.strictEqual(bodies[0].fast_ids.length, 10);
          assert.strictEqual(total(bodies[1]), 10,
            're-fatia cabe no remaining');
          assert.strictEqual(bodies[1].solved_ids.length, 5);
          assert.strictEqual(bodies[1].fast_ids.length, 5);
          assert.deepStrictEqual(bodies[1].fast_ids,
            bodies[1].solved_ids, 'fast so com o solved que entrou');
          assert.strictEqual(Object.keys(confirmed.solved).length, 5,
            'ack so do que entrou');
          assert.strictEqual(Object.keys(confirmed.fast).length, 5);
          assert.strictEqual(Object.keys(state.solved).length, 20,
            'resto segue delta local, nada apagado');
          assert.deepStrictEqual(notices, ['limit'], 'avisa 1x');
          assert.strictEqual(synced.length, 1);
          assert.strictEqual(synced[0].acked, 10);
          assert.strictEqual(synced[0].complete, false);
          assert.strictEqual(pendingTimers(20000).length, 0,
            'teto fora do retry');
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_2_remaining_pequeno_e_fast_remaining_pequeno(self):
        script = self._script("""
        (async () => {
          // remaining=1: par nao cabe (custa 2); entra 1 solved so,
          // fast fica delta orfao p/ depois.
          seedBatch(20, 10, 0);
          let bodies = mockLimit(1, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2);
          assert.strictEqual(total(bodies[1]), 1);
          assert.strictEqual(bodies[1].solved_ids.length, 1);
          assert.deepStrictEqual(bodies[1].fast_ids, []);
          assert.strictEqual(Object.keys(confirmed.solved).length, 1);
          assert.deepStrictEqual(confirmed.fast, {});
          // remaining=3: 1 par (2) + 1 solved = 3
          seedBatch(20, 10, 0);
          bodies = mockLimit(3, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(total(bodies[1]), 3);
          assert.strictEqual(bodies[1].solved_ids.length, 2);
          assert.strictEqual(bodies[1].fast_ids.length, 1);
          assert.strictEqual(Object.keys(confirmed.fast).length, 1);
          // fast_remaining=2 com remaining=10: 2 pares (4) + 6 solved
          seedBatch(20, 10, 0);
          bodies = mockLimit(10, 2);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(total(bodies[1]), 10);
          assert.strictEqual(bodies[1].solved_ids.length, 8);
          assert.strictEqual(bodies[1].fast_ids.length, 2,
            'fast cabe no fast_remaining');
          assert.strictEqual(Object.keys(confirmed.solved).length, 8);
          assert.strictEqual(Object.keys(confirmed.fast).length, 2);
          // fast_remaining=0 (ciclo 8, nao regride): solved enche
          seedBatch(20, 10, 0);
          bodies = mockLimit(10, 0);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies[1].solved_ids.length, 10);
          assert.deepStrictEqual(bodies[1].fast_ids, []);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_3_so_fast_orfao_e_so_solved(self):
        script = self._script("""
        (async () => {
          // so fast orfao (solved ja confirmado): remaining manda
          const solved = {}, elapsed = {}, conf = {};
          for (let i = 0; i < 10; i++) {
            solved['o' + i] = true; elapsed['o' + i] = 10;
            conf['o' + i] = true;
          }
          seedDisk(solved, elapsed, {});
          confirmed = {user:'Ana', solved: conf, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          notices = []; synced = []; timers = [];
          let bodies = mockLimit(4, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2);
          assert.deepStrictEqual(bodies[1].solved_ids, []);
          assert.strictEqual(bodies[1].fast_ids.length, 4,
            'orfao cabe no remaining');
          assert.strictEqual(Object.keys(confirmed.fast).length, 4,
            'ack so do fast que entrou');
          assert.deepStrictEqual(notices, ['limit']);
          // so fast, fast_remaining menor que remaining: ele manda
          seedDisk(solved, elapsed, {});
          confirmed = {user:'Ana', solved: conf, gambit:{}, fast:{}};
          seededForUser = 'Ana'; seededAt = Date.now();
          notices = []; synced = []; timers = [];
          bodies = mockLimit(10, 2);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies[1].fast_ids.length, 2);
          assert.strictEqual(Object.keys(confirmed.fast).length, 2);
          // so solved (sem fast): remaining enche de solved
          seedBatch(20, 0, 0);
          bodies = mockLimit(7, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(total(bodies[1]), 7);
          assert.strictEqual(bodies[1].solved_ids.length, 7);
          assert.deepStrictEqual(bodies[1].fast_ids, []);
          assert.strictEqual(Object.keys(confirmed.solved).length, 7);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_4_remaining_zero_gambit_e_sem_loop(self):
        script = self._script("""
        (async () => {
          // remaining=0 mesmo com fast_remaining sobrando: nao
          // reposta, nao marca, avisa, sem retry
          seedBatch(20, 10, 0);
          let bodies = mockLimit(0, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 1, 'sem repost vazio');
          assert.deepStrictEqual(confirmed.solved, {});
          assert.deepStrictEqual(confirmed.fast, {});
          assert.deepStrictEqual(notices, ['limit']);
          assert.strictEqual(pendingTimers(20000).length, 0);
          // gambit tambem conta no remaining: pares primeiro,
          // gambit so com a sobra (2 pares=4 + 6 gambit = 10)
          seedBatch(2, 2, 10);
          bodies = mockLimit(10, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(total(bodies[1]), 10);
          assert.strictEqual(bodies[1].solved_ids.length, 2);
          assert.strictEqual(bodies[1].fast_ids.length, 2);
          assert.strictEqual(bodies[1].gambit_ids.length, 6);
          assert.strictEqual(Object.keys(confirmed.gambit).length, 6);
          // gambit sem sobra: 5 pares enchem, gambit fica delta
          seedBatch(10, 10, 10);
          bodies = mockLimit(10, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(total(bodies[1]), 10);
          assert.deepStrictEqual(bodies[1].gambit_ids, []);
          assert.deepStrictEqual(confirmed.gambit, {});
          // re-fatia recusada de novo: para, sem loop, sem ack
          seedBatch(20, 10, 0);
          bodies = mockLimit(10, 150, true);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2, 'sem loop de re-fatia');
          assert.strictEqual(total(bodies[1]), 10,
            'mesmo recusada, a fatia cabia');
          assert.deepStrictEqual(confirmed.solved, {});
          assert.deepStrictEqual(confirmed.fast, {});
          assert.strictEqual(pendingTimers(20000).length, 0);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))

    def test_5_cadeia_para_apos_refatia(self):
        # 150 solved = 2 lotes; o 1o bate no teto, a re-fatia entra
        # e o 2o lote nem e postado (resto delta, sobe depois).
        script = self._script("""
        (async () => {
          seedBatch(150, 10, 0);
          const bodies = mockLimit(10, 150);
          runStudySync('Ana');
          await sleep(30);
          assert.strictEqual(bodies.length, 2,
            'lote 2 nao postado apos a re-fatia');
          assert.strictEqual(bodies[0].solved_ids.length, 100);
          assert.strictEqual(total(bodies[1]), 10);
          assert.strictEqual(Object.keys(confirmed.solved).length, 5);
          assert.strictEqual(Object.keys(state.solved).length, 150);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))


    def test_8_varredura_invariantes(self):
        # Grade deterministica: em toda combinacao a re-fatia cabe
        # nos dois tetos, fast so com solved que entrou, ack igual
        # a re-fatia e no maximo 2 POSTs (sem loop).
        script = self._script("""
        (async () => {
          const combos = [[20, 10, 0], [20, 0, 5], [3, 3, 10],
                          [0, 0, 10], [10, 10, 10]];
          let scenarios = 0;
          for (const [n, f, g] of combos) {
            for (const remaining of [0, 1, 2, 3, 7, 10, 25]) {
              for (const fastRem of [0, 1, 2, 150]) {
                seedBatch(n, f, g);
                const bodies = mockLimit(remaining, fastRem);
                runStudySync('Ana');
                await sleep(5);
                scenarios++;
                const tag = `n=${n} f=${f} g=${g} rem=${remaining}` +
                  ` fastRem=${fastRem}`;
                assert(bodies.length >= 1 && bodies.length <= 2, tag);
                if (bodies.length === 1) {
                  assert.strictEqual(remaining, 0, tag);
                  assert.deepStrictEqual(confirmed.solved, {}, tag);
                  continue;
                }
                const slice = bodies[1];
                assert(total(slice) <= remaining, tag + ' total');
                assert(slice.fast_ids.length <= fastRem, tag + ' fast');
                assert(slice.fast_ids.every(
                  id => slice.solved_ids.includes(id)), tag + ' par');
                assert.strictEqual(
                  Object.keys(confirmed.solved).length,
                  slice.solved_ids.length, tag + ' ack solved');
                assert.strictEqual(
                  Object.keys(confirmed.gambit).length,
                  slice.gambit_ids.length, tag + ' ack gambit');
                assert.strictEqual(
                  Object.keys(confirmed.fast).length,
                  slice.fast_ids.length, tag + ' ack fast');
              }
            }
          }
          assert.strictEqual(scenarios, 140);
          console.log('ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """)
        self.assertIn("ok", run_node(script))


class Ciclo9EstruturalTest(unittest.TestCase):
    def test_6_aviso_limit_1x_no_template(self):
        body = tpl_function("handleStudyNotice")
        script = HELPERS + """
        let userData = {username: 'Ana'};
        const studyNoticeShownFor = {};
        let toasts = [];
        function localizeStaticPhrase(p) { return p; }
        function uiToast(msg, kind) { toasts.push({msg, kind}); }
        """ + body + """
        handleStudyNotice('limit');
        handleStudyNotice('limit');
        assert.strictEqual(toasts.length, 1, 'aviso 1x por sessao');
        console.log('ok');
        """
        self.assertIn("ok", run_node(script))

    def test_7_cache_c9_so_no_studies_e_tetos_intactos(self):
        # asset tocado sobe p/ beta344 no template; SW nao
        # precacheia studies (runtime por pathname, ciclo 6), logo
        # nao ha referencia versionada p/ subir la -- coerente sem
        # mexer no precache de outra frente.
        self.assertIn("capybara-studies.js?v=beta346", HTML)
        self.assertNotIn("capybara-studies.js?v=beta339c8", HTML)
        self.assertNotIn("capybara-studies.js?v=", SW)
        self.assertIn("'/static/capybara-studies.js'", SW)
        # valores do teto sao decisao do Gabriel: intactos
        self.assertIn("STUDY_MAX_NEW_IDS_PER_DAY = 400", USER_PY)
        self.assertIn("STUDY_MAX_NEW_FAST_PER_DAY = 150", USER_PY)


if __name__ == "__main__":
    unittest.main()
