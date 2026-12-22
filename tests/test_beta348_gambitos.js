// Beta 348: Estudos/gambitos — clicar numa linha/armadilha ensina lance
// a lance antes do exercício. Varredura completa das 100 variantes num
// DOM mínimo (padrão dos testes frontend): lição até o 1º exercício,
// repetir, exercícios só do bloco x/5, ideia só após tentativa,
// continuação ao acertar, progresso e rótulos. A legalidade/mate das
// linhas é provada em tests/test_beta348_gambitos.py (python-chess);
// aqui o Chess é mínimo (aplica UCI e gera SAN aproximado, sem xeque).
// Rode com: node tests/test_beta348_gambitos.js
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..');
let failures = 0;
function check(cond, label) {
  if (!cond) { failures += 1; console.log('FALHA', label); }
  return cond;
}
function ok(label) { console.log('ok   ', label); }

// ---------- DOM mínimo ----------
class FakeEl {
  constructor(tag) {
    this.tagName = (tag || 'div').toUpperCase();
    this.children = [];
    this.parent = null;
    this.listeners = {};
    this.dataset = {};
    this.style = {};
    this._text = '';
    this._html = '';
    this.disabled = false;
    this.offsetWidth = 100;
    this.clientWidth = 320;
    const classes = new Set();
    this._classes = classes;
    this.classList = {
      add: (...cs) => cs.forEach(c => classes.add(c)),
      remove: (...cs) => cs.forEach(c => classes.delete(c)),
      contains: c => classes.has(c),
      toggle: (c, force) => {
        const on = force === undefined ? !classes.has(c) : !!force;
        if (on) classes.add(c); else classes.delete(c);
        return on;
      },
    };
  }
  set className(value) {
    this._classes.clear();
    String(value).split(/\s+/).filter(Boolean)
      .forEach(c => this._classes.add(c));
  }
  get className() { return [...this._classes].join(' '); }
  set textContent(value) { this._text = String(value); this.children = []; }
  get textContent() {
    return this._text + this.children.map(c => c.textContent).join('');
  }
  set innerHTML(value) {
    this._html = String(value);
    this.children = [];
    this._text = '';
    // Só o bastante para os cards (strong/small/span criados por string).
    for (const m of this._html.matchAll(/<(strong|small|span)\b[^>]*>/g)) {
      this.appendChild(new FakeEl(m[1]));
    }
  }
  get innerHTML() { return this._html; }
  appendChild(child) { child.parent = this; this.children.push(child); return child; }
  remove() {
    if (this.parent) {
      this.parent.children = this.parent.children.filter(c => c !== this);
      this.parent = null;
    }
  }
  setAttribute(name, value) { this['attr_' + name] = value; }
  removeAttribute(name) { delete this['attr_' + name]; }
  getAttribute(name) { return this['attr_' + name] ?? null; }
  addEventListener(type, fn) {
    (this.listeners[type] = this.listeners[type] || []).push(fn);
  }
  dispatch(type, event) {
    const ev = event || { target: this, stopPropagation() {}, preventDefault() {} };
    (this.listeners[type] || []).slice().forEach(fn => fn(ev));
  }
  click() { this.dispatch('click'); }
  focus() { documentStub.activeElement = this; }
  querySelector(tag) {
    for (const child of this.children) {
      if (child.tagName === tag.toUpperCase()) return child;
      const found = child.querySelector(tag);
      if (found) return found;
    }
    return null;
  }
  querySelectorAll() { return []; }
  closest() { return null; }
}
const byId = {};
const documentStub = {
  readyState: 'complete',
  hidden: false,
  activeElement: null,
  body: new FakeEl('body'),
  getElementById(id) {
    if (!byId[id]) { byId[id] = new FakeEl('div'); byId[id].id = id; }
    return byId[id];
  },
  createElement(tag) { return new FakeEl(tag); },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  addEventListener() {},
};
const $ = id => documentStub.getElementById(id);

