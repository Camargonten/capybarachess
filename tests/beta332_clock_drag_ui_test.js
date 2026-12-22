const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const rootDir = path.join(__dirname, '..');
const html = fs.readFileSync(path.join(rootDir, 'templates', 'index.html', 'index.html'), 'utf8');
const css = fs.readFileSync(path.join(rootDir, 'static', 'capybara-beta.css'), 'utf8');

function extractBetween(src, startMarker, endMarker) {
    const start = src.indexOf(startMarker);
    assert(start !== -1, `Marcador inicial nao encontrado: ${startMarker}`);
    const end = src.indexOf(endMarker, start);
    assert(end !== -1, `Marcador final nao encontrado: ${endMarker}`);
    return src.slice(start, end);
}

// 1) CSS: abaixo de 1 minuto mostra .clock-ms via .show-ms (e nao so <= 20s .urgent)
assert(css.includes('.clock-display:not(.show-ms):not(.urgent) .clock-ms { visibility: hidden; }'),
    'CSS deve exibir .clock-ms quando .show-ms esta ativo (< 1 min)');
assert(css.includes('#post-game-actions-scroll'),
    'CSS deve conter #post-game-actions-scroll para isolar #btn-return-menu');
assert(css.includes('#btn-return-menu { order: -1; flex: none; }'),
    'CSS deve manter #btn-return-menu fora da rolagem no topo');

// 2) HTML: #btn-return-menu fora de #post-game-actions-scroll
const postGameBlock = extractBetween(html, 'id="post-game-controls"', 'id="spectator-controls"');
const scrollIdx = postGameBlock.indexOf('id="post-game-actions-scroll"');
const returnIdx = postGameBlock.indexOf('id="btn-return-menu"');
assert(returnIdx !== -1 && scrollIdx !== -1 && returnIdx < scrollIdx,
    '#btn-return-menu deve ficar antes e fora de #post-game-actions-scroll');

// 3) Simulacao em VM do relogio Bullet, premove, animacao e < 1 min
let fakeNow = 10000;
const postedMoves = [];
const classSet = (initial = []) => {
    const s = new Set(initial);
    return {
        add: (...xs) => xs.forEach(x => s.add(x)),
        remove: (...xs) => xs.forEach(x => s.delete(x)),
        contains: x => s.has(x),
        toggle: (x, force) => {
            if (force === undefined) {
                if (s.has(x)) s.delete(x); else s.add(x);
            } else if (force) s.add(x);
            else s.delete(x);
        }
    };
};

const mkClockEl = () => ({
    classList: classSet(['clock-display']),
    children: [{ textContent: '01:00' }, { textContent: '.00' }],
    __paintedClockKey: null
});
const pClock = mkClockEl();
const oppClock = mkClockEl();
const claimBtn = { classList: classSet(['hidden']) };

