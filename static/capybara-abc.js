/* Capybara Chess — ABC do Xadrez (Beta 230): curso interativo para
   iniciantes de 12 a 60+ anos, na aba Estudos (correção de Gabriel
   em 2026-12-12 18:33: Kids e ABC ficam em Estudos, não no Escudo).
   Capítulos curtos com demonstração animada
   no tabuleiro (peça anda, setas e destaques) e exercício de fazer
   o lance com feedback imediato e dica progressiva. Progresso com
   check por capítulo salvo no aparelho por conta. Sem polling.
   Fatia inicial (Beta 230): coordenadas, movimento das seis
   peças e mate simples (dama + rei). Fatia 2 (Beta 233): roque,
   en passant e promoção do peão. Valores, aberturas, táticas,
   finais, notação e relógio entram nas próximas rodadas
   (listados como "em breve" no curso). Fatia 4 (Beta 236):
   garfo, cravada e espeto. Fatia 5 (Beta 237): mate do pastor
   e defesa, finais simples (peão passado). Fatia 6 (Beta 238):
   notação dos lances e relógio/etiqueta — curso completo, sem
   lista "em breve". */
(function () {
  'use strict';

  // --- Textos nos 7 idiomas ---
  var TEXT = {
    pt: { title: 'ABC do Xadrez', subtitle: 'Aprenda xadrez passo a passo, jogando.', chapters: 'Capítulos', listen: 'Ouvir', stop: 'Parar', soon: 'Em breve', soonNote: 'Estes capítulos chegam nas próximas atualizações.', back: 'Voltar ao curso', demo: 'Ver demonstração', exercise: 'Sua vez: faça o lance', done: 'Capítulo concluído!', next: 'Próximo capítulo', finish: 'Voltar ao curso', wrong: 'Não é esse lance. Tente de novo.', hint1: 'Dica: toque na peça e depois na casa indicada.', hint2: 'Veja a casa marcada em verde.', tapPiece: 'Toque na peça destacada.', tapTarget: 'Agora toque na casa de destino.', tapSquare: 'Toque na casa pedida.', boardLabel: 'Tabuleiro do ABC do Xadrez', chapterOf: 'Capítulo', of: 'de', check: 'concluído', demoText: 'Observe o movimento e depois faça você.', continueStep: 'Muito bem! Passo {a} de {b}: continue e leve a peça para {sq}.', chaptersData: {
      board: { title: 'O tabuleiro e as coordenadas', text: 'O tabuleiro tem 64 casas. As colunas são letras (a a h) e as fileiras são números (1 a 8). Juntas, formam o endereço da casa: e5, por exemplo.', task: 'Toque na casa e5.' },
      pawn: { title: 'O peão', text: 'O peão anda uma casa para a frente (na primeira vez, pode andar duas). Ele captura na diagonal, uma casa para a frente.', task: 'Avance o peão para e4.' },
      rook: { title: 'A torre', text: 'A torre anda em linha reta: para a frente, para trás e para os lados, quantas casas quiser, sem pular peças.', task: 'Leve a torre para d5.' },
      knight: { title: 'O cavalo', text: 'O cavalo anda em "L": duas casas em uma direção e uma para o lado. Ele pula por cima das outras peças.', task: 'Leve o cavalo para f3.' },
      bishop: { title: 'O bispo', text: 'O bispo anda na diagonal, quantas casas quiser, sem pular peças. Cada bispo fica sempre nas casas da sua cor.', task: 'Leve o bispo para c4.' },
      queen: { title: 'A dama', text: 'A dama é a peça mais forte: anda em linha reta e na diagonal, quantas casas quiser, sem pular peças.', task: 'Capture a peça preta com a dama.' },
      king: { title: 'O rei', text: 'O rei anda uma casa em qualquer direção. Ele nunca pode ficar em xeque: por isso precisa de proteção.', task: 'Mova o rei uma casa para e2.' },
      mate: { title: 'Xeque-mate simples', text: 'Dama e rei juntos dão mate perto da borda: a dama cobre as fugas e o rei defende a dama.', task: 'Dê mate em 1 lance.' },
      castling: { title: 'O roque', text: 'O roque é um lance especial: o rei anda duas casas para o lado e a torre pula para o outro lado dele. Ele protege o rei e liga as torres. Só vale se ninguém se moveu, as casas estão livres e o rei não passa por xeque.', task: 'Faça o roque pequeno.' },
      enpassant: { title: 'En passant', text: 'Se um peão inimigo avança duas casas e para ao lado do seu peão, você pode capturá-lo como se ele tivesse andado uma casa só: a captura é na diagonal, para a casa atrás dele. Esse lance só vale logo no lance seguinte.', task: 'Capture o peão de passagem.' },
      promotion: { title: 'Promoção do peão', text: 'Quando o peão chega à última fileira, ele se promove: normalmente vira dama, a peça mais forte. Também pode virar torre, bispo ou cavalo.', task: 'Promova o peão a dama.' },
      values: { title: 'Valor das peças e trocas', text: 'Cada peça vale um número: peão 1, cavalo e bispo 3, torre 5 e dama 9. Trocar uma peça forte por uma fraca é perder material. Capture a peça mais valiosa quando ela estiver solta.', task: 'Capture a dama preta solta.' },
      openings: { title: 'Princípios de abertura', text: 'No começo, lute pelo centro (casas e4, d4, e5 e d5), desenvolva cavalos e bispos para fora e faça o roque para proteger o rei. Faça isso antes de atacar.', task: 'Desenvolva o cavalo para o centro.' },
      fork: { title: 'Garfo', text: 'Garfo é atacar duas peças ao mesmo tempo com uma só peça. O cavalo é ótimo nisso: ele ataca o rei e a torre juntos, e o adversário só consegue salvar uma.', task: 'Faça o garfo: ataque o rei e a torre.' },
      pin: { title: 'Cravada', text: 'Cravada é prender uma peça na linha do rei: ela não pode sair dali sem deixar o rei em xeque. O cavalo preto fica preso pelo bispo e não tem lance.', task: 'Prenda o cavalo com o bispo.' },
      skewer: { title: 'Espeto', text: 'Espeto é o contrário da cravada: você ataca primeiro a peça mais valiosa — aqui o rei, em xeque — e ela precisa sair da frente, deixando a peça de trás à mostra para a torre.', task: 'Faça o espeto com a torre.' },
      scholarsmate: { title: 'Mate do pastor', text: 'O mate do pastor é a armadilha mais famosa do início: a dama sai cedo e mira o peão de f7, o ponto mais fraco, defendido só pelo rei. O bispo em c4 também protege f7. Se o preto não defender, Qxf7 é mate!', task: 'Dê o mate do pastor: Qxf7.' },
      defend: { title: 'Como defender o mate do pastor', text: 'Dá para defender! A dama preta em d8 vai para f6: ela protege o peão de f7 e bloqueia o ataque. Outras defesas são desenvolver o cavalo (Cf6) ou avançar o peão (g6).', task: 'Defenda f7: jogue a dama para f6.' },
      endgame: { title: 'Finais simples: o peão passado', text: 'No final, um peão passado (sem peões inimigos à frente) é ouro: ele avança sozinho até virar dama. O seu rei ajuda, ficando perto e abrindo caminho. Leve o peão até o fim!', task: 'Avance o peão passado para e7.' },
      notation: { title: 'Notação dos lances', text: 'A notação escreve cada lance em poucas letras: a letra da peça e a casa de destino. O cavalo escreve C (Cf3 = cavalo para f3), a dama D, a torre T, o bispo B, o rei R e o peão não tem letra (e4). Um "x" marca captura (Dxf7), "+" é xeque e "#" é xeque-mate.', task: 'Jogue o lance Cf3: cavalo para f3.' },
      clock: { title: 'Relógio e etiqueta', text: 'Cada jogador tem seu tempo no relógio: jogou, apertou o relógio para passar a vez. Se o tempo acabar, perde — a não ser que o adversário não possa dar mate nem com ajuda. Etiqueta: cumprimente, jogue sem conversar ou distrair, ofereça empate depois do seu lance e aceite a derrota com um aperto de mão.', task: 'Faça um lance e passe a vez: avance o peão para e4.' } },
      soonList: '' },
    en: { title: 'Chess ABC', subtitle: 'Learn chess step by step, by playing.', chapters: 'Chapters', listen: 'Listen', stop: 'Stop', soon: 'Coming soon', soonNote: 'These chapters arrive in the next updates.', back: 'Back to the course', demo: 'Watch the demo', exercise: 'Your turn: make the move', done: 'Chapter complete!', next: 'Next chapter', finish: 'Back to the course', wrong: 'Not that move. Try again.', hint1: 'Hint: tap the piece, then the marked square.', hint2: 'Look at the square marked in green.', tapPiece: 'Tap the highlighted piece.', tapTarget: 'Now tap the destination square.', tapSquare: 'Tap the requested square.', boardLabel: 'Chess ABC board', chapterOf: 'Chapter', of: 'of', check: 'complete', demoText: 'Watch the move, then try it yourself.', continueStep: 'Well done! Step {a} of {b}: keep going and move the piece to {sq}.', chaptersData: {
      board: { title: 'The board and coordinates', text: 'The board has 64 squares. Columns are letters (a to h) and ranks are numbers (1 to 8). Together they form the square address: e5, for example.', task: 'Tap square e5.' },
      pawn: { title: 'The pawn', text: 'The pawn moves one square forward (on its first move, it may move two). It captures diagonally, one square forward.', task: 'Advance the pawn to e4.' },
      rook: { title: 'The rook', text: 'The rook moves in a straight line: forward, backward and sideways, as many squares as it likes, without jumping pieces.', task: 'Move the rook to d5.' },
      knight: { title: 'The knight', text: 'The knight moves in an "L": two squares in one direction and one to the side. It jumps over other pieces.', task: 'Move the knight to f3.' },
      bishop: { title: 'The bishop', text: 'The bishop moves diagonally, as many squares as it likes, without jumping pieces. Each bishop stays on its own color squares.', task: 'Move the bishop to c4.' },
      queen: { title: 'The queen', text: 'The queen is the strongest piece: it moves in straight lines and diagonally, as many squares as it likes, without jumping.', task: 'Capture the black piece with the queen.' },
      king: { title: 'The king', text: 'The king moves one square in any direction. It can never stay in check: that is why it needs protection.', task: 'Move the king one square to e2.' },
      mate: { title: 'Simple checkmate', text: 'Queen and king together mate near the edge: the queen covers the escapes and the king defends the queen.', task: 'Mate in 1 move.' },
      castling: { title: 'Castling', text: 'Castling is a special move: the king moves two squares sideways and the rook jumps to the other side of him. It protects the king and connects the rooks. It is only allowed if neither piece has moved, the squares are empty and the king does not pass through check.', task: 'Castle kingside.' },
      enpassant: { title: 'En passant', text: 'If an enemy pawn advances two squares and lands beside your pawn, you may capture it as if it had moved only one square: capture diagonally to the square behind it. This capture is only allowed immediately on the next move.', task: 'Capture en passant.' },
      promotion: { title: 'Pawn promotion', text: 'When a pawn reaches the last rank, it promotes: usually to a queen, the strongest piece. It may also become a rook, bishop or knight.', task: 'Promote the pawn to a queen.' },
      values: { title: 'Piece values and trades', text: 'Each piece has a value: pawn 1, knight and bishop 3, rook 5 and queen 9. Trading a strong piece for a weak one loses material. Capture the most valuable loose piece.', task: 'Capture the loose black queen.' },
      openings: { title: 'Opening principles', text: 'At the start, fight for the center (squares e4, d4, e5 and d5), develop knights and bishops out, and castle to protect your king. Do that before attacking.', task: 'Develop the knight toward the center.' },
      fork: { title: 'Fork', text: 'A fork attacks two pieces at once with one piece. The knight is great at this: it attacks the king and the rook together, and the opponent can only save one.', task: 'Fork: attack the king and the rook.' },
      pin: { title: 'Pin', text: 'A pin traps a piece on the line to the king: it cannot leave without exposing the king to check. The black knight is pinned by the bishop and has no move.', task: 'Pin the knight with the bishop.' },
      skewer: { title: 'Skewer', text: 'A skewer is the opposite of a pin: you attack the most valuable piece first — here the king, in check — and it must move aside, exposing the piece behind it to your rook.', task: 'Skewer with the rook.' },
      scholarsmate: { title: 'Scholar\'s mate', text: 'Scholar\'s mate is the most famous opening trap: the queen comes out early aiming at the f7 pawn, the weakest point, defended only by the king. The bishop on c4 also protects f7. If Black does not defend, Qxf7 is mate!', task: 'Deliver scholar\'s mate: Qxf7.' },
      defend: { title: 'How to defend scholar\'s mate', text: 'You can defend! The black queen on d8 goes to f6: it protects the f7 pawn and blocks the attack. Other defenses are developing the knight (Nf6) or pushing the pawn (g6).', task: 'Defend f7: move the queen to f6.' },
      endgame: { title: 'Simple endgames: the passed pawn', text: 'In the endgame, a passed pawn (no enemy pawns ahead of it) is gold: it marches alone to become a queen. Your king helps by staying close and clearing the way. Take the pawn all the way!', task: 'Advance the passed pawn to e7.' },
      notation: { title: 'Move notation', text: 'Notation writes each move in a few letters: the piece letter and the destination square. The knight is N (Nf3 = knight to f3), queen Q, rook R, bishop B, king K, and pawns have no letter (e4). An "x" marks a capture (Qxf7), "+" is check and "#" is checkmate.', task: 'Play Nf3: knight to f3.' },
      clock: { title: 'Clock and etiquette', text: 'Each player has their own time on the clock: you move, then press the clock to pass the turn. If your time runs out, you lose — unless the opponent cannot mate even with help. Etiquette: shake hands, play without talking or distracting, offer a draw after your move, and accept defeat with a handshake.', task: 'Make a move and pass the turn: advance the pawn to e4.' } },
      soonList: '' },
    es: { title: 'ABC del Ajedrez', subtitle: 'Aprende ajedrez paso a paso, jugando.', chapters: 'Capítulos', listen: 'Escuchar', stop: 'Detener', soon: 'Muy pronto', soonNote: 'Estos capítulos llegan en las próximas actualizaciones.', back: 'Volver al curso', demo: 'Ver la demostración', exercise: 'Tu turno: haz el lance', done: '¡Capítulo completado!', next: 'Siguiente capítulo', finish: 'Volver al curso', wrong: 'No es ese lance. Inténtalo de nuevo.', hint1: 'Pista: toca la pieza y luego la casilla marcada.', hint2: 'Mira la casilla marcada en verde.', tapPiece: 'Toca la pieza destacada.', tapTarget: 'Ahora toca la casilla de destino.', tapSquare: 'Toca la casilla pedida.', boardLabel: 'Tablero del ABC del Ajedrez', chapterOf: 'Capítulo', of: 'de', check: 'completado', demoText: 'Observa el movimiento y luego hazlo tú.', continueStep: '¡Muy bien! Paso {a} de {b}: sigue y lleva la pieza a {sq}.', chaptersData: {
      board: { title: 'El tablero y las coordenadas', text: 'El tablero tiene 64 casillas. Las columnas son letras (a a h) y las filas son números (1 a 8). Juntas forman la dirección de la casilla: e5, por ejemplo.', task: 'Toca la casilla e5.' },
      pawn: { title: 'El peón', text: 'El peón avanza una casilla hacia adelante (la primera vez puede avanzar dos). Captura en diagonal, una casilla hacia adelante.', task: 'Avanza el peón a e4.' },
      rook: { title: 'La torre', text: 'La torre se mueve en línea recta: hacia adelante, atrás y a los lados, todas las casillas que quiera, sin saltar piezas.', task: 'Lleva la torre a d5.' },
      knight: { title: 'El caballo', text: 'El caballo se mueve en "L": dos casillas en una dirección y una de lado. Salta por encima de las demás piezas.', task: 'Lleva el caballo a f3.' },
      bishop: { title: 'El alfil', text: 'El alfil se mueve en diagonal, todas las casillas que quiera, sin saltar piezas. Cada alfil permanece en las casillas de su color.', task: 'Lleva el alfil a c4.' },
      queen: { title: 'La dama', text: 'La dama es la pieza más fuerte: se mueve en línea recta y en diagonal, todas las casillas que quiera, sin saltar.', task: 'Captura la pieza negra con la dama.' },
      king: { title: 'El rey', text: 'El rey se mueve una casilla en cualquier dirección. Nunca puede quedar en jaque: por eso necesita protección.', task: 'Mueve el rey una casilla a e2.' },
      mate: { title: 'Jaque mate sencillo', text: 'Dama y rey juntos dan mate cerca del borde: la dama cubre las escapadas y el rey defiende a la dama.', task: 'Da mate en 1 lance.' },
      castling: { title: 'El enroque', text: 'El enroque es una jugada especial: el rey avanza dos casillas hacia el lado y la torre salta al otro lado de él. Protege al rey y conecta las torres. Solo es válido si ninguna pieza se ha movido, las casillas están libres y el rey no pasa por jaque.', task: 'Haz el enroque corto.' },
      enpassant: { title: 'Captura al paso', text: 'Si un peón enemigo avanza dos casillas y queda junto a tu peón, puedes capturarlo como si hubiera avanzado una sola: capturas en diagonal a la casilla detrás de él. Esa captura solo vale en la jugada siguiente.', task: 'Captura al paso.' },
      promotion: { title: 'Promoción del peón', text: 'Cuando un peón llega a la última fila, se promueve: normalmente a dama, la pieza más fuerte. También puede ser torre, alfil o caballo.', task: 'Promociona el peón a dama.' },
      values: { title: 'Valor de las piezas y cambios', text: 'Cada pieza vale un número: peón 1, caballo y alfil 3, torre 5 y dama 9. Cambiar una pieza fuerte por una débil es perder material. Captura la pieza más valiosa que esté suelta.', task: 'Captura la dama negra suelta.' },
      openings: { title: 'Principios de apertura', text: 'Al principio, lucha por el centro (casillas e4, d4, e5 y d5), desarrolla caballos y alfiles, y haz el enroque para proteger al rey. Haz eso antes de atacar.', task: 'Desarrolla el caballo hacia el centro.' },
      fork: { title: 'Horquilla', text: 'La horquilla ataca dos piezas a la vez con una sola. El caballo es excelente en esto: ataca al rey y a la torre juntos, y el rival solo puede salvar una.', task: 'Haz la horquilla: ataca al rey y a la torre.' },
      pin: { title: 'Clavada', text: 'La clavada fija una pieza en la línea del rey: no puede salir sin dejar al rey en jaque. El caballo negro queda fijado por el alfil y no tiene jugada.', task: 'Clava el caballo con el alfil.' },
      skewer: { title: 'Ensartada', text: 'La ensartada es lo contrario de la clavada: atacas primero la pieza más valiosa — aquí el rey, en jaque — y debe apartarse, dejando a la vista la pieza de atrás para tu torre.', task: 'Haz la ensartada con la torre.' },
      scholarsmate: { title: 'Mate del pastor', text: 'El mate del pastor es la trampa más famosa del inicio: la dama sale temprano y apunta al peón de f7, el punto más débil, defendido solo por el rey. El alfil en c4 también protege f7. Si el negro no defiende, Qxf7 es mate.', task: 'Da el mate del pastor: Qxf7.' },
      defend: { title: 'Cómo defender el mate del pastor', text: '¡Se puede defender! La dama negra en d8 va a f6: protege el peón de f7 y bloquea el ataque. Otras defensas son desarrollar el caballo (Cf6) o avanzar el peón (g6).', task: 'Defiende f7: lleva la dama a f6.' },
      endgame: { title: 'Finales sencillos: el peón pasado', text: 'En el final, un peón pasado (sin peones enemigos delante) es oro: avanza solo hasta convertirse en dama. Tu rey ayuda quedándose cerca y abriendo camino. ¡Lleva el peón hasta el final!', task: 'Avanza el peón pasado a e7.' },
      notation: { title: 'Notación de las jugadas', text: 'La notación escribe cada jugada con pocas letras: la letra de la pieza y la casilla de destino. El caballo es C (Cf3 = caballo a f3), la dama D, la torre T, el alfil A, el rey R y el peón no tiene letra (e4). Una "x" marca captura (Dxf7), "+" es jaque y "#" es jaque mate.', task: 'Juega Cf3: caballo a f3.' },
      clock: { title: 'Reloj y etiqueta', text: 'Cada jugador tiene su tiempo en el reloj: juegas y pulsas el reloj para pasar el turno. Si se acaba tu tiempo, pierdes, salvo que el rival no pueda dar mate ni con ayuda. Etiqueta: saluda, juega sin hablar ni distraer, ofrece tablas después de tu jugada y acepta la derrota con un apretón de manos.', task: 'Haz una jugada y pasa el turno: avanza el peón a e4.' } },
      soonList: '' },
    fr: { title: 'ABC des Échecs', subtitle: 'Apprends les échecs pas à pas, en jouant.', chapters: 'Chapitres', listen: 'Écouter', stop: 'Arrêter', soon: 'Bientôt', soonNote: 'Ces chapitres arrivent dans les prochaines mises à jour.', back: 'Retour au cours', demo: 'Voir la démo', exercise: 'À toi : fais le coup', done: 'Chapitre terminé !', next: 'Chapitre suivant', finish: 'Retour au cours', wrong: 'Ce n’est pas ce coup. Essaie encore.', hint1: 'Indice : touche la pièce, puis la case marquée.', hint2: 'Regarde la case marquée en vert.', tapPiece: 'Touche la pièce en surbrillance.', tapTarget: 'Maintenant, touche la case de destination.', tapSquare: 'Touche la case demandée.', boardLabel: 'Plateau de l’ABC des Échecs', chapterOf: 'Chapitre', of: 'sur', check: 'terminé', demoText: 'Observe le coup, puis essaie à ton tour.', continueStep: 'Bravo ! Étape {a} sur {b} : continue et amène la pièce en {sq}.', chaptersData: {
      board: { title: 'Le plateau et les coordonnées', text: 'Le plateau compte 64 cases. Les colonnes sont des lettres (a à h) et les rangées des chiffres (1 à 8). Ensemble, elles forment l’adresse de la case : e5, par exemple.', task: 'Touche la case e5.' },
      pawn: { title: 'Le pion', text: 'Le pion avance d’une case (au premier coup, il peut avancer de deux). Il capture en diagonale, une case en avant.', task: 'Avance le pion en e4.' },
      rook: { title: 'La tour', text: 'La tour se déplace en ligne droite : en avant, en arrière et sur les côtés, autant de cases qu’elle veut, sans sauter de pièces.', task: 'Amène la tour en d5.' },
      knight: { title: 'Le cavalier', text: 'Le cavalier se déplace en « L » : deux cases dans une direction et une sur le côté. Il saute par-dessus les autres pièces.', task: 'Amène le cavalier en f3.' },
      bishop: { title: 'Le fou', text: 'Le fou se déplace en diagonale, autant de cases qu’il veut, sans sauter de pièces. Chaque fou reste sur les cases de sa couleur.', task: 'Amène le fou en c4.' },
      queen: { title: 'La dame', text: 'La dame est la pièce la plus forte : elle se déplace en ligne droite et en diagonale, autant de cases qu’elle veut, sans sauter.', task: 'Capture la pièce noire avec la dame.' },
      king: { title: 'Le roi', text: 'Le roi se déplace d’une case dans n’importe quelle direction. Il ne peut jamais rester en échec : il a donc besoin de protection.', task: 'Déplace le roi d’une case en e2.' },
      mate: { title: 'Mat simple', text: 'Dame et roi donnent mat près du bord : la dame couvre les fuites et le roi défend la dame.', task: 'Fais mat en 1 coup.' },
      castling: { title: 'Le roque', text: 'Le roque est un coup spécial : le roi avance de deux cases sur le côté et la tour saute de l’autre côté. Il protège le roi et relie les tours. Il n’est possible que si aucune des deux pièces n’a bougé, si les cases sont libres et si le roi ne passe pas par l’échec.', task: 'Fais le petit roque.' },
      enpassant: { title: 'Prise en passant', text: 'Si un pion ennemi avance de deux cases et s’arrête à côté de votre pion, vous pouvez le prendre comme s’il n’avait avancé que d’une case : capture en diagonale vers la case derrière lui. Cette prise n’est possible qu’au coup suivant.', task: 'Prends en passant.' },
      promotion: { title: 'Promotion du pion', text: 'Quand un pion atteint la dernière rangée, il est promu : le plus souvent en dame, la pièce la plus forte. Il peut aussi devenir tour, fou ou cavalier.', task: 'Promue le pion en dame.' },
      values: { title: 'Valeur des pièces et échanges', text: 'Chaque pièce a une valeur : pion 1, cavalier et fou 3, tour 5 et dame 9. Échanger une pièce forte contre une faible perd du matériel. Prends la pièce la plus précieuse qui traîne.', task: 'Prends la dame noire libre.' },
      openings: { title: 'Principes d’ouverture', text: 'Au début, bats-toi pour le centre (cases e4, d4, e5 et d5), développe cavaliers et fous, et fais le roque pour protéger ton roi. Fais cela avant d’attaquer.', task: 'Développe le cavalier vers le centre.' },
      fork: { title: 'Fourchette', text: 'La fourchette attaque deux pièces à la fois avec une seule pièce. Le cavalier y excelle : il attaque le roi et la tour ensemble, et l’adversaire ne peut en sauver qu’une.', task: 'Fais la fourchette : attaque le roi et la tour.' },
      pin: { title: 'Clouage', text: 'Le clouage fixe une pièce sur la ligne du roi : elle ne peut pas partir sans mettre le roi en échec. Le cavalier noir est cloué par le fou et n’a aucun coup.', task: 'Cloue le cavalier avec le fou.' },
      skewer: { title: 'Enfilade', text: 'L’enfilade est l’inverse du clouage : tu attaques d’abord la pièce la plus précieuse — ici le roi, en échec — et il doit s’écarter, laissant la pièce derrière lui à ta tour.', task: 'Fais l’enfilade avec la tour.' },
      scholarsmate: { title: 'Mat du berger', text: 'Le mat du berger est le piège d’ouverture le plus célèbre : la dame sort tôt et vise le pion en f7, le point le plus faible, défendu seulement par le roi. Le fou en c4 protège aussi f7. Si les Noirs ne défendent pas, Dxf7 est mat !', task: 'Donne le mat du berger : Dxf7.' },
      defend: { title: 'Défendre le mat du berger', text: 'On peut défendre ! La dame noire en d8 va en f6 : elle protège le pion en f7 et bloque l’attaque. Autres défenses : développer le cavalier (Cf6) ou avancer le pion (g6).', task: 'Défends f7 : amène la dame en f6.' },
      endgame: { title: 'Fins de partie simples : le pion passé', text: 'En finale, un pion passé (aucun pion ennemi devant lui) est en or : il avance seul jusqu’à devenir dame. Ton roi aide en restant près et en ouvrant le chemin. Amène le pion jusqu’au bout !', task: 'Avance le pion passé en e7.' },
      notation: { title: 'Notation des coups', text: 'La notation écrit chaque coup en quelques lettres : la lettre de la pièce et la case d’arrivée. Le cavalier est C (Cf3 = cavalier en f3), la dame D, la tour T, le fou F, le roi R, et le pion n’a pas de lettre (e4). Un « x » marque une prise (Dxf7), « + » un échec et « # » un mat.', task: 'Joue Cf3 : cavalier en f3.' },
      clock: { title: 'Pendule et étiquette', text: 'Chaque joueur a son temps sur la pendule : tu joues, puis tu appuies sur la pendule pour passer le tour. Si ton temps s’écoule, tu perds — sauf si l’adversaire ne peut pas mater même avec de l’aide. Étiquette : serre la main, joue sans parler ni distraire, propose nulle après ton coup et accepte la défaite par une poignée de main.', task: 'Fais un coup et passe le tour : avance le pion en e4.' } },
      soonList: '' },
    ru: { title: 'Азбука шахмат', subtitle: 'Учи шахматы шаг за шагом, играя.', chapters: 'Главы', listen: 'Слушать', stop: 'Стоп', soon: 'Скоро', soonNote: 'Эти главы появятся в следующих обновлениях.', back: 'Назад к курсу', demo: 'Смотреть показ', exercise: 'Твой ход: сделай ход', done: 'Глава завершена!', next: 'Следующая глава', finish: 'Назад к курсу', wrong: 'Не тот ход. Попробуй ещё раз.', hint1: 'Подсказка: нажми на фигуру, затем на отмеченную клетку.', hint2: 'Посмотри на клетку, отмеченную зелёным.', tapPiece: 'Нажми на выделенную фигуру.', tapTarget: 'Теперь нажми на клетку назначения.', tapSquare: 'Нажми на нужную клетку.', boardLabel: 'Доска азбуки шахмат', chapterOf: 'Глава', of: 'из', check: 'завершено', demoText: 'Посмотри ход, затем попробуй сам.', continueStep: 'Отлично! Шаг {a} из {b}: продолжай и переведи фигуру на {sq}.', chaptersData: {
      board: { title: 'Доска и координаты', text: 'На доске 64 клетки. Столбцы — буквы (a–h), ряды — цифры (1–8). Вместе они образуют адрес клетки: например, e5.', task: 'Нажми на клетку e5.' },
      pawn: { title: 'Пешка', text: 'Пешка идёт на одну клетку вперёд (первым ходом — на две). Она бьёт по диагонали на одну клетку вперёд.', task: 'Продвинь пешку на e4.' },
      rook: { title: 'Ладья', text: 'Ладья ходит по прямой: вперёд, назад и вбок, на любое число клеток, не перепрыгивая фигуры.', task: 'Переведи ладью на d5.' },
      knight: { title: 'Конь', text: 'Конь ходит буквой «Г»: две клетки в одну сторону и одна вбок. Он перепрыгивает через фигуры.', task: 'Переведи коня на f3.' },
      bishop: { title: 'Слон', text: 'Слон ходит по диагонали на любое число клеток, не перепрыгивая фигуры. Каждый слон остаётся на клетках своего цвета.', task: 'Переведи слона на c4.' },
      queen: { title: 'Ферзь', text: 'Ферзь — самая сильная фигура: ходит по прямым и диагоналям на любое число клеток, не перепрыгивая.', task: 'Забери чёрную фигуру ферзём.' },
      king: { title: 'Король', text: 'Король ходит на одну клетку в любую сторону. Он никогда не должен оставаться под шахом: поэтому ему нужна защита.', task: 'Сдвинь короля на одну клетку на e2.' },
      mate: { title: 'Простой мат', text: 'Ферзь и король вместе ставят мат у края: ферзь перекрывает отходы, а король защищает ферзя.', task: 'Поставь мат в 1 ход.' },
      castling: { title: 'Рокировка', text: 'Рокировка — особый ход: король идёт на две клетки в сторону, а ладья перепрыгивает через него. Она защищает короля и соединяет ладьи. Ход возможен, только если ни одна фигура не ходила, клетки свободны и король не проходит через шах.', task: 'Сделай короткую рокировку.' },
      enpassant: { title: 'Взятие на проходе', text: 'Если вражеская пешка пошла на две клетки и встала рядом с вашей пешкой, её можно взять так, будто она пошла на одну клетку: бьём по диагонали на клетку позади неё. Такое взятие возможно только следующим ходом.', task: 'Возьми на проходе.' },
      promotion: { title: 'Превращение пешки', text: 'Когда пешка доходит до последней горизонтали, она превращается: обычно в ферзя, самую сильную фигуру. Она также может стать ладьёй, слоном или конём.', task: 'Преврати пешку в ферзя.' },
      values: { title: 'Ценность фигур и размены', text: 'У каждой фигуры есть ценность: пешка 1, конь и слон 3, ладья 5, ферзь 9. Размен сильной фигуры на слабую — потеря материала. Забери самую ценную свободную фигуру.', task: 'Забери свободного чёрного ферзя.' },
      openings: { title: 'Принципы дебюта', text: 'В начале борись за центр (клетки e4, d4, e5 и d5), развивай коней и слонов и делай рокировку для защиты короля. Сначала это, а уже потом атакуй.', task: 'Развивай коня к центру.' },
      fork: { title: 'Вилка', text: 'Вилка — это атака двух фигур одной фигурой. Конь делает это отлично: он атакует короля и ладью одновременно, и соперник может спасти только одну.', task: 'Сделай вилку: атакуй короля и ладью.' },
      pin: { title: 'Связка', text: 'Связка приковывает фигуру к линии короля: она не может уйти, не подставив короля под шах. Чёрный конь связан слоном и не имеет хода.', task: 'Свяжи коня слоном.' },
      skewer: { title: 'Сквозной удар', text: 'Сквозной удар — наоборот, связке: сначала атакуется самая ценная фигура — здесь король под шахом, — и он должен уйти, открыв фигуру позади для вашей ладьи.', task: 'Сделай сквозной удар ладьёй.' },
      scholarsmate: { title: 'Детский мат', text: 'Детский мат — самая известная ловушка дебюта: ферзь выходит рано и целится в пешку f7, самое слабое место, защищённое только королём. Слон на c4 тоже защищает f7. Если чёрные не защитятся, Ф:f7 — мат!', task: 'Поставь детский мат: Ф:f7.' },
      defend: { title: 'Как защититься от детского мата', text: 'Защититься можно! Чёрный ферзь с d8 идёт на f6: он защищает пешку f7 и блокирует атаку. Другие защиты — развить коня (Кf6) или двинуть пешку (g6).', task: 'Защити f7: переведи ферзя на f6.' },
      endgame: { title: 'Простые эндшпили: проходная пешка', text: 'В эндшпиле проходная пешка (без вражеских пешек впереди) — золото: она сама идёт до превращения в ферзя. Твой король помогает, оставаясь рядом и открывая путь. Доведи пешку до конца!', task: 'Продвинь проходную пешку на e7.' },
      notation: { title: 'Нотация ходов', text: 'Нотация записывает каждый ход несколькими буквами: буквой фигуры и клеткой назначения. Конь — К (Кf3 = конь на f3), ферзь — Ф, ладья — Л, слон — С, король — Кр, а у пешки буквы нет (e4). Буква «x» означает взятие (Ф:f7), «+» — шах, «#» — мат.', task: 'Сыграй Кf3: конь на f3.' },
      clock: { title: 'Часы и этикет', text: 'У каждого игрока своё время на часах: сделал ход — нажал часы и передал ход. Если время вышло, ты проиграл, если только соперник не может поставить мат даже с помощью. Этикет: поздоровайся, играй без разговоров и отвлечений, предлагай ничью после своего хода и принимай поражение с рукопожатием.', task: 'Сделай ход и передай очередь: продвинь пешку на e4.' } },
      soonList: '' },
    de: { title: 'Schach-ABC', subtitle: 'Lerne Schach Schritt für Schritt, spielend.', chapters: 'Kapitel', listen: 'Anhören', stop: 'Stopp', soon: 'Bald verfügbar', soonNote: 'Diese Kapitel kommen in den nächsten Updates.', back: 'Zurück zum Kurs', demo: 'Demo ansehen', exercise: 'Du bist dran: mache den Zug', done: 'Kapitel abgeschlossen!', next: 'Nächstes Kapitel', finish: 'Zurück zum Kurs', wrong: 'Nicht dieser Zug. Versuch es noch einmal.', hint1: 'Tipp: Tippe auf die Figur, dann auf das markierte Feld.', hint2: 'Sieh dir das grün markierte Feld an.', tapPiece: 'Tippe auf die markierte Figur.', tapTarget: 'Tippe jetzt auf das Zielfeld.', tapSquare: 'Tippe auf das gesuchte Feld.', boardLabel: 'Brett des Schach-ABC', chapterOf: 'Kapitel', of: 'von', check: 'abgeschlossen', demoText: 'Sieh dir den Zug an und versuche es dann selbst.', continueStep: 'Gut gemacht! Schritt {a} von {b}: Weiter geht es, ziehe die Figur nach {sq}.', chaptersData: {
      board: { title: 'Das Brett und die Koordinaten', text: 'Das Brett hat 64 Felder. Spalten sind Buchstaben (a bis h), Reihen sind Zahlen (1 bis 8). Zusammen bilden sie die Adresse des Feldes: zum Beispiel e5.', task: 'Tippe auf Feld e5.' },
      pawn: { title: 'Der Bauer', text: 'Der Bauer zieht ein Feld vorwärts (beim ersten Zug darf er zwei Felder ziehen). Er schlägt diagonal ein Feld vorwärts.', task: 'Ziehe den Bauern nach e4.' },
      rook: { title: 'Der Turm', text: 'Der Turm zieht in gerader Linie: vorwärts, rückwärts und seitwärts, beliebig viele Felder, ohne über Figuren zu springen.', task: 'Ziehe den Turm nach d5.' },
      knight: { title: 'Der Springer', text: 'Der Springer zieht in einem „L“: zwei Felder in eine Richtung und eines zur Seite. Er springt über andere Figuren.', task: 'Ziehe den Springer nach f3.' },
      bishop: { title: 'Der Läufer', text: 'Der Läufer zieht diagonal, beliebig viele Felder, ohne über Figuren zu springen. Jeder Läufer bleibt auf Feldern seiner Farbe.', task: 'Ziehe den Läufer nach c4.' },
      queen: { title: 'Die Dame', text: 'Die Dame ist die stärkste Figur: Sie zieht gerade und diagonal, beliebig viele Felder, ohne zu springen.', task: 'Schlage die schwarze Figur mit der Dame.' },
      king: { title: 'Der König', text: 'Der König zieht ein Feld in jede Richtung. Er darf nie im Schach stehen: darum braucht er Schutz.', task: 'Ziehe den König ein Feld nach e2.' },
      mate: { title: 'Einfaches Matt', text: 'Dame und König setzen am Rand matt: Die Dame deckt die Fluchten ab und der König verteidigt die Dame.', task: 'Setze in 1 Zug matt.' },
      castling: { title: 'Die Rochade', text: 'Die Rochade ist ein besonderer Zug: Der König geht zwei Felder zur Seite und der Turm springt auf die andere Seite. Sie schützt den König und verbindet die Türme. Sie ist nur möglich, wenn keine der beiden Figuren gezogen hat, die Felder frei sind und der König nicht durch ein Schach geht.', task: 'Rochiere kurz.' },
      enpassant: { title: 'En passant schlagen', text: 'Wenn ein feindlicher Bauer zwei Felder vorrückt und neben Ihrem Bauern landet, dürfen Sie ihn schlagen, als wäre er nur ein Feld gegangen: Schlagen Sie diagonal auf das Feld dahinter. Dieser Schlag ist nur im nächsten Zug möglich.', task: 'Schlage en passant.' },
      promotion: { title: 'Bauernumwandlung', text: 'Wenn ein Bauer die letzte Reihe erreicht, wird er umgewandelt: meist in eine Dame, die stärkste Figur. Er kann auch Turm, Läufer oder Springer werden.', task: 'Verwandle den Bauern in eine Dame.' },
      values: { title: 'Figurenwert und Tausche', text: 'Jede Figur hat einen Wert: Bauer 1, Springer und Läufer 3, Turm 5, Dame 9. Eine starke Figur gegen eine schwache zu tauschen verliert Material. Nimm die wertvollste freie Figur.', task: 'Nimm die freie schwarze Dame.' },
      openings: { title: 'Eröffnungsprinzipien', text: 'Am Anfang kämpfe ums Zentrum (Felder e4, d4, e5 und d5), entwickle Springer und Läufer und rochiere, um deinen König zu schützen. Tu das, bevor du angreifst.', task: 'Entwickle den Springer zum Zentrum.' },
      fork: { title: 'Gabel', text: 'Eine Gabel greift zwei Figuren zugleich mit einer Figur an. Der Springer ist darin stark: Er greift König und Turm gemeinsam an, und der Gegner kann nur eine retten.', task: 'Mache die Gabel: greife König und Turm an.' },
      pin: { title: 'Fessel', text: 'Eine Fessel bindet eine Figur auf der Linie zum König fest: Sie kann nicht weg, ohne den König ins Schach zu bringen. Der schwarze Springer ist vom Läufer gefesselt und hat keinen Zug.', task: 'Fessele den Springer mit dem Läufer.' },
      skewer: { title: 'Spieß', text: 'Der Spieß ist das Gegenteil der Fessel: Du greifst zuerst die wertvollste Figur an — hier den König im Schach — und er muss ausweichen, wodurch die Figur dahinter für deinen Turm frei wird.', task: 'Spieße mit dem Turm.' },
      scholarsmate: { title: 'Schäfermatt', text: 'Das Schäfermatt ist die berühmteste Eröffnungsfalle: Die Dame kommt früh heraus und zielt auf den Bauern auf f7, den schwächsten Punkt, der nur vom König verteidigt wird. Der Läufer auf c4 schützt f7 ebenfalls. Wenn Schwarz nicht verteidigt, ist Dxf7 Matt!', task: 'Setze das Schäfermatt: Dxf7.' },
      defend: { title: 'Schäfermatt verteidigen', text: 'Man kann sich verteidigen! Die schwarze Dame geht von d8 nach f6: Sie schützt den Bauern auf f7 und blockiert den Angriff. Weitere Verteidigungen sind den Springer entwickeln (Sf6) oder den Bauern ziehen (g6).', task: 'Verteidige f7: Ziehe die Dame nach f6.' },
      endgame: { title: 'Einfache Endspiele: der Freibauer', text: 'Im Endspiel ist ein Freibauer (keine feindlichen Bauern vor ihm) Gold wert: Er marschiert allein bis zur Umwandlung in eine Dame. Dein König hilft, indem er in der Nähe bleibt und den Weg freimacht. Bring den Bauern bis ans Ende!', task: 'Ziehe den Freibauern nach e7.' },
      notation: { title: 'Notation der Züge', text: 'Die Notation schreibt jeden Zug in wenigen Buchstaben: den Figurenbuchstaben und das Zielfeld. Der Springer ist S (Sf3 = Springer nach f3), die Dame D, der Turm T, der Läufer L, der König K, und Bauern haben keinen Buchstaben (e4). Ein „x“ markiert einen Schlag (Dxf7), „+“ ist Schach und „#“ ist Matt.', task: 'Spiele Sf3: Springer nach f3.' },
      clock: { title: 'Uhr und Etikette', text: 'Jeder Spieler hat seine eigene Zeit auf der Uhr: Du ziehst, dann drückst du die Uhr, um den Zug zu übergeben. Läuft deine Zeit ab, verlierst du — es sei denn, der Gegner kann nicht einmal mit Hilfe mattsetzen. Etikette: Händeschütteln, ohne Reden oder Ablenken spielen, Remis nach deinem Zug anbieten und eine Niederlage mit Handschlag akzeptieren.', task: 'Mache einen Zug und übergib: Ziehe den Bauern nach e4.' } },
      soonList: '' },
    hi: { title: 'शतरंज का ABC', subtitle: 'खेलते हुए कदम-दर-कदम शतरंज सीखो।', chapters: 'अध्याय', listen: 'सुनो', stop: 'रोको', soon: 'जल्द आ रहा है', soonNote: 'ये अध्याय अगले अपडेट में आएँगे।', back: 'कोर्स पर वापस', demo: 'प्रदर्शन देखो', exercise: 'तुम्हारी बारी: चाल चलो', done: 'अध्याय पूरा!', next: 'अगला अध्याय', finish: 'कोर्स पर वापस', wrong: 'यह चाल नहीं है। फिर कोशिश करो।', hint1: 'संकेत: मोहरे पर टैप करो, फिर चिह्नित खाने पर।', hint2: 'हरे रंग से चिह्नित खाने को देखो।', tapPiece: 'चिह्नित मोहरे पर टैप करो।', tapTarget: 'अब गंतव्य खाने पर टैप करो।', tapSquare: 'माँगे गए खाने पर टैप करो।', boardLabel: 'शतरंज ABC का बोर्ड', chapterOf: 'अध्याय', of: 'में से', check: 'पूरा', demoText: 'चाल देखो, फिर तुम खुद कोशिश करो।', continueStep: 'बहुत बढ़िया! चरण {a}/{b}: आगे बढ़ो और मोहरे को {sq} पर ले जाओ।', chaptersData: {
      board: { title: 'बोर्ड और निर्देशांक', text: 'बोर्ड में 64 खाने होते हैं। स्तंभ अक्षर (a से h) और पंक्तियाँ अंक (1 से 8) हैं। साथ मिलकर वे खाने का पता बनाते हैं: उदाहरण के लिए e5।', task: 'e5 खाने पर टैप करो।' },
      pawn: { title: 'प्यादा', text: 'प्यादा एक खाना आगे चलता है (पहली चाल में दो खाने चल सकता है)। वह तिरछा, एक खाना आगे मारता है।', task: 'प्यादे को e4 पर आगे बढ़ाओ।' },
      rook: { title: 'हाथी', text: 'हाथी सीधी रेखा में चलता है: आगे, पीछे और बगल में, जितने चाहे उतने खाने, मोहरों के ऊपर से नहीं कूदता।', task: 'हाथी को d5 पर ले जाओ।' },
      knight: { title: 'घोड़ा', text: 'घोड़ा "L" आकार में चलता है: एक दिशा में दो खाने और बगल में एक। वह दूसरे मोहरों के ऊपर से कूदता है।', task: 'घोड़े को f3 पर ले जाओ।' },
      bishop: { title: 'ऊँट', text: 'ऊँट तिरछा चलता है, जितने चाहे उतने खाने, मोहरों के ऊपर से नहीं कूदता। हर ऊँट अपने रंग के खानों पर ही रहता है।', task: 'ऊँट को c4 पर ले जाओ।' },
      queen: { title: 'वज़ीर', text: 'वज़ीर सबसे शक्तिशाली मोहरा है: वह सीधा और तिरछा, जितने चाहे उतने खाने चलता है, कूदता नहीं।', task: 'वज़ीर से काला मोहरा मारो।' },
      king: { title: 'राजा', text: 'राजा किसी भी दिशा में एक खाना चलता है। वह कभी शह में नहीं रह सकता: इसलिए उसे सुरक्षा चाहिए।', task: 'राजा को एक खाना e2 पर ले जाओ।' },
      mate: { title: 'सरल मात', text: 'वज़ीर और राजा मिलकर किनारे पर मात देते हैं: वज़ीर भागने के रास्ते बंद करता है और राजा वज़ीर की रक्षा करता है।', task: '1 चाल में मात दो।' },
      castling: { title: 'कैसलिंग', text: 'कैसलिंग एक विशेष चाल है: राजा बगल में दो खाने चलता है और हाथी उसके दूसरी तरफ कूदता है। यह राजा की रक्षा करता है और हाथियों को जोड़ता है। यह तभी संभव है जब दोनों मोहरे न चले हों, खाने खाली हों और राजा शह से न गुज़रे।', task: 'छोटी कैसलिंग करो।' },
      enpassant: { title: 'एन पासां', text: 'यदि शत्रु का प्यादा दो खाने आगे बढ़कर आपके प्यादे के बगल में रुकता है, तो आप उसे ऐसे मार सकते हैं जैसे वह एक ही खाना चला हो: तिरछा, उसके पीछे वाले खाने पर। यह मार केवल अगले ही चाल में संभव है।', task: 'एन पासां से मारो।' },
      promotion: { title: 'प्यादे की पदोन्नति', text: 'जब प्यादा आखिरी पंक्ति में पहुँचता है, तो उसकी पदोन्नति होती है: आमतौर पर वज़ीर बनता है, सबसे शक्तिशाली मोहरा। वह हाथी, ऊँट या घोड़ा भी बन सकता है।', task: 'प्यादे को वज़ीर बनाओ।' },
      values: { title: 'मोहरों का मूल्य और विनिमय', text: 'हर मोहरा एक संख्या के बराबर है: प्यादा 1, घोड़ा और ऊँट 3, हाथी 5 और वज़ीर 9। मज़बूत मोहरा कमज़ोर से बदलना सामग्री गंवाना है। सबसे कीमती खुले मोहरे को मारो।', task: 'खुले काले वज़ीर को मारो।' },
      openings: { title: 'शुरुआती सिद्धांत', text: 'शुरुआत में केंद्र (खाने e4, d4, e5 और d5) के लिए लड़ो, घोड़े और ऊँट बाहर निकालो और राजा की सुरक्षा के लिए कैसलिंग करो। हमले से पहले यह करो।', task: 'घोड़े को केंद्र की ओर बढ़ाओ।' },
      fork: { title: 'फोर्क', text: 'फोर्क एक मोहरे से दो मोहरों पर एक साथ हमला है। घोड़ा इसमें बहुत अच्छा है: वह राजा और हाथी दोनों पर एक साथ हमला करता है, और विरोधी केवल एक को बचा सकता है।', task: 'फोर्क करो: राजा और हाथी पर हमला करो।' },
      pin: { title: 'पिन', text: 'पिन एक मोहरे को राजा की रेखा पर जकड़ देता है: वह राजा को शह में डाले बिना वहाँ से नहीं हट सकता। काला घोड़ा ऊँट से जकड़ा है और उसके पास कोई चाल नहीं है।', task: 'ऊँट से घोड़े को पिन करो।' },
      skewer: { title: 'स्क्यूअर', text: 'स्क्यूअर पिन का उल्टा है: पहले सबसे कीमती मोहरे पर हमला होता है — यहाँ शह में राजा — और उसे हटना पड़ता है, जिससे पीछे का मोहरा आपके हाथी के सामने आ जाता है।', task: 'हाथी से स्क्यूअर करो।' },
      scholarsmate: { title: 'स्कॉलर्स मेट', text: 'स्कॉलर्स मेट शुरुआती सबसे प्रसिद्ध जाल है: वज़ीर जल्दी बाहर आकर f7 के प्यादे को निशाना बनाता है, सबसे कमज़ोर बिंदु, जिसकी रक्षा केवल राजा करता है। c4 पर ऊँट भी f7 की रक्षा करता है। यदि काला बचाव न करे, तो Qxf7 मात है!', task: 'स्कॉलर्स मेट दो: Qxf7।' },
      defend: { title: 'स्कॉलर्स मेट से बचाव कैसे करें', text: 'बचाव संभव है! काला वज़ीर d8 से f6 जाता है: वह f7 प्यादे की रक्षा करता है और हमले को रोकता है। अन्य बचाव घोड़ा निकालना (Nf6) या प्यादा बढ़ाना (g6) हैं।', task: 'f7 की रक्षा करो: वज़ीर को f6 पर ले जाओ।' },
      endgame: { title: 'सरल एंडगेम: पास प्यादा', text: 'एंडगेम में पास प्यादा (आगे कोई शत्रु प्यादा नहीं) सोना है: वह अकेला वज़ीर बनने तक आगे बढ़ता है। तुम्हारा राजा पास रहकर और रास्ता खोलकर मदद करता है। प्यादे को अंत तक ले जाओ!', task: 'पास प्यादे को e7 पर आगे बढ़ाओ।' },
      notation: { title: 'चालों का संकेतन', text: 'संकेतन हर चाल को कुछ अक्षरों में लिखता है: मोहरे का अक्षर और गंतव्य खाना। घोड़ा N है (Nf3 = घोड़ा f3 पर), वज़ीर Q, हाथी R, ऊँट B, राजा K, और प्यादे का कोई अक्षर नहीं (e4)। "x" मार को दर्शाता है (Qxf7), "+" शह है और "#" मात है।', task: 'Nf3 खेलो: घोड़ा f3 पर।' },
      clock: { title: 'घड़ी और शिष्टाचार', text: 'हर खिलाड़ी के पास घड़ी पर अपना समय होता है: चाल चलो, फिर बारी सौंपने के लिए घड़ी दबाओ। यदि तुम्हारा समय समाप्त हो जाए तो तुम हारते हो — जब तक कि विरोधी मदद से भी मात न दे सके। शिष्टाचार: हाथ मिलाओ, बिना बोले या ध्यान भटकाए खेलो, अपनी चाल के बाद ड्रॉ प्रस्तावित करो और हार को हाथ मिलाकर स्वीकार करो।', task: 'चाल चलो और बारी सौंपो: प्यादे को e4 पर आगे बढ़ाओ।' } },
      soonList: '' },
    // Beta 242: fatia 3 dos +4 idiomas — ABC completo em zh/uk/tr/ar
    // (chrome + 21 capitulos). Estudos e pagina principal seguem na
    // fatia seguinte, ainda caindo para o ingles onde faltar traducao.
    zh: { title: '国际象棋入门', subtitle: '边玩边一步步学国际象棋。', chapters: '章节', listen: '听一听', stop: '停止', soon: '即将推出', soonNote: '这些章节将在下一次更新中推出。', back: '返回课程', demo: '观看演示', exercise: '轮到你了：走出这步棋', done: '章节完成！', next: '下一章节', finish: '返回课程', wrong: '不是这步。再试一次。', hint1: '提示：先点棋子，再点标记的格子。', hint2: '看绿色标记的格子。', tapPiece: '点高亮的棋子。', tapTarget: '现在点目标格子。', tapSquare: '点指定的格子。', boardLabel: '国际象棋入门棋盘', chapterOf: '章节', of: '共', check: '已完成', demoText: '先看这步棋，然后你自己试。', continueStep: '很好！第 {a}/{b} 步：继续，把棋子移到 {sq}。', chaptersData: {
      board: { title: '棋盘和坐标', text: '棋盘有64个格子。列是字母（a 到 h），行是数字（1 到 8）。两者组合成格子的地址：比如 e5。', task: '点 e5 格。' },
      pawn: { title: '兵', text: '兵向前走一格（第一次可以走两格）。它斜向前一格吃子。', task: '把兵推进到 e4。' },
      rook: { title: '车', text: '车沿直线走：向前、向后和横向，想走几格就几格，不能跳过棋子。', task: '把车走到 d5。' },
      knight: { title: '马', text: '马走“日”字：一个方向两格，再横走一格。它可以跳过其他棋子。', task: '把马走到 f3。' },
      bishop: { title: '象', text: '象沿斜线走，想走几格就几格，不能跳过棋子。每只象永远留在自己颜色的格子上。', task: '把象走到 c4。' },
      queen: { title: '后', text: '后是最强的棋子：沿直线和斜线走，想走几格就几格，不能跳子。', task: '用后吃掉黑棋子。' },
      king: { title: '王', text: '王向任何方向走一格。它绝不能被将军：所以它需要保护。', task: '把王移到 e2。' },
      mate: { title: '简单的将军杀棋', text: '后和王一起在边上杀棋：后封住逃路，王保护后。', task: '一步杀棋。' },
      castling: { title: '王车易位', text: '王车易位是特殊走法：王向一侧走两格，车跳到王的另一侧。它保护王并连通双车。只有当双方都未移动、格子空着、且王不经过将军格时才可以。', task: '走短易位。' },
      enpassant: { title: '吃过路兵', text: '如果对方的兵走两格停在你的兵旁边，你可以像它只走了一格那样吃掉它：斜着吃到它身后的格子。这步吃法只能紧接着在下一手走。', task: '吃过路兵。' },
      promotion: { title: '兵升变', text: '兵到达最后一行时升变：通常变成后，最强的棋子。也可以变成车、象或马。', task: '把兵升变为后。' },
      values: { title: '棋子价值与交换', text: '每个棋子都有价值：兵1，马和象3，车5，后9。用强子换弱子是丢子。吃掉落单的最贵棋子。', task: '吃掉落单的黑后。' },
      openings: { title: '开局原则', text: '开局时争夺中心（e4、d4、e5、d5 这些格子），把马和象发展出来，并易位保护王。先做好这些再进攻。', task: '把马发展到中心。' },
      fork: { title: '叉击', text: '叉击是一子同时攻击两只棋子。马最擅长此道：它同时攻击王和车，对方只能救一个。', task: '叉击：同时攻击王和车。' },
      pin: { title: '牵制', text: '牵制是把一只棋子钉在王的线上：它离开就会让王被将军。黑马被象牵制，无法动弹。', task: '用象牵制马。' },
      skewer: { title: '串击', text: '串击与牵制相反：你先攻击最贵的棋子——这里是被将军的王——它必须让开，露出后面的棋子给你的车吃。', task: '用车串击。' },
      scholarsmate: { title: '学者杀棋', text: '学者杀棋是最有名的开局陷阱：后早早出击瞄准 f7 兵，那是最弱的点，只有王防守。c4 的象也保护 f7。如果黑方不防，Qxf7 就是杀棋！', task: '下出学者杀棋：Qxf7。' },
      defend: { title: '如何防学者杀棋', text: '可以防！黑后从 d8 到 f6：保护 f7 兵并挡住进攻。其他防法还有发展马（Nf6）或推进兵（g6）。', task: '防守 f7：把后走到 f6。' },
      endgame: { title: '简单残局：通路兵', text: '残局中，通路兵（前方没有对方兵）是黄金：它独自前进直到升变为后。你的王在旁边帮忙开路。把兵送到底！', task: '把通路兵推进到 e7。' },
      notation: { title: '走法记谱', text: '记谱用几个字母写出每步棋：棋子字母加目标格。马是 N（Nf3 = 马到 f3），后 Q，车 R，象 B，王 K，兵没有字母（e4）。“x”表示吃子（Qxf7），“+”是将军，“#”是杀棋。', task: '走 Nf3：马到 f3。' },
      clock: { title: '时钟与礼仪', text: '每位棋手都有自己的时钟时间：走完棋，按一下时钟把回合交给对方。时间用完就输——除非对方即使有帮助也无法杀棋。礼仪：握手，不说话不分心，走完自己的棋后提和，输棋后握手接受。', task: '走一步并交出回合：把兵推进到 e4。' } },
      soonList: '' },
    uk: { title: 'Абетка шахів', subtitle: 'Вивчай шахи крок за кроком, граючи.', chapters: 'Розділи', listen: 'Слухати', stop: 'Стоп', soon: 'Незабаром', soonNote: 'Ці розділи з’являться в наступних оновленнях.', back: 'Назад до курсу', demo: 'Дивитися показ', exercise: 'Твій хід: зроби хід', done: 'Розділ завершено!', next: 'Наступний розділ', finish: 'Назад до курсу', wrong: 'Не той хід. Спробуй ще раз.', hint1: 'Підказка: натисни на фігуру, потім на позначену клітинку.', hint2: 'Дивися на клітинку, позначену зеленим.', tapPiece: 'Натисни на виділену фігуру.', tapTarget: 'Тепер натисни на клітинку призначення.', tapSquare: 'Натисни на потрібну клітинку.', boardLabel: 'Дошка абетки шахів', chapterOf: 'Розділ', of: 'з', check: 'завершено', demoText: 'Подивися хід, потім спробуй сам.', continueStep: 'Чудово! Крок {a} з {b}: продовжуй і переведи фігуру на {sq}.', chaptersData: {
      board: { title: 'Дошка та координати', text: 'Дошка має 64 клітинки. Стовпці — літери (a–h), ряди — цифри (1–8). Разом вони утворюють адресу клітинки: e5, наприклад.', task: 'Натисни на клітинку e5.' },
      pawn: { title: 'Пішак', text: 'Пішак ходить на одну клітинку вперед (першим ходом може на дві). Він бере по діагоналі, на одну клітинку вперед.', task: 'Просунь пішака на e4.' },
      rook: { title: 'Тура', text: 'Тура ходить по прямій: уперед, назад і вбік, на скільки завгодно клітинок, не перестрибуючи фігури.', task: 'Переведи туру на d5.' },
      knight: { title: 'Кінь', text: 'Кінь ходить літерою «Г»: дві клітинки в одному напрямку й одна вбік. Він перестрибує через інші фігури.', task: 'Переведи коня на f3.' },
      bishop: { title: 'Слон', text: 'Слон ходить по діагоналі, на скільки завгодно клітинок, не перестрибуючи фігури. Кожен слон завжди лишається на клітинках свого кольору.', task: 'Переведи слона на c4.' },
      queen: { title: 'Ферзь', text: 'Ферзь — найсильніша фігура: ходить по прямій і по діагоналі, на скільки завгодно клітинок, не перестрибуючи.', task: 'Забери чорну фігуру ферзем.' },
      king: { title: 'Король', text: 'Король ходить на одну клітинку в будь-якому напрямку. Він ніколи не може лишатися під шахом: тому йому потрібен захист.', task: 'Переведи короля на одну клітинку на e2.' },
      mate: { title: 'Простий мат', text: 'Ферзь і король разом дають мат біля краю: ферзь перекриває втечу, а король захищає ферзя.', task: 'Дай мат одним ходом.' },
      castling: { title: 'Рокіровка', text: 'Рокіровка — особливий хід: король іде на дві клітинки вбік, а тура перестрибує на інший його бік. Вона захищає короля й з’єднує тури. Дозволена, лише якщо ніхто не ходив, клітинки вільні, а король не проходить під шахом.', task: 'Зроби коротку рокіровку.' },
      enpassant: { title: 'Взяття на проході', text: 'Якщо ворожий пішак пішов на дві клітинки й став поруч із твоїм, ти можеш узяти його так, ніби він пішов лише на одну: взяття по діагоналі, на клітинку за ним. Це дозволено лише одразу наступним ходом.', task: 'Візьми пішак на проході.' },
      promotion: { title: 'Перетворення пішака', text: 'Коли пішак доходить до останнього ряду, він перетворюється: зазвичай на ферзя, найсильнішу фігуру. Може стати також турою, слоном або конем.', task: 'Перетвори пішака на ферзя.' },
      values: { title: 'Цінність фігур і розміни', text: 'Кожна фігура має цінність: пішак 1, кінь і слон 3, тура 5, ферзь 9. Розмін сильної фігури на слабку — втрата матеріалу. Бери найціннішу відкриту фігуру.', task: 'Забери вільного чорного ферзя.' },
      openings: { title: 'Принципи дебюту', text: 'На початку борися за центр (клітинки e4, d4, e5, d5), розвивай коней і слонів назовні та роби рокіровку для захисту короля. Роби це раніше за атаку.', task: 'Розвинь коня до центру.' },
      fork: { title: 'Вилка', text: 'Вилка — одночасний напад на дві фігури однією фігурою. Кінь у цьому найкращий: він атакує короля й туру разом, і суперник урятує лише одну.', task: 'Зроби вилку: атакуй короля й туру.' },
      pin: { title: 'Зв’язка', text: 'Зв’язка притискає фігуру до лінії короля: вона не може піти, щоб не відкрити короля шаху. Чорний кінь зв’язаний слоном і не має ходу.', task: 'Зв’яжи коня слоном.' },
      skewer: { title: 'Шпажка', text: 'Шпажка — навпаки зв’язці: ти спершу атакуєш найціннішу фігуру — тут короля під шахом — і вона мусить піти, відкривши фігуру позаду для твоєї тури.', task: 'Зроби шпажку турою.' },
      scholarsmate: { title: 'Дитячий мат', text: 'Дитячий мат — найвідоміша дебютна пастка: ферзь рано виходить і цілиться в пішак f7, найслабшу точку, яку захищає лише король. Слон на c4 теж захищає f7. Якщо чорні не захистяться, Qxf7 — мат!', task: 'Дай дитячий мат: Qxf7.' },
      defend: { title: 'Як захиститися від дитячого мату', text: 'Захиститися можна! Чорний ферзь із d8 іде на f6: він захищає пішак f7 і блокує напад. Інші захисти — розвинути коня (Nf6) або просунути пішак (g6).', task: 'Захисти f7: переведи ферзя на f6.' },
      endgame: { title: 'Прості ендшпілі: прохідний пішак', text: 'В ендшпілі прохідний пішак (без ворожих пішаків попереду) — золото: він сам іде до перетворення на ферзя. Твій король допомагає, тримаючись поруч і розчищаючи шлях. Доведи пішак до кінця!', task: 'Просунь прохідного пішака на e7.' },
      notation: { title: 'Запис ходів', text: 'Запис пише кожен хід кількома літерами: літера фігури та клітинка призначення. Кінь — N (Nf3 = кінь на f3), ферзь Q, тура R, слон B, король K, а пішак літери не має (e4). «x» позначає взяття (Qxf7), «+» — шах, «#» — мат.', task: 'Зіграй Nf3: кінь на f3.' },
      clock: { title: 'Годинник і етикет', text: 'Кожен гравець має свій час на годиннику: зробив хід — натисни годинник, щоб передати хід. Якщо час вийшов, ти програв — хіба що суперник не може дати мат навіть із допомогою. Етикет: потисни руку, грай без розмов і відволікань, пропонуй нічию після свого ходу й приймай поразку рукостисканням.', task: 'Зроби хід і передай чергу: просунь пішак на e4.' } },
      soonList: '' },
    tr: { title: 'Satranç ABC', subtitle: 'Satrancı oynayarak adım adım öğren.', chapters: 'Bölümler', listen: 'Dinle', stop: 'Durdur', soon: 'Çok yakında', soonNote: 'Bu bölümler sonraki güncellemelerde gelecek.', back: 'Kursa dön', demo: 'Demoyu izle', exercise: 'Sıra sende: hamleni yap', done: 'Bölüm tamamlandı!', next: 'Sonraki bölüm', finish: 'Kursa dön', wrong: 'O hamle değil. Tekrar dene.', hint1: 'İpucu: taşa dokun, sonra işaretli kareye dokun.', hint2: 'Yeşille işaretli kareye bak.', tapPiece: 'Vurgulanan taşa dokun.', tapTarget: 'Şimdi hedef kareye dokun.', tapSquare: 'İstenen kareye dokun.', boardLabel: 'Satranç ABC tahtası', chapterOf: 'Bölüm', of: '/', check: 'tamamlandı', demoText: 'Hamleyi izle, sonra sen dene.', continueStep: 'Çok iyi! {a}/{b}. adım: devam et ve taşı {sq} karesine götür.', chaptersData: {
      board: { title: 'Tahta ve koordinatlar', text: 'Tahtada 64 kare var. Sütunlar harflerdir (a–h), sıralar rakamlardır (1–8). Birlikte karenin adresini oluştururlar: örneğin e5.', task: 'e5 karesine dokun.' },
      pawn: { title: 'Piyon', text: 'Piyon bir kare ileri gider (ilk hamlesinde iki gidebilir). Çapraz olarak, bir kare ileri yakalar.', task: 'Piyonu e4’e ilerlet.' },
      rook: { title: 'Kale', text: 'Kale düz hatta gider: ileri, geri ve yanlara, istediği kadar kare, taşların üzerinden atlamadan.', task: 'Kaleyi d5’e götür.' },
      knight: { title: 'At', text: 'At “L” şeklinde gider: bir yönde iki kare ve yana bir kare. Diğer taşların üzerinden atlar.', task: 'Atı f3’e götür.' },
      bishop: { title: 'Fil', text: 'Fil çapraz gider, istediği kadar kare, taşların üzerinden atlamadan. Her fil her zaman kendi rengindeki karelerde kalır.', task: 'Fili c4’e götür.' },
      queen: { title: 'Vezir', text: 'Vezir en güçlü taştır: düz hatta ve çapraz gider, istediği kadar kare, atlamadan.', task: 'Siyah taşı vezirle yakala.' },
      king: { title: 'Şah', text: 'Şah her yönde bir kare gider. Asla şah altında kalamaz: bu yüzden korunmaya ihtiyacı vardır.', task: 'Şahı bir kare e2’ye taşı.' },
      mate: { title: 'Basit mat', text: 'Vezir ve şah birlikte kenarda mat eder: vezir kaçışları kapatır, şah veziri korur.', task: '1 hamlede mat et.' },
      castling: { title: 'Rok', text: 'Rok özel bir hamledir: şah yana iki kare gider ve kale onun öbür yanına atlar. Şahı korur ve kaleleri birbirine bağlar. Yalnızca hiçbiri oynamadıysa, kareler boşsa ve şah şah altından geçmiyorsa geçerlidir.', task: 'Kısa roku yap.' },
      enpassant: { title: 'Geçerken alma', text: 'Bir düşman piyonu iki kare ilerleyip piyonunun yanına gelirse, onu sanki bir kare gitmiş gibi alabilirsin: çapraz olarak arkasındaki kareye alırsın. Bu alma yalnızca hemen sonraki hamlede geçerlidir.', task: 'Piyonu geçerken al.' },
      promotion: { title: 'Piyon terfisi', text: 'Piyon son sıraya vardığında terfi eder: genellikle en güçlü taş olan vezir olur. Kale, fil veya at da olabilir.', task: 'Piyonu vezire terfi ettir.' },
      values: { title: 'Taş değerleri ve değişimler', text: 'Her taşın bir değeri var: piyon 1, at ve fil 3, kale 5, vezir 9. Güçlü bir taşı zayıfa takas etmek malzeme kaybetmektir. Boştaki en değerli taşı yakala.', task: 'Boştaki siyah veziri yakala.' },
      openings: { title: 'Açılış ilkeleri', text: 'Başlangıçta merkez için savaş (e4, d4, e5, d5 kareleri), atları ve filleri dışarı geliştir ve şahı korumak için rok yap. Saldırmadan önce bunları yap.', task: 'Atı merkeze geliştir.' },
      fork: { title: 'Çatal', text: 'Çatal, bir taşla aynı anda iki taşa saldırmaktır. At bunda çok iyidir: şahı ve kaleyi birlikte saldırır, rakip yalnızca birini kurtarabilir.', task: 'Çatal yap: şahı ve kaleyi saldır.' },
      pin: { title: 'Açmaz', text: 'Açmaz, bir taşı şahın hattına kilitler: o taş şahı şaha açmadan çıkamaz. Siyah at fille açmazda ve hamlesi yoktur.', task: 'Atı fille açmaza al.' },
      skewer: { title: 'Şiş', text: 'Şiş açmazın tersidir: önce en değerli taşa saldırırsın — burada şah, şah altında — o çekilmek zorunda kalır ve arkadaki taşı kalene açığa çıkarır.', task: 'Kaleyle şiş yap.' },
      scholarsmate: { title: 'Çoban matı', text: 'Çoban matı en ünlü açılış tuzağıdır: vezir erken çıkar ve yalnızca şahın koruduğu en zayıf nokta olan f7 piyonunu hedefler. c4’teki fil de f7’yi korur. Siyah savunmazsa Qxf7 mattır!', task: 'Çoban matını ver: Qxf7.' },
      defend: { title: 'Çoban matına karşı savunma', text: 'Savunabilirsin! d8’deki siyah vezir f6’ya gider: f7 piyonunu korur ve saldırıyı kapatır. Diğer savunmalar atı geliştirmek (Nf6) veya piyonu sürmek (g6).', task: 'f7’yi savun: veziri f6’ya taşı.' },
      endgame: { title: 'Basit oyun sonları: geçer piyon', text: 'Oyun sonunda geçer piyon (önünde düşman piyonu olmayan) altındır: vezir olana kadar tek başına yürür. Şahın yakında durup yolu açarak yardım eder. Piyonu sona kadar götür!', task: 'Geçer piyonu e7’ye ilerlet.' },
      notation: { title: 'Hamle notasyonu', text: 'Notasyon her hamleyi birkaç harfle yazar: taşın harfi ve hedef kare. At N’dir (Nf3 = at f3’e), vezir Q, kale R, fil B, şah K ve piyonun harfi yoktur (e4). “x” yakalamayı gösterir (Qxf7), “+” şah, “#” mattır.', task: 'Nf3 oyna: at f3’e.' },
      clock: { title: 'Saat ve görgü', text: 'Her oyuncunun saatte kendi süresi var: oynadın, sırayı vermek için saati bastın. Süren biterse kaybedersin — rakip yardımla bile mat edemiyorsa hariç. Görgü: el sıkış, konuşmadan veya dikkat dağıtmadan oyna, hamleni yaptıktan sonra beraberlik teklif et ve yenilgiyi el sıkışarak kabul et.', task: 'Bir hamle yap ve sırayı ver: piyonu e4’e ilerlet.' } },
      soonList: '' },
    ar: { title: 'أبجدية الشطرنج', subtitle: 'تعلّم الشطرنج خطوة بخطوة باللعب.', chapters: 'الفصول', listen: 'استمع', stop: 'إيقاف', soon: 'قريبًا', soonNote: 'تصل هذه الفصول في التحديثات القادمة.', back: 'العودة إلى الدورة', demo: 'شاهد العرض', exercise: 'دورك: نفّذ الحركة', done: 'اكتمل الفصل!', next: 'الفصل التالي', finish: 'العودة إلى الدورة', wrong: 'ليست هذه الحركة. حاول مرة أخرى.', hint1: 'تلميح: المس القطعة ثم المربع المعلّم.', hint2: 'انظر إلى المربع المعلّم بالأخضر.', tapPiece: 'المس القطعة المظللة.', tapTarget: 'الآن المس مربع الوجهة.', tapSquare: 'المس المربع المطلوب.', boardLabel: 'لوحة أبجدية الشطرنج', chapterOf: 'الفصل', of: 'من', check: 'مكتمل', demoText: 'شاهد الحركة ثم جرّب بنفسك.', continueStep: 'أحسنت! الخطوة {a} من {b}: تابع وانقل القطعة إلى {sq}.', chaptersData: {
      board: { title: 'اللوحة والإحداثيات', text: 'اللوحة فيها 64 مربعًا. الأعمدة حروف (a إلى h) والصفوف أرقام (1 إلى 8). معًا يكوّنان عنوان المربع: e5 مثلًا.', task: 'المس المربع e5.' },
      pawn: { title: 'البيدق', text: 'البيدق يتحرك مربعًا واحدًا إلى الأمام (في أول حركة يمكنه مربعان). يأسر قطريًا، مربعًا واحدًا إلى الأمام.', task: 'قدّم البيدق إلى e4.' },
      rook: { title: 'القلعة', text: 'القلعة تتحرك في خط مستقيم: إلى الأمام والخلف والجوانب، كم شاءت من المربعات، دون القفز فوق القطع.', task: 'حرّك القلعة إلى d5.' },
      knight: { title: 'الحصان', text: 'الحصان يتحرك على شكل «L»: مربعان في اتجاه ومربع إلى الجانب. يقفز فوق القطع الأخرى.', task: 'حرّك الحصان إلى f3.' },
      bishop: { title: 'الفيل', text: 'الفيل يتحرك قطريًا، كم شاء من المربعات، دون القفز فوق القطع. كل فيل يبقى دائمًا على مربعات لونه.', task: 'حرّك الفيل إلى c4.' },
      queen: { title: 'الوزير', text: 'الوزير أقوى قطعة: يتحرك في خط مستقيم وقطريًا، كم شاء من المربعات، دون القفز.', task: 'اسر القطعة السوداء بالوزير.' },
      king: { title: 'الملك', text: 'الملك يتحرك مربعًا واحدًا في أي اتجاه. لا يمكنه أبدًا البقاء تحت الكش: لذلك يحتاج إلى حماية.', task: 'حرّك الملك مربعًا واحدًا إلى e2.' },
      mate: { title: 'كش مات بسيط', text: 'الوزير والملك معًا يميتان قرب الحافة: الوزير يغطي الهروب والملك يحمي الوزير.', task: 'أعطِ كش مات في حركة واحدة.' },
      castling: { title: 'التبييت', text: 'التبييت حركة خاصة: الملك يتحرك مربعين جانبًا والقلعة تقفز إلى الجهة الأخرى منه. يحمي الملك ويربط القلعتين. لا يصح إلا إذا لم تتحرك أي قطعة، والمربعات خالية، والملك لا يمر بالكش.', task: 'نفّذ التبييت القصير.' },
      enpassant: { title: 'الأسر بالمرور', text: 'إذا تقدّم بيدق معادٍ مربعين وتوقف بجانب بيدقك، يمكنك أسره كأنه تقدّم مربعًا واحدًا: الأسر قطري إلى المربع خلفه. هذا الأسر يصح فقط في الحركة التالية مباشرة.', task: 'اسر البيدق بالمرور.' },
      promotion: { title: 'ترقية البيدق', text: 'عندما يصل البيدق إلى الصف الأخير يترقى: عادة إلى وزير، أقوى قطعة. يمكنه أيضًا أن يصبح قلعة أو فيلًا أو حصانًا.', task: 'رقِّ البيدق إلى وزير.' },
      values: { title: 'قيم القطع والتبادل', text: 'لكل قطعة قيمة: البيدق 1، الحصان والفيل 3، القلعة 5، الوزير 9. مبادلة قطعة قوية بضعيفة خسارة مادية. اسر أغلى قطعة متروكة.', task: 'اسر الوزير الأسود المتروك.' },
      openings: { title: 'مبادئ الافتتاح', text: 'في البداية قاتل من أجل الوسط (مربعات e4 وd4 وe5 وd5)، وطوّر الأحصنة والفيلة إلى الخارج، وبيّت لحماية الملك. افعل ذلك قبل الهجوم.', task: 'طوّر الحصان نحو الوسط.' },
      fork: { title: 'الشوكة', text: 'الشوكة هي مهاجمة قطعتين في وقت واحد بقطعة واحدة. الحصان ممتاز في ذلك: يهاجم الملك والقلعة معًا، ولا يستطيع الخصم إنقاذ سوى واحدة.', task: 'نفّذ الشوكة: هاجم الملك والقلعة.' },
      pin: { title: 'التثبيت', text: 'التثبيت يحبس قطعة على خط الملك: لا تستطيع المغادرة دون كشف الملك للكش. الحصان الأسود مثبت بالفيل ولا حركة له.', task: 'ثبّت الحصان بالفيل.' },
      skewer: { title: 'السيخ', text: 'السيخ عكس التثبيت: تهاجم أولًا القطعة الأغلى — هنا الملك، تحت الكش — فيضطر إلى الابتعاد، كاشفًا القطعة خلفه لقلعتك.', task: 'نفّذ السيخ بالقلعة.' },
      scholarsmate: { title: 'مات الباحث', text: 'مات الباحث أشهر فخ في الافتتاح: يخرج الوزير مبكرًا ويستهدف بيدق f7، أضعف نقطة، يدافع عنه الملك فقط. الفيل في c4 يحمي f7 أيضًا. إذا لم يدافع الأسود، Qxf7 كش مات!', task: 'أعطِ مات الباحث: Qxf7.' },
      defend: { title: 'كيف تدافع عن مات الباحث', text: 'يمكنك الدفاع! الوزير الأسود في d8 يذهب إلى f6: يحمي بيدق f7 ويغلق الهجوم. دفاعات أخرى تطوير الحصان (Nf6) أو دفع البيدق (g6).', task: 'دافع عن f7: حرّك الوزير إلى f6.' },
      endgame: { title: 'نهايات بسيطة: البيدق السالك', text: 'في النهاية، البيدق السالك (لا بيادق معادية أمامه) ذهب: يتقدم وحده حتى يصبح وزيرًا. يساعدك ملكك بالبقاء قريبًا وفتح الطريق. أوصل البيدق إلى النهاية!', task: 'قدّم البيدق السالك إلى e7.' },
      notation: { title: 'تدوين الحركات', text: 'التدوين يكتب كل حركة بأحرف قليلة: حرف القطعة ومربع الوجهة. الحصان N (Nf3 = حصان إلى f3)، الوزير Q، القلعة R، الفيل B، الملك K، والبيدق بلا حرف (e4). «x» يعني الأسر (Qxf7)، «+» كش، و«#» كش مات.', task: 'العب Nf3: حصان إلى f3.' },
      clock: { title: 'الساعة وآداب اللعبة', text: 'لكل لاعب وقته على الساعة: تلعب ثم تضغط الساعة لتمرير الدور. إذا نفد وقتك تخسر — إلا إذا عجز الخصم عن الإماتة حتى بالمساعدة. الآداب: صافح، العب دون حديث أو تشتيت، اعرض التعادل بعد حركتك، وتقبّل الهزيمة بمصافحة.', task: 'نفّذ حركة ومرّر الدور: قدّم البيدق إلى e4.' } },
      soonList: '' }
  };

  // --- Capítulos: peças do demo e do exercício (casas "e4" etc.) ---
  // demo: sequência de casas que a peça percorre; exercise: posição e lance certo.
  // Beta 292 (relato do Gabriel): o exercício repete TODOS os
  // movimentos da demonstração — os passos são demoPath[1:] (torre
  // d5 depois h5, cavalo f3 depois e5, dama captura h5 depois h8,
  // rei e2 depois f2) e o capítulo só conclui no último passo.
  // Peão (passo duplo e2-e4), bispo (diagonal f1-c4) e relógio são
  // 1 lance só: demoPath deles não lista mais as casas do caminho.
  var CHAPTERS = [
    // Beta 290: capitulo 1 mostra a posicao inicial completa (antes
    // o tabuleiro vinha vazio e parecia que as pecas sumiram).
    { id: 'board', icon: null, demoPath: ['a1', 'b2', 'c3', 'd4', 'e5', 'f6', 'g7', 'h8'], pieces: { a1: 'wR', b1: 'wN', c1: 'wB', d1: 'wQ', e1: 'wK', f1: 'wB', g1: 'wN', h1: 'wR', a2: 'wP', b2: 'wP', c2: 'wP', d2: 'wP', e2: 'wP', f2: 'wP', g2: 'wP', h2: 'wP', a7: 'bP', b7: 'bP', c7: 'bP', d7: 'bP', e7: 'bP', f7: 'bP', g7: 'bP', h7: 'bP', a8: 'bR', b8: 'bN', c8: 'bB', d8: 'bQ', e8: 'bK', f8: 'bB', g8: 'bN', h8: 'bR' }, from: null, targets: ['e5'], demoPiece: null },
    { id: 'pawn', icon: 'wP', demoPath: ['e2', 'e4'], pieces: { e2: 'wP', d3: 'bP' }, from: 'e2', targets: ['e4'] },
    { id: 'rook', icon: 'wR', demoPath: ['d1', 'd5', 'h5'], pieces: { d1: 'wR' }, from: 'd1', targets: ['d5'] },
    { id: 'knight', icon: 'wN', demoPath: ['g1', 'f3', 'e5'], pieces: { g1: 'wN' }, from: 'g1', targets: ['f3'] },
    { id: 'bishop', icon: 'wB', demoPath: ['f1', 'c4'], pieces: { f1: 'wB' }, from: 'f1', targets: ['c4'] },
    { id: 'queen', icon: 'wQ', demoPath: ['d1', 'h5', 'h8'], pieces: { d1: 'wQ', h5: 'bR' }, from: 'd1', targets: ['h5'] },
    { id: 'king', icon: 'wK', demoPath: ['e1', 'e2', 'f2'], pieces: { e1: 'wK' }, from: 'e1', targets: ['e2'] },
    { id: 'mate', icon: 'wQ', demoPath: ['b6', 'b7'], pieces: { a8: 'bK', b6: 'wQ', c7: 'wK' }, from: 'b6', targets: ['b7'] },
    // Fatia 2 (Beta 233): roque, en passant e promoção. rookFrom/
    // rookTo movem a torre no roque; epSq é o peão capturado de
    // passagem (sai do tabuleiro); promoteTo vira a peça nova.
    { id: 'castling', icon: 'wK', demoPath: ['e1', 'g1'], pieces: { e1: 'wK', h1: 'wR', e8: 'bK' }, from: 'e1', targets: ['g1'], rookFrom: 'h1', rookTo: 'f1' },
    { id: 'enpassant', icon: 'wP', demoPath: ['e5', 'd6'], pieces: { e5: 'wP', d5: 'bP', e1: 'wK', e8: 'bK' }, from: 'e5', targets: ['d6'], epSq: 'd5' },
    { id: 'promotion', icon: 'wP', demoPath: ['e7', 'e8'], pieces: { e7: 'wP', a1: 'wK', h8: 'bK' }, from: 'e7', targets: ['e8'], promoteTo: 'wQ' },
    // Fatia 3 (Beta 235): valor das peças/trocas (capturar a dama
    // solta vale mais) e princípios de abertura (desenvolver o
    // cavalo para o centro). Lances provados legais com python-chess.
    { id: 'values', icon: 'wQ', demoPath: ['d1', 'd5'], pieces: { d1: 'wQ', d5: 'bQ', e1: 'wK', e8: 'bK' }, from: 'd1', targets: ['d5'] },
    { id: 'openings', icon: 'wN', demoPath: ['g1', 'f3'], pieces: { g1: 'wN', e1: 'wK', e8: 'bK', e7: 'bP' }, from: 'g1', targets: ['f3'] },
    // Fatia 4 (Beta 236): garfo (Nc7+ ataca Ke8 e Ra8), cravada
    // (Bb5 prende Nc6 ao Ke8) e espeto (Re4+ expoe Qe8 atras de Ke6).
    // Lances provados legais com python-chess.
    { id: 'fork', icon: 'wN', demoPath: ['b5', 'c7'], pieces: { b5: 'wN', a8: 'bR', e8: 'bK', e1: 'wK' }, from: 'b5', targets: ['c7'] },
    { id: 'pin', icon: 'wB', demoPath: ['c4', 'b5'], pieces: { c4: 'wB', c6: 'bN', e8: 'bK', e1: 'wK' }, from: 'c4', targets: ['b5'] },
    { id: 'skewer', icon: 'wR', demoPath: ['d1', 'e1'], pieces: { d1: 'wR', e6: 'bK', e8: 'bQ', a1: 'wK' }, from: 'd1', targets: ['e1'] },  // Beta 295: torre em d1 (em e1 ja comecava dando xeque, posicao ilegal); Re1+ e o espeto
    // Fatia 5 (Beta 237): mate do pastor (Qxf7# com o bispo de c4
    // defendendo), defesa (Qf6 protege f7) e finais simples (peão
    // passado e6-e7). Lances provados legais com python-chess.
    { id: 'scholarsmate', icon: 'wQ', demoPath: ['h5', 'f7'], pieces: { h5: 'wQ', c4: 'wB', f7: 'bP', d7: 'bP', d8: 'bQ', e8: 'bK', e1: 'wK' }, from: 'h5', targets: ['f7'] },
    { id: 'defend', icon: 'bQ', demoPath: ['d8', 'f6'], pieces: { d8: 'bQ', h5: 'wQ', c4: 'wB', f7: 'bP', e8: 'bK', e1: 'wK' }, from: 'd8', targets: ['f6'] },
    { id: 'endgame', icon: 'wP', demoPath: ['e6', 'e7'], pieces: { e6: 'wP', e4: 'wK', a8: 'bK' }, from: 'e6', targets: ['e7'] },
    // Fatia 6 (Beta 238): notação (Cf3/Nf3 a partir de g1) e
    // relógio/etiqueta (avançar e4 e passar a vez). Lances provados
    // legais com python-chess; com estes, o curso fica completo.
    { id: 'notation', icon: 'wN', demoPath: ['g1', 'f3'], pieces: { g1: 'wN', e1: 'wK', e2: 'wP', f1: 'wB', e8: 'bK', e7: 'bP', d8: 'bQ' }, from: 'g1', targets: ['f3'] },
    { id: 'clock', icon: 'wP', demoPath: ['e2', 'e4'], pieces: { e2: 'wP', e1: 'wK', e8: 'bK', d7: 'bP' }, from: 'e2', targets: ['e4'] }
  ];

  var root = null;
  var progress = null;   // {done:{capitulo:true}} salvo por conta
  var progressOwner = '';  // Ciclo 7: dono (minusculas) do progresso em memoria
  var progressDiskExisted = false;
  var progressDeletedOwner = '';
  var sessionMismatchFor = '';  // Ciclo 7: 409 trava o sync desta conta
  var view = null;       // {chapter, phase:'demo'|'exercise', selected, hints, demoTimer, step, done}
  var demoTimer = null;

  function bridge() {
    try { return window.__capybaraStudyState ? window.__capybaraStudyState() : null; } catch (e) { return null; }
  }
  function lang() {
    var b = bridge();
    var l = b && b.language;
    return TEXT[l] ? l : 'pt';  // Beta 242: ABC completo nos 11 idiomas (fatia 3 dos +4); sem TEXT volta ao portugues
  }
  function t() { return TEXT[lang()]; }
  function storageKey() {
    var b = bridge();
    // Ciclo 6 (P1-1): chave em minusculas, igual Estudos.
    return 'capybara-abc-v1:' +
      String((b && b.username) || 'local').toLowerCase();
  }
  function legacyStorageKey() {
    var b = bridge();
    return 'capybara-abc-v1:' + ((b && b.username) || 'local');
  }
  function loadProgress() {
    progress = { done: {} };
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
        if (!parsed || !parsed.done || typeof parsed.done !== 'object') return;
        Object.keys(parsed.done).forEach(function (id) {
          if (parsed.done[id]) progress.done[id] = true;
        });
        if (key !== keys[0]) migrated = true;
      });
      if (migrated) {
        try {
          window.localStorage.setItem(keys[0], JSON.stringify(progress));
          window.localStorage.removeItem(legacyStorageKey());
        } catch (e) {
          if (isQuotaError(e)) noteStudyNotice('quota');  // Ciclo 8
        }
      }
    } catch (e) { /* sem storage: só memória */ }
  }
  // Ciclo 7 (multi-aba): reler-e-fundir (uniao) antes de gravar.
  function mergeDiskProgress(disk) {
    if (!progress || !disk || !disk.done || typeof disk.done !== 'object') return false;
    var changed = false;
    Object.keys(disk.done).forEach(function (id) {
      if (disk.done[id] && !progress.done[id]) { progress.done[id] = true; changed = true; }
    });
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
  function saveProgress() {
    if (!progress || !ownerMatchesBridge()) return;
    var disk = readDiskProgress();
    if (disk === null) {
      if (progressDiskExisted || progressDeletedOwner === progressOwner) {
        progressDeletedOwner = progressOwner;
        return;  // apagado no logout: nao ressuscita
      }
    } else {
      progressDiskExisted = true;
      if (progressDeletedOwner === progressOwner) progressDeletedOwner = '';
      mergeDiskProgress(disk);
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
    if (mergeDiskProgress(disk) && !view) renderIndex();
    syncProgressToServer();
  }
  // Beta 289 (fila Kids/ABC): checks tambem na conta (rota
  // /studies/learning-progress); aparelho e a fonte imediata, servidor
  // funde uniao. Convidado nao sincroniza; falha e silenciosa.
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
  function syncProgressToServer() {
    try {
      var b = bridge();
      var user = b && b.username;
      if (!user || String(user).toLowerCase() === 'guest' || !window.fetch) return;
      if (!ownerMatchesBridge()) return;
      if (sessionMismatchFor === String(user).toLowerCase()) return;
      var payload = { username: user, abc: { done: Object.keys(progress.done).filter(function (id) { return progress.done[id]; }) } };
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
            if (lastSyncedKey === key) lastSyncedKey = '';
          });
        }
        if (r.status === 401) noteStudyNotice('auth');  // Ciclo 8
        if (!r.ok) { if (lastSyncedKey === key) lastSyncedKey = ''; return null; }
        // Ciclo 8: badge/diploma na hora apos POST ok com mudanca.
        var nowBridge = bridge();
        if (nowBridge && nowBridge.username === user) {
          noteStudySynced({ acked: payload.abc.done.length,
                            newly_completed: [], complete: true });
        }
        return r.json().catch(function () { return null; });
      }).then(function (data) {
        if (!data || !data.abc || !ownerMatchesBridge()) return;
        var now = bridge();
        if (!now || now.username !== user) return;
        var serverDisk = { done: {} };
        (data.abc.done || []).forEach(function (id) { serverDisk.done[id] = true; });
        if (mergeDiskProgress(serverDisk)) {
          try { if (window.localStorage) window.localStorage.setItem(storageKey(), JSON.stringify(progress)); } catch (e) { if (isQuotaError(e)) noteStudyNotice('quota'); }
          if (!view) renderIndex();
        }
        lastSyncedKey = user + ':' + JSON.stringify({ username: user, abc: { done: Object.keys(progress.done).filter(function (id) { return progress.done[id]; }) } });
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
              return null;
            });
          }
          return r.ok ? r.json() : null;
        })
        .then(function (data) {
          // Ciclo 6 (P1-2): resposta da conta anterior nao funde
          // nem posta na conta atual (troca sem reload).
          var now = bridge();
          if (!now || now.username !== user) return;
          if (!data || !data.abc || !progress) return;
          if (typeof mergeDiskProgress === 'function') {
            mergeDiskProgress(readDiskProgress());
          }
          var changed = false;
          (data.abc.done || []).forEach(function (id) {
            if (!progress.done[id]) { progress.done[id] = true; changed = true; }
          });
          if (changed) {
            try { if (window.localStorage) window.localStorage.setItem(storageKey(), JSON.stringify(progress)); } catch (e) { if (isQuotaError(e)) noteStudyNotice('quota'); }
            if (!view) renderIndex();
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
    window.addEventListener('storage', function (event) {
      if (event && progress && event.key === storageKey()) convergeFromDisk();
    });
    window.addEventListener('pageshow', function () { convergeFromDisk(); });
  } catch (e) { /* opcional */ }
  // --- Narracao (Beta 289, fila Kids/ABC): mesmo desenho do Kids --
  // melhor voz do aparelho p/ o idioma, ritmo por idioma, uma fala
  // por frase. Sem speechSynthesis, silencio (o texto segue na tela).
  var SPEECH_LANGS = { pt: 'pt-BR', en: 'en-US', es: 'es-ES', fr: 'fr-FR', ru: 'ru-RU', de: 'de-DE', hi: 'hi-IN', zh: 'zh-CN', uk: 'uk-UA', tr: 'tr-TR', ar: 'ar-EG' };
  var SPEECH_RATES = { pt: 0.95, en: 0.98, es: 0.95, fr: 0.95, ru: 0.92, de: 0.92, hi: 0.88, zh: 0.95, uk: 0.95, tr: 0.95, ar: 0.95 };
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

  function stopDemo() {
    if (demoTimer) { clearInterval(demoTimer); demoTimer = null; }
  }
  // Beta 289: data-piece igual ao tabuleiro online/Kids (offset fino).
  function pieceImg(code) {
    var piece = code.charAt(0) === 'w' ? code.charAt(1) : code.charAt(1).toLowerCase();
    return '<img src="/static/pieces/' + code + '.svg" alt="" draggable="false" data-piece="' + piece + '">';
  }
  function checkSvg() {
    return '<svg class="abc-check" viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="24" r="20" fill="#1f9d63"/><path d="M14 25 l7 7 l13 -14" stroke="#fff" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  }
  function sqName(f, r) { return 'abcdefgh'[f] + (r + 1); }
  function sqXY(name) { return ['abcdefgh'.indexOf(name[0]), parseInt(name[1], 10) - 1]; }

  // --- Regras simples (mesma base do Modo Kids) ---
  function inside(f, r) { return f >= 0 && f < 8 && r >= 0 && r < 8; }
  function legalTargets(type, f, r, occupied) {
    var out = [];
    function slide(df, dr) {
      var nf = f + df, nr = r + dr;
      while (inside(nf, nr)) {
        out.push([nf, nr]);
        if (occupied[nf + ',' + nr]) break;
        nf += df; nr += dr;
      }
    }
    if (type === 'p') {
      if (inside(f, r + 1) && !occupied[f + ',' + (r + 1)]) out.push([f, r + 1]);
      if (r === 1 && inside(f, r + 2) && !occupied[f + ',' + (r + 1)] && !occupied[f + ',' + (r + 2)]) out.push([f, r + 2]);
      [f - 1, f + 1].forEach(function (nf) {
        if (inside(nf, r + 1) && occupied[nf + ',' + (r + 1)]) out.push([nf, r + 1]);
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

  function renderIndex() {
    stopDemo();
    view = null;
    var L = t();
    var html = '<div class="abc-topbar"><button type="button" class="abc-btn ghost small" data-action="studies">' + L.back + '</button></div>' +
      '<h4 class="abc-h">' + L.chapters + '</h4><div class="abc-list">';  // Beta 290: voltar aos Estudos
    CHAPTERS.forEach(function (ch, i) {
      var data = L.chaptersData[ch.id];
      var done = !!progress.done[ch.id];
      html += '<button type="button" class="abc-chapter" data-chapter="' + ch.id + '">' +
        '<span class="abc-chapter-icon">' + (ch.icon ? pieceImg(ch.icon) : '<svg viewBox="0 0 48 48" aria-hidden="true"><rect x="6" y="6" width="16" height="16" fill="#e8c97a"/><rect x="26" y="6" width="16" height="16" fill="#7a5a33"/><rect x="6" y="26" width="16" height="16" fill="#7a5a33"/><rect x="26" y="26" width="16" height="16" fill="#e8c97a"/></svg>') + '</span>' +
        '<span class="abc-chapter-copy"><strong>' + (i + 1) + '. ' + data.title + '</strong><small>' + data.task + '</small></span>' +
        (done ? checkSvg() : '') + '</button>';
    });
    html += '</div>';
    // Curso completo (Beta 238): sem capítulos "em breve", a caixa some.
    if (L.soonList) {
      html += '<div class="abc-soon"><h5>' + L.soon + '</h5><p>' + L.soonNote + '</p><p class="abc-soon-list">' + L.soonList + '</p></div>';
    }
    root.innerHTML = html;
  }

  function openChapter(id) {
    stopDemo();
    var ch = CHAPTERS.filter(function (c) { return c.id === id; })[0];
    if (!ch) return;
    view = { chapter: ch, phase: 'demo', selected: null, hints: 0, demoStep: 0, step: 0, done: false };
    renderChapter();
    playDemo();
  }

  function boardHtml(pieces, opts) {
    // opts: {highlight:Set de casas, pieceAt:casa da peça em destaque, targets:Set, onTarget}
    var squares = '';
    for (var r = 7; r >= 0; r--) {
      for (var f = 0; f < 8; f++) {
        var name = sqName(f, r);
        var dark = (f + r) % 2 === 0;
        var cls = 'abc-sq' + (dark ? ' dark' : '');
        if (opts.highlight && opts.highlight[name]) cls += ' hl';
        if (opts.pieceAt === name) cls += ' piece-here';
        if (opts.targets && opts.targets[name]) cls += ' target';
        if (opts.hintSquare === name) cls += ' hint';
        var content = pieces[name] ? pieceImg(pieces[name]) : '';
        // Beta 355 (Gabriel): numero da fileira do lado DIREITO
        // (coluna h), como no treino Coordenadas.
        if (f === 7) content += '<span class="abc-rank" aria-hidden="true">' + (r + 1) + '</span>';
        // Beta 355: o ponto de destino nao apaga mais o numero.
        if (opts.targets && opts.targets[name] && !pieces[name]) content += '<span class="abc-dot" aria-hidden="true"></span>';
        squares += '<button type="button" class="' + cls + '" data-sq="' + name + '" aria-label="' + name + '">' + content + '</button>';
      }
    }
    var coords = '';
    for (var cf = 0; cf < 8; cf++) coords += '<span>' + 'abcdefgh'[cf] + '</span>';
    return '<div><div class="abc-board" role="group" aria-label="' + t().boardLabel + '">' + squares + '</div>' +
      '<div class="abc-coords" aria-hidden="true">' + coords + '</div></div>';
  }

  function arrowSvg(fromName, toName) {
    var a = sqXY(fromName), b = sqXY(toName);
    // viewBox 800x800: centro da casa (f,r) com fileira 8 no topo.
    var x1 = a[0] * 100 + 50, y1 = (7 - a[1]) * 100 + 50;
    var x2 = b[0] * 100 + 50, y2 = (7 - b[1]) * 100 + 50;
    return '<svg class="abc-arrow" viewBox="0 0 800 800" aria-hidden="true"><defs><marker id="abc-ah" markerWidth="10" markerHeight="10" refX="7" refY="3" orient="auto"><path d="M0 0 L8 3 L0 6 Z" fill="#e8b93e"/></marker></defs>' +
      '<line x1="' + x1 + '" y1="' + y1 + '" x2="' + x2 + '" y2="' + y2 + '" stroke="#e8b93e" stroke-width="10" marker-end="url(#abc-ah)" opacity="0.9"/></svg>';
  }

  // Beta 292: passos do exercício = movimentos da demonstração.
  // Coordenadas (sem peça) seguem 1 toque na casa pedida.
  function chapterSteps(ch) {
    return ch.from ? ch.demoPath.slice(1) : ch.targets.slice();
  }
  function currentFrom() {
    var steps = chapterSteps(view.chapter);
    return view.step === 0 ? view.chapter.from : steps[view.step - 1];
  }
  function currentTarget() {
    return chapterSteps(view.chapter)[view.step];
  }
  function continueText() {
    var steps = chapterSteps(view.chapter);
    return t().continueStep
      .replace('{a}', String(view.step + 1))
      .replace('{b}', String(steps.length))
      .replace('{sq}', currentTarget());
  }

  function renderChapter() {
    var L = t();
    var ch = view.chapter;
    var data = L.chaptersData[ch.id];
    var idx = CHAPTERS.indexOf(ch);
    var pieces = {};
    Object.keys(ch.pieces).forEach(function (k) { pieces[k] = ch.pieces[k]; });
    var opts = { highlight: {}, targets: null, pieceAt: null, hintSquare: null };
    var arrow = '';
    var status = '';
    if (view.phase === 'demo') {
      var stepSq = ch.demoPath[Math.min(view.demoStep, ch.demoPath.length - 1)];
      if (ch.icon) {
        // a peça do demo percorre o caminho; as demais peças fixas ficam
        Object.keys(ch.pieces).forEach(function (k) { if (k !== ch.from) pieces[k] = ch.pieces[k]; });
        // A peca sai da origem ao percorrer o caminho (sem duplicar
        // no tabuleiro durante o demo).
        if (ch.from) delete pieces[ch.from];
        pieces[stepSq] = ch.icon;
        // Lances especiais no último passo do demo: o peão promovido
        // vira dama, o peão capturado no en passant sai e a torre do
        // roque pula para o outro lado do rei.
        if (view.demoStep >= ch.demoPath.length - 1) {
          if (ch.promoteTo) pieces[stepSq] = ch.promoteTo;
          if (ch.epSq) delete pieces[ch.epSq];
          if (ch.rookFrom) { pieces[ch.rookTo] = ch.pieces[ch.rookFrom]; delete pieces[ch.rookFrom]; }
        }
        opts.pieceAt = stepSq;
        if (view.demoStep > 0) arrow = arrowSvg(ch.demoPath[view.demoStep - 1], stepSq);
      } else {
        opts.highlight[stepSq] = true;
        opts.pieceAt = stepSq;
      }
      status = L.demoText;
    } else if (view.phase === 'exercise') {
      if (ch.from) {
        // Beta 292: aplica os passos já feitos (a peça anda de
        // verdade entre um passo e outro, captura some do
        // tabuleiro) e o lance especial se completa no fim:
        // promoção vira dama, o peão do en passant sai e a torre
        // do roque muda de casa.
        var steps = chapterSteps(ch);
        var fromSq = currentFrom();
        for (var si = 0; si < view.step; si++) {
          var prevSq = si === 0 ? ch.from : steps[si - 1];
          pieces[steps[si]] = pieces[prevSq] || ch.pieces[ch.from];
          delete pieces[prevSq];
        }
        if (view.done) {
          if (ch.promoteTo) pieces[steps[steps.length - 1]] = ch.promoteTo;
          if (ch.epSq) delete pieces[ch.epSq];
          if (ch.rookFrom) { pieces[ch.rookTo] = ch.pieces[ch.rookFrom]; delete pieces[ch.rookFrom]; }
        }
        opts.pieceAt = view.done ? steps[steps.length - 1] : fromSq;
        // Beta 292 (bolinhas eternas): alvo só com peça selecionada
        // E capítulo não concluído; as bolinhas nascem da casa
        // atual da peça, não mais sempre da origem.
        if (view.selected && !view.done) {
          var xy = sqXY(fromSq);
          var occ = {};
          Object.keys(pieces).forEach(function (k) { if (k !== fromSq) occ[k] = true; });
          var type = (pieces[fromSq] || 'wQ').charAt(1).toLowerCase();
          opts.targets = {};
          legalTargets(type, xy[0], xy[1], occ).forEach(function (sq) { opts.targets[sqName(sq[0], sq[1])] = true; });
          // Roque e en passant não aparecem nas regras simples: a
          // casa do lance especial entra como alvo ao selecionar.
          if (ch.rookFrom || ch.epSq) opts.targets[currentTarget()] = true;
        }
        if (view.hints >= 2 && !view.done) opts.hintSquare = currentTarget();
      } else {
        if (view.hints >= 2 && !view.done) opts.hintSquare = ch.targets[0];
      }
      status = view.done ? L.done
        : (view.step > 0 ? continueText()
          : (ch.from ? (view.selected ? L.tapTarget : L.tapPiece) : L.tapSquare));
    }
    var footer = '';
    if (view.phase === 'demo') {
      footer = '<button type="button" class="abc-btn" data-action="exercise">' + L.exercise + '</button>';
    } else if (view.done) {
      var hasNext = idx < CHAPTERS.length - 1;
      footer = (hasNext ? '<button type="button" class="abc-btn" data-action="next">' + L.next + '</button>' : '') +
        '<button type="button" class="abc-btn ghost" data-action="back">' + L.finish + '</button>';
    }
    root.innerHTML =
      '<div class="abc-topbar"><button type="button" class="abc-btn ghost small" data-action="back">' + L.back + '</button>' +
      '<button type="button" class="abc-btn ghost small" data-action="listen">' + L.listen + '</button>' +
      '<span class="abc-crumb">' + L.chapterOf + ' ' + (idx + 1) + ' ' + L.of + ' ' + CHAPTERS.length + '</span></div>' +
      '<h4 class="abc-h">' + data.title + '</h4>' +
      '<p class="abc-text">' + data.text + '</p>' +
      '<p class="abc-task">' + (view.phase === 'demo' ? L.demo : data.task) + '</p>' +
      '<div class="abc-board-holder">' + boardHtml(pieces, opts) + arrow + '</div>' +
      '<p class="abc-status" data-role="status" role="status" aria-live="polite">' + status + '</p>' + footer;
    paintListen();  // Beta 290: estado do Ouvir apos re-render
  }

  // Cliques delegados na raiz (um ouvinte só): capítulos, casas e ações.
  function onRootClick(ev) {
    var target = ev.target.closest ? ev.target.closest('button') : null;
    if (!target || !root.contains(target)) return;
    if (target.hasAttribute('data-chapter')) { openChapter(target.getAttribute('data-chapter')); return; }
    if (target.hasAttribute('data-sq')) { onSquare(target.getAttribute('data-sq')); return; }
    var action = target.getAttribute('data-action');
    if (action === 'studies') { stopSpeech(); if (window.showLobbyArea) window.showLobbyArea('studies', true); return; }
    if (!action || !view) return;
    var idx = CHAPTERS.indexOf(view.chapter);
    if (action === 'listen') {
      var data = t().chaptersData[view.chapter.id];
      speak(data.title + '. ' + data.text + ' ' + data.task);
    }
    else if (action === 'back') { stopSpeech(); renderIndex(); }
    else if (action === 'exercise') {
      stopDemo();
      view.phase = 'exercise';
      renderChapter();
    } else if (action === 'next' && idx >= 0 && idx < CHAPTERS.length - 1) {
      stopSpeech();
      openChapter(CHAPTERS[idx + 1].id);
    }
  }

  function playDemo() {
    stopDemo();
    var ch = view.chapter;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      view.demoStep = ch.demoPath.length - 1;
      renderChapter();
      return;
    }
    demoTimer = setInterval(function () {
      if (!view || view.phase !== 'demo') { stopDemo(); return; }
      view.demoStep += 1;
      if (view.demoStep >= ch.demoPath.length) view.demoStep = ch.demoPath.length - 1;
      renderChapter();
      if (view.demoStep >= ch.demoPath.length - 1) stopDemo();
    }, 650);
  }

  function setStatus(text) {
    var s = root.querySelector('[data-role="status"]');
    if (s) s.textContent = text;
  }

  function onSquare(name) {
    if (!view || view.phase !== 'exercise' || view.done) return;
    var ch = view.chapter;
    if (!ch.from) { // capítulo das coordenadas: tocar na casa certa
      if (name === ch.targets[0]) finishChapter();
      else wrongMove();
      return;
    }
    if (!view.selected) {
      if (name === currentFrom()) {
        view.selected = true;
        renderChapter();
      } else {
        wrongMove();
      }
      return;
    }
    if (name === currentFrom()) return; // tocar na peça de novo não pune
    if (name === currentTarget()) {
      // Beta 292: acertou um passo; só conclui no último. No meio
      // do caminho a peça já fica selecionada na casa nova (as
      // bolinhas mostram de onde ela sai agora) e a dica zera,
      // porque o alvo mudou.
      view.step += 1;
      view.hints = 0;
      if (view.step >= chapterSteps(ch).length) finishChapter();
      else {
        view.selected = true;
        renderChapter();
        setStatus(continueText());
      }
    } else wrongMove();
  }

  function wrongMove() {
    var L = t();
    view.hints += 1;
    view.selected = false;
    if (view.hints === 1) setStatus(L.wrong + ' ' + L.hint1);
    else if (view.hints >= 2) { setStatus(L.hint2); renderChapter(); setStatus(L.hint2); }
    else setStatus(L.wrong);
  }

  function finishChapter() {
    var L = t();
    view.done = true;
    view.selected = false; // Beta 292: sem seleção, sem bolinhas no fim
    progress.done[view.chapter.id] = true;
    saveProgress();
    renderChapter();
    setStatus(L.done);
  }

  // Títulos fixos (área e cartões de entrada) acompanham o idioma.
  function paintStaticTitles() {
    var L = t();
    var title = document.getElementById('abc-title');
    if (title) title.textContent = L.title;
    var sub = document.getElementById('abc-subtitle');
    if (sub) sub.textContent = L.subtitle;
    ['abc-entry-studies-title'].forEach(function (id) {
      var elx = document.getElementById(id);
      if (elx) elx.textContent = L.title;
    });
  }

  function open() {
    root = document.getElementById('abc-root');
    if (!root) return;
    if (!root.hasAttribute('data-delegated')) {
      root.setAttribute('data-delegated', '1');
      root.addEventListener('click', onRootClick);
    }
    loadProgress();
    paintStaticTitles();
    renderIndex();
    loadProgressFromServer();  // Beta 289: funde os checks da conta
  }
  function pause() { stopDemo(); stopSpeech(); }
  function reset() {
    stopDemo(); stopSpeech();
    sessionMismatchFor = '';  // Ciclo 8: A->B->A volta a sincronizar
    progress = null;
    progressOwner = '';
    progressDiskExisted = false;
    view = null;
    lastSyncedKey = '';
  }
  function refreshLanguage() {
    if (!root) return;
    loadProgress();
    paintStaticTitles();
    if (view) { stopDemo(); renderChapter(); }
    else renderIndex();
  }

  window.CapybaraAbc = { open: open, pause: pause, reset: reset, refreshLanguage: refreshLanguage };
})();
