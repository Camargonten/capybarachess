"""Ciclo 4 (front): itens 1-7 da implementacao front.

Comportamento de verdade via node (extrai as funcoes do template e
roda com stubs): sticker DM com sender (A1), patch de clube sem
cair no clube errado + feed/top (A3/clubes), Bermuda paginado com
legado intacto e caches por conta (A4). Estatico: Tailwind
regenerado com cobertura de classes, a11y/contraste/autocomplete,
CSS morto removido sem matar dinamicos e bump ?v=/precache.
Sem servidor, sem rede.
"""
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "templates" / "index.html" / "index.html").read_text(
    encoding="utf-8")
ADMIN_HTML = (ROOT / "templates" / "index.html" / "admin.html").read_text(
    encoding="utf-8")
LEGAL = (ROOT / "templates" / "index.html" / "legal"
         / "base.html").read_text(encoding="utf-8")
BETA_CSS = (ROOT / "static" / "capybara-beta.css").read_text(
    encoding="utf-8")
LEARN_CSS = (ROOT / "static" / "capybara-learning.css").read_text(
    encoding="utf-8")
ADMIN_CSS = (ROOT / "static" / "admin.css").read_text(encoding="utf-8")
ADMIN_JS = (ROOT / "static" / "admin.js").read_text(encoding="utf-8")
KIDS_JS = (ROOT / "static" / "capybara-kids.js").read_text(
    encoding="utf-8")
ABC_JS = (ROOT / "static" / "capybara-abc.js").read_text(
    encoding="utf-8")
SW = (ROOT / "static" / "sw.js").read_text(encoding="utf-8")
TW = (ROOT / "static" / "capybara-tailwind.css").read_text(
    encoding="utf-8")


def function_body(name):
    start = HTML.index(f"function {name}(")
    nxt = HTML.find("\n        function ", start + 10)
    nxt_async = HTML.find("\n        async function ", start + 10)
    ends = [e for e in (nxt, nxt_async) if e != -1]
    return HTML[start:min(ends) if ends else len(HTML)]


def run_node(script):
    result = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True,
        timeout=60)
    if result.returncode != 0:
        raise AssertionError(
            f"node falhou:\n{result.stdout}\n{result.stderr}")
    return result.stdout


HELPERS = """
        function safeId(value) { const n = Number(value); return Number.isSafeInteger(n) && n > 0 ? n : 0; }
        function safeNum(value) { const n = Number(value); return Number.isFinite(n) ? n : 0; }
        function safeArray(value) { return Array.isArray(value) ? value.filter(item => item && typeof item === 'object') : []; }
        let sessionGeneration = 0;
        function sessionStillCurrent(username, generation) {
            return userData.username === username && sessionGeneration === generation;
        }
        function frameClassOf(id) { return id ? 'frame-wrap frame-' + id : ''; }  // Ciclo 6
        const assert = require('assert');
"""


