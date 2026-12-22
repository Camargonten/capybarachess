/* Capybara Chess — Estudos: 2.500 puzzles, 250 por tema.
   Progresso, puzzle atual e tempo gasto ficam salvos no aparelho, por conta. */
(function () {
  'use strict';

  var THEMES = ['attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn', 'knight', 'bishop', 'queen', 'king'];
  // Beta 141 (500#374/300#192): icones de tema em SVG (pecas de
  // static/pieces; ataque/defesa com path proprio; mate = rei +
  // numeral), nunca glifo de fonte. Decorativo: alt vazio/aria-hidden.
  function pieceIcon(piece) {
    return '<img src="/static/pieces/' + piece + '.svg" alt="" aria-hidden="true">';
  }
  function themeIcon(theme) {
    if (theme === 'attack') {
      return '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20 16.5 7.5M14 4l6 6-3 1-4-4zM4 14l6 6"/></svg>';
    }
    if (theme === 'defense') {
      return '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l7 3v5c0 5-3 8-7 10-4-2-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg>';
    }
    if (theme === 'mate1' || theme === 'mate2' || theme === 'mate3') {
      return '<span class="study-mate-icon">' + pieceIcon(theme === 'mate1' ? 'wK' : 'bK') +
        '<small aria-hidden="true">' + theme.slice(-1) + '</small></span>';
    }
    return pieceIcon({ pawn: 'bP', knight: 'bN', bishop: 'bB', queen: 'bQ', king: 'wK' }[theme] || 'wP');
  }
  var TEXT = {
    pt: { title: 'Estudos', menu: 'Menu', next: 'Próximo problema', solution: 'Mostrar solução', solved: 'Resolvido!', wrong: 'Não é esse. Tente de novo.', yourTurn: 'Sua vez', white: 'brancas', black: 'pretas', time: 'Tempo', of: 'de', continueAt: 'continuar no', boardLabel: 'Tabuleiro de Estudos. Use as setas para mover o cursor, Enter ou Espaço para selecionar a casa e Esc para limpar a seleção.', gambitBoardLabel: 'Tabuleiro de gambitos. Use as setas para mover o cursor, Enter ou Espaço para selecionar a casa e Esc para limpar a seleção.', selected: 'Selecionado', selectionCleared: 'Seleção limpa', emptySquare: 'casa vazia', pieces: { p: 'peão', n: 'cavalo', b: 'bispo', r: 'torre', q: 'dama', k: 'rei' }, themes: { attack: 'Ataque', defense: 'Defesa', mate1: 'Mate em 1', mate2: 'Mate em 2', mate3: 'Mate em 3', pawn: 'Avanços de peão', knight: 'Cavalos', bishop: 'Bispos', queen: 'Dama', king: 'Rei' }, prompts: { attack: 'Ataque e ganhe a peça.', defense: 'Defenda sua peça.', mate1: 'Dê mate em 1.', mate2: 'Dê mate em 2.', mate3: 'Dê mate em 3.', pawn: 'Avance o peão certo.', knight: 'Use o cavalo.', bishop: 'Use o bispo.', queen: 'Use a dama.', king: 'Use o rei.' } },
    en: { title: 'Studies', menu: 'Menu', next: 'Next puzzle', solution: 'Show solution', solved: 'Solved!', wrong: 'Not that one. Try again.', yourTurn: 'Your move', white: 'white', black: 'black', time: 'Time', of: 'of', continueAt: 'continue at', boardLabel: 'Studies board. Use the arrow keys to move the cursor, Enter or Space to select a square, and Esc to clear the selection.', gambitBoardLabel: 'Gambit board. Use the arrow keys to move the cursor, Enter or Space to select a square, and Esc to clear the selection.', selected: 'Selected', selectionCleared: 'Selection cleared', emptySquare: 'empty square', pieces: { p: 'pawn', n: 'knight', b: 'bishop', r: 'rook', q: 'queen', k: 'king' }, themes: { attack: 'Attack', defense: 'Defense', mate1: 'Mate in 1', mate2: 'Mate in 2', mate3: 'Mate in 3', pawn: 'Pawn advances', knight: 'Knights', bishop: 'Bishops', queen: 'Queen', king: 'King' }, prompts: { attack: 'Attack and win the piece.', defense: 'Defend your piece.', mate1: 'Mate in 1.', mate2: 'Mate in 2.', mate3: 'Mate in 3.', pawn: 'Advance the right pawn.', knight: 'Use the knight.', bishop: 'Use the bishop.', queen: 'Use the queen.', king: 'Use the king.' } },
    es: { title: 'Estudios', menu: 'Menú', next: 'Siguiente problema', solution: 'Mostrar solución', solved: '¡Resuelto!', wrong: 'No es esa. Inténtalo otra vez.', yourTurn: 'Tu turno', white: 'blancas', black: 'negras', time: 'Tiempo', of: 'de', continueAt: 'continuar en el', boardLabel: 'Tablero de Estudios. Usa las flechas para mover el cursor, Intro o Espacio para seleccionar una casilla y Esc para limpiar la selección.', gambitBoardLabel: 'Tablero de gambitos. Usa las flechas para mover el cursor, Intro o Espacio para seleccionar una casilla y Esc para limpiar la selección.', selected: 'Seleccionado', selectionCleared: 'Selección limpiada', emptySquare: 'casilla vacía', pieces: { p: 'peón', n: 'caballo', b: 'alfil', r: 'torre', q: 'dama', k: 'rey' }, themes: { attack: 'Ataque', defense: 'Defensa', mate1: 'Mate en 1', mate2: 'Mate en 2', mate3: 'Mate en 3', pawn: 'Avances de peón', knight: 'Caballos', bishop: 'Alfiles', queen: 'Dama', king: 'Rey' }, prompts: { attack: 'Ataca y gana la pieza.', defense: 'Defiende tu pieza.', mate1: 'Mate en 1.', mate2: 'Mate en 2.', mate3: 'Mate en 3.', pawn: 'Avanza el peón correcto.', knight: 'Usa el caballo.', bishop: 'Usa el alfil.', queen: 'Usa la dama.', king: 'Usa el rey.' } },
    fr: { title: 'Études', menu: 'Menu', next: 'Problème suivant', solution: 'Montrer la solution', solved: 'Résolu !', wrong: 'Pas celui-là. Réessaie.', yourTurn: 'À toi', white: 'blancs', black: 'noirs', time: 'Temps', of: 'sur', continueAt: 'continuer au', boardLabel: 'Échiquier des Études. Utilise les flèches pour déplacer le curseur, Entrée ou Espace pour sélectionner une case et Échap pour effacer la sélection.', gambitBoardLabel: 'Échiquier des gambits. Utilise les flèches pour déplacer le curseur, Entrée ou Espace pour sélectionner une case et Échap pour effacer la sélection.', selected: 'Sélectionné', selectionCleared: 'Sélection effacée', emptySquare: 'case vide', pieces: { p: 'pion', n: 'cavalier', b: 'fou', r: 'tour', q: 'dame', k: 'roi' }, themes: { attack: 'Attaque', defense: 'Défense', mate1: 'Mat en 1', mate2: 'Mat en 2', mate3: 'Mat en 3', pawn: 'Avancées de pion', knight: 'Cavaliers', bishop: 'Fous', queen: 'Dame', king: 'Roi' }, prompts: { attack: 'Attaque et gagne la pièce.', defense: 'Défends ta pièce.', mate1: 'Mat en 1.', mate2: 'Mat en 2.', mate3: 'Mat en 3.', pawn: 'Avance le bon pion.', knight: 'Utilise le cavalier.', bishop: 'Utilise le fou.', queen: 'Utilise la dame.', king: 'Utilise le roi.' } },
    ru: { title: 'Задачи', menu: 'Меню', next: 'Следующая задача', solution: 'Показать решение', solved: 'Решено!', wrong: 'Не этот ход. Попробуй ещё.', yourTurn: 'Ваш ход', white: 'белые', black: 'чёрные', time: 'Время', of: 'из', continueAt: 'продолжить с', boardLabel: 'Доска задач. Стрелками двигайте курсор, Enter или пробел выбирает клетку, Esc сбрасывает выбор.', gambitBoardLabel: 'Доска гамбитов. Стрелками двигайте курсор, Enter или пробел выбирает клетку, Esc сбрасывает выбор.', selected: 'Выбрано', selectionCleared: 'Выбор сброшен', emptySquare: 'пустая клетка', pieces: { p: 'пешка', n: 'конь', b: 'слон', r: 'ладья', q: 'ферзь', k: 'король' }, themes: { attack: 'Атака', defense: 'Защита', mate1: 'Мат в 1', mate2: 'Мат в 2', mate3: 'Мат в 3', pawn: 'Ходы пешкой', knight: 'Кони', bishop: 'Слоны', queen: 'Ферзь', king: 'Король' }, prompts: { attack: 'Атакуйте и выиграйте фигуру.', defense: 'Защитите фигуру.', mate1: 'Мат в 1 ход.', mate2: 'Мат в 2 хода.', mate3: 'Мат в 3 хода.', pawn: 'Продвиньте нужную пешку.', knight: 'Используйте коня.', bishop: 'Используйте слона.', queen: 'Используйте ферзя.', king: 'Используйте короля.' } },
    de: { title: 'Studien', menu: 'Menü', next: 'Nächste Aufgabe', solution: 'Lösung zeigen', solved: 'Gelöst!', wrong: 'Nicht dieser. Versuch es noch einmal.', yourTurn: 'Du bist dran', white: 'Weiß', black: 'Schwarz', time: 'Zeit', of: 'von', continueAt: 'weiter bei', boardLabel: 'Studienbrett. Mit den Pfeiltasten bewegst du den Cursor, mit Eingabe oder Leertaste wählst du ein Feld, mit Esc löschst du die Auswahl.', gambitBoardLabel: 'Gambitbrett. Mit den Pfeiltasten bewegst du den Cursor, mit Eingabe oder Leertaste wählst du ein Feld, mit Esc löschst du die Auswahl.', selected: 'Ausgewählt', selectionCleared: 'Auswahl gelöscht', emptySquare: 'leeres Feld', pieces: { p: 'Bauer', n: 'Springer', b: 'Läufer', r: 'Turm', q: 'Dame', k: 'König' }, themes: { attack: 'Angriff', defense: 'Verteidigung', mate1: 'Matt in 1', mate2: 'Matt in 2', mate3: 'Matt in 3', pawn: 'Bauernzüge', knight: 'Springer', bishop: 'Läufer', queen: 'Dame', king: 'König' }, prompts: { attack: 'Greife an und gewinne die Figur.', defense: 'Verteidige deine Figur.', mate1: 'Matt in 1.', mate2: 'Matt in 2.', mate3: 'Matt in 3.', pawn: 'Ziehe den richtigen Bauern.', knight: 'Nutze den Springer.', bishop: 'Nutze den Läufer.', queen: 'Nutze die Dame.', king: 'Nutze den König.' } },
    hi: { title: 'अध्ययन', menu: 'मेनू', next: 'अगली समस्या', solution: 'समाधान दिखाएँ', solved: 'हल हो गया!', wrong: 'यह नहीं। फिर कोशिश करो।', yourTurn: 'तुम्हारी चाल', white: 'सफ़ेद', black: 'काला', time: 'समय', of: 'में से', continueAt: 'जारी रखें', boardLabel: 'अध्ययन बोर्ड। तीर कुंजियों से कर्सर चलाओ, Enter या Space से घर चुनो और Esc से चयन साफ़ करो।', gambitBoardLabel: 'गैम्बिट बोर्ड। तीर कुंजियों से कर्सर चलाओ, Enter या Space से घर चुनो और Esc से चयन साफ़ करो।', selected: 'चयनित', selectionCleared: 'चयन साफ़ किया गया', emptySquare: 'खाली घर', pieces: { p: 'प्यादा', n: 'घोड़ा', b: 'ऊँट', r: 'हाथी', q: 'वज़ीर', k: 'राजा' }, themes: { attack: 'आक्रमण', defense: 'रक्षा', mate1: '1 में मात', mate2: '2 में मात', mate3: '3 में मात', pawn: 'प्यादा आगे', knight: 'घोड़े', bishop: 'ऊँट', queen: 'वज़ीर', king: 'राजा' }, prompts: { attack: 'आक्रमण करके मोहरा जीतो।', defense: 'अपने मोहरे की रक्षा करो।', mate1: '1 चाल में मात।', mate2: '2 चालों में मात।', mate3: '3 चालों में मात।', pawn: 'सही प्यादा आगे बढ़ाओ।', knight: 'घोड़े का उपयोग करो।', bishop: 'ऊँट का उपयोग करो।', queen: 'वज़ीर का उपयोग करो।', king: 'राजा का उपयोग करो।' } },
    zh: { title: '学习', menu: '菜单', next: '下一题', solution: '显示答案', solved: '解对了！', wrong: '不对，再试一次。', yourTurn: '轮到你了', white: '白方', black: '黑方', time: '时间', of: '共', continueAt: '继续第', boardLabel: '学习棋盘。用方向键移动光标，按 Enter 或空格选格，按 Esc 清除选择。', gambitBoardLabel: '弃兵棋盘。用方向键移动光标，按 Enter 或空格选格，按 Esc 清除选择。', selected: '已选中', selectionCleared: '已清除选择', emptySquare: '空格', pieces: { p: '兵', n: '马', b: '象', r: '车', q: '后', k: '王' }, themes: { attack: '进攻', defense: '防守', mate1: '一步杀', mate2: '两步杀', mate3: '三步杀', pawn: '兵的进击', knight: '马', bishop: '象', queen: '后', king: '王' }, prompts: { attack: '进攻并赢得棋子。', defense: '保住你的棋子。', mate1: '一步杀棋。', mate2: '两步杀棋。', mate3: '三步杀棋。', pawn: '推进正确的兵。', knight: '使用马。', bishop: '使用象。', queen: '使用后。', king: '使用王。' } },
    uk: { title: 'Задачі', menu: 'Меню', next: 'Наступна задача', solution: 'Показати рішення', solved: 'Розв’язано!', wrong: 'Не той хід. Спробуй ще.', yourTurn: 'Ваш хід', white: 'білі', black: 'чорні', time: 'Час', of: 'з', continueAt: 'продовжити з', boardLabel: 'Дошка задач. Стрілками рухайте курсор, Enter або пробіл вибирає клітинку, Esc скидає вибір.', gambitBoardLabel: 'Дошка гамбітів. Стрілками рухайте курсор, Enter або пробіл вибирає клітинку, Esc скидає вибір.', selected: 'Вибрано', selectionCleared: 'Вибір скинуто', emptySquare: 'порожня клітинка', pieces: { p: 'пішак', n: 'кінь', b: 'слон', r: 'тура', q: 'ферзь', k: 'король' }, themes: { attack: 'Атака', defense: 'Захист', mate1: 'Мат в 1', mate2: 'Мат в 2', mate3: 'Мат в 3', pawn: 'Ходи пішаком', knight: 'Коні', bishop: 'Слони', queen: 'Ферзь', king: 'Король' }, prompts: { attack: 'Атакуйте і виграйте фігуру.', defense: 'Захистіть свою фігуру.', mate1: 'Мат в 1 хід.', mate2: 'Мат в 2 ходи.', mate3: 'Мат в 3 ходи.', pawn: 'Просуньте потрібний пішак.', knight: 'Використовуйте коня.', bishop: 'Використовуйте слона.', queen: 'Використовуйте ферзя.', king: 'Використовуйте короля.' } },
    tr: { title: 'Çalışmalar', menu: 'Menü', next: 'Sonraki soru', solution: 'Çözümü göster', solved: 'Çözüldü!', wrong: 'Bu değil. Tekrar dene.', yourTurn: 'Sıra sende', white: 'beyaz', black: 'siyah', time: 'Süre', of: 'içinden', continueAt: 'şuradan devam et', boardLabel: 'Çalışma tahtası. İmleci ok tuşlarıyla hareket ettir, Enter veya Boşluk kareyi seçer, Esc seçimi temizler.', gambitBoardLabel: 'Gambit tahtası. İmleci ok tuşlarıyla hareket ettir, Enter veya Boşluk kareyi seçer, Esc seçimi temizler.', selected: 'Seçildi', selectionCleared: 'Seçim temizlendi', emptySquare: 'boş kare', pieces: { p: 'piyon', n: 'at', b: 'fil', r: 'kale', q: 'vezir', k: 'şah' }, themes: { attack: 'Atak', defense: 'Savunma', mate1: '1 hamlede mat', mate2: '2 hamlede mat', mate3: '3 hamlede mat', pawn: 'Piyon ilerleyişi', knight: 'Atlar', bishop: 'Filler', queen: 'Vezir', king: 'Şah' }, prompts: { attack: 'Saldır ve taşı kazan.', defense: 'Taşını koru.', mate1: '1 hamlede mat et.', mate2: '2 hamlede mat et.', mate3: '3 hamlede mat et.', pawn: 'Doğru piyonu ilerlet.', knight: 'Atı kullan.', bishop: 'Fili kullan.', queen: 'Veziri kullan.', king: 'Şahı kullan.' } },
    ar: { title: 'دراسات', menu: 'القائمة', next: 'المشكلة التالية', solution: 'إظهار الحل', solved: 'تم الحل!', wrong: 'ليست هذه. حاول مرة أخرى.', yourTurn: 'دورك', white: 'الأبيض', black: 'الأسود', time: 'الوقت', of: 'من', continueAt: 'المتابعة من', boardLabel: 'لوحة الدراسات. استخدم الأسهم لتحريك المؤشر، وEnter أو المسافة لاختيار مربع، وEsc لمسح الاختيار.', gambitBoardLabel: 'لوحة الغامبت. استخدم الأسهم لتحريك المؤشر، وEnter أو المسافة لاختيار مربع، وEsc لمسح الاختيار.', selected: 'تم الاختيار', selectionCleared: 'تم مسح الاختيار', emptySquare: 'مربع فارغ', pieces: { p: 'بيدق', n: 'حصان', b: 'فيل', r: 'قلعة', q: 'وزير', k: 'ملك' }, themes: { attack: 'هجوم', defense: 'دفاع', mate1: 'مات في 1', mate2: 'مات في 2', mate3: 'مات في 3', pawn: 'تقدم البيدق', knight: 'الأحصنة', bishop: 'الفيلة', queen: 'الوزير', king: 'الملك' }, prompts: { attack: 'اهجم واكسب القطعة.', defense: 'دافع عن قطعتك.', mate1: 'مات في حركة واحدة.', mate2: 'مات في حركتين.', mate3: 'مات في 3 حركات.', pawn: 'قدّم البيدق الصحيح.', knight: 'استخدم الحصان.', bishop: 'استخدم الفيل.', queen: 'استخدم الوزير.', king: 'استخدم الملك.' } },
  };

  var GAMBIT_TEXT = {
    pt: { daily: 'Desafio do dia', dailySub: 'Um desafio novo todo dia', reviewed: 'Exercício revisado: não conta no progresso.', alternative: 'Outro lance forte! O motor confirma que ele também é bom.', checking: 'Verificando com o motor...', offlineJudge: 'Sem conexão para conferir esse lance. Tente o lance da lição ou volte com internet.', title: 'Estudos de gambitos', subtitle: '10 gambitos · lição com o Super GM Camargo · 50 exercícios de cada', back: 'Gambitos', previous: 'Anterior', next: 'Próximo', repeat: 'Repetir agora', exercises: 'Exercícios', lesson: 'Ver lição', variants: 'Variantes e subvariantes', findMove: 'Encontre o lance', repeatPrompt: 'Sua vez: repita a ordem ensinada', watch: 'Olha só como se joga. Toque em Próximo lance.', lessonDone: 'Você repetiu certinho! Agora os exercícios.', exerciseDone: 'Exercício resolvido!', of: 'de', exercise: 'Exercício', withWhite: 'com as brancas', withBlack: 'com as pretas', move: 'Lance', learn: 'Aprender', mainLesson: 'Lição principal', seen: 'Assistida', nextMove: 'Próximo lance', skipRepeat: 'Repetir', skipExercises: 'Exercícios', skipLineExercises: 'Exercícios da linha', goExercises: 'Ir aos exercícios', goLineExercises: 'Ir aos exercícios desta linha', showMove: 'Lance', step: 'Passo', youWhite: 'você joga de brancas', youBlack: 'você joga de pretas', review: 'Revisão', ideaAfter: 'Encontre o lance da linha que você aprendeu. A ideia aparece depois da primeira tentativa.', continuation: 'E agora {san} continua a linha.', correct: 'Certo', hintSquare: 'Olhe para a casa {square}.', opponentReply: 'Ele responde', capCastle: 'roque: rei seguro e torre no jogo', capMate: 'xeque-mate, a armadilha fecha aqui', capMateAgainst: 'xeque-mate contra você: era essa a armadilha para evitar', capCapture: 'captura {captured} em {square}', capCaptureCheck: 'captura {captured} em {square} com xeque', capCheck: 'dá xeque e força a resposta', capPromotion: 'promove em {square}', capDevelop: 'desenvolve {piece} para {square}', capCenter: 'ocupa o centro em {square}', capAdvance: 'avança o peão para {square}', capPiece: '{piece} para {square}, melhorando a peça', opponentStarts: 'Ele começa com {san}.', nextLesson: 'Próxima lição: {name}', pendingExercise: 'Exercício pendente: {n}/5', nextExercise: 'Próximo exercício', skipExercise: 'Pular exercício', reviewBlock: 'Revisar este bloco', reviewNext: 'Próximo da revisão', completeGambit: 'Concluir gambito', gambitComplete: 'Gambito completo!', gambitCompleteText: 'Você fez os {total} de {total} exercícios. O plano ficou: {plan}', nextGambit: 'Próximo gambito: {name}', reviewVariants: 'Revisar variantes', continueAt: 'Continuar: {name}', continuing: 'Continuando: {name} · {stage}', restart: 'Recomeçar do início', stageLesson: 'lição', stageRepeat: 'repetir', stageExercise: 'exercício', warnNotLearned: 'Você ainda não aprendeu esta linha. O exercício cobra o lance dela.', learnNow: 'Aprender agora', exerciseAnyway: 'Exercitar mesmo assim', withoutLearning: 'sem aprender', assisted: 'Assistida', repeated: 'Repetida', exercisesOf: '{n} de {total} exercícios', whiteGroup: 'De brancas', blackGroup: 'De pretas', studiesMenu: 'Menu de Estudos', solutionShort: 'Solução', intro: 'Introdução', lessonWatched: 'Lição assistida. Agora repita você.', repeatToUnlock: 'Repita os {n} lances para liberar o próximo passo.', blockComplete: 'Bloco completo!', skippedNotice: 'Você pulou o {n}/5 — ele volta no fim do bloco.', pendingNotice: 'Falta o exercício {n}/5 deste bloco.', illegalMove: 'Esse lance não é legal aqui.', illegalCheck: 'Esse lance não é legal aqui: seu rei está em xeque, precisa sair do xeque.', hintPiece: 'Mova {piece}.', solutionLabel: 'Solução: {san}', nowPlayIt: 'Agora jogue você, sem a seta.', alternativeBridge: 'A linha segue com {san}; é ela que o próximo exercício cobra.', tapNextMove: 'Toque em Próximo lance para continuar.', tapNextExercise: 'Exercício resolvido — toque no botão principal para continuar.', emptySelect: 'casa vazia, selecione uma peça sua', prevUnavailableRepeat: 'Anterior indisponível no repetir — use Ver lição', prevUnavailableStart: 'Você já está no primeiro exercício do bloco', youAreHere: 'você está aqui', learnVariant: 'Aprender {name}', exercisesVariant: 'Exercícios de {name}, {n} de 5', continueTrail: 'Continuar', reviewMainLesson: 'Revisar lição principal', ecoCode: 'código da abertura: {eco}', ideaAfterShortcut: 'Encontre o lance desta linha. A ideia aparece depois da primeira tentativa.', endOfLine: 'Fim da linha ensinada — daqui você joga pelo plano.', escapeCheck: 'Ele sai do xeque com {san}.', wrongContrast: 'Seu lance não faz o que a linha faz nesta posição.', blockProgress: 'Bloco: {done} de 5 resolvidos, {skipped} pulado(s)', backToExercise: 'Voltar ao exercício {n}/5', backToRepeat: 'Voltar ao repetir (passo {n})', repeatDoneNext: 'Você repetiu certinho! Agora a próxima lição.', prevUnavailableLesson: 'Você já está no início da lição', guideMore: 'toque para ler tudo', guideLess: 'toque para recolher', busyReason: 'Aguarde a resposta dele', moveEndReason: 'Você já está no fim da linha', solutionDoneReason: 'Exercício já resolvido', menuShort: 'Menu', trainShort: 'Treinar', repeatShort: 'Repetir', lessonShort: 'Ver lição', moveShort: 'Lance', reviewBlockShort: 'Revisar bloco', restartShort: 'Reiniciar', backExerciseShort: 'Voltar {n}/5', backRepeatShort: 'Voltar passo {n}', reviewVariantsShort: 'Revisar variantes', solShort: 'Solução' },
    en: { daily: 'Challenge of the day', dailySub: 'A new challenge every day', reviewed: 'Reviewed exercise: it does not count toward progress.', alternative: 'Another strong move! The engine confirms it is also good.', checking: 'Checking with the engine...', offlineJudge: 'No connection to check this move. Try the lesson move or come back online.', title: 'Gambit studies', subtitle: '10 gambits · lesson with Super GM Camargo · 50 exercises each', back: 'Gambits', previous: 'Previous', next: 'Next', repeat: 'Repeat now', exercises: 'Exercises', lesson: 'View lesson', variants: 'Variants and sub-variants', findMove: 'Find the move', repeatPrompt: 'Your turn: repeat the order you learned', watch: 'Watch how it is played. Tap Next.', lessonDone: 'You repeated it perfectly! Now the exercises.', exerciseDone: 'Exercise solved!', of: 'of', exercise: 'Exercise', withWhite: 'with White', withBlack: 'with Black', move: 'Move', learn: 'Learn', mainLesson: 'Main lesson', seen: 'Lesson seen', nextMove: 'Next move', skipRepeat: 'Skip to repeat', skipExercises: 'Skip to the exercises', skipLineExercises: 'Skip to this line’s exercises', goExercises: 'Go to the exercises', goLineExercises: 'Go to this line’s exercises', showMove: 'Show move', step: 'Step', youWhite: 'you play White', youBlack: 'you play Black', review: 'Review', ideaAfter: 'Find the move from the line you learned. The idea appears after your first try.', continuation: 'And now {san} continues the line.', correct: 'Correct', hintSquare: 'Look at the {square} square.', opponentReply: 'He replies', capCastle: 'castling: king safe and rook in play', capMate: 'checkmate, the trap closes here', capMateAgainst: 'checkmate against you: this was the trap to avoid', capCapture: 'captures {captured} on {square}', capCaptureCheck: 'captures {captured} on {square} with check', capCheck: 'gives check and forces the reply', capPromotion: 'promotes on {square}', capDevelop: 'develops {piece} to {square}', capCenter: 'takes the centre on {square}', capAdvance: 'advances the pawn to {square}', capPiece: '{piece} to {square}, improving the piece', opponentStarts: 'He starts with {san}.', nextLesson: 'Next lesson: {name}', pendingExercise: 'Pending exercise: {n}/5', nextExercise: 'Next exercise', skipExercise: 'Skip exercise', reviewBlock: 'Review this block', reviewNext: 'Next in review', completeGambit: 'Finish gambit', gambitComplete: 'Gambit complete!', gambitCompleteText: 'You did all {total} of {total} exercises. The plan stays: {plan}', nextGambit: 'Next gambit: {name}', reviewVariants: 'Review variants', continueAt: 'Continue: {name}', continuing: 'Continuing: {name} · {stage}', restart: 'Start over', stageLesson: 'lesson', stageRepeat: 'repeat', stageExercise: 'exercise', warnNotLearned: 'You have not learned this line yet. The exercise asks for its move.', learnNow: 'Learn now', exerciseAnyway: 'Exercise anyway', withoutLearning: 'not learned', assisted: 'Watched', repeated: 'Repeated', exercisesOf: '{n} of {total} exercises', whiteGroup: 'With White', blackGroup: 'With Black', studiesMenu: 'Studies menu', solutionShort: 'Solution', intro: 'Introduction', lessonWatched: 'Lesson watched. Now you repeat it.', repeatToUnlock: 'Repeat the {n} moves to unlock the next step.', blockComplete: 'Block complete!', skippedNotice: 'You skipped {n}/5 — it comes back at the end of the block.', pendingNotice: 'Exercise {n}/5 of this block is still missing.', illegalMove: 'That move is not legal here.', illegalCheck: 'That move is not legal here: your king is in check and must get out of check.', hintPiece: 'Move {piece}.', solutionLabel: 'Solution: {san}', nowPlayIt: 'Now you play it, without the arrow.', alternativeBridge: 'The line continues with {san}; that is what the next exercise asks.', tapNextMove: 'Tap Next move to continue.', tapNextExercise: 'Exercise solved — tap the main button to continue.', emptySelect: 'empty square, select one of your pieces', prevUnavailableRepeat: 'Previous is unavailable while repeating — use View lesson', prevUnavailableStart: 'You are already at the first exercise of the block', youAreHere: 'you are here', learnVariant: 'Learn {name}', exercisesVariant: 'Exercises of {name}, {n} of 5', continueTrail: 'Continue', reviewMainLesson: 'Review main lesson', ecoCode: 'opening code: {eco}', ideaAfterShortcut: 'Find the move of this line. The idea appears after the first try.', endOfLine: 'End of the taught line — from here you play by the plan.', escapeCheck: 'He gets out of check with {san}.', wrongContrast: 'Your move does not do what the line does in this position.', blockProgress: 'Block: {done} of 5 solved, {skipped} skipped', backToExercise: 'Back to exercise {n}/5', backToRepeat: 'Back to repeating (step {n})', repeatDoneNext: 'You repeated it right! Now the next lesson.', prevUnavailableLesson: 'You are already at the start of the lesson', guideMore: 'tap to read it all', guideLess: 'tap to collapse', busyReason: 'Wait for his reply', moveEndReason: 'You are already at the end of the line', solutionDoneReason: 'Exercise already solved', menuShort: 'Menu', trainShort: 'Train', repeatShort: 'Repeat', lessonShort: 'Lesson', moveShort: 'Move', reviewBlockShort: 'Review block', restartShort: 'Restart', backExerciseShort: 'Back {n}/5', backRepeatShort: 'Back step {n}', reviewVariantsShort: 'Review variants', solShort: 'Solution' },
    es: { daily: 'Desafío del día', dailySub: 'Un desafío nuevo cada día', reviewed: 'Ejercicio repasado: no cuenta para el progreso.', alternative: '¡Otra jugada fuerte! El motor confirma que también es buena.', checking: 'Verificando con el motor...', offlineJudge: 'Sin conexión para revisar esta jugada. Prueba la jugada de la lección o vuelve con internet.', title: 'Estudios de gambitos', subtitle: '10 gambitos · lección con Súper GM Camargo · 50 ejercicios de cada uno', back: 'Gambitos', previous: 'Anterior', next: 'Siguiente', repeat: 'Repetir ahora', exercises: 'Ejercicios', lesson: 'Ver lección', variants: 'Variantes y subvariantes', findMove: 'Encuentra la jugada', repeatPrompt: 'Tu turno: repite el orden enseñado', watch: 'Mira cómo se juega. Toca Siguiente.', lessonDone: '¡Lo repetiste perfecto! Ahora los ejercicios.', exerciseDone: '¡Ejercicio resuelto!', of: 'de', exercise: 'Ejercicio', withWhite: 'con blancas', withBlack: 'con negras', move: 'Jugada', learn: 'Aprender', mainLesson: 'Lección principal', seen: 'Lección vista', nextMove: 'Siguiente jugada', skipRepeat: 'Saltar a repetir', skipExercises: 'Saltar a los ejercicios', skipLineExercises: 'Saltar a los ejercicios de esta línea', goExercises: 'Ir a los ejercicios', goLineExercises: 'Ir a los ejercicios de esta línea', showMove: 'Mostrar jugada', step: 'Paso', youWhite: 'juegas con blancas', youBlack: 'juegas con negras', review: 'Repaso', ideaAfter: 'Encuentra la jugada de la línea que aprendiste. La idea aparece después del primer intento.', continuation: 'Y ahora {san} continúa la línea.', correct: 'Correcto', hintSquare: 'Mira la casilla {square}.', opponentReply: 'Él responde', capCastle: 'enroque: rey seguro y torre en juego', capMate: 'mate, la trampa se cierra aquí', capMateAgainst: 'mate contra ti: esta era la trampa que había que evitar', capCapture: 'captura {captured} en {square}', capCaptureCheck: 'captura {captured} en {square} con jaque', capCheck: 'da jaque y fuerza la respuesta', capPromotion: 'corona en {square}', capDevelop: 'desarrolla {piece} a {square}', capCenter: 'ocupa el centro en {square}', capAdvance: 'avanza el peón a {square}', capPiece: '{piece} a {square}, mejorando la pieza', opponentStarts: 'Él empieza con {san}.', nextLesson: 'Siguiente lección: {name}', pendingExercise: 'Ejercicio pendiente: {n}/5', nextExercise: 'Siguiente ejercicio', skipExercise: 'Saltar ejercicio', reviewBlock: 'Repasar este bloque', reviewNext: 'Siguiente del repaso', completeGambit: 'Terminar gambito', gambitComplete: '¡Gambito completo!', gambitCompleteText: 'Hiciste los {total} de {total} ejercicios. El plan queda: {plan}', nextGambit: 'Siguiente gambito: {name}', reviewVariants: 'Repasar variantes', continueAt: 'Continuar: {name}', continuing: 'Continuando: {name} · {stage}', restart: 'Empezar de nuevo', stageLesson: 'lección', stageRepeat: 'repetir', stageExercise: 'ejercicio', warnNotLearned: 'Aún no aprendiste esta línea. El ejercicio pide su jugada.', learnNow: 'Aprender ahora', exerciseAnyway: 'Ejercitar igual', withoutLearning: 'sin aprender', assisted: 'Vista', repeated: 'Repetida', exercisesOf: '{n} de {total} ejercicios', whiteGroup: 'Con blancas', blackGroup: 'Con negras', studiesMenu: 'Menú de Estudios', solutionShort: 'Solución', intro: 'Introducción', lessonWatched: 'Lección vista. Ahora repite tú.', repeatToUnlock: 'Repite las {n} jugadas para desbloquear el siguiente paso.', blockComplete: '¡Bloque completo!', skippedNotice: 'Saltaste el {n}/5 — vuelve al final del bloque.', pendingNotice: 'Falta el ejercicio {n}/5 de este bloque.', illegalMove: 'Esa jugada no es legal aquí.', illegalCheck: 'Esa jugada no es legal aquí: tu rey está en jaque y debe salir del jaque.', hintPiece: 'Mueve {piece}.', solutionLabel: 'Solución: {san}', nowPlayIt: 'Ahora juega tú, sin la flecha.', alternativeBridge: 'La línea sigue con {san}; eso pide el siguiente ejercicio.', tapNextMove: 'Toca Siguiente jugada para continuar.', tapNextExercise: 'Ejercicio resuelto — toca el botón principal para continuar.', emptySelect: 'casilla vacía, selecciona una pieza tuya', prevUnavailableRepeat: 'Anterior no disponible al repetir — usa Ver lección', prevUnavailableStart: 'Ya estás en el primer ejercicio del bloque', youAreHere: 'estás aquí', learnVariant: 'Aprender {name}', exercisesVariant: 'Ejercicios de {name}, {n} de 5', continueTrail: 'Continuar', reviewMainLesson: 'Repasar lección principal', ecoCode: 'código de la apertura: {eco}', ideaAfterShortcut: 'Encuentra la jugada de esta línea. La idea aparece después del primer intento.', endOfLine: 'Fin de la línea enseñada — desde aquí juegas por el plan.', escapeCheck: 'Sale del jaque con {san}.', wrongContrast: 'Tu jugada no hace lo que hace la línea en esta posición.', blockProgress: 'Bloque: {done} de 5 resueltos, {skipped} saltado(s)', backToExercise: 'Volver al ejercicio {n}/5', backToRepeat: 'Volver a repetir (paso {n})', repeatDoneNext: '¡Repetiste bien! Ahora la siguiente lección.', prevUnavailableLesson: 'Ya estás al inicio de la lección', guideMore: 'toca para leer todo', guideLess: 'toca para cerrar', busyReason: 'Espera su respuesta', moveEndReason: 'Ya estás al final de la línea', solutionDoneReason: 'Ejercicio ya resuelto', menuShort: 'Menú', trainShort: 'Entrenar', repeatShort: 'Repetir', lessonShort: 'Lección', moveShort: 'Jugada', reviewBlockShort: 'Repasar bloque', restartShort: 'Reiniciar', backExerciseShort: 'Volver {n}/5', backRepeatShort: 'Volver paso {n}', reviewVariantsShort: 'Repasar variantes', solShort: 'Solución' },
    fr: { daily: 'Défi du jour', dailySub: 'Un nouveau défi chaque jour', reviewed: 'Exercice revu : ne compte pas dans la progression.', alternative: 'Un autre bon coup ! Le moteur confirme qu’il est fort aussi.', checking: 'Vérification avec le moteur...', offlineJudge: 'Pas de connexion pour vérifier ce coup. Essaie le coup de la leçon ou reviens en ligne.', title: 'Études de gambits', subtitle: '10 gambits · leçon avec Super GM Camargo · 50 exercices chacun', back: 'Gambits', previous: 'Précédent', next: 'Suivant', repeat: 'Répéter', exercises: 'Exercices', lesson: 'Voir la leçon', variants: 'Variantes et sous-variantes', findMove: 'Trouve le coup', repeatPrompt: 'À toi : répète l’ordre appris', watch: 'Regarde comment ça se joue. Touche Suivant.', lessonDone: 'Parfaitement répété ! Place aux exercices.', exerciseDone: 'Exercice résolu !', of: 'sur', exercise: 'Exercice', withWhite: 'avec les blancs', withBlack: 'avec les noirs', move: 'Coup', learn: 'Apprendre', mainLesson: 'Leçon principale', seen: 'Leçon vue', nextMove: 'Coup suivant', skipRepeat: 'Passer à la répétition', skipExercises: 'Passer aux exercices', skipLineExercises: 'Passer aux exercices de cette ligne', goExercises: 'Aller aux exercices', goLineExercises: 'Aller aux exercices de cette ligne', showMove: 'Montrer le coup', step: 'Étape', youWhite: 'tu joues les blancs', youBlack: 'tu joues les noirs', review: 'Révision', ideaAfter: 'Trouve le coup de la ligne apprise. L’idée apparaît après le premier essai.', continuation: 'Et maintenant {san} continue la ligne.', correct: 'Correct', hintSquare: 'Regarde la case {square}.', opponentReply: 'Il répond', capCastle: 'roque : roi en sécurité et tour en jeu', capMate: 'échec et mat, le piège se referme ici', capMateAgainst: 'échec et mat contre toi : c’était le piège à éviter', capCapture: 'prend {captured} en {square}', capCaptureCheck: 'prend {captured} en {square} avec échec', capCheck: 'donne échec et force la réponse', capPromotion: 'promeut en {square}', capDevelop: 'développe {piece} en {square}', capCenter: 'occupe le centre en {square}', capAdvance: 'avance le pion en {square}', capPiece: '{piece} en {square}, en améliorant la pièce', opponentStarts: 'Il commence par {san}.', nextLesson: 'Leçon suivante : {name}', pendingExercise: 'Exercice en attente : {n}/5', nextExercise: 'Exercice suivant', skipExercise: 'Passer l’exercice', reviewBlock: 'Revoir ce bloc', reviewNext: 'Suivant de la révision', completeGambit: 'Terminer le gambit', gambitComplete: 'Gambit terminé !', gambitCompleteText: 'Tu as fait les {total} exercices sur {total}. Le plan reste : {plan}', nextGambit: 'Gambit suivant : {name}', reviewVariants: 'Revoir les variantes', continueAt: 'Continuer : {name}', continuing: 'On continue : {name} · {stage}', restart: 'Recommencer', stageLesson: 'leçon', stageRepeat: 'répéter', stageExercise: 'exercice', warnNotLearned: 'Tu n’as pas encore appris cette ligne. L’exercice demande son coup.', learnNow: 'Apprendre maintenant', exerciseAnyway: 'Exercer quand même', withoutLearning: 'non appris', assisted: 'Vue', repeated: 'Répétée', exercisesOf: '{n} exercices sur {total}', whiteGroup: 'Avec les Blancs', blackGroup: 'Avec les Noirs', studiesMenu: 'Menu Études', solutionShort: 'Solution', intro: 'Introduction', lessonWatched: 'Leçon vue. À toi de répéter.', repeatToUnlock: 'Répète les {n} coups pour débloquer la suite.', blockComplete: 'Bloc terminé !', skippedNotice: 'Tu as passé le {n}/5 — il revient à la fin du bloc.', pendingNotice: 'Il manque l’exercice {n}/5 de ce bloc.', illegalMove: 'Ce coup n’est pas légal ici.', illegalCheck: 'Ce coup n’est pas légal ici : ton roi est en échec et doit en sortir.', hintPiece: 'Joue {piece}.', solutionLabel: 'Solution : {san}', nowPlayIt: 'À toi de le jouer, sans la flèche.', alternativeBridge: 'La ligne continue par {san} ; c’est ce que demande l’exercice suivant.', tapNextMove: 'Touche Coup suivant pour continuer.', tapNextExercise: 'Exercice résolu — touche le bouton principal pour continuer.', emptySelect: 'case vide, sélectionne une de tes pièces', prevUnavailableRepeat: 'Précédent indisponible en répétition — utilise Voir la leçon', prevUnavailableStart: 'Tu es déjà au premier exercice du bloc', youAreHere: 'tu es ici', learnVariant: 'Apprendre {name}', exercisesVariant: 'Exercices de {name}, {n} sur 5', continueTrail: 'Continuer', reviewMainLesson: 'Revoir la leçon principale', ecoCode: 'code de l’ouverture : {eco}', ideaAfterShortcut: 'Trouve le coup de cette ligne. L’idée apparaît après le premier essai.', endOfLine: 'Fin de la ligne enseignée — à partir d’ici, joue selon le plan.', escapeCheck: 'Il sort de l’échec par {san}.', wrongContrast: 'Ton coup ne fait pas ce que fait la ligne dans cette position.', blockProgress: 'Bloc : {done} résolus sur 5, {skipped} passé(s)', backToExercise: 'Retour à l’exercice {n}/5', backToRepeat: 'Retour à la répétition (étape {n})', repeatDoneNext: 'Tu as bien répété ! Place à la leçon suivante.', prevUnavailableLesson: 'Tu es déjà au début de la leçon', guideMore: 'touche pour tout lire', guideLess: 'touche pour replier', busyReason: 'Attends sa réponse', moveEndReason: 'Tu es déjà au bout de la ligne', solutionDoneReason: 'Exercice déjà résolu', menuShort: 'Menu', trainShort: 'Exercices', repeatShort: 'Répéter', lessonShort: 'Leçon', moveShort: 'Coup', reviewBlockShort: 'Revoir bloc', restartShort: 'Refaire', backExerciseShort: 'Retour {n}/5', backRepeatShort: 'Retour étape {n}', reviewVariantsShort: 'Revoir variantes', solShort: 'Solution' },
    ru: { daily: 'Задача дня', dailySub: 'Новый вызов каждый день', reviewed: 'Упражнение повторено: в прогресс не засчитывается.', alternative: 'Другой сильный ход! Движок подтверждает, что он тоже хорош.', checking: 'Проверяю движком...', offlineJudge: 'Нет соединения, чтобы проверить этот ход. Попробуйте ход из урока или вернитесь с интернетом.', title: 'Изучение гамбитов', subtitle: '10 гамбитов · урок с Супер GM Camargo · по 50 упражнений', back: 'Гамбиты', previous: 'Назад', next: 'Далее', repeat: 'Повторить', exercises: 'Упражнения', lesson: 'Урок', variants: 'Варианты и подварианты', findMove: 'Найдите ход', repeatPrompt: 'Ваш ход: повторите изученный порядок', watch: 'Смотрите, как это играется. Нажмите Далее.', lessonDone: 'Отлично повторили! Теперь упражнения.', exerciseDone: 'Упражнение решено!', of: 'из', exercise: 'Упражнение', withWhite: 'белыми', withBlack: 'чёрными', move: 'Ход', learn: 'Учить', mainLesson: 'Главный урок', seen: 'Урок просмотрен', nextMove: 'Следующий ход', skipRepeat: 'Сразу повторять', skipExercises: 'Сразу к упражнениям', skipLineExercises: 'Сразу к упражнениям этой линии', goExercises: 'К упражнениям', goLineExercises: 'К упражнениям этой линии', showMove: 'Показать ход', step: 'Шаг', youWhite: 'вы играете белыми', youBlack: 'вы играете чёрными', review: 'Повторение', ideaAfter: 'Найдите ход из изученной линии. Идея появится после первой попытки.', continuation: 'А теперь {san} продолжает линию.', correct: 'Верно', hintSquare: 'Посмотрите на поле {square}.', opponentReply: 'Он отвечает', capCastle: 'рокировка: король в безопасности, ладья в игре', capMate: 'мат, ловушка закрывается здесь', capMateAgainst: 'мат против вас: именно этой ловушки надо было избежать', capCapture: 'берёт {captured} на {square}', capCaptureCheck: 'берёт {captured} на {square} с шахом', capCheck: 'даёт шах и заставляет отвечать', capPromotion: 'превращается на {square}', capDevelop: 'развивает {piece} на {square}', capCenter: 'занимает центр на {square}', capAdvance: 'двигает пешку на {square}', capPiece: '{piece} на {square}, улучшая фигуру', opponentStarts: 'Он начинает с {san}.', nextLesson: 'Следующий урок: {name}', pendingExercise: 'Оставшееся упражнение: {n}/5', nextExercise: 'Следующее упражнение', skipExercise: 'Пропустить упражнение', reviewBlock: 'Повторить этот блок', reviewNext: 'Следующее в повторе', completeGambit: 'Завершить гамбит', gambitComplete: 'Гамбит завершён!', gambitCompleteText: 'Вы выполнили все {total} из {total} упражнений. План остаётся: {plan}', nextGambit: 'Следующий гамбит: {name}', reviewVariants: 'Повторить варианты', continueAt: 'Продолжить: {name}', continuing: 'Продолжаем: {name} · {stage}', restart: 'Начать сначала', stageLesson: 'урок', stageRepeat: 'повторение', stageExercise: 'упражнение', warnNotLearned: 'Вы ещё не выучили эту линию. Упражнение спрашивает её ход.', learnNow: 'Учить сейчас', exerciseAnyway: 'Всё равно упражняться', withoutLearning: 'не выучено', assisted: 'Просмотрено', repeated: 'Повторено', exercisesOf: '{n} из {total} упражнений', whiteGroup: 'За белых', blackGroup: 'За чёрных', studiesMenu: 'Меню учёбы', solutionShort: 'Решение', intro: 'Введение', lessonWatched: 'Урок просмотрен. Теперь повторите вы.', repeatToUnlock: 'Повторите {n} ходов, чтобы открыть следующий шаг.', blockComplete: 'Блок завершён!', skippedNotice: 'Вы пропустили {n}/5 — оно вернётся в конце блока.', pendingNotice: 'Не хватает упражнения {n}/5 этого блока.', illegalMove: 'Этот ход здесь невозможен.', illegalCheck: 'Этот ход невозможен: ваш король под шахом и должен выйти из-под шаха.', hintPiece: 'Ходите: {piece}.', solutionLabel: 'Решение: {san}', nowPlayIt: 'Теперь сыграйте вы, без стрелки.', alternativeBridge: 'Линия продолжается ходом {san}; именно его спрашивает следующее упражнение.', tapNextMove: 'Нажмите «Следующий ход», чтобы продолжить.', tapNextExercise: 'Упражнение решено — нажмите главную кнопку, чтобы продолжить.', emptySelect: 'пустое поле, выберите свою фигуру', prevUnavailableRepeat: '«Назад» недоступно при повторении — используйте «Смотреть урок»', prevUnavailableStart: 'Вы уже на первом упражнении блока', youAreHere: 'вы здесь', learnVariant: 'Учить: {name}', exercisesVariant: 'Упражнения: {name}, {n} из 5', continueTrail: 'Продолжить', reviewMainLesson: 'Повторить главный урок', ecoCode: 'код дебюта: {eco}', ideaAfterShortcut: 'Найдите ход этой линии. Идея появится после первой попытки.', endOfLine: 'Конец изученной линии — дальше играйте по плану.', escapeCheck: 'Он уходит из-под шаха ходом {san}.', wrongContrast: 'Ваш ход не делает того, что делает линия в этой позиции.', blockProgress: 'Блок: решено {done} из 5, пропущено {skipped}', backToExercise: 'Вернуться к упражнению {n}/5', backToRepeat: 'Вернуться к повторению (шаг {n})', repeatDoneNext: 'Вы повторили правильно! Теперь следующий урок.', prevUnavailableLesson: 'Вы уже в начале урока', guideMore: 'нажмите, чтобы прочитать всё', guideLess: 'нажмите, чтобы свернуть', busyReason: 'Подождите его ответа', moveEndReason: 'Вы уже в конце линии', solutionDoneReason: 'Упражнение уже решено', menuShort: 'Меню', trainShort: 'Практика', repeatShort: 'Повтор', lessonShort: 'Урок', moveShort: 'Ход', reviewBlockShort: 'Повтор блока', restartShort: 'Сначала', backExerciseShort: 'Назад {n}/5', backRepeatShort: 'Назад шаг {n}', reviewVariantsShort: 'Варианты', solShort: 'Решение' },
    de: { daily: 'Puzzle des Tages', dailySub: 'Jeden Tag eine neue Herausforderung', reviewed: 'Übung wiederholt: zählt nicht zum Fortschritt.', alternative: 'Ein anderer starker Zug! Die Engine bestätigt, dass er ebenfalls gut ist.', checking: 'Prüfe mit der Engine...', offlineJudge: 'Keine Verbindung, um diesen Zug zu prüfen. Versuche den Lektionszug oder komm mit Internet zurück.', title: 'Gambit-Studien', subtitle: '10 Gambits · Lektion mit Super GM Camargo · je 50 Übungen', back: 'Gambits', previous: 'Zurück', next: 'Weiter', repeat: 'Jetzt wiederholen', exercises: 'Übungen', lesson: 'Lektion ansehen', variants: 'Varianten und Untervarianten', findMove: 'Finde den Zug', repeatPrompt: 'Du bist dran: wiederhole die gelernte Reihenfolge', watch: 'Schau zu, wie es gespielt wird. Tippe auf Weiter.', lessonDone: 'Perfekt wiederholt! Jetzt die Übungen.', exerciseDone: 'Übung gelöst!', of: 'von', exercise: 'Übung', withWhite: 'mit Weiß', withBlack: 'mit Schwarz', move: 'Zug', learn: 'Lernen', mainLesson: 'Hauptlektion', seen: 'Lektion gesehen', nextMove: 'Nächster Zug', skipRepeat: 'Gleich wiederholen', skipExercises: 'Gleich zu den Übungen', skipLineExercises: 'Gleich zu den Übungen dieser Linie', goExercises: 'Zu den Übungen', goLineExercises: 'Zu den Übungen dieser Linie', showMove: 'Zug zeigen', step: 'Schritt', youWhite: 'du spielst Weiß', youBlack: 'du spielst Schwarz', review: 'Wiederholung', ideaAfter: 'Finde den Zug aus der gelernten Linie. Die Idee erscheint nach dem ersten Versuch.', continuation: 'Und jetzt setzt {san} die Linie fort.', correct: 'Richtig', hintSquare: 'Schau auf das Feld {square}.', opponentReply: 'Er antwortet', capCastle: 'Rochade: König sicher, Turm im Spiel', capMate: 'Matt, die Falle schließt sich hier', capMateAgainst: 'Matt gegen dich: genau diese Falle galt es zu vermeiden', capCapture: 'schlägt {captured} auf {square}', capCaptureCheck: 'schlägt {captured} auf {square} mit Schach', capCheck: 'gibt Schach und erzwingt die Antwort', capPromotion: 'wandelt um auf {square}', capDevelop: 'entwickelt {piece} nach {square}', capCenter: 'besetzt das Zentrum auf {square}', capAdvance: 'zieht den Bauern nach {square}', capPiece: '{piece} nach {square} und verbessert die Figur', opponentStarts: 'Er beginnt mit {san}.', nextLesson: 'Nächste Lektion: {name}', pendingExercise: 'Offene Aufgabe: {n}/5', nextExercise: 'Nächste Aufgabe', skipExercise: 'Aufgabe überspringen', reviewBlock: 'Diesen Block wiederholen', reviewNext: 'Nächste der Wiederholung', completeGambit: 'Gambit abschließen', gambitComplete: 'Gambit abgeschlossen!', gambitCompleteText: 'Du hast alle {total} von {total} Aufgaben gemacht. Der Plan bleibt: {plan}', nextGambit: 'Nächstes Gambit: {name}', reviewVariants: 'Varianten wiederholen', continueAt: 'Weiter: {name}', continuing: 'Weiter geht es: {name} · {stage}', restart: 'Von vorne beginnen', stageLesson: 'Lektion', stageRepeat: 'Wiederholen', stageExercise: 'Aufgabe', warnNotLearned: 'Du hast diese Linie noch nicht gelernt. Die Aufgabe fragt ihren Zug.', learnNow: 'Jetzt lernen', exerciseAnyway: 'Trotzdem üben', withoutLearning: 'nicht gelernt', assisted: 'Angesehen', repeated: 'Wiederholt', exercisesOf: '{n} von {total} Aufgaben', whiteGroup: 'Mit Weiß', blackGroup: 'Mit Schwarz', studiesMenu: 'Studienmenü', solutionShort: 'Lösung', intro: 'Einführung', lessonWatched: 'Lektion angesehen. Jetzt wiederholst du.', repeatToUnlock: 'Wiederhole die {n} Züge, um den nächsten Schritt freizuschalten.', blockComplete: 'Block abgeschlossen!', skippedNotice: 'Du hast {n}/5 übersprungen — sie kommt am Blockende zurück.', pendingNotice: 'Aufgabe {n}/5 dieses Blocks fehlt noch.', illegalMove: 'Dieser Zug ist hier nicht legal.', illegalCheck: 'Dieser Zug ist nicht legal: Dein König steht im Schach und muss heraus.', hintPiece: 'Ziehe {piece}.', solutionLabel: 'Lösung: {san}', nowPlayIt: 'Jetzt spielst du ihn, ohne Pfeil.', alternativeBridge: 'Die Linie geht mit {san} weiter; das fragt die nächste Aufgabe.', tapNextMove: 'Tippe auf Nächster Zug, um weiterzumachen.', tapNextExercise: 'Aufgabe gelöst — tippe auf die Haupttaste, um weiterzumachen.', emptySelect: 'leeres Feld, wähle eine deiner Figuren', prevUnavailableRepeat: 'Zurück ist beim Wiederholen nicht verfügbar — nutze Lektion ansehen', prevUnavailableStart: 'Du bist schon bei der ersten Aufgabe des Blocks', youAreHere: 'du bist hier', learnVariant: '{name} lernen', exercisesVariant: 'Aufgaben zu {name}, {n} von 5', continueTrail: 'Weiter', reviewMainLesson: 'Hauptlektion wiederholen', ecoCode: 'Eröffnungscode: {eco}', ideaAfterShortcut: 'Finde den Zug dieser Linie. Die Idee erscheint nach dem ersten Versuch.', endOfLine: 'Ende der gelehrten Linie — ab hier spielst du nach Plan.', escapeCheck: 'Er geht mit {san} aus dem Schach.', wrongContrast: 'Dein Zug tut nicht, was die Linie in dieser Stellung tut.', blockProgress: 'Block: {done} von 5 gelöst, {skipped} übersprungen', backToExercise: 'Zurück zu Aufgabe {n}/5', backToRepeat: 'Zurück zum Wiederholen (Schritt {n})', repeatDoneNext: 'Du hast richtig wiederholt! Jetzt die nächste Lektion.', prevUnavailableLesson: 'Du bist schon am Anfang der Lektion', guideMore: 'tippen, um alles zu lesen', guideLess: 'tippen zum Einklappen', busyReason: 'Warte auf seine Antwort', moveEndReason: 'Du bist schon am Ende der Linie', solutionDoneReason: 'Aufgabe schon gelöst', menuShort: 'Menü', trainShort: 'Üben', repeatShort: 'Nochmals', lessonShort: 'Lektion', moveShort: 'Zug', reviewBlockShort: 'Block üben', restartShort: 'Neustart', backExerciseShort: 'Zurück {n}/5', backRepeatShort: 'Zurück Schritt {n}', reviewVariantsShort: 'Varianten', solShort: 'Lösung' },
    hi: { daily: 'आज का पज़ल', dailySub: 'हर दिन एक नई चुनौती', reviewed: 'अभ्यास दोहराया गया: प्रगति में नहीं गिना जाएगा।', alternative: 'एक और मज़बूत चाल! इंजन पुष्टि करता है कि यह भी अच्छी है।', checking: 'इंजन से जाँच हो रही है...', offlineJudge: 'इस चाल को जाँचने के लिए कनेक्शन नहीं है। पाठ वाली चाल आज़माओ या इंटरनेट के साथ वापस आओ।', title: 'गैम्बिट अध्ययन', subtitle: '10 गैम्बिट · सुपर GM Camargo के साथ पाठ · हर एक के 50 अभ्यास', back: 'गैम्बिट', previous: 'पिछला', next: 'अगला', repeat: 'अभी दोहराओ', exercises: 'अभ्यास', lesson: 'पाठ देखें', variants: 'वेरिएंट और उप-वेरिएंट', findMove: 'चाल खोजो', repeatPrompt: 'तुम्हारी बारी: सीखा क्रम दोहराओ', watch: 'देखो कैसे खेला जाता है। अगला दबाओ।', lessonDone: 'बिल्कुल सही दोहराया! अब अभ्यास।', exerciseDone: 'अभ्यास हल हो गया!', of: 'में से', exercise: 'अभ्यास', withWhite: 'सफ़ेद से', withBlack: 'काले से', move: 'चाल', learn: 'सीखो', mainLesson: 'मुख्य पाठ', seen: 'पाठ देखा गया', nextMove: 'अगली चाल', skipRepeat: 'सीधे दोहराओ', skipExercises: 'सीधे अभ्यासों पर जाओ', skipLineExercises: 'सीधे इस लाइन के अभ्यासों पर जाओ', goExercises: 'अभ्यासों पर जाओ', goLineExercises: 'इस लाइन के अभ्यासों पर जाओ', showMove: 'चाल दिखाओ', step: 'चरण', youWhite: 'तुम सफ़ेद से खेलते हो', youBlack: 'तुम काले से खेलते हो', review: 'दोहराव', ideaAfter: 'सीखी हुई लाइन की चाल खोजो। विचार पहली कोशिश के बाद दिखेगा।', continuation: 'और अब {san} लाइन जारी रखता है।', correct: 'सही', hintSquare: '{square} घर को देखो।', opponentReply: 'वह जवाब देता है', capCastle: 'कैसलिंग: राजा सुरक्षित, हाथी खेल में', capMate: 'शह-मात, जाल यहीं बंद होता है', capMateAgainst: 'तुम्हारे विरुद्ध शह-मात: यही जाल टालना था', capCapture: '{square} पर {captured} पकड़ता है', capCaptureCheck: 'शह के साथ {square} पर {captured} पकड़ता है', capCheck: 'शह देता है और जवाब मजबूर करता है', capPromotion: '{square} पर प्रमोट होता है', capDevelop: '{piece} को {square} पर विकसित करता है', capCenter: '{square} पर केंद्र लेता है', capAdvance: 'प्यादा {square} तक बढ़ाता है', capPiece: '{piece} {square} पर, मोहरा बेहतर होता है', opponentStarts: 'वह {san} से शुरू करता है।', nextLesson: 'अगला पाठ: {name}', pendingExercise: 'बचा अभ्यास: {n}/5', nextExercise: 'अगला अभ्यास', skipExercise: 'अभ्यास छोड़ें', reviewBlock: 'यह ब्लॉक दोहराएँ', reviewNext: 'दोहराव का अगला', completeGambit: 'गैम्बिट पूरा करें', gambitComplete: 'गैम्बिट पूरा!', gambitCompleteText: 'आपने {total} में से सभी {total} अभ्यास किए। योजना बनी रहती है: {plan}', nextGambit: 'अगला गैम्बिट: {name}', reviewVariants: 'वेरिएंट दोहराएँ', continueAt: 'जारी रखें: {name}', continuing: 'जारी है: {name} · {stage}', restart: 'शुरू से शुरू करें', stageLesson: 'पाठ', stageRepeat: 'दोहराना', stageExercise: 'अभ्यास', warnNotLearned: 'आपने यह लाइन अभी नहीं सीखी है। अभ्यास इसकी चाल पूछता है।', learnNow: 'अभी सीखें', exerciseAnyway: 'फिर भी अभ्यास करें', withoutLearning: 'नहीं सीखा', assisted: 'देखा गया', repeated: 'दोहराया गया', exercisesOf: '{total} में से {n} अभ्यास', whiteGroup: 'सफ़ेद से', blackGroup: 'काले से', studiesMenu: 'अध्ययन मेनू', solutionShort: 'समाधान', intro: 'परिचय', lessonWatched: 'पाठ देखा गया। अब आप दोहराएँ।', repeatToUnlock: 'अगला कदम खोलने के लिए {n} चालें दोहराएँ।', blockComplete: 'ब्लॉक पूरा!', skippedNotice: 'आपने {n}/5 छोड़ा — वह ब्लॉक के अंत में लौटेगा।', pendingNotice: 'इस ब्लॉक का अभ्यास {n}/5 बचा है।', illegalMove: 'यह चाल यहाँ वैध नहीं है।', illegalCheck: 'यह चाल वैध नहीं है: आपका राजा शह में है और उसे शह से निकलना होगा।', hintPiece: '{piece} चलाएँ।', solutionLabel: 'समाधान: {san}', nowPlayIt: 'अब आप खेलें, बिना तीर के।', alternativeBridge: 'लाइन {san} से आगे बढ़ती है; अगला अभ्यास वही पूछता है।', tapNextMove: 'जारी रखने के लिए अगली चाल दबाएँ।', tapNextExercise: 'अभ्यास हल — जारी रखने के लिए मुख्य बटन दबाएँ।', emptySelect: 'खाली खाना, अपना मोहरा चुनें', prevUnavailableRepeat: 'दोहराते समय पिछला उपलब्ध नहीं — पाठ देखें का उपयोग करें', prevUnavailableStart: 'आप पहले से ब्लॉक के पहले अभ्यास पर हैं', youAreHere: 'आप यहाँ हैं', learnVariant: '{name} सीखें', exercisesVariant: '{name} के अभ्यास, 5 में से {n}', continueTrail: 'जारी रखें', reviewMainLesson: 'मुख्य पाठ दोहराएँ', ecoCode: 'ओपनिंग कोड: {eco}', ideaAfterShortcut: 'इस लाइन की चाल खोजें। विचार पहले प्रयास के बाद दिखेगा।', endOfLine: 'सिखाई लाइन का अंत — यहाँ से योजना से खेलें।', escapeCheck: 'वह {san} से शह से निकलता है।', wrongContrast: 'आपकी चाल वह नहीं करती जो लाइन इस स्थिति में करती है।', blockProgress: 'ब्लॉक: 5 में से {done} हल, {skipped} छोड़े', backToExercise: 'अभ्यास {n}/5 पर लौटें', backToRepeat: 'दोहराने पर लौटें (कदम {n})', repeatDoneNext: 'आपने सही दोहराया! अब अगला पाठ।', prevUnavailableLesson: 'आप पहले से पाठ की शुरुआत में हैं', guideMore: 'सब पढ़ने के लिए छुएँ', guideLess: 'बंद करने के लिए छुएँ', busyReason: 'उसके जवाब का इंतज़ार करें', moveEndReason: 'आप पहले से लाइन के अंत में हैं', solutionDoneReason: 'अभ्यास पहले से हल है', menuShort: 'मेनू', trainShort: 'अभ्यास', repeatShort: 'दोहराएँ', lessonShort: 'पाठ', moveShort: 'चाल', reviewBlockShort: 'ब्लॉक दोहराएँ', restartShort: 'फिर शुरू', backExerciseShort: 'लौटें {n}/5', backRepeatShort: 'लौटें कदम {n}', reviewVariantsShort: 'वेरिएंट', solShort: 'समाधान' },
    zh: { daily: '每日一题', dailySub: '每天一个新挑战', reviewed: '复习练习：不计入进度。', alternative: '另一个强招！引擎确认它也不错。', checking: '正在用引擎检查...', offlineJudge: '没有网络，无法检查这一步。请试课程中的走法，或联网后再来。', title: '弃兵学习', subtitle: '10 个弃兵 · 超级 GM Camargo 的课程 · 每个 50 个练习', back: '弃兵', previous: '上一个', next: '下一个', repeat: '立即重复', exercises: '练习', lesson: '查看课程', variants: '变化与子变化', findMove: '找出这一步', repeatPrompt: '轮到你：重复学到的次序', watch: '看它怎么下。点下一个。', lessonDone: '重复得完全正确！现在做练习。', exerciseDone: '练习完成！', of: '共', exercise: '练习', withWhite: '执白', withBlack: '执黑', move: '着法', learn: '学习', mainLesson: '主课程', seen: '已看课程', nextMove: '下一步', skipRepeat: '跳过到重复', skipExercises: '跳过到练习', skipLineExercises: '跳过到本变化的练习', goExercises: '去做练习', goLineExercises: '去做本变化的练习', showMove: '显示走法', step: '步骤', youWhite: '你执白', youBlack: '你执黑', review: '复习', ideaAfter: '找出你学过的变化中的走法。第一次尝试后会显示思路。', continuation: '现在 {san} 继续这个变化。', correct: '正确', hintSquare: '看 {square} 格。', opponentReply: '对方回应', capCastle: '王车易位：王安全，车参战', capMate: '将杀，陷阱在这里收口', capMateAgainst: '你被将杀：这正是要避开的陷阱', capCapture: '在 {square} 吃掉{captured}', capCaptureCheck: '在 {square} 吃掉{captured}并将军', capCheck: '将军，迫使对方回应', capPromotion: '在 {square} 升变', capDevelop: '把{piece}发展到 {square}', capCenter: '在 {square} 占据中心', capAdvance: '把兵推进到 {square}', capPiece: '{piece}到 {square}，改善棋子', opponentStarts: '对方以 {san} 开局。', nextLesson: '下一课：{name}', pendingExercise: '待做练习：{n}/5', nextExercise: '下一题', skipExercise: '跳过练习', reviewBlock: '复习这一组', reviewNext: '复习下一题', completeGambit: '完成弃兵', gambitComplete: '弃兵完成！', gambitCompleteText: '你做完了全部 {total}/{total} 个练习。计划是：{plan}', nextGambit: '下一个弃兵：{name}', reviewVariants: '复习变例', continueAt: '继续：{name}', continuing: '继续：{name} · {stage}', restart: '重新开始', stageLesson: '课程', stageRepeat: '复述', stageExercise: '练习', warnNotLearned: '你还没有学这一线。练习问的是这一线的着法。', learnNow: '现在学习', exerciseAnyway: '仍然练习', withoutLearning: '未学习', assisted: '已观看', repeated: '已复述', exercisesOf: '{n}/{total} 个练习', whiteGroup: '执白', blackGroup: '执黑', studiesMenu: '学习菜单', solutionShort: '答案', intro: '介绍', lessonWatched: '课程已观看。现在由你复述。', repeatToUnlock: '复述这 {n} 步以解锁下一步。', blockComplete: '这一组完成！', skippedNotice: '你跳过了 {n}/5 — 它会在组末回来。', pendingNotice: '还缺这一组的练习 {n}/5。', illegalMove: '这步在这里不合法。', illegalCheck: '这步不合法：你的王被将军，必须脱将。', hintPiece: '移动{piece}。', solutionLabel: '答案：{san}', nowPlayIt: '现在由你走，不看箭头。', alternativeBridge: '这一线以 {san} 继续；下一题问的就是它。', tapNextMove: '点“下一步”继续。', tapNextExercise: '练习已解 — 点主按钮继续。', emptySelect: '空格，请选择你的棋子', prevUnavailableRepeat: '复述时不能后退 — 请用“看课程”', prevUnavailableStart: '你已在本组第一题', youAreHere: '你在这里', learnVariant: '学习 {name}', exercisesVariant: '{name} 的练习，{n}/5', continueTrail: '继续', reviewMainLesson: '复习主课', ecoCode: '开局代码：{eco}', ideaAfterShortcut: '找出这一线的着法。想法会在第一次尝试后出现。', endOfLine: '已教线路结束 — 从这里按计划下。', escapeCheck: '他以 {san} 脱将。', wrongContrast: '你的着法没有做到这一线在此局面要做的事。', blockProgress: '本组：已解 {done}/5，跳过 {skipped}', backToExercise: '回到练习 {n}/5', backToRepeat: '回到复述（第 {n} 步）', repeatDoneNext: '你复述对了！现在下一课。', prevUnavailableLesson: '你已经在课程开头', guideMore: '点按阅读全部', guideLess: '点按收起', busyReason: '等他的回应', moveEndReason: '你已在本线末尾', solutionDoneReason: '本题已解出', menuShort: '菜单', trainShort: '练习', repeatShort: '重复', lessonShort: '课程', moveShort: '走法', reviewBlockShort: '复习本组', restartShort: '重新开始', backExerciseShort: '回到 {n}/5', backRepeatShort: '回到第{n}步', reviewVariantsShort: '复习变例', solShort: '答案' },
    uk: { daily: 'Задача дня', dailySub: 'Щодня новий виклик', reviewed: 'Повторна вправа: у прогрес не зараховується.', alternative: 'Інший сильний хід! Движок підтверджує, що він теж добрий.', checking: 'Перевіряю движком...', offlineJudge: 'Немає з’єднання, щоб перевірити цей хід. Спробуйте хід з уроку або поверніться з інтернетом.', title: 'Вивчення гамбітів', subtitle: '10 гамбітів · урок із Супер GM Camargo · по 50 вправ', back: 'Гамбіти', previous: 'Назад', next: 'Далі', repeat: 'Повторити зараз', exercises: 'Вправи', lesson: 'Переглянути урок', variants: 'Варіанти та підваріанти', findMove: 'Знайдіть хід', repeatPrompt: 'Ваш хід: повторіть вивчений порядок', watch: 'Дивіться, як це грається. Натисніть «Далі».', lessonDone: 'Повторили ідеально! Тепер вправи.', exerciseDone: 'Вправу розв’язано!', of: 'з', exercise: 'Вправа', withWhite: 'білими', withBlack: 'чорними', move: 'Хід', learn: 'Вчити', mainLesson: 'Головний урок', seen: 'Урок переглянуто', nextMove: 'Наступний хід', skipRepeat: 'Одразу повторювати', skipExercises: 'Одразу до вправ', skipLineExercises: 'Одразу до вправ цієї лінії', goExercises: 'До вправ', goLineExercises: 'До вправ цієї лінії', showMove: 'Показати хід', step: 'Крок', youWhite: 'ви граєте білими', youBlack: 'ви граєте чорними', review: 'Повторення', ideaAfter: 'Знайдіть хід із вивченої лінії. Ідея з’явиться після першої спроби.', continuation: 'А тепер {san} продовжує лінію.', correct: 'Правильно', hintSquare: 'Подивіться на клітинку {square}.', opponentReply: 'Він відповідає', capCastle: 'рокірування: король у безпеці, тура в грі', capMate: 'мат, пастка закривається тут', capMateAgainst: 'мат проти вас: саме цієї пастки треба було уникнути', capCapture: 'бере {captured} на {square}', capCaptureCheck: 'бере {captured} на {square} з шахом', capCheck: 'дає шах і змушує відповідати', capPromotion: 'перетворюється на {square}', capDevelop: 'розвиває {piece} на {square}', capCenter: 'займає центр на {square}', capAdvance: 'рухає пішак на {square}', capPiece: '{piece} на {square}, покращуючи фігуру', opponentStarts: 'Він починає з {san}.', nextLesson: 'Наступний урок: {name}', pendingExercise: 'Залишилася вправа: {n}/5', nextExercise: 'Наступна вправа', skipExercise: 'Пропустити вправу', reviewBlock: 'Повторити цей блок', reviewNext: 'Наступна в повторі', completeGambit: 'Завершити гамбіт', gambitComplete: 'Гамбіт завершено!', gambitCompleteText: 'Ви виконали всі {total} з {total} вправ. План лишається: {plan}', nextGambit: 'Наступний гамбіт: {name}', reviewVariants: 'Повторити варіанти', continueAt: 'Продовжити: {name}', continuing: 'Продовжуємо: {name} · {stage}', restart: 'Почати спочатку', stageLesson: 'урок', stageRepeat: 'повторення', stageExercise: 'вправа', warnNotLearned: 'Ви ще не вивчили цю лінію. Вправа запитує її хід.', learnNow: 'Вчити зараз', exerciseAnyway: 'Все одно вправлятися', withoutLearning: 'не вивчено', assisted: 'Переглянуто', repeated: 'Повторено', exercisesOf: '{n} з {total} вправ', whiteGroup: 'За білих', blackGroup: 'За чорних', studiesMenu: 'Меню навчання', solutionShort: 'Розв’язання', intro: 'Вступ', lessonWatched: 'Урок переглянуто. Тепер повторіть ви.', repeatToUnlock: 'Повторіть {n} ходів, щоб відкрити наступний крок.', blockComplete: 'Блок завершено!', skippedNotice: 'Ви пропустили {n}/5 — вона повернеться наприкінці блока.', pendingNotice: 'Бракує вправи {n}/5 цього блока.', illegalMove: 'Цей хід тут неможливий.', illegalCheck: 'Цей хід неможливий: ваш король під шахом і має вийти з-під шаху.', hintPiece: 'Ходіть: {piece}.', solutionLabel: 'Розв’язання: {san}', nowPlayIt: 'Тепер зіграйте ви, без стрілки.', alternativeBridge: 'Лінія триває ходом {san}; саме його запитує наступна вправа.', tapNextMove: 'Натисніть «Наступний хід», щоб продовжити.', tapNextExercise: 'Вправу розв’язано — натисніть головну кнопку, щоб продовжити.', emptySelect: 'порожнє поле, виберіть свою фігуру', prevUnavailableRepeat: '«Назад» недоступне під час повторення — скористайтеся «Дивитися урок»', prevUnavailableStart: 'Ви вже на першій вправі блока', youAreHere: 'ви тут', learnVariant: 'Вчити: {name}', exercisesVariant: 'Вправи: {name}, {n} з 5', continueTrail: 'Продовжити', reviewMainLesson: 'Повторити головний урок', ecoCode: 'код дебюту: {eco}', ideaAfterShortcut: 'Знайдіть хід цієї лінії. Ідея з’явиться після першої спроби.', endOfLine: 'Кінець вивченої лінії — далі грайте за планом.', escapeCheck: 'Він виходить з-під шаху ходом {san}.', wrongContrast: 'Ваш хід не робить того, що робить лінія в цій позиції.', blockProgress: 'Блок: розв’язано {done} з 5, пропущено {skipped}', backToExercise: 'Повернутися до вправи {n}/5', backToRepeat: 'Повернутися до повторення (крок {n})', repeatDoneNext: 'Ви повторили правильно! Тепер наступний урок.', prevUnavailableLesson: 'Ви вже на початку уроку', guideMore: 'натисніть, щоб прочитати все', guideLess: 'натисніть, щоб згорнути', busyReason: 'Зачекайте його відповіді', moveEndReason: 'Ви вже в кінці лінії', solutionDoneReason: 'Вправу вже розв’язано', menuShort: 'Меню', trainShort: 'Вправи', repeatShort: 'Повтор', lessonShort: 'Урок', moveShort: 'Хід', reviewBlockShort: 'Повтор блоку', restartShort: 'Спочатку', backExerciseShort: 'Назад {n}/5', backRepeatShort: 'Назад крок {n}', reviewVariantsShort: 'Варіанти', solShort: 'Рішення' },
    tr: { daily: 'Günün sorusu', dailySub: 'Her gün yeni bir meydan okuma', reviewed: 'Gözden geçirme alıştırması: ilerlemeye sayılmaz.', alternative: 'Güçlü başka bir hamle! Motor da iyi olduğunu onaylıyor.', checking: 'Motorla kontrol ediliyor...', offlineJudge: 'Bu hamleyi kontrol etmek için bağlantı yok. Ders hamlesini dene veya internetle geri dön.', title: 'Gambit çalışmaları', subtitle: '10 gambit · Süper GM Camargo ile ders · her birinde 50 alıştırma', back: 'Gambitler', previous: 'Önceki', next: 'Sonraki', repeat: 'Şimdi tekrarla', exercises: 'Alıştırmalar', lesson: 'Dersi gör', variants: 'Varyantlar ve alt varyantlar', findMove: 'Hamleyi bul', repeatPrompt: 'Sıra sende: öğrendiğin sırayı tekrarla', watch: 'Nasıl oynandığına bak. Sonrakine dokun.', lessonDone: 'Tam doğru tekrarladın! Şimdi alıştırmalar.', exerciseDone: 'Alıştırma çözüldü!', of: 'içinden', exercise: 'Alıştırma', withWhite: 'beyazla', withBlack: 'siyahla', move: 'Hamle', learn: 'Öğren', mainLesson: 'Ana ders', seen: 'Ders görüldü', nextMove: 'Sonraki hamle', skipRepeat: 'Tekrara geç', skipExercises: 'Alıştırmalara geç', skipLineExercises: 'Bu hattın alıştırmalarına geç', goExercises: 'Alıştırmalara git', goLineExercises: 'Bu hattın alıştırmalarına git', showMove: 'Hamleyi göster', step: 'Adım', youWhite: 'beyazla oynuyorsun', youBlack: 'siyahla oynuyorsun', review: 'Tekrar', ideaAfter: 'Öğrendiğin hattaki hamleyi bul. Fikir ilk denemeden sonra görünür.', continuation: 'Şimdi {san} hattı sürdürüyor.', correct: 'Doğru', hintSquare: '{square} karesine bak.', opponentReply: 'O cevap veriyor', capCastle: 'rok: şah güvende, kale oyunda', capMate: 'mat, tuzak burada kapanıyor', capMateAgainst: 'sana mat: kaçınılması gereken tuzak buydu', capCapture: '{square} karesinde {captured} alır', capCaptureCheck: 'şah çekerek {square} karesinde {captured} alır', capCheck: 'şah çeker ve cevabı zorlar', capPromotion: '{square} karesinde terfi eder', capDevelop: '{piece} taşını {square} karesine geliştirir', capCenter: '{square} ile merkezi alır', capAdvance: 'piyonu {square} karesine ilerletir', capPiece: '{piece} {square} karesine, taş iyileşiyor', opponentStarts: 'O {san} ile başlıyor.', nextLesson: 'Sonraki ders: {name}', pendingExercise: 'Bekleyen alıştırma: {n}/5', nextExercise: 'Sonraki alıştırma', skipExercise: 'Alıştırmayı atla', reviewBlock: 'Bu bloğu tekrarla', reviewNext: 'Tekrarda sonraki', completeGambit: 'Gambiti bitir', gambitComplete: 'Gambit tamam!', gambitCompleteText: '{total} alıştırmadan {total} tanesini yaptın. Plan kalıyor: {plan}', nextGambit: 'Sonraki gambit: {name}', reviewVariants: 'Varyantları tekrarla', continueAt: 'Devam: {name}', continuing: 'Devam ediliyor: {name} · {stage}', restart: 'Baştan başla', stageLesson: 'ders', stageRepeat: 'tekrar', stageExercise: 'alıştırma', warnNotLearned: 'Bu hattı henüz öğrenmedin. Alıştırma onun hamlesini soruyor.', learnNow: 'Şimdi öğren', exerciseAnyway: 'Yine de alıştırma yap', withoutLearning: 'öğrenilmedi', assisted: 'İzlendi', repeated: 'Tekrarlandı', exercisesOf: '{total} alıştırmadan {n} tanesi', whiteGroup: 'Beyazla', blackGroup: 'Siyahla', studiesMenu: 'Çalışmalar menüsü', solutionShort: 'Çözüm', intro: 'Giriş', lessonWatched: 'Ders izlendi. Şimdi sen tekrarla.', repeatToUnlock: 'Sonraki adımı açmak için {n} hamleyi tekrarla.', blockComplete: 'Blok tamam!', skippedNotice: '{n}/5 alıştırmasını atladın — bloğun sonunda geri gelecek.', pendingNotice: 'Bu bloğun {n}/5 alıştırması eksik.', illegalMove: 'Bu hamle burada yasal değil.', illegalCheck: 'Bu hamle yasal değil: şahın tehdit altında ve çıkması gerekiyor.', hintPiece: '{piece} oyna.', solutionLabel: 'Çözüm: {san}', nowPlayIt: 'Şimdi oku görmeden sen oyna.', alternativeBridge: 'Hat {san} ile devam ediyor; sonraki alıştırma onu soruyor.', tapNextMove: 'Devam etmek için Sonraki hamle düğmesine dokun.', tapNextExercise: 'Alıştırma çözüldü — devam etmek için ana düğmeye dokun.', emptySelect: 'boş kare, taşlarından birini seç', prevUnavailableRepeat: 'Tekrar sırasında Önceki yok — Dersi gör düğmesini kullan', prevUnavailableStart: 'Zaten bloğun ilk alıştırmasındasın', youAreHere: 'buradasın', learnVariant: '{name} öğren', exercisesVariant: '{name} alıştırmaları, 5 taneden {n}', continueTrail: 'Devam', reviewMainLesson: 'Ana dersi tekrarla', ecoCode: 'açılış kodu: {eco}', ideaAfterShortcut: 'Bu hattın hamlesini bul. Fikir ilk denemeden sonra görünür.', endOfLine: 'Öğretilen hattın sonu — buradan plana göre oyna.', escapeCheck: 'Şahtan {san} ile çıkıyor.', wrongContrast: 'Hamlen, hattın bu konumda yaptığını yapmıyor.', blockProgress: 'Blok: 5 taneden {done} çözüldü, {skipped} atlandı', backToExercise: 'Alıştırma {n}/5 bölümüne dön', backToRepeat: 'Tekrara dön (adım {n})', repeatDoneNext: 'Doğru tekrarladın! Şimdi sonraki ders.', prevUnavailableLesson: 'Zaten dersin başındasın', guideMore: 'tamamını okumak için dokun', guideLess: 'kapatmak için dokun', busyReason: 'Onun cevabını bekle', moveEndReason: 'Zaten hattın sonundasın', solutionDoneReason: 'Alıştırma zaten çözüldü', menuShort: 'Menü', trainShort: 'Çalış', repeatShort: 'Tekrar', lessonShort: 'Ders', moveShort: 'Hamle', reviewBlockShort: 'Blok tekrarı', restartShort: 'Baştan', backExerciseShort: 'Dön {n}/5', backRepeatShort: 'Dön adım {n}', reviewVariantsShort: 'Varyantlar', solShort: 'Çözüm' },
    ar: { daily: 'مشكلة اليوم', dailySub: 'تحدٍّ جديد كل يوم', reviewed: 'تمرين مراجعة: لا يُحسب في التقدم.', alternative: 'نقلة قوية أخرى! يؤكد المحرك أنها جيدة أيضًا.', checking: 'يتم التحقق بالمحرك...', offlineJudge: 'لا يوجد اتصال للتحقق من هذه النقلة. جرّب نقلة الدرس أو عد مع الإنترنت.', title: 'دراسات الغامبت', subtitle: '10 غامبت · درس مع سوبر GM Camargo · 50 تمرينًا لكلٍّ منها', back: 'الغامبت', previous: 'السابق', next: 'التالي', repeat: 'كرّر الآن', exercises: 'التمارين', lesson: 'عرض الدرس', variants: 'التفرعات والتفرعات الفرعية', findMove: 'ابحث عن النقلة', repeatPrompt: 'دورك: كرّر الترتيب الذي تعلمته', watch: 'شاهد كيف تُلعب. اضغط التالي.', lessonDone: 'كرّرتها بإتقان! الآن التمارين.', exerciseDone: 'تم حل التمرين!', of: 'من', exercise: 'التمرين', withWhite: 'بالأبيض', withBlack: 'بالأسود', move: 'نقلة', learn: 'تعلّم', mainLesson: 'الدرس الرئيسي', seen: 'تمت مشاهدة الدرس', nextMove: 'النقلة التالية', skipRepeat: 'تخطَّ إلى التكرار', skipExercises: 'تخطَّ إلى التمارين', skipLineExercises: 'تخطَّ إلى تمارين هذا الخط', goExercises: 'إلى التمارين', goLineExercises: 'إلى تمارين هذا الخط', showMove: 'إظهار النقلة', step: 'خطوة', youWhite: 'تلعب بالأبيض', youBlack: 'تلعب بالأسود', review: 'مراجعة', ideaAfter: 'ابحث عن نقلة الخط الذي تعلمته. تظهر الفكرة بعد المحاولة الأولى.', continuation: 'والآن {san} يكمل الخط.', correct: 'صحيح', hintSquare: 'انظر إلى مربع {square}.', opponentReply: 'يردّ هو', capCastle: 'تبييت: الملك آمن والقلعة في اللعب', capMate: 'كش مات، يُغلق الفخ هنا', capMateAgainst: 'كش مات ضدك: هذا هو الفخ الذي كان يجب تجنبه', capCapture: 'يأخذ {captured} في {square}', capCaptureCheck: 'يأخذ {captured} في {square} مع كش', capCheck: 'يعطي كشًا ويجبر الرد', capPromotion: 'يترقى في {square}', capDevelop: 'يطور {piece} إلى {square}', capCenter: 'يحتل المركز في {square}', capAdvance: 'يقدم البيدق إلى {square}', capPiece: '{piece} إلى {square}، فيتحسن وضعه', opponentStarts: 'يبدأ هو بـ {san}.', nextLesson: 'الدرس التالي: {name}', pendingExercise: 'تمرين متبقٍ: {n}/5', nextExercise: 'التمرين التالي', skipExercise: 'تخطي التمرين', reviewBlock: 'مراجعة هذه المجموعة', reviewNext: 'التالي في المراجعة', completeGambit: 'إنهاء الغامبت', gambitComplete: 'اكتمل الغامبت!', gambitCompleteText: 'أنجزت كل التمارين {total} من {total}. تبقى الخطة: {plan}', nextGambit: 'الغامبت التالي: {name}', reviewVariants: 'مراجعة المتغيرات', continueAt: 'متابعة: {name}', continuing: 'نواصل: {name} · {stage}', restart: 'البدء من جديد', stageLesson: 'درس', stageRepeat: 'تكرار', stageExercise: 'تمرين', warnNotLearned: 'لم تتعلم هذا الخط بعد. التمرين يطلب نقلته.', learnNow: 'تعلم الآن', exerciseAnyway: 'تمرن على أي حال', withoutLearning: 'غير متعلم', assisted: 'شوهد', repeated: 'كُرر', exercisesOf: '{n} من {total} تمارين', whiteGroup: 'بالأبيض', blackGroup: 'بالأسود', studiesMenu: 'قائمة الدراسات', solutionShort: 'الحل', intro: 'مقدمة', lessonWatched: 'شوهد الدرس. الآن كرر أنت.', repeatToUnlock: 'كرر النقلات {n} لفتح الخطوة التالية.', blockComplete: 'اكتملت المجموعة!', skippedNotice: 'تخطيت {n}/5 — سيعود في نهاية المجموعة.', pendingNotice: 'ينقص التمرين {n}/5 من هذه المجموعة.', illegalMove: 'هذه النقلة غير قانونية هنا.', illegalCheck: 'هذه النقلة غير قانونية: ملكك في كش ويجب أن يخرج منه.', hintPiece: 'حرك {piece}.', solutionLabel: 'الحل: {san}', nowPlayIt: 'الآن العب أنت، دون السهم.', alternativeBridge: 'يستمر الخط بـ {san}؛ وهذا ما يطلبه التمرين التالي.', tapNextMove: 'اضغط النقلة التالية للمتابعة.', tapNextExercise: 'حُل التمرين — اضغط الزر الرئيسي للمتابعة.', emptySelect: 'مربع فارغ، اختر إحدى قطعك', prevUnavailableRepeat: 'السابق غير متاح أثناء التكرار — استخدم عرض الدرس', prevUnavailableStart: 'أنت بالفعل في أول تمرين بالمجموعة', youAreHere: 'أنت هنا', learnVariant: 'تعلم {name}', exercisesVariant: 'تمارين {name}، {n} من 5', continueTrail: 'متابعة', reviewMainLesson: 'مراجعة الدرس الرئيسي', ecoCode: 'رمز الافتتاح: {eco}', ideaAfterShortcut: 'جد نقلة هذا الخط. تظهر الفكرة بعد المحاولة الأولى.', endOfLine: 'نهاية الخط المُدرَّس — من هنا العب حسب الخطة.', escapeCheck: 'يخرج من الكش بـ {san}.', wrongContrast: 'نقلتك لا تفعل ما يفعله الخط في هذا الوضع.', blockProgress: 'المجموعة: حُل {done} من 5، تُخطي {skipped}', backToExercise: 'العودة إلى التمرين {n}/5', backToRepeat: 'العودة إلى التكرار (خطوة {n})', repeatDoneNext: 'كررت بشكل صحيح! الآن الدرس التالي.', prevUnavailableLesson: 'أنت بالفعل في بداية الدرس', guideMore: 'المس لقراءة الكل', guideLess: 'المس للطي', busyReason: 'انتظر رده', moveEndReason: 'أنت بالفعل في نهاية الخط', solutionDoneReason: 'التمرين محلول بالفعل', menuShort: 'القائمة', trainShort: 'تدرب', repeatShort: 'كرر', lessonShort: 'الدرس', moveShort: 'النقلة', reviewBlockShort: 'مراجعة', restartShort: 'من جديد', backExerciseShort: 'عودة {n}/5', backRepeatShort: 'عودة خطوة {n}', reviewVariantsShort: 'المتغيرات', solShort: 'الحل' },
  };

  // Beta 142 (300#290): seletor de promocao dos Estudos nos 7 idiomas.
  var PROMOTION_TEXT = {
    pt: { title: 'Promoção', choose: 'Escolha a peça', cancel: 'Cancelar' },
    en: { title: 'Promotion', choose: 'Choose the piece', cancel: 'Cancel' },
    es: { title: 'Promoción', choose: 'Elige la pieza', cancel: 'Cancelar' },
    fr: { title: 'Promotion', choose: 'Choisis la pièce', cancel: 'Annuler' },
    ru: { title: 'Превращение', choose: 'Выберите фигуру', cancel: 'Отмена' },
    de: { title: 'Umwandlung', choose: 'Wähle die Figur', cancel: 'Abbrechen' },
    hi: { title: 'प्रमोशन', choose: 'मोहरा चुनें', cancel: 'रद्द करें' },
    zh: { title: '兵的升变', choose: '选择棋子', cancel: '取消' },
    uk: { title: 'Перетворення', choose: 'Виберіть фігуру', cancel: 'Скасувати' },
    tr: { title: 'Terfi', choose: 'Taşı seç', cancel: 'İptal' },
    ar: { title: 'الترقية', choose: 'اختر القطعة', cancel: 'إلغاء' },
  };
  function promotionText() { var lg = appState().language; return PROMOTION_TEXT[lg] || PROMOTION_TEXT.pt; }  // Beta 243: fatia 4 dos +4 idiomas (Estudos completo nos +4, sem fallback en)

  var state = null;
  var stateKey = '';
  var stateOwner = '';  // Ciclo 7: dono (minusculas) do estado em memoria
  var stateDiskExisted = false;  // chave existia ao carregar/gravar
  var stateDeletedOwner = '';  // chave apagada em outra aba (logout): nao ressuscita
  var sessionMismatchFor = '';  // Ciclo 7: 409 session_owner_mismatch trava o sync desta conta
  var currentTheme = 'attack';
  var currentPuzzle = null;
  var dailyOverrideId = null;  // Beta 97: puzzle do dia sem apagar o 'continuar' do tema
  var studyGame = null;
  var studyBoard = null;
  var studyBoardKey = '';  // Beta 142 (300#287): orientacao+skin do tabuleiro vivo
  var studyStep = 0;
  var selectedSquare = null;
  var timerStartedAt = null;
  var timerInterval = null;
  var checkpointInterval = null; // Beta 132 (300#253)
  var puzzleActive = false;
  var studyBusy = false;  // Beta 120: trava a janela de 450 ms da resposta do puzzle
  var studyCursor = null;  // Beta 120: casa do cursor de teclado (puzzle)
  var gambitCursor = null;  // Beta 120: casa do cursor de teclado (gambito)
  var currentGambit = null;
  var gambitMode = 'lesson';
  var gambitGame = null;
  var gambitBoard = null;
  var gambitBoardKey = '';  // Beta 142 (300#287)
  var gambitSelected = null;
  var lessonStep = 0;
  var repeatStep = 0;
  var exerciseStep = 0;
  var gambitBusy = false;
  // Beta 348: linha em ensino (principal ou variante). variantIndex -1 =
  // lição principal; teachUntil = plies ensinados antes dos exercícios.
  var currentLine = null;
  var exerciseAttempted = false;  // ideia do exercício só após a 1ª tentativa
  var exerciseDone = false;  // aceito: tabuleiro trava, continuação aparece
  var repeatWrongCount = 0;
  // Beta 349: trilha sequencial lição->lição. gambitReview só entra por
  // escolha explícita; gambitReturn guarda de onde "Ver lição" veio;
  // gambitWarnVariant é o atalho sem aprender aguardando confirmação.
  var gambitReview = false;
  var gambitReturn = null;
  var gambitWarnVariant = null;
  var gambitWarnExerciseIndex = null;  // retomada via atalho (volta 2)
  var exerciseWrongCount = 0;
  var solutionStep = 0;
  var gambitShortcut = false;  // entrou sem repetir (guia não mente)
  var variantsSignature = '';
  var gambitShowRestart = false;
  // Cada exercício novo ganha um número; respostas do motor de um exercício antigo são ignoradas.
  var exerciseToken = 0;

  // Beta 126 (300#289): timers da resposta do puzzle e da licao de
  // gambito sao pausaveis. Antes pause() so parava o relogio do
  // puzzle: sair de Estudos no meio da licao deixava o setTimeout
  // avancar os lances sem ninguem ver (e a resposta do puzzle idem).
  // Cada timer guarda funcao + tempo restante; pausar congela e
  // voltar retoma de onde parou, sem perder nem repetir lance.
  var studyTimers = { reply: null, gambit: null };
  function scheduleStudyTimer(kind, fn, ms) {
    cancelStudyTimer(kind);
    var entry = { fn: fn, remaining: ms, startedAt: Date.now(), id: null };
    entry.id = setTimeout(function () {
      if (studyTimers[kind] === entry) studyTimers[kind] = null;
      fn();
    }, ms);
    studyTimers[kind] = entry;
  }
  function cancelStudyTimer(kind) {
    var entry = studyTimers[kind];
    if (entry) { clearTimeout(entry.id); studyTimers[kind] = null; }
  }
  function pauseStudyTimers() {
    ['reply', 'gambit'].forEach(function (kind) {
      var entry = studyTimers[kind];
      if (entry && entry.id !== null) {
        clearTimeout(entry.id);
        entry.id = null;
        entry.remaining = Math.max(0,
          entry.remaining - (Date.now() - entry.startedAt));
      }
    });
  }
  function resumeStudyTimers() {
    ['reply', 'gambit'].forEach(function (kind) {
      var entry = studyTimers[kind];
      if (entry && entry.id === null) {
        entry.startedAt = Date.now();
        entry.id = setTimeout(function () {
          if (studyTimers[kind] === entry) studyTimers[kind] = null;
          entry.fn();
        }, entry.remaining);
      }
    });
  }

  function $(id) { return document.getElementById(id); }
  function appState() {
    return typeof window.__capybaraStudyState === 'function' ? window.__capybaraStudyState() : {};
  }
  function text() { var lg = appState().language; return TEXT[lg] || TEXT.pt; }  // Beta 243: fatia 4 dos +4 idiomas (Estudos completo nos +4, sem fallback en)
  // Beta 142 (300#287): agrupa os 2.500 puzzles por tema uma vez so.
  // Antes cada renderThemes/renderPuzzle filtrava a lista inteira
  // (10 temas x 2 chamadas = 20 varreduras de 2.500). Se o banco for
  // trocado (outra referencia), o cache e refeito. Quem chama nao
  // muta o array devolvido (so le indice/tamanho/findIndex).
  var puzzlesCache = { source: null, byTheme: {} };
  function puzzlesFor(theme) {
    var source = window.CAPYBARA_PUZZLES || [];
    if (puzzlesCache.source !== source) {
      var byTheme = {};
      source.forEach(function (p) {
        var theme = p && p.theme;
        if (typeof theme !== 'string') return;
        (byTheme[theme] = byTheme[theme] || []).push(p);
      });
      puzzlesCache = { source: source, byTheme: byTheme };
    }
    return puzzlesCache.byTheme[theme] || [];
  }
  // Índice salvo corrompido (texto, objeto, fração ou infinito) vira inteiro >= 0.
  function safeIndex(value) {
    if (typeof value !== 'number' && typeof value !== 'string') return 0;
    var index = Number(value);
    return Number.isFinite(index) && index > 0 ? Math.floor(index) : 0;
  }
  // Segundos salvos: só número finito entre 0 e 86400 (24 h) vale.
  function safeSeconds(value) {
    if (typeof value !== 'number' && typeof value !== 'string') return 0;
    var seconds = Number(value);
    return Number.isFinite(seconds) && seconds > 0 ? Math.min(seconds, 86400) : 0;
  }
  // Tentativas salvas: inteiro finito entre 0 e 86400.
  function safeAttempts(value) {
    if (typeof value !== 'number' && typeof value !== 'string') return 0;
    var attempts = Number(value);
    return Number.isFinite(attempts) && attempts > 0 ? Math.min(Math.floor(attempts), 86400) : 0;
  }
  function sanitizeState(raw) {
    var value = raw;
    if (!value || typeof value !== 'object' || Array.isArray(value)) value = {};
    ['indexByTheme', 'solved', 'revealed', 'elapsedById', 'attemptsById',
     'gambitIndexById', 'gambitSolved', 'gambitLessonDone', 'gambitRevealed',
     'gambitVariantLessonDone', 'gambitVariantRepeated', 'gambitStageById',
     'gambitSkipped', 'gambitRepeatedMigration'].forEach(function (field) {
      var fieldValue = value[field];
      value[field] = (fieldValue && typeof fieldValue === 'object' && !Array.isArray(fieldValue)) ? fieldValue : {};
    });
    ['indexByTheme', 'gambitIndexById'].forEach(function (field) {
      Object.keys(value[field]).forEach(function (key) {
        value[field][key] = safeIndex(value[field][key]);
      });
    });
    Object.keys(value.elapsedById).forEach(function (key) {
      var seconds = safeSeconds(value.elapsedById[key]);
      if (seconds > 0) value.elapsedById[key] = seconds; else delete value.elapsedById[key];
    });
    Object.keys(value.attemptsById).forEach(function (key) {
      var attempts = safeAttempts(value.attemptsById[key]);
      if (attempts > 0) value.attemptsById[key] = attempts; else delete value.attemptsById[key];
    });
    return value;
  }
  function readDiskState() {
    try {
      var raw = localStorage.getItem(stateKey);
      if (raw === null) return null;
      return sanitizeState(JSON.parse(raw || '{}'));
    } catch (e) { return null; }
  }
  // Ciclo 7 (multi-aba): funde o disco na memoria sem perder progresso
  // de nenhuma aba. Uniao de resolvidos; resolvido vence revelado;
  // tentativas no maximo; tempo: resolvido guarda o menor positivo
  // (preserva o fast), senao o maior. Indice/tema: disco vence, exceto
  // navegacao explicita desta aba (navigation=true). Ids do disco NAO
  // entram no confirmed: podem estar nao-sincronizados na outra aba.
  function mergeDiskState(disk, navigation) {
    if (!state || !disk) return false;
    var changed = false;
    ['solved', 'gambitSolved', 'gambitLessonDone', 'gambitVariantLessonDone',
     'gambitVariantRepeated', 'gambitSkipped',
     'gambitRepeatedMigration'].forEach(function (field) {
      Object.keys(disk[field]).forEach(function (id) {
        if (disk[field][id] && !state[field][id]) { state[field][id] = true; changed = true; }
      });
    });
    [['revealed', 'solved'], ['gambitRevealed', 'gambitSolved']].forEach(function (pair) {
      Object.keys(disk[pair[0]]).forEach(function (id) {
        if (disk[pair[0]][id] && !state[pair[0]][id] && !state[pair[1]][id]) {
          state[pair[0]][id] = true; changed = true;
        }
      });
      Object.keys(state[pair[0]]).forEach(function (id) {
        if (state[pair[1]][id]) { delete state[pair[0]][id]; changed = true; }
      });
    });
    Object.keys(disk.attemptsById).forEach(function (id) {
      var attempts = safeAttempts(disk.attemptsById[id]);
      if (attempts > safeAttempts(state.attemptsById[id])) {
        state.attemptsById[id] = attempts; changed = true;
      }
    });
    Object.keys(disk.elapsedById).forEach(function (id) {
      var diskSeconds = safeSeconds(disk.elapsedById[id]);
      var memSeconds = safeSeconds(state.elapsedById[id]);
      if (!diskSeconds) return;
      var merged = state.solved[id]
        ? (memSeconds ? Math.min(memSeconds, diskSeconds) : diskSeconds)
        : Math.max(memSeconds, diskSeconds);
      if (merged !== memSeconds) { state.elapsedById[id] = merged; changed = true; }
    });
    if (!navigation) {
      ['indexByTheme', 'gambitIndexById'].forEach(function (field) {
        Object.keys(disk[field]).forEach(function (key) {
          if (state[field][key] !== disk[field][key]) {
            state[field][key] = disk[field][key]; changed = true;
          }
        });
      });
      if (THEMES.indexOf(disk.theme) >= 0 && disk.theme !== currentTheme) {
        currentTheme = disk.theme; changed = true;
      }
    }
    return changed;
  }
  function loadState() {
    var username = String(appState().username || 'guest').toLowerCase();
    var key = 'capybara-studies-v1:' + username;
    if (state && stateKey === key) return state;
    stateKey = key;
    stateOwner = username;
    if (stateDeletedOwner && stateDeletedOwner !== username) stateDeletedOwner = '';
    var disk = readDiskState();
    stateDiskExisted = disk !== null;
    state = sanitizeState(disk || {});
    lastSavedJson = '';  // força a próxima gravação após (re)carregar
    currentTheme = THEMES.indexOf(state.theme) >= 0 ? state.theme : 'attack';
    return state;
  }
  var lastSavedJson = '';
  function saveState(navigation) {
    if (!state || !stateKey) return;
    // Ciclo 7: aba velha nao grava por cima de outra conta nem
    // ressuscita chave apagada no logout/exclusao (outra aba ou esta,
    // com timer rodando: pauseTimer chama saveState apos limpar).
    var currentOwner = String(appState().username || 'guest').toLowerCase();
    if (currentOwner !== stateOwner) return;
    var disk = readDiskState();
    if (disk === null) {
      if (stateDiskExisted || stateDeletedOwner === stateOwner) {
        stateDeletedOwner = stateOwner;
        return;
      }
    } else {
      stateDiskExisted = true;
      if (stateDeletedOwner === stateOwner) stateDeletedOwner = '';
      mergeDiskState(disk, !!navigation);
    }
    state.theme = currentTheme;
    var json;
    try { json = JSON.stringify(state); } catch (e) { return; }
    if (json === lastSavedJson) return;
    try {
      localStorage.setItem(stateKey, json);
      lastSavedJson = json;
      stateDiskExisted = true;
    } catch (e) {
      // Ciclo 8: quota cheia avisa 1x (progresso fica na memoria
      // e no sync; nada local e apagado).
      if (isQuotaError(e)) noteStudyNotice('quota');
    }
  }
  // Ciclo 7: outra aba gravou/apagou a nossa chave, ou a aba voltou
  // (pageshow/visivel): converge sem interromper puzzle/gambito.
  function convergeFromDisk() {
    if (!state || !stateKey) return;
    var currentOwner = String(appState().username || 'guest').toLowerCase();
    if (currentOwner !== stateOwner) return;
    var disk = readDiskState();
    if (disk === null) {
      if (stateDiskExisted) stateDeletedOwner = stateOwner;
      return;
    }
    stateDiskExisted = true;
    if (stateDeletedOwner === stateOwner) stateDeletedOwner = '';
    if (!mergeDiskState(disk, false)) return;
    lastSavedJson = '';
    var menuView = $('study-menu-view');
    if (menuView && !menuView.classList.contains('hidden')) showMenu();
    else renderThemes();
    if (currentPuzzle) {
      var progressEl = $('study-progress');
      if (progressEl) progressEl.textContent = solvedCount(currentTheme) + '/' + puzzlesFor(currentTheme).length + ' \u2713';
    }
    syncStudyProgress(false);
  }
  function noteSessionMismatch(username) {
    sessionMismatchFor = String(username || '').toLowerCase();
    clearTimeout(syncTimer);
    var bridge = appState();
    if (bridge && typeof bridge.onSessionMismatch === 'function') {
      try { bridge.onSessionMismatch(); } catch (e) { /* aviso opcional */ }
    }
  }
  // Ciclo 8: ponte unica de avisos (quota/auth/limite) e de sync
  // concluido (badge/diploma). O template deduplica 1x por sessao
  // por conta e tipo; aqui nada local e apagado em nenhum erro.
  var noteStudyNotice = function (kind) {
    var bridge = appState();
    if (bridge && typeof bridge.onStudyNotice === 'function') {
      try { bridge.onStudyNotice(kind); } catch (e) { /* aviso opcional */ }
    }
  };
  var noteStudySynced = function (info) {
    var bridge = appState();
    if (bridge && typeof bridge.onStudySynced === 'function') {
      try { bridge.onStudySynced(info); } catch (e) { /* badge opcional */ }
    }
  };
  var isQuotaError = function (e) {
    return !!e && (e.name === 'QuotaExceededError' ||
      e.name === 'NS_ERROR_DOM_QUOTA_REACHED' ||
      e.code === 22 || e.code === 1014);
  };
  var retryAfterMs = function (response) {
    try {
      var raw = response && response.headers && response.headers.get
        ? response.headers.get('Retry-After') : null;
      if (!raw) return 0;
      var seconds = Number(raw);
      var ms = Number.isFinite(seconds) ? seconds * 1000
        : Date.parse(raw) - Date.now();
      if (!Number.isFinite(ms) || ms <= 0) return 0;
      return Math.min(65000, Math.max(250, ms));
    } catch (e) { return 0; }
  };
  function isSessionMismatch(response, data) {
    return response && response.status === 409 && data &&
      data.code === 'session_owner_mismatch';
  }
  function formatTime(seconds) {
    seconds = Number.isFinite(seconds) ? Math.max(0, Math.floor(seconds)) : 0;  // Beta 120: nunca NaN:NaN
    var minutes = Math.floor(seconds / 60);
    var rest = seconds % 60;
    return String(minutes).padStart(2, '0') + ':' + String(rest).padStart(2, '0');
  }
  function currentElapsed() {
    if (!currentPuzzle) return 0;
    var saved = safeSeconds(state.elapsedById[currentPuzzle.id]);
    if (timerStartedAt) saved += Math.max(0, (Date.now() - timerStartedAt) / 1000);
    return Math.min(saved, 86400);  // Beta 120: teto de 24 h mesmo em sessão
  }
  // Beta 142 (300#285): os intervalos de 250 ms/5 s so existem
  // enquanto o relogio do puzzle corre. Antes nasciam no init e
  // acordavam para sempre, mesmo no menu/config/partida.
  function ensureStudyTimers() {
    if (!timerInterval) {
      timerInterval = setInterval(function () {
        if (puzzleActive && timerStartedAt && !document.hidden) renderTimer();
      }, 250);
    }
    if (!checkpointInterval) {
      checkpointInterval = setInterval(function () { if (puzzleActive && timerStartedAt && !document.hidden) pauseTimer(true), startTimer(); }, 5000);
    }
  }
  function stopStudyTimers() {
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
    if (checkpointInterval) { clearInterval(checkpointInterval); checkpointInterval = null; }
  }
  function pauseTimer(skipSave) {
    // Checkpoint (skipSave) reancora e segue; pausa de verdade para os timers.
    if (!skipSave) stopStudyTimers();
    if (currentPuzzle && timerStartedAt) {
      state.elapsedById[currentPuzzle.id] = currentElapsed();
      timerStartedAt = null;
      // Beta 119 (300#285): o checkpoint de 5 s so reancora em memoria;
      // gravar o estado inteiro (ate ~100 KB) a cada 5 s gastava escrita
      // no celular. Eventos reais (ocultar/fechar/menu/concluir) seguem
      // gravando; crash sem beforeunload perde so o tempo deste puzzle.
      if (!skipSave) saveState();
      renderTimer();
    }
  }
  function startTimer() {
    if (!currentPuzzle || state.solved[currentPuzzle.id]) return;
    ensureStudyTimers();  // Beta 142 (300#285)
    if (!timerStartedAt) timerStartedAt = Date.now();
    renderTimer();
  }
  var lastTimerText = '';
  function renderTimer() {
    var el = $('study-timer');
    if (!el) return;
    // Beta 119: relogio de segundos nao precisa escrever no DOM 4x/s.
    var value = text().time + ' ' + formatTime(currentElapsed());
    if (value !== lastTimerText) { lastTimerText = value; el.textContent = value; }
  }
  var syncTimer = null;
  // Ciclo 2: sync so do DELTA. Confirmado = ids que o servidor ja tem
  // (semeado pelo GET, em memoria por conta; nunca persistido, p/ nao
  // suprimir reenvio apos logout/recadastro). Sem semente, nao posta:
  // progresso local segue salvo e drena quando a rede voltar.
  var confirmed = { user: '', solved: {}, gambit: {}, fast: {} };
  var seededForUser = '';
  var pullInFlight = null;
  var pullInFlightUser = '';
  var lastPullFailAt = 0;
  var lastPullFailUser = '';
  var syncInFlight = false;
  var syncInFlightUser = '';
  var syncDirty = false;
  var pullRetryTimer = null;
  var seededAt = 0;  // Ciclo 8: timestamp da semeadura (TTL re-pull)
  var syncRetryTimer = null;  // Ciclo 8: retry unico do dreno
  var syncRetryUsed = false;
  // Ciclo 6 (P1-3): fetch de sync/pull com timeout -- rede
  // pendurada nao trava syncInFlight/pullInFlight pela sessao.
  function fetchWithTimeout(url, options) {
    var controller = typeof AbortController !== 'undefined'
      ? new AbortController() : null;
    var opts = options || {};
    if (controller) opts.signal = controller.signal;
    var timer = setTimeout(function () {
      if (controller) { try { controller.abort(); } catch (e) {} }
    }, 12000);
    return fetch(url, opts).then(function (r) {
      clearTimeout(timer); return r;
    }, function (e) { clearTimeout(timer); throw e; });
  }
  function buildStudyBatches(solvedDelta, gambitDelta, fastDelta) {
    // Lotes iguais aos de antes (100 solved + 50 gambitos + fast do
    // lote; gambitos restantes em lotes de 100).
    // Ciclo 3 (P7): fast orfao (solved ja confirmado, fast nao) em
    // massa ia inteiro no 1o lote e o servidor recusava o lote todo
    // (>300 ids novos / >150 fast novos por dia) para sempre,
    // bloqueando solved/gambit atras dele. Agora: nenhum lote passa
    // de 100 fast nem de 250 ids; orfao em massa (>100) vai DEPOIS
    // de solved/gambit, fatiado em lotes de ate 100 fast (cada um
    // abaixo do teto diario, drena dia a dia sem travar o resto).
    // Orfao pequeno segue pegando carona nos lotes existentes, do
    // ultimo para o primeiro p/ nao segurar a frente da fila.
    var batches = [];
    var gambitQueue = gambitDelta.slice();
    var fastSet = {};
    fastDelta.forEach(function (id) { fastSet[id] = true; });
    var solvedSet = {};
    solvedDelta.forEach(function (id) { solvedSet[id] = true; });
    var orphanFast = fastDelta.filter(function (id) { return !solvedSet[id]; });
    for (var i = 0; i < solvedDelta.length; i += 100) {
      var slice = solvedDelta.slice(i, i + 100);
      batches.push({ solved_ids: slice,
                     gambit_ids: gambitQueue.splice(0, 50),
                     fast_ids: slice.filter(function (id) {
                       return fastSet[id];
                     }) });
    }
    while (gambitQueue.length) {
      batches.push({ solved_ids: [], gambit_ids: gambitQueue.splice(0, 100),
                     fast_ids: [] });
    }
    if (orphanFast.length && orphanFast.length <= 100) {
      for (var b = batches.length - 1; b >= 0 && orphanFast.length; b--) {
        var batch = batches[b];
        var room = Math.min(
          100 - batch.fast_ids.length,
          250 - batch.solved_ids.length - batch.gambit_ids.length -
            batch.fast_ids.length);
        if (room > 0) {
          batch.fast_ids = batch.fast_ids.concat(orphanFast.splice(0, room));
        }
      }
    }
    while (orphanFast.length) {
      batches.push({ solved_ids: [], gambit_ids: [],
                     fast_ids: orphanFast.splice(0, 100) });
    }
    return batches;
  }
  function syncStudyProgress(force) {
    loadState();
    var username = String(appState().username || '');
    if (!username || username.toLowerCase() === 'guest') return;
    if (sessionMismatchFor === username.toLowerCase()) return;  // Ciclo 7: 409 trava
    // Ciclo 8: gatilho novo (abrir/resolver/online) rearma o retry
    // unico e cancela o agendado -- o dreno roda ja, sem esperar.
    syncRetryUsed = false;
    if (typeof syncRetryTimer !== 'undefined' && syncRetryTimer) {
      clearTimeout(syncRetryTimer);
      syncRetryTimer = null;
    }
    clearTimeout(syncTimer);
    syncTimer = setTimeout(function () { runStudySync(username); },
                           force ? 0 : 350);
  }
  function runStudySync(username) {
    // Ciclo 3 (P8): sync agendado p/ a conta anterior nao roda na
    // conta atual (troca sem reload); quem esta logado agenda o seu.
    if (String(appState().username || '') !== username) return;
    if (sessionMismatchFor === username.toLowerCase()) return;  // Ciclo 7
    if (syncInFlight) { syncDirty = true; return; }
    if (seededForUser !== username || confirmed.user !== username) {
      // Sem semente: tenta semear e so entao sincroniza o delta.
      pullStudyProgress().then(function (seeded) {
        if (seeded && String(appState().username || '') === username) {
          runStudySync(username);
        }
      });
      return;
    }
    loadState();
    var solvedDelta = Object.keys(state.solved || {}).filter(function (id) {
      return state.solved[id] && !confirmed.solved[id];
    });
    var gambitDelta = Object.keys(state.gambitSolved || {}).filter(function (id) {
      return state.gambitSolved[id] && !confirmed.gambit[id];
    });
    var fastDelta = Object.keys(state.solved || {}).filter(function (id) {
      return state.solved[id] && !confirmed.fast[id] &&
        Number(state.elapsedById[id] || 999) <= 15;
    });
    var batches = buildStudyBatches(solvedDelta, gambitDelta, fastDelta);
    if (!batches.length) return;  // delta vazio = nenhum POST
    // Ciclo 3 (P8): o ack so marca o confirmed DESTA conta/geracao.
    // Troca de conta sem reload troca o objeto confirmed na semeadura;
    // ack atrasado da conta anterior nao pode marcar o da nova.
    var syncConfirmed = confirmed;
    syncInFlight = true;
    syncInFlightUser = username;
    syncDirty = false;
    // Ciclo 8: resultado classificado da cadeia (ack, diplomas
    // novos, tipo da falha) p/ aviso, badge e retry unico.
    var result = { ok: true, acked: 0, newly: [], limited: false,
                   failKind: '', retryAfterMs: 0 };
    function ackBatch(batch, data) {
      if (confirmed !== syncConfirmed ||
          confirmed.user !== username ||
          String(appState().username || '') !== username) {
        return false;  // ack de outra conta/geracao: nao marca nada
      }
      // Ack por lote: so o confirmado entra; falha nao marca nada.
      batch.solved_ids.forEach(function (id) { confirmed.solved[id] = true; });
      batch.gambit_ids.forEach(function (id) { confirmed.gambit[id] = true; });
      batch.fast_ids.forEach(function (id) { confirmed.fast[id] = true; });
      result.acked += batch.solved_ids.length + batch.gambit_ids.length +
        batch.fast_ids.length;
      if (data && Array.isArray(data.newly_completed)) {
        data.newly_completed.forEach(function (id) {
          if (result.newly.indexOf(id) === -1) result.newly.push(id);
        });
      }
      return true;
    }
    function postBatch(batch) {
      // Ciclo 7: declara o dono da tela; sessao de outra conta
      // (trocada em outra aba) responde 409 e nada e creditado.
      var payload = { username: username, solved_ids: batch.solved_ids,
                      gambit_ids: batch.gambit_ids, fast_ids: batch.fast_ids };
      return fetchWithTimeout('/studies/progress', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
    }
    function failWith(kind) {
      result.ok = false;
      result.failKind = kind;
      return false;
    }
    function resliceBatch(batch, data) {
      // Ciclo 8 (teto diario): re-fatia so este lote p/ caber no
      // restante do dia e reposta 1x; o resto fica delta local e
      // sobe depois. fast so vai se o solved entrou (ou ja estava
      // confirmado, orfao) e dentro do fast_remaining.
      // Ciclo 9 (P2): fast tambem conta no remaining total (o
      // servidor conta ':fast' nos dois tetos) -- a fatia antiga
      // somava solved+gambit+fast > remaining e nada entrava no
      // dia. Agora o par solved+fast reserva 2 vagas do remaining
      // e 1 do fast_remaining primeiro; depois solved restantes,
      // gambit e fast orfao com a sobra. Total <= remaining e
      // fast <= fast_remaining sempre.
      result.limited = true;
      noteStudyNotice('limit');
      var remaining = Math.max(0, Math.floor(Number(data.remaining) || 0));
      var fastRemaining = Math.max(0,
        Math.floor(Number(data.fast_remaining) || 0));
      var fastSet = {};
      batch.fast_ids.forEach(function (id) { fastSet[id] = true; });
      var batchSolvedSet = {};
      batch.solved_ids.forEach(function (id) {
        batchSolvedSet[id] = true;
      });
      var paired = batch.solved_ids.filter(function (id) {
        return fastSet[id];
      });
      var pairCount = Math.min(paired.length, fastRemaining,
        Math.floor(remaining / 2));
      var solvedSet = {};
      var fastChosen = {};
      paired.slice(0, pairCount).forEach(function (id) {
        solvedSet[id] = true;
        fastChosen[id] = true;
      });
      var budget = remaining - pairCount * 2;
      batch.solved_ids.forEach(function (id) {
        if (budget > 0 && !solvedSet[id]) {
          solvedSet[id] = true;
          budget -= 1;
        }
      });
      var gambit = batch.gambit_ids.slice(0, budget);
      budget -= gambit.length;
      var orphanBudget = Math.min(budget, fastRemaining - pairCount);
      batch.fast_ids.forEach(function (id) {
        if (orphanBudget > 0 && !fastChosen[id] &&
            !batchSolvedSet[id] && confirmed.solved[id]) {
          fastChosen[id] = true;
          orphanBudget -= 1;
        }
      });
      // Ordem original do lote nas duas listas.
      var solved = batch.solved_ids.filter(function (id) {
        return solvedSet[id];
      });
      var fast = batch.fast_ids.filter(function (id) {
        return fastChosen[id];
      });
      if (!solved.length && !gambit.length && !fast.length) {
        return Promise.resolve(failWith('limit'));
      }
      var sliced = { solved_ids: solved, gambit_ids: gambit, fast_ids: fast };
      return postBatch(sliced).then(function (response) {
        return handleResponse(sliced, response, true);
      }, function () { return failWith('network'); });
    }
    function handleResponse(batch, response, isReslice) {
      if (response.status === 409) {
        return response.json().catch(function () { return null; })
          .then(function (data) {
            if (isSessionMismatch(response, data)) noteSessionMismatch(username);
            return failWith('mismatch');  // sem ack: nao marca nada
          });
      }
      if (response.status === 401) {
        // Ciclo 8: sessao expirada avisa 1x; local intacto, sem
        // ack e sem retry (novo login drena pelo gatilho normal).
        noteStudyNotice('auth');
        return Promise.resolve(failWith('auth'));
      }
      if (response.status === 429) {
        result.retryAfterMs = retryAfterMs(response);
        return Promise.resolve(failWith('rate'));
      }
      if (!response.ok) {
        return response.json().catch(function () { return null; })
          .then(function (data) {
            if (data && data.code === 'study_daily_limit') {
              if (!isReslice) return resliceBatch(batch, data);
              result.limited = true;
              noteStudyNotice('limit');
              return failWith('limit');  // sem loop de re-fatia
            }
            return failWith(response.status >= 500 ? 'server' : 'bad');
          });
      }
      return response.json().catch(function () { return null; })
        .then(function (data) {
          if (!ackBatch(batch, data)) return failWith('account');
          // Re-fatia que entrou para a cadeia: o restante do dia
          // acabou p/ este lote e o resto segue delta.
          return !isReslice;
        });
    }
    var chain = Promise.resolve(true);
    batches.forEach(function (batch) {
      chain = chain.then(function (okSoFar) {
        if (!okSoFar) return false;
        if (String(appState().username || '') !== username) {
          return failWith('account');
        }
        return postBatch(batch).then(function (response) {
          return handleResponse(batch, response, false);
        }, function () { return failWith('network'); });
      });
    });
    chain.then(function () {
      syncInFlight = false;
      syncInFlightUser = '';
      var current = String(appState().username || '');
      var sameUser = current === username;
      // Ciclo 8: badge/diploma atualizam na hora (sem esperar o
      // poll), com os diplomas que fecharam neste dreno.
      if (sameUser && (result.acked > 0 || (result.ok && !result.limited))) {
        noteStudySynced({ acked: result.acked,
                          newly_completed: result.newly,
                          complete: result.ok && !result.limited });
      }
      // Ciclo 8: 1 retry agendado em 429 (Retry-After, teto 65 s),
      // rede ou 5xx; teto/401/409 fora do loop. Gatilho novo rearma.
      var retryable = result.failKind === 'rate' ||
        result.failKind === 'network' || result.failKind === 'server';
      if (retryable && sameUser && !syncRetryUsed &&
          sessionMismatchFor !== username.toLowerCase()) {
        syncRetryUsed = true;
        syncDirty = false;
        var delay = result.failKind === 'rate' && result.retryAfterMs > 0
          ? result.retryAfterMs : 20000;
        syncRetryTimer = setTimeout(function () {
          syncRetryTimer = null;
          if (String(appState().username || '') === username &&
              sessionMismatchFor !== username.toLowerCase()) {
            runStudySync(username);
          }
        }, delay);
        return;
      }
      if (!syncDirty) return;
      syncDirty = false;
      // Dirty da mesma conta so redrena se deu certo (sem loop de
      // falha); conta nova que esperou o sync da anterior drena ja.
      if (current && current.toLowerCase() !== 'guest' &&
          sessionMismatchFor !== current.toLowerCase() &&
          (result.ok || current !== username)) {
        runStudySync(current);
      }
    });
  }

  function solvedCount(theme) {
    return puzzlesFor(theme).filter(function (p) { return state.solved[p.id]; }).length;
  }

  // Beta 295 (print do Gabriel: Ataque 2/250 resolvido voltava
  // igual ao retornar): o indice salvo apontava para o problema
  // recem-resolvido. Ao abrir/continuar, pula resolvidos ate o
  // proximo pendente (so repete se o tema inteiro estiver feito).
  function firstUnsolvedIndex(list, start, solvedMap) {
    if (!list.length) return 0;
    var base = ((safeIndex(start) % list.length) + list.length) % list.length;
    for (var step = 0; step < list.length; step++) {
      var idx = (base + step) % list.length;
      if (!solvedMap[list[idx].id]) return idx;
    }
    return base;
  }

  function renderThemes() {
    loadState();
    var t = text();
    $('study-title').textContent = '' + t.title;
    var gt = gambitText();
    $('study-gambits-title').textContent = gt.title;
    $('study-gambits-subtitle').textContent = gt.subtitle;
    $('study-gambits-progress').textContent = gambitSolvedTotal() + '/' + gambitExerciseTotal();
    var grid = $('study-themes');
    grid.innerHTML = '';
    THEMES.forEach(function (theme) {
      var list = puzzlesFor(theme);
      var index = list.length ? firstUnsolvedIndex(list, state.indexByTheme[theme], state.solved) : 0;  // Beta 295
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'study-theme-card';
      button.innerHTML = '<span class="study-theme-icon" aria-hidden="true">' + themeIcon(theme) + '</span>' +
        '<strong></strong><small>' + solvedCount(theme) + '/' + list.length + ' · ' + t.continueAt + ' ' + (index + 1) + '</small>';
      button.querySelector('strong').textContent = t.themes[theme];
      button.addEventListener('click', function () { openTheme(theme); });
      grid.appendChild(button);
    });
  }

  function showMenu() {
    renderDailyCard();
    pauseTimer();
    puzzleActive = false;
    studyBusy = false;  // Beta 120
    cancelStudyTimer('reply');
    cancelStudyTimer('gambit');
    $('study-menu-view').classList.remove('hidden');
    $('study-puzzle-view').classList.add('hidden');
    $('study-gambits-view').classList.add('hidden');
    $('study-gambit-view').classList.add('hidden');
    renderThemes();
  }

  // Puzzle do dia: o mesmo puzzle para todo mundo no mesmo dia (pelo calendário local). O multiplicador 7919
  // é primo e não divide o total de puzzles, então a sequência passa por todos antes de repetir.
  function localDayNumber(date) {
    var local = new Date(date.getFullYear(), date.getMonth(), date.getDate());
    return Math.floor(local.getTime() / 86400000);
  }
  function dailyPuzzleIndex(dayNumber, total) {
    if (!total) return -1;
    return ((dayNumber * 7919) % total + total) % total;
  }
  // Cartão do dia no menu de Estudos. Mostra ✓ se o puzzle de hoje já foi resolvido.
  function renderDailyCard() {
    var holder = $('study-daily-holder');
    if (!holder) return;
    loadState();
    var all = window.CAPYBARA_PUZZLES || [];
    var index = dailyPuzzleIndex(localDayNumber(new Date()), all.length);
    holder.innerHTML = '';
    if (index < 0) return;
    var puzzle = all[index];
    var done = !!state.solved[puzzle.id];
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'study-gambits-card';
    button.innerHTML = '<span class="study-theme-icon" aria-hidden="true">' +
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>' +
      '</span><span class="study-gambits-copy"><strong></strong><small></small></span>';
    button.querySelector('strong').textContent = gambitText().daily + (done ? ' ✓' : '');
    button.querySelector('small').textContent = gambitText().dailySub;
    button.addEventListener('click', openDailyPuzzle);
    holder.appendChild(button);
  }
  // Beta 97: abre o puzzle do dia por cima, sem sobrescrever o índice
  // salvo do tema (antes o 'continuar' do tema era destruído).
  function openDailyPuzzle() {
    loadState();
    var all = window.CAPYBARA_PUZZLES || [];
    var index = dailyPuzzleIndex(localDayNumber(new Date()), all.length);
    if (index < 0) return;
    var puzzle = all[index];
    dailyOverrideId = puzzle.id;
    openTheme(puzzle.theme, true);
  }
  function openTheme(theme, keepDailyOverride) {
    if (!keepDailyOverride) dailyOverrideId = null;
    loadState();
    pauseTimer();
    currentTheme = theme;
    state.theme = theme;
    saveState(true);  // Ciclo 7: navegacao explicita vence o indice do disco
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

  // Beta 120: teclado nos tabuleiros de Estudos (puzzle e gambito).
  // O cursor é só uma casa guardada; o destaque visual aparece apenas
  // com :focus-visible (CSS), então toque/mouse não poluem a tela.
  function studyOrientation() {
    return currentPuzzle && currentPuzzle.fen.split(' ')[1] === 'b' ? 'black' : 'white';
  }
  function gambitOrientation() {
    return currentGambit && currentGambit.side === 'black' ? 'black' : 'white';
  }
  function defaultCursor(orientation) { return orientation === 'black' ? 'e7' : 'e2'; }
  function squareEl(boardId, square) {
    return document.querySelector('#' + boardId + ' [data-square="' + square + '"]');
  }
  function paintCursor(boardId, square) {
    document.querySelectorAll('#' + boardId + ' .study-kb-cursor').forEach(function (el) {
      el.classList.remove('study-kb-cursor');
    });
    var el = square && squareEl(boardId, square);
    if (el) el.classList.add('study-kb-cursor');
  }
  function paintSelection(boardId, square) {
    document.querySelectorAll('#' + boardId + ' .study-selected').forEach(function (el) {
      el.classList.remove('study-selected');
    });
    var el = square && squareEl(boardId, square);
    if (el) el.classList.add('study-selected');
  }
  // Descrição falada da casa (aria-live): casa + peça/cor ou casa vazia.
  function describeSquare(game, square) {
    var t = text();
    var piece = game && game.get(square);
    if (!piece) return square + ', ' + t.emptySquare;
    return square + ', ' + (t.pieces[piece.type] || piece.type) +
      ' (' + (piece.color === 'w' ? t.white : t.black) + ')';
  }
  function announce(statusId, message) {
    var el = $(statusId);
    if (el) el.textContent = message;
  }
  // aria-label traduzido dos dois tabuleiros (troca de idioma incluída).
  function updateBoardLabels() {
    var t = text();
    var study = $('study-board');
    if (study) study.setAttribute('aria-label', t.boardLabel);
    var gambit = $('gambit-board');
    if (gambit) gambit.setAttribute('aria-label', t.gambitBoardLabel);
  }
  // Move o cursor com as setas respeitando a orientação do tabuleiro:
  // direita/cima são visuais, então de pretas o arquivo/rank invertem.
  function moveCursor(square, key, orientation) {
    var file = square.charCodeAt(0) - 97;
    var rank = Number(square[1]) - 1;
    var sign = orientation === 'black' ? -1 : 1;
    if (key === 'ArrowRight') file += sign;
    else if (key === 'ArrowLeft') file -= sign;
    else if (key === 'ArrowUp') rank += sign;
    else if (key === 'ArrowDown') rank -= sign;
    file = Math.max(0, Math.min(7, file));
    rank = Math.max(0, Math.min(7, rank));
    return 'abcdefgh'[file] + (rank + 1);
  }
  function onStudyKeyDown(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (!studyCursor) studyCursor = defaultCursor(studyOrientation());
    if (event.key.indexOf('Arrow') === 0) {
      event.preventDefault();  // seta não rola a página com o tabuleiro focado
      studyCursor = moveCursor(studyCursor, event.key, studyOrientation());
      paintCursor('study-board', studyCursor);
      announce('study-status', describeSquare(studyGame, studyCursor));
    } else if (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar') {
      event.preventDefault();
      selectSquare(studyCursor);  // mesma lógica do clique
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (selectedSquare) { clearSelection(); announce('study-status', text().selectionCleared); }
    }
  }
  function onGambitKeyDown(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (!gambitCursor) gambitCursor = defaultCursor(gambitOrientation());
    if (event.key.indexOf('Arrow') === 0) {
      event.preventDefault();
      gambitCursor = moveCursor(gambitCursor, event.key, gambitOrientation());
      paintCursor('gambit-board', gambitCursor);
      announce('gambit-status', describeSquare(gambitGame, gambitCursor));
    } else if (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar') {
      event.preventDefault();
      selectGambitSquare(gambitCursor);  // mesma lógica do clique
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (gambitSelected) {
        gambitSelected = null;
        paintSelection('gambit-board', null);
        announce('gambit-status', text().selectionCleared);
      }
    }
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

  // Beta 142 (300#287): reaproveita o Chessboard entre puzzles/
  // exercicios quando orientacao e skin sao as mesmas (so troca a
  // posicao); orientacao ou skin diferente recria, como antes.
  function boardKey(orientation) {
    var sample = '';
    try { sample = typeof window.pieceSrc === 'function' ? String(window.pieceSrc('wQ')) : ''; } catch (e) { sample = ''; }
    return orientation + '|' + sample;
  }

  function renderPuzzle() {
    loadState();
    var list = puzzlesFor(currentTheme);
    if (!list.length) return;
    var index = safeIndex(state.indexByTheme[currentTheme]);
    index = ((index % list.length) + list.length) % list.length;
    if (dailyOverrideId) {
      var dailyIndex = list.findIndex(function (item) { return item.id === dailyOverrideId; });
      if (dailyIndex >= 0) index = dailyIndex;  // mostra o do dia, sem gravar no índice do tema
    } else {
      index = firstUnsolvedIndex(list, index, state.solved);  // Beta 295
      state.indexByTheme[currentTheme] = index;
    }
    currentPuzzle = list[index];
    studyGame = new Chess(currentPuzzle.fen);
    studyStep = 0;
    selectedSquare = null;
    puzzleActive = true;
    studyBusy = false;  // Beta 120: puzzle novo nunca nasce travado
    studyCursor = defaultCursor(studyOrientation());
    updateBoardLabels();
    cancelStudyTimer('reply');
    hideArrow();

    var t = text();
    var side = currentPuzzle.fen.split(' ')[1] === 'b' ? t.black : t.white;
    $('study-puzzle-title').textContent = t.themes[currentTheme]  /* Beta 141: titulo sem glifo */ + ' · ' + (index + 1) + '/' + list.length;
    $('study-prompt').textContent = t.prompts[currentTheme] + ' ' + t.yourTurn + ': ' + side + '.';
    $('study-progress').textContent = solvedCount(currentTheme) + '/' + list.length + ' ✓';
    $('study-status').textContent = state.solved[currentPuzzle.id] ? '✓ ' + t.solved : '';
    $('study-menu-button').textContent = t.menu;
    var _smt = $('study-menu-top'); if (_smt) _smt.textContent = t.menu;  // Beta 290
    $('study-next-button').textContent = t.next;
    $('study-solution-button').textContent = '' + t.solution;
    renderTimer();

    var orientationName = side === t.black ? 'black' : 'white';
    var studyKey = boardKey(orientationName);
    if (studyBoard && studyBoardKey === studyKey) {
      studyBoard.position(currentPuzzle.fen, false);  // Beta 142 (300#287)
    } else {
      if (studyBoard && studyBoard.destroy) studyBoard.destroy();
      studyBoard = Chessboard('study-board', {
        position: currentPuzzle.fen,
        draggable: false,
        orientation: orientationName,
        pieceTheme: typeof window.pieceSrc === 'function' ? window.pieceSrc : function (piece) { return '/static/pieces/' + piece + '.svg'; }
      });
      studyBoardKey = studyKey;
    }
    paintCursor('study-board', studyCursor);
    paintSelection('study-board', null);  // Beta 142: tabuleiro reaproveitado nao herda selecao
    setTimeout(function () { if (studyBoard) { studyBoard.resize(); paintCursor('study-board', studyCursor); } }, 60);
    if (state.revealed[currentPuzzle.id] && !state.solved[currentPuzzle.id]) drawArrow(currentPuzzle.moves[0]);
    saveState();
    startTimer();
  }

  // Fecha o puzzle. Se o aluno revelou a resposta antes, ele conta como revisado e NÃO entra no progresso.
  function completePuzzle() {
    var revealed = !!state.revealed[currentPuzzle.id];
    if (!revealed) state.solved[currentPuzzle.id] = true;
    pauseTimer();
    puzzleActive = false;
    studyBusy = false;  // Beta 120
    $('study-status').textContent = revealed ? '↺ ' + gambitText().reviewed : '✓ ' + text().solved + ' ' + formatTime(currentElapsed());
    $('study-progress').textContent = solvedCount(currentTheme) + '/' + puzzlesFor(currentTheme).length + ' ✓';
    saveState();
    if (!revealed) syncStudyProgress(true);
  }

  function applyMove(uci) {
    var move = studyGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    if (move && studyBoard) studyBoard.position(studyGame.fen(), false);
    return move;
  }


  // Beta 142 (300#290): promocao nos Estudos nao e mais sempre dama.
  // Ha puzzles cuja resposta e subpromocao (ex.: a7a8n/h7h8n) e sem
  // escolha eles eram impossiveis de acertar. Seletor proprio, com
  // SVG da skin/cor, Esc cancela e o foco volta para onde estava.
  var promotionPending = null;
  function isPromotionMove(game, from, to) {
    if (!game || (to[1] !== '8' && to[1] !== '1')) return false;
    var piece = game.get(from);
    if (!piece || piece.type !== 'p') return false;
    return game.moves({ square: from, verbose: true }).some(function (move) {
      return move.to === to && !!move.promotion;
    });
  }
  function askPromotion(color, callback) {
    if (promotionPending) { callback(null); return; }
    var t = promotionText();
    var previousFocus = document.activeElement;
    var overlay = document.createElement('div');
    overlay.className = 'study-promotion-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-label', t.title);
    var card = document.createElement('div');
    card.className = 'study-promotion-card';
    var heading = document.createElement('p');
    heading.className = 'study-promotion-title';
    heading.textContent = t.choose;
    card.appendChild(heading);
    var row = document.createElement('div');
    row.className = 'study-promotion-row';
    var buttons = [];
    function finish(piece) {
      if (!promotionPending) return;
      promotionPending = null;
      overlay.remove();
      if (previousFocus && previousFocus.focus) {
        try { previousFocus.focus({ preventScroll: true }); } catch (e) { /* foco antigo sumiu */ }
      }
      callback(piece);
    }
    ['q', 'r', 'b', 'n'].forEach(function (piece) {
      var button = document.createElement('button');
      button.type = 'button';
      button.className = 'study-promotion-piece';
      var img = document.createElement('img');
      var code = (color === 'b' ? 'b' : 'w') + piece.toUpperCase();
      img.src = typeof window.pieceSrc === 'function' ? window.pieceSrc(code) : '/static/pieces/' + code + '.svg';
      img.alt = '';
      img.setAttribute('aria-hidden', 'true');
      var label = document.createElement('span');
      label.textContent = text().pieces[piece];
      button.appendChild(img);
      button.appendChild(label);
      button.addEventListener('click', function () { finish(piece); });
      buttons.push(button);
      row.appendChild(button);
    });
    card.appendChild(row);
    var cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'study-promotion-cancel';
    cancel.textContent = t.cancel;
    cancel.addEventListener('click', function () { finish(null); });
    buttons.push(cancel);
    card.appendChild(cancel);
    overlay.appendChild(card);
    overlay.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') { event.preventDefault(); finish(null); }
      else if (event.key === 'Tab') {
        // Trap simples: Tab circula so entre as pecas e o Cancelar.
        var index = buttons.indexOf(document.activeElement);
        event.preventDefault();
        var next = event.shiftKey
          ? buttons[(index <= 0 ? buttons.length : index) - 1]
          : buttons[(index + 1) % buttons.length];
        next.focus();
      }
    });
    overlay.addEventListener('click', function (event) {
      if (event.target === overlay) finish(null);
    });
    promotionPending = overlay;
    document.body.appendChild(overlay);
    buttons[0].focus();
  }

  function tryMove(from, to, promotion) {
    if (!puzzleActive || !currentPuzzle || studyBusy) return;  // Beta 120: janela da resposta
    // Beta 142 (300#290): peao na ultima fileira pergunta a peca.
    if (!promotion && isPromotionMove(studyGame, from, to)) {
      askPromotion(studyGame.turn(), function (piece) {
        if (piece) tryMove(from, to, piece);
        else { selectedSquare = from; paintSelection('study-board', from); }
      });
      return;
    }
    var expected = currentPuzzle.moves[studyStep];
    var uci = from + to + (promotion || '');
    var promotionUci = promotion ? uci : uci + 'q';
    var accepted = studyStep === 0 && (currentPuzzle.accepts || []).some(function (item) {
      return item === uci || item === promotionUci;
    });
    if (uci !== expected && promotionUci !== expected && !accepted) {
      state.attemptsById[currentPuzzle.id] = safeAttempts(state.attemptsById[currentPuzzle.id]) + 1;  // Beta 120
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
    // Beta 120: trava ANTES do timer; sem isso um clique/tecla na janela
    // de 450 ms jogava contra a posição velha e contava erro/solução.
    studyBusy = true;
    scheduleStudyTimer('reply', function () {
      applyMove(reply);
      studyBusy = false;
      if (state.revealed[currentPuzzle.id]) drawArrow(currentPuzzle.moves[studyStep]);
    }, 450);
  }

  // Beta 120: seleção de casa compartilhada por clique e teclado.
  function selectSquare(square) {
    if (!puzzleActive || !studyGame || studyBusy) return;
    if (!selectedSquare) {
      var piece = studyGame.get(square);
      if (piece && piece.color === studyGame.turn()) {
        selectedSquare = square;
        paintSelection('study-board', square);
        announce('study-status', text().selected + ' ' + describeSquare(studyGame, square));
      }
      return;
    }
    if (square === selectedSquare) {
      clearSelection();
      announce('study-status', text().selectionCleared);
      return;
    }
    // Beta 97: tocar em outra peça própria troca a seleção, não conta erro.
    var targetPiece = studyGame.get(square);
    if (targetPiece && targetPiece.color === studyGame.turn()) {
      selectedSquare = square;
      paintSelection('study-board', square);
      announce('study-status', text().selected + ' ' + describeSquare(studyGame, square));
      return;
    }
    var from = selectedSquare;
    clearSelection();
    tryMove(from, square);
  }
  function onBoardClick(event) {
    var el = event.target.closest('#study-board [data-square]');
    if (!el) return;
    studyCursor = el.dataset.square;  // clique também ancora o cursor
    paintCursor('study-board', studyCursor);
    selectSquare(el.dataset.square);
  }

  function nextPuzzle() {
    loadState();
    pauseTimer();
    studyBusy = false;  // Beta 120
    cancelStudyTimer('reply');
    var list = puzzlesFor(currentTheme);
    if (!list.length) { dailyOverrideId = null; return; }
    var savedIndex = safeIndex(state.indexByTheme[currentTheme]) % list.length;
    if (dailyOverrideId) {
      // Beta 120: vindo do puzzle do dia, Próximo volta ao problema do
      // 'continuar' salvo (antes pulava um). Só avança se o do dia for
      // justamente o índice salvo, para não repetir o mesmo problema.
      var dailyIndex = list.findIndex(function (item) { return item.id === dailyOverrideId; });
      dailyOverrideId = null;
      state.indexByTheme[currentTheme] = dailyIndex === savedIndex
        ? (savedIndex + 1) % list.length : savedIndex;
    } else {
      state.indexByTheme[currentTheme] = (savedIndex + 1) % list.length;
    }
    state.indexByTheme[currentTheme] = firstUnsolvedIndex(
      list, state.indexByTheme[currentTheme], state.solved);  // Beta 295
    saveState(true);  // Ciclo 7: navegacao explicita
    renderPuzzle();
  }

  function showSolution() {
    if (!currentPuzzle || !studyGame || studyBusy) return;  // Beta 120: não revela no meio da resposta
    var expected0 = currentPuzzle.moves[studyStep];
    if (!expected0) return;  // Beta 95: passo inválido não quebra nem marca revelado
    if (!state.solved[currentPuzzle.id]) state.revealed[currentPuzzle.id] = true;  // já resolvido não vira 'revelado'
    saveState();
    var expected = currentPuzzle.moves[studyStep];
    drawArrow(expected);
    var probe = new Chess(studyGame.fen());
    var move = probe.move({ from: expected.slice(0, 2), to: expected.slice(2, 4), promotion: expected[4] || 'q' });
    $('study-status').textContent = '' + (move ? sanLocalized(move.san) : expected);
  }

  function gambitText() { var lg = appState().language; return GAMBIT_TEXT[lg] || GAMBIT_TEXT.pt; }  // Beta 243: fatia 4 dos +4 idiomas (Estudos completo nos +4, sem fallback en)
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
  // Beta 119 (300#286): totais vem dos dados, nao de 50/500 fixos —
  // se um gambito ganhar exercicios, progresso e navegacao acompanham.
  function exerciseTotal(gambit) { return (gambit && gambit.exercises.length) || 1; }
  function gambitExerciseTotal() {
    return gambits().reduce(function (sum, g) { return sum + g.exercises.length; }, 0) || 1;
  }
  // Nome da variante no idioma atual (Beta 119: names nos 7 idiomas;
  // variant.name segue sendo a chave que liga exercicio e variante).
  function variantName(variant) {
    return sanTextLocalized(
      (variant && variant.names && localized(variant.names)) ||
      (variant && variant.name) || '');
  }
  function exerciseVariantName(exercise) {
    var variant = currentGambit.variants.filter(function (v) { return v.name === exercise.variant; })[0];
    return variant ? variantName(variant) : exercise.variant;
  }
  function gambitSolvedTotal() {
    loadState();
    return gambits().reduce(function (sum, g) { return sum + gambitSolvedCount(g); }, 0);
  }
  // Beta 348: a lição é da LINHA atual (principal ou variante), não só
  // do gambito. Clicar numa variante/armadilha ensina a linha lance a
  // lance até a posição do 1º exercício dela (armadilha: até o mate);
  // exercício direto só pelo botão Exercícios, escolha explícita.
  function mainLine() {
    return { variantIndex: -1, title: gambitName(currentGambit),
      idea: currentGambit.idea, plan: currentGambit.plan,
      recognition: null, lesson: currentGambit.lesson,
      notes: currentGambit.notes,
      replyNotes: currentGambit.reply_notes || null,
      teachUntil: currentGambit.lesson.length,
      trap: false, trapAvoid: false };
  }
  function variantLine(index) {
    var variant = currentGambit.variants[index];
    if (!variant || !variant.lesson || !variant.lesson.length) return mainLine();
    return { variantIndex: index, title: variantName(variant),
      idea: variant.idea, plan: variant.plan || currentGambit.plan,
      recognition: variant.recognition || null,
      lesson: variant.lesson, notes: variant.notes || null,
      replyNotes: variant.reply_notes || null,
      teachUntil: Math.min(variant.teach_until || variant.lesson.length,
        variant.lesson.length),
      trap: !!variant.trap, trapAvoid: !!variant.trap_avoid };
  }
  function lineTitle() {
    return currentLine ? currentLine.title : gambitName(currentGambit);
  }
  function variantIndexOfExercise(index) {
    for (var i = 0; i < currentGambit.variants.length; i++) {
      var start = currentGambit.variants[i].first_exercise;
      if (index >= start && index < start + 5) return i;
    }
    return -1;
  }
  function exerciseBlock(index) {
    var variantIndex = variantIndexOfExercise(index);
    var start = variantIndex >= 0
      ? currentGambit.variants[variantIndex].first_exercise
      : Math.floor(index / 5) * 5;
    return { variantIndex: variantIndex, start: start,
      end: Math.min(start + 5, exerciseTotal(currentGambit)) };
  }
  function variantSolvedCount(variant) {
    return currentGambit.exercises
      .slice(variant.first_exercise, variant.first_exercise + 5)
      .filter(function (e) { return state.gambitSolved[e.id]; }).length;
  }
  function variantSeenKey(index) { return currentGambit.id + ':' + index; }
  // ---- Beta 349: trilha sequencial (S1-S7) ----
  function fillText(tpl, values) {
    var out = String(tpl || '');
    Object.keys(values || {}).forEach(function (key) {
      out = out.split('{' + key + '}').join(values[key]);
    });
    return out;
  }
  // Status com tipo visual honesto (S27): erro nunca verde.
  function setGambitStatus(textValue, kind) {
    var el = $('gambit-status');
    if (!el) return;
    el.textContent = textValue || '';
    el.classList.remove('gambit-status-ok', 'gambit-status-erro',
      'gambit-status-info');
    el.classList.add('gambit-status-' + (kind || 'info'));
  }
  function variantRepeated(index) {
    return !!(state.gambitVariantRepeated &&
      state.gambitVariantRepeated[variantSeenKey(index)]);
  }
  function variantSeen(index) {
    return !!(state.gambitVariantLessonDone &&
      state.gambitVariantLessonDone[variantSeenKey(index)]);
  }
  // Migração S5 (volta 2, J1-5): a inferência "bloco com resolvidos
  // => repetida" vale SÓ para estado antigo, uma única vez por
  // gambito (flag gravada na 1ª abertura). Progresso novo via atalho
  // nunca gera "Repetida": o selo só nasce no fim do repetir.
  function migrateVariantStates() {
    if (!currentGambit) return;
    if (!state.gambitVariantRepeated) state.gambitVariantRepeated = {};
    if (!state.gambitRepeatedMigration) {
      state.gambitRepeatedMigration = {};
    }
    if (state.gambitRepeatedMigration[currentGambit.id]) return;
    state.gambitRepeatedMigration[currentGambit.id] = true;
    currentGambit.variants.forEach(function (variant, index) {
      if (variantSolvedCount(variant) > 0 &&
          !variantRepeated(index)) {
        state.gambitVariantRepeated[variantSeenKey(index)] = true;
        state.gambitVariantLessonDone[variantSeenKey(index)] = true;
      }
    });
    saveState();
  }
  function blockState(block) {
    var solved = 0;
    var skipped = 0;
    var firstPending = -1;
    for (var i = block.start; i < block.end; i++) {
      var exercise = currentGambit.exercises[i];
      if (state.gambitSolved[exercise.id]) solved += 1;
      else {
        if (firstPending < 0) firstPending = i;
        if (state.gambitSkipped && state.gambitSkipped[exercise.id]) {
          skipped += 1;
        }
      }
    }
    return { solved: solved, skipped: skipped,
      complete: solved >= block.end - block.start,
      firstPending: firstPending };
  }
  function variantBlock(index) {
    return exerciseBlock(currentGambit.variants[index].first_exercise);
  }
  // Próximo passo da trilha a partir de uma variante (inclusive ela):
  // lição se não repetida e bloco não iniciado; senão exercício pendente.
  function trailFromVariant(fromIndex) {
    migrateVariantStates();
    for (var i = Math.max(0, fromIndex);
         i < currentGambit.variants.length; i++) {
      var block = variantBlock(i);
      var info = blockState(block);
      if (info.complete) continue;
      if (!variantRepeated(i)) {
        return { type: 'variant-lesson', variantIndex: i };
      }
      return { type: 'exercise', variantIndex: i,
        exerciseIndex: info.firstPending };
    }
    // Buraco em variante anterior também fecha antes da conclusão.
    for (var j = 0; j < Math.min(fromIndex, currentGambit.variants.length); j++) {
      var earlier = blockState(variantBlock(j));
      if (!earlier.complete) {
        if (!variantRepeated(j)) {
          return { type: 'variant-lesson', variantIndex: j };
        }
        return { type: 'exercise', variantIndex: j,
          exerciseIndex: earlier.firstPending };
      }
    }
    return { type: 'complete', variantIndex: -1 };
  }
  function saveStage(mode, variantIndex, step, exerciseIndex) {
    if (!currentGambit) return;
    if (!state.gambitStageById) state.gambitStageById = {};
    state.gambitStageById[currentGambit.id] = {
      variantIndex: variantIndex, mode: mode, step: step || 0,
      exerciseIndex: exerciseIndex || 0, review: !!gambitReview,
    };
    saveState(true);
  }
  function groupedGambits() {
    var list = gambits();
    return list.filter(function (g) { return g.side === 'white'; })
      .concat(list.filter(function (g) { return g.side !== 'white'; }));
  }
  function focusGambitTitle() {
    var title = $('gambit-title');
    if (title && title.focus) {
      try { title.focus({ preventScroll: true }); }
      catch (e) { try { title.focus(); } catch (e2) { /* opcional */ } }
    }
  }
  // Glossário inline na 1ª ocorrência (S22, só PT).
  function glossaryPt(value) {
    if (!value || appState().language !== 'pt') return value || '';
    var terms = {
      'cravada': 'cravada (peça que não pode sair sem expor outra)',
      'minoria': 'minoria (ataque com menos peões naquele lado)',
      'fianchetto': 'fianchetto (bispo no canto, na diagonal longa)',
      'ruptura': 'ruptura (avanço de peão que abre o centro)',
      'peão isolado': 'peão isolado (sem peão amigo ao lado para defender)',
    };
    var out = String(value);
    // Volta 2 (J1-7): "tempo" explicado na 1ª ocorrência com sentido
    // de xadrez (não em "ao mesmo tempo").
    out = out.replace(/(ganham|ganha|ganhar|ganhando|com) tempo\b/,
      '$1 tempo (atacar uma peça dele e ele gastar um lance fugindo)');
    out = out.replace(/sem perder tempo\b/,
      'sem perder tempo (sem gastar um lance à toa)');
    Object.keys(terms).forEach(function (term) {
      if (out.indexOf(term) >= 0 && out.indexOf(terms[term]) < 0) {
        out = out.replace(term, terms[term]);
      }
    });
    return out;
  }
  function exerciseHintText(exercise) {
    var hint = exercise.hint && localized(exercise.hint);
    return glossaryPt(sanTextLocalized(hint || localized(exercise.idea)));
  }
  function linePlanText() {
    var plan = (currentLine && currentLine.plan) ||
      (currentGambit && currentGambit.plan);
    return glossaryPt(sanTextLocalized(localized(plan)));
  }
  function lineRecognitionText() {
    if (!currentLine || !currentLine.recognition) return '';
    return glossaryPt(sanTextLocalized(localized(currentLine.recognition)));
  }
  function recapText() {
    var parts = [linePlanText(), lineRecognitionText()]
      .filter(function (part) { return !!part; });
    return parts.join(' ');
  }
  // Beta 351: notação no idioma da interface, função central
  // (capybara-beta.js). Antes só português; agora os 10 idiomas
  // com padrão conhecido, resto em inglês.
  function sanLocalized(san) {
    if (!san) return san;
    if (window.CapybaraNotation) {
      return window.CapybaraNotation.san(san, appState().language);
    }
    // Fallback PT se o script central nao carregou (cache velho):
    // mesmo comportamento de antes da Beta 351, sem quebrar a licao.
    if (appState().language !== 'pt') return san;
    return String(san).replace(/^([KQRBN])/, function (m, p) {
      return { K: 'R', Q: 'D', R: 'T', B: 'B', N: 'C' }[p];
    }).replace(/=([QRBN])/, function (m, p) {
      return '=' + { Q: 'D', R: 'T', B: 'B', N: 'C' }[p];
    });
  }
  // Ideias/notas citam lance em notação inglesa (Qh4, Nf3): traduz
  // só o token de lance, sem tocar no resto da frase.
  function sanTextLocalized(value) {
    if (!value) return value || '';
    if (window.CapybaraNotation) {
      return window.CapybaraNotation.text(value, appState().language);
    }
    if (appState().language !== 'pt') return value;
    return String(value).replace(
      /\b([KQRBN])([a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?[+#]?)/g,
      function (m, p, rest) {
        return { K: 'R', Q: 'D', R: 'T', B: 'B', N: 'C' }[p] + rest;
      });
  }
  function localizedIdea(obj) { return glossaryPt(sanTextLocalized(localized(obj))); }
  function moveOf(game, uci) {
    if (!game || !uci) return null;
    var probe = new Chess(game.fen());
    return probe.move({ from: uci.slice(0, 2), to: uci.slice(2, 4),
      promotion: uci[4] || 'q' });
  }
  function sanOf(game, uci) {
    var move = moveOf(game, uci);
    return move ? sanLocalized(move.san) : uci;
  }
  // Legenda curta e honesta do lance, a partir do próprio lance (captura,
  // xeque, roque, desenvolvimento, centro). Nota autoral, quando existe,
  // entra no lugar dela na lição principal.
  function autoCaption(move, isPlayer) {
    if (!move) return '';
    var gt = gambitText();
    var pieces = text().pieces;
    function fill(tpl) {
      return tpl.replace('{piece}', pieces[move.piece] || move.piece)
        .replace('{captured}', pieces[move.captured] || '')
        .replace('{square}', move.to);
    }
    if (/#$/.test(move.san)) return isPlayer ? gt.capMate : gt.capMateAgainst;
    if (move.flags.indexOf('k') >= 0 || move.flags.indexOf('q') >= 0) {
      return gt.capCastle;
    }
    if (move.promotion) return fill(gt.capPromotion);
    var check = /\+$/.test(move.san);
    if (move.captured && check) return fill(gt.capCaptureCheck);
    if (move.captured) return fill(gt.capCapture);
    if (check) return gt.capCheck;
    if (move.piece === 'p') {
      return fill(['d4', 'e4', 'd5', 'e5'].indexOf(move.to) >= 0
        ? gt.capCenter : gt.capAdvance);
    }
    if ((move.piece === 'n' || move.piece === 'b') &&
        (move.from[1] === '1' || move.from[1] === '8')) {
      return fill(gt.capDevelop);
    }
    return fill(gt.capPiece);
  }
  function sentence(value) {
    return /[.!?…]$/.test(value) ? value : value + '.';
  }
  // Índices dos lances de quem joga o gambito dentro do trecho ensinado.
  function playerPlies() {
    if (!currentLine) return [];
    var first = currentGambit.side === 'black' ? 1 : 0;
    var plies = [];
    for (var i = first; i < currentLine.teachUntil; i += 2) plies.push(i);
    return plies;
  }
  // Reconstrói o tabuleiro até o lance indicado da linha ensinada
  // (resposta do adversário incluída, sem passar de teachUntil).
  function lessonGameAfter(playerCount) {
    var game = new Chess();
    var plies = playerPlies();
    if (!plies.length) return game;
    var lastPly = playerCount <= 0 ? plies[0] - 1
      : Math.min(plies[playerCount - 1] + 1, currentLine.teachUntil - 1);
    for (var i = 0; i <= lastPly && i < currentLine.lesson.length; i++) {
      var uci = currentLine.lesson[i];
      game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    }
    return game;
  }
  // Legenda do passo da lição: "Lance 3/6: Cf3 — ..." e, se já jogada,
  // a meia-frase da resposta do adversário (nada acontece em silêncio).
  function lessonCaption(stepIndex, includeReply) {
    var plies = playerPlies();
    var ply = plies[stepIndex];
    var game = new Chess();
    for (var i = 0; i < ply; i++) {
      var before = currentLine.lesson[i];
      game.move({ from: before.slice(0, 2), to: before.slice(2, 4),
        promotion: before[4] || 'q' });
    }
    var uci = currentLine.lesson[ply];
    var move = moveOf(game, uci);
    var notes = (currentLine.notes &&
      (currentLine.notes[appState().language] || currentLine.notes.en)) || [];
    var note = notes[stepIndex]
      ? glossaryPt(sanTextLocalized(notes[stepIndex]))
      : autoCaption(move, true);
    var caption = gambitText().move + ' ' + (stepIndex + 1) + '/' +
      plies.length + ': ' + (move ? sanLocalized(move.san) : uci) +
      ' — ' + sentence(note);
    var reply = currentLine.lesson[ply + 1];
    if (includeReply && reply && ply + 1 < currentLine.teachUntil) {
      game.move({ from: uci.slice(0, 2), to: uci.slice(2, 4),
        promotion: uci[4] || 'q' });
      var replyMove = moveOf(game, reply);
      if (replyMove) {
        var replyNotes = (currentLine.replyNotes &&
          (currentLine.replyNotes[appState().language] ||
           currentLine.replyNotes.en)) || [];
        var replyNote = replyNotes[stepIndex]
          ? glossaryPt(sanTextLocalized(replyNotes[stepIndex]))
          : autoCaption(replyMove, false);
        caption += ' ' + gambitText().opponentReply + ' ' +
          sanLocalized(replyMove.san) + ' — ' + sentence(replyNote);
      }
    }
    return caption;
  }
  function lessonIntro() {
    // S13: plano em palavras (sem notação) + sinal de reconhecimento;
    // a ideia com notação fica no card e entra durante os lances.
    var intro = [linePlanText(), lineRecognitionText(),
      gambitText().watch].filter(function (part) { return !!part; })
      .join(' ');
    // Gambito de pretas: o tabuleiro já abre após o 1º lance branco;
    // dizer qual foi, em vez de ele aparecer sem explicação.
    if (currentGambit.side === 'black' && currentLine.lesson[0]) {
      intro += ' ' + gambitText().opponentStarts.replace(
        '{san}', sanOf(new Chess(), currentLine.lesson[0]));
    }
    return intro;
  }
  // Volta 3 (F2): prompt curto sem cortar a 320px — nome sem o
  // parentese (o nome inteiro segue no card/guia) e cor na forma
  // curta; numero do exercicio e cor sempre visiveis por inteiro.
  function promptName(name) {
    return String(name || '').replace(/\s*\([^)]*\)\s*$/, '');
  }
  function promptSide() {
    return currentGambit.side === 'white'
      ? gambitText().withWhite : gambitText().withBlack;
  }
  function linePrompt() {
    return promptName(lineTitle()) + ' · ' + promptSide();
  }
  // Cria o tabuleiro do gambito orientado para o lado que joga.
  function createGambitBoard() {
    var gambitKey = boardKey(currentGambit.side);
    if (gambitBoard && gambitBoardKey === gambitKey) {
      gambitBoard.position(gambitGame.fen(), false);  // Beta 142 (300#287)
    } else {
      if (gambitBoard && gambitBoard.destroy) gambitBoard.destroy();
      gambitBoard = Chessboard('gambit-board', {
        position: gambitGame.fen(),
        draggable: false,
        orientation: currentGambit.side,
        pieceTheme: typeof window.pieceSrc === 'function' ? window.pieceSrc : function (piece) { return '/static/pieces/' + piece + '.svg'; }
      });
      gambitBoardKey = gambitKey;
    }
    if (!gambitCursor) gambitCursor = defaultCursor(gambitOrientation());
    updateBoardLabels();
    paintCursor('gambit-board', gambitCursor);
    paintSelection('gambit-board', gambitSelected);
    setTimeout(function () {
      if (gambitBoard) {
        gambitBoard.resize();
        paintCursor('gambit-board', gambitCursor);
        paintSelection('gambit-board', gambitSelected);
      }
    }, 60);
  }
  // Desenha a seta do lance respeitando a orientação do tabuleiro.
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
  // Destino do botão principal em cada estado (S3): o rótulo sempre
  // nomeia para onde o toque leva; nunca "Próximo" sozinho no fim de
  // bloco, nunca revisão silenciosa.
  function primaryDestination() {
    var gt = gambitText();
    var total = playerPlies().length;
    if (gambitMode === 'warn') return { label: gt.learnNow };
    if (gambitMode === 'complete') {
      var grouped = groupedGambits();
      var at = grouped.indexOf(currentGambit);
      var next = at >= 0 ? grouped[at + 1] : null;
      return { label: next
        ? fillText(gt.nextGambit, { name: gambitName(next) }) : gt.back,
        nextGambit: next || null };
    }
    if (gambitMode === 'lesson') {
      return { label: lessonStep >= total ? gt.repeat : gt.nextMove };
    }
    if (gambitMode === 'repeat') {
      if (currentLine && currentLine.variantIndex >= 0) {
        return { label: gt.goLineExercises };
      }
      var trail = trailFromVariant(0);
      if (trail.type === 'variant-lesson') {
        return { label: fillText(gt.nextLesson, {
          name: variantName(currentGambit.variants[trail.variantIndex]) }),
          trail: trail };
      }
      if (trail.type === 'complete') {
        return { label: gt.completeGambit, trail: trail };
      }
      return { label: gt.goExercises, trail: trail };
    }
    // Exercício
    if (gambitReview) return { label: gt.reviewNext };
    var index = safeIndex(state.gambitIndexById[currentGambit.id]);
    var block = exerciseBlock(index);
    var exercise = currentGambit.exercises[index];
    var done = exerciseDone || state.gambitSolved[exercise.id] ||
      state.gambitRevealed[exercise.id];
    if (!done) return { label: gt.skipExercise };
    var info = blockState(block);
    if (info.complete) {
      var after = trailFromVariant(block.variantIndex + 1);
      if (after.type === 'complete') return { label: gt.completeGambit };
      if (after.type === 'variant-lesson') {
        return { label: fillText(gt.nextLesson, {
          name: variantName(currentGambit.variants[after.variantIndex]) }) };
      }
      var pendingBlock = variantBlock(after.variantIndex);
      return { label: fillText(gt.pendingExercise, {
        n: after.exerciseIndex - pendingBlock.start + 1 }) };
    }
    for (var i = index + 1; i < block.end; i++) {
      if (!state.gambitSolved[currentGambit.exercises[i].id]) {
        return { label: gt.nextExercise };
      }
    }
    return { label: fillText(gt.pendingExercise, {
      n: info.firstPending - block.start + 1 }) };
  }
  function secondaryAction() {
    var gt = gambitText();
    if (gambitMode === 'warn') {
      return { label: gt.exerciseAnyway, action: 'exercise-anyway' };
    }
    if (gambitMode === 'lesson' && gambitReturn) {
      // Volta 4 (F1): visível curto (<=2 linhas a 320px), destino
      // completo no aria-label/title.
      return { label: gambitReturn.mode === 'exercise'
          ? fillText(gt.backExerciseShort,
              { n: gambitReturn.exerciseInBlock })
          : fillText(gt.backRepeatShort, { n: gambitReturn.step }),
        full: gambitReturn.mode === 'exercise'
          ? fillText(gt.backToExercise,
              { n: gambitReturn.exerciseInBlock })
          : fillText(gt.backToRepeat, { n: gambitReturn.step }),
        action: 'return' };
    }
    if (gambitMode === 'exercise' && !gambitReview) {
      var index = safeIndex(state.gambitIndexById[currentGambit.id]);
      var block = exerciseBlock(index);
      if (blockState(block).complete && exerciseDone) {
        return { label: gt.reviewBlockShort, full: gt.reviewBlock,
          action: 'review-block' };
      }
    }
    if (gambitShowRestart && gambitMode !== 'complete') {
      return { label: gt.restartShort, full: gt.restart,
        action: 'restart' };
    }
    return null;
  }
  // Guia expansível SÓ quando o clamp corta de verdade (volta 3,
  // F6/S27): mede scrollHeight > clientHeight do texto clampado e
  // só então liga tabindex/role=button/aria-expanded/dica. Texto
  // curto não é focável nem anuncia expansão. Reavalia ao trocar o
  // texto (MutationObserver), de idioma e em resize/rotação.
  function guideClamped() {
    var text = $('gambit-guide-text');
    if (!text || !text.clientHeight) return false;
    return text.scrollHeight > text.clientHeight + 1;
  }
  function updateGuideToggle() {
    var guide = $('gambit-guide');
    if (!guide) return;
    var expanded = guide.classList.contains('gambit-guide-expanded');
    var expandable;
    if (expanded) {
      // Mede sem o expandido para saber se ainda há clamp; se o
      // texto/idioma encurtou, recolhe e deixa de ser botão.
      guide.classList.remove('gambit-guide-expanded');
      expandable = guideClamped();
      if (expandable) guide.classList.add('gambit-guide-expanded');
      else expanded = false;
    } else {
      expandable = guideClamped();
    }
    guide.classList.toggle('gambit-guide-expandable', expandable);
    var more = $('gambit-guide-more');
    if (expandable) {
      guide.setAttribute('tabindex', '0');
      guide.setAttribute('role', 'button');
      guide.setAttribute('aria-expanded', expanded ? 'true' : 'false');
      guide.setAttribute('aria-controls', 'gambit-guide-text');
      if (more) {
        more.textContent = (expanded ? gambitText().guideLess
          : gambitText().guideMore) + (expanded ? ' ⌃' : ' ⌄');
      }
    } else {
      guide.removeAttribute('tabindex');
      guide.removeAttribute('role');
      guide.removeAttribute('aria-expanded');
      guide.removeAttribute('aria-controls');
      if (more) more.textContent = '';
    }
  }
  function toggleGuide() {
    var guide = $('gambit-guide');
    if (!guide || !guide.classList.contains('gambit-guide-expandable')) {
      return;
    }
    guide.classList.toggle('gambit-guide-expanded');
    updateGuideToggle();
  }
  // Desabilitado visível sempre com motivo específico (volta 3):
  // title + aria-label nomeando o porquê; habilitado limpa os dois.
  // Volta 4 (F1): rótulo visível curto, destino completo guardado
  // em dataset.fullLabel p/ aria-label (e p/ o motivo, se
  // desabilitado). Sem aria-describedby p/ status: o motivo não
  // mora lá, apontar p/ ele era enganoso.
  function setBarLabel(el, short, full) {
    if (!el) return;
    el.textContent = short;
    el.dataset.fullLabel = full || short;
  }
  function setDisabledReason(el, disabled, reason) {
    if (!el) return;
    el.disabled = !!disabled;
    var base = el.dataset.fullLabel || el.textContent || '';
    if (disabled && reason) {
      el.title = reason;
      el.setAttribute('aria-label', base + ' — ' + reason);
    } else {
      el.title = '';
      if (base && base !== el.textContent) {
        el.setAttribute('aria-label', base);
      } else {
        el.removeAttribute('aria-label');
      }
    }
    el.removeAttribute('aria-describedby');
  }
  function renderGambitHeader() {
    var gt = gambitText();
    migrateVariantStates();
    $('gambit-title').textContent = gambitName(currentGambit);
    $('gambit-progress').textContent = fillText(gt.exercisesOf, {
      n: gambitSolvedCount(currentGambit),
      total: exerciseTotal(currentGambit) }) + ' · ' +
      fillText(gt.ecoCode, { eco: currentGambit.eco });
    setBarLabel($('gambit-back-button'), gt.menuShort, gt.studiesMenu);
    var _gbt = $('gambit-back-top'); if (_gbt) _gbt.textContent = gt.back;
    setBarLabel($('gambit-prev-button'), gt.previous, gt.previous);
    var total = playerPlies().length;
    var isVariant = !!(currentLine && currentLine.variantIndex >= 0);
    var stepEl = $('gambit-step');
    var destination = primaryDestination();
    setBarLabel($('gambit-next-button'), destination.label,
      destination.label);
    // Volta 2 (F5): aviso/conclusão sem botão morto/duplicado.
    var hidePrev = gambitMode === 'warn' || gambitMode === 'complete';
    $('gambit-prev-button').classList.toggle('hidden', hidePrev);
    $('gambit-exercises-button').classList.toggle('hidden', hidePrev);
    $('gambit-repeat-button').classList.toggle(
      'hidden', gambitMode === 'warn');
    updateGuideToggle();
    // Volta 3: nenhum desabilitado visível sem motivo (matriz de
    // estados abaixo passa tudo por setDisabledReason).
    setDisabledReason($('gambit-back-button'), false, '');
    setDisabledReason($('gambit-back-top'), false, '');
    if (gambitMode === 'lesson') {
      if (stepEl) {
        stepEl.textContent = lessonStep <= 0 ? gt.intro
          : gt.step + ' ' + lessonStep + '/' + total;
        stepEl.setAttribute('aria-label', stepEl.textContent);
      }
      setDisabledReason($('gambit-prev-button'),
        gambitBusy || lessonStep <= 0,
        lessonStep <= 0 ? gt.prevUnavailableLesson : gt.busyReason);
      setDisabledReason($('gambit-next-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-repeat-button'), gt.repeatShort,
        gt.skipRepeat);
      setDisabledReason($('gambit-repeat-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-exercises-button'), gt.trainShort,
        isVariant ? gt.skipLineExercises : gt.skipExercises);
      setDisabledReason($('gambit-exercises-button'), gambitBusy,
        gt.busyReason);
    } else if (gambitMode === 'repeat') {
      if (stepEl) {
        stepEl.textContent = repeatStep <= 0 ? gt.intro
          : gt.step + ' ' + repeatStep + '/' + total;
        stepEl.setAttribute('aria-label', stepEl.textContent);
      }
      setDisabledReason($('gambit-prev-button'), true,
        gt.prevUnavailableRepeat);
      setDisabledReason($('gambit-next-button'),
        gambitBusy || repeatStep < total,
        repeatStep < total
          ? fillText(gt.repeatToUnlock, { n: total }) : gt.busyReason);
      setBarLabel($('gambit-repeat-button'), gt.lessonShort, gt.lesson);
      setDisabledReason($('gambit-repeat-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-exercises-button'), gt.moveShort,
        gt.showMove);
      setDisabledReason($('gambit-exercises-button'),
        gambitBusy || repeatStep >= total,
        repeatStep >= total ? gt.moveEndReason : gt.busyReason);
    } else if (gambitMode === 'exercise') {
      var index = safeIndex(state.gambitIndexById[currentGambit.id]);
      var block = exerciseBlock(index);
      var info = blockState(block);
      if (stepEl) {
        var dots = '';
        for (var i = block.start; i < block.end; i++) {
          var ex = currentGambit.exercises[i];
          dots += state.gambitSolved[ex.id] ? '●'
            : (state.gambitSkipped && state.gambitSkipped[ex.id] ? '◐' : '○');
          if (i < block.end - 1) dots += ' ';
        }
        stepEl.textContent = dots;
        stepEl.setAttribute('aria-label', fillText(gt.blockProgress, {
          done: info.solved, skipped: info.skipped }));
      }
      var atStart = index <= block.start;
      setDisabledReason($('gambit-prev-button'),
        gambitBusy || (atStart && !gambitReview),
        atStart && !gambitReview
          ? gt.prevUnavailableStart : gt.busyReason);
      setDisabledReason($('gambit-next-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-repeat-button'), gt.lessonShort, gt.lesson);
      setDisabledReason($('gambit-repeat-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-exercises-button'), gt.solShort,
        gt.solutionShort);
      setDisabledReason($('gambit-exercises-button'),
        gambitBusy || exerciseDone,
        exerciseDone ? gt.solutionDoneReason : gt.busyReason);
    } else {
      // complete / warn: sem passo, sem anterior/solução.
      if (stepEl) {
        stepEl.textContent = gambitMode === 'complete'
          ? fillText(gt.exercisesOf, {
              n: gambitSolvedCount(currentGambit),
              total: exerciseTotal(currentGambit) }) : '';
        stepEl.setAttribute('aria-label', stepEl.textContent);
      }
      setDisabledReason($('gambit-prev-button'), true,
        gt.prevUnavailableStart);
      setDisabledReason($('gambit-next-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-repeat-button'),
        gambitMode === 'complete' ? gt.reviewVariantsShort : gt.learnNow,
        gambitMode === 'complete' ? gt.reviewVariants : gt.learnNow);
      setDisabledReason($('gambit-repeat-button'), gambitBusy,
        gt.busyReason);
      setBarLabel($('gambit-exercises-button'), gt.solShort,
        gt.solutionShort);
      setDisabledReason($('gambit-exercises-button'), true,
        gt.solutionDoneReason);
    }
    var secondary = secondaryAction();
    var secondaryEl = $('gambit-secondary-button');
    if (secondaryEl) {
      setBarLabel(secondaryEl, secondary ? secondary.label : '',
        secondary ? (secondary.full || secondary.label) : '');
      setDisabledReason(secondaryEl, !secondary || gambitBusy,
        gt.busyReason);
      secondaryEl.classList.toggle('hidden', !secondary);
      secondaryEl.dataset.action = secondary ? secondary.action : '';
    }
    renderVariants();
  }
  function renderVariants() {
    var wrap = $('gambit-variants');
    if (!wrap || !currentGambit) return;
    var gt = gambitText();
    migrateVariantStates();
    // S26: não reconstruir os cards a cada passo; só quando o estado
    // de algum card muda. Se reconstruir, o foco volta ao mesmo botão.
    var signature = appState().language + '|' + currentGambit.id + '|' +
      (currentLine ? currentLine.variantIndex : 'x') + '|' +
      gambitSolvedCount(currentGambit) + '|' +
      (state.gambitLessonDone[currentGambit.id] ? '1' : '0') + '|' +
      currentGambit.variants.map(function (variant, index) {
        return variantSolvedCount(variant) +
          (variantRepeated(index) ? 'r' : variantSeen(index) ? 's' : '-');
      }).join(',');
    if (signature === variantsSignature && wrap.children.length) return;
    variantsSignature = signature;
    var activeEl = document.activeElement;
    var focusKey = activeEl && activeEl.dataset
      ? activeEl.dataset.focusKey : null;
    wrap.innerHTML = '';
    var label = document.createElement('span');
    label.className = 'w-full text-xs font-bold text-slate-300';
    label.textContent = gt.variants + ':';
    wrap.appendChild(label);
    function card(title, idea, meta, active, learnLabel, exercisesLabel,
                  learnAria, exercisesAria, focusBase, onLearn, onExercises) {
      var el = document.createElement('div');
      el.className = 'gambit-variant-card' +
        (active ? ' gambit-variant-active' : '');
      // Volta 2 (F6): card é contêiner, não botão aninhado; teclado/
      // leitor usam Aprender/Exercícios. Toque no corpo abre a lição.
      if (active) el.setAttribute('aria-current', 'true');
      el.dataset.focusKey = focusBase + ':card';
      var strong = document.createElement('strong');
      strong.textContent = title;
      var small = document.createElement('small');
      small.className = 'gambit-variant-subtitle';
      small.textContent = idea;
      var metaEl = document.createElement('span');
      metaEl.className = 'gambit-variant-meta';
      metaEl.textContent = meta + (active ? ' · ' + gt.youAreHere : '');
      var actions = document.createElement('span');
      actions.className = 'gambit-variant-actions';
      var learn = document.createElement('button');
      learn.type = 'button';
      learn.className = 'gambit-card-btn btn btn-primary';
      learn.textContent = learnLabel;
      learn.setAttribute('aria-label', learnAria);
      learn.dataset.focusKey = focusBase + ':learn';
      learn.addEventListener('click', function (event) {
        event.stopPropagation(); onLearn();
      });
      var exercises = document.createElement('button');
      exercises.type = 'button';
      exercises.className = 'gambit-card-btn btn btn-secondary';
      exercises.textContent = exercisesLabel;
      exercises.setAttribute('aria-label', exercisesAria);
      exercises.dataset.focusKey = focusBase + ':exercises';
      exercises.addEventListener('click', function (event) {
        event.stopPropagation(); onExercises();
      });
      actions.appendChild(learn);
      actions.appendChild(exercises);
      el.appendChild(strong);
      el.appendChild(small);
      el.appendChild(metaEl);
      el.appendChild(actions);
      el.addEventListener('click', onLearn);
      wrap.appendChild(el);
    }
    card(gt.mainLesson + ' — ' + gambitName(currentGambit),
      localizedIdea(currentGambit.idea),
      fillText(gt.exercisesOf, { n: gambitSolvedCount(currentGambit),
        total: exerciseTotal(currentGambit) }) +
        (state.gambitLessonDone[currentGambit.id]
          ? ' · ' + gt.repeated + ' ✓' : ''),
      !!(currentLine && currentLine.variantIndex < 0),
      gt.continueTrail, gt.reviewMainLesson,
      gt.continueTrail + ': ' + gambitName(currentGambit),
      gt.reviewMainLesson, 'main',
      function () { continueTrail(); },
      function () { gambitReturn = null; startLesson(mainLine()); });
    currentGambit.variants.forEach(function (variant, index) {
      var solved = variantSolvedCount(variant);
      var status = variantRepeated(index) ? gt.repeated + ' ✓'
        : variantSeen(index) ? gt.assisted
        : (solved === 0 ? gt.withoutLearning : '');
      card(variantName(variant), localizedIdea(variant.idea),
        fillText(gt.exercisesOf, { n: solved, total: 5 }) +
          (status ? ' · ' + status : ''),
        !!(currentLine && currentLine.variantIndex === index),
        gt.learn, gt.exercises + ' ' + solved + '/5',
        fillText(gt.learnVariant, { name: variantName(variant) }),
        fillText(gt.exercisesVariant, { name: variantName(variant),
          n: solved }),
        'variant-' + index,
        function () {
          gambitReturn = null; gambitReview = false;
          startLesson(variantLine(index));
        },
        function () { startExercises(index); });
    });
    if (focusKey) {
      var restored = null;
      (function walk(node) {
        if (restored || !node) return;
        if (node.dataset && node.dataset.focusKey === focusKey) {
          restored = node; return;
        }
        (node.children || []).forEach(walk);
      })(wrap);
      if (restored && restored.focus) {
        try { restored.focus({ preventScroll: true }); }
        catch (e) { /* foco opcional */ }
      }
    }
  }
  // Lista os 10 gambitos agrupados por cor (S31), com progresso em
  // palavras (S22) e "Continuar: <variante>" quando há etapa salva.
  function showGambits() {
    loadState();
    currentLine = null;
    variantsSignature = '';
    pauseTimer();
    puzzleActive = false;
    cancelStudyTimer('reply');
    cancelStudyTimer('gambit');
    var gt = gambitText();
    $('study-gambits-heading').textContent = gt.title;
    $('study-gambits-back').textContent = gt.studiesMenu;
    var list = $('study-gambit-list');
    list.innerHTML = '';
    [['white', gt.whiteGroup], ['black', gt.blackGroup]]
      .forEach(function (group) {
        var heading = document.createElement('h4');
        heading.className = 'study-gambit-group';
        heading.textContent = group[1];
        list.appendChild(heading);
        groupedGambits().filter(function (gambit) {
          return gambit.side === group[0];
        }).forEach(function (gambit) {
          var button = document.createElement('button');
          button.type = 'button';
          button.className = 'study-gambit-card';
          var stage = state.gambitStageById &&
            state.gambitStageById[gambit.id];
          var stageVariant = stage && gambit.variants[stage.variantIndex];
          var continueText = stage &&
            gambitSolvedCount(gambit) < exerciseTotal(gambit)
            ? fillText(gt.continueAt, {
                name: stageVariant ? variantName(stageVariant)
                  : gt.mainLesson }) : '';
          button.innerHTML = '<span class="study-theme-icon" aria-hidden="true">' + pieceIcon(gambit.side === 'black' ? 'bP' : 'wP') + '</span>' +
            '<strong></strong><small>' + fillText(gt.exercisesOf, {
              n: gambitSolvedCount(gambit),
              total: exerciseTotal(gambit) }) + '</small>' +
            '<small class="gambit-side">' +
            (gambit.side === 'white' ? gt.withWhite : gt.withBlack) +
            (continueText ? ' · ' + continueText : '') + '</small>';
          button.querySelector('strong').textContent = gambitName(gambit);
          button.setAttribute('aria-label', gambitName(gambit) + ', ' +
            fillText(gt.exercisesOf, { n: gambitSolvedCount(gambit),
              total: exerciseTotal(gambit) }) +
            (continueText ? ', ' + continueText : ''));
          button.addEventListener('click', function () {
            openGambit(gambit.id);
          });
          list.appendChild(button);
        });
      });
    $('study-menu-view').classList.add('hidden');
    $('study-puzzle-view').classList.add('hidden');
    $('study-gambit-view').classList.add('hidden');
    $('study-gambits-view').classList.remove('hidden');
  }
  function goTrail(trail) {
    gambitReview = false;
    gambitReturn = null;
    gambitShowRestart = false;
    if (trail.type === 'variant-lesson') {
      startLesson(variantLine(trail.variantIndex));
    } else if (trail.type === 'exercise') {
      startExerciseAt(trail.exerciseIndex);
    } else {
      showComplete();
    }
  }
  function continueTrail() {
    if (gambitSolvedCount(currentGambit) >= exerciseTotal(currentGambit)) {
      showComplete();
      return;
    }
    if (!state.gambitLessonDone[currentGambit.id] &&
        gambitSolvedCount(currentGambit) === 0 &&
        !currentGambit.variants.some(function (variant, index) {
          return variantRepeated(index);
        })) {
      startLesson(mainLine());
      return;
    }
    goTrail(trailFromVariant(0));
  }
  function showComplete() {
    cancelStudyTimer('gambit');
    gambitMode = 'complete';
    gambitBusy = false;
    gambitReview = false;
    gambitReturn = null;
    gambitShowRestart = false;
    if (!currentLine) currentLine = mainLine();
    if (!gambitGame) gambitGame = lessonGameAfter(0);
    hideGambitArrow();
    renderGambitHeader();
    var gt = gambitText();
    $('gambit-guide-text').textContent = gt.gambitComplete + ' ' +
      fillText(gt.gambitCompleteText, {
        total: exerciseTotal(currentGambit),
        plan: localized(currentGambit.plan) });
    $('gambit-prompt').textContent = gambitName(currentGambit) + ' · ' +
      promptSide();
    setGambitStatus('✓ ' + fillText(gt.exercisesOf, {
      n: gambitSolvedCount(currentGambit),
      total: exerciseTotal(currentGambit) }), 'ok');
    createGambitBoard();
    walkCapy();
    saveStage('complete', -1, 0, 0);
    focusGambitTitle();
  }
  // Abre um gambito retomando onde parou (S6): etapa salva válida >
  // próxima pendente da trilha > lição principal (conta nova);
  // 50/50 abre na conclusão (S7), nunca como novo.
  function openGambit(id) {
    loadState();
    currentGambit = gambits().filter(function (g) { return g.id === id; })[0];
    if (!currentGambit) return;
    variantsSignature = '';
    migrateVariantStates();
    $('study-gambits-view').classList.add('hidden');
    $('study-gambit-view').classList.remove('hidden');
    if (gambitSolvedCount(currentGambit) >= exerciseTotal(currentGambit)) {
      currentLine = mainLine();
      gambitGame = null;
      showComplete();
      return;
    }
    var stage = state.gambitStageById &&
      state.gambitStageById[currentGambit.id];
    var stageValid = stage && typeof stage === 'object' &&
      ['lesson', 'repeat', 'exercise'].indexOf(stage.mode) >= 0 &&
      Number.isInteger(stage.variantIndex) &&
      stage.variantIndex >= -1 &&
      stage.variantIndex < currentGambit.variants.length;
    if (stageValid) {
      var line = stage.variantIndex >= 0
        ? variantLine(stage.variantIndex) : mainLine();
      gambitReview = !!stage.review && stage.mode === 'exercise';
      gambitShowRestart = true;
      if (stage.mode === 'lesson') {
        startLesson(line, { step: safeIndex(stage.step) });
      } else if (stage.mode === 'repeat') {
        currentLine = line;
        startRepeat({ step: safeIndex(stage.step) });
      } else {
        var index = safeIndex(stage.exerciseIndex);
        if (index >= exerciseTotal(currentGambit)) {
          continueTrail();
          return;
        }
        // Volta 2 (J1-5): retomar exercício de variante não repetida
        // reabre o aviso do atalho (nunca direto no exercício);
        // "Exercitar mesmo assim" retoma o exercício salvo.
        var resumeBlock = exerciseBlock(index);
        if (!gambitReview && resumeBlock.variantIndex >= 0 &&
            !variantRepeated(resumeBlock.variantIndex) &&
            !blockState(resumeBlock).complete) {
          gambitShowRestart = false;
          showWarn(resumeBlock.variantIndex, index);
          setGambitStatus(fillText(gambitText().continuing, {
            name: line.title,
            stage: gambitText().stageExercise }), 'info');
          renderGambitHeader();
          return;
        }
        startExerciseAt(index);
      }
      var gt = gambitText();
      var stageName = stage.mode === 'lesson' ? gt.stageLesson
        : stage.mode === 'repeat' ? gt.stageRepeat : gt.stageExercise;
      setGambitStatus(fillText(gt.continuing, {
        name: line.title, stage: stageName }), 'info');
      renderGambitHeader();
      return;
    }
    continueTrail();
  }
  // Lição da linha atual: o Camargo mostra os lances um a um, com
  // nota autoral e a resposta do adversário também explicada.
  function startLesson(line, opts) {
    cancelStudyTimer('gambit');
    currentLine = line || currentLine || mainLine();
    gambitMode = 'lesson';
    gambitBusy = false;
    gambitWarnVariant = null;
    gambitWarnExerciseIndex = null;
    solutionStep = 0;
    var total = playerPlies().length;
    lessonStep = Math.min(safeIndex(opts && opts.step), total);
    gambitSelected = null;
    gambitCursor = defaultCursor(gambitOrientation());
    gambitGame = lessonGameAfter(lessonStep);
    hideGambitArrow();
    renderGambitHeader();
    $('gambit-guide-text').textContent = lessonStep <= 0
      ? lessonIntro() : lessonCaption(lessonStep - 1, true);
    $('gambit-prompt').textContent = linePrompt();
    setGambitStatus(lessonStep >= total && total > 0
      ? gambitText().lessonWatched : '', 'info');
    createGambitBoard();
    walkCapy();
    saveStage('lesson', currentLine.variantIndex, lessonStep, 0);
    focusGambitTitle();
  }
  function markVariantSeen() {
    if (currentLine && currentLine.variantIndex >= 0) {
      state.gambitVariantLessonDone[variantSeenKey(currentLine.variantIndex)] = true;
      saveState();
    }
  }
  function markVariantRepeated() {
    if (currentLine && currentLine.variantIndex >= 0) {
      if (!state.gambitVariantRepeated) state.gambitVariantRepeated = {};
      state.gambitVariantRepeated[variantSeenKey(currentLine.variantIndex)] = true;
      state.gambitVariantLessonDone[variantSeenKey(currentLine.variantIndex)] = true;
      saveState();
    }
  }
  // Mostra o próximo lance com seta e, em seguida, a resposta do adversário.
  function lessonNext() {
    if (gambitMode !== 'lesson' || gambitBusy) return;
    var plies = playerPlies();
    if (lessonStep >= plies.length) { startRepeat(); return; }
    gambitBusy = true;
    renderGambitHeader();
    var stepIndex = lessonStep;
    var ply = plies[stepIndex];
    var uci = currentLine.lesson[ply];
    drawGambitArrow(uci);
    walkCapy();
    $('gambit-guide-text').textContent = lessonCaption(stepIndex, false);
    scheduleStudyTimer('gambit', function () {
      gambitGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
      if (gambitBoard) gambitBoard.position(gambitGame.fen(), true);
      lessonStep += 1;
      var reply = currentLine.lesson[ply + 1];
      function finish() {
        hideGambitArrow();
        gambitBusy = false;
        if (lessonStep >= plies.length) {
          markVariantSeen();
          setGambitStatus(gambitText().lessonWatched, 'ok');
          // Recap de fim de lição (S19): plano + sinal, antes de repetir.
          $('gambit-guide-text').textContent += ' ' + recapText();
        }
        renderGambitHeader();
        saveStage('lesson', currentLine.variantIndex, lessonStep, 0);
      }
      if (reply && ply + 1 < currentLine.teachUntil) {
        scheduleStudyTimer('gambit', function () {
          gambitGame.move({ from: reply.slice(0, 2), to: reply.slice(2, 4), promotion: reply[4] || 'q' });
          if (gambitBoard) gambitBoard.position(gambitGame.fen(), true);
          $('gambit-guide-text').textContent = lessonCaption(stepIndex, true);
          finish();
        }, 650);
      } else {
        finish();
      }
    }, 550);
  }
  function lessonPrevious() {
    if (gambitMode !== 'lesson' || gambitBusy || lessonStep <= 0) return;
    lessonStep -= 1;
    gambitGame = lessonGameAfter(lessonStep);
    hideGambitArrow();
    $('gambit-guide-text').textContent = lessonStep <= 0
      ? lessonIntro() : lessonCaption(lessonStep - 1, true);
    setGambitStatus('', 'info');
    renderGambitHeader();
    createGambitBoard();
    saveStage('lesson', currentLine.variantIndex, lessonStep, 0);
  }
  function startRepeat(opts) {
    cancelStudyTimer('gambit');
    if (!currentLine) currentLine = mainLine();
    gambitMode = 'repeat';
    gambitBusy = false;
    gambitWarnVariant = null;
    gambitWarnExerciseIndex = null;
    solutionStep = 0;
    repeatStep = Math.min(safeIndex(opts && opts.step),
      playerPlies().length);
    repeatWrongCount = 0;
    gambitSelected = null;
    gambitCursor = defaultCursor(gambitOrientation());
    gambitGame = lessonGameAfter(repeatStep);
    hideGambitArrow();
    renderGambitHeader();
    $('gambit-guide-text').textContent = gambitText().repeatPrompt +
      ' (' + playerPlies().length + '). ' + linePlanText();
    $('gambit-prompt').textContent = linePrompt();
    setGambitStatus(repeatStep >= playerPlies().length
      ? gambitText().lessonDone : '', 'info');
    createGambitBoard();
    walkCapy();
    saveStage('repeat', currentLine.variantIndex, repeatStep, 0);
    focusGambitTitle();
  }
  function currentExercise() {
    var total = exerciseTotal(currentGambit);
    var index = safeIndex(state.gambitIndexById[currentGambit.id]);
    index = ((index % total) + total) % total;
    state.gambitIndexById[currentGambit.id] = index;
    return currentGambit.exercises[index];
  }
  // Primeiro não resolvido DENTRO do bloco da variante (nunca vaza para
  // outra linha); bloco todo resolvido volta ao 1º como revisão.
  function firstUnsolvedInBlock(block, fromIndex) {
    var size = block.end - block.start;
    var base = block.start +
      (((fromIndex - block.start) % size) + size) % size;
    for (var step = 0; step < size; step++) {
      var index = block.start + ((base - block.start + step) % size);
      if (!state.gambitSolved[currentGambit.exercises[index].id]) return index;
    }
    return block.start;
  }
  function exercisePromptText(index) {
    var block = exerciseBlock(index);
    var variant = block.variantIndex >= 0
      ? currentGambit.variants[block.variantIndex] : null;
    return promptName(variant ? variantName(variant)
        : gambitName(currentGambit)) +
      ' · ' + gambitText().exercise + ' ' + (index - block.start + 1) +
      '/' + (block.end - block.start) + ' · ' + promptSide();
  }
  function exerciseIdeaText(exercise) {
    // S12: dica da posição, não cópia da ideia da variante.
    return exerciseVariantName(exercise) + ' — ' +
      exerciseHintText(exercise);
  }
  function startExerciseAt(index) {
    cancelStudyTimer('gambit');
    gambitMode = 'exercise';
    gambitWarnVariant = null;
    exerciseToken += 1;
    gambitBusy = false;
    exerciseStep = 0;
    exerciseAttempted = false;
    exerciseWrongCount = 0;
    solutionStep = 0;
    exerciseDone = false;
    gambitSelected = null;
    gambitCursor = defaultCursor(gambitOrientation());
    state.gambitIndexById[currentGambit.id] = index;
    var block = exerciseBlock(index);
    if (block.variantIndex >= 0) currentLine = variantLine(block.variantIndex);
    migrateVariantStates();
    gambitShortcut = block.variantIndex >= 0 &&
      !variantRepeated(block.variantIndex);
    var exercise = currentExercise();
    gambitGame = new Chess(exercise.fen);
    hideGambitArrow();
    var known = !!(state.gambitSolved[exercise.id] ||
      state.gambitRevealed[exercise.id]);
    $('gambit-guide-text').textContent = known
      ? exerciseIdeaText(exercise)
      : (gambitShortcut ? gambitText().ideaAfterShortcut
         : gambitText().ideaAfter);
    $('gambit-prompt').textContent = exercisePromptText(index);
    var info = blockState(block);
    if (state.gambitSolved[exercise.id]) {
      setGambitStatus('✓ ' + gambitText().exerciseDone +
        (gambitReview || info.complete
          ? ' · ' + gambitText().review : ''), 'ok');
    } else if (gambitReview) {
      setGambitStatus(gambitText().review, 'info');
    } else {
      setGambitStatus('', 'info');
    }
    renderGambitHeader();
    createGambitBoard();
    if (state.gambitRevealed[exercise.id] && !state.gambitSolved[exercise.id]) {
      drawGambitArrow(exercise.moves[0]);
    }
    saveStage('exercise', block.variantIndex, 0, index);
    focusGambitTitle();
  }
  // Atalho sem aprender (S4): aviso na própria tela, Aprender é o
  // principal; exercitar mesmo assim continua possível em 2 toques.
  function showWarn(variantIndex, exerciseIndex) {
    cancelStudyTimer('gambit');
    gambitMode = 'warn';
    gambitWarnVariant = variantIndex;
    gambitWarnExerciseIndex = (typeof exerciseIndex === 'number')
      ? exerciseIndex : null;
    gambitBusy = false;
    currentLine = variantLine(variantIndex);
    gambitGame = lessonGameAfter(0);
    hideGambitArrow();
    renderGambitHeader();
    $('gambit-guide-text').textContent = gambitText().warnNotLearned +
      ' ' + linePlanText();
    $('gambit-prompt').textContent = linePrompt();
    setGambitStatus('', 'info');
    createGambitBoard();
    focusGambitTitle();
  }
  function startExercises(variantIndex, opts) {
    opts = opts || {};
    migrateVariantStates();
    if (typeof variantIndex === 'number' &&
        currentGambit.variants[variantIndex]) {
      var block = variantBlock(variantIndex);
      var info = blockState(block);
      if (!opts.force && !variantRepeated(variantIndex) &&
          info.solved === 0) {
        showWarn(variantIndex);
        return;
      }
      gambitReview = info.complete;
      startExerciseAt(info.complete ? block.start : info.firstPending);
      return;
    }
    if (currentLine && currentLine.variantIndex >= 0) {
      startExercises(currentLine.variantIndex, opts);
      return;
    }
    // Vindo da lição principal (S1): a trilha ensina a próxima variante
    // antes de cobrar; atalho explícito passa pelo aviso (S4).
    var trail = trailFromVariant(0);
    if (opts.explicitShortcut && trail.type === 'variant-lesson') {
      showWarn(trail.variantIndex);
      return;
    }
    goTrail(trail);
  }
  // Botão principal no exercício (S2/S20): resolvido avança na trilha
  // (pendente -> próxima lição -> conclusão); sem resolver, pula
  // marcando pendente; revisão só quando explícita.
  function nextExercise() {
    if (gambitBusy || gambitMode !== 'exercise') return;
    var index = safeIndex(state.gambitIndexById[currentGambit.id]);
    var block = exerciseBlock(index);
    var size = block.end - block.start;
    if (gambitReview) {
      startExerciseAt(block.start + ((index - block.start + 1) % size));
      return;
    }
    var exercise = currentGambit.exercises[index];
    var done = exerciseDone || state.gambitSolved[exercise.id] ||
      state.gambitRevealed[exercise.id];
    if (!done) {
      if (!state.gambitSkipped) state.gambitSkipped = {};
      state.gambitSkipped[exercise.id] = true;
      saveState(true);
      var target = -1;
      for (var i = index + 1; i < block.end; i++) {
        if (!state.gambitSolved[currentGambit.exercises[i].id]) {
          target = i; break;
        }
      }
      if (target < 0) {
        var infoSkip = blockState(block);
        if (infoSkip.firstPending >= 0 &&
            infoSkip.firstPending !== index) {
          target = infoSkip.firstPending;
        }
      }
      if (target < 0) {
        setGambitStatus(fillText(gambitText().pendingNotice, {
          n: index - block.start + 1 }), 'info');
        renderGambitHeader();
        return;
      }
      startExerciseAt(target);
      $('gambit-guide-text').textContent =
        fillText(gambitText().skippedNotice, {
          n: index - block.start + 1 }) + ' ' +
        exerciseHintText(currentGambit.exercises[target]);
      return;
    }
    var info = blockState(block);
    if (info.complete) {
      goTrail(trailFromVariant(block.variantIndex + 1));
      return;
    }
    for (var j = index + 1; j < block.end; j++) {
      if (!state.gambitSolved[currentGambit.exercises[j].id]) {
        startExerciseAt(j);
        return;
      }
    }
    startExerciseAt(info.firstPending);
    setGambitStatus(fillText(gambitText().pendingNotice, {
      n: info.firstPending - block.start + 1 }), 'info');
  }
  function previousExercise() {
    if (gambitBusy || gambitMode !== 'exercise') return;
    var index = safeIndex(state.gambitIndexById[currentGambit.id]);
    var block = exerciseBlock(index);
    var size = block.end - block.start;
    if (gambitReview) {
      startExerciseAt(block.start +
        ((index - block.start - 1 + size) % size));
    } else if (index > block.start) {
      startExerciseAt(index - 1);
    }
  }
  function gambitWrong() {
    setGambitStatus(text().wrong, 'erro');
    var wrap = $('gambit-board-wrap');
    wrap.classList.remove('study-shake');
    void wrap.offsetWidth;
    wrap.classList.add('study-shake');
  }
  // Ilegal não é errado (S17): mensagem própria, sem avançar a escada.
  function gambitIllegal() {
    var inCheck = gambitGame && gambitGame.in_check &&
      gambitGame.in_check();
    setGambitStatus(inCheck ? gambitText().illegalCheck
      : gambitText().illegalMove, 'erro');
    var wrap = $('gambit-board-wrap');
    wrap.classList.remove('study-shake');
    void wrap.offsetWidth;
    wrap.classList.add('study-shake');
  }
  // Escada de dica (S16): plano -> peça -> casa+seta -> lance+nota.
  // A camada 1 nunca nomeia o SAN da solução.
  function hintLadder(level, expectedUci, planText, noteText) {
    var gt = gambitText();
    if (level <= 1) {
      $('gambit-guide-text').textContent = planText;
    } else if (level === 2) {
      var piece = gambitGame.get(expectedUci.slice(0, 2));
      var pieceName = piece
        ? (text().pieces[piece.type] || piece.type) : '';
      $('gambit-guide-text').textContent = planText + ' ' +
        fillText(gt.hintPiece, { piece: pieceName });
    } else if (level === 3) {
      drawGambitArrow(expectedUci);
      $('gambit-guide-text').textContent = planText + ' ' +
        gt.hintSquare.replace('{square}', expectedUci.slice(2, 4));
    } else {
      drawGambitArrow(expectedUci);
      $('gambit-guide-text').textContent =
        fillText(gt.solutionLabel, {
          san: sanOf(gambitGame, expectedUci) }) + ' — ' + noteText;
    }
  }
  function applyGambitMove(uci) {
    var move = gambitGame.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    if (move && gambitBoard) gambitBoard.position(gambitGame.fen(), true);
    return move;
  }
  // Confere o lance do aluno: aceita o lance da linha ou outro lance que o motor julgar forte.
  function tryGambitMove(from, to, promotion) {
    if (!currentGambit || gambitBusy || gambitMode === 'lesson' ||
        gambitMode === 'complete' || gambitMode === 'warn') return;
    if (gambitMode === 'exercise' && exerciseDone) return;
    if (!promotion && isPromotionMove(gambitGame, from, to)) {
      askPromotion(gambitGame.turn(), function (piece) {
        if (piece) tryGambitMove(from, to, piece);
        else { gambitSelected = from; paintSelection('gambit-board', from); }
      });
      return;
    }
    var uci = from + to + (promotion || '');
    if (!moveOf(gambitGame, uci)) { gambitIllegal(); return; }
    if (gambitMode === 'repeat') {
      var plies = playerPlies();
      if (repeatStep >= plies.length) return;
      var expected = currentLine.lesson[plies[repeatStep]];
      if (uci !== expected && !promotion && uci + 'q' !== expected) {
        repeatWrongCount += 1;
        gambitWrong();
        hintLadder(Math.min(repeatWrongCount, 4), expected,
          linePlanText(), lessonCaption(repeatStep, false));
        return;
      }
      hideGambitArrow();
      var stepIndex = repeatStep;
      applyGambitMove(expected);
      repeatStep += 1;
      repeatWrongCount = 0;
      solutionStep = 0;
      $('gambit-guide-text').textContent = lessonCaption(stepIndex, false);
      setGambitStatus('✓ ' + repeatStep + '/' + plies.length, 'ok');
      var reply = currentLine.lesson[plies[stepIndex] + 1];
      var hasReply = !!(reply && plies[stepIndex] + 1 < currentLine.teachUntil);
      function finishRepeat() {
        gambitBusy = false;
        if (repeatStep >= plies.length) {
          if (currentLine.variantIndex >= 0) markVariantRepeated();
          else state.gambitLessonDone[currentGambit.id] = true;
          saveState();
          // Recap (S19) + destino nomeado no botão principal (S3).
          var doneText = currentLine.variantIndex >= 0
            ? gambitText().lessonDone : gambitText().repeatDoneNext;
          $('gambit-guide-text').textContent = (currentLine.trap
            ? lessonCaption(plies.length - 1, true) + ' ' : '') +
            doneText + ' ' + recapText();
          walkCapy();
        }
        renderGambitHeader();
        saveStage('repeat', currentLine.variantIndex, repeatStep, 0);
      }
      if (hasReply) {
        gambitBusy = true;
        renderGambitHeader();
        scheduleStudyTimer('gambit', function () {
          applyGambitMove(reply);
          if (repeatStep < plies.length) {
            $('gambit-guide-text').textContent = lessonCaption(stepIndex, true);
          }
          finishRepeat();
        }, 500);
      } else {
        finishRepeat();
      }
      return;
    }
    var exercise = currentExercise();
    exerciseAttempted = true;
    var expectedMove = exercise.moves[0];
    if (uci === expectedMove || (!promotion && uci + 'q' === expectedMove)) {
      acceptExerciseMove(exercise, uci, true, null);
      return;
    }
    var token = exerciseToken;
    gambitBusy = true;
    renderGambitHeader();
    setGambitStatus(gambitText().checking, 'info');
    judgeGambitAlternative(gambitGame.fen(), uci, function (verdict) {
      if (token !== exerciseToken || gambitMode !== 'exercise') return;
      if (verdict && verdict.accepted === null) {
        gambitBusy = false;
        $('gambit-guide-text').textContent = exerciseIdeaText(exercise);
        setGambitStatus(gambitText().offlineJudge, 'info');
        renderGambitHeader();
        return;
      }
      if (!verdict || !verdict.accepted) {
        gambitBusy = false;
        exerciseWrongCount += 1;
        renderGambitHeader();
        gambitWrong();
        // Contraste (S17) + escada (S16), sem entregar de cara.
        hintLadder(Math.min(exerciseWrongCount, 4), expectedMove,
          gambitText().wrongContrast + ' ' + exerciseHintText(exercise),
          exerciseHintText(exercise));
        return;
      }
      acceptExerciseMove(exercise, uci, false, verdict.reply);
    });
  }
  // Lance aceito: marca (exceto revelado) e mostra a continuação da
  // linha — resposta, próximo lance e saída do xeque quando houver —
  // antes de liberar o principal. Alternativo aceito também mostra a
  // continuação da linha (S18): é ela que o próximo exercício cobra.
  function acceptExerciseMove(exercise, uci, fromLine, engineReply) {
    var token = exerciseToken;
    exerciseDone = true;
    exerciseAttempted = true;
    hideGambitArrow();
    var revealed = !!state.gambitRevealed[exercise.id];
    if (!fromLine) {
      // Volta à posição do exercício e joga a linha para mostrar a ponte.
      gambitGame = new Chess(exercise.fen);
      if (gambitBoard) gambitBoard.position(gambitGame.fen(), false);
    }
    var playerMove = applyGambitMove(exercise.moves[0]);
    if (state.gambitSkipped) delete state.gambitSkipped[exercise.id];
    if (!revealed) {
      state.gambitSolved[exercise.id] = true;
      saveState();
      syncStudyProgress(true);
    } else saveState();
    if (revealed) {
      setGambitStatus('↺ ' + gambitText().reviewed, 'info');
    } else {
      setGambitStatus('✓ ' + (fromLine
        ? gambitText().exerciseDone : gambitText().alternative), 'ok');
    }
    var bridge = '';
    if (!fromLine && exercise.moves[2]) {
      var bridgeGame = new Chess(exercise.fen);
      bridgeGame.move({ from: exercise.moves[0].slice(0, 2),
        to: exercise.moves[0].slice(2, 4),
        promotion: exercise.moves[0][4] || 'q' });
      if (exercise.moves[1]) {
        bridgeGame.move({ from: exercise.moves[1].slice(0, 2),
          to: exercise.moves[1].slice(2, 4),
          promotion: exercise.moves[1][4] || 'q' });
      }
      bridge = ' ' + fillText(gambitText().alternativeBridge, {
        san: sanOf(bridgeGame, exercise.moves[2]) });
    }
    $('gambit-guide-text').textContent = gambitText().correct + ': ' +
      (playerMove ? sanLocalized(playerMove.san) : uci) + ' — ' +
      exerciseHintText(exercise) + bridge;
    walkCapy();
    var steps = [];
    if (exercise.moves[1]) steps.push({ uci: exercise.moves[1], kind: 'reply' });
    if (exercise.moves[2]) {
      steps.push({ uci: exercise.moves[2], kind: 'continuation' });
    }
    if (exercise.moves[3]) {
      steps.push({ uci: exercise.moves[3], kind: 'escape' });
    }
    gambitBusy = steps.length > 0;
    renderGambitHeader();
    function playStep(index) {
      if (token !== exerciseToken || gambitMode !== 'exercise') return;
      if (index >= steps.length) {
        gambitBusy = false;
        if (exercise.moves.length < 3 &&
            !(gambitGame.in_checkmate && gambitGame.in_checkmate())) {
          $('gambit-guide-text').textContent += ' ' +
            gambitText().endOfLine;
        }
        // Recap ao fechar o bloco (S19), junto da transição (S2).
        var block = exerciseBlock(
          safeIndex(state.gambitIndexById[currentGambit.id]));
        if (blockState(block).complete && !gambitReview) {
          $('gambit-guide-text').textContent =
            gambitText().blockComplete + ' ' + recapText();
        }
        renderGambitHeader();
        return;
      }
      var step = steps[index];
      var move = moveOf(gambitGame, step.uci);
      if (!move) { playStep(index + 1); return; }
      if (step.kind === 'continuation') {
        drawGambitArrow(step.uci);
        $('gambit-guide-text').textContent =
          gambitText().continuation.replace('{san}', sanLocalized(move.san)) +
          ' ' + sentence(autoCaption(move, true)) + ' ' +
          exerciseIdeaText(exercise) + bridge;
        scheduleStudyTimer('gambit', function () {
          if (token !== exerciseToken) return;
          applyGambitMove(step.uci);
          hideGambitArrow();
          playStep(index + 1);
        }, 650);
        return;
      }
      scheduleStudyTimer('gambit', function () {
        if (token !== exerciseToken) return;
        applyGambitMove(step.uci);
        $('gambit-guide-text').textContent += ' ' + (step.kind === 'escape'
          ? fillText(gambitText().escapeCheck, {
              san: sanLocalized(move.san) })
          : gambitText().opponentReply + ' ' + sanLocalized(move.san) +
            ' — ' + sentence(autoCaption(move, false)));
        playStep(index + 1);
      }, 550);
    }
    playStep(0);
  }
  // Juiz de lances alternativos. Pede ao motor (analysis/position, Stockfish no servidor) a avaliação da posição
  // antes do lance e depois dele. Aceita se o lance mantém a avaliação a no máximo GAMBIT_TOLERANCE_CP do melhor.
  var GAMBIT_TOLERANCE_CP = 40;
  var MATE_FOR_PLAYER = 90000; // acima disso a avaliação é um mate a favor de quem joga
  // Converte a avaliação do motor em um número único (brancas). Mate vale muito, e mate mais rápido vale mais.
  function whiteScore(result) {
    if (result.mate !== null && result.mate !== undefined) {
      // Beta 125: mate 0 = mate ja entregue; quem perdeu vem do sinal
      // do cp (antes caia no ramo negativo e invertia o vencedor).
      if (result.mate === 0) {
        return Number(result.cp) > 0 ? 100000 : (Number(result.cp) < 0 ? -100000 : NaN);
      }
      return result.mate > 0 ? 100000 - result.mate * 1000 : -100000 - result.mate * 1000;
    }
    // Beta 125: cp ausente/texto vira NaN explicito (juiz recusa abaixo),
    // nao comparacao silenciosa com null.
    return typeof result.cp === 'number' && isFinite(result.cp) ? result.cp : NaN;
  }
  function analysePosition(fen, callback) {
    // Beta 125 (300#290): sem timeout, motor travado deixava o exercicio
    // preso em "conferindo" para sempre (gambitBusy nunca liberava).
    var done = false;
    var finish = function (value) { if (!done) { done = true; callback(value); } };
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var timer = setTimeout(function () {
      if (controller) { try { controller.abort(); } catch (e) { /* sem suporte */ } }
      finish(null);
    }, 15000);
    var options = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fen: fen }) };
    if (controller) options.signal = controller.signal;
    fetch('/analysis/position', options)
      .then(function (response) { return response.ok ? response.json() : null; })
      .then(function (data) { clearTimeout(timer); finish(data && data.position ? data.position : null); })
      .catch(function () { clearTimeout(timer); finish(null); });
  }
  function judgeGambitAlternative(fen, uci, callback) {
    var after = new Chess(fen);
    var move = after.move({ from: uci.slice(0, 2), to: uci.slice(2, 4), promotion: uci[4] || 'q' });
    if (!move) { callback({ accepted: false }); return; }
    var sign = fen.split(' ')[1] === 'w' ? 1 : -1; // avaliação do ponto de vista de quem joga o exercício
    analysePosition(fen, function (before) {
      // Ciclo 6 (P2-5): sem motor, accepted=null (nao e recusa).
      if (!before) { callback({ accepted: null }); return; }
      analysePosition(after.fen(), function (next) {
        if (!next) { callback({ accepted: null }); return; }
        var bestForPlayer = sign * whiteScore(before);
        var afterForPlayer = sign * whiteScore(next);
        // Beta 125: avaliacao invalida (NaN) nunca aceita o lance.
        if (!isFinite(bestForPlayer) || !isFinite(afterForPlayer)) {
          callback({ accepted: null }); return;
        }
        // Duas vitórias forçadas (mate a favor de quem joga) valem igual, mesmo com mate em mais lances.
        var bothWin = bestForPlayer >= MATE_FOR_PLAYER && afterForPlayer >= MATE_FOR_PLAYER;
        callback({ accepted: bothWin || afterForPlayer >= bestForPlayer - GAMBIT_TOLERANCE_CP, reply: next.best_uci || null });
      });
    });
  }
  // Beta 120: seleção de casa compartilhada por clique e teclado.
  function selectGambitSquare(square) {
    if (!currentGambit || gambitBusy) return;
    // Toque no tabuleiro travado responde (S27), nunca silêncio.
    if (gambitMode === 'lesson') {
      setGambitStatus(gambitText().tapNextMove, 'info');
      return;
    }
    if (gambitMode === 'complete' || gambitMode === 'warn') return;
    if (gambitMode === 'exercise' && exerciseDone) {
      setGambitStatus(gambitText().tapNextExercise, 'info');
      return;
    }
    if (!gambitSelected) {
      var piece = gambitGame.get(square);
      if (piece && piece.color === gambitGame.turn()) {
        gambitSelected = square;
        paintSelection('gambit-board', square);
        announce('gambit-status', text().selected + ' ' + describeSquare(gambitGame, square));
      } else {
        announce('gambit-status', square + ', ' + gambitText().emptySelect);
      }
      return;
    }
    if (square === gambitSelected) {
      gambitSelected = null;
      paintSelection('gambit-board', null);
      announce('gambit-status', text().selectionCleared);
      return;
    }
    var targetPiece = gambitGame.get(square);
    if (targetPiece && targetPiece.color === gambitGame.turn()) {
      gambitSelected = square;
      paintSelection('gambit-board', square);
      announce('gambit-status', text().selected + ' ' + describeSquare(gambitGame, square));
      return;
    }
    var from = gambitSelected;
    gambitSelected = null;
    paintSelection('gambit-board', null);
    tryGambitMove(from, square);
  }
  function onGambitBoardClick(event) {
    var el = event.target.closest('#gambit-board [data-square]');
    if (!el) return;
    gambitCursor = el.dataset.square;
    paintCursor('gambit-board', gambitCursor);
    selectGambitSquare(el.dataset.square);
  }
  // Solução em etapas (S18): plano -> peça -> casa -> lance aplicado
  // com resposta/continuação; depois o aluno joga sem seta (revisado,
  // não resolvido). Status sempre rotulado "Solução: Ce5".
  function showGambitSolution() {
    if (!currentGambit || gambitBusy) return;
    if (gambitMode === 'repeat') {
      var plies = playerPlies();
      if (repeatStep >= plies.length) return;
      var expected = currentLine.lesson[plies[repeatStep]];
      solutionStep = Math.min(solutionStep + 1, 4);
      hintLadder(solutionStep, expected, linePlanText(),
        lessonCaption(repeatStep, false));
      if (solutionStep >= 4) {
        setGambitStatus(fillText(gambitText().solutionLabel, {
          san: sanOf(gambitGame, expected) }), 'info');
      }
      return;
    }
    if (gambitMode !== 'exercise' || exerciseDone) return;
    var exercise = currentExercise();
    exerciseAttempted = true;
    solutionStep = Math.min(solutionStep + 1, 4);
    var move = exercise.moves[0];
    if (solutionStep < 4) {
      hintLadder(solutionStep, move, exerciseHintText(exercise),
        exerciseHintText(exercise));
      return;
    }
    state.gambitRevealed[exercise.id] = true;
    saveState();
    var token = exerciseToken;
    var san = sanOf(gambitGame, move);
    hintLadder(4, move, exerciseHintText(exercise),
      exerciseHintText(exercise));
    setGambitStatus(fillText(gambitText().solutionLabel, { san: san }),
      'info');
    gambitBusy = true;
    renderGambitHeader();
    var steps = exercise.moves.slice(0, 4);
    function playSolution(stepIndex) {
      if (token !== exerciseToken || gambitMode !== 'exercise') return;
      if (stepIndex >= steps.length) {
        // Volta à posição e pede para o aluno jogar sem a seta.
        gambitGame = new Chess(exercise.fen);
        if (gambitBoard) gambitBoard.position(gambitGame.fen(), false);
        hideGambitArrow();
        gambitBusy = false;
        exerciseDone = false;
        setGambitStatus(fillText(gambitText().solutionLabel, {
          san: san }) + ' ' + gambitText().nowPlayIt, 'info');
        renderGambitHeader();
        return;
      }
      scheduleStudyTimer('gambit', function () {
        if (token !== exerciseToken) return;
        applyGambitMove(steps[stepIndex]);
        if (stepIndex === 0) hideGambitArrow();
        playSolution(stepIndex + 1);
      }, 600);
    }
    playSolution(0);
  }

  var pulledForUser = '';
  function pullStudyProgress() {
    // Beta 136: uniao com o local, 1x por conta por carga. Ciclo 2:
    // tambem semeia o confirmado do sync delta e devolve Promise<bool>.
    var username = String(appState().username || '');
    if (!username || username.toLowerCase() === 'guest') {
      return Promise.resolve(false);
    }
    if (sessionMismatchFor === username.toLowerCase()) {
      return Promise.resolve(false);  // Ciclo 7: 409 trava o pull
    }
    var seeded = seededForUser === username && confirmed.user === username;
    if (seeded) {
      var seededAge = (typeof seededAt !== 'undefined' && seededAt)
        ? Date.now() - seededAt : 0;
      // Ciclo 8: re-pull com TTL ~120 s ao abrir (progresso de
      // outro aparelho entra na sessao); com sync em voo pula
      // esta abertura p/ nao brigar com o ack.
      if (seededAge < 120000 || syncInFlight) return Promise.resolve(true);
    }
    if (pullInFlight) {
      // Ciclo 3 (P8): pull em voo tem dono. Outra conta nao recebe a
      // promise da anterior (ficava sem semente); espera ela acabar e
      // puxa a sua.
      if (pullInFlightUser === username) return pullInFlight;
      return pullInFlight.then(function () { return pullStudyProgress(); });
    }
    if (lastPullFailUser === username &&
        Date.now() - lastPullFailAt < 15000) {
      if (seeded) return Promise.resolve(true);  // Ciclo 8: ja semeado
      // Ciclo 6 (P2-4): retry unico quando o throttle vencer --
      // o 'online' imediato nao fica sem dreno ate a proxima acao.
      if (!pullRetryTimer) {
        var waitMs = 15000 - (Date.now() - lastPullFailAt) + 50;
        pullRetryTimer = setTimeout(function () {
          pullRetryTimer = null;
          if (String(appState().username || '') === username) {
            syncStudyProgress(true);
          }
        }, waitMs);
      }
      return Promise.resolve(false);
    }
    if (pullRetryTimer) { clearTimeout(pullRetryTimer); pullRetryTimer = null; }
    pulledForUser = username;
    pullInFlightUser = username;
    // Ciclo 8: dono so na query -- header com nick acima de
    // U+00FF (ex.: ł) quebra o fetch (ByteString) e o pull nem sai.
    var pullPromise = fetchWithTimeout(
        '/studies/progress?username=' + encodeURIComponent(username))
      .then(function (r) {
        if (r.status === 401) {
          noteStudyNotice('auth');  // Ciclo 8: sessao expirada avisa
          return null;
        }
        if (r.status === 409) {
          return r.json().catch(function () { return null; })
            .then(function (data) {
              if (isSessionMismatch(r, data)) noteSessionMismatch(username);
              return null;  // nao funde nem semeia confirmed
            });
        }
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        if (pullInFlight === pullPromise) {
          pullInFlight = null;
          pullInFlightUser = '';
        }
        if (!data) {
          pulledForUser = '';
          lastPullFailAt = Date.now();
          lastPullFailUser = username;
          return false;
        }
        if (String(appState().username || '') !== username) return false;
        // Ciclo 8: uniao no confirmed existente (re-pull nao troca
        // o objeto: o ack em voo confere identidade e nao quebra).
        if (confirmed.user !== username) {
          confirmed = { user: username, solved: {}, gambit: {}, fast: {} };
        }
        (data.solved_ids || []).forEach(function (id) {
          if (typeof id === 'string') confirmed.solved[id] = true;
        });
        (data.gambit_ids || []).forEach(function (id) {
          if (typeof id === 'string') confirmed.gambit[id] = true;
        });
        (data.fast_ids || []).forEach(function (id) {
          if (typeof id === 'string') confirmed.fast[id] = true;
        });
        seededForUser = username;
        seededAt = Date.now();  // Ciclo 8: TTL do re-pull
        noteStudySynced({ acked: 0, newly_completed: [], pull: true });
        loadState();
        var changed = false;
        (data.solved_ids || []).forEach(function (id) {
          if (typeof id === 'string' && !state.solved[id]) { state.solved[id] = true; changed = true; }
        });
        (data.gambit_ids || []).forEach(function (id) {
          if (typeof id === 'string' && !state.gambitSolved[id]) { state.gambitSolved[id] = true; changed = true; }
        });
        (data.fast_ids || []).forEach(function (id) {
          if (typeof id === 'string' && !(Number(state.elapsedById[id]) > 0)) { state.elapsedById[id] = 15; changed = true; }
        });
        if (changed) {
          saveState();
          // Ciclo 6 (P2-6): novidade de outro aparelho nao arranca
          // o jogador do puzzle/gambito -- menu so se ja estiver
          // nele; senao contadores atualizam em silencio.
          var menuView = $('study-menu-view');
          if (menuView && !menuView.classList.contains('hidden')) {
            showMenu();
          } else {
            renderThemes();
          }
        }
        return true;
      }).catch(function () {
        if (pullInFlight === pullPromise) {
          pullInFlight = null;
          pullInFlightUser = '';
        }
        pulledForUser = '';
        lastPullFailAt = Date.now();
        lastPullFailUser = username;
        return false;
      });
    pullInFlight = pullPromise;
    return pullInFlight;
  }
  function open() {
    loadState();
    convergeFromDisk();  // Ciclo 7: outra aba pode ter avancado
    pullStudyProgress();
    syncStudyProgress(false);
    if (!$('study-gambit-view').classList.contains('hidden') || !$('study-gambits-view').classList.contains('hidden')) {
      resumeStudyTimers();  // Beta 126 (300#289): licao retoma de onde pausou
      return;
    }
    if (currentPuzzle && puzzleActive && !$('study-puzzle-view').classList.contains('hidden')) {
      startTimer();
      resumeStudyTimers();  // Beta 126: resposta pendente tambem retoma
      return;
    }
    showMenu();
  }
  function pause() {
    pauseTimer();
    pauseStudyTimers();  // Beta 126 (300#289)
  }
  // Ciclo 7: logout/exclusao/troca zera a memoria ANTES de apagar as
  // chaves -- timer/beforeunload nao ressuscita progresso da conta.
  function reset() {
    pauseStudyTimers();
    stopStudyTimers();
    timerStartedAt = null;
    puzzleActive = false;
    clearTimeout(syncTimer);
    if (pullRetryTimer) { clearTimeout(pullRetryTimer); pullRetryTimer = null; }
    if (syncRetryTimer) { clearTimeout(syncRetryTimer); syncRetryTimer = null; }
    syncRetryUsed = false;
    syncDirty = false;
    // Ciclo 8: latch de mismatch limpa no reset -- A->B->A sem
    // reload volta a sincronizar (sessao nova e a dona).
    sessionMismatchFor = '';
    seededAt = 0;
    lastPullFailAt = 0;
    lastPullFailUser = '';
    state = null;
    stateKey = '';
    stateOwner = '';
    stateDiskExisted = false;
    confirmed = { user: '', solved: {}, gambit: {}, fast: {} };
    seededForUser = '';
    pulledForUser = '';
    lastSavedJson = '';
  }

  // Beta 134 (500#472): carregado sob demanda, depois do
  // DOMContentLoaded — sem isto os botoes de Estudos nasciam mortos.
  var studiesInitialized = false;
  function initStudies() {
    if (studiesInitialized) return;
    studiesInitialized = true;
    // Ciclo 2: rede voltou -> semeia (se preciso) e drena o delta offline.
    window.addEventListener('online', function () { syncStudyProgress(true); });
    // Ciclo 7 (multi-aba): outra aba gravou/apagou a nossa chave.
    window.addEventListener('storage', function (event) {
      if (event && stateKey && event.key === stateKey) convergeFromDisk();
    });
    window.addEventListener('pageshow', function () { convergeFromDisk(); });
    var board = $('study-board');
    if (board) { board.addEventListener('click', onBoardClick); board.addEventListener('keydown', onStudyKeyDown); }  // Beta 120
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
    if (gambitBoardEl) { gambitBoardEl.addEventListener('click', onGambitBoardClick); gambitBoardEl.addEventListener('keydown', onGambitKeyDown); }  // Beta 120
    updateBoardLabels();
    // S29: topo volta à lista de gambitos; base vai ao menu de Estudos.
    var gambitBack = $('gambit-back-button');
    if (gambitBack) gambitBack.addEventListener('click', showMenu);
    var gambitBackTop = $('gambit-back-top');
    if (gambitBackTop) gambitBackTop.addEventListener('click', showGambits);
    var studyMenuTop = $('study-menu-top');
    if (studyMenuTop) studyMenuTop.addEventListener('click', showMenu);
    var gambitPrev = $('gambit-prev-button');
    if (gambitPrev) gambitPrev.addEventListener('click', function () {
      if (gambitMode === 'lesson') lessonPrevious();
      else if (gambitMode === 'exercise') previousExercise();
    });
    var gambitNext = $('gambit-next-button');
    if (gambitNext) gambitNext.addEventListener('click', function () {
      gambitShowRestart = false;
      if (gambitMode === 'lesson') lessonNext();
      else if (gambitMode === 'exercise') nextExercise();
      else if (gambitMode === 'repeat') startExercises();
      else if (gambitMode === 'warn') {
        var index = gambitWarnVariant;
        gambitWarnVariant = null;
        startLesson(variantLine(index));
      } else if (gambitMode === 'complete') {
        var destination = primaryDestination();
        if (destination.nextGambit) openGambit(destination.nextGambit.id);
        else showGambits();
      }
    });
    var gambitRepeat = $('gambit-repeat-button');
    if (gambitRepeat) gambitRepeat.addEventListener('click', function () {
      if (gambitMode === 'lesson') { gambitReturn = null; startRepeat(); }
      else if (gambitMode === 'complete') {
        var variants = $('gambit-variants');
        if (variants && variants.scrollIntoView) {
          variants.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      } else if (gambitMode === 'warn') {
        var index = gambitWarnVariant;
        gambitWarnVariant = null;
        startLesson(variantLine(index));
      } else {
        // Ver lição guarda o retorno exato (S21).
        var exerciseIndex = safeIndex(
          state.gambitIndexById[currentGambit.id]);
        var block = exerciseBlock(exerciseIndex);
        gambitReturn = {
          mode: gambitMode,
          variantIndex: currentLine ? currentLine.variantIndex : -1,
          step: gambitMode === 'repeat' ? repeatStep : 0,
          exerciseIndex: exerciseIndex,
          exerciseInBlock: exerciseIndex - block.start + 1,
          wrongCount: exerciseWrongCount,
          repeatWrongCount: repeatWrongCount,
        };
        startLesson(currentLine);
      }
    });
    var gambitExercises = $('gambit-exercises-button');
    if (gambitExercises) gambitExercises.addEventListener('click', function () {
      if (gambitMode === 'lesson') {
        startExercises(null, { explicitShortcut: true });
      } else showGambitSolution();
    });
    var gambitSecondary = $('gambit-secondary-button');
    if (gambitSecondary) {
      gambitSecondary.addEventListener('click', function () {
        var action = gambitSecondary.dataset.action;
        if (action === 'exercise-anyway') {
          var index = gambitWarnVariant;
          var resumeIndex = gambitWarnExerciseIndex;
          gambitWarnVariant = null;
          gambitWarnExerciseIndex = null;
          if (typeof resumeIndex === 'number') {
            gambitReview = false;
            startExerciseAt(resumeIndex);
          } else {
            startExercises(index, { force: true });
          }
        } else if (action === 'return' && gambitReturn) {
          var back = gambitReturn;
          gambitReturn = null;
          currentLine = back.variantIndex >= 0
            ? variantLine(back.variantIndex) : mainLine();
          if (back.mode === 'exercise') {
            startExerciseAt(back.exerciseIndex);
            exerciseWrongCount = back.wrongCount || 0;
            exerciseAttempted = exerciseWrongCount > 0;
          } else {
            startRepeat({ step: back.step });
            repeatWrongCount = back.repeatWrongCount || 0;
          }
        } else if (action === 'review-block') {
          var current = safeIndex(state.gambitIndexById[currentGambit.id]);
          gambitReview = true;
          startExerciseAt(exerciseBlock(current).start);
        } else if (action === 'restart') {
          gambitShowRestart = false;
          gambitReview = false;
          gambitReturn = null;
          startLesson(mainLine());
        }
      });
    }
    var gambitGuide = $('gambit-guide');
    if (gambitGuide) {
      gambitGuide.addEventListener('click', toggleGuide);
      gambitGuide.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          toggleGuide();
        }
      });
      updateGuideToggle();
      // Volta 3: texto do guia muda em muitos fluxos; o observer
      // reavalia o clamp sem cada fluxo precisar lembrar.
      if (typeof MutationObserver !== 'undefined' &&
          $('gambit-guide-text')) {
        new MutationObserver(function () {
          if (typeof requestAnimationFrame !== 'undefined') {
            requestAnimationFrame(updateGuideToggle);
          } else updateGuideToggle();
        }).observe($('gambit-guide-text'),
          { childList: true, characterData: true, subtree: true });
      }
    }
    // Beta 142 (300#285): sem intervalos eternos no init; eles
    // nascem em ensureStudyTimers quando um puzzle comeca a contar
    // e morrem em stopStudyTimers ao pausar/concluir/sair.
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initStudies);
  else initStudies();
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { pauseTimer(); pauseStudyTimers(); return; }  // Beta 126
    convergeFromDisk();  // Ciclo 7: voltou p/ aba, funde o disco
    // Beta 115: só retoma se o puzzle está na tela (antes voltava a
    // contar em Configurações/Amigos/partida ao reabrir a aba).
    if (puzzleActive && $('study-puzzle-view')
             && !$('study-puzzle-view').classList.contains('hidden')
             && $('lobby-screen') && !$('lobby-screen').classList.contains('hidden')) { startTimer(); resumeStudyTimers(); }
    // Beta 126: aba volta com a licao de gambito na tela: retoma o timer.
    else if ($('study-gambit-view') && !$('study-gambit-view').classList.contains('hidden')
             && $('lobby-screen') && !$('lobby-screen').classList.contains('hidden')) resumeStudyTimers();
  });
  window.addEventListener('beforeunload', pauseTimer);
  // Beta 120: rotação/resize redesenha só o tabuleiro visível de Estudos
  // (debounce igual ao principal); oculto ou largura 0 não redesenha,
  // para não quebrar o chessboard.js nem gastar layout à toa.
  var studyResizeTimer = null;
  function scheduleStudyResize() {
    clearTimeout(studyResizeTimer);
    studyResizeTimer = setTimeout(function () {
      var puzzleView = $('study-puzzle-view');
      var gambitView = $('study-gambit-view');
      var studyEl = $('study-board');
      var gambitEl = $('gambit-board');
      if (studyBoard && puzzleView && !puzzleView.classList.contains('hidden')
          && studyEl && studyEl.clientWidth > 0) {
        studyBoard.resize();
        paintCursor('study-board', studyCursor);
        paintSelection('study-board', selectedSquare);
      } else if (gambitBoard && gambitView && !gambitView.classList.contains('hidden')
          && gambitEl && gambitEl.clientWidth > 0) {
        updateGuideToggle();
        gambitBoard.resize();
        paintCursor('gambit-board', gambitCursor);
        paintSelection('gambit-board', gambitSelected);
      }
    }, 140);
  }
  window.addEventListener('resize', scheduleStudyResize);
  window.addEventListener('orientationchange', scheduleStudyResize);

  // Beta 117: troca de idioma re-renderiza a view atual sem resetar
  // progresso/timer (antes Estudos/Gambitos ficavam no idioma velho).
  function refreshLanguage() {
    updateBoardLabels();  // Beta 120
    if (!$('study-gambit-view').classList.contains('hidden') && currentGambit) {
      // Beta 348: título/ideia da linha são refeitos no idioma novo.
      variantsSignature = '';
      if (currentLine) {
        currentLine = currentLine.variantIndex >= 0
          ? variantLine(currentLine.variantIndex) : mainLine();
      }
      if (gambitMode === 'complete') { showComplete(); return; }
      if (gambitMode === 'warn') { showWarn(gambitWarnVariant, gambitWarnExerciseIndex); return; }
      if (gambitMode === 'exercise') {
        // Beta 119: trocar idioma nao reinicia exercicio em andamento
        // (startExercises zerava tabuleiro e descartava o veredito do
        // motor via exerciseToken). Em andamento, so os textos mudam.
        var inProgress = gambitBusy || exerciseDone || exerciseAttempted ||
          (gambitGame && gambitGame.history().length > 0);
        var idx = safeIndex(state.gambitIndexById[currentGambit.id]);
        if (!inProgress) startExerciseAt(idx);
        else {
          var exercise = currentExercise();
          var known = exerciseAttempted || exerciseDone ||
            state.gambitSolved[exercise.id] || state.gambitRevealed[exercise.id];
          $('gambit-guide-text').textContent = known
            ? exerciseIdeaText(exercise)
            : (gambitShortcut ? gambitText().ideaAfterShortcut
               : gambitText().ideaAfter);
          $('gambit-prompt').textContent = exercisePromptText(idx);
          renderGambitHeader();
        }
      }
      else if (gambitMode === 'lesson' || gambitMode === 'repeat') {
        // Preserva o passo atual; so textos/cabecalho mudam de idioma.
        cancelStudyTimer('gambit');
        gambitBusy = false;
        var step = gambitMode === 'lesson' ? lessonStep : repeatStep;
        gambitGame = lessonGameAfter(step);
        $('gambit-guide-text').textContent = gambitMode === 'lesson'
          ? (step <= 0 ? lessonIntro() : lessonCaption(step - 1, true))
          : gambitText().repeatPrompt + ' (' + playerPlies().length + ').';
        $('gambit-prompt').textContent = linePrompt();
        renderGambitHeader();
        createGambitBoard();
      }
    } else if (!$('study-gambits-view').classList.contains('hidden')) {
      showGambits();
    } else if (currentPuzzle && !$('study-puzzle-view').classList.contains('hidden')) {
      // Beta 119: idem puzzle — apos o 1o lance (Mate em 2/3), trocar
      // idioma voltava a posicao inicial com o relogio correndo.
      if (studyStep > 0) {
        var t = text();
        var list = puzzlesFor(currentTheme);
        var index = safeIndex(state.indexByTheme[currentTheme]);
        var side = currentPuzzle.fen.split(' ')[1] === 'b' ? t.black : t.white;
        $('study-puzzle-title').textContent = t.themes[currentTheme]  /* Beta 141: titulo sem glifo */ + ' · ' + (index + 1) + '/' + list.length;
        $('study-prompt').textContent = t.prompts[currentTheme] + ' ' + t.yourTurn + ': ' + side + '.';
        $('study-progress').textContent = solvedCount(currentTheme) + '/' + list.length + ' ✓';
        $('study-menu-button').textContent = t.menu;
        $('study-next-button').textContent = t.next;
        $('study-solution-button').textContent = '' + t.solution;
        lastTimerText = ''; renderTimer();
      } else renderPuzzle();
    } else {
      showMenu();
    }
  }
  window.CapybaraStudies = { open: open, pause: pause, reset: reset, showMenu: showMenu, showGambits: showGambits, refreshLanguage: refreshLanguage };
})();