// ---------- Chess mínimo (aplica UCI; SAN sem +/#) ----------
class ChessStub {
  constructor(fen) {
    this.board = {};
    this.hist = [];
    const start = fen ||
      'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
    const [rows, turn] = start.split(' ');
    this.turnColor = turn || 'w';
    rows.split('/').forEach((row, r) => {
      let file = 0;
      for (const ch of row) {
        if (/\d/.test(ch)) { file += Number(ch); continue; }
        const square = 'abcdefgh'[file] + (8 - r);
        this.board[square] = {
          type: ch.toLowerCase(),
          color: ch === ch.toUpperCase() ? 'w' : 'b',
        };
        file += 1;
      }
    });
  }
  turn() { return this.turnColor; }
  get(square) { return this.board[square] || null; }
  history() { return this.hist.slice(); }
  fen() {
    let out = '';
    for (let rank = 8; rank >= 1; rank--) {
      let empty = 0;
      for (const file of 'abcdefgh') {
        const piece = this.board[file + rank];
        if (!piece) { empty += 1; continue; }
        if (empty) { out += empty; empty = 0; }
        out += piece.color === 'w' ? piece.type.toUpperCase() : piece.type;
      }
      if (empty) out += empty;
      if (rank > 1) out += '/';
    }
    return out + ' ' + this.turnColor + ' - - 0 1';
  }
  moves(opts) {
    const piece = opts && this.get(opts.square);
    if (!piece || piece.type !== 'p') return [];
    const rank = piece.color === 'w' ? '8' : '1';
    return [...'abcdefgh'].map(f => ({ to: f + rank, promotion: 'q' }));
  }
  move({ from, to, promotion }) {
    const piece = this.board[from];
    if (!piece || piece.color !== this.turnColor) return null;
    let captured = this.board[to] ? this.board[to].type : undefined;
    const flags = [];
    // En passant: peão na diagonal para casa vazia.
    if (piece.type === 'p' && from[0] !== to[0] && !this.board[to]) {
      captured = 'p';
      delete this.board[to[0] + from[1]];
      flags.push('e');
    }
    if (captured) flags.push('c');
    if (piece.type === 'k' && Math.abs(to.charCodeAt(0) - from.charCodeAt(0)) === 2) {
      flags.push(to[0] === 'g' ? 'k' : 'q');
      const rank = from[1];
      const rookFrom = (to[0] === 'g' ? 'h' : 'a') + rank;
      const rookTo = (to[0] === 'g' ? 'f' : 'd') + rank;
      this.board[rookTo] = this.board[rookFrom];
      delete this.board[rookFrom];
    }
    delete this.board[from];
    const promoted = piece.type === 'p' && (to[1] === '8' || to[1] === '1');
    if (promoted) flags.push('p');
    this.board[to] = {
      type: promoted ? (promotion || 'q') : piece.type,
      color: piece.color,
    };
    const san = flags.includes('k') ? 'O-O' : flags.includes('q') ? 'O-O-O'
      : (piece.type === 'p' ? (captured ? from[0] : '')
        : piece.type.toUpperCase()) +
        (captured ? 'x' : '') + to +
        (promoted ? '=' + (promotion || 'q').toUpperCase() : '');
    this.hist.push(san);
    this.turnColor = this.turnColor === 'w' ? 'b' : 'w';
    return {
      san, piece: piece.type, captured, flags: flags.join('') || 'n',
      from, to, color: piece.color,
      promotion: promoted ? (promotion || 'q') : undefined,
    };
  }
}