class Ciclo4StickerClubeTest(unittest.TestCase):
    def test_a1_sticker_dm_manda_sender(self):
        script = HELPERS + """
        let userData = { username: 'gabriel', display_name: 'Gabriel' };
        let selectedFriend = 'amigo';
        let activeClubId = 7;
        const STICKERS = { rei: ['/x.svg', 'GG'] };
        let stickerSending = false;
        let captured = null;
        let messagesLoaded = 0;
        function loadMessages() { messagesLoaded++; }
        function chatAvailable() { return true; }
        function clubPatchOrReload() {}
        global.document = { getElementById: () => ({
            classList: { add() {} }, setAttribute() {} }) };
        global.fetch = (url, opts) => {
            captured = { url, body: JSON.parse(opts.body) };
            return Promise.resolve({ ok: true,
                json: async () => ({ success: true }) });
        };
        """ + function_body("sendSticker") + """
        (async () => {
            sendSticker('dm', 'rei');
            await new Promise(r => setImmediate(r));
            assert.strictEqual(captured.url, '/messages');
            assert.deepStrictEqual(captured.body,
                { sender: 'gabriel', recipient: 'amigo', sticker: 'rei' });
            assert.strictEqual(messagesLoaded, 1);
            console.log('sticker ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("sticker ok", run_node(script))

    def test_a3_patch_clube_errado_e_feed_top(self):
        script = HELPERS + """
        let userData = { username: 'gabriel', display_name: 'Gabriel',
            coins: 0, active_banner: '' };
        let activeClubId = 1;
        let renders = 0, reloads = 0;
        function renderActiveClubDetail() { renders++; }
        function loadActiveClub() { reloads++; }
        function uiToast() {}
        function localizeStaticPhrase(s) { return s; }
        function updateLobbyUI() {}
        function freshPayload() {
            return { club: { id: 1, member_count: 6 },
                members: [{ username: 'gabriel', role: 'leader' },
                    { username: 'expulso', role: 'member' }],
                join_requests: [{ username: 'novo',
                    display_name: 'Novo Jogador' }],
                messages: [],
                extra: { feed: [{ actor: 'x', kind: 'join',
                        actor_display_name: 'X' }],
                    top_contributors: [
                        { username: 'expulso', display_name: 'Expulso',
                            contribution: 50 },
                        { username: 'outro', display_name: 'Outro',
                            contribution: 10 }],
                    internal_ranking: [{ username: 'expulso' }],
                    study_ranking: [{ username: 'expulso' }],
                    hall_of_fame: [{ username: 'expulso' }],
                    members_stats: [{ username: 'gabriel',
                        contribution: 0, donated: 0, checkins: 0 }],
                    bans: [], missions: [], polls: [], events: [],
                    tournaments: [], war_history: [] } };
        }
        let activeClubPayload = freshPayload();
        """ + function_body("applyClubActionPatch") + "\n" + \
            function_body("clubPatchOrReload") + "\n" + """
        const origin = { clubId: 1, username: 'gabriel', generation: 0 };
        // Doar 10.000 com contribution exato do back: topo + feed.
        let ok = applyClubActionPatch('/clubs/1/donate',
            { amount: 10000 },
            { success: true, coins: 5, donated: 10000,
                contribution: 100, treasury: 10000 }, origin);
        assert.strictEqual(ok, true);
        let extra = activeClubPayload.extra;
        assert.strictEqual(extra.top_contributors[0].username, 'gabriel');
        assert.strictEqual(extra.top_contributors[0].contribution, 100);
        assert.strictEqual(extra.feed[0].kind, 'donate');
        assert.strictEqual(extra.feed[0].actor, 'gabriel');
        assert.strictEqual(extra.members_stats[0].contribution, 100);
        // Check-in sem contribution: delta +1 no top e nos stats.
        ok = applyClubActionPatch('/clubs/1/checkin', {},
            { success: true, checkins: 1, xp: 10 }, origin);
        assert.strictEqual(ok, true);
        assert.strictEqual(extra.top_contributors[0].contribution, 101);
        assert.strictEqual(extra.members_stats[0].contribution, 101);
        assert.strictEqual(extra.feed[0].kind, 'checkin');
        // Expulsar quem esta no top: sai dos 4 rankings + feed kick.
        ok = applyClubActionPatch('/clubs/1/members/kick',
            { username: 'expulso' },
            { success: true, banned: false, username: 'expulso',
                member_count: 5 }, origin);
        assert.strictEqual(ok, true);
        for (const key of ['top_contributors', 'internal_ranking',
                'study_ranking', 'hall_of_fame']) {
            assert.ok(!extra[key].some(e => e.username === 'expulso'),
                key);
        }
        assert.strictEqual(extra.feed[0].kind, 'kick');
        // Mute/convite re-renderizam com feed (antes 'none').
        assert.strictEqual(applyClubActionPatch('/clubs/1/members/mute',
            {}, { success: true, muted_until: null }, origin), true);
        assert.strictEqual(extra.feed[0].kind, 'mute');
        assert.strictEqual(applyClubActionPatch('/clubs/1/invite',
            {}, { success: true, invite_id: 3 }, origin), true);
        assert.strictEqual(extra.feed[0].kind, 'invite');
        // Aprovar pedido: ator e o candidato, entra no top com vaga.
        ok = applyClubActionPatch('/clubs/1/join_requests/respond',
            { username: 'novo', accept: true },
            { success: true, member_count: 6, username: 'novo',
                accepted: true,
                member: { username: 'novo', role: 'member' },
                member_stats: { username: 'novo',
                    display_name: 'Novo Jogador', contribution: 0 } },
            origin);
        assert.strictEqual(ok, true);
        assert.strictEqual(extra.feed[0].kind, 'join');
        assert.strictEqual(extra.feed[0].actor, 'novo');
        assert.strictEqual(extra.feed[0].actor_display_name,
            'Novo Jogador');
        assert.ok(extra.top_contributors.some(
            e => e.username === 'novo'));
        // Guerras: declarar/aceitar/render geram feed; recusar e
        // cancelar nao sintetizam (evento e do outro clube/ator vazio).
        const war = { success: true, current_war: { id: 9 } };
        applyClubActionPatch('/clubs/1/wars', {}, war, origin);
        assert.strictEqual(extra.feed[0].kind, 'war_declared');
        const feedLen = extra.feed.length;
        applyClubActionPatch('/clubs/1/wars/9/respond',
            { accept: false }, war, origin);
        assert.strictEqual(extra.feed.length, feedLen);
        applyClubActionPatch('/clubs/1/wars/9/cancel', {}, war, origin);
        assert.strictEqual(extra.feed.length, feedLen);
        applyClubActionPatch('/clubs/1/wars/9/respond',
            { accept: true }, war, origin);
        assert.strictEqual(extra.feed[0].kind, 'war_started');
        applyClubActionPatch('/clubs/1/wars/9/surrender', {}, war, origin);
        assert.strictEqual(extra.feed[0].kind, 'war_surrender');
        // feed_entry pronto do back manda, sem duplicar.
        const before = extra.feed.length;
        applyClubActionPatch('/clubs/1/donate', { amount: 100 },
            { success: true, coins: 1, donated: 10100,
                feed_entry: { kind: 'donate', actor: 'gabriel',
                    actor_display_name: 'Gabriel' } }, origin);
        assert.strictEqual(extra.feed.length, Math.min(10, before + 1));
        // A3: clube errado / conta errada / geracao velha: descarta.
        const snapshot = JSON.stringify(activeClubPayload);
        assert.strictEqual(applyClubActionPatch('/clubs/2/donate',
            { amount: 10000 },
            { success: true, coins: 0, donated: 99999 },
            { clubId: 2, username: 'gabriel', generation: 0 }), 'none');
        assert.strictEqual(applyClubActionPatch('/clubs/1/donate',
            { amount: 10000 },
            { success: true, coins: 0, donated: 99999 },
            { clubId: 1, username: 'outra', generation: 0 }), 'none');
        assert.strictEqual(applyClubActionPatch('/clubs/1/donate',
            { amount: 10000 },
            { success: true, coins: 0, donated: 99999 },
            { clubId: 1, username: 'gabriel', generation: 99 }), 'none');
        assert.strictEqual(JSON.stringify(activeClubPayload), snapshot);
        // clubPatchOrReload com origem velha nao renderiza/recarrega.
        clubPatchOrReload('/clubs/2/message', { content: 'oi' },
            { success: true, message: { id: 1 } },
            { clubId: 2, username: 'gabriel', generation: 0 });
        assert.strictEqual(renders, 0);
        assert.strictEqual(reloads, 0);
        console.log('clube ok');
        """
        self.assertIn("clube ok", run_node(script))

    def test_feed_kinds_contra_back(self):
        # Todo kind que o back grava ou e sintetizado no patch, ou e
        # excecao documentada (criacao/sair/transferir recarregam;
        # war_received/war_declined sao do outro clube; war_cancelled
        # tem ator vazio).
        social = (ROOT / "blueprints" / "social.py").read_text(
            encoding="utf-8")
        kinds = set(re.findall(
            r"_club_event\([^,]+,[^,]+,[^,]+,\s*'([a-z_]+)'", social))
        kinds |= {"ban", "kick"}  # 'ban' if ban else 'kick'
        patch = function_body("applyClubActionPatch")
        sintetizados = set(re.findall(r"addFeed\('([a-z_]+)'", patch))
        sintetizados |= {"ban", "kick"}  # addFeed(banned ? 'ban' : 'kick')
        excecoes = {"founded", "leave", "transfer", "war_received",
                    "war_declined", "war_cancelled", "war_finished"}
        self.assertEqual(kinds - sintetizados - excecoes, set(),
                         "kind novo no back sem feed no patch")
        self.assertTrue(sintetizados <= kinds | {"war_started"})


class Ciclo4BermudaTest(unittest.TestCase):
    def test_paginado_legado_e_caches_por_conta(self):
        script = HELPERS + """
        let userData = { username: 'gabriel', display_name: 'Gabriel',
            active_banner: '', active_frame: '' };
        let selectedRankMode = 'blitz';
        let currentLanguage = 'pt';
        let profileAvatar = '';
        const CLASSIC_RANK_PAGE_SIZE = 60;
        const CLASSIC_PLAYERS_PAGE_SIZE = 20;
        const classicRankMoreInFlight = {};
        const classicRankCache = {};
        const classicRankExpanded = {};
        let classicRankingLoadedMode = null;
        let classicRankingInFlight = null;
        let classicRankingInFlightMode = null;
        const onlineRankCache = {};
        const onlineRankCacheOwner = {};
        let onlineRankingInFlight = null;
        function classicModeName(m) { return m; }
        function bannerRowStyle() { return ''; }
        function safeAvatarUrl() { return ''; }
        function inlineArg(v) { return encodeURIComponent(String(v)); }
        function escapeHtml(v) { return String(v ?? ''); }
        function flagHtml() { return ''; }
        function getBotAvatar() { return '/bot.svg'; }
        function translateFeaturePhrase(s, o) {
            return s.replace('{n}', o && o.n).replace('{name}',
                o && o.name);
        }
        function localizeStaticPhrase(s) { return s; }
        function emptyStateHtml() { return '<div>vazio</div>'; }
        function resolveAvatarEntries(rows) { return rows; }
        function avatarHashesQuery() { return ''; }
        const elements = {};
        function makeEl(id) {
            return elements[id] || (elements[id] = {
                id, innerHTML: '', innerText: '', scrollTop: 0,
                dataset: {},
                classList: { add() {}, remove() {} } });
        }
        global.document = { getElementById: makeEl };
        global.alert = () => {};
        const botsPage = (offset, limit) => Array.from(
            { length: limit }, (_, i) => ({
                rank: offset + i + 1, number: offset + i + 1,
                name: 'Bot ' + (offset + i + 1),
                rating: 3000 - offset - i, style: 'x' }));
        const playersPage = (offset, limit) => Array.from(
            { length: limit }, (_, i) => {
                const rank = offset + i + 1;
                return { rank,
                    username: rank === 55 ? 'gabriel' : 'jog' + rank,
                    display_name: 'Jog ' + rank, rating: 2000 - rank };
            });
        const player = { username: 'gabriel', display_name: 'Gabriel',
            rating: 400, rank: 684, players_rank: 55,
            players_total: 80 };
        """ + "\n".join(function_body(name) for name in (
            "classicRankPageState", "mergeClassicRankPage",
            "renderClassicRankingData", "expandClassicRanking",
            "classicRankingUrl", "loadMoreClassicRanking",
            "loadClassicRanking", "clearRankingCaches",
            "loadOnlineRanking")) + """
        const count = (hay, needle) => hay.split(needle).length - 1;
        (async () => {
            // Pagina 1 paginada: 60 bots + minha linha fixada #684,
            // 20 jogadores + minha linha fixada #55, 2 botoes.
            let data = { bots: botsPage(0, 60), players: playersPage(0, 20),
                player, bots_total: 711, bots_offset: 0,
                players_total: 80, players_offset: 0 };
            classicRankCache.blitz = classicRankPageState(data, 60,
                'gabriel');
            assert.strictEqual(classicRankCache.blitz.legacy, false);
            renderClassicRankingData(classicRankCache.blitz, 'blitz');
            let markup = elements['classic-ranking-list'].innerHTML;
            assert.strictEqual(count(markup, 'id="classic-player-entry"'), 1);
            assert.ok(markup.includes('#684'));
            assert.ok(markup.includes('#55'));
            // Gabriel: linha fixada de bots + fixada de jogadores
            assert.strictEqual(count(markup, '>Gabriel<'), 2);
            assert.strictEqual(count(markup, 'Mostrar mais'), 2);
            assert.strictEqual(count(markup, 'Bot '), 120); // 60 linhas x2 (alt+nome)
            // Mostrar mais bots anexa a pagina 2 (120), sem duplicar.
            global.fetch = async (url) => {
                assert.ok(url.includes('bots_offset=60'));
                assert.ok(url.includes('bots_limit=60'));
                return { ok: true, json: async () => ({
                    bots: botsPage(60, 60), players: playersPage(0, 1),
                    player, bots_total: 711, bots_offset: 60,
                    players_total: 80, players_offset: 0 }) };
            };
            await loadMoreClassicRanking('bots', 'blitz', null);
            assert.strictEqual(classicRankCache.blitz.bots.length, 120);
            assert.strictEqual(
                classicRankCache.blitz.bots_next_offset, 120);
            markup = elements['classic-ranking-list'].innerHTML;
            assert.strictEqual(count(markup, 'Bot '), 240); // 120 linhas
            assert.strictEqual(count(markup, 'id="classic-player-entry"'), 1);
            // Jogadores ate a minha pagina: fixada some, uma linha so.
            global.fetch = async (url) => {
                const offset = Number(
                    /players_offset=(\\d+)/.exec(url)[1]);
                return { ok: true, json: async () => ({
                    bots: botsPage(0, 1),
                    players: playersPage(offset, 20),
                    player, bots_total: 711, bots_offset: 0,
                    players_total: 80, players_offset: offset }) };
            };
            await loadMoreClassicRanking('players', 'blitz', null);
            await loadMoreClassicRanking('players', 'blitz', null);
            assert.strictEqual(
                classicRankCache.blitz.players.length, 60);
            markup = elements['classic-ranking-list'].innerHTML;
            // fixada de jogadores sumiu: sobra a de bots + a da lista
            assert.strictEqual(count(markup, '>Gabriel<'), 1);
            assert.ok(markup.includes('Jog 55'));
            // Poll pagina 1 mantem paginas expandidas (merge dedup).
            const fresh = classicRankPageState(data, 60, 'gabriel');
            const merged = mergeClassicRankPage(
                classicRankCache.blitz, fresh);
            assert.strictEqual(merged.bots.length, 120);
            assert.strictEqual(merged.players.length, 60);
            assert.strictEqual(merged.bots_next_offset, 120);
            // Minha linha dentro da pagina: posicao certa, numeracao
            // de quem esta abaixo desce um (bot 30 vira #31).
            const inside = classicRankPageState({
                bots: botsPage(0, 60), players: [],
                player: { ...player, rank: 30, players_rank: 0 },
                bots_total: 711, bots_offset: 0,
                players_total: 0, players_offset: 0 }, 60, 'gabriel');
            renderClassicRankingData(inside, 'blitz');
            markup = elements['classic-ranking-list'].innerHTML;
            assert.strictEqual(count(markup, 'id="classic-player-entry"'), 1);
            assert.ok(markup.indexOf('#30') < markup.indexOf('Bot 30'));
            assert.ok(markup.includes('#31'));
            // Legado (back velho sem paginacao): 60 + Mostrar todos,
            // expandir mostra a escada inteira sem fetch.
            const legacy = classicRankPageState({
                bots: botsPage(0, 711), players: playersPage(0, 100),
                player: { ...player, players_rank: null } },
                60, 'gabriel');
            assert.strictEqual(legacy.legacy, true);
            classicRankCache.blitz = legacy;
            renderClassicRankingData(legacy, 'blitz');
            markup = elements['classic-ranking-list'].innerHTML;
            assert.strictEqual(count(markup, 'Bot '), 120); // 60 linhas x2 (alt+nome)
            assert.ok(markup.includes('Mostrar todos'));
            expandClassicRanking('blitz');
            markup = elements['classic-ranking-list'].innerHTML;
            assert.strictEqual(count(markup, 'Bot '), 1422); // 711 linhas
            // A4: fetch que resolve apos troca de conta nao grava
            // cache nem renderiza; clearRankingCaches limpa tudo.
            delete classicRankExpanded.blitz;
            let resolveFetch;
            global.fetch = () => new Promise(r => { resolveFetch = r; });
            const pending = loadClassicRanking();
            userData = { ...userData, username: 'outra' };
            sessionGeneration++;
            resolveFetch({ ok: true, json: async () => data });
            await pending;
            assert.strictEqual(classicRankCache.blitz._owner, 'gabriel');
            renderClassicRankingData(classicRankCache.blitz, 'blitz');
            clearRankingCaches();
            assert.deepStrictEqual(Object.keys(classicRankCache), []);
            assert.deepStrictEqual(Object.keys(onlineRankCache), []);
            assert.strictEqual(classicRankingLoadedMode, null);
            // Online: idem, resposta da conta anterior nao entra.
            let resolveOnline;
            global.fetch = () => new Promise(r => { resolveOnline = r; });
            const pendingOnline = loadOnlineRanking();
            userData = { ...userData, username: 'terceira' };
            sessionGeneration++;
            resolveOnline({ ok: true, json: async () => ({
                success: true, ranking: [],
                current_user_rank: 1, current_user_rating: 400 }) });
            await pendingOnline;
            assert.deepStrictEqual(Object.keys(onlineRankCache), []);
            console.log('bermuda ok');
        })().catch(e => { console.error(e); process.exit(1); });
        """
        self.assertIn("bermuda ok", run_node(script))

    def test_url_paginacao_e_legado_sem_parametros(self):
        body = function_body("loadClassicRanking")
        self.assertIn("CLASSIC_RANK_PAGE_SIZE, 0,", body)
        self.assertIn("CLASSIC_PLAYERS_PAGE_SIZE", body)
        url = function_body("classicRankingUrl")
        for param in ("bots_offset=", "bots_limit=", "players_offset=",
                      "players_limit="):
            self.assertIn(param, url)


class Ciclo4TailwindTest(unittest.TestCase):
    def test_classes_que_faltavam_existem(self):
        for cls in ("bg-rose-600", "hover\\:bg-rose-500", "min-h-\\[64px\\]",
                    "text-rose-400", "bg-amber-950\\/20", "bg-sky-700\\/80",
                    "sm\\:px-4", "xl\\:grid-cols-2", "border-amber-600",
                    "text-slate-700", "gap-x-3", "gap-y-2",
                    "from-amber-950\\/60", "via-slate-900\\/90",
                    "to-yellow-950\\/40", "ring-amber-300\\/70",
                    "bg-violet-500\\/20", "text-amber-50",
                    "hover\\:bg-red-800", "hover\\:bg-violet-600",
                    "hover\\:text-slate-100"):
            self.assertIn("." + cls, TW, cls)
        # safelist da config continua no arquivo gerado
        for frag in ("drop-shadow-\\[0_0_14px_rgba\\(251\\2c 191\\2c 36",
                     "drop-shadow-\\[0_0_25px_rgba\\(234\\2c 179\\2c 8",
                     "max-w-\\[min\\(96vw\\2c 560px\\)\\]"):
            self.assertIn(frag, TW, frag)

    def test_cobertura_classes_usadas(self):
        # Todo token de classe usado (class=/className/strings de
        # classes) existe no Tailwind regenerado ou no CSS proprio.
        # Dinamicos por prefixo (frame-${id} etc.) e ganchos de JS
        # (time-btn/picker-label) ficam de fora, como no relatorio.
        def css_escape(tok):
            out = ""
            for ch in tok:
                if ch == ",":
                    out += "\\2c "
                elif ch in "[]()#.%:/":
                    out += "\\" + ch
                else:
                    out += ch
            return out

        def simple_names(text):
            return {m.group(1).replace("\\", "")
                    for m in re.finditer(
                        r"\.((?:\\.|[a-zA-Z0-9_-])+)""", text)}

        all_css = TW + BETA_CSS + LEARN_CSS + ADMIN_CSS + (
            ROOT / "static" / "capybara-custom.css").read_text(
                encoding="utf-8")
        sources = [f for f in (ROOT / "templates").rglob("*.html")
                   if f.is_file()]
        sources += [f for f in (ROOT / "static").glob("*.js")
                    if f.name != "capybara-beta.js"]
        for f in sources:
            if f.suffix == ".html":
                for style in re.findall(
                        r"<style>(.*?)</style>",
                        f.read_text(encoding="utf-8"), re.S):
                    all_css += style
        defined = simple_names(all_css)
        prefixes = (
            "bg-", "text-", "border", "ring", "from-", "via-", "to-",
            "hover:", "focus:", "sm:", "md:", "lg:", "xl:", "min-h-",
            "min-w-", "max-h-", "max-w-", "grid-cols-", "grid-rows-",
            "col-span-", "row-span-", "gap-", "p-", "px-", "py-", "pt-",
            "pb-", "pl-", "pr-", "m-", "mx-", "my-", "mt-", "mb-",
            "ml-", "mr-", "w-", "h-", "rounded", "shadow", "font-",
            "items-", "justify-", "overflow-", "inset-", "top-",
            "left-", "right-", "bottom-", "z-", "opacity-", "scale-",
            "rotate-", "cursor-", "whitespace-", "break-", "leading-",
            "tracking-", "object-", "shrink", "basis-", "self-",
            "place-", "aspect-", "divide-", "space-x-", "space-y-",
            "outline-", "accent-", "drop-shadow", "animate-",
            "duration-", "ease-", "transition", "transform", "flex",
            "grid", "hidden", "block", "truncate", "relative",
            "absolute", "fixed", "sticky", "uppercase", "underline",
            "sr-only", "pointer-events-", "select-", "list-", "align-",
            "order-", "grow", "visible", "invisible", "static",
            "resize", "scroll-", "touch-", "backdrop-", "blur",
            "grayscale", "invert", "sepia", "filter", "fill-",
            "stroke-")
        hooks = {"time-btn", "picker-label"}
        tokens = {}
        for f in sources:
            txt = f.read_text(encoding="utf-8")
            chunks = re.findall(r'class="([^"]*)"', txt)
            chunks += re.findall(r"class='([^']*)'", txt)
            chunks += re.findall(r"className\s*=\s*'([^']*)'", txt)
            chunks += re.findall(r'className\s*=\s*"([^"]*)"', txt)
            chunks += re.findall(r"className\s*=\s*`([^`]*)`", txt)
            for s in re.findall(r"'([a-z0-9\-_:/\[\].%#(), ]+)'", txt):
                parts = s.split()
                if len(parts) >= 2 and all(
                        any(p.startswith(pref) for pref in prefixes)
                        or p in defined for p in parts):
                    chunks.append(s)
            for chunk in chunks:
                chunk = re.sub(
                    r"\$\{[^}]*\}",
                    lambda m: " ".join(
                        re.findall(r"'([^']*)'", m.group(0))), chunk)
                for raw in chunk.split():
                    tok = raw.strip("'\"`{}()?:;,")
                    if not tok or "$" in tok or "=" in tok \
                            or tok.endswith("-"):
                        continue
                    if "." in re.sub(r"\[[^\]]*\]", "", tok):
                        continue
                    if not (any(tok.startswith(p) for p in prefixes)
                            or tok in defined or tok in hooks):
                        continue
                    tokens.setdefault(tok, str(f.relative_to(ROOT)))
        missing = {
            tok: src for tok, src in tokens.items()
            if tok not in hooks and tok not in defined
            and ("." + css_escape(tok)) not in all_css}
        self.assertEqual(missing, {},
                         "classe usada sem regra (regenerar Tailwind?)")

    def test_bump_v_e_precache_sem_subir_versao(self):
        # Ciclo 12: beta.css tocado -> beta344 (molduras classicas/capas);
        # Ciclo 9: c9 (moldura Sakura/refeitas); kids/abc seguem c8;
        # tailwind/learning seguem beta344 (pin por asset).
        self.assertIn("/static/capybara-beta.css?v=beta345", HTML)
        self.assertIn("'/static/capybara-beta.css?v=beta345'", SW)
        for asset in ("capybara-tailwind.css",
                      "capybara-learning.css"):
            self.assertIn(f"/static/{asset}?v=beta345", HTML, asset)
            self.assertIn(f"'/static/{asset}?v=beta345'", SW, asset)
        for asset in ("capybara-kids.js", "capybara-abc.js"):
            self.assertIn(f"/static/{asset}?v=beta345", HTML, asset)
            self.assertIn(f"'/static/{asset}?v=beta345'", SW, asset)
        for asset in ("admin.css", "admin.js"):
            self.assertIn(f"/static/{asset}?v=beta345", ADMIN_HTML)
        # sem versao nova: cache do SW continua v339
        self.assertIn("capybara-beta-shell-v345'", SW)
        self.assertIn(r"beta${currentBeta}(c\\d+)?", SW)
        # animate-fade-in/abc-board-wrap resolvidos
        self.assertIn(".animate-fade-in { animation: capy-screen-in",
                      BETA_CSS)
        self.assertNotIn("abc-board-wrap", ABC_JS)


