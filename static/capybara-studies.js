/* Capybara Chess — Estudos: 2.500 puzzles, 250 por tema.
   Progresso, puzzle atual e tempo gasto ficam salvos no aparelho, por conta. */
(function () {
  'use strict';

  var THEMES = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king'];
  var ICONS = { attack: '♞', defense: '♜', mate1: '♔', mate2: '♚', mate3: '♚', pawn: '♟', knight: '♞', bishop: '♝', queen: '♛', king: '♔' };
  var TEXT = {
    pt: { title: 'Estudos', menu: '☰ Menu', next: 'Próximo problema ▶', solution: 'Mostrar solução', solved: 'Resolvido!', wrong: 'Não é esse. Tenta de novo.', yourTurn: 'Sua vez', white: 'brancas', black: 'pretas', time: 'Tempo', of: 'de', continueAt: 'continuar no', themes: { attack: 'Ataque', defense: 'Defesa', mate1: 'Mate em 1', mate2: 'Mate em 2', mate3: 'Mate em 3', pawn: 'Avanços de peão', knight: 'Cavalos', bishop: 'Bispos', queen: 'Dama', king: 'Rei' }, prompts: { attack: 'Ataque e ganhe a peça.', defense: 'Defenda sua peça.', mate1: 'Dê mate em 1.', mate2: 'Dê mate em 2.', mate3: 'Dê mate em 3.', pawn: 'Avance o peão certo.', knight: 'Use o cavalo.', bishop: 'Use o bispo.', queen: 'Use a dama.', king: 'Use o rei.' } },
    en: { title: 'Studies', menu: '☰ Menu', next: 'Next puzzle ▶', solution: 'Show solution', solved: 'Solved!', wrong: 'Not that one. Try again.', yourTurn: 'Your move', white: 'white', black: 'black', time: 'Time', of: 'of', continueAt: 'continue at', themes: { attack: 'Attack', defense: 'Defense', mate1: 'Mate in 1', mate2: 'Mate in 2', mate3: 'Mate in 3', pawn: 'Pawn advances', knight: 'Knights', bishop: 'Bishops', queen: 'Queen', king: 'King' }, prompts: { attack: 'Attack and win the piece.', defense: 'Defend your piece.', mate1: 'Mate in 1.', mate2: 'Mate in 2.', mate3: 'Mate in 3.', pawn: 'Advance the right pawn.', knight: 'Use the knight.', bishop: 'Use the bishop.', queen: 'Use the queen.', king: 'Use the king.' } },
    es: { title: 'Estudios', menu: '☰ Menú', next: 'Siguiente problema ▶', solution: 'Mostrar solución', solved: '¡Resuelto!', wrong: 'No es esa. Inténtalo otra vez.', yourTurn: 'Tu turno', white: 'blancas', black: 'negras', time: 'Tiempo', of: 'de', continueAt: 'continuar en el', themes: { attack: 'Ataque', defense: 'Defensa', mate1: 'Mate en 1', mate2: 'Mate en 2', mate3: 'Mate en 3', pawn: 'Avances de peón', knight: 'Caballos', bishop: 'Alfiles', queen: 'Dama', king: 'Rey' }, prompts: { attack: 'Ataca y gana la pieza.', defense: 'Defiende tu pieza.', mate1: 'Mate en 1.', mate2: 'Mate en 2.', mate3: 'Mate en 3.', pawn: 'Avanza el peón correcto.', knight: 'Usa el caballo.', bishop: 'Usa el alfil.', queen: 'Usa la dama.', king: 'Usa el rey.' } },
    fr: { title: 'Études', menu: '☰ Menu', next: 'Problème suivant ▶', solution: 'Montrer la solution', solved: 'Résolu !', wrong: 'Pas celui-là. Réessaie.', yourTurn: 'À toi', white: 'blancs', black: 'noirs', time: 'Temps', of: 'sur', continueAt: 'continuer au', themes: { attack: 'Attaque', defense: 'Défense', mate1: 'Mat en 1', mate2: 'Mat en 2', mate3: 'Mat en 3', pawn: 'Avancées de pion', knight: 'Cavaliers', bishop: 'Fous', queen: 'Dame', king: 'Roi' }, prompts: { attack: 'Attaque et gagne la pièce.', defense: 'Défends ta pièce.', mate1: 'Mat en 1.', mate2: 'Mat en 2.', mate3: 'Mat en 3.', pawn: 'Avance le bon pion.', knight: 'Utilise le cavalier.', bishop: 'Utilise le fou.', queen: 'Utilise la dame.', king: 'Utilise le roi.' } },
    ru: { title: 'Задачи', menu: '☰ Меню', next: 'Следующая задача ▶', solution: 'Показать решение', solved: 'Решено!', wrong: 'Не этот ход. Попробуй ещё.', yourTurn: 'Ваш ход', white: 'белые', black: 'чёрные', time: 'Время', of: 'из', continueAt: 'продолжить с', themes: { attack: 'Атака', defense: 'Защита', mate1: 'Мат в 1', mate2: 'Мат в 2', mate3: 'Мат в 3', pawn: 'Ходы пешкой', knight: 'Кони', bishop: 'Слоны', queen: 'Ферзь', king: 'Король' }, prompts: { attack: 'Атакуйте и выиграйте фигуру.', defense: 'Защитите фигуру.', mate1: 'Мат в 1 ход.', mate2: 'Мат в 2 хода.', mate3: 'Мат в 3 хода.', pawn: 'Продвиньте нужную пешку.', knight: 'Используйте коня.', bishop: 'Используйте слона.', queen: 'Используйте ферзя.', king: 'Используйте короля.' } },
    de: { title: 'Studien', menu: '☰ Menü', next: 'Nächste Aufgabe ▶', solution: 'Lösung zeigen', solved: 'Gelöst!', wrong: 'Nicht dieser. Versuch es noch einmal.', yourTurn: 'Du bist dran', white: 'Weiß', black: 'Schwarz', time: 'Zeit', of: 'von', continueAt: 'weiter bei', themes: { attack: 'Angriff', defense: 'Verteidigung', mate1: 'Matt in 1', mate2: 'Matt in 2', mate3: 'Matt in 3', pawn: 'Bauernzüge', knight: 'Springer', bishop: 'Läufer', queen: 'Dame', king: 'König' }, prompts: { attack: 'Greife an und gewinne die Figur.', defense: 'Verteidige deine Figur.', mate1: 'Matt in 1.', mate2: 'Matt in 2.', mate3: 'Matt in 3.', pawn: 'Ziehe den richtigen Bauern.', knight: 'Nutze den Springer.', bishop: 'Nutze den Läufer.', queen: 'Nutze die Dame.', king: 'Nutze den König.' } },
    hi: { title: 'अध्ययन', menu: '☰ मेनू', next: 'अगली समस्या ▶', solution: 'समाधान दिखाएँ', solved: 'हल हो गया!', wrong: 'यह नहीं। फिर कोशिश करो।', yourTurn: 'तुम्हारी चाल', white: 'सफ़ेद', black: 'काला', time: 'समय', of: 'में से', continueAt: 'जारी रखें', themes: { attack: 'आक्रमण', defense: 'रक्षा', mate1: '1 में मात', mate2: '2 में मात', mate3: '3 में मात', pawn: 'प्यादा आगे', knight: 'घोड़े', bishop: 'ऊँट', queen: 'वज़ीर', king: 'राजा' }, prompts: { attack: 'आक्रमण करके मोहरा जीतो।', defense: 'अपने मोहरे की रक्षा करो।', mate1: '1 चाल में मात।', mate2: '2 चालों में मात।', mate3: '3 चालों में मात।', pawn: 'सही प्यादा आगे बढ़ाओ।', knight: 'घोड़े का उपयोग करो।', bishop: 'ऊँट का उपयोग करो।', queen: 'वज़ीर का उपयोग करो।', king: 'राजा का उपयोग करो।' } }
  };

  var GAMBIT_TEXT = {
    pt: { title: 'Estudos de gambitos', subtitle: '10 gambitos · lição com a capivara guia · 50 exercícios de cada', back: '← Gambitos', previous: 'Anterior', next: 'Próximo ▶', repeat: 'Repetir agora', exercises: 'Exercícios ▶', lesson: 'Ver lição', variants: 'Variantes e subvariantes', findMove: 'Encontre o lance', repeatPrompt: 'Sua vez: repita a ordem ensinada', watch: 'Olha só como se joga. Toque em Próximo.', lessonDone: 'Você repetiu certinho! Agora os exercícios.', exerciseDone: 'Exercício resolvido!', of: 'de', exercise: 'Exercício', withWhite: 'com as brancas', withBlack: 'com as pretas', move: 'Lance' },
    en: { title: 'Gambit studies', subtitle: '10 gambits · lesson with the guide capybara · 50 exercises each', back: '← Gambits', previous: 'Previous', next: 'Next ▶', repeat: 'Repeat now', exercises: 'Exercises ▶', lesson: 'View lesson', variants: 'Variants and sub-variants', findMove: 'Find the move', repeatPrompt: 'Your turn: repeat the order you learned', watch: 'Watch how it is played. Tap Next.', lessonDone: 'You repeated it perfectly! Now the exercises.', exerciseDone: 'Exercise solved!', of: 'of', exercise: 'Exercise', withWhite: 'with White', withBlack: 'with Black', move: 'Move' },
    es: { title: 'Estudios de gambitos', subtitle: '10 gambitos · lección con la capibara guía · 50 ejercicios de cada uno', back: '← Gambitos', previous: 'Anterior', next: 'Siguiente ▶', repeat: 'Repetir ahora', exercises: 'Ejercicios ▶', lesson: 'Ver lección', variants: 'Variantes y subvariantes', findMove: 'Encuentra la jugada', repeatPrompt: 'Tu turno: repite el orden enseñado', watch: 'Mira cómo se juega. Toca Siguiente.', lessonDone: '¡Lo repetiste perfecto! Ahora los ejercicios.', exerciseDone: '¡Ejercicio resuelto!', of: 'de', exercise: 'Ejercicio', withWhite: 'con blancas', withBlack: 'con negras', move: 'Jugada' },
    fr: { title: 'Études de gambits', subtitle: '10 gambits · leçon avec le capybara guide · 50 exercices chacun', back: '← Gambits', previous: 'Précédent', next: 'Suivant ▶', repeat: 'Répéter', exercises: 'Exercices ▶', lesson: 'Voir la leçon', variants: 'Variantes et sous-variantes', findMove: 'Trouve le coup', repeatPrompt: 'À toi : répète l’ordre appris', watch: 'Regarde comment ça se joue. Touche Suivant.', lessonDone: 'Parfaitement répété ! Place aux exercices.', exerciseDone: 'Exercice résolu !', of: 'sur', exercise: 'Exercice', withWhite: 'avec les blancs', withBlack: 'avec les noirs', move: 'Coup' },
    ru: { title: 'Изучение гамбитов', subtitle: '10 гамбитов · урок с капибарой-гидом · по 50 упражнений', back: '← Гамбиты', previous: 'Назад', next: 'Далее ▶', repeat: 'Повторить', exercises: 'Упражнения ▶', lesson: 'Урок', variants: 'Варианты и подварианты', findMove: 'Найдите ход', repeatPrompt: 'Ваш ход: повторите изученный порядок', watch: 'Смотрите, как это играется. Нажмите Далее.', lessonDone: 'Отлично повторили! Теперь упражнения.', exerciseDone: 'Упражнение решено!', of: 'из', exercise: 'Упражнение', withWhite: 'белыми', withBlack: 'чёрными', move: 'Ход' },
    de: { title: 'Gambit-Studien', subtitle: '10 Gambits · Lektion mit dem Capybara-Guide · je 50 Übungen', back: '← Gambits', previous: 'Zurück', next: 'Weiter ▶', repeat: 'Jetzt wiederholen', exercises: 'Übungen ▶', lesson: 'Lektion ansehen', variants: 'Varianten und Untervarianten', findMove: 'Finde den Zug', repeatPrompt: 'Du bist dran: wiederhole die gelernte Reihenfolge', watch: 'Schau zu, wie es gespielt wird. Tippe auf Weiter.', lessonDone: 'Perfekt wiederholt! Jetzt die Übungen.', exerciseDone: 'Übung gelöst!', of: 'von', exercise: 'Übung', withWhite: 'mit Weiß', withBlack: 'mit Schwarz', move: 'Zug' },
    hi: { title: 'गैम्बिट अध्ययन', subtitle: '10 गैम्बिट · गाइड कैपिबारा के साथ पाठ · हर एक के 50 अभ्यास', back: '← गैम्बिट', previous: 'पिछला', next: 'अगला ▶', repeat: 'अभी दोहराओ', exercises: 'अभ्यास ▶', lesson: 'पाठ देखें', variants: 'वेरिएंट और उप-वेरिएंट', findMove: 'चाल खोजो', repeatPrompt: 'तुम्हारी बारी: सीखा क्रम दोहराओ', watch: 'देखो कैसे खेला जाता है। अगला दबाओ।', lessonDone: 'बिल्कुल सही दोहराया! अब अभ्यास।', exerciseDone: 'अभ्यास हल हो गया!', of: 'में से', exercise: 'अभ्यास', withWhite: 'सफ़ेद से', withBlack: 'काले से', move: 'चाल' }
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
  var currentGambit = null;
  var gambitMode = 'lesson';
  var gambitGame = null;
  var gambitBoard = null;
  var gambitSelected = null;
  var gambitTimer = null;
  var lessonStep = 0;
  var repeatStep = 0;
  var exerciseStep = 0;
  var gambitBusy = false;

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
    state.gambitIndexById = state.gambitIndexById || {};
    state.gambitSolved = state.gambitSolved || {};
    state.gambitLessonDone = state.gambitLessonDone || {};
    state.gambitRevealed = state.gambitRevealed || {};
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
    var gambitIds = Object.keys(state.gambitSolved || {}).filter(function (id) { return state.gambitSolved[id]; });
    var key = username.toLowerCase() + ':' + solvedIds.length + ':' + gambitIds.length + ':' + solvedIds.slice(-3).join(',') + ':' + gambitIds.slice(-3).join(',');
    if (!force && key === lastSyncKey) return;
    lastSyncKey = key;
    clearTimeout(syncTimer);
    syncTimer = setTimeout(function () {
      fetch('/studies/progress', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ solved_ids: solvedIds, gambit_ids: gambitIds })
      }).catch(function () { lastSyncKey = ''; });
    }, force ? 0 : 350);
  }

  function solvedCount(theme) {
    return puzzlesFor(theme).filter(function (p) { return state.solved[p.id]; }).length;
  }

  function renderThemes() {
    loadState();
    var t = text();
    $('study-title').textContent = '' + t.title;
    var gt = gambitText();
    $('study-gambits-title').textContent = gt.title;
    $('study-gambits-subtitle').textContent = gt.subtitle;
    $('study-gambits-progress').textContent = gambitSolvedTotal() + '/500';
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
    clearTimeout(gambitTimer);
    $('study-menu-view').classList.remove('hidden');
    $('study-puzzle-view').classList.add('hidden');
    $('study-gambits-view').classList.add('hidden');
    $('study-gambit-view').classList.add('hidden');
    renderThemes();
  }

  function openTheme(theme) {
    loadState();
    pauseTimer();
    currentTheme = theme;
    state.theme = theme;
    saveState();
    $('study-menu-view').classList.add('hidden');
    $('study-gambits-view').classList.add('hidden');
    $('study-gambit-view').classList.add('hidden');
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
    $('study-solution-button').textContent = '' + t.solution;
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
    $('study-status').textContent = '' + (move ? move.san : expected);
  }

  function gambitText() { return GAMBIT_TEXT[appState().language] || GAMBIT_TEXT.pt; }
  function gambits() { return window.CAPYBARA_GAMBITS || []; }
  function gambitName(gambit) {
    return (gambit.names && (gambit.names[appState().language] || gambit.names.en)) || gambit.id;
  }
  function localized(obj) {
    if (!obj) return '';
    return obj[appState().language] || obj.en || obj.pt || '';
  }
  function gambitSolvedCount(gambit) {
    return gambit.exercises.filter(function (e) { return state.gambitSolved[e.id]; }).length;
  }
  function gambitSolvedTotal() {
    loadState();
    return gambits().reduce(function (sum, g) { return sum + gambitSolvedCount(g); }, 0);
  }
  function playerPlies(gambit) {
    var first = gambit.side === 'black' ? 1 : 0;
    var plies = [];
    for (var i = first; i < gambit.lesson.length; i += 2) plies.push(i);
    return plies;
  }
  function lessonGameAfter(playerCount) {
    var game = new Chess();
    var plies = playerPlies(currentGambit);
    var lastPly = playerCount <= 0 ? plies[0] - 1 : plies[playerCount - 1] + 1;
    for (var i = 0; i <= lastPly && i < currentGambit.lesson.length; i++) {
      var uci = currentGambit.lesson[i];
      game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    }
    return game;
  }
  function sanOf(game, uci) {
    var probe = new Chess(game.fen());
    var move = probe.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    return move ? move.san : uci;
  }
  function createGambitBoard() {
    if (gambitBoard && gambitBoard.destroy) gambitBoard.destroy();
    gambitBoard = Chessboard('gambit-board', {
      position: gambitGame.fen(),
      draggable: false,
      orientation: currentGambit.side,
      pieceTheme: typeof window.pieceSrc === 'function' ? window.pieceSrc : function (piece) { return '/static/pieces/' + piece + '.svg'; }
    });
    setTimeout(function () { if (gambitBoard) gambitBoard.resize(); }, 60);
  }
  function drawGambitArrow(uci) {
    var svg = $('gambit-arrow');
    if (!svg || !uci) return;
    function center(square) {
      var file = square.charCodeAt(0) - 97;
      var rank = Number(square[1]) - 1;
      var x = currentGambit.side === 'white' ? file : 7 - file;
      var y = currentGambit.side === 'white' ? 7 - rank : rank;
      return [x * 100 + 50, y * 100 + 50];
    }
    var from = center(uci.slice(0, 2));
    var to = center(uci.slice(2, 4));
    svg.innerHTML = '<defs><marker id="gambit-arrow-head" markerWidth="5" markerHeight="5" refX="3.5" refY="2.5" orient="auto"><path d="M0,0 L5,2.5 L0,5 Z" fill="#22c55e"/></marker></defs>' +
      '<line x1="' + from[0] + '" y1="' + from[1] + '" x2="' + to[0] + '" y2="' + to[1] + '" stroke="#22c55e" stroke-width="18" stroke-linecap="round" opacity="0.88" marker-end="url(#gambit-arrow-head)"/>';
    svg.classList.remove('hidden');
  }
  function hideGambitArrow() {
    var svg = $('gambit-arrow');
    if (svg) { svg.innerHTML = ''; svg.classList.add('hidden'); }
  }
  function walkCapy() {
    var capy = $('gambit-guide-capy');
    if (!capy) return;
    capy.classList.remove('gambit-walking');
    void capy.offsetWidth;
    capy.classList.add('gambit-walking');
  }
  function renderGambitHeader() {
    var gt = gambitText();
    $('gambit-title').textContent = (currentGambit.side === 'black' ? '♟' : '♙') + ' ' + gambitName(currentGambit) + ' · ' + currentGambit.eco;
    $('gambit-progress').textContent = gambitSolvedCount(currentGambit) + '/50 ✓';
    $('gambit-back-button').textContent = gt.back;
    $('gambit-prev-button').textContent = gt.previous;
    $('gambit-repeat-button').textContent = gambitMode === 'lesson' ? gt.repeat : gt.lesson;
    $('gambit-exercises-button').textContent = gambitMode === 'exercise' ? '' + text().solution : gt.exercises;
    $('gambit-prev-button').classList.toggle('hidden', gambitMode !== 'lesson');
    $('gambit-next-button').textContent = gambitMode === 'lesson' ? gt.next
      : (gambitMode === 'exercise' ? text().next : gt.exercises);
  }
  function renderVariants() {
    var wrap = $('gambit-variants');
    wrap.innerHTML = '';
    var label = document.createElement('span');
    label.className = 'w-full text-xs font-bold text-slate-300';
    label.textContent = gambitText().variants + ':';
    wrap.appendChild(label);
    currentGambit.variants.forEach(function (variant) {
      var chip = document.createElement('button');
      chip.type = 'button';
      chip.className = 'gambit-variant-chip';
      chip.textContent = variant.name;
      chip.addEventListener('click', function () {
        state.gambitIndexById[currentGambit.id] = variant.first_exercise;
        saveState();
        startExercises();
      });
      wrap.appendChild(chip);
    });
  }
  function showGambits() {
    loadState();
    pauseTimer();
    puzzleActive = false;
    clearTimeout(replyTimer);
    clearTimeout(gambitTimer);
    var gt = gambitText();
    $('study-gambits-heading').textContent = '♟ ' + gt.title;
    $('study-gambits-back').textContent = text().menu;
    var list = $('study-gambit-list');
    list.innerHTML = '';
    gambits().forEach(function (gambit) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'study-gambit-card';
      button.innerHTML = '<span class="study-theme-icon" aria-hidden="true">' + (gambit.side === 'black' ? '♟' : '♙') + '</span>' +
        '<strong></strong><small>' + gambitSolvedCount(gambit) + '/50 ✓</small>' +
        '<small class="gambit-side">' + (gambit.side === 'white' ? gt.withWhite : gt.withBlack) + ' · ' + gambit.eco + '</small>';
      button.querySelector('strong').textContent = gambitName(gambit);
      button.addEventListener('click', function () { openGambit(gambit.id); });
      list.appendChild(button);
    });
    $('study-menu-view').classList.add('hidden');
    $('study-puzzle-view').classList.add('hidden');
    $('study-gambit-view').classList.add('hidden');
    $('study-gambits-view').classList.remove('hidden');
  }
  function openGambit(id) {
    loadState();
    currentGambit = gambits().filter(function (g) { return g.id === id; })[0];
    if (!currentGambit) return;
    $('study-gambits-view').classList.add('hidden');
    $('study-gambit-view').classList.remove('hidden');
    renderVariants();
    startLesson();
  }
  function startLesson() {
    clearTimeout(gambitTimer);
    gambitMode = 'lesson';
    gambitBusy = false;
    lessonStep = 0;
    gambitSelected = null;
    gambitGame = lessonGameAfter(0);
    hideGambitArrow();
    renderGambitHeader();
    $('gambit-guide-text').textContent = localized(currentGambit.idea) + ' ' + gambitText().watch;
    $('gambit-prompt').textContent = gambitName(currentGambit) + ' · ' +
      (currentGambit.side === 'white' ? gambitText().withWhite : gambitText().withBlack);
    $('gambit-status').textContent = '';
    createGambitBoard();
    walkCapy();
  }
  function lessonNext() {
    if (gambitMode !== 'lesson' || gambitBusy) return;
    var plies = playerPlies(currentGambit);
    if (lessonStep >= plies.length) { startRepeat(); return; }
    gambitBusy = true;
    var ply = plies[lessonStep];
    var uci = currentGambit.lesson[ply];
    var notes = (currentGambit.notes && (currentGambit.notes[appState().language] || currentGambit.notes.en)) || [];
    drawGambitArrow(uci);
    walkCapy();
    $('gambit-guide-text').textContent = gambitText().move + ' ' + (lessonStep + 1) + ': ' +
      sanOf(gambitGame, uci) + ' — ' + (notes[lessonStep] || '');
    gambitTimer = setTimeout(function () {
      gambitGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
      if (gambitBoard) gambitBoard.position(gambitGame.fen(), true);
      lessonStep += 1;
      var reply = currentGambit.lesson[ply + 1];
      if (reply && lessonStep < plies.length) {
        gambitTimer = setTimeout(function () {
          gambitGame.move({ from: reply.slice(0, 2), to: reply.slice(2, 4), promotion: reply[4] || 'q' });
          if (gambitBoard) gambitBoard.position(gambitGame.fen(), true);
          hideGambitArrow();
          gambitBusy = false;
        }, 650);
      } else {
        hideGambitArrow();
        gambitBusy = false;
        if (lessonStep >= plies.length) $('gambit-status').textContent = '✓ ' + gambitText().repeat;
      }
    }, 550);
  }
  function lessonPrevious() {
    if (gambitMode !== 'lesson' || gambitBusy || lessonStep <= 0) return;
    lessonStep -= 1;
    gambitGame = lessonGameAfter(lessonStep);
    hideGambitArrow();
    $('gambit-guide-text').textContent = localized(currentGambit.idea) + ' ' + gambitText().watch;
    $('gambit-status').textContent = '';
    createGambitBoard();
  }
  function startRepeat() {
    clearTimeout(gambitTimer);
    gambitMode = 'repeat';
    gambitBusy = false;
    repeatStep = 0;
    gambitSelected = null;
    gambitGame = lessonGameAfter(0);
    hideGambitArrow();
    renderGambitHeader();
    $('gambit-guide-text').textContent = gambitText().repeatPrompt + ' (' + playerPlies(currentGambit).length + ').';
    $('gambit-prompt').textContent = gambitName(currentGambit);
    $('gambit-status').textContent = '';
    createGambitBoard();
    walkCapy();
  }
  function currentExercise() {
    var index = Number(state.gambitIndexById[currentGambit.id] || 0);
    index = ((index % 50) + 50) % 50;
    state.gambitIndexById[currentGambit.id] = index;
    return currentGambit.exercises[index];
  }
  function startExercises() {
    clearTimeout(gambitTimer);
    gambitMode = 'exercise';
    gambitBusy = false;
    exerciseStep = 0;
    gambitSelected = null;
    var exercise = currentExercise();
    gambitGame = new Chess(exercise.fen);
    hideGambitArrow();
    renderGambitHeader();
    var index = Number(state.gambitIndexById[currentGambit.id] || 0);
    $('gambit-guide-text').textContent = exercise.variant + ' — ' + localized(exercise.idea);
    $('gambit-prompt').textContent = gambitText().exercise + ' ' + (index + 1) + '/50 · ' + gambitText().findMove + '.';
    $('gambit-status').textContent = state.gambitSolved[exercise.id] ? '✓ ' + gambitText().exerciseDone : '';
    createGambitBoard();
    if (state.gambitRevealed[exercise.id] && !state.gambitSolved[exercise.id]) drawGambitArrow(exercise.moves[0]);
    saveState();
  }
  function nextExercise() {
    state.gambitIndexById[currentGambit.id] = (Number(state.gambitIndexById[currentGambit.id] || 0) + 1) % 50;
    saveState();
    startExercises();
  }
  function gambitWrong() {
    $('gambit-status').textContent = text().wrong;
    var wrap = $('gambit-board-wrap');
    wrap.classList.remove('study-shake');
    void wrap.offsetWidth;
    wrap.classList.add('study-shake');
  }
  function applyGambitMove(uci) {
    var move = gambitGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    if (move && gambitBoard) gambitBoard.position(gambitGame.fen(), true);
    return move;
  }
  function tryGambitMove(from, to) {
    if (!currentGambit || gambitBusy || gambitMode === 'lesson') return;
    var uci = from + to;
    if (gambitMode === 'repeat') {
      var plies = playerPlies(currentGambit);
      var expected = currentGambit.lesson[plies[repeatStep]];
      if (uci !== expected && uci + 'q' !== expected) { gambitWrong(); return; }
      hideGambitArrow();
      applyGambitMove(expected);
      repeatStep += 1;
      $('gambit-status').textContent = '✓ ' + repeatStep + '/' + plies.length;
      if (repeatStep >= plies.length) {
        state.gambitLessonDone[currentGambit.id] = true;
        saveState();
        $('gambit-guide-text').textContent = gambitText().lessonDone;
        walkCapy();
        return;
      }
      var reply = currentGambit.lesson[plies[repeatStep - 1] + 1];
      if (reply) {
        gambitBusy = true;
        gambitTimer = setTimeout(function () {
          applyGambitMove(reply);
          gambitBusy = false;
        }, 500);
      }
      return;
    }
    var exercise = currentExercise();
    var expectedMove = exercise.moves[exerciseStep];
    if (uci !== expectedMove && uci + 'q' !== expectedMove) { gambitWrong(); return; }
    hideGambitArrow();
    applyGambitMove(expectedMove);
    if (exerciseStep + 2 >= exercise.moves.length) {
      state.gambitSolved[exercise.id] = true;
      saveState();
      syncStudyProgress(true);
      renderGambitHeader();
      $('gambit-status').textContent = '✓ ' + gambitText().exerciseDone;
      walkCapy();
      return;
    }
    var opponentReply = exercise.moves[exerciseStep + 1];
    exerciseStep += 2;
    $('gambit-status').textContent = '';
    gambitBusy = true;
    gambitTimer = setTimeout(function () {
      applyGambitMove(opponentReply);
      gambitBusy = false;
      if (state.gambitRevealed[exercise.id]) drawGambitArrow(exercise.moves[exerciseStep]);
    }, 500);
  }
  function onGambitBoardClick(event) {
    if (!currentGambit || gambitMode === 'lesson' || gambitBusy) return;
    var squareEl = event.target.closest('#gambit-board [data-square]');
    if (!squareEl) return;
    var square = squareEl.dataset.square;
    if (!gambitSelected) {
      var piece = gambitGame.get(square);
      if (piece && piece.color === gambitGame.turn()) {
        gambitSelected = square;
        squareEl.classList.add('study-selected');
      }
      return;
    }
    if (square === gambitSelected) {
      gambitSelected = null;
      document.querySelectorAll('#gambit-board .study-selected').forEach(function (el) { el.classList.remove('study-selected'); });
      return;
    }
    var from = gambitSelected;
    gambitSelected = null;
    document.querySelectorAll('#gambit-board .study-selected').forEach(function (el) { el.classList.remove('study-selected'); });
    tryGambitMove(from, square);
  }
  function showGambitSolution() {
    if (!currentGambit) return;
    if (gambitMode === 'repeat') {
      var plies = playerPlies(currentGambit);
      var expected = currentGambit.lesson[plies[repeatStep]];
      drawGambitArrow(expected);
      $('gambit-status').textContent = '' + sanOf(gambitGame, expected);
      return;
    }
    if (gambitMode !== 'exercise') return;
    var exercise = currentExercise();
    state.gambitRevealed[exercise.id] = true;
    saveState();
    var move = exercise.moves[exerciseStep];
    drawGambitArrow(move);
    $('gambit-status').textContent = '' + sanOf(gambitGame, move);
  }

  function open() {
    loadState();
    syncStudyProgress(false);
    if (!$('study-gambit-view').classList.contains('hidden') || !$('study-gambits-view').classList.contains('hidden')) return;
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
    var gambitsCard = $('study-gambits-card');
    if (gambitsCard) gambitsCard.addEventListener('click', showGambits);
    var gambitsBack = $('study-gambits-back');
    if (gambitsBack) gambitsBack.addEventListener('click', showMenu);
    var gambitBoardEl = $('gambit-board');
    if (gambitBoardEl) gambitBoardEl.addEventListener('click', onGambitBoardClick);
    var gambitBack = $('gambit-back-button');
    if (gambitBack) gambitBack.addEventListener('click', showGambits);
    var gambitPrev = $('gambit-prev-button');
    if (gambitPrev) gambitPrev.addEventListener('click', lessonPrevious);
    var gambitNext = $('gambit-next-button');
    if (gambitNext) gambitNext.addEventListener('click', function () {
      if (gambitMode === 'lesson') lessonNext();
      else if (gambitMode === 'exercise') nextExercise();
      else startExercises();
    });
    var gambitRepeat = $('gambit-repeat-button');
    if (gambitRepeat) gambitRepeat.addEventListener('click', function () {
      if (gambitMode === 'lesson') startRepeat();
      else startLesson();
    });
    var gambitExercises = $('gambit-exercises-button');
    if (gambitExercises) gambitExercises.addEventListener('click', function () {
      if (gambitMode === 'exercise') showGambitSolution();
      else startExercises();
    });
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

  window.CapybaraStudies = { open: open, pause: pause, showMenu: showMenu, showGambits: showGambits };
})();
