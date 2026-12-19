// Ciclo 2: sync de Estudos so do delta (buildStudyBatches puro).
const assert = require('assert');
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const src = fs.readFileSync(
  path.join(__dirname, '..', 'static', 'capybara-studies.js'), 'utf8');
const start = src.indexOf('function buildStudyBatches(');
const end = src.indexOf('function syncStudyProgress(');
assert(start > 0 && end > start, 'buildStudyBatches existe');
const sandbox = {};
vm.createContext(sandbox);
vm.runInContext(src.slice(start, end), sandbox);
const build = sandbox.buildStudyBatches;

// Delta vazio = nenhum POST
assert.strictEqual(build([], [], []).length, 0);
// 1 puzzle novo (fast) = 1 lote pequeno
let batches = build(['p1'], [], ['p1']);
assert.strictEqual(batches.length, 1);
assert.strictEqual(JSON.stringify(batches[0].solved_ids), '["p1"]');
assert.strictEqual(JSON.stringify(batches[0].fast_ids), '["p1"]');
// Fast orfao (solved ja confirmado) vai no 1o lote
batches = build(['p2'], [], ['p1']);
assert.strictEqual(JSON.stringify(batches[0].fast_ids), '["p1"]');
// Backlog grande: lotes <=250 ids potencialmente novos
const solved = Array.from({ length: 2500 }, (_, i) => 's' + i);
const gambits = Array.from({ length: 500 }, (_, i) => 'g' + i);
const fast = solved.slice(0, 500);
batches = build(solved, gambits, fast);
assert.strictEqual(batches.length, 25);
for (const b of batches) {
  assert(b.solved_ids.length + b.gambit_ids.length + b.fast_ids.length <= 250,
    'lote dentro do teto do servidor');
  // fast de solved do delta vai no mesmo lote do solved
  for (const id of b.fast_ids) assert(b.solved_ids.includes(id));
}
assert.strictEqual(batches.flatMap(b => b.solved_ids).length, 2500);
assert.strictEqual(batches.flatMap(b => b.gambit_ids).length, 500);
// So gambitos
batches = build([], gambits, []);
assert.strictEqual(batches.length, 5);
// Confirmado em memoria + sem semente nao posta (contrato no fonte)
assert(src.includes('seededForUser !== username'), 'sem semente nao posta');
assert(src.includes("addEventListener('online'"), 'drena ao voltar a rede');
assert(!src.includes('lastSyncKey'), 'dedupe antigo saiu');
console.log('studies_delta_sync_test: OK');
