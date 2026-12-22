/* Capybara Chess — Modo Kids (Beta 230): ensino de xadrez para
   criancas de 4 a 10 anos. Tema alegre, botoes grandes, pouquissimo
   texto, guia Camargo de boina em SVG, som opcional desligavel e progresso
   salvo no aparelho por conta (localStorage). Sem chat, sem links,
   sem compras e sem ranking. O progresso so sincroniza com o
   servidor na conta de crianca/trava Kids com consentimento
   vigente do responsavel (rodada 354/355); sem consentimento,
   fica so no aparelho.
   Lições jogáveis: peão corajoso, cavalo que pula, torre na reta,
   bispo na diagonal, dama poderosa e rei protegido (fatia 1 na
   Beta 230; bispo/dama/rei na fatia 2, Beta 231; xeque e
   xeque-mate simples na fatia 3, Beta 232; jogo de memória
   das peças e diploma ao completar o mapa na fatia 4,
   Beta 234). */
(function () {
  'use strict';

  // --- Textos nos 11 idiomas (frases curtas, uma ideia por tela;
  // zh/uk/tr/ar na fatia 2, Beta 241) ---
  var TEXT = {
    pt: { title: 'Modo Kids', subtitle: 'Brinque e aprenda xadrez!', map: 'Mapa de fases', freePlay: 'Brincar livre', listen: 'Ouvir', stop: 'Parar', soundOn: 'Som ligado', soundOff: 'Som desligado', back: 'Voltar', again: 'Jogar de novo', next: 'Próxima fase', wellDone: 'Muito bem!', tryAgain: 'Tente de novo. Você consegue!', tapPiece: 'Toque na sua peça.', tapDest: 'Toque em uma casa colorida.', collected: 'Você pegou!', captured: 'Pegou a pecinha!', allCollected: 'Pegou tudo! Parabéns!', checkMsg: 'Xeque! Você atacou o rei!', mateMsg: 'Xeque-mate! Você pegou o rei!', choosePiece: 'Escolha uma peça para brincar:', moreSweets: 'Mais doces', boardLabel: 'Tabuleiro do Modo Kids', soon: 'Em breve', locked: 'Termine a fase anterior para abrir esta.', memory: 'Jogo da Memória', memoryTask: 'Vire duas cartas e ache o par!', memoryWin: 'Achei o par!', memoryDone: 'Você achou todos os pares! Parabéns!', diploma: 'Meu Diploma', diplomaMsg: 'Parabéns! Você completou o Mapa Kids!', diplomaBtn: 'Ver meu diploma', starsWord: 'estrelas', pieceNames: { p: 'Peão Corajoso', n: 'Cavalo Pula-Pula', r: 'Torre da Reta', b: 'Bispo Diagonal', q: 'Dama Poderosa', k: 'Rei Protegido' }, lessons: {
      pawn: { name: 'Peão Corajoso', story: 'O peão anda devagar, uma casinha por vez, sempre para a frente.', task: 'Pegue os três doces!' },
      knight: { name: 'Cavalo Pula-Pula', story: 'O cavalo pula por cima de tudo: duas casas e uma de lado.', task: 'Pegue os doces e a pecinha!' },
      rook: { name: 'Torre da Reta', story: 'A torre anda em linha reta, para a frente e para o lado.', task: 'Pegue os três doces!' },
      bishop: { name: 'Bispo Diagonal', story: 'O bispo anda na diagonal, como uma escadinha inclinada.', task: 'Pegue os doces e a pecinha!' },
      queen: { name: 'Dama Poderosa', story: 'A dama anda para a frente, para o lado e na diagonal. Ela faz tudo!', task: 'Pegue os doces e a pecinha!' },
      king: { name: 'Rei Protegido', story: 'O rei anda uma casinha por vez, para qualquer lado. Cuide do rei!', task: 'Pegue os doces e a pecinha!' },
      check: { name: 'Xeque com a Dama', story: 'A dama poderosa ataca o rei de longe. Coloque a dama em uma casa que ataque o rei!', task: 'Dê xeque no rei!' },
      mate: { name: 'Xeque-Mate!', story: 'O rei preto está no canto. A dama e o rei branco ajudam: feche o canto!', task: 'Dê xeque-mate!' },
            free: { name: 'Brincar Livre', story: 'Mova a peça para onde quiser. Sem pressa!', task: 'Pegue os doces!' } } },
    en: { title: 'Kids Mode', subtitle: 'Play and learn chess!', map: 'Level map', freePlay: 'Free play', listen: 'Listen', stop: 'Stop', soundOn: 'Sound on', soundOff: 'Sound off', back: 'Back', again: 'Play again', next: 'Next level', wellDone: 'Well done!', tryAgain: 'Try again. You can do it!', tapPiece: 'Tap your piece.', tapDest: 'Tap a colored square.', collected: 'You got it!', captured: 'You caught the little piece!', allCollected: 'You got everything! Great job!', checkMsg: 'Check! You attacked the king!', mateMsg: 'Checkmate! You got the king!', choosePiece: 'Pick a piece to play with:', moreSweets: 'More sweets', boardLabel: 'Kids Mode board', soon: 'Coming soon', locked: 'Finish the previous level to open this one.', memory: 'Memory Game', memoryTask: 'Flip two cards and find the pair!', memoryWin: 'Found the pair!', memoryDone: 'You found every pair! Great job!', diploma: 'My Diploma', diplomaMsg: 'Congratulations! You finished the Kids Map!', diplomaBtn: 'See my diploma', starsWord: 'stars', pieceNames: { p: 'Brave Pawn', n: 'Jumping Knight', r: 'Straight Rook', b: 'Diagonal Bishop', q: 'Powerful Queen', k: 'Protected King' }, lessons: {
      pawn: { name: 'Brave Pawn', story: 'The pawn walks slowly, one square at a time, always forward.', task: 'Get all three sweets!' },
      knight: { name: 'Jumping Knight', story: 'The knight jumps over everything: two squares and one to the side.', task: 'Get the sweets and the little piece!' },
      rook: { name: 'Straight Rook', story: 'The rook moves in a straight line, forward and sideways.', task: 'Get all three sweets!' },
      bishop: { name: 'Diagonal Bishop', story: 'The bishop moves diagonally, like a tilted staircase.', task: 'Get the sweets and the little piece!' },
      queen: { name: 'Powerful Queen', story: 'The queen moves forward, sideways and diagonally. She does it all!', task: 'Get the sweets and the little piece!' },
      king: { name: 'Protected King', story: 'The king moves one square at a time, in any direction. Take care of the king!', task: 'Get the sweets and the little piece!' },
      check: { name: 'Check with the Queen', story: 'The powerful queen attacks the king from far away. Put the queen on a square that attacks the king!', task: 'Give check to the king!' },
      mate: { name: 'Checkmate!', story: 'The black king is in the corner. The queen and the white king help: close the corner!', task: 'Give checkmate!' },
            free: { name: 'Free Play', story: 'Move the piece wherever you like. No rush!', task: 'Get the sweets!' } } },
    es: { title: 'Modo Niños', subtitle: '¡Juega y aprende ajedrez!', map: 'Mapa de fases', freePlay: 'Juego libre', listen: 'Escuchar', stop: 'Detener', soundOn: 'Sonido activado', soundOff: 'Sonido desactivado', back: 'Volver', again: 'Jugar otra vez', next: 'Siguiente fase', wellDone: '¡Muy bien!', tryAgain: 'Inténtalo de nuevo. ¡Tú puedes!', tapPiece: 'Toca tu pieza.', tapDest: 'Toca una casilla de color.', collected: '¡Lo conseguiste!', captured: '¡Atrapaste la piecita!', allCollected: '¡Lo cogiste todo! ¡Felicidades!', checkMsg: '¡Jaque! ¡Atacaste al rey!', mateMsg: '¡Jaque mate! ¡Atrapaste al rey!', choosePiece: 'Elige una pieza para jugar:', moreSweets: 'Más dulces', boardLabel: 'Tablero del Modo Niños', soon: 'Muy pronto', locked: 'Termina la fase anterior para abrir esta.', memory: 'Juego de Memoria', memoryTask: 'Gira dos cartas y encuentra la pareja.', memoryWin: '¡Encontré la pareja!', memoryDone: '¡Encontraste todas las parejas! ¡Felicidades!', diploma: 'Mi Diploma', diplomaMsg: '¡Felicidades! ¡Completaste el Mapa Niños!', diplomaBtn: 'Ver mi diploma', starsWord: 'estrellas', pieceNames: { p: 'Peón Valiente', n: 'Caballo Saltarín', r: 'Torre Recta', b: 'Alfil Diagonal', q: 'Dama Poderosa', k: 'Rey Protegido' }, lessons: {
      pawn: { name: 'Peón Valiente', story: 'El peón camina despacio, una casilla por vez, siempre hacia adelante.', task: '¡Coge los tres dulces!' },
      knight: { name: 'Caballo Saltarín', story: 'El caballo salta por encima de todo: dos casillas y una de lado.', task: '¡Coge los dulces y la piecita!' },
      rook: { name: 'Torre Recta', story: 'La torre se mueve en línea recta, hacia adelante y de lado.', task: '¡Coge los tres dulces!' },
      bishop: { name: 'Alfil Diagonal', story: 'El alfil se mueve en diagonal, como una escalera inclinada.', task: '¡Coge los dulces y la piecita!' },
      queen: { name: 'Dama Poderosa', story: 'La dama se mueve hacia adelante, de lado y en diagonal. ¡Lo hace todo!', task: '¡Coge los dulces y la piecita!' },
      king: { name: 'Rey Protegido', story: 'El rey se mueve una casilla por vez, hacia cualquier lado. ¡Cuida al rey!', task: '¡Coge los dulces y la piecita!' },
      check: { name: 'Jaque con la Dama', story: 'La dama poderosa ataca al rey desde lejos. Pon la dama en una casilla que ataque al rey.', task: '¡Dale jaque al rey!' },
      mate: { name: '¡Jaque Mate!', story: 'El rey negro está en la esquina. La dama y el rey blanco ayudan: ¡cierra la esquina!', task: '¡Dale jaque mate!' },
            free: { name: 'Juego Libre', story: 'Mueve la pieza donde quieras. ¡Sin prisa!', task: '¡Coge los dulces!' } } },
    fr: { title: 'Mode Enfants', subtitle: 'Joue et apprends les échecs !', map: 'Carte des niveaux', freePlay: 'Jeu libre', listen: 'Écouter', stop: 'Arrêter', soundOn: 'Son activé', soundOff: 'Son désactivé', back: 'Retour', again: 'Rejouer', next: 'Niveau suivant', wellDone: 'Très bien !', tryAgain: 'Essaie encore. Tu peux le faire !', tapPiece: 'Touche ta pièce.', tapDest: 'Touche une case colorée.', collected: 'Tu l’as eu !', captured: 'Tu as attrapé la petite pièce !', allCollected: 'Tu as tout pris ! Bravo !', checkMsg: 'Échec ! Tu as attaqué le roi !', mateMsg: 'Échec et mat ! Tu as attrapé le roi !', choosePiece: 'Choisis une pièce pour jouer :', moreSweets: 'Plus de bonbons', boardLabel: 'Plateau du Mode Enfants', soon: 'Bientôt', locked: 'Termine le niveau précédent pour ouvrir celui-ci.', memory: 'Jeu de Mémoire', memoryTask: 'Retourne deux cartes et trouve la paire !', memoryWin: 'Paire trouvée !', memoryDone: 'Tu as trouvé toutes les paires ! Bravo !', diploma: 'Mon Diplôme', diplomaMsg: 'Bravo ! Tu as terminé la Carte Enfants !', diplomaBtn: 'Voir mon diplôme', starsWord: 'étoiles', pieceNames: { p: 'Pion Courageux', n: 'Cavalier Sauteur', r: 'Tour Droite', b: 'Fou Diagonal', q: 'Dame Puissante', k: 'Roi Protégé' }, lessons: {
      pawn: { name: 'Pion Courageux', story: 'Le pion avance doucement, une case à la fois, toujours vers l’avant.', task: 'Prends les trois bonbons !' },
      knight: { name: 'Cavalier Sauteur', story: 'Le cavalier saute par-dessus tout : deux cases et une sur le côté.', task: 'Prends les bonbons et la petite pièce !' },
      rook: { name: 'Tour Droite', story: 'La tour se déplace en ligne droite, vers l’avant et sur le côté.', task: 'Prends les trois bonbons !' },
      bishop: { name: 'Fou Diagonal', story: 'Le fou se déplace en diagonale, comme un escalier incliné.', task: 'Prends les bonbons et la petite pièce !' },
      queen: { name: 'Dame Puissante', story: 'La dame avance, va sur le côté et en diagonale. Elle fait tout !', task: 'Prends les bonbons et la petite pièce !' },
      king: { name: 'Roi Protégé', story: 'Le roi avance d’une case à la fois, dans tous les sens. Prends soin du roi !', task: 'Prends les bonbons et la petite pièce !' },
      check: { name: 'Échec avec la Dame', story: 'La dame puissante attaque le roi de loin. Mets la dame sur une case qui attaque le roi !', task: 'Mets le roi en échec !' },
      mate: { name: 'Échec et Mat !', story: 'Le roi noir est dans le coin. La dame et le roi blanc aident : ferme le coin !', task: 'Fais échec et mat !' },
            free: { name: 'Jeu Libre', story: 'Déplace la pièce où tu veux. Pas de presse !', task: 'Prends les bonbons !' } } },
    ru: { title: 'Детский режим', subtitle: 'Играй и учи шахматы!', map: 'Карта уровней', freePlay: 'Свободная игра', listen: 'Слушать', stop: 'Стоп', soundOn: 'Звук включён', soundOff: 'Звук выключён', back: 'Назад', again: 'Играть снова', next: 'Следующий уровень', wellDone: 'Молодец!', tryAgain: 'Попробуй ещё раз. У тебя получится!', tapPiece: 'Нажми на свою фигуру.', tapDest: 'Нажми на цветную клетку.', collected: 'Ты взял!', captured: 'Ты поймал фигурку!', allCollected: 'Ты собрал всё! Поздравляем!', checkMsg: 'Шах! Ты атаковал короля!', mateMsg: 'Мат! Ты поймал короля!', choosePiece: 'Выбери фигуру для игры:', moreSweets: 'Ещё сладости', boardLabel: 'Доска детского режима', soon: 'Скоро', locked: 'Закончи предыдущий уровень, чтобы открыть этот.', memory: 'Игра на память', memoryTask: 'Переверни две карты и найди пару!', memoryWin: 'Пара найдена!', memoryDone: 'Ты нашёл все пары! Поздравляем!', diploma: 'Мой диплом', diplomaMsg: 'Поздравляем! Ты прошёл Детскую карту!', diplomaBtn: 'Смотреть диплом', starsWord: 'звёзды', pieceNames: { p: 'Храбрая пешка', n: 'Прыгающий конь', r: 'Прямая ладья', b: 'Диагональный слон', q: 'Сильная ферзя', k: 'Защищённый король' }, lessons: {
      pawn: { name: 'Храбрая пешка', story: 'Пешка идёт медленно, по одной клетке, всегда вперёд.', task: 'Собери все три сладости!' },
      knight: { name: 'Прыгающий конь', story: 'Конь прыгает через всё: две клетки и одна вбок.', task: 'Собери сладости и фигурку!' },
      rook: { name: 'Прямая ладья', story: 'Ладья ходит по прямой линии, вперёд и вбок.', task: 'Собери все три сладости!' },
      bishop: { name: 'Диагональный слон', story: 'Слон ходит по диагонали, как наклонная лестница.', task: 'Собери сладости и фигурку!' },
      queen: { name: 'Сильная ферзя', story: 'Ферзя ходит вперёд, вбок и по диагонали. Она умеет всё!', task: 'Собери сладости и фигурку!' },
      king: { name: 'Защищённый король', story: 'Король ходит по одной клетке, в любую сторону. Береги короля!', task: 'Собери сладости и фигурку!' },
      check: { name: 'Шах ферзём', story: 'Сильный ферзь атакует короля издалека. Поставь ферзя на клетку, откуда он атакует короля!', task: 'Поставь королю шах!' },
      mate: { name: 'Мат!', story: 'Чёрный король в углу. Ферзь и белый король помогают: закрой угол!', task: 'Поставь мат!' },
            free: { name: 'Свободная игра', story: 'Двигай фигуру куда хочешь. Не торопись!', task: 'Собери сладости!' } } },
    de: { title: 'Kindermodus', subtitle: 'Spiele und lerne Schach!', map: 'Level-Karte', freePlay: 'Freies Spiel', listen: 'Anhören', stop: 'Stopp', soundOn: 'Ton an', soundOff: 'Ton aus', back: 'Zurück', again: 'Nochmal spielen', next: 'Nächstes Level', wellDone: 'Gut gemacht!', tryAgain: 'Versuch es noch einmal. Du schaffst das!', tapPiece: 'Tippe auf deine Figur.', tapDest: 'Tippe auf ein farbiges Feld.', collected: 'Geschafft!', captured: 'Du hast die kleine Figur gefangen!', allCollected: 'Du hast alles! Herzlichen Glückwunsch!', checkMsg: 'Schach! Du hast den König angegriffen!', mateMsg: 'Schachmatt! Du hast den König erwischt!', choosePiece: 'Wähle eine Figur zum Spielen:', moreSweets: 'Mehr Süßigkeiten', boardLabel: 'Brett im Kindermodus', soon: 'Bald verfügbar', locked: 'Beende das vorherige Level, um dieses zu öffnen.', memory: 'Memory-Spiel', memoryTask: 'Drehe zwei Karten um und finde das Paar!', memoryWin: 'Paar gefunden!', memoryDone: 'Du hast alle Paare gefunden! Glückwunsch!', diploma: 'Mein Diplom', diplomaMsg: 'Herzlichen Glückwunsch! Du hast die Kinderkarte beendet!', diplomaBtn: 'Mein Diplom ansehen', starsWord: 'Sterne', pieceNames: { p: 'Tapferer Bauer', n: 'Springender Springer', r: 'Gerader Turm', b: 'Diagonalläufer', q: 'Mächtige Dame', k: 'Geschützter König' }, lessons: {
      pawn: { name: 'Tapferer Bauer', story: 'Der Bauer geht langsam, ein Feld nach dem anderen, immer vorwärts.', task: 'Hole alle drei Süßigkeiten!' },
      knight: { name: 'Springender Springer', story: 'Der Springer springt über alles: zwei Felder und eines zur Seite.', task: 'Hole die Süßigkeiten und die kleine Figur!' },
      rook: { name: 'Gerader Turm', story: 'Der Turm bewegt sich in gerader Linie, vorwärts und seitwärts.', task: 'Hole alle drei Süßigkeiten!' },
      bishop: { name: 'Diagonalläufer', story: 'Der Läufer bewegt sich diagonal, wie eine schräge Treppe.', task: 'Hole die Süßigkeiten und die kleine Figur!' },
      queen: { name: 'Mächtige Dame', story: 'Die Dame geht vorwärts, seitwärts und diagonal. Sie kann alles!', task: 'Hole die Süßigkeiten und die kleine Figur!' },
      king: { name: 'Geschützter König', story: 'Der König geht ein Feld nach dem anderen, in jede Richtung. Pass auf den König auf!', task: 'Hole die Süßigkeiten und die kleine Figur!' },
      check: { name: 'Schach mit der Dame', story: 'Die mächtige Dame greift den König von weit weg an. Stelle die Dame auf ein Feld, von dem aus sie den König angreift!', task: 'Gib dem König Schach!' },
      mate: { name: 'Schachmatt!', story: 'Der schwarze König steht in der Ecke. Dame und weißer König helfen: schließe die Ecke!', task: 'Gib Schachmatt!' },
            free: { name: 'Freies Spiel', story: 'Bewege die Figur, wohin du willst. Keine Eile!', task: 'Hole die Süßigkeiten!' } } },
    hi: { title: 'बच्चों का मोड', subtitle: 'खेलो और शतरंज सीखो!', map: 'स्तर का नक्शा', freePlay: 'मुक्त खेल', listen: 'सुनो', stop: 'रोको', soundOn: 'ध्वनि चालू', soundOff: 'ध्वनि बंद', back: 'वापस', again: 'फिर खेलो', next: 'अगला स्तर', wellDone: 'बहुत बढ़िया!', tryAgain: 'फिर कोशिश करो। तुम कर सकते हो!', tapPiece: 'अपने मोहरे पर टैप करो।', tapDest: 'रंगीन खाने पर टैप करो।', collected: 'मिल गया!', captured: 'छोटा मोहरा पकड़ लिया!', allCollected: 'सब कुछ मिल गया! बधाई हो!', checkMsg: 'शह! आपने राजा पर हमला किया!', mateMsg: 'शह-मात! आपने राजा को पकड़ लिया!', choosePiece: 'खेलने के लिए मोहरा चुनो:', moreSweets: 'और मिठाइयाँ', boardLabel: 'बच्चों के मोड का बोर्ड', soon: 'जल्द आ रहा है', locked: 'इसे खोलने के लिए पिछला स्तर पूरा करो।', memory: 'याद का खेल', memoryTask: 'दो कार्ड पलटो और जोड़ा ढूँढो!', memoryWin: 'जोड़ा मिला!', memoryDone: 'आपने सारे जोड़े ढूँढ लिए! बधाई हो!', diploma: 'मेरा प्रमाणपत्र', diplomaMsg: 'बधाई हो! आपने बच्चों का नक्शा पूरा कर लिया!', diplomaBtn: 'मेरा प्रमाणपत्र देखो', starsWord: 'तारे', pieceNames: { p: 'बहादुर प्यादा', n: 'कूदने वाला घोड़ा', r: 'सीधा हाथी', b: 'तिरछा ऊँट', q: 'शक्तिशाली वज़ीर', k: 'संरक्षित राजा' }, lessons: {
      pawn: { name: 'बहादुर प्यादा', story: 'प्यादा धीरे-धीरे चलता है, एक खाना एक बार, हमेशा आगे।', task: 'तीनों मिठाइयाँ लो!' },
      knight: { name: 'कूदने वाला घोड़ा', story: 'घोड़ा सबके ऊपर से कूदता है: दो खाने और एक बगल में।', task: 'मिठाइयाँ और छोटा मोहरा लो!' },
      rook: { name: 'सीधा हाथी', story: 'हाथी सीधी रेखा में चलता है, आगे और बगल में।', task: 'तीनों मिठाइयाँ लो!' },
      bishop: { name: 'तिरछा ऊँट', story: 'ऊँट तिरछा चलता है, जैसे टेढ़ी सीढ़ी।', task: 'मिठाइयाँ और छोटा मोहरा लो!' },
      queen: { name: 'शक्तिशाली वज़ीर', story: 'वज़ीर आगे, बगल में और तिरछा चलती है। वह सब कर सकती है!', task: 'मिठाइयाँ और छोटा मोहरा लो!' },
      king: { name: 'संरक्षित राजा', story: 'राजा एक खाना एक बार, किसी भी दिशा में चलता है। राजा का ध्यान रखो!', task: 'मिठाइयाँ और छोटा मोहरा लो!' },
      check: { name: 'वज़ीर से शह', story: 'शक्तिशाली वज़ीर राजा पर दूर से हमला करती है। वज़ीर को ऐसे खाने पर रखो जहाँ से वह राजा पर हमला करे!', task: 'राजा को शह दो!' },
      mate: { name: 'शह-मात!', story: 'काला राजा कोने में है। वज़ीर और सफ़ेद राजा मदद करते हैं: कोना बंद करो!', task: 'शह-मात दो!' },
            free: { name: 'मुक्त खेल', story: 'मोहरा जहाँ चाहो वहाँ ले जाओ। कोई जल्दी नहीं!', task: 'मिठाइयाँ लो!' } } },
    zh: { title: '儿童模式', subtitle: '一起玩国际象棋吧！', map: '关卡地图', freePlay: '自由玩', listen: '听一听', stop: '停止', soundOn: '声音开', soundOff: '声音关', back: '返回', again: '再玩一次', next: '下一关', wellDone: '太棒了！', tryAgain: '再试一次，你可以的！', tapPiece: '点一点你的棋子。', tapDest: '点一个彩色格子。', collected: '拿到了！', captured: '抓到小棋子啦！', allCollected: '全拿到了！真棒！', checkMsg: '将军！你攻击了国王！', mateMsg: '将杀！你抓到国王啦！', choosePiece: '选一个棋子来玩：', moreSweets: '更多糖果', boardLabel: '儿童模式棋盘', soon: '马上就来', locked: '先完成上一关才能打开这一关。', memory: '记忆游戏', memoryTask: '翻开两张牌，找到一样的一对！', memoryWin: '找到一对啦！', memoryDone: '你找到所有牌啦！真棒！', diploma: '我的奖状', diplomaMsg: '恭喜！你完成了儿童地图！', diplomaBtn: '看我的奖状', starsWord: '星星', pieceNames: { p: '勇敢的小兵', n: '跳跳马', r: '直线车', b: '斜线主教', q: '强大的女王', k: '受保护的国王' }, lessons: {
      pawn: { name: '勇敢的小兵', story: '小兵走得很慢，一次走一格，一直往前走。', task: '拿走三个糖果！' },
      knight: { name: '跳跳马', story: '马能跳过所有棋子：走两格，再横走一格。', task: '拿走糖果和小棋子！' },
      rook: { name: '直线车', story: '车走直线：往前走，也可以横着走。', task: '拿走三个糖果！' },
      bishop: { name: '斜线主教', story: '主教走斜线，像爬斜斜的楼梯。', task: '拿走糖果和小棋子！' },
      queen: { name: '强大的女王', story: '女王可以往前、横着和斜着走。她什么都会！', task: '拿走糖果和小棋子！' },
      king: { name: '受保护的国王', story: '国王一次走一格，往任何方向都可以。要保护好国王！', task: '拿走糖果和小棋子！' },
      check: { name: '女王将军', story: '强大的女王从远处攻击国王。把女王放到能攻击国王的格子上！', task: '给国王将军！' },
      mate: { name: '将杀！', story: '黑国王在角落里。女王和白国王来帮忙：堵住角落！', task: '将杀！' },
      free: { name: '自由玩', story: '把棋子移到你想去的地方。不用着急！', task: '拿走糖果！' } } },
    uk: { title: 'Дитячий режим', subtitle: 'Грай і вивчай шахи!', map: 'Карта рівнів', freePlay: 'Вільна гра', listen: 'Слухати', stop: 'Стоп', soundOn: 'Звук увімкнено', soundOff: 'Звук вимкнено', back: 'Назад', again: 'Грати ще', next: 'Наступний рівень', wellDone: 'Чудово!', tryAgain: 'Спробуй ще раз. У тебе вийде!', tapPiece: 'Торкнися своєї фігури.', tapDest: 'Торкнися кольорової клітинки.', collected: 'Ти взяв!', captured: 'Ти впіймав фігурку!', allCollected: 'Ти зібрав усе! Вітаю!', checkMsg: 'Шах! Ти атакував короля!', mateMsg: 'Мат! Ти впіймав короля!', choosePiece: 'Обери фігуру для гри:', moreSweets: 'Ще солодощів', boardLabel: 'Дошка дитячого режиму', soon: 'Скоро', locked: 'Заверши попередній рівень, щоб відкрити цей.', memory: 'Гра на пам’ять', memoryTask: 'Переверни дві картки й знайди пару!', memoryWin: 'Знайшов пару!', memoryDone: 'Ти знайшов усі пари! Вітаю!', diploma: 'Мій диплом', diplomaMsg: 'Вітаю! Ти пройшов Дитячу карту!', diplomaBtn: 'Дивитися мій диплом', starsWord: 'зірок', pieceNames: { p: 'Хоробрий пішак', n: 'Стрибаючий кінь', r: 'Пряма тура', b: 'Діагональний слон', q: 'Потужний ферзь', k: 'Захищений король' }, lessons: {
      pawn: { name: 'Хоробрий пішак', story: 'Пішак іде повільно, по одній клітинці, завжди вперед.', task: 'Збери всі три солодощі!' },
      knight: { name: 'Стрибаючий кінь', story: 'Кінь стрибає через усе: дві клітинки й одна вбік.', task: 'Збери солодощі та фігурку!' },
      rook: { name: 'Пряма тура', story: 'Тура ходить по прямій лінії, вперед і вбік.', task: 'Збери всі три солодощі!' },
      bishop: { name: 'Діагональний слон', story: 'Слон ходить по діагоналі, як похилі сходи.', task: 'Збери солодощі та фігурку!' },
      queen: { name: 'Потужний ферзь', story: 'Ферзь ходить уперед, убік і по діагоналі. Він уміє все!', task: 'Збери солодощі та фігурку!' },
      king: { name: 'Захищений король', story: 'Король ходить по одній клітинці в будь-який бік. Бережи короля!', task: 'Збери солодощі та фігурку!' },
      check: { name: 'Шах ферзем', story: 'Потужний ферзь атакує короля здалека. Постав ферзя на клітинку, звідки він атакує короля!', task: 'Постав королю шах!' },
      mate: { name: 'Мат!', story: 'Чорний король у кутку. Ферзь і білий король допомагають: закрий кут!', task: 'Постав мат!' },
      free: { name: 'Вільна гра', story: 'Рухай фігуру куди хочеш. Не поспішай!', task: 'Збери солодощі!' } } },
    tr: { title: 'Çocuk Modu', subtitle: 'Oyna ve satrancı öğren!', map: 'Seviye Haritası', freePlay: 'Serbest Oyun', listen: 'Dinle', stop: 'Durdur', soundOn: 'Ses açık', soundOff: 'Ses kapalı', back: 'Geri', again: 'Tekrar Oyna', next: 'Sonraki Seviye', wellDone: 'Aferin!', tryAgain: 'Tekrar dene. Yapabilirsin!', tapPiece: 'Taşına dokun.', tapDest: 'Renkli bir kareye dokun.', collected: 'Aldın!', captured: 'Küçük taşı yakaladın!', allCollected: 'Hepsini topladın! Harikasın!', checkMsg: 'Şah! Krala saldırdın!', mateMsg: 'Mat! Kralı yakaladın!', choosePiece: 'Oynamak için bir taş seç:', moreSweets: 'Daha fazla şeker', boardLabel: 'Çocuk Modu tahtası', soon: 'Yakında', locked: 'Bunu açmak için önceki seviyeyi bitir.', memory: 'Hafıza Oyunu', memoryTask: 'İki kart çevir ve çifti bul!', memoryWin: 'Çifti buldun!', memoryDone: 'Tüm çiftleri buldun! Harikasın!', diploma: 'Diplomam', diplomaMsg: 'Tebrikler! Çocuk Haritasını bitirdin!', diplomaBtn: 'Diplomamı gör', starsWord: 'yıldız', pieceNames: { p: 'Cesur Piyon', n: 'Zıplayan At', r: 'Düz Kale', b: 'Çapraz Fil', q: 'Güçlü Vezir', k: 'Korunan Kral' }, lessons: {
      pawn: { name: 'Cesur Piyon', story: 'Piyon yavaş yürür, her seferinde bir kare, hep ileri.', task: 'Üç şekeri de al!' },
      knight: { name: 'Zıplayan At', story: 'At her şeyin üstünden atlar: iki kare ve bir yana.', task: 'Şekerleri ve küçük taşı al!' },
      rook: { name: 'Düz Kale', story: 'Kale düz çizgide yürür, ileri ve yana.', task: 'Üç şekeri de al!' },
      bishop: { name: 'Çapraz Fil', story: 'Fil çapraz yürür, eğik bir merdiven gibi.', task: 'Şekerleri ve küçük taşı al!' },
      queen: { name: 'Güçlü Vezir', story: 'Vezir ileri, yana ve çapraz yürür. Her şeyi yapar!', task: 'Şekerleri ve küçük taşı al!' },
      king: { name: 'Korunan Kral', story: 'Kral her seferinde bir kare, her yöne yürür. Kralı koru!', task: 'Şekerleri ve küçük taşı al!' },
      check: { name: 'Vezirle Şah', story: 'Güçlü vezir krala uzaktan saldırır. Veziri krala saldıracağı kareye koy!', task: 'Krala şah ver!' },
      mate: { name: 'Mat!', story: 'Siyah kral köşede. Vezir ve beyaz kral yardım eder: köşeyi kapat!', task: 'Mat yap!' },
      free: { name: 'Serbest Oyun', story: 'Taşı istediğin yere götür. Acele yok!', task: 'Şekerleri al!' } } },
    ar: { title: 'وضع الأطفال', subtitle: 'العب وتعلّم الشطرنج!', map: 'خريطة المستويات', freePlay: 'لعب حر', listen: 'استمع', stop: 'إيقاف', soundOn: 'الصوت يعمل', soundOff: 'الصوت متوقف', back: 'رجوع', again: 'العب مرة أخرى', next: 'المستوى التالي', wellDone: 'أحسنت!', tryAgain: 'حاول مرة أخرى. أنت تستطيع!', tapPiece: 'المس القطعة الخاصة بك.', tapDest: 'المس مربعًا ملوّنًا.', collected: 'أخذتها!', captured: 'أمسكت بالقطعة الصغيرة!', allCollected: 'جمعت كل شيء! أحسنت!', checkMsg: 'كش! هاجمت الملك!', mateMsg: 'كش مات! أمسكت بالملك!', choosePiece: 'اختر قطعة للعب:', moreSweets: 'المزيد من الحلوى', boardLabel: 'لوحة وضع الأطفال', soon: 'قريبًا', locked: 'أنهِ المستوى السابق لفتح هذا.', memory: 'لعبة الذاكرة', memoryTask: 'اقلب بطاقتين واعثر على الزوج!', memoryWin: 'وجدت الزوج!', memoryDone: 'وجدت كل الأزواج! أحسنت!', diploma: 'شهادتي', diplomaMsg: 'مبروك! أكملت خريطة الأطفال!', diplomaBtn: 'عرض شهادتي', starsWord: 'نجوم', pieceNames: { p: 'البيدق الشجاع', n: 'الحصان القافز', r: 'القلعة المستقيمة', b: 'الفيل القطري', q: 'الوزير القوي', k: 'الملك المحمي' }, lessons: {
      pawn: { name: 'البيدق الشجاع', story: 'البيدق يمشي ببطء، مربعًا واحدًا في كل مرة، دائمًا إلى الأمام.', task: 'اجمع الحلوى الثلاث!' },
      knight: { name: 'الحصان القافز', story: 'الحصان يقفز فوق كل شيء: مربعان وواحد إلى الجانب.', task: 'اجمع الحلوى والقطعة الصغيرة!' },
      rook: { name: 'القلعة المستقيمة', story: 'القلعة تمشي في خط مستقيم، إلى الأمام وإلى الجانب.', task: 'اجمع الحلوى الثلاث!' },
      bishop: { name: 'الفيل القطري', story: 'الفيل يمشي قطريًا، مثل الدرج المائل.', task: 'اجمع الحلوى والقطعة الصغيرة!' },
      queen: { name: 'الوزير القوي', story: 'الوزير يمشي إلى الأمام وإلى الجانب وقطريًا. هو يفعل كل شيء!', task: 'اجمع الحلوى والقطعة الصغيرة!' },
      king: { name: 'الملك المحمي', story: 'الملك يمشي مربعًا واحدًا في كل مرة، في أي اتجاه. اعتنِ بالملك!', task: 'اجمع الحلوى والقطعة الصغيرة!' },
      check: { name: 'كش بالوزير', story: 'الوزير القوي يهاجم الملك من بعيد. ضع الوزير في مربع يهاجم الملك!', task: 'اعطِ الملك كش!' },
      mate: { name: 'كش مات!', story: 'الملك الأسود في الزاوية. الوزير والملك الأبيض يساعدان: أغلق الزاوية!', task: 'اعطِ كش مات!' },
      free: { name: 'لعب حر', story: 'حرّك القطعة أينما تريد. لا عجلة!', task: 'اجمع الحلوى!' } } }
  };

  // --- Fases jogáveis (coordenadas: arquivo 0-7 = a-h, fileira 0-7 = 1-8) ---
  var LESSONS = [
    { id: 'pawn', piece: 'wP', at: [4, 1], sweets: [[4, 3], [4, 5], [4, 6]], foes: [], par: 5 },
    { id: 'knight', piece: 'wN', at: [6, 0], sweets: [[5, 2], [4, 4], [6, 5]], foes: [[3, 3]], par: 6 },
    { id: 'rook', piece: 'wR', at: [0, 0], sweets: [[0, 4], [4, 4], [7, 4]], foes: [], par: 3 },
    { id: 'bishop', piece: 'wB', at: [2, 0], sweets: [[4, 2], [6, 4], [7, 5]], foes: [[1, 1]], par: 4 },
    { id: 'queen', piece: 'wQ', at: [3, 0], sweets: [[3, 4], [7, 4], [7, 0]], foes: [[5, 2]], par: 4 },
    { id: 'king', piece: 'wK', at: [4, 0], sweets: [[4, 1], [5, 2], [6, 3]], foes: [[4, 2]], par: 4 },
    // Fatia 3: xeque simples (dama ataca o rei preto em e8 sem
    // capturá-lo) e xeque-mate simples (dama b6->b7#, rei branco
    // em c7 fechando o canto). kingAt/friendAt são cenário fixo:
    // bloqueiam o caminho e nunca são capturados.
    { id: 'check', piece: 'wQ', at: [3, 0], sweets: [[3, 4], [7, 4]], foes: [], kingAt: [4, 7], goalKind: 'check', par: 2 },
    { id: 'mate', piece: 'wQ', at: [1, 5], sweets: [], foes: [], kingAt: [0, 7], friendAt: [2, 6], goalSq: [1, 6], goalKind: 'mate', par: 1 }
  ];
  var FREE_SPOTS = [[2, 2], [5, 2], [3, 5], [6, 5], [4, 3]];
  // Baralho da memória (fatia 4, Beta 234): ordem fixa com
  // cada peça exatamente duas vezes (6 pares, 12 cartas).
  var MEMORY_DECK = ['wP', 'wN', 'wQ', 'wP', 'wK', 'wB', 'wN', 'wR', 'wB', 'wQ', 'wR', 'wK'];

  var root = null;
  var state = null;        // fase atual {lessonId, pieceAt, sweets:Set, foes:Set, selected, moves}
  var progress = null;     // salvo por conta
  var progressOwner = '';  // Ciclo 7: dono (minusculas) do progresso em memoria
  var progressDiskExisted = false;
  var progressDeletedOwner = '';  // chave apagada (logout outra aba): nao ressuscita
  var sessionMismatchFor = '';  // Ciclo 7: 409 trava o sync desta conta
  var audioCtx = null;

  function bridge() {
    try { return window.__capybaraStudyState ? window.__capybaraStudyState() : null; } catch (e) { return null; }
  }
  function lang() {
    var b = bridge();
    var l = b && b.language;
    return TEXT[l] ? l : 'pt';  // Beta 241: Kids traduzido nos +4 idiomas (fatia 2); ramo en da Beta 240 sai
  }
  function t() { return TEXT[lang()]; }
  function storageKey() {
    var b = bridge();
    var user = (b && b.username) || 'local';
    // Ciclo 6 (P1-1): chave em minusculas, igual Estudos; a forma
    // crua antiga migra em loadProgress sem perder o progresso.
    return 'capybara-kids-v1:' + String(user).toLowerCase();
  }
  function legacyStorageKey() {
    var b = bridge();
    var user = (b && b.username) || 'local';
    return 'capybara-kids-v1:' + user;
  }
  function loadProgress() {
    progress = { stars: {}, done: {}, sound: true, memoryDone: false };
    // Ciclo 7: progresso em memoria tem dono; listener online/sync
    // da conta anterior nao posta na conta nova (troca sem reload).
    var bridgeNow = bridge();
    progressOwner = String((bridgeNow && bridgeNow.username) || 'local').toLowerCase();
    progressDiskExisted = false;
    progressDeletedOwner = '';
    if (typeof sessionMismatchFor === 'undefined') sessionMismatchFor = '';
    try {
      if (!window.localStorage) return;
      // Ciclo 6 (P1-1): funde a chave antiga (caixa crua) na nova
      // (minusculas) e apaga a antiga -- dono nao perde progresso.
      var keys = [storageKey()];
      if (legacyStorageKey() !== keys[0]) keys.push(legacyStorageKey());
      var migrated = false;
      keys.forEach(function (key) {
        var raw = window.localStorage.getItem(key);
        if (!raw) return;
        progressDiskExisted = true;
        var parsed = JSON.parse(raw);
        if (!parsed || typeof parsed !== 'object') return;
        if (parsed.done && typeof parsed.done === 'object') {
          Object.keys(parsed.done).forEach(function (id) {
            if (parsed.done[id]) progress.done[id] = true;
          });
        }
        if (parsed.stars && typeof parsed.stars === 'object') {
          Object.keys(parsed.stars).forEach(function (id) {
            var stars = Number(parsed.stars[id]) || 0;
            if (stars > (progress.stars[id] || 0)) progress.stars[id] = stars;
          });
        }
        if (parsed.sound === false) progress.sound = false;
        if (parsed.memoryDone === true) progress.memoryDone = true;
        if (key !== keys[0]) migrated = true;
      });
      if (migrated) {
        try {
          window.localStorage.setItem(keys[0], JSON.stringify(progress));
          window.localStorage.removeItem(legacyStorageKey());
        } catch (e) {
          // Ciclo 8: quota avisa e a chave antiga fica (sem perda).
          if (isQuotaError(e)) noteStudyNotice('quota');
        }
      }
    } catch (e) { /* aparelho sem storage: progresso só na memória */ }
  }
  // Ciclo 7 (multi-aba): reler-e-fundir antes de gravar -- uniao de
  // fases, maximo de estrelas, OR da memoria; som do disco vence,
  // exceto quando a gravacao e o proprio toggle (soundToggle).
  function mergeDiskProgress(disk, soundToggle) {
    if (!progress || !disk || typeof disk !== 'object') return false;
    var changed = false;
    if (disk.done && typeof disk.done === 'object') {
      Object.keys(disk.done).forEach(function (id) {
        if (disk.done[id] && !progress.done[id]) { progress.done[id] = true; changed = true; }
      });
    }
    if (disk.stars && typeof disk.stars === 'object') {
      Object.keys(disk.stars).forEach(function (id) {
        var stars = Number(disk.stars[id]) || 0;
        if (stars > (progress.stars[id] || 0)) { progress.stars[id] = stars; changed = true; }
      });
    }
    if (disk.memoryDone === true && !progress.memoryDone) {
      progress.memoryDone = true; changed = true;
    }
    if (!soundToggle && typeof disk.sound === 'boolean' && disk.sound !== progress.sound) {
      progress.sound = disk.sound; changed = true;
    }
    return changed;
  }
  function readDiskProgress() {
    try {
      if (!window.localStorage) return null;
      var raw = window.localStorage.getItem(storageKey());
      return raw === null ? null : JSON.parse(raw);
    } catch (e) { return null; }
  }
  function ownerMatchesBridge() {
    var b = bridge();
    var user = String((b && b.username) || 'local').toLowerCase();
    return !!progress && progressOwner === user;
  }
  function noteSessionMismatch(user) {
    sessionMismatchFor = String(user || '').toLowerCase();
    var b = bridge();
    if (b && typeof b.onSessionMismatch === 'function') {
      try { b.onSessionMismatch(); } catch (e) { /* aviso opcional */ }
    }
  }
  // Ciclo 8: ponte unica de avisos (quota/auth) e de sync
  // concluido (badge/diploma); template deduplica 1x/sessao.
  var noteStudyNotice = function (kind) {
    var b = bridge();
    if (b && typeof b.onStudyNotice === 'function') {
      try { b.onStudyNotice(kind); } catch (e) { /* aviso opcional */ }
    }
  };
  var noteStudySynced = function (info) {
    var b = bridge();
    if (b && typeof b.onStudySynced === 'function') {
      try { b.onStudySynced(info); } catch (e) { /* badge opcional */ }
    }
  };
  var isQuotaError = function (e) {
    return !!e && (e.name === 'QuotaExceededError' ||
      e.name === 'NS_ERROR_DOM_QUOTA_REACHED' ||
      e.code === 22 || e.code === 1014);
  };
  function saveProgress(soundToggle) {
    if (!progress || !ownerMatchesBridge()) return;  // Ciclo 7: dono divergiu
    var disk = readDiskProgress();
    if (disk === null) {
      if (progressDiskExisted || progressDeletedOwner === progressOwner) {
        progressDeletedOwner = progressOwner;
        return;  // apagado no logout: nao ressuscita
      }
    } else {
      progressDiskExisted = true;
      if (progressDeletedOwner === progressOwner) progressDeletedOwner = '';
      mergeDiskProgress(disk, !!soundToggle);
    }
    try {
      if (window.localStorage) {
        window.localStorage.setItem(storageKey(), JSON.stringify(progress));
        progressDiskExisted = true;
      }
    } catch (e) {
      if (isQuotaError(e)) noteStudyNotice('quota');  // Ciclo 8
    }
    syncProgressToServer();
  }
  function convergeFromDisk() {
    if (!progress || !ownerMatchesBridge()) return;
    var disk = readDiskProgress();
    if (disk === null) {
      if (progressDiskExisted) progressDeletedOwner = progressOwner;
      return;
    }
    progressDiskExisted = true;
    if (progressDeletedOwner === progressOwner) progressDeletedOwner = '';
    if (mergeDiskProgress(disk, false) && !state) renderMap();
    syncProgressToServer();
  }
  // Beta 289 (fila Kids/ABC): progresso tambem na conta (rota
  // /studies/learning-progress, whitelist no servidor). O aparelho
  // continua sendo a fonte imediata; o servidor funde uniao/maximo.
  // Convidado/sem conta nao sincroniza; falha de rede e silenciosa
  // (o proximo save/open tenta de novo). So envia quando o conteudo
  // muda, para o liga/desliga do som nao gastar requisicao.
  // Ciclo 6 (P1-3): fetch de sync/pull com timeout -- rede
  // pendurada nao trava o sync pela sessao inteira.
  function fetchWithTimeout(url, options) {
    var controller = typeof AbortController !== 'undefined' ? new AbortController() : null;
    var opts = options || {};
    if (controller) opts.signal = controller.signal;
    var timer = setTimeout(function () {
      if (controller) { try { controller.abort(); } catch (e) {} }
    }, 12000);
    return window.fetch(url, opts).then(function (r) {
      clearTimeout(timer); return r;
    }, function (e) { clearTimeout(timer); throw e; });
  }
  var lastSyncedKey = '';
  function syncPayload() {
    var done = Object.keys(progress.done).filter(function (id) { return progress.done[id]; });
    if (progress.memoryDone && done.indexOf('memory') === -1) done.push('memory');
    return { kids: { done: done, stars: progress.stars || {} } };
  }
  function syncProgressToServer() {
    try {
      var b = bridge();
      var user = b && b.username;
      if (!user || String(user).toLowerCase() === 'guest' || !window.fetch) return;
      if (!ownerMatchesBridge()) return;  // Ciclo 7: memoria de outra conta
      if (sessionMismatchFor === String(user).toLowerCase()) return;
      var payload = syncPayload();
      payload.username = user;  // Ciclo 7: declara o dono da tela
      var key = user + ':' + JSON.stringify(payload);
      if (key === lastSyncedKey) return;
      lastSyncedKey = key;
      fetchWithTimeout('/studies/learning-progress', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }).then(function (r) {
        if (r.status === 409) {
          return r.json().catch(function () { return null; }).then(function (data) {
            if (data && data.code === 'session_owner_mismatch') noteSessionMismatch(user);
            if (lastSyncedKey === key) lastSyncedKey = '';  // sem ack
          });
        }
        if (r.status === 401) noteStudyNotice('auth');  // Ciclo 8
        // Ciclo 6 (P1-2): ack tardio so limpa a propria chave.
        if (!r.ok) { if (lastSyncedKey === key) lastSyncedKey = ''; return null; }
        // Ciclo 8: badge/diploma na hora apos POST ok com mudanca.
        var nowBridge = bridge();
        if (nowBridge && nowBridge.username === user) {
          noteStudySynced({ acked: payload.kids.done.length,
                            newly_completed: [], complete: true });
        }
        return r.json().catch(function () { return null; });
      }).then(function (data) {
        // Ciclo 7: resposta traz o fundido do servidor (outra aba/
        // aparelho) -- funde sem repostar o que ja veio dele.
        if (!data || !data.kids || !ownerMatchesBridge()) return;
        var now = bridge();
        if (!now || now.username !== user) return;
        var serverDisk = { done: {}, stars: data.kids.stars || {},
                           memoryDone: false, sound: progress.sound };
        (data.kids.done || []).forEach(function (id) {
          if (id === 'memory') serverDisk.memoryDone = true;
          else serverDisk.done[id] = true;
        });
        if (mergeDiskProgress(serverDisk, true)) {
          try { if (window.localStorage) window.localStorage.setItem(storageKey(), JSON.stringify(progress)); } catch (e) { if (isQuotaError(e)) noteStudyNotice('quota'); }
          if (!state) renderMap();
        }
        var mergedPayload = syncPayload(); mergedPayload.username = user;
        lastSyncedKey = user + ':' + JSON.stringify(mergedPayload);
      }).catch(function () {
        if (lastSyncedKey === key) lastSyncedKey = '';
      });
    } catch (e) { /* opcional */ }
  }
  function loadProgressFromServer() {
    try {
      var b = bridge();
      var user = b && b.username;
      if (!user || String(user).toLowerCase() === 'guest' || !window.fetch) return;
      if (typeof ownerMatchesBridge === 'function' && !ownerMatchesBridge()) return;
      if (typeof sessionMismatchFor !== 'undefined' &&
          sessionMismatchFor === String(user).toLowerCase()) return;
      // Ciclo 8: dono so na query (header nao-ASCII quebra fetch).
      fetchWithTimeout('/studies/learning-progress?username=' + encodeURIComponent(user))
        .then(function (r) {
          if (r.status === 401) { noteStudyNotice('auth'); return null; }
          if (r.status === 409) {
            return r.json().catch(function () { return null; }).then(function (data) {
              if (data && data.code === 'session_owner_mismatch' &&
                  typeof noteSessionMismatch === 'function') noteSessionMismatch(user);
              return null;  // nao funde nem posta
            });
          }
          return r.ok ? r.json() : null;
        })
        .then(function (data) {
          // Ciclo 6 (P1-2): resposta da conta anterior nao funde
          // nem posta na conta atual (troca sem reload).
          var now = bridge();
          if (!now || now.username !== user) return;
          if (!data || !data.kids || !progress) return;
          if (typeof mergeDiskProgress === 'function') {
            mergeDiskProgress(readDiskProgress(), false);  // Ciclo 7: disco antes de gravar
          }
          var changed = false;
          (data.kids.done || []).forEach(function (id) {
            if (id === 'memory') {
              if (!progress.memoryDone) { progress.memoryDone = true; changed = true; }
            } else if (!progress.done[id]) { progress.done[id] = true; changed = true; }
          });
          Object.keys(data.kids.stars || {}).forEach(function (id) {
            var stars = Number(data.kids.stars[id]) || 0;
            if (stars > (progress.stars[id] || 0)) { progress.stars[id] = stars; changed = true; }
          });
          if (changed) {
            try { if (window.localStorage) window.localStorage.setItem(storageKey(), JSON.stringify(progress)); } catch (e) { if (isQuotaError(e)) noteStudyNotice('quota'); }
            if (!state) renderMap();
          }
          noteStudySynced({ acked: 0, newly_completed: [], pull: true });
          syncProgressToServer();
        }).catch(function () { /* offline: vale o aparelho */ });
    } catch (e) { /* opcional */ }
  }
  // Ciclo 6 (P2-4): rede voltou com a tela aberta -> drena o
  // acumulado (GET funde e reposta), igual Estudos.
  try {
    window.addEventListener('online', function () {
      if (progress && ownerMatchesBridge()) loadProgressFromServer();
    });
    // Ciclo 7 (multi-aba): outra aba gravou/apagou; voltar p/ aba idem.
    window.addEventListener('storage', function (event) {
      if (event && progress && event.key === storageKey()) convergeFromDisk();
    });
    window.addEventListener('pageshow', function () { convergeFromDisk(); });
  } catch (e) { /* opcional */ }
  function unlocked(index) {
    if (index <= 0) return true;
    return !!progress.done[LESSONS[index - 1].id];
  }
  // Mapa Kids completo (todas as fases feitas): libera o diploma.
  function allDone() {
    return LESSONS.every(function (l) { return !!progress.done[l.id]; });
  }

  // --- Guia: Camargo de boina (Beta 290; antes era a capivara) ---
  function guideSvg() {
    return '<img class="kids-guide-svg" src="/static/camargo-guide.svg?v=beta357" alt="" draggable="false">';
  }
  function candySvg() {
    return '<svg class="kids-candy" viewBox="0 0 48 48" aria-hidden="true">' +
      '<path d="M6 24 L16 16 L16 32 Z" fill="#ff8fb3"/><path d="M42 24 L32 16 L32 32 Z" fill="#ff8fb3"/>' +
      '<circle cx="24" cy="24" r="10" fill="#ff5f8f"/><path d="M19 19 q5 5 0 10" stroke="#ffd3e2" stroke-width="3" fill="none" stroke-linecap="round"/></svg>';
  }
  function starSvg(filled) {
    return '<svg class="kids-star' + (filled ? ' filled' : '') + '" viewBox="0 0 48 48" aria-hidden="true">' +
      '<path d="M24 4 L30 18 L45 19 L33 28 L37 43 L24 35 L11 43 L15 28 L3 19 L18 18 Z"/></svg>';
  }
  function lockSvg() {
    return '<svg class="kids-lock" viewBox="0 0 48 48" aria-hidden="true"><rect x="10" y="20" width="28" height="22" rx="5" fill="#7c8aa5"/><path d="M16 20 v-6 a8 8 0 0 1 16 0 v6" fill="none" stroke="#7c8aa5" stroke-width="6"/><circle cx="24" cy="31" r="4" fill="#e8eef7"/></svg>';
  }
  // Diploma em SVG desenhado (fatia 4): moldura, estrela e fita.
  function diplomaSvg() {
    return '<svg class="kids-diploma-svg" viewBox="0 0 160 120" aria-hidden="true">' +
      '<rect x="6" y="8" width="148" height="104" rx="10" fill="#fffdf5" stroke="#ffb703" stroke-width="5"/>' +
      '<path d="M80 24 L87 41 L105 42 L91 53 L96 70 L80 60 L64 70 L69 53 L55 42 L73 41 Z" fill="#ffb703"/>' +
      '<rect x="34" y="80" width="92" height="6" rx="3" fill="#ff8fb3"/>' +
      '<path d="M72 86 l8 18 l8 -18 l-8 6 Z" fill="#ff5f8f"/></svg>';
  }

  // --- Som suave opcional (WebAudio, sem arquivos) ---
  function beep(freq, delay) {
    if (!progress.sound) return;
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!audioCtx) audioCtx = new AC();
      var osc = audioCtx.createOscillator();
      var gain = audioCtx.createGain();
      osc.type = 'sine';
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.12, audioCtx.currentTime + delay);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + delay + 0.22);
      osc.connect(gain); gain.connect(audioCtx.destination);
      osc.start(audioCtx.currentTime + delay);
      osc.stop(audioCtx.currentTime + delay + 0.25);
    } catch (e) { /* som é opcional: falha silenciosa */ }
  }
  function soundCollect() { beep(660, 0); beep(880, 0.12); }
  function soundWin() { beep(523, 0); beep(659, 0.12); beep(784, 0.24); beep(1046, 0.36); }

  // --- Ouvir a instrução (speechSynthesis quando disponível) ---
  // Narração (pedido de Gabriel 2026-12-12 19:47): escolher a melhor
  // voz do aparelho para o idioma (preferir vozes naturais/neurais
  // quando existirem), ritmo e tom por idioma e uma fala por frase
  // (pausa natural na pontuação). Sem voz compatível, o aparelho usa
  // a voz padrão dele; sem speechSynthesis, fica tudo em silêncio.
  var SPEECH_LANGS = { pt: 'pt-BR', en: 'en-US', es: 'es-ES', fr: 'fr-FR', ru: 'ru-RU', de: 'de-DE', hi: 'hi-IN', zh: 'zh-CN', uk: 'uk-UA', tr: 'tr-TR', ar: 'ar-EG' };  // Beta 240: +4 idiomas (fatia 1)
  var SPEECH_RATES = { pt: 0.95, en: 0.98, es: 0.95, fr: 0.95, ru: 0.92, de: 0.92, hi: 0.88, zh: 0.95, uk: 0.95, tr: 0.95, ar: 0.95 };  // Beta 240: +4 idiomas (fatia 1)
  function pickSpeechVoice(wanted) {
    try {
      var voices = window.speechSynthesis.getVoices() || [];
      var base = wanted.split('-')[0].toLowerCase();
      var cands = voices.filter(function (v) { return (v.lang || '').toLowerCase().indexOf(base) === 0; });
      if (!cands.length) return null;
      function score(v) {
        var name = (v.name || '').toLowerCase();
        var sc = 0;
        if (/natural|neural|premium|enhanced|google|microsoft/.test(name)) sc += 2;
        if (v.default) sc += 1;
        if ((v.lang || '').toLowerCase() === wanted.toLowerCase()) sc += 1;
        return sc;
      }
      cands.sort(function (a, b) { return score(b) - score(a); });
      return cands[0];
    } catch (e) { return null; }
  }
  // A lista de vozes costuma carregar depois: aquece uma vez só.
  try {
    if ('speechSynthesis' in window && window.speechSynthesis.getVoices) {
      window.speechSynthesis.getVoices();
      if (!window.speechSynthesis.onvoiceschanged) {
        window.speechSynthesis.onvoiceschanged = function () { window.speechSynthesis.getVoices(); };
      }
    }
  } catch (e) { /* opcional */ }
  // Beta 290: Ouvir e toggle de verdade -- segundo toque para a
  // fala na hora e o botao mostra tocando/parado (aria-pressed).
  var speaking = false;
  var speakGen = 0;
  function paintListen() {
    if (!root) return;
    var btn = root.querySelector('[data-action="listen"]');
    if (!btn) return;
    btn.textContent = speaking ? t().stop : t().listen;
    btn.setAttribute('aria-pressed', speaking ? 'true' : 'false');
    btn.classList.toggle('speaking', speaking);
  }
  function speak(text) {
    try {
      if (!('speechSynthesis' in window)) return;
      if (speaking) { stopSpeech(); return; }
      window.speechSynthesis.cancel();
      var wanted = SPEECH_LANGS[lang()] || 'pt-BR';
      var voice = pickSpeechVoice(wanted);
      var rate = SPEECH_RATES[lang()] || 0.95;
      // Beta 291 (checklist Claude): fila ENCADEADA, uma frase por
      // vez via onend, e atraso apos o cancel() -- no Android o
      // cancel() falha/engasga com varias frases enfileiradas de
      // uma vez, e a narracao continuava mesmo apos o Parar.
      var parts = (String(text || '').match(/[^.!?]+[.!?]*\s*/g) || [])
        .map(function (part) { return part.trim(); })
        .filter(function (part) { return !!part; });
      if (!parts.length) return;
      var gen = ++speakGen;
      speaking = true;
      paintListen();
      var index = 0;
      function speakNext() {
        if (gen !== speakGen) return;
        if (index >= parts.length) { speaking = false; paintListen(); return; }
        var u = new SpeechSynthesisUtterance(parts[index]);
        index += 1;
        u.lang = wanted;
        if (voice) u.voice = voice;
        u.rate = rate;
        u.pitch = 1.0;
        u.onend = u.onerror = function () { speakNext(); };
        window.speechSynthesis.speak(u);
      }
      setTimeout(speakNext, 90);
    } catch (e) { speaking = false; paintListen(); }
  }
  function stopSpeech() {
    speakGen += 1;
    speaking = false;
    try { if ('speechSynthesis' in window) window.speechSynthesis.cancel(); } catch (e) {}
    paintListen();
  }

  // --- Regras simples de movimento (mesma lógica nos dois módulos) ---
  function inside(f, r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }
  function key(f, r) { return f + ',' + r; }
  // alvos legais da peça em (f,r) dado o conjunto de casas ocupadas (bloqueios)
  function legalTargets(type, f, r, occupied) {
    var out = [];
    function slide(df, dr) {
      var nf = f + df, nr = r + dr;
      while (inside(nf, nr)) {
        var k = key(nf, nr);
        out.push([nf, nr]);
        if (occupied[k]) break;
        nf += df; nr += dr;
      }
    }
    if (type === 'p') { // peão branco: 1 para a frente; diagonal só sobre casa ocupada
      if (inside(f, r + 1) && !occupied[key(f, r + 1)]) out.push([f, r + 1]);
      [f - 1, f + 1].forEach(function (nf) {
        if (inside(nf, r + 1) && occupied[key(nf, r + 1)]) out.push([nf, r + 1]);
      });
    } else if (type === 'n') {
      [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]].forEach(function (d) {
        if (inside(f + d[0], r + d[1])) out.push([f + d[0], r + d[1]]);
      });
    } else if (type === 'k') {
      for (var df = -1; df <= 1; df++) for (var dr = -1; dr <= 1; dr++) {
        if ((df || dr) && inside(f + df, r + dr)) out.push([f + df, r + dr]);
      }
    } else {
      if (type === 'r' || type === 'q') { slide(1, 0); slide(-1, 0); slide(0, 1); slide(0, -1); }
      if (type === 'b' || type === 'q') { slide(1, 1); slide(1, -1); slide(-1, 1); slide(-1, -1); }
    }
    return out;
  }

  // --- Construção das telas ---
  function el(html) { var d = document.createElement('div'); d.innerHTML = html; return d.firstElementChild; }
  // Beta 289: data-piece igual ao tabuleiro online (P/p/R/r...) para o
  // CSS aplicar o mesmo offset fino por peca (capybara-learning.css).
  function pieceImg(code) {
    var piece = code.charAt(0) === 'w' ? code.charAt(1) : code.charAt(1).toLowerCase();
    return '<img src="/static/pieces/' + code + '.svg" alt="" draggable="false" data-piece="' + piece + '">';
  }

  function guideBubble(text) {
    return '<div class="kids-guide-row">' + guideSvg() +
      '<div class="kids-bubble" role="status" aria-live="polite"><strong class="kids-guide-name">Super GM Camargo</strong>' + text + '</div></div>';
  }

  function renderMap() {
    var L = t();
    var html = '<h4 class="kids-h">' + L.map + '</h4><div class="kids-trail">';
    LESSONS.forEach(function (lesson, i) {
      var open = unlocked(i);
      var stars = progress.stars[lesson.id] || 0;
      var starsHtml = '';
      for (var s = 0; s < 3; s++) starsHtml += starSvg(s < stars);
      html += '<button type="button" class="kids-phase' + (open ? '' : ' locked') + '" data-lesson="' + lesson.id + '" ' +
        (open ? '' : 'disabled aria-disabled="true" title="' + L.locked + '"') + '>' +
        pieceImg(lesson.piece) +
        '<span class="kids-phase-name">' + L.lessons[lesson.id].name + '</span>' +
        (open ? '<span class="kids-phase-stars">' + starsHtml + '</span>' : lockSvg()) +
        '</button>';
    });
    html += '</div>';
    html += '<button type="button" class="kids-big-btn free" data-action="free">' + L.freePlay + '</button>';
    // Fatia 4: jogo de memória sempre aberto; diploma só com o
    // mapa completo (allDone), nunca antes.
    html += '<button type="button" class="kids-big-btn free wide" data-action="memory">' + L.memory + '</button>';
    if (allDone()) html += '<button type="button" class="kids-big-btn next wide" data-action="diploma">' + L.diplomaBtn + '</button>';
    root.innerHTML = '<div class="kids-topbar"><button type="button" class="kids-big-btn back small" data-action="studies">' + L.back + '</button></div>' + guideBubble(L.subtitle) + html;  // Beta 290: voltar aos Estudos
  }

  function startLesson(lessonId) {
    var lesson = LESSONS.filter(function (l) { return l.id === lessonId; })[0];
    if (!lesson) return;
    state = {
      lesson: lesson, mode: 'lesson',
      pieceAt: lesson.at.slice(),
      sweets: {}, foes: {}, selected: null, moves: 0, finished: false,
      // Cenário das fases de xeque/mate (null nas demais): rei
      // preto a atacar, rei branco amigo e casa do mate.
      kingKey: lesson.kingAt ? key(lesson.kingAt[0], lesson.kingAt[1]) : null,
      friendKey: lesson.friendAt ? key(lesson.friendAt[0], lesson.friendAt[1]) : null,
      goalKey: lesson.goalSq ? key(lesson.goalSq[0], lesson.goalSq[1]) : null,
      goalKind: lesson.goalKind || null
    };
    lesson.sweets.forEach(function (s) { state.sweets[key(s[0], s[1])] = true; });
    lesson.foes.forEach(function (s) { state.foes[key(s[0], s[1])] = true; });
    renderBoard();
  }

  function startFree() {
    state = {
      lesson: { id: 'free', piece: 'wQ', par: 0 }, mode: 'free',
      pieceAt: [4, 3], sweets: {}, foes: {}, selected: null, moves: 0, finished: false,
      freePiece: 'wQ'
    };
    FREE_SPOTS.slice(0, 3).forEach(function (s) { state.sweets[key(s[0], s[1])] = true; });
    renderBoard();
  }

  function occupiedMap() {
    // Só as pecinhas capturáveis bloqueiam o caminho: doce é casa de
    // destino (pousar nele coleta), nunca obstáculo.
    var occ = {};
    Object.keys(state.foes).forEach(function (k) { occ[k] = 'foe'; });
    // Rei preto e rei branco das fases de xeque/mate também
    // bloqueiam (nunca são capturados; a guarda fica no clique).
    if (state.kingKey) occ[state.kingKey] = 'king';
    if (state.friendKey) occ[state.friendKey] = 'friend';
    return occ;
  }

  function renderBoard() {
    var L = t();
    var lesson = state.lesson;
    var info = L.lessons[lesson.id] || L.lessons.free;
    var type = state.pieceAt ? (state.freePiece || lesson.piece).charAt(1).toLowerCase() : 'q';
    var targets = {};
    if (state.selected) {
      legalTargets(type, state.pieceAt[0], state.pieceAt[1], occupiedMap()).forEach(function (sq) {
        var tk = key(sq[0], sq[1]);
        // Rei preto/amigo nunca são destino: sem destaque neles.
        if (tk !== state.kingKey && tk !== state.friendKey) targets[tk] = true;
      });
    }
    var squares = '';
    for (var r = 7; r >= 0; r--) {
      for (var f = 0; f < 8; f++) {
        var k = key(f, r);
        var dark = (f + r) % 2 === 0;
        var cls = 'kids-sq' + (dark ? ' dark' : '') +
          (state.selected && f === state.pieceAt[0] && r === state.pieceAt[1] ? ' selected' : '') +
          (targets[k] ? ' target' : '');
        var content = '';
        if (f === state.pieceAt[0] && r === state.pieceAt[1]) content = pieceImg(state.freePiece || lesson.piece);
        else if (k === state.friendKey) content = pieceImg('wK');
        else if (k === state.kingKey) content = pieceImg('bK');
        else if (state.sweets[k]) content = candySvg();
        else if (state.foes[k]) content = pieceImg('bP');
        var label = 'abcdefgh'[f] + (r + 1);  // Ciclo 4: coluna h tinha rotulo 'undefined8'
        squares += '<button type="button" class="' + cls + '" data-f="' + f + '" data-r="' + r + '" aria-label="' + label + '">' + content + '</button>';
      }
    }
    var picker = '';
    if (state.mode === 'free') {
      picker = '<p class="kids-pick-label">' + L.choosePiece + '</p><div class="kids-picker">' +
        ['wP', 'wN', 'wB', 'wR', 'wQ', 'wK'].map(function (code) {
          return '<button type="button" class="kids-pick' + (state.freePiece === code ? ' on' : '') + '" data-piece="' + code + '" aria-pressed="' + (state.freePiece === code) + '" aria-label="' + L.pieceNames[code.charAt(1).toLowerCase()] + '">' + pieceImg(code) + '</button>';
        }).join('') + '</div>';
    }
    var footer = '';
    if (state.finished && state.mode === 'lesson') {
      var stars = progress.stars[lesson.id] || 0;
      var starsHtml = '';
      for (var s2 = 0; s2 < 3; s2++) starsHtml += starSvg(s2 < stars);
      var idx = LESSONS.indexOf(lesson);
      footer = '<div class="kids-win"><div class="kids-win-stars">' + starsHtml + '</div>' +
        '<div class="kids-win-btns"><button type="button" class="kids-big-btn" data-action="again">' + L.again + '</button>' +
        (idx >= 0 && idx < LESSONS.length - 1 ? '<button type="button" class="kids-big-btn next" data-action="next">' + L.next + '</button>' : '') +
        (allDone() ? '<button type="button" class="kids-big-btn next" data-action="diploma">' + L.diplomaBtn + '</button>' : '') +
        '<button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div></div>';
    } else if (state.finished) {
      footer = '<div class="kids-win-btns"><button type="button" class="kids-big-btn" data-action="more">' + L.moreSweets + '</button>' +
        '<button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div>';
    }
    root.innerHTML =
      '<div class="kids-topbar"><button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button>' +
      '<button type="button" class="kids-big-btn small" data-action="listen">' + L.listen + '</button>' +
      '<button type="button" class="kids-big-btn small" data-action="sound">' + (progress.sound ? L.soundOn : L.soundOff) + '</button></div>' +
      guideBubble('<strong>' + info.name + '</strong><br>' + info.story + '<br><em>' + info.task + '</em>') +
      picker +
      '<div class="kids-board" role="group" aria-label="' + L.boardLabel + '">' + squares + '</div>' +
      '<p class="kids-status" data-role="status" role="status" aria-live="polite">' + (state.selected ? L.tapDest : L.tapPiece) + '</p>' +
      '<div class="kids-confetti" aria-hidden="true"></div>' + footer;
    // aria-pressed do botão de som via atributo (sem literal duplicado
    // na string da tag, que as auditorias estruturais reprovam).
    var soundBtn = root.querySelector('[data-action="sound"]');
    if (soundBtn) soundBtn.setAttribute('aria-pressed', progress.sound ? 'true' : 'false');
    paintListen();  // Beta 290: estado do Ouvir apos re-render
  }

  // --- Jogo de memória das peças (fatia 4, Beta 234) ---
  // Vire duas cartas: par certo fica aberto e comemora; par
  // errado volta sozinho depois de um instante (sem punir).
  // Sem cronômetro, sem pontos e sem ranking: só brincar.
  function startMemory() {
    // Beta 295 (unica mudanca no Kids, pedido do Gabriel):
    // embaralha as cartas a cada partida/refazer (Fisher-Yates).
    var deck = MEMORY_DECK.slice();
    for (var i = deck.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var tmp = deck[i]; deck[i] = deck[j]; deck[j] = tmp;
    }
    state = { mode: 'memory', deck: deck, flipped: [], matched: {}, lock: false, finished: false };
    renderMemory();
  }

  function renderMemory() {
    var L = t();
    var cards = (state.deck || MEMORY_DECK).map(function (code, i) {
      var up = !!state.matched[i] || state.flipped.indexOf(i) >= 0;
      var label = up ? L.pieceNames[code.charAt(1).toLowerCase()] : '?';
      return '<button type="button" class="kids-card' + (state.matched[i] ? ' matched' : '') + '" data-card="' + i + '" aria-label="' + label + '">' +
        (up ? pieceImg(code) : '<span class="kids-card-q" aria-hidden="true">?</span>') + '</button>';
    }).join('');
    var footer = state.finished ?
      '<div class="kids-win-btns"><button type="button" class="kids-big-btn" data-action="memory">' + L.again + '</button>' +
      '<button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div>' : '';
    root.innerHTML =
      '<div class="kids-topbar"><button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div>' +
      guideBubble('<strong>' + L.memory + '</strong><br><em>' + L.memoryTask + '</em>') +
      '<div class="kids-memory-grid">' + cards + '</div>' +
      '<p class="kids-status" data-role="status" role="status" aria-live="polite">' + (state.finished ? L.memoryDone : L.memoryTask) + '</p>' + footer;
  }

  function onCard(i) {
    if (!state || state.mode !== 'memory' || state.lock) return;
    if (state.matched[i] || state.flipped.indexOf(i) >= 0) return;
    var L = t();
    state.flipped.push(i);
    beep(520, 0);
    renderMemory();
    if (state.flipped.length < 2) return;
    var a = state.flipped[0], b = state.flipped[1];
    if ((state.deck || MEMORY_DECK)[a] === (state.deck || MEMORY_DECK)[b]) {
      state.matched[a] = true; state.matched[b] = true;
      state.flipped = [];
      soundCollect();
      if (Object.keys(state.matched).length === MEMORY_DECK.length) {
        state.finished = true;
        progress.memoryDone = true;
        saveProgress();
        soundWin();
      }
      renderMemory();
      setStatus(state.finished ? L.memoryDone : L.memoryWin);
      return;
    }
    // Par errado: as duas cartas voltam juntas; o guarda de
    // identidade impede o timer de mexer numa tela já trocada.
    state.lock = true;
    var myState = state;
    setTimeout(function () {
      if (state !== myState || state.mode !== 'memory') return;
      state.flipped = [];
      state.lock = false;
      renderMemory();
      setStatus(t().tryAgain);
    }, 900);
  }

  // --- Diploma do Mapa Kids (fatia 4, Beta 234) ---
  // Só aparece com todas as fases feitas; sem nome digitado,
  // sem link e sem nada que saia do aparelho.
  function renderDiploma() {
    if (!allDone()) { state = null; renderMap(); return; }
    var L = t();
    var starsHtml = starSvg(true) + starSvg(true) + starSvg(true);
    state = { mode: 'diploma' };
    root.innerHTML =
      '<div class="kids-topbar"><button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div>' +
      '<div class="kids-diploma">' + diplomaSvg() +
      '<h4 class="kids-h">' + L.diploma + '</h4>' +
      '<p class="kids-diploma-msg">' + L.diplomaMsg + '</p>' +
      '<div class="kids-win-stars">' + starsHtml + '</div></div>' +
      '<div class="kids-win-btns"><button type="button" class="kids-big-btn" data-action="memory">' + L.memory + '</button>' +
      '<button type="button" class="kids-big-btn back" data-action="back">' + L.back + '</button></div>';
  }

  // Cliques delegados na raiz (um ouvinte só, sem remontar ouvintes a
  // cada render): casa do tabuleiro, seletor de peça, fases e ações.
  function onRootClick(ev) {
    var target = ev.target.closest ? ev.target.closest('button') : null;
    if (!target || !root.contains(target)) return;
    if (target.hasAttribute('data-lesson')) { startLesson(target.getAttribute('data-lesson')); return; }
    if (target.hasAttribute('data-piece')) {
      if (!state) return;
      state.freePiece = target.getAttribute('data-piece');
      state.selected = null;
      renderBoard();
      return;
    }
    if (target.hasAttribute('data-card')) { onCard(+target.getAttribute('data-card')); return; }
    if (target.hasAttribute('data-f')) { onSquare(+target.getAttribute('data-f'), +target.getAttribute('data-r')); return; }
    var action = target.getAttribute('data-action');
    if (!action) return;
    var L = t();
    if (action === 'studies') { stopSpeech(); if (window.showLobbyArea) window.showLobbyArea('studies', true); return; }
    if (action === 'free') { startFree(); return; }
    if (action === 'memory') { startMemory(); return; }
    if (action === 'diploma') { if (allDone()) renderDiploma(); return; }
    if (action === 'back') { stopSpeech(); state = null; renderMap(); return; }
    if (!state) return;
    var info = L.lessons[state.lesson.id] || L.lessons.free;
    if (action === 'listen') { speak(info.story + ' ' + info.task); }
    else if (action === 'sound') {
      progress.sound = !progress.sound; saveProgress(true);  // Ciclo 7: toggle vence o som do disco
      if (!progress.sound) stopSpeech();  // Beta 290: toggle coerente
      renderBoard();
    } else if (action === 'again') { startLesson(state.lesson.id); }
    else if (action === 'next') {
      var idx = LESSONS.indexOf(state.lesson);
      if (idx >= 0 && idx < LESSONS.length - 1) startLesson(LESSONS[idx + 1].id);
    } else if (action === 'more') {
      FREE_SPOTS.forEach(function (s) { if (!state.sweets[key(s[0], s[1])]) state.sweets[key(s[0], s[1])] = true; });
      state.finished = false;
      renderBoard();
    }
  }

  function onSquare(f, r) {
    if (!state || state.finished) return;
    var L = t();
    var k = key(f, r);
    if (!state.selected) {
      if (f === state.pieceAt[0] && r === state.pieceAt[1]) {
        state.selected = true;
        beep(520, 0);
        renderBoard();
        setStatus(L.tapDest);
      } else {
        beep(220, 0);
        setStatus(L.tapPiece);
      }
      return;
    }
    var type = (state.freePiece || state.lesson.piece).charAt(1).toLowerCase();
    var legal = legalTargets(type, state.pieceAt[0], state.pieceAt[1], occupiedMap());
    var ok = legal.some(function (sq) { return sq[0] === f && sq[1] === r; });
    if (!ok) {
      beep(220, 0);
      setStatus(L.tryAgain);
      return;
    }
    // O rei (preto ou branco) nunca é capturado: xeque se dá
    // atacando de longe, mate fechando o canto.
    if (k === state.kingKey || k === state.friendKey) {
      beep(220, 0);
      setStatus(L.tryAgain);
      return;
    }
    state.pieceAt = [f, r];
    state.selected = false;
    state.moves += 1;
    if (state.sweets[k]) {
      delete state.sweets[k];
      soundCollect();
      setStatus(L.collected);
    } else if (state.foes[k]) {
      delete state.foes[k];
      soundCollect();
      setStatus(L.captured);
    }
    // Fim da fase: nas fases comuns, pegar tudo; nas de xeque,
    // atacar o rei preto da casa nova; nas de mate, pousar na
    // casa do mate (b7). Xeque/mate provados por python-chess
    // no teste da fatia (aqui só se lê o tabuleiro kids).
    var goalDone = false;
    if (state.goalKind === 'mate' && k === state.goalKey) goalDone = true;
    else if (state.goalKind === 'check' && state.kingKey) {
      var occNow = occupiedMap();
      goalDone = legalTargets(type, f, r, occNow).some(function (sq) {
        return key(sq[0], sq[1]) === state.kingKey;
      });
    }
    var cleared = !Object.keys(state.sweets).length && !Object.keys(state.foes).length;
    if (state.goalKind ? goalDone : cleared) {
      state.finished = true;
      if (state.mode === 'lesson') {
        var extra = Math.max(0, state.moves - state.lesson.par);
        var stars = extra === 0 ? 3 : (extra <= 2 ? 2 : 1);
        if (stars > (progress.stars[state.lesson.id] || 0)) progress.stars[state.lesson.id] = stars;
        progress.done[state.lesson.id] = true;
        saveProgress();
      }
      soundWin();
      renderBoard();
      setStatus(state.goalKind === 'mate' ? L.mateMsg : (state.goalKind === 'check' ? L.checkMsg : L.allCollected));
      return;
    }
    renderBoard();
    if (state.sweets[k] || state.foes[k]) setStatus(L.collected);
  }

  function setStatus(text) {
    var s = root.querySelector('[data-role="status"]');
    if (s) s.textContent = text;
  }

  // Títulos fixos da área (fora da raiz) acompanham o idioma.
  function paintStaticTitles() {
    var L = t();
    var title = document.getElementById('kids-title');
    if (title) title.textContent = L.title;
    var sub = document.getElementById('kids-subtitle');
    if (sub) sub.textContent = L.subtitle;
    var entryLabel = document.getElementById('kids-entry-title');
    if (entryLabel) entryLabel.textContent = L.title;
  }

  function open() {
    root = document.getElementById('kids-root');
    if (!root) return;
    if (!root.hasAttribute('data-delegated')) {
      root.setAttribute('data-delegated', '1');
      root.addEventListener('click', onRootClick);
    }
    loadProgress();
    paintStaticTitles();
    state = null;
    renderMap();
    loadProgressFromServer();  // Beta 289: funde o progresso da conta
  }
  function pause() { stopSpeech(); }  // Beta 290
  // Ciclo 7: logout/exclusao/troca zera a memoria (online nao vaza).
  function reset() {
    stopSpeech();
    sessionMismatchFor = '';  // Ciclo 8: A->B->A volta a sincronizar
    progress = null;
    progressOwner = '';
    progressDiskExisted = false;
    state = null;
    lastSyncedKey = '';
  }
  function refreshLanguage() {
    if (!root) return;
    loadProgress();
    paintStaticTitles();
    if (state && state.mode === 'memory') renderMemory();
    else if (state && state.mode === 'diploma') renderDiploma();
    else if (state) renderBoard(); else renderMap();
  }

  window.CapybaraKids = { open: open, pause: pause, reset: reset, refreshLanguage: refreshLanguage };
})();
