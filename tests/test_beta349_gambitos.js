// Beta 349: trilha sequencial dos gambitos — lição principal ->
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
    this.clientHeight = 40;
    this.scrollHeight = 40;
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
function checkDisabledReasons(label) {
  for (const id of ['gambit-back-top', 'gambit-prev-button',
      'gambit-next-button', 'gambit-back-button', 'gambit-repeat-button',
      'gambit-exercises-button', 'gambit-secondary-button']) {
    const el = $(id);
    if (el.disabled && !el.classList.contains('hidden')) {
      check(!!(el.title || '').trim(),
        label + ': desabilitado visível com motivo ' + id +
        ' ("' + el.textContent + '")');
      check((el.getAttribute('aria-label') || '').includes(el.title),
        label + ': aria-label com motivo ' + id);
    }
  }
}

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
    if (piece.type === 'p' &&
        Math.abs(Number(to[1]) - Number(from[1])) > 2) return null;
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
let username = 'guest';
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
  __capybaraStudyState: () => ({ username, language }),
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
  return JSON.parse(storage.get('capybara-studies-v1:' + username) || '{}');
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

function ptName(variant) {
  return variant.names.pt
    .replace(/\bN(?=x?[a-h][1-8])/g, 'C')
    .replace(/\bQ(?=x?[a-h][1-8])/g, 'D')
    .replace(/\bK(?=x?[a-h][1-8])/g, 'R');
}
function gambitCardByName(name) {
  return $('study-gambit-list').children.find(el =>
    el.querySelector && el.querySelector('strong') &&
    el.querySelector('strong').textContent === name);
}
function playLessonAndRepeat(gambit, variant) {
  // Lição: botão principal até "Repetir agora".
  let guard = 0;
  while ($('gambit-next-button').textContent === 'Próximo lance' &&
         guard++ < 40) {
    $('gambit-next-button').click(); flushTimers();
  }
  check($('gambit-next-button').textContent === 'Repetir agora',
    'fim da lição vira Repetir agora: ' +
    $('gambit-next-button').textContent);
  check($('gambit-status').textContent.includes('Lição assistida'),
    'status lição assistida');
  $('gambit-next-button').click(); flushTimers();
  const lesson = variant ? variant.lesson : gambit.lesson;
  const teachUntil = variant ? variant.teach_until : lesson.length;
  const first = gambit.side === 'black' ? 1 : 0;
  for (let ply = first; ply < teachUntil; ply += 2) playUci(lesson[ply]);
  check($('gambit-next-button').disabled === false,
    'repetir completo libera principal');
}