const context = {
    console,
    Math,
    Number,
    String,
    Array,
    Object,
    Set,
    JSON,
    Date,
    encodeURIComponent,
    performance: { now: () => fakeNow },
    document: {
        hidden: false,
        body: { classList: classSet([]) },
        getElementById: (id) => {
            if (id === 'clock-player') return pClock;
            if (id === 'clock-opponent') return oppClock;
            if (id === 'btn-claim-victory') return claimBtn;
            if (id === 'beta-cancel-premove') return { classList: classSet(['hidden']) };
            if (id === 'premove-status') return { classList: classSet(['hidden']), innerText: '' };
            if (id === 'board') return null;
            return null;
        },
        querySelectorAll: () => [],
        querySelector: () => null,
    },
    window: {
        matchMedia: () => ({ matches: false }),
        AbortController: undefined,
    },
    setTimeout: (fn, ms) => ({ fn, ms }),
    clearTimeout: () => {},
    setInterval: () => 1,
    clearInterval: () => {},
    cancelAnimationFrame: () => {},
    fetch: (url, opts) => {
        if (url.includes('/move')) postedMoves.push(JSON.parse(opts.body));
        return new Promise(() => {});
    },
    userData: { username: 'biel', confirm_moves: false },
    activeGameMeta: null,  // Beta 348: botClockAtFloor le a meta (harness acompanha)
    currentGameId: 'g-bullet-1',
    currentGameHistory: [],
    playerColorChoice: 'white',
    spectatorMode: false,
    matchActive: true,
    clockEnabled: true,
    clockExpiredShown: false,
    localTerminalFreeze: false,
    playerTime: 45.0,
    opponentTime: 65.0,
    increment: 1,
    clockAnchorAt: 10000,
    timerInterval: null,
    lastLowTimeTick: -1,
    moveTimesInitialSeconds: 60,
    queuedPremoves: [],
    board: { position: () => {} },
    game: (() => {
        let turn = 'w';
        let fen = 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1';
        return {
            turn: () => turn,
            fen: () => fen,
            get: (sq) => (sq === 'd2' ? { type: 'p', color: 'w' } : null),
            moves: () => [{ to: 'd4', san: 'd4', flags: 'b' }],
            move: ({ from, to }) => {
                turn = turn === 'w' ? 'b' : 'w';
                fen = 'rnbqkbnr/pppppppp/8/8/3PP3/8/PPP2PPP/RNBQKBNR b KQkq - 0 1';
                return { from, to, san: 'd4', flags: 'b' };
            },
            load: (f) => { fen = f; turn = f.split(' ')[1]; },
            game_over: () => false,
            in_checkmate: () => false,
            in_draw: () => false,
            in_stalemate: () => false,
            in_threefold_repetition: () => false,
            insufficient_material: () => false
        };
    })(),
    localBoardFinished: () => false,
    isMyTurnNow: () => context.game.turn() === 'w',
    setBoardPosition: () => 275,
    renderPremoves: () => {},
    playMoveSoundForSan: () => {},
    cleanBoardTooltips: () => {},
    renderMoveHistoryTable: () => {},
    stopFirstMoveGuard: () => {},
    showIllegalWarning: (msg) => { throw new Error('Illegal warning inesperado: ' + msg); },
    syncBoardPosition: () => {},
    localizeStaticPhrase: (s) => s,
    translateFeaturePhrase: (s) => s,
    announceBoard: () => {},
    showClockExpiredState: () => {},
    checkTimeoutServer: () => {},
    stopSpectatorClock: () => {},
};
vm.createContext(context);

const sendMoveSlice = extractBetween(html, 'function sendGameMoveToServer(moveUci', 'function samePosition(');
const postMoveSlice = extractBetween(html, 'function postMoveRequest(moveUci', 'function syncBoardPosition()');
const execPremoveSlice = extractBetween(html, 'function executePremove()', 'function bindArrowDrawing()');
// Extrai especificamente as funcoes de relogio (setClocks .. updateClocks)
const clockFuncs = extractBetween(html, 'let turnStartedAt = performance.now();', 'const wholeSeconds = Math.ceil(playerTime);')
    + '\n}';
vm.runInContext(clockFuncs, context);
vm.runInContext(sendMoveSlice, context);
vm.runInContext(postMoveSlice, context);
vm.runInContext(execPremoveSlice, context);

// Teste 3A: Ao chegar lance do adversario com animacao de 275ms, o relogio NAO desce durante os 275ms!
context.currentGameHistory = [{ uci: 'e7e5', san: 'e5', turn: 'b' }];
context.setClocks(45.0, 65.0, 275);
context.updateClocks();

assert(pClock.classList.contains('show-ms'), 'Abaixo de 60s (45s) deve ativar .show-ms para mostrar centesimos');
assert(!oppClock.classList.contains('show-ms'), 'Acima de 60s (65s) nao deve ativar .show-ms');
assert.strictEqual(pClock.children[0].textContent, '00:45');
assert.strictEqual(pClock.children[1].textContent, '.00');

fakeNow += 250; // ainda dentro da animacao de 275ms!
context.advanceClocks();
assert.strictEqual(context.playerTime, 45.0, 'Tempo do jogador NAO pode descer durante a animacao do adversario (250ms < 275ms)');

