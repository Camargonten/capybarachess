// Beta 349: paintBadges acende/apaga cada badge + Mais, teto 99+,
// aria com numero real e troca de conta zerando (estado zerado).
// Rode com: node tests/test_beta349_badges_dom.js
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..');
let failures = 0;
function check(cond, label) {
  console.log(cond ? 'ok   ' : 'FALHA', label);
  if (!cond) failures += 1;
}

class FakeEl {
  constructor() {
    this.textContent = '0';
    this.attrs = {};
    this.parentElement = {
      attrs: {},
      setAttribute(k, v) { this.attrs[k] = v; },
      removeAttribute(k) { delete this.attrs[k]; },
    };
    const classes = new Set(['menu-badge', 'hidden']);
    this.classList = {
      toggle(name, force) { force ? classes.add(name) : classes.delete(name); },
      add(name) { classes.add(name); },
      remove(name) { classes.delete(name); },
      contains(name) { return classes.has(name); },
    };
  }
}

const ids = ['menu-missions-badge', 'menu-achievements-badge',
  'achievements-tab-titles-badge', 'achievements-tab-diplomas-badge',
  'beta-more-badge', 'beta-more-missions-badge',
  'beta-more-achievements-badge'];
const els = {};
ids.forEach(id => { els[id] = new FakeEl(); });

const html = fs.readFileSync(
  path.join(root, 'templates/index.html/index.html'), 'utf-8');
const start = html.indexOf('let badgeState =');
const end = html.indexOf('let titlesSeenInFlight');
check(start > 0 && end > start, 'bloco paintBadges encontrado no template');

const sandbox = {
  document: { getElementById: id => els[id] || null },
  safeNum: v => (Number.isFinite(Number(v)) ? Number(v) : 0),
  localizeStaticPhrase: s => s,
  translateFeaturePhrase: (s, values) => s.replace('{n}', values.n),
  diplomaText: () => ({ tabs: ['Títulos', 'Diplomas', 'Vitrine'] }),
};
vm.createContext(sandbox);
vm.runInContext(html.slice(start, end), sandbox);

sandbox.paintBadges({ missions: 1, daily: 1, diplomas: 1, gifts: 1, seals_unseen: 1 });
check(els['menu-missions-badge'].textContent === '2'
  && !els['menu-missions-badge'].classList.contains('hidden'),
  'desktop Missoes = missao+diaria (2)');
check(els['menu-achievements-badge'].textContent === '2',
  'desktop Conquistas = titulo+diploma (2)');
check(els['achievements-tab-titles-badge'].textContent === '1'
  && els['achievements-tab-diplomas-badge'].textContent === '1',
  'abas Titulos/Diplomas com 1 cada');
check(els['beta-more-badge'].textContent === '4'
  && els['beta-more-missions-badge'].textContent === '2'
  && els['beta-more-achievements-badge'].textContent === '2',
  'celular Mais = 4, itens da folha 2+2 (presente fora do Mais)');
check((els['beta-more-badge'].parentElement.attrs['aria-label'] || '')
  .includes('4 pendentes'), 'aria do Mais anuncia 4 pendentes');

sandbox.paintBadges({ missions: 150, daily: 0 });
check(els['menu-missions-badge'].textContent === '99+',
  'teto visual 99+');
check((els['menu-missions-badge'].parentElement.attrs['aria-label'] || '')
  .includes('150 pendentes'), 'aria mantem numero real (150)');

// Troca de conta/logout: clearAccountCaches zera o estado e repinta.
sandbox.paintBadges({ missions: 0, daily: 0, diplomas: 0, gifts: 0, seals_unseen: 0 });
check(ids.every(id => els[id].classList.contains('hidden')
  && els[id].textContent === '0'
  && !els[id].parentElement.attrs['aria-label']),
  'estado zerado apaga todos os badges e aria');

if (failures) {
  console.log(failures + ' FALHA(s)');
  process.exit(1);
}
console.log('Beta 349 (badges DOM) verde.');