// ---------- Sandbox ----------
const storage = new Map();
let language = 'pt';
let engineQueue = [];
const timerQueue = [];
let timerSeq = 0;
const sandbox = {
  console,
  document: documentStub,
  localStorage: {
    getItem: k => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: k => storage.delete(k),
  },
  Chess: ChessStub,
  Chessboard: () => ({ position() {}, resize() {}, destroy() {} }),
  fetch: url => {
    if (String(url).includes('/analysis/position')) {
      const position = engineQueue.shift() || { cp: 0, mate: null, best_uci: null };
      return Promise.resolve({
        ok: true, status: 200,
        json: () => Promise.resolve({ position }),
      });
    }
    return Promise.resolve({
      ok: true, status: 200, json: () => Promise.resolve({}),
    });
  },
  setTimeout: (fn, ms) => { timerQueue.push({ id: ++timerSeq, fn, ms: ms || 0, dead: false }); return timerSeq; },
  clearTimeout: id => {
    const entry = timerQueue.find(t => t.id === id);
    if (entry) entry.dead = true;
  },
  setInterval: () => 0,
  clearInterval: () => {},
  AbortController,
  __capybaraStudyState: () => ({ username: 'guest', language }),
  addEventListener() {},
};
sandbox.window = sandbox;
function flushTimers() {
  // Só prazos curtos da UI (seta/resposta/continuação). O timeout de
  // 15 s do juiz do motor não pode disparar antes do fetch resolver.
  let guard = 0;
  while (guard++ < 10000) {
    const index = timerQueue.findIndex(t => !t.dead && t.ms <= 1000);
    if (index < 0) break;
    const [entry] = timerQueue.splice(index, 1);
    entry.fn();
  }
}
const tick = async () => {
  for (let i = 0; i < 6; i++) {
    await new Promise(r => setTimeout(r, 0));
    flushTimers();
  }
};

const gambits = JSON.parse(fs.readFileSync(
  path.join(root, 'static', 'capybara-gambits.js'), 'utf8').trim()
  .replace(/^window\.CAPYBARA_GAMBITS = /, '').replace(/;\s*$/, ''));
sandbox.CAPYBARA_GAMBITS = gambits;
sandbox.CAPYBARA_PUZZLES = [];
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(
  path.join(root, 'static', 'capybara-studies.js'), 'utf8'), sandbox);
const studies = sandbox.CapybaraStudies;
check(!!studies, 'CapybaraStudies exposto');

function clickSquare(square) {
  $('gambit-board').dispatch('click', {
    target: { closest: () => ({ dataset: { square } }) },
    stopPropagation() {}, preventDefault() {},
  });
}
function playUci(uci) {
  clickSquare(uci.slice(0, 2));
  clickSquare(uci.slice(2, 4));
  const overlay = documentStub.body.children
    .find(el => el.classList.contains('study-promotion-overlay'));
  if (overlay) {
    const row = overlay.children[0].children[1];
    const index = ['q', 'r', 'b', 'n'].indexOf(uci[4] || 'q');
    row.children[index].click();
  }
  flushTimers();
}
function variantCard(index) {
  // filhos: rótulo, card principal, cards das variantes
  return $('gambit-variants').children[2 + index];
}
function cardButtons(card) {
  const actions = card.children[3];
  return { learn: actions.children[0], exercises: actions.children[1] };
}
function state() {
  return JSON.parse(storage.get('capybara-studies-v1:guest') || '{}');
}
function playerPliesOf(gambit, variant) {
  const first = gambit.side === 'black' ? 1 : 0;
  const plies = [];
  for (let i = first; i < variant.teach_until; i += 2) plies.push(i);
  return plies;
}
function wrongMoveFor(gambit, exercise) {
  const game = new ChessStub(exercise.fen);
  const color = gambit.side === 'white' ? 'w' : 'b';
  for (const from of Object.keys(game.board)) {
    const piece = game.board[from];
    if (piece.color !== color) continue;
    for (const file of 'abcdefgh') {
      for (let rank = 1; rank <= 8; rank++) {
        const to = file + rank;
        if (game.board[to] && game.board[to].color === color) continue;
        if (piece.type === 'p' && (rank === 8 || rank === 1)) continue;
        const uci = from + to;
        if (uci !== exercise.moves[0]) return uci;
      }
    }
  }
  return null;
}

