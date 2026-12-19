// Testa a regra que aceita lances alternativos nos exercícios de gambitos (juiz do motor).
// Não precisa de servidor: simula o motor. Rode com:  node tests/gambit_judge_test.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const file = path.join(__dirname, '..', 'static', 'capybara-studies.js');
const src = fs.readFileSync(file, 'utf8');
const block = src.slice(src.indexOf('  var GAMBIT_TOLERANCE_CP'), src.indexOf('  function onGambitBoardClick(event) {'));

let queue = [];
const sandbox = {
  fetch: () => Promise.resolve({ ok: true, json: () => Promise.resolve({ position: queue.shift() }) }),
  console, setTimeout, clearTimeout, AbortController,  // Beta 125: timeout do juiz
};
sandbox.Chess = class {
  constructor(fen) { this.f = fen; }
  move() { return { san: 'x' }; }
  fen() { return this.f + '|after'; }
};
vm.createContext(sandbox);
vm.runInContext(block + '\n;globalThis.judge = judgeGambitAlternative;', sandbox);

const W = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const B = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR b KQkq - 0 1';
// Avaliações do motor sempre do ponto de vista das brancas (como o servidor devolve).
const cases = [
  ['brancas: perde 30 (dentro da tolerância de 40)', W, { cp: 50 }, { cp: 20 }, true],
  ['brancas: perde 41 (fora da tolerância)', W, { cp: 50 }, { cp: 9 }, false],
  ['brancas: cai para -20 (fora)', W, { cp: 50 }, { cp: -20 }, false],
  ['pretas: perde 30 (dentro)', B, { cp: -60 }, { cp: -30 }, true],
  ['pretas: perde 50 (fora)', B, { cp: -60 }, { cp: -10 }, false],
  ['brancas: mate em 2 -> mate em 3 (duas vitórias)', W, { mate: 2 }, { mate: 3 }, true],
  ['brancas: mate em 2 -> sem mate', W, { mate: 2 }, { cp: 10 }, false],
  ['pretas: mate em -2 -> mate em -4 (duas vitórias)', B, { mate: -2 }, { mate: -4 }, true],
  // Beta 125: mate 0 entregue pelas brancas (cp positivo) aceita;
  // cp ausente (NaN) nunca aceita.
  ['brancas: entrega mate (mate 0, cp +)', W, { mate: 1 }, { mate: 0, cp: 10000 }, true],
  ['brancas: leva mate (mate 0, cp -)', W, { cp: 50 }, { mate: 0, cp: -10000 }, false],
  ['brancas: cp ausente nao aceita (null=indisponivel, Ciclo 6)', W, { cp: 50 }, { cp: null, mate: null }, null],
];

(async () => {
  let failures = 0;
  for (const [name, fen, before, after, expected] of cases) {
    queue = [Object.assign({ cp: null, mate: null, best_uci: 'e2e4' }, before),
             Object.assign({ cp: null, mate: null, best_uci: 'd7d5' }, after)];
    const verdict = await new Promise(resolve => sandbox.judge(fen, 'e2e4', resolve));
    const ok = verdict.accepted === expected;
    if (!ok) failures += 1;
    console.log((ok ? 'ok   ' : 'FALHA ') + name);
  }
  queue = [null, { cp: 0, mate: null }];
  const unavailable = await new Promise(resolve => sandbox.judge(W, 'e2e4', resolve));
  const ok = unavailable.accepted === null;  // Ciclo 6: indisponivel != recusado
  if (!ok) failures += 1;
  console.log((ok ? 'ok   ' : 'FALHA ') + 'motor indisponível nunca aceita o lance');
  if (failures) { console.error(`${failures} falha(s)`); process.exit(1); }
  console.log('juiz de gambitos ok');
})();
