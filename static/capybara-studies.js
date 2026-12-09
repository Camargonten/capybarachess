/* Capybara Chess — Estudos: 2.500 puzzles, 250 por tema.
   Progresso, puzzle atual e tempo gasto ficam salvos no aparelho, por conta. */
(function () {
  'use strict';

  var THEMES = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king'];
  var ICONS = { attack: '⚔️', defense: '🛡️', mate1: '♔', mate2: '♚', mate3: '👑', pawn: '♟', knight: '♞', bishop: '♝', queen: '♛', king: '♔' };
  var TEXT = {
    pt: { title: 'Estudos', menu: '☰ Menu', next: 'Próximo problema ▶', solution: 'Mostrar solução', solved: 'Resolvido!', wrong: 'Não é esse. Tenta de novo.', yourTurn: 'Sua vez', white: 'brancas', black: 'pretas', time: 'Tempo', of: 'de', continueAt: 'continuar no', themes: { attack: 'Ataque', defense: 'Defesa', mate1: 'Mate em 1', mate2: 'Mate em 2', mate3: 'Mate em 3', pawn: 'Avanços de peão', knight: 'Cavalos', bishop: 'Bispos', queen: 'Dama', king: 'Rei' }, prompts: { attack: 'Ataque e ganhe a peça.', defense: 'Defenda sua peça.', mate1: 'Dê mate em 1.', mate2: 'Dê mate em 2.', mate3: 'Dê mate em 3.', pawn: 'Avance o peão certo.', knight: 'Use o cavalo.', bishop: 'Use o bispo.', queen: 'Use a dama.', king: 'Use o rei.' } },
    en: { title: 'Studies', menu: '☰ Menu', next: 'Next puzzle ▶', solution: 'Show solution', solved: 'Solved!', wrong: 'Not that one. Try again.', yourTurn: 'Your move', white: 'white', black: 'black', time: 'Time', of: 'of', continueAt: 'continue at', themes: { attack: 'Attack', defense: 'Defense', mate1: 'Mate in 1', mate2: 'Mate in 2', mate3: 'Mate in 3', pawn: 'Pawn advances', knight: 'Knights', bishop: 'Bishops', queen: 'Queen', king: 'King' }, prompts: { attack: 'Attack and win the piece.', defense: 'Defend your piece.', mate1: 'Mate in 1.', mate2: 'Mate in 2.', mate3: 'Mate in 3.', pawn: 'Advance the right pawn.', knight: 'Use the knight.', bishop: 'Use the bishop.', queen: 'Use the queen.', king: 'Use the king.' } },
    es: { title: 'Estudios', menu: '☰ Menú', next: 'Siguiente problema ▶', solution: 'Mostrar solución', solved: '¡Resuelto!', wrong: 'No es esa. Inténtalo otra vez.', yourTurn: 'Tu turno', white: 'blancas', black: 'negras', time: 'Tiempo', of: 'de', continueAt: 'continuar en el', themes: { attack: 'Ataque', defense: 'Defensa', mate1: 'Mate en 1', mate2: 'Mate en 2', mate3: 'Mate en 3', pawn: 'Avances de peón', knight: 'Caballos', bishop: 'Alfiles', queen: 'Dama', king: 'Rey' }, prompts: { attack: 'Ataca y gana la pieza.', defense: 'Defiende tu pieza.', mate1: 'Mate en 1.', mate2: 'Mate en 2.', mate3: 'Mate en 3.', pawn: 'Avanza el peón correcto.', knight: 'Usa el caballo.', bishop: 'Usa el alfil.', queen: 'Usa la dama.', king: 'Usa el rey.' } },
    fr: { title: 'Études', menu: '☰ Menu', next: 'Problème suivant ▶', solution: 'Montrer la solution', solved: 'Résolu !', wrong: 'Pas celui-là. Réessaie.', yourTurn: 'À toi', white: 'blancs', black: 'noirs', time: 'Temps', of: 'sur', continueAt: 'continuer au', themes: { attack: 'Attaque', defense: 'Défense', mate1: 'Mat en 1', mate2: 'Mat en 2', mate3: 'Mat en 3', pawn: 'Avancées de pion', knight: 'Cavaliers', bishop: 'Fous', queen: 'Dame', king: 'Roi' }, prompts: { attack: 'Attaque et gagne la pièce.', defense: 'Défends ta pièce.', mate1: 'Mat en 1.', mate2: 'Mat en 2.', mate3: 'Mat en 3.', pawn: 'Avance le bon pion.', knight: 'Utilise le cavalier.', bishop: 'Utilise le fou.', queen: 'Utilise la dame.', king: 'Utilise le roi.' } },
    ru: { title: 'Задачи', menu: '☰ Меню', next: 'Следующая задача ▶', solution: 'Показать решение', solved: 'Решено!', wrong: 'Не этот ход. Попробуй ещё.', yourTurn: 'Ваш ход', white: 'белые', black: 'чёрные', time: 'Время', of: 'из', continueAt: 'продолжить с', themes: { attack: 'Атака', defense: 'Защита', mate1: 'Мат в 1', mate2: 'Мат в 2', mate3: 'Мат в 3', pawn: 'Ходы пешкой', knight: 'Кони', bishop: 'Слоны', queen: 'Ферзь', king: 'Король' }, prompts: { attack: 'Атакуйте и выиграйте фигуру.', defense: 'Защитите фигуру.', mate1: 'Мат в 1 ход.', mate2: 'Мат в 2 хода.', mate3: 'Мат в 3 хода.', pawn: 'Продвиньте нужную пешку.', knight: 'Используйте коня.', bishop: 'Используйте слона.', queen: 'Используйте ферзя.', king: 'Используйте короля.' } },
    de: { title: 'Studien', menu: '☰ Menü', next: 'Nächste Aufgabe ▶', solution: 'Lösung zeigen', solved: 'Gelöst!', wrong: 'Nicht dieser. Versuch es noch einmal.', yourTurn: 'Du bist dran', white: 'Weiß', black: 'Schwarz', time: 'Zeit', of: 'von', continueAt: 'weiter bei', themes: { attack: 'Angriff', defense: 'Verteidigung', mate1: 'Matt in 1', mate2: 'Matt in 2', mate3: 'Matt in 3', pawn: 'Bauernzüge', knight: 'Springer', bishop: 'Läufer', queen: 'Dame', king: 'König' }, prompts: { attack: 'Greife an und gewinne die Figur.', defense: 'Verteidige deine Figur.', mate1: 'Matt in 1.', mate2: 'Matt in 2.', mate3: 'Matt in 3.', pawn: 'Ziehe den richtigen Bauern.', knight: 'Nutze den Springer.', bishop: 'Nutze den Läufer.', queen: 'Nutze die Dame.', king: 'Nutze den König.' } },
    hi: { title: 'अध्ययन', menu: '☰ मेनू', next: 'अगली समस्या ▶', solution: 'समाधान दिखाएँ', solved: 'हल हो गया!', wrong: 'यह नहीं। फिर कोशिश करो।', yourTurn: 'तुम्हारी चाल', white: 'सफ़ेद', black: 'काला', time: 'समय', of: 'में से', continueAt: 'जारी रखें', themes: { attack: 'आक्रमण', defense: 'रक्षा', mate1: '1 में मात', mate2: '2 में मात', mate3: '3 में मात', pawn: 'प्यादा आगे', knight: 'घोड़े', bishop: 'ऊँट', queen: 'वज़ीर', king: 'राजा' }, prompts: { attack: 'आक्रमण करके मोहरा जीतो।', defense: 'अपने मोहरे की रक्षा करो।', mate1: '1 चाल में मात।', mate2: '2 चालों में मात।', mate3: '3 चालों में मात।', pawn: 'सही प्यादा आगे बढ़ाओ।', knight: 'घोड़े का उपयोग करो।', bishop: 'ऊँट का उपयोग करो।', queen: 'वज़ीर का उपयोग करो।', king: 'राजा का उपयोग करो।' } }
  };

  var state = null;
  var stateKey = '';
  var currentTheme = 'attack';
  var currentPuzzle = null;
  var studyGame = null;
  var studyBoard = null;
  var studyStep = 0;
  var selectedSquare = null;
  var timerStartedAt = null;
  var timerInterval = null;
  var puzzleActive = false;
  var replyTimer = null;

  function $(id) { return document.getElementById(id); }
  function appState() {
    return typeof window.__capybaraStudyState === 'function' ? window.__capybaraStudyState() : {};
  }
  function text() { return TEXT[appState().language] || TEXT.pt; }
  function puzzlesFor(theme) {
    return (window.CAPYBARA_PUZZLES || []).filter(function (p) { return p.theme === theme; });
  }
  function loadState() {
    var username = String(appState().username || 'guest').toLowerCase();
    var key = 'capybara-studies-v1:' + username;
    if (state && stateKey === key) return state;
    stateKey = key;
    try { state = JSON.parse(localStorage.getItem(key) || '{}'); } catch (e) { state = {}; }
    state.indexByTheme = state.indexByTheme || {};
    state.solved = state.solved || {};
    state.revealed = state.revealed || {};
    state.elapsedById = state.elapsedById || {};
    state.attemptsById = state.attemptsById || {};
    currentTheme = THEMES.indexOf(state.theme) >= 0 ? state.theme : 'attack';
    return state;
  }
  function saveState() {
    if (!state) return;
    state.theme = currentTheme;
    try { localStorage.setItem(stateKey, JSON.stringify(state)); } catch (e) { /* sem storage */ }
  }
  function formatTime(seconds) {
    seconds = Math.max(0, Math.floor(seconds || 0));
    var minutes = Math.floor(seconds / 60);
    var rest = seconds % 60;
    return String(minutes).padStart(2, '0') + ':' + String(rest).padStart(2, '0');
  }
  function currentElapsed() {
    if (!currentPuzzle) return 0;
    var saved = Number(state.elapsedById[currentPuzzle.id] || 0);
    if (timerStartedAt) saved += (Date.now() - timerStartedAt) / 1000;
    return saved;
  }
  function pauseTimer() {
    if (currentPuzzle && timerStartedAt) {
      state.elapsedById[currentPuzzle.id] = currentElapsed();
      timerStartedAt = null;
      saveState();
      renderTimer();
    }
  }
  function startTimer() {
    if (!currentPuzzle || state.solved[currentPuzzle.id]) return;
    if (!timerStartedAt) timerStartedAt = Date.now();
    renderTimer();
  }
  function renderTimer() {
    var el = $('study-timer');
    if (el) el.textContent = '⏱ ' + text().time + ' ' + formatTime(currentElapsed());
  }
  var syncTimer = null;
  var lastSyncKey = '';
  function syncStudyProgress(force) {
    loadState();
    var username = String(appState().username || '');
    if (!username || username.toLowerCase() === 'guest') return;
    var solvedIds = Object.keys(state.solved || {}).filter(function (id) { return state.solved[id]; });
    var key = username.toLowerCase() + ':' + solvedIds.length + ':' + solvedIds.slice(-3).join(',');
    if (!force && key === lastSyncKey) return;
    lastSyncKey = key;
    clearTimeout(syncTimer);
    syncTimer = setTimeout(function () {
      fetch('/studies/progress', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ solved_ids: solvedIds })
      }).catch(function () { lastSyncKey = ''; });
    }, force ? 0 : 350);
  }

  function solvedCount(theme) {
    return puzzlesFor(theme).filter(function (p) { return state.solved[p.id]; }).length;
  }

  function renderThemes() {
    loadState();
    var t = text();
    $('study-title').textContent = '📚 ' + t.title;
    var grid = $('study-themes');
    grid.innerHTML = '';
    THEMES.forEach(function (theme) {
      var list = puzzlesFor(theme);
      var index = Math.min(Number(state.indexByTheme[theme] || 0), Math.max(0, list.length - 1));
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'study-theme-card';
      button.innerHTML = '<span class="study-theme-icon" aria-hidden="true">' + ICONS[theme] + '</span>' +
        '<strong></strong><small>' + solvedCount(theme) + '/' + list.length + ' · ' + t.continueAt + ' ' + (index + 1) + '</small>';
      button.querySelector('strong').textContent = t.themes[theme];
      button.addEventListener('click', function () { openTheme(theme); });
      grid.appendChild(button);
    });
  }

  function showMenu() {
    pauseTimer();
    puzzleActive = false;
    clearTimeout(replyTimer);
    $('study-menu-view').classList.remove('hidden');
    $('study-puzzle-view').classList.add('hidden');
    renderThemes();
  }

  function openTheme(theme) {
    loadState();
    pauseTimer();
    currentTheme = theme;
    state.theme = theme;
    saveState();
    $('study-menu-view').classList.add('hidden');
    $('study-puzzle-view').classList.remove('hidden');
    renderPuzzle();
  }

  function clearSelection() {
    selectedSquare = null;
    document.querySelectorAll('#study-board .study-selected').forEach(function (el) {
      el.classList.remove('study-selected');
    });
  }
  function drawArrow(uci) {
    var svg = $('study-arrow');
    if (!svg || !uci) return;
    var orientation = studyGame && studyGame.turn() === 'b' && studyStep === 0 ? 'black' : (currentPuzzle.fen.split(' ')[1] === 'b' ? 'black' : 'white');
    function center(square) {
      var file = square.charCodeAt(0) - 97;
      var rank = Number(square[1]) - 1;
      var x = orientation === 'white' ? file : 7 - file;
      var y = orientation === 'white' ? 7 - rank : rank;
      return [x * 100 + 50, y * 100 + 50];
    }
    var from = center(uci.slice(0, 2));
    var to = center(uci.slice(2, 4));
    svg.innerHTML = '<defs><marker id="study-arrow-head" markerWidth="5" markerHeight="5" refX="3.5" refY="2.5" orient="auto"><path d="M0,0 L5,2.5 L0,5 Z" fill="#22c55e"/></marker></defs>' +
      '<line x1="' + from[0] + '" y1="' + from[1] + '" x2="' + to[0] + '" y2="' + to[1] + '" stroke="#22c55e" stroke-width="18" stroke-linecap="round" opacity="0.88" marker-end="url(#study-arrow-head)"/>';
    svg.classList.remove('hidden');
  }
  function hideArrow() {
    var svg = $('study-arrow');
    if (svg) { svg.innerHTML = ''; svg.classList.add('hidden'); }
  }

  function renderPuzzle() {
    loadState();
    var list = puzzlesFor(currentTheme);
    if (!list.length) return;
    var index = Number(state.indexByTheme[currentTheme] || 0);
    index = ((index % list.length) + list.length) % list.length;
    state.indexByTheme[currentTheme] = index;
    currentPuzzle = list[index];
    studyGame = new Chess(currentPuzzle.fen);
    studyStep = 0;
    selectedSquare = null;
    puzzleActive = true;
    clearTimeout(replyTimer);
    hideArrow();

    var t = text();
    var side = currentPuzzle.fen.split(' ')[1] === 'b' ? t.black : t.white;
    $('study-puzzle-title').textContent = ICONS[currentTheme] + ' ' + t.themes[currentTheme] + ' · ' + (index + 1) + '/' + list.length;
    $('study-prompt').textContent = t.prompts[currentTheme] + ' ' + t.yourTurn + ': ' + side + '.';
    $('study-progress').textContent = solvedCount(currentTheme) + '/' + list.length + ' ✓';
    $('study-status').textContent = state.solved[currentPuzzle.id] ? '✓ ' + t.solved : '';
    $('study-menu-button').textContent = t.menu;
    $('study-next-button').textContent = t.next;
    $('study-solution-button').textContent = '💡 ' + t.solution;
    renderTimer();

    if (studyBoard && studyBoard.destroy) studyBoard.destroy();
    studyBoard = Chessboard('study-board', {
      position: currentPuzzle.fen,
      draggable: false,
      orientation: side === t.black ? 'black' : 'white',
      pieceTheme: typeof window.pieceSrc === 'function' ? window.pieceSrc : function (piece) { return '/static/pieces/' + piece + '.svg'; }
    });
    setTimeout(function () { if (studyBoard) studyBoard.resize(); }, 60);
    if (state.revealed[currentPuzzle.id] && !state.solved[currentPuzzle.id]) drawArrow(currentPuzzle.moves[0]);
    saveState();
    startTimer();
  }

  function completePuzzle() {
    state.solved[currentPuzzle.id] = true;
    pauseTimer();
    puzzleActive = false;
    $('study-status').textContent = '✓ ' + text().solved + ' ' + formatTime(currentElapsed());
    $('study-progress').textContent = solvedCount(currentTheme) + '/' + puzzlesFor(currentTheme).length + ' ✓';
    saveState();
    syncStudyProgress(true);
  }

  function applyMove(uci) {
    var move = studyGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    if (move && studyBoard) studyBoard.position(studyGame.fen(), false);
    return move;
  }

  function tryMove(from, to) {
    if (!puzzleActive || !currentPuzzle) return;
    var expected = currentPuzzle.moves[studyStep];
    var uci = from + to;
    var promotionUci = uci + 'q';
    var accepted = studyStep === 0 && (currentPuzzle.accepts || []).some(function (item) {
      return item === uci || item === promotionUci;
    });
    if (uci !== expected && promotionUci !== expected && !accepted) {
      state.attemptsById[currentPuzzle.id] = Number(state.attemptsById[currentPuzzle.id] || 0) + 1;
      saveState();
      $('study-status').textContent = text().wrong;
      var wrap = $('study-board-wrap');
      wrap.classList.remove('study-shake');
      void wrap.offsetWidth;
      wrap.classList.add('study-shake');
      return;
    }
    hideArrow();
    applyMove(accepted && uci !== expected && promotionUci !== expected ? (currentPuzzle.accepts.find(function (item) { return item === uci || item === promotionUci; })) : expected);
    if (accepted || studyStep + 1 >= currentPuzzle.moves.length) {
      completePuzzle();
      return;
    }
    var reply = currentPuzzle.moves[studyStep + 1];
    studyStep += 2;
    $('study-status').textContent = '';
    replyTimer = setTimeout(function () {
      applyMove(reply);
      if (state.revealed[currentPuzzle.id]) drawArrow(currentPuzzle.moves[studyStep]);
    }, 450);
  }

  function onBoardClick(event) {
    if (!puzzleActive || !studyGame) return;
    var squareEl = event.target.closest('#study-board [data-square]');
    if (!squareEl) return;
    var square = squareEl.dataset.square;
    if (!selectedSquare) {
      var piece = studyGame.get(square);
      if (piece && piece.color === studyGame.turn()) {
        selectedSquare = square;
        squareEl.classList.add('study-selected');
      }
      return;
    }
    if (square === selectedSquare) { clearSelection(); return; }
    var from = selectedSquare;
    clearSelection();
    tryMove(from, square);
  }

  function nextPuzzle() {
    loadState();
    pauseTimer();
    var list = puzzlesFor(currentTheme);
    state.indexByTheme[currentTheme] = (Number(state.indexByTheme[currentTheme] || 0) + 1) % list.length;
    saveState();
    renderPuzzle();
  }

  function showSolution() {
    if (!currentPuzzle || !studyGame) return;
    state.revealed[currentPuzzle.id] = true;
    saveState();
    var expected = currentPuzzle.moves[studyStep];
    drawArrow(expected);
    var probe = new Chess(studyGame.fen());
    var move = probe.move({ from: expected.slice(0, 2), to: expected.slice(2, 4), promotion: expected[4] || 'q' });
    $('study-status').textContent = '💡 ' + (move ? move.san : expected);
  }

  function open() {
    loadState();
    syncStudyProgress(false);
    if (currentPuzzle && puzzleActive && !$('study-puzzle-view').classList.contains('hidden')) {
      startTimer();
      return;
    }
    showMenu();
  }
  function pause() {
    pauseTimer();
  }

  document.addEventListener('DOMContentLoaded', function () {
    var board = $('study-board');
    if (board) board.addEventListener('click', onBoardClick);
    var menu = $('study-menu-button');
    if (menu) menu.addEventListener('click', showMenu);
    var next = $('study-next-button');
    if (next) next.addEventListener('click', nextPuzzle);
    var solution = $('study-solution-button');
    if (solution) solution.addEventListener('click', showSolution);
    timerInterval = setInterval(function () {
      if (puzzleActive && timerStartedAt && !document.hidden) renderTimer();
    }, 250);
    setInterval(function () { if (puzzleActive && timerStartedAt) pauseTimer(), startTimer(); }, 5000);
  });
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) pauseTimer();
    else if (puzzleActive) startTimer();
  });
  window.addEventListener('beforeunload', pauseTimer);

  window.CapybaraStudies = { open: open, pause: pause, showMenu: showMenu };
})();