(async () => {
  // Contrato de DOM: controles logo abaixo do tabuleiro, cards depois.
  const html = fs.readFileSync(
    path.join(root, 'templates', 'index.html', 'index.html'), 'utf8');
  const boardAt = html.indexOf('id="gambit-board"');
  const nextAt = html.indexOf('id="gambit-next-button"');
  const variantsAt = html.indexOf('id="gambit-variants"');
  check(boardAt > 0 && boardAt < nextAt && nextAt < variantsAt,
    'DOM: tabuleiro -> controles -> cards (anti-rolagem)');
  check(html.includes('id="gambit-step"'), 'indicador de passo existe');
  if (boardAt < nextAt && nextAt < variantsAt) ok('ordem do DOM anti-rolagem');

  // i18n: GAMBIT_TEXT com as mesmas chaves nos 11 idiomas.
  const src = fs.readFileSync(
    path.join(root, 'static', 'capybara-studies.js'), 'utf8');
  const textBlock = src.slice(src.indexOf('var GAMBIT_TEXT'),
    src.indexOf('var PROMOTION_TEXT'));
  const textSandbox = {};
  vm.createContext(textSandbox);
  vm.runInContext(textBlock + ';globalThis.GT = GAMBIT_TEXT;', textSandbox);
  const langs = Object.keys(textSandbox.GT);
  const reference = Object.keys(textSandbox.GT.pt).sort().join(',');
  check(langs.length === 11, 'GAMBIT_TEXT em 11 idiomas: ' + langs.join(','));
  for (const lang of langs) {
    check(Object.keys(textSandbox.GT[lang]).sort().join(',') === reference,
      'chaves iguais em ' + lang);
    for (const key of ['learn', 'nextMove', 'skipLineExercises',
      'goLineExercises', 'showMove', 'ideaAfter', 'continuation',
      'capMate', 'capCapture', 'capDevelop', 'opponentStarts']) {
      check(!!textSandbox.GT[lang][key], lang + ' tem ' + key);
    }
  }
  ok('i18n GAMBIT_TEXT paridade 11 idiomas');

  studies.showGambits();
  flushTimers();
  const gambitCards = $('study-gambit-list').children
    .filter(el => el.querySelector && el.querySelector('strong'));
  check(gambitCards.length === 10, 'lista com 10 gambitos');

  // Fluxo da lição principal (Gambito do Rei): legenda SAN PT, anterior,
  // repetir com dica rotulada, ver lição, exercícios do bloco.
  gambitCards[0].click(); flushTimers();
  check($('gambit-prompt').textContent.includes('com as brancas'),
    'prompt principal diz o lado');
  check($('gambit-next-button').textContent === 'Próximo lance',
    'botão principal é Próximo lance');
  check($('gambit-exercises-button').textContent === 'Treinar' &&
    $('gambit-exercises-button').getAttribute('aria-label') ===
    'Exercícios',
    'atalho Treinar curto + aria Exercícios (volta 4)');
  check($('gambit-step').textContent === 'Introdução',
    'contador Introdução no início');
  $('gambit-next-button').click(); flushTimers();
  check($('gambit-guide-text').textContent.includes('Lance 1/4: e4'),
    'legenda do lance 1: ' + $('gambit-guide-text').textContent);
  check($('gambit-guide-text').textContent.includes('Ele responde e5'),
    'resposta do adversário legendada');
  $('gambit-next-button').click(); flushTimers();
  $('gambit-next-button').click(); flushTimers();
  check($('gambit-guide-text').textContent.includes('Cf3'),
    'SAN PT na legenda (Cf3): ' + $('gambit-guide-text').textContent);
  check(!$('gambit-guide-text').textContent.includes('Nf3'),
    'sem SAN inglês na legenda PT');
  $('gambit-prev-button').click(); flushTimers();
  check($('gambit-step').textContent === 'Passo 2/4', 'anterior volta o passo');
  check($('gambit-guide-text').textContent.includes('Lance 2/4'),
    'anterior restaura a legenda do passo');
  while ($('gambit-next-button').textContent === 'Próximo lance') {
    $('gambit-next-button').click(); flushTimers();
  }
  check($('gambit-next-button').textContent === 'Repetir agora',
    'fim da lição: botão vira Repetir agora (transição explícita)');
  $('gambit-next-button').click(); flushTimers();
  check($('gambit-exercises-button').textContent === 'Lance',
    'no repetir, dica se chama Lance');
  check($('gambit-repeat-button').textContent === 'Ver lição',
    'no repetir, voltar se chama Ver lição');
  check($('gambit-next-button').disabled === true,
    'ir aos exercícios só depois de repetir');
  // Errar no repetir: escada plano -> peça -> casa -> lance (S16).
  playUci('d2d4');
  check($('gambit-status').textContent.includes('Não é esse'),
    'repetir recusa lance errado');
  playUci('d2d4');
  check($('gambit-guide-text').textContent.includes('Mova peão'),
    '2º erro no repetir diz a peça: ' + $('gambit-guide-text').textContent);
  for (let i = 0; i < 4; i++) {
    $('gambit-exercises-button').click(); flushTimers();
  }
  check($('gambit-status').textContent === 'Solução: e4',
    'mostrar lance em etapas revela rotulado');
  for (const uci of ['e2e4', 'f2f4', 'g1f3', 'f1c4']) playUci(uci);
  check($('gambit-next-button').disabled === false,
    'repetir completo libera exercícios');
  check($('gambit-next-button').textContent.startsWith('Próxima lição:'),
    'principal nomeia próxima lição: ' + $('gambit-next-button').textContent);
  ok('fluxo lição principal + repetir');

  // Varredura completa: 100 variantes, lição -> repetir -> 5 exercícios.
  let lessons = 0;
  let exercisesSolved = 0;
  let continuations = 0;
  let refusals = 0;
  for (let gi = 0; gi < gambits.length; gi++) {
    const gambit = gambits[gi];
    studies.showGambits(); flushTimers();
    $('study-gambit-list').children
      .find(el => el.querySelector && el.querySelector('strong') &&
        el.querySelector('strong').textContent === gambit.names.pt)
      .click(); flushTimers();
    for (let vi = 0; vi < gambit.variants.length; vi++) {
      const variant = gambit.variants[vi];
      const card = variantCard(vi);
      if (!check(!!card, gambit.id + '/' + variant.name + ' tem card')) continue;
      const buttons = cardButtons(card);
      check(buttons.learn.textContent === 'Aprender',
        gambit.id + '/' + variant.name + ' botão Aprender');
      check(buttons.exercises.textContent.startsWith('Exercícios '),
        gambit.id + '/' + variant.name + ' botão Exercícios x/5: ' +
          buttons.exercises.textContent);
      // Clicar no card (linha/armadilha) entra na LIÇÃO, não no exercício.
      card.click(); flushTimers();
      const plies = playerPliesOf(gambit, variant);
      check($('gambit-next-button').textContent === 'Próximo lance',
        gambit.id + '/' + variant.name + ' clique no card ensina antes');
      check($('gambit-step').textContent === 'Introdução',
        gambit.id + '/' + variant.name + ' passo inicial');
      check($('gambit-exercises-button').textContent === 'Treinar' &&
        $('gambit-exercises-button').getAttribute('aria-label') ===
        'Exercícios da linha',
        gambit.id + '/' + variant.name +
        ' atalho curto + aria explícita da linha (volta 4)');
      if (gambit.side === 'black') {
        check($('gambit-guide-text').textContent.includes('Ele começa com'),
          gambit.id + '/' + variant.name + ' explica o 1º lance branco');
      }
      let guard = 0;
      while ($('gambit-next-button').textContent === 'Próximo lance' &&
             guard++ < 30) {
        $('gambit-next-button').click(); flushTimers();
        check($('gambit-guide-text').textContent.includes('Lance '),
          gambit.id + '/' + variant.name + ' legenda lance a lance');
      }
      lessons += 1;
      check($('gambit-step').textContent ===
        'Passo ' + plies.length + '/' + plies.length,
        gambit.id + '/' + variant.name + ' lição até o fim do trecho');
      check(state().gambitVariantLessonDone[gambit.id + ':' + vi] === true,
        gambit.id + '/' + variant.name + ' lição vista gravada');
      if (variant.trap) {
        check($('gambit-guide-text').textContent.includes(
          gambit.id === 'englund' ? 'Dc1' : 'Cd3'),
          gambit.id + '/' + variant.name + ' armadilha até o mate: ' +
            $('gambit-guide-text').textContent);
      }
      if (variant.trap_avoid) {
        // Volta 2 (J1-6): o mate é nomeado como ameaça a evitar
        // (…Cg4/Dh2#), com a defesa h3 — nunca como lance jogado.
        check($('gambit-guide-text').textContent.includes('ameaça') &&
          $('gambit-guide-text').textContent.includes('h3'),
          'Siberiana ensina ameaça e defesa: ' +
          $('gambit-guide-text').textContent);
        // Volta 3: prompt curto sem parentético (não corta a 320px);
        // nome completo segue no guia/cartão.
        check($('gambit-prompt').textContent.includes('Armadilha Siberiana') &&
          !$('gambit-prompt').textContent.includes('(evite'),
          'Siberiana no prompt curto sem parentético');
      }
      // Repetir a linha ensinada.
      $('gambit-next-button').click(); flushTimers();
      check($('gambit-exercises-button').textContent === 'Lance',
        gambit.id + '/' + variant.name + ' repetir com Lance');
      for (const ply of plies) playUci(variant.lesson[ply]);
      check($('gambit-next-button').disabled === false,
        gambit.id + '/' + variant.name + ' repetir completo libera');
      check($('gambit-next-button').textContent ===
        'Ir aos exercícios desta linha',
        gambit.id + '/' + variant.name + ' ir aos exercícios da linha');
      $('gambit-next-button').click(); flushTimers();
      // Exercícios só do bloco x/5.
      for (let ei = 0; ei < 5; ei++) {
        const exercise = gambit.exercises[variant.first_exercise + ei];
        check($('gambit-prompt').textContent.includes(
          'Exercício ' + (ei + 1) + '/5'),
          exercise.id + ' prompt x/5: ' + $('gambit-prompt').textContent);
        check($('gambit-prompt').textContent.includes(
          gambit.side === 'white' ? 'com as brancas'
            : 'com as pretas'),
          exercise.id + ' prompt diz o lado');
        if (ei === 0) {
          check($('gambit-guide-text').textContent.includes(
            'depois da primeira tentativa'),
            exercise.id + ' ideia escondida antes da tentativa');
          check(!$('gambit-guide-text').textContent.includes(
            variant.idea.pt.slice(0, 24)),
            exercise.id + ' guia não entrega a ideia antes');
          // Recusa: lance errado julgado pelo motor, ideia aparece.
          const wrong = wrongMoveFor(gambit, exercise);
          const badCp = gambit.side === 'white' ? -500 : 500;
          engineQueue = [
            { cp: 0, mate: null, best_uci: exercise.moves[0] },
            { cp: badCp, mate: null, best_uci: exercise.moves[1] || null },
          ];
          playUci(wrong);
          await tick();
          refusals += 1;
          check($('gambit-status').textContent.includes('Não é esse'),
            exercise.id + ' recusa lance errado');
          check($('gambit-guide-text').textContent.includes(
            'não faz o que a linha faz'),
            exercise.id + ' dica da posição após tentativa');
          check(!state().gambitSolved[exercise.id],
            exercise.id + ' erro não marca resolvido');
        }
        playUci(exercise.moves[0]);
        await tick();
        exercisesSolved += 1;
        check(state().gambitSolved[exercise.id] === true,
          exercise.id + ' aceita lance da linha e grava progresso');
        if (exercise.moves[2] && ei < 4) {
          continuations += 1;
          check($('gambit-guide-text').textContent.includes(
            'continua a linha'),
            exercise.id + ' mostra continuação ao acertar: ' +
              $('gambit-guide-text').textContent);
        }
        check($('gambit-next-button').disabled === false,
          exercise.id + ' próximo libera após continuação');
        if (ei < 4) { $('gambit-next-button').click(); flushTimers(); }
      }
      // Depois do 5º, principal é a próxima lição (S2), revisão é
      // secundária nomeada; card de bloco feito revisa o bloco.
      check($('gambit-next-button').textContent.startsWith('Próxima lição:') ||
        $('gambit-next-button').textContent === 'Concluir gambito',
        gambit.id + '/' + variant.name + ' bloco feito avança: ' +
          $('gambit-next-button').textContent);
      check($('gambit-secondary-button').textContent ===
        'Revisar bloco' &&
        $('gambit-secondary-button').getAttribute('aria-label') ===
        'Revisar este bloco',
        gambit.id + '/' + variant.name +
        ' revisão secundária curta + aria (volta 4)');
      cardButtons(variantCard(vi)).exercises.click(); flushTimers();
      check($('gambit-prompt').textContent.includes('Exercício 1/5'),
        gambit.id + '/' + variant.name + ' card exercícios revisa o bloco');
      check($('gambit-status').textContent.includes('Revisão'),
        gambit.id + '/' + variant.name + ' revisão rotulada');
      // Ver lição no exercício volta à lição DA VARIANTE, com retorno.
      $('gambit-repeat-button').click(); flushTimers();
      check($('gambit-prompt').textContent.includes('com as '),
        gambit.id + '/' + variant.name + ' ver lição é a da variante');
      check($('gambit-secondary-button').textContent
        .startsWith('Voltar ') &&
        ($('gambit-secondary-button').getAttribute('aria-label') || '')
        .startsWith('Voltar ao exercício'),
        gambit.id + '/' + variant.name +
        ' retorno curto + aria nomeada (volta 4)');
    }
    ok('varredura ' + gambit.id + ' (10 variantes)');
  }
  check(lessons === 100, '100 lições de variante varridas: ' + lessons);
  check(exercisesSolved === 500, '500 exercícios aceitos: ' + exercisesSolved);
  check(refusals === 100, '100 recusas (1 por variante): ' + refusals);
  check(continuations >= 400, 'continuações mostradas: ' + continuations);
  const finalState = state();
  check(Object.keys(finalState.gambitSolved).length === 500,
    'progresso final 500/500');
  check(Object.keys(finalState.gambitVariantLessonDone).length === 100,
    '100 lições de variante vistas');
  ok('varredura completa 100 variantes / 500 exercícios');

  // Lance alternativo forte aceito pelo motor (com resposta do motor).
  studies.showGambits(); flushTimers();
  $('study-gambit-list').children
    .find(el => el.querySelector && el.querySelector('strong') &&
      el.querySelector('strong').textContent === 'Gambito do Rei')
    .click(); flushTimers();
  cardButtons(variantCard(0)).exercises.click(); flushTimers();
  // Bloco feito: revisão 1/5; lance alternativo não marca de novo, mas aceita.
  engineQueue = [
    { cp: 50, mate: null, best_uci: 'e2e4' },
    { cp: 30, mate: null, best_uci: 'e7e5' },
  ];
  playUci('d2d4');
  await tick();
  check($('gambit-status').textContent.includes('Outro lance forte'),
    'alternativo forte aceito: ' + $('gambit-status').textContent);
  ok('juiz de alternativo no fluxo');

  // Troca de idioma no meio da lição preserva passo e traduz rótulos.
  cardButtons(variantCard(1)).learn.click(); flushTimers();
  $('gambit-next-button').click(); flushTimers();
  const stepBefore = $('gambit-step').textContent;
  language = 'en';
  studies.refreshLanguage(); flushTimers();
  check($('gambit-next-button').textContent === 'Next move',
    'idioma en: Next move');
  check($('gambit-step').textContent.includes(stepBefore.split(' ')[1]),
    'idioma preserva passo: ' + $('gambit-step').textContent);
  language = 'pt';
  studies.refreshLanguage(); flushTimers();
  check($('gambit-next-button').textContent === 'Próximo lance',
    'idioma pt de volta');
  ok('troca de idioma na lição');

  if (failures) {
    console.error(failures + ' falha(s)');
    process.exit(1);
  }
  console.log('test_beta348_gambitos (js) ok');
})().catch(error => {
  console.error(error);
  process.exit(1);
});
