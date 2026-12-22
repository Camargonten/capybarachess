// Auditoria automática dos dados dos gambitos (static/capybara-gambits.js). Não precisa de servidor.
// Rode com:  node tests/gambit_data_test.js
// Falha se a estrutura estiver errada. Beta 119: nomes/ideias de variantes e exercícios nos 7 idiomas são obrigatórios.
const fs = require('fs');
const path = require('path');

const file = path.join(__dirname, '..', 'static', 'capybara-gambits.js');
const data = JSON.parse(fs.readFileSync(file, 'utf8').trim().replace(/^window\.CAPYBARA_GAMBITS = /, '').replace(/;\s*$/, ''));
const LANGS = ['pt', 'en', 'es', 'fr', 'ru', 'de', 'hi'];
const errors = [];
const warnings = [];

// Peça que está numa casa, lendo a parte de peças do FEN.
function pieceAt(fen, square) {
  const rows = fen.split(' ')[0].split('/');
  const file = square.charCodeAt(0) - 97;
  const rank = Number(square[1]);
  let col = 0;
  for (const ch of rows[8 - rank]) {
    if (/\d/.test(ch)) {
      if (col <= file && file < col + Number(ch)) return null;
      col += Number(ch);
    } else {
      if (col === file) return ch;
      col += 1;
    }
  }
  return null;
}

if (data.length !== 10) errors.push(`esperava 10 gambitos, achei ${data.length}`);
const ids = new Set();
let exercises = 0;
for (const g of data) {
  if (ids.has(g.id)) errors.push(`id repetido: ${g.id}`);
  ids.add(g.id);
  const mover = g.side === 'white' ? 'w' : 'b';
  const playerMoves = g.lesson.filter((_, i) => (i % 2 === 0) === (g.side === 'white')).length;
  if (playerMoves < 4 || playerMoves > 5) errors.push(`${g.id}: lição com ${playerMoves} lances do jogador`);
  // Beta 348: notas da lição principal nos 7 idiomas publicados.
  for (const lang of LANGS) {
    if ((g.notes[lang] || []).length !== playerMoves) errors.push(`${g.id}: ${lang} tem ${(g.notes[lang] || []).length} notas para ${playerMoves} lances`);
  }
  if (g.variants.length !== 10) errors.push(`${g.id}: ${g.variants.length} variantes (esperava 10)`);
  if (g.exercises.length !== 50) errors.push(`${g.id}: ${g.exercises.length} exercícios (esperava 50)`);
  if (new Set(g.exercises.map(e => e.fen)).size !== g.exercises.length) errors.push(`${g.id}: posições repetidas dentro do gambito`);
  g.exercises.forEach((ex, idx) => {
    exercises += 1;
    if (ex.fen.split(' ')[1] !== mover) errors.push(`${ex.id}: o FEN não manda jogar o lado do gambito`);
    const piece = pieceAt(ex.fen, ex.moves[0].slice(0, 2));
    if (!piece || (piece === piece.toUpperCase()) !== (mover === 'w')) errors.push(`${ex.id}: o lance ${ex.moves[0]} não sai de peça do lado certo`);
    if (ex.moves.length < 1 || ex.moves.length > 3) errors.push(`${ex.id}: ${ex.moves.length} lances`);
    const variant = g.variants.find(v => v.first_exercise <= idx && idx < v.first_exercise + 5);
    if (!variant || variant.name !== ex.variant) errors.push(`${ex.id}: variante fora do bloco esperado`);
  });
  for (const lang of LANGS) {
    if (!g.names[lang]) errors.push(`${g.id}: nome sem ${lang}`);
    if (!g.idea[lang]) warnings.push(`${g.id}: ideia sem ${lang}`);
  }
  for (const v of g.variants) {
    for (const lang of LANGS) {
      if (!v.idea[lang]) errors.push(`${g.id}/${v.name}: ideia sem ${lang}`);
      if (!v.names || !v.names[lang]) errors.push(`${g.id}/${v.name}: nome sem ${lang}`);
    }
    // Beta 348: linha de ensino publicada. Ensina até o 1º exercício
    // do bloco; armadilha ensina até o fim (mate provado no teste py).
    if (!Array.isArray(v.lesson) || v.lesson.length < 10) {
      errors.push(`${g.id}/${v.name}: sem linha de ensino completa`);
    } else {
      if (!v.lesson.every(uci => /^[a-h][1-8][a-h][1-8][qrbn]?$/.test(uci))) {
        errors.push(`${g.id}/${v.name}: UCI inválido na linha`);
      }
      if (!(v.teach_until > 0 && v.teach_until <= v.lesson.length)) {
        errors.push(`${g.id}/${v.name}: teach_until fora da linha`);
      } else if (v.trap) {
        if (v.teach_until !== v.lesson.length) {
          errors.push(`${g.id}/${v.name}: armadilha não ensina até o fim`);
        }
      } else if (v.lesson[v.teach_until] !==
          g.exercises[v.first_exercise].moves[0]) {
        errors.push(`${g.id}/${v.name}: lição não termina no 1º exercício`);
      }
      const taught = v.lesson.slice(0, v.teach_until)
        .filter((_, i) => (i % 2 === 0) === (g.side === 'white')).length;
      if (taught < 1) errors.push(`${g.id}/${v.name}: lição sem lance do jogador`);
    }
  }
  for (const ex of g.exercises) {
    for (const lang of LANGS) if (!ex.idea[lang]) errors.push(`${ex.id}: ideia sem ${lang}`);
  }
}
if (exercises !== 500) errors.push(`total de exercícios ${exercises} (esperava 500)`);

console.log(`gambitos: ${data.length} | exercícios: ${exercises}`);
for (const w of warnings.slice(0, 5)) console.log('aviso: ' + w);
if (warnings.length > 5) console.log(`... e mais ${warnings.length - 5} avisos de tradução (variantes)`);
if (errors.length) {
  for (const e of errors) console.error('FALHA: ' + e);
  process.exit(1);
}
console.log('dados dos gambitos ok');
