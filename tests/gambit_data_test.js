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
  // Beta 349: transposições documentadas entre irmãs (mesma posição e
  // mesmo lance esperado) são exceção nomeada; o resto é único.
  const DUP_OK = new Set(['gambit:latvian:36','gambit:latvian:37','gambit:englund:37','gambit:englund:38','gambit:englund:39','gambit:englund:40','gambit:englund:41','gambit:englund:42','gambit:smith-morra:33','gambit:smith-morra:34','gambit:smith-morra:35','gambit:smith-morra:36','gambit:smith-morra:37','gambit:smith-morra:38','gambit:smith-morra:39','gambit:budapest:27','gambit:budapest:28']);
  const seenFen = new Map();
  for (const ex of g.exercises) {
    const other = seenFen.get(ex.fen);
    if (other && !DUP_OK.has(ex.id)) errors.push(`${ex.id}: FEN repetido de ${other.id}`);
    if (other && other.moves[0] !== ex.moves[0]) errors.push(`${ex.id}: transposição com esperado diverso de ${other.id}`);
    seenFen.set(ex.fen, ex);
  }
  g.exercises.forEach((ex, idx) => {
    exercises += 1;
    if (ex.fen.split(' ')[1] !== mover) errors.push(`${ex.id}: o FEN não manda jogar o lado do gambito`);
    const piece = pieceAt(ex.fen, ex.moves[0].slice(0, 2));
    if (!piece || (piece === piece.toUpperCase()) !== (mover === 'w')) errors.push(`${ex.id}: o lance ${ex.moves[0]} não sai de peça do lado certo`);
    if (ex.moves.length < 1 || ex.moves.length > 4) errors.push(`${ex.id}: ${ex.moves.length} lances`);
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
    // Beta 349: ensino cobre o lance do 1º exercício + resposta
    // (teach_until = ply do 1º + 2); armadilha a favor até o mate;
    // Siberiana é armadilha a evitar (trap_avoid, sem mate contra).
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
      } else {
        // Volta 2: ensino cobre o lance do 1º exercício + resposta e
        // mostra a divergência (pode ir além do 1º exercício).
        const firstMove = g.exercises[v.first_exercise].moves[0];
        const firstPly = v.lesson.findIndex((uci, i) =>
          uci === firstMove && (i % 2 === 0) === (g.side === 'white') &&
          v.lesson.slice(i, i + g.exercises[v.first_exercise].moves.length)
            .join() === g.exercises[v.first_exercise].moves.join());
        if (!(firstPly >= 0 && v.teach_until > firstPly + 1)) {
          errors.push(`${g.id}/${v.name}: ensino não cobre o lance do 1º exercício`);
        }
        // Reconhecimento: lance do adversário dentro do trecho.
        const rp = v.recognition_ply;
        if (!(Number.isInteger(rp) && rp < v.teach_until &&
            (rp % 2 === 0) !== (g.side === 'white') && v.recognition_san)) {
          errors.push(`${g.id}/${v.name}: reconhecimento fora do trecho/adversário`);
        }
      }
      const taught = v.lesson.slice(0, v.teach_until)
        .filter((_, i) => (i % 2 === 0) === (g.side === 'white')).length;
      if (taught < 4) errors.push(`${g.id}/${v.name}: só ${taught} lances ensinados (mínimo 4)`);
      // Notas/plano/reconhecimento nos 7 idiomas (S11/S13).
      for (const lang of LANGS) {
        if ((v.notes[lang] || []).length !== taught) errors.push(`${g.id}/${v.name}: notas ${lang} desalinhadas`);
        if ((v.reply_notes[lang] || []).length !== taught) errors.push(`${g.id}/${v.name}: reply_notes ${lang} desalinhadas`);
        if (!v.recognition[lang]) errors.push(`${g.id}/${v.name}: sem reconhecimento ${lang}`);
        if (!g.plan[lang]) errors.push(`${g.id}: sem plano ${lang}`);
      }
      if (v.notes.pt.some(n => n.includes('melhorando a peça'))) {
        errors.push(`${g.id}/${v.name}: nota tautológica PT`);
      }
      // Salto 2 entre exercícios do bloco (S9), pela sequência na linha.
      const block = g.exercises.slice(v.first_exercise, v.first_exercise + 5);
      const plies = block.map(ex => {
        for (let ply = 0; ply + ex.moves.length <= v.lesson.length; ply++) {
          if (ex.moves.every((uci, k) => v.lesson[ply + k] === uci) &&
              (ply % 2 === 0) === (g.side === 'white')) return ply;
        }
        return -1;
      });
      if (plies.some(ply => ply < 0)) {
        errors.push(`${g.id}/${v.name}: exercício fora da linha ${plies}`);
      } else if (plies.some((ply, i) => i > 0 && ply - plies[i - 1] !== 2)) {
        errors.push(`${g.id}/${v.name}: salto diferente de 2 ${plies}`);
      }
    }
  }
  for (const ex of g.exercises) {
    for (const lang of LANGS) {
      if (!ex.idea[lang]) errors.push(`${ex.id}: ideia sem ${lang}`);
      if (!ex.hint[lang]) errors.push(`${ex.id}: dica sem ${lang}`);
      // Volta 2 (J1-1/J3-1): dica camada 1 sem casa de destino.
      const dest = ex.moves[0].slice(2, 4);
      if (new RegExp('\\b' + dest + '\\b').test(ex.hint[lang] || '')) {
        errors.push(`${ex.id}: dica entrega casa ${dest} (${lang})`);
      }
    }
  }
  // Dicas distintas nos 5 do bloco, 100/100 nos 7 idiomas (J1-7).
  for (const v of g.variants) {
    for (const lang of LANGS) {
      const hints = g.exercises.slice(v.first_exercise, v.first_exercise + 5)
        .map(ex => ex.hint[lang]);
      if (new Set(hints).size !== 5) {
        errors.push(`${g.id}/${v.name}: dicas duplicadas no bloco (${lang})`);
      }
    }
  }
  // Lição principal com reply_notes nos 7 idiomas (J1-2).
  for (const lang of LANGS) {
    if ((g.reply_notes[lang] || []).length !== playerMoves) {
      errors.push(`${g.id}: reply_notes principal ${lang} desalinhadas`);
    }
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
