// Testa o cálculo do Puzzle do dia (static/capybara-studies.js). Rode com:  node tests/daily_puzzle_test.js
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const root = path.join(__dirname, '..', 'static');
const studies = fs.readFileSync(path.join(root, 'capybara-studies.js'), 'utf8');
const start = studies.indexOf('  function localDayNumber(date) {');
const end = studies.indexOf('  // Cartão do dia no menu de Estudos.');
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(studies.slice(start, end) + '\n;globalThis.localDayNumber = localDayNumber; globalThis.dailyPuzzleIndex = dailyPuzzleIndex;', sandbox);

const puzzlesSource = fs.readFileSync(path.join(root, 'capybara-puzzles.js'), 'utf8');
const puzzleCtx = { window: {} };
vm.createContext(puzzleCtx);
vm.runInContext(puzzlesSource, puzzleCtx);
const total = puzzleCtx.window.CAPYBARA_PUZZLES.length;

let failures = 0;
function check(condition, label) {
  console.log((condition ? 'ok   ' : 'FALHA ') + label);
  if (!condition) failures += 1;
}

check(total > 0, `há puzzles para sortear (${total})`);
const day = new Date(2027, 0, 15, 12, 0, 0);
check(sandbox.localDayNumber(day) === sandbox.localDayNumber(new Date(2027, 0, 15, 23, 59, 0)), 'mesmo dia local gera o mesmo número');
check(sandbox.localDayNumber(new Date(2027, 0, 16, 0, 1, 0)) === sandbox.localDayNumber(day) + 1, 'dia seguinte soma exatamente 1');

const indexes = [];
const base = sandbox.localDayNumber(new Date(2027, 0, 1));
const days = Math.max(3 * 365, total + 365); // cobre a lista inteira antes de checar repetição
for (let d = 0; d < days; d++) indexes.push(sandbox.dailyPuzzleIndex(base + d, total));
const inRange = indexes.every(i => i >= 0 && i < total);
check(inRange, 'todos os índices ficam dentro da lista de puzzles');
check(new Set(indexes.slice(0, total)).size === total, `em ${total} dias seguidos, passa por todos os puzzles sem repetir`);
const sameDayAgain = sandbox.dailyPuzzleIndex(base + 5, total) === indexes[5];
check(sameDayAgain, 'o mesmo dia sempre dá o mesmo puzzle');
check(indexes[0] !== indexes[1], 'dias seguidos mostram puzzles diferentes');
check(sandbox.dailyPuzzleIndex(0, 0) === -1, 'lista vazia não quebra (devolve -1)');

if (failures) { console.error(`${failures} falha(s)`); process.exit(1); }
console.log('puzzle do dia ok');
