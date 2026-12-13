// Beta 140 (300#245): promocao/premove testados extraindo as funcoes
// reais do template e rodando num vm com stubs minimos.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let failures = 0;
function check(cond, label) {
  console.log((cond ? 'ok   ' : 'FALHA'), label);
  if (!cond) failures += 1;
}

const html = fs.readFileSync(
  path.join(__dirname, '..', 'templates', 'index.html', 'index.html'), 'utf8');

function extract(startMarker, endMarker) {
  const start = html.indexOf(startMarker);
  const end = html.indexOf(endMarker, start);
  if (start < 0 || end < 0) throw new Error('trecho nao encontrado: ' + startMarker);
  return html.slice(start, end);
}
const code = extract('function queuePremove(', 'function cancelPendingConfirm(')
  + extract('function showPromotionModal(', 'function sendGameMoveToServer(');

function makeWorld(overrides = {}) {
  const calls = { sent: [], staged: [], shown: [], sync: 0, illegal: [] };
  const modal = { classList: { add() {}, remove() {} } };
  const sandbox = {
    console,
    matchActive: true,
    clockExpiredShown: false,
    spectatorMode: false,
    MAX_PREMOVES: 2,
    queuedPremoves: [],
    pendingPromotionMove: null,
    exploreSelected: null,
    userData: { confirm_moves: false },
    window: {},
    document: { getElementById: () => modal, querySelectorAll: () => [] },
    pieceSrc: (k) => '/static/pieces/' + k + '.svg',
    localBoardFinished: () => false,
    isMyTurnNow: () => false,
    premoveTargets: () => ['e8', 'e4'],
    premovePieceAt: () => ({ type: 'p', color: 'w' }),
    localizeStaticPhrase: (s) => s,
    showIllegalWarning: (s) => calls.illegal.push(s),
    showTranslated: (id) => calls.shown.push(id),
    renderPremoves: () => {},
    sfxClick: () => {},
    syncBoardPosition: () => { calls.sync += 1; },
    paintExploreSelection: () => {},
    applyExploreMove: (...args) => { calls.explore = args; },
    stageMoveForConfirmation: (uci) => calls.staged.push(uci),
    sendGameMoveToServer: (uci) => calls.sent.push(uci),
    game: { moves: () => [{ to: 'e8', promotion: 'n' }, { to: 'e8', promotion: 'q' }] },
    ...overrides,
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox);
  return { sandbox, calls };
}

// Premove que promove abre o modal e nao enfileira dama automatica.
let w = makeWorld();
check(w.sandbox.queuePremove('e7', 'e8') === false, 'premove promocao nao enfileira sem escolha');
check(w.sandbox.queuedPremoves.length === 0, 'fila vazia enquanto escolhe');
check(w.calls.shown.includes('promotion-modal'), 'modal de promocao abre');
check(w.sandbox.pendingPromotionMove.premove === true, 'pending marcado premove');
w.sandbox.confirmPromotionPiece('n');
check(w.sandbox.queuedPremoves.length === 1
  && w.sandbox.queuedPremoves[0].promotion === 'n', 'enfileira com a peca escolhida (cavalo)');
check(w.calls.sent.length === 0, 'nada enviado fora da vez');

// Cancelar nao envia, nao enfileira e repoe o tabuleiro.
w = makeWorld();
w.sandbox.queuePremove('e7', 'e8');
w.sandbox.cancelPromotion();
check(w.sandbox.pendingPromotionMove === null, 'cancelar limpa pending');
check(w.sandbox.queuedPremoves.length === 0 && w.calls.sent.length === 0,
  'cancelar nao enfileira nem envia');
check(w.calls.sync === 1, 'cancelar chama syncBoardPosition');

// Vez chegou enquanto escolhia: envia direto com a peca escolhida.
w = makeWorld();
w.sandbox.queuePremove('e7', 'e8');
w.sandbox.isMyTurnNow = () => true;
w.sandbox.confirmPromotionPiece('n');
check(w.calls.sent.join() === 'e7e8n', 'vez chegou: envia direto e7e8n');
check(w.sandbox.queuedPremoves.length === 0, 'vez chegou: nao enfileira');

// Vez chegou com confirmar-lance ligado: vai para confirmacao.
w = makeWorld({ userData: { confirm_moves: true } });
w.sandbox.queuePremove('e7', 'e8');
w.sandbox.isMyTurnNow = () => true;
w.sandbox.confirmPromotionPiece('q');
check(w.calls.staged.join() === 'e7e8q' && w.calls.sent.length === 0,
  'confirm_moves respeitado no envio direto');

// Promocao normal (na vez) segue enviando; exploracao aplica na revisao.
w = makeWorld();
w.sandbox.pendingPromotionMove = { source: 'a7', target: 'a8' };
w.sandbox.confirmPromotionPiece('r');
check(w.calls.sent.join() === 'a7a8r', 'promocao normal envia a7a8r');
w.sandbox.pendingPromotionMove = { source: 'a7', target: 'a8', explore: true };
w.sandbox.confirmPromotionPiece('b');
check(w.calls.explore.join() === 'a7,a8,b', 'exploracao aplica com a peca escolhida');
w.sandbox.pendingPromotionMove = { source: 'a7', target: 'a8', explore: true };
w.sandbox.exploreSelected = 'a7';
w.sandbox.cancelPromotion();
check(w.sandbox.exploreSelected === null, 'cancelar exploracao limpa selecao');

console.log(failures ? `\n${failures} falhas` : '\nTODOS OK');
process.exit(failures ? 1 : 0);
