// Beta 140 (300#300, parcial): frontend testado sem dependencia,
// carregando static/capybara-beta.js num vm com DOM minimo.
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

let failures = 0;
function check(cond, label) {
  console.log((cond ? 'ok   ' : 'FALHA'), label);
  if (!cond) failures += 1;
}

// Elemento minimo: classList, atributos e nos de texto.
function makeEl(id) {
  const classes = new Set();
  return {
    id: id || '',
    childNodes: [],
    style: {},
    textContent: '',
    classList: {
      add: (...cs) => cs.forEach(c => classes.add(c)),
      remove: (...cs) => cs.forEach(c => classes.delete(c)),
      contains: (c) => classes.has(c),
      toggle: (c, force) => {
        const on = force === undefined ? !classes.has(c) : !!force;
        if (on) classes.add(c); else classes.delete(c);
        return on;
      },
    },
    setAttribute(name, value) { this['attr_' + name] = value; },
    getAttribute(name) { return this['attr_' + name] ?? null; },
    addEventListener() {},
    appendChild() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
  };
}

const storage = new Map();
const byId = {};
['beta-bottom-nav', 'beta-more-card', 'match-result-banner'].forEach(id => {
  byId[id] = makeEl(id);
});
// Botao da barra inferior: icone (no elemento) + rotulo (no texto).
const playButton = makeEl('');
playButton.setAttribute('data-beta-nav', 'play');
playButton.childNodes = [
  { nodeType: 1 },
  { nodeType: 3, nodeValue: 'Jogar' },
];

const sandbox = {
  console, URL, Headers, Promise, setTimeout, clearTimeout,
  navigator: {},
  location: { origin: 'https://capy.example', href: 'https://capy.example/' },
  localStorage: {
    getItem: (k) => (storage.has(k) ? storage.get(k) : null),
    setItem: (k, v) => storage.set(k, String(v)),
    removeItem: (k) => storage.delete(k),
  },
  fetch: async () => { throw new Error('offline'); },
  MutationObserver: class { observe() {} },
  Image: class {},
};
sandbox.window = sandbox;
sandbox.document = {
  body: makeEl('body'),
  querySelector: () => null,
  querySelectorAll: (sel) => (sel.includes('data-beta-nav') ? [playButton] : []),
  getElementById: (id) => byId[id] || null,
  createElement: () => makeEl(''),
  addEventListener() {},
};

const code = fs.readFileSync(
  path.join(__dirname, '..', 'static', 'capybara-beta.js'), 'utf8');
vm.createContext(sandbox);
vm.runInContext(code, sandbox);

// openingName: posicao inicial, abertura conhecida e livre.
check(typeof sandbox.CapybaraBeta.openingName === 'function', 'CapybaraBeta.openingName existe');
check(sandbox.CapybaraBeta.openingName([]) === 'Posição inicial', 'sem lances: posicao inicial');
check(sandbox.CapybaraBeta.openingName([{ san: 'e4' }, { san: 'c5' }]) === 'Defesa Siciliana',
  'e4 c5: Defesa Siciliana');
check(sandbox.CapybaraBeta.openingName(
  [{ san: 'e4' }, { san: 'e5' }, { san: 'Nf3' }, { san: 'Nc6' }, { san: 'Bb5' }]) === 'Ruy Lopez',
  'prefixo longo vence o curto');
check(sandbox.CapybaraBeta.openingName([{ san: 'a3' }]) === 'Abertura livre', 'desconhecida: livre');

// CapybaraAnimations.toggle: persiste e liga/desliga a classe do body.
check(sandbox.CapybaraAnimations.enabled() === true, 'animacoes ligadas por padrao');
sandbox.CapybaraAnimations.toggle(false);
check(storage.get('capybara-animations') === 'false', 'toggle(false) persiste');
check(sandbox.document.body.classList.contains('capybara-no-animations'),
  'toggle(false) marca body sem animacoes');
sandbox.CapybaraAnimations.toggle(true);
check(sandbox.CapybaraAnimations.enabled() === true
  && !sandbox.document.body.classList.contains('capybara-no-animations'),
  'toggle(true) religa e limpa a classe');

// refreshNavLabels: rotulo segue o idioma guardado, icone fica.
storage.set('capybara-language', 'en');
sandbox.CapybaraBeta.refreshNavLabels();
check(playButton.childNodes[1].nodeValue === 'Play', 'nav em ingles: Play');
storage.set('capybara-language', 'pt');
sandbox.CapybaraBeta.refreshNavLabels();
check(playButton.childNodes[1].nodeValue === 'Jogar', 'nav em portugues: Jogar');
check(playButton.childNodes[0].nodeType === 1, 'icone nao e tocado');

// shareSummary sem prompt do navegador (Beta 140).
check(!code.includes('window.prompt'), 'sem window.prompt no capybara-beta.js');

console.log(failures ? `\n${failures} falhas` : '\nTODOS OK');
process.exit(failures ? 1 : 0);
