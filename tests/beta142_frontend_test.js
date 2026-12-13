/* Beta 142 (frente frontend): Estudos — subpromocao possivel,
   cache de puzzles por tema, tabuleiro reaproveitado e timers so
   com puzzle ativo. Roda com node, sem DOM real. */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const root = path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'static', 'capybara-studies.js'), 'utf8');

class FakeEl {
  constructor(tag) {
    this.tagName = String(tag || 'div').toUpperCase();
    this.children = [];
    this.dataset = {};
    this.style = {};
    this.textContent = '';
    this.className = '';
    this._classes = new Set();
    this._listeners = {};
    this._queryCache = {};
    const self = this;
    this.classList = {
      add(...names) { names.forEach(n => self._classes.add(n)); },
      remove(...names) { names.forEach(n => self._classes.delete(n)); },
      toggle(name, on) { if (on) self._classes.add(name); else self._classes.delete(name); },
      contains(name) { return self._classes.has(name); },
    };
  }
  set innerHTML(value) { this._html = value; if (!value) this.children = []; }
  get innerHTML() { return this._html || ''; }
  appendChild(child) { this.children.push(child); child.parentElement = this; return child; }
  remove() {
    if (this.parentElement) {
      const i = this.parentElement.children.indexOf(this);
      if (i >= 0) this.parentElement.children.splice(i, 1);
    }
  }
  setAttribute(name, value) { this[name] = value; }
  getAttribute(name) { return this[name] || null; }
  addEventListener(name, fn) { (this._listeners[name] = this._listeners[name] || []).push(fn); }
  click() { (this._listeners.click || []).forEach(fn => fn({ target: this })); }
  querySelector(sel) {
    if (!this._queryCache[sel]) this._queryCache[sel] = new FakeEl('span');
    return this._queryCache[sel];
  }
  querySelectorAll() { return []; }
  closest() { return null; }
  focus() { documentStub.activeElement = this; }
}

const byId = {};
const documentStub = {
  readyState: 'complete',
  hidden: false,
  activeElement: null,
  body: new FakeEl('body'),
  getElementById(id) { return byId[id] || (byId[id] = new FakeEl('div')); },
  createElement(tag) { return new FakeEl(tag); },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
};

// Puzzle cuja resposta e subpromocao a cavalo (a7a8n): antes da
// Beta 142 era impossivel acertar, a promocao virava dama sempre.
let themeReads = 0;
function puzzle(id, theme, fen, moves) {
  const obj = { id, fen, moves, accepts: [] };
  Object.defineProperty(obj, 'theme', { get() { themeReads += 1; return theme; } });
  return obj;
}
const puzzles = [
  puzzle('attack-1', 'attack', '8/P7/8/8/8/8/k6K/8 w - - 0 1', ['a7a8n']),
  puzzle('defense-1', 'defense', '8/8/8/8/8/8/k6K/8 w - - 0 1', ['h2h3']),
];

// Chess minimo: so o que Estudos usa neste fluxo.
class FakeChess {
  constructor(fen) { this._fen = fen || '8/8/8/8/8/8/8/8 w - - 0 1'; }
  fen() { return this._fen; }
  turn() { return this._fen.split(' ')[1] || 'w'; }
  get(square) {
    if (square === 'a7') return { type: 'p', color: 'w' };
    if (square === 'h2') return { type: 'k', color: 'w' };
    return null;
  }
  moves(opts) {
    if (opts && opts.square === 'a7') {
      return ['q', 'r', 'b', 'n'].map(p => ({ from: 'a7', to: 'a8', promotion: p }));
    }
    return [];
  }
  move(m) { return { san: m.from + m.to + (m.promotion || '') }; }
  history() { return []; }
}

let boardsCreated = 0;
let boardPositions = 0;
function FakeChessboard() {
  boardsCreated += 1;
  return {
    position() { boardPositions += 1; },
    resize() {},
    destroy() {},
  };
}

const activeIntervals = new Map();
let nextIntervalId = 1;
const storage = new Map();
const context = {
  console,
  document: documentStub,
  localStorage: {
    getItem: k => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: k => storage.delete(k),
  },
  Chess: FakeChess,
  Chessboard: FakeChessboard,
  fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve({}) }),
  setInterval(fn, ms) { const id = nextIntervalId++; activeIntervals.set(id, ms); return id; },
  clearInterval(id) { activeIntervals.delete(id); },
  setTimeout,
  clearTimeout,
  Date,
  Math,
  JSON,
  Promise,
};
context.window = context;
context.window.CAPYBARA_PUZZLES = puzzles;
context.window.CAPYBARA_GAMBITS = [];
context.window.__capybaraStudyState = () => ({ username: 'teste', language: 'pt' });
context.window.pieceSrc = piece => '/static/pieces/' + piece + '.svg';
context.window.addEventListener = () => {};
// Views de gambito nascem ocultas no HTML real.
['study-gambit-view', 'study-gambits-view', 'study-puzzle-view'].forEach(id =>
  documentStub.getElementById(id).classList.add('hidden'));
vm.createContext(context);
vm.runInContext(source, context);

// Menu aberto: nenhum timer de Estudos vivo (300#285).
context.window.CapybaraStudies.open();
assert.strictEqual(activeIntervals.size, 0, 'menu sem timers eternos');
// Cache por tema: theme lido 1x por puzzle, nao a cada render (300#287).
assert.strictEqual(themeReads, puzzles.length, 'puzzles agrupados uma vez so');

const themesGrid = byId['study-themes'];
assert.strictEqual(themesGrid.children.length, 10, '10 temas renderizados');
themesGrid.children[0].click(); // tema attack -> puzzle a7a8n
assert.strictEqual(boardsCreated, 1, 'tabuleiro criado');
assert.strictEqual(activeIntervals.size, 2, 'timers so com puzzle ativo');

// Clica a7 -> a8: abre o seletor de promocao (300#290).
const boardEl = byId['study-board'];
function boardClick(square) {
  const target = { closest: () => ({ dataset: { square } }) };
  (boardEl._listeners.click || []).forEach(fn => fn({ target }));
}
boardClick('a7');
boardClick('a8');
const overlay = documentStub.body.children.find(el => el.className === 'study-promotion-overlay');
assert.ok(overlay, 'seletor de promocao abriu');
const card = overlay.children[0];
const pieceButtons = card.children[1].children;
assert.strictEqual(pieceButtons.length, 4, 'dama/torre/bispo/cavalo');
pieceButtons[3].click(); // cavalo = resposta do puzzle
assert.ok(!documentStub.body.children.includes(overlay), 'seletor fechou');
assert.ok(String(byId['study-status'].textContent).includes('Resolvido'),
  'subpromocao a cavalo resolveu o puzzle: ' + byId['study-status'].textContent);
assert.strictEqual(activeIntervals.size, 0, 'timers param ao concluir');

// Proximo puzzle (mesma orientacao/skin): reaproveita o tabuleiro.
byId['study-next-button'].click();
assert.strictEqual(boardsCreated, 1, 'tabuleiro reaproveitado entre puzzles');
assert.ok(boardPositions >= 1, 'posicao trocada no tabuleiro vivo');

console.log('beta142_frontend_test: ok');