class Ciclo4A11yTest(unittest.TestCase):
    @staticmethod
    def contraste(fg, bg):
        def lum(hexcor):
            rgb = [int(hexcor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            rgb = [c / 12.92 if c <= 0.03928
                   else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
        hi, lo = sorted((lum(fg), lum(bg)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    def test_contraste_restante(self):
        for trecho in ("button.hover\\:bg-blue-500:hover",
                       "button.hover\\:bg-rose-500:hover",
                       "button.hover\\:bg-green-600:hover",
                       "button.hover\\:bg-red-600:hover",
                       "#user-avatar-initial",
                       "#cfg-avatar-preview-wrap"):
            self.assertIn(trecho, BETA_CSS)
        pares = [("#ffffff", "#1d4ed8"), ("#ffffff", "#9f1239"),
                 ("#ffffff", "#166534"), ("#ffffff", "#991b1b"),
                 ("#1c211c", "#d97706"), ("#ffffff", "#b45309"),
                 ("#ffffff", "#dc2626"), ("#fecaca", "#991b1b"),
                 ("#be185d", "#fff3f8"), ("#be185d", "#ffd9e8")]
        for fg, bg in pares:
            self.assertGreaterEqual(self.contraste(fg, bg), 4.5,
                                    f"{fg} sobre {bg}")
        self.assertIn("background: #d97706; color: #1c211c;", LEARN_CSS)
        self.assertIn(".abc-btn.ghost { background: #334155; "
                      "color: #fff; }", LEARN_CSS)
        self.assertIn(".abc-sq.dark .abc-rank", LEARN_CSS)
        self.assertIn("hover:bg-red-800", HTML)
        self.assertEqual(HTML.count("bg-red-600 font-bold text-white"), 4)

    def test_tablist_pressed_grid(self):
        for trecho in ('id="gift-tab-banners" type="button" role="tab"',
                       'id="gift-items-grid" role="tabpanel"',
                       'id="achievements-tab-titles" type="button" '
                       'role="tab"',
                       'id="achievements-seals" role="tabpanel"',
                       'id="achievements-diplomas" role="tabpanel"',
                       'id="achievements-showcase" role="tabpanel"',
                       'aria-hidden="true"><div '
                       'id="achievements-progress-bar"'):
            self.assertIn(trecho, HTML)
        self.assertIn("btn.setAttribute('aria-selected'",
                      function_body("showGiftCategory"))
        self.assertIn("btn.setAttribute('aria-selected'",
                      function_body("showAchievementsTab"))
        # grupos .choice com estado inicial + toggle
        for btn in ("play-type-bot", "color-btn-white",
                    "link-kind-friendly", "rank-mode-blitz"):
            self.assertIn(f'id="{btn}" aria-pressed="true"', HTML)
        self.assertGreaterEqual(HTML.count('aria-pressed="false"'), 20)
        for func in ("setPlayType", "setPreMatchColor", "setPreMatchTime",
                     "setCustomPreMatchTime", "updateLinkRatingKindUI",
                     "paintDirectChallengeTime", "selectRankMode"):
            self.assertIn("aria-pressed", function_body(func), func)
        self.assertIn("aria-pressed", KIDS_JS)
        # grid sem gridcell vira group nos tres tabuleiros
        for texto in (HTML, KIDS_JS, ABC_JS):
            self.assertNotIn('role="grid"', texto)
        self.assertIn('id="coords-board"', HTML)
        self.assertIn('role="group" aria-label="Coordenadas"', HTML)
        # admin: abas de verdade + rotulos
        self.assertEqual(ADMIN_HTML.count('role="tab"'), 5)
        self.assertEqual(ADMIN_HTML.count('role="tabpanel"'), 5)
        for label in ("Buscar usuário", "Filtrar usuários",
                      "Ordenar usuários", "Buscar bug",
                      "Filtrar por status", "Filtrar por severidade"):
            self.assertIn(f'aria-label="{label}"', ADMIN_HTML)
        self.assertIn("aria-selected", ADMIN_JS)
        self.assertIn("ArrowRight", ADMIN_JS)
        # amigo sem onclick duplicado; select do presente nao e
        # aria-hidden focavel
        self.assertNotIn(
            "onclick=\"openPlayerProfile('${inlineArg(friend)}')\" "
            "class=\"flex cursor-pointer", HTML)
        self.assertIn('id="gift-item-select" class="hidden" '
                      'tabindex="-1"', HTML)
        # rotulo da coluna h do Kids
        self.assertIn("'abcdefgh'[f]", KIDS_JS)

    def test_foco_e_alvos_44px(self):
        self.assertIn(":focus-visible { outline: 3px solid var(--sky);",
                      ADMIN_CSS)
        self.assertIn(".input-ctrl:focus, .refresh-control select:focus",
                      ADMIN_CSS)
        self.assertIn("min-height: 44px; }", ADMIN_CSS)
        self.assertIn(".kids-sq:focus-visible, .abc-sq:focus-visible,",
                      LEARN_CSS)
        self.assertIn("outline: 3px solid #be185d; "
                      "outline-offset: -3px;", LEARN_CSS)
        self.assertIn("a:focus-visible { outline: 3px solid #e0a234;",
                      LEGAL)
        self.assertIn(".back, footer a { display: inline-flex;",
                      LEGAL)
        self.assertIn("min-height: 44px; padding-inline: 4px;", LEGAL)
        self.assertIn('<summary class="flex min-h-[44px] cursor-pointer '
                      'items-center', HTML)

    def test_autocomplete_senhas(self):
        self.assertIn('id="reg-username" name="username"', HTML)
        self.assertIn('id="reg-password" name="password"', HTML)
        trecho = HTML[HTML.index('id="reg-password"'):][:220]
        self.assertIn('autocomplete="new-password"', trecho)
        self.assertIn('id="current-password-input" '
                      'name="current-password"', HTML)
        self.assertIn('id="new-password-input" name="new-password"',
                      HTML)
        self.assertIn('id="new-club-password" autocomplete="off"', HTML)
        self.assertIn("input.autocomplete = options.autocomplete "
                      "|| 'off';", HTML)
        self.assertEqual(
            HTML.count("autocomplete: 'current-password'"), 3)


class Ciclo4CssMortoTest(unittest.TestCase):
    def test_morto_removido_dinamicos_intactos(self):
        self.assertNotIn("tutorial-screen", HTML)
        self.assertNotIn("tutorial-screen", BETA_CSS)
        self.assertNotIn(".board-arrow {", HTML)
        self.assertNotIn('class="camargo-guide"', HTML)
        self.assertNotIn("camargo-shadow", HTML)
        self.assertNotIn("clock-main", HTML)
        self.assertNotIn("#bot-picker", BETA_CSS)
        for morto in (".kids-soon-tag", ".kids-phase.soon",
                      ".menu-kids-btn"):
            self.assertNotIn(morto, LEARN_CSS)
        # dinamicos/ganchos/chessboard.js nao sao mortos
        for vivo in ("frame-${", "diploma-scroll--${", "piece-${",
                     "effect-${", "white-1e1d7", "black-3c85d",
                     "notation-", "time-btn", "picker-label",
                     "tutorial-return-control", "guide-tour"):
            self.assertIn(vivo, HTML, vivo)
        beta_js = (ROOT / "static" / "capybara-beta.js").read_text(
            encoding="utf-8")
        self.assertIn("capybara-guide-", beta_js)


if __name__ == "__main__":
    unittest.main()