fakeNow += 225; // agora 250 + 225 = 475ms -> 200ms apos o fim da animacao (275ms)
context.advanceClocks();
assert(Math.abs(context.playerTime - 44.8) < 1e-6, `Tempo deve descontar exatamente 0.2s apos fim da animacao; obtido ${context.playerTime}`);

// Teste 3B: Premove nao desconta tempo e envia is_premove: true e client_elapsed_ms: 0
context.playerTime = 45.0;
context.game.load('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 1');
context.currentGameHistory = [{ uci: 'c7c5', san: 'c5', turn: 'b' }];
context.setClocks(45.0, 64.0, 275);
fakeNow += 275; // fim da animacao
context.queuedPremoves = [{ from: 'd2', to: 'd4', pieceType: 'p', pieceColor: 'w' }];
context.executePremove();

assert.strictEqual(context.playerTime, 46.0, 'Premove em 1+1 nao pode descontar tempo (45 + 1s inc = 46.0)');
assert.strictEqual(postedMoves.length, 1);
assert.strictEqual(postedMoves[0].is_premove, true, 'Premove deve enviar is_premove: true ao servidor');
assert.strictEqual(postedMoves[0].client_elapsed_ms, 0, 'Premove deve enviar client_elapsed_ms: 0');

// Teste 4: Verificar presence de dragstart prevention e limiar 6px + !moved snap-back no codigo
const bindDragSlice = extractBetween(html, 'function bindClickToMove()', 'function localBoardFinished()');
assert(bindDragSlice.includes("addEventListener('dragstart'"), 'bindClickToMove deve bloquear dragstart nativo');
assert(bindDragSlice.includes('Math.hypot(dx, dy) < 6'), 'Arrasto com mouse deve iniciar com limiar responsivo de 6px');
assert(bindDragSlice.includes('if (!moved)'), 'Arrasto valido nao deve fazer snap-back para origem');

// Teste 5: Verificar que loadAchievementsArea preserva showcase_limit e raridades existem
assert(html.includes('showcase_limit: safeNum(data && data.showcase_limit) || 3'), 'loadAchievementsArea deve preservar showcase_limit');
assert(html.includes("lendario:") && html.includes("epico:") && html.includes("raro:") && html.includes("comum:"),
    'Skins de raridade dos diplomas devem existir');

// Teste 3C: Partida 1+0 contra bot (increment = 0) -> tempo do bot e do jogador NUNCA sobem!
context.increment = 0;
context.currentGameId = 'g-bot-1plus0';
context.currentGameHistory = [{ uci: 'e2e4', san: 'e4', turn: 'w' }];
context.game.load('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1');
context.setClocks(58.0, 40.0, 0, { reset: true });
assert.strictEqual(context.opponentTime, 40.0);

// Bot fica pensando 2.5s na tela do jogador (40.0 -> 37.5)
fakeNow += 2500;
context.advanceClocks();
assert(Math.abs(context.opponentTime - 37.5) < 1e-6, 'Bot deve cair para 37.5s na tela');

// Servidor responde com bot_time=39.8s (ex.: resgate ou atraso de rede) e lance do bot no historico
context.currentGameHistory = [
    { uci: 'e2e4', san: 'e4', turn: 'w' },
    { uci: 'e7e5', san: 'e5', turn: 'b' }
];
context.game.load('rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2');
context.setClocks(58.0, 39.8, 275);
assert(context.opponentTime <= 37.5 + 1e-6,
    `Em 1+0 o tempo do bot NUNCA pode subir de 37.5 para 39.8 (ficou ${context.opponentTime})`);

// Takeback ({ reset: true }) permite restaurar o relogio anterior
context.setClocks(59.0, 41.0, 0, { reset: true });
assert.strictEqual(context.opponentTime, 41.0, 'Takeback com reset deve restaurar o relogio');

console.log('beta332_clock_drag_ui_test: OK');