(async () => {
  // Lista agrupada por cor (S31) e progresso em palavras (S22).
  studies.showGambits(); flushTimers();
  const listChildren = $('study-gambit-list').children;
  check(listChildren[0].textContent === 'De brancas', 'grupo brancas');
  check(listChildren.some(el => el.textContent === 'De pretas'),
    'grupo pretas');
  check((gambitCardByName('Gambito do Rei')
    .getAttribute('aria-label') || '').includes('0 de 50 exercícios'),
    'progresso em palavras');
  check(!(gambitCardByName('Gambito do Rei')
    .getAttribute('aria-label') || '').includes('C30'),
    'card sem ECO');
  ok('lista agrupada');

  // TRILHA COMPLETA nos 10 gambitos (objetivo central): só o botão
  // principal + repetir/exercícios, lição -> lição até 50/50.
  for (const gambit of gambits) {
    studies.showGambits(); flushTimers();
    gambitCardByName(gambit.names.pt).click(); flushTimers();
    check($('gambit-step').textContent === 'Introdução',
      gambit.id + ' contador Introdução (não Passo 0)');
    check($('gambit-prompt').textContent.includes(gambit.names.pt),
      gambit.id + ' lição principal');
    playLessonAndRepeat(gambit, null);
    for (let vi = 0; vi < gambit.variants.length; vi++) {
      const variant = gambit.variants[vi];
      const expectedLabel = 'Próxima lição: ' + ptName(variant);
      check($('gambit-next-button').textContent === expectedLabel,
        gambit.id + ' principal nomeia próxima lição: ' +
        $('gambit-next-button').textContent);
      $('gambit-next-button').click(); flushTimers();
      // Cai na LIÇÃO da variante, nunca no exercício (S1/S2).
      check($('gambit-prompt').textContent.includes(ptName(variant).replace(/\s*\([^)]*\)$/, '')),
        gambit.id + '/' + variant.name + ' prompt da lição');
      check(!$('gambit-prompt').textContent.includes('Exercício'),
        gambit.id + '/' + variant.name + ' não caiu em exercício');
      check($('gambit-next-button').textContent === 'Próximo lance',
        gambit.id + '/' + variant.name + ' ensina lance a lance');
      playLessonAndRepeat(gambit, variant);
      check(state().gambitVariantRepeated[gambit.id + ':' + vi] === true,
        gambit.id + '/' + variant.name + ' repetida gravada (S5)');
      check($('gambit-next-button').textContent ===
        'Ir aos exercícios desta linha',
        gambit.id + '/' + variant.name + ' principal exercícios da linha');
      $('gambit-next-button').click(); flushTimers();
      for (let ei = 0; ei < 5; ei++) {
        const exercise = gambit.exercises[variant.first_exercise + ei];
        check($('gambit-prompt').textContent.includes(
          'Exercício ' + (ei + 1) + '/5'),
          exercise.id + ' prompt x/5');
        check($('gambit-next-button').textContent === 'Pular exercício',
          exercise.id + ' pular rotulado (S20)');
        playUci(exercise.moves[0]);
        await tick();
        check(state().gambitSolved[exercise.id] === true,
          exercise.id + ' resolvido');
        check($('gambit-exercises-button').disabled &&
          $('gambit-exercises-button').title === 'Exercício já resolvido',
          exercise.id + ' Solução desabilitada com motivo (volta 3)');
        checkDisabledReasons(exercise.id);
        if (ei < 4) {
          check($('gambit-next-button').textContent ===
            'Próximo exercício',
            exercise.id + ' principal próximo exercício');
          $('gambit-next-button').click(); flushTimers();
        }
      }
      const afterLabel = vi < 9
        ? 'Próxima lição: ' + ptName(gambit.variants[vi + 1])
        : 'Concluir gambito';
      check($('gambit-next-button').textContent === afterLabel,
        gambit.id + '/' + variant.name + ' bloco fechado -> ' +
        $('gambit-next-button').textContent);
      check($('gambit-guide-text').textContent.includes('Bloco completo'),
        gambit.id + '/' + variant.name + ' recap de bloco (S19)');
      check($('gambit-secondary-button').textContent ===
        'Revisar bloco' &&
        $('gambit-secondary-button').getAttribute('aria-label') ===
        'Revisar este bloco',
        gambit.id + '/' + variant.name +
        ' revisão secundária curta + aria completa (volta 4)');
    }
    $('gambit-next-button').click(); flushTimers();
    check($('gambit-guide-text').textContent.includes('Gambito completo'),
      gambit.id + ' tela de conclusão (S7)');
    check($('gambit-progress').textContent.includes('50 de 50'),
      gambit.id + ' 50/50 na conclusão');
    check($('gambit-repeat-button').textContent === 'Revisar variantes',
      gambit.id + ' revisar variantes na conclusão');
    // Reabrir 50/50 volta à conclusão, não à lição principal (S6/S7).
    studies.showGambits(); flushTimers();
    gambitCardByName(gambit.names.pt).click(); flushTimers();
    check($('gambit-guide-text').textContent.includes('Gambito completo'),
      gambit.id + ' reabre na conclusão');
    ok('trilha completa ' + gambit.id + ' (50/50)');
  }
  check(Object.keys(state().gambitSolved).length === 500,
    '500/500 pela trilha');
  check(Object.keys(state().gambitVariantRepeated).length === 100,
    '100 variantes repetidas');

  // Atalho sem aprender avisa (S4) e guia não mente.
  username = 'aluno2';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  cardButtons(variantCard(1)).exercises.click(); flushTimers();
  check($('gambit-guide-text').textContent.includes(
    'ainda não aprendeu esta linha'), 'aviso do atalho (S4)');
  check($('gambit-next-button').textContent === 'Aprender agora',
    'aviso: aprender é o principal');
  check($('gambit-secondary-button').textContent ===
    'Exercitar mesmo assim', 'aviso: exercitar secundário');
  $('gambit-secondary-button').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 1/5'),
    'exercitar mesmo assim abre 1/5');
  check($('gambit-guide-text').textContent.includes(
    'lance desta linha'), 'guia do atalho sem "aprendeu"');
  check(!$('gambit-guide-text').textContent.includes('você aprendeu'),
    'guia não mente no atalho');

  // Retomada onde parou (S6): sair no meio da lição e voltar.
  username = 'aluno3';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito Evans').click(); flushTimers();
  $('gambit-next-button').click(); flushTimers();
  $('gambit-next-button').click(); flushTimers();
  const stepBefore = $('gambit-step').textContent;
  studies.showGambits(); flushTimers();
  check((gambitCardByName('Gambito Evans')
    .getAttribute('aria-label') || '').includes('Continuar:'),
    'card mostra Continuar');
  gambitCardByName('Gambito Evans').click(); flushTimers();
  check($('gambit-step').textContent === stepBefore,
    'retoma no passo exato: ' + $('gambit-step').textContent);
  check($('gambit-status').textContent.includes('Continuando:'),
    'banner de retomada');
  check($('gambit-secondary-button').textContent === 'Reiniciar' &&
    $('gambit-secondary-button').getAttribute('aria-label') ===
    'Recomeçar do início',
    'recomeçar secundário curto + aria completa (volta 4)');

  // Migração S5: estado antigo com bloco parcial não volta a exigir
  // lição nem apaga resolvidos.
  username = 'velho';
  storage.set('capybara-studies-v1:velho', JSON.stringify({
    gambitVariantLessonDone: { 'kings:0': true },
    gambitSolved: {
      'gambit:kings:01': true, 'gambit:kings:02': true,
      'gambit:kings:03': true },
    gambitIndexById: { kings: 0 },
  }));
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 4/5'),
    'migração retoma no pendente: ' + $('gambit-prompt').textContent);
  check(Object.keys(state().gambitSolved).length === 3,
    'migração preserva resolvidos');

  // Escada de dica no repetir (S16) + ilegal não conta (S17).
  username = 'aluno4';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  $('gambit-repeat-button').click(); flushTimers();  // Repetir
  playUci('e2e5');  // ilegal: peão não salta 3 casas
  check($('gambit-status').textContent.includes('não é legal'),
    'ilegal com mensagem própria');
  playUci('d2d4');
  check($('gambit-guide-text').textContent.includes('Entregue um peão'),
    'erro 1: plano em palavras');
  playUci('d2d4');
  check($('gambit-guide-text').textContent.includes('Mova peão'),
    'erro 2: peça certa');
  playUci('d2d4');
  check($('gambit-guide-text').textContent.includes('casa e4'),
    'erro 3: casa de destino');
  playUci('d2d4');
  check($('gambit-guide-text').textContent.includes('Solução: e4'),
    'erro 4: lance completo rotulado');

  // Pular marca pendente e volta no fim do bloco (S20/S2).
  username = 'aluno5';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  cardButtons(variantCard(0)).exercises.click(); flushTimers();
  $('gambit-secondary-button').click(); flushTimers();  // mesmo assim
  $('gambit-next-button').click(); flushTimers();  // Pular 1/5
  check($('gambit-prompt').textContent.includes('Exercício 2/5'),
    'pular anda para 2/5');
  check($('gambit-guide-text').textContent.includes('pulou o 1/5'),
    'aviso do pulo');
  for (let ei = 1; ei < 5; ei++) {
    playUci(gambits[0].exercises[ei].moves[0]);
    await tick();
    if (ei < 4) { $('gambit-next-button').click(); flushTimers(); }
  }
  check($('gambit-next-button').textContent ===
    'Exercício pendente: 1/5',
    'buraco volta como pendente: ' + $('gambit-next-button').textContent);
  $('gambit-next-button').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 1/5'),
    'pendente abre o buraco');

  // Solução em etapas (S18) + Ver lição com retorno (S21).
  $('gambit-repeat-button').click(); flushTimers();  // Ver lição
  check($('gambit-next-button').textContent === 'Próximo lance',
    'ver lição abre a lição da variante');
  check($('gambit-secondary-button').textContent === 'Voltar 1/5' &&
    $('gambit-secondary-button').getAttribute('aria-label') ===
    'Voltar ao exercício 1/5',
    'retorno curto + aria completa (S21, volta 4)');
  $('gambit-secondary-button').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 1/5'),
    'retorno restaura o exercício');
  for (let i = 0; i < 4; i++) {
    $('gambit-exercises-button').click(); flushTimers();
  }
  check($('gambit-status').textContent.includes('Solução:'),
    'solução rotulada: ' + $('gambit-status').textContent);
  check($('gambit-status').textContent.includes('Agora jogue você'),
    'solução pede para jogar sem seta');
  playUci(gambits[0].exercises[0].moves[0]);
  await tick();
  check(!state().gambitSolved['gambit:kings:01'],
    'revelado não conta progresso');
  check($('gambit-status').textContent.includes('revisado'),
    'revelado rotulado revisado');

  // ---- Volta 2: retomada/selo, placeholder, Passo 0, mortos, aria ----
  // Atalho resolve 1, sai e reabre: aviso de novo, sem selo falso.
  username = 'aluno6';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  cardButtons(variantCard(1)).exercises.click(); flushTimers();
  check($('gambit-prev-button').classList.contains('hidden') &&
    $('gambit-repeat-button').classList.contains('hidden') &&
    $('gambit-exercises-button').classList.contains('hidden'),
    'aviso sem botão morto/duplicado (F5)');
  $('gambit-secondary-button').click(); flushTimers();
  playUci(gambits[0].exercises[5].moves[0]); await tick();
  check(state().gambitSolved['gambit:kings:06'] === true,
    'atalho resolveu 1 exercício');
  check(!(state().gambitVariantRepeated || {})['kings:1'],
    'resolver pelo atalho não grava Repetida (J1-5)');
  $('gambit-next-button').click(); flushTimers();  // exercício 2/5
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  check($('gambit-guide-text').textContent.includes(
    'ainda não aprendeu esta linha'),
    'retomada de não-repetida reabre aviso (J1-5): ' +
    $('gambit-prompt').textContent);
  check($('gambit-next-button').textContent === 'Aprender agora',
    'retomada: aprender é o principal');
  $('gambit-secondary-button').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 2/5'),
    'exercitar mesmo assim retoma o exercício salvo: ' +
    $('gambit-prompt').textContent);
  check(!variantCard(1).textContent.includes('Repetida'),
    'card sem selo falso de Repetida');

  // Estado antigo semeado: migração infere repetida e entra direto.
  username = 'velho2';
  storage.set('capybara-studies-v1:velho2', JSON.stringify({
    gambitSolved: { 'gambit:kings:06': true },
    gambitStageById: { kings: { variantIndex: 1, mode: 'exercise',
      step: 0, exerciseIndex: 6, review: false } },
    gambitIndexById: { kings: 6 },
  }));
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  check($('gambit-prompt').textContent.includes('Exercício 2/5'),
    'estado antigo retoma direto no exercício: ' +
    $('gambit-prompt').textContent);
  check(state().gambitVariantRepeated['kings:1'] === true,
    'migração antiga infere repetida uma vez');

  // Conclusão sem placeholder + sem mortos (F3/F5), conta guest 50/50.
  username = 'guest';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  check($('gambit-guide-text').textContent.includes('50 de 50'),
    'conclusão 50 de 50 sem placeholder: ' +
    $('gambit-guide-text').textContent.slice(0, 80));
  check(!$('gambit-guide-text').textContent.includes('{total}'),
    'sem {total} vazando (F3)');
  check($('gambit-prev-button').classList.contains('hidden') &&
    $('gambit-exercises-button').classList.contains('hidden') &&
    !$('gambit-repeat-button').classList.contains('hidden'),
    'conclusão sem Anterior/Solução mortos (F5)');

  // Passo inicial + motivo do Anterior por modo (F4).
  username = 'aluno7';
  studies.showGambits(); flushTimers();
  gambitCardByName('Gambito do Rei').click(); flushTimers();
  check($('gambit-step').textContent === 'Introdução',
    'lição nasce Introdução');
  check(($('gambit-prev-button').title || '').includes(
    'início da lição'), 'motivo Anterior da lição: ' +
    $('gambit-prev-button').title);
  $('gambit-repeat-button').click(); flushTimers();  // Repetir
  check($('gambit-step').textContent === 'Introdução',
    'repetir nasce Introdução, não Passo 0 (F4): ' +
    $('gambit-step').textContent);
  check(($('gambit-prev-button').title || '').includes('repetir'),
    'motivo Anterior do repetir');
  checkDisabledReasons('repetir início');

  // Card sem interativo aninhado + guia por teclado (F6).
  const card = variantCard(0);
  check(card.getAttribute('role') === null &&
    card.getAttribute('tabindex') === null,
    'card de variante não é botão aninhado (F6)');
  check(cardButtons(card).learn.getAttribute('aria-label'),
    'botão Aprender com aria-label da variante');
  const guide = $('gambit-guide');
  const guideText = $('gambit-guide-text');
  // Volta 3: texto curto (sem clamp) não é botão nem focável.
  guideText.clientHeight = 40; guideText.scrollHeight = 40;
  $('gambit-next-button').click(); flushTimers();
  check(!guide.classList.contains('gambit-guide-expandable') &&
    guide.getAttribute('role') === null &&
    guide.getAttribute('tabindex') === null &&
    guide.getAttribute('aria-expanded') === null &&
    $('gambit-guide-more').textContent === '',
    'guia curto sem papel de botão (volta 3)');
  guide.dispatch('keydown', { key: 'Enter', target: guide,
    stopPropagation() {}, preventDefault() {} });
  check(!guide.classList.contains('gambit-guide-expanded'),
    'guia curto não expande por Enter');
  // Com clamp de verdade, expande por teclado/toque.
  guideText.scrollHeight = 120;
  $('gambit-repeat-button').click(); flushTimers();  // Ver lição
  check(guide.classList.contains('gambit-guide-expandable') &&
    guide.getAttribute('role') === 'button' &&
    guide.getAttribute('tabindex') === '0' &&
    guide.getAttribute('aria-expanded') === 'false' &&
    $('gambit-guide-more').textContent.includes('toque para ler tudo'),
    'guia com clamp anuncia expansão');
  guide.dispatch('keydown', { key: 'Enter', target: guide,
    stopPropagation() {}, preventDefault() {} });
  check(guide.classList.contains('gambit-guide-expanded') &&
    guide.getAttribute('aria-expanded') === 'true',
    'guia expande por Enter com aria-expanded');
  guide.dispatch('keydown', { key: ' ', target: guide,
    stopPropagation() {}, preventDefault() {} });
  check(!guide.classList.contains('gambit-guide-expanded') &&
    guide.getAttribute('aria-expanded') === 'false',
    'guia recolhe por Espaço');
  guideText.scrollHeight = 40;
  checkDisabledReasons('lição/guia');

  // CSS/template: principal largo, sticky acima da nav, conta baixa.
  const css = fs.readFileSync(
    path.join(root, 'static', 'capybara-beta.css'), 'utf8');
  const tpl = fs.readFileSync(
    path.join(root, 'templates', 'index.html', 'index.html'), 'utf8');
  check(css.includes('bottom: calc(var(--beta-nav-height)') &&
    css.includes('z-index: var(--z-section-bar)'),
    'barra grudada acima da nav (F2)');
  check(css.includes('.gambit-controls') &&
    css.includes('grid-template-columns: 72px minmax(0, 1fr)'),
    'principal em linha larga (F1)');
  check(css.includes('calc(100svh - 334px)'),
    'tabuleiro reserva pilha+nav+ancestrais em retrato baixo (F2)');
  check((css.match(/Beta 349: gambitos/g) || []).length === 1,
    'um bloco Beta 349 só, sem duplicado vencendo (volta 3)');
  check(!css.includes('white-space: nowrap; overflow: hidden;\n    text-overflow: ellipsis; }\n  #gambit-board-wrap'),
    'prompt sem nowrap/ellipsis cortando (volta 3)');
  check(tpl.includes('id="gambit-guide" class="gambit-guide">'),
    'guia sem papel fixo no template; JS liga só com clamp (volta 3)');
  ok('volta 3 fluxo/UX');

  if (failures) {
    console.error(failures + ' falha(s)');
    process.exit(1);
  }
  console.log('test_beta349_gambitos (js) ok');
})().catch(error => {
  console.error(error);
  process.exit(1);
});
