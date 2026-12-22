#!/usr/bin/env python3
"""Gera static/capybara-gambits.js: 10 gambitos, lição guiada e 50 exercícios cada.

Cada gambito tem 10 variantes/subvariantes curadas. De cada variante saem
5 exercícios (posições reais da linha, com o lance certo e a continuação),
totalizando 50 exercícios por gambito e 500 no total.

Beta 348: cada variante também publica a linha completa (``lesson``, UCIs)
e ``teach_until`` (quantos plies ensinar antes dos exercícios: até a
posição do 1º exercício do bloco; armadilhas/linhas que terminam em mate
ensinam até o fim). A regeneração FUNDE com o arquivo já publicado:
nomes/ideias/notas traduzidos que só existem no publicado (es/fr/ru/de/hi)
são preservados, e id/FEN/moves de exercício nunca mudam em silêncio —
se a linha nova geraria exercício diferente do publicado, o gerador
para com erro em vez de quebrar progresso sincronizado/missões.
"""
import json
import os

import chess

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ("pt", "en", "es", "fr", "ru", "de", "hi")


def names(pt, en, es, fr, ru, de, hi):
    return dict(zip(LANGS, (pt, en, es, fr, ru, de, hi)))


# Traduções das ideias dos gambitos (es, fr, ru, de, hi). Entram no build pelo id do gambito.
IDEA_I18N = {
    "kings": {
        "es": "Entrega el peón de f4 para abrir la columna f, desviar el peón de e5 y atacar f7.",
        "fr": "Sacrifie le pion f4 pour ouvrir la colonne f, dévier le pion e5 et attaquer f7.",
        "ru": "Пожертвуйте пешку f4, откройте f-линию, отвлеките пешку e5 и атакуйте f7.",
        "de": "Opfere den f-Bauern, öffne die f-Linie, lenke den e5-Bauern ab und greife f7 an.",
        "hi": "f4 का प्यादा दें, f-फ़ाइल खोलें, e5 के प्यादे को हटाएँ और f7 पर हमला करें।"
    },
    "queens": {
        "es": "Ofrece c4 para desviar el peón de d5 y dominar después el centro con e4.",
        "fr": "Propose c4 pour dévier le pion d5 et dominer ensuite le centre avec e4.",
        "ru": "Предложите c4, чтобы отвлечь пешку d5, а затем захватить центр ходом e4.",
        "de": "Biete c4 an, um den d5-Bauern abzulenken, und beherrsche danach das Zentrum mit e4.",
        "hi": "c4 देकर d5 के प्यादे को हटाएँ और फिर e4 से केंद्र पर कब्ज़ा करें।"
    },
    "evans": {
        "es": "En la Italiana, b4 desvía el alfil para jugar c3 y d4 y ganar el centro.",
        "fr": "Dans l’Italienne, b4 dévie le fou pour jouer c3 et d4 et prendre le centre.",
        "ru": "В Итальянской партии b4 отвлекает слона, чтобы сыграть c3 и d4 и взять центр.",
        "de": "In der Italienischen Partie lenkt b4 den Läufer ab, damit c3 und d4 das Zentrum erobern.",
        "hi": "इतालवी में b4 बिशप को हटाता है ताकि c3 और d4 से केंद्र मिले।"
    },
    "danish": {
        "es": "Entrega dos peones para que los dos alfiles apunten a f7 y g7.",
        "fr": "Sacrifier deux pions pour que les deux fous visent f7 et g7.",
        "ru": "Пожертвуйте две пешки, чтобы оба слона били по f7 и g7.",
        "de": "Opfere zwei Bauern, damit beide Läufer auf f7 und g7 zielen.",
        "hi": "दो प्यादे दें ताकि दोनों बिशप f7 और g7 पर निशाना साधें।"
    },
    "scotch": {
        "es": "d4 abre el centro y Bc4 convierte el peón en un ataque a f7.",
        "fr": "d4 ouvre le centre et Fc4 transforme le pion en attaque sur f7.",
        "ru": "d4 открывает центр, а Bc4 превращает пешку в атаку на f7.",
        "de": "d4 öffnet das Zentrum und Bc4 verwandelt den Bauern in einen Angriff auf f7.",
        "hi": "d4 केंद्र खोलता है और Bc4 प्यादे को f7 पर हमले में बदल देता है।"
    },
    "budapest": {
        "es": "Contra 1.d4, e5 entrega un peón para que el caballo salte a g4 y lo recupere con ataque.",
        "fr": "Contre 1.d4, e5 sacrifie un pion pour que le cavalier saute en g4 et le reprenne avec attaque.",
        "ru": "Против 1.d4 ход e5 жертвует пешку: конь идёт на g4 и возвращает её атакой.",
        "de": "Gegen 1.d4 opfert e5 einen Bauern, damit der Springer nach g4 geht und ihn mit Angriff zurückholt.",
        "hi": "1.d4 के विरुद्ध e5 एक प्यादा देता है ताकि घोड़ा g4 पर जाकर हमले से उसे वापस ले।"
    },
    "benko": {
        "es": "Entrega el peón b para abrir las columnas a y b contra el rey blanco.",
        "fr": "Sacrifier le pion b pour ouvrir les colonnes a et b contre le roi blanc.",
        "ru": "Пожертвуйте пешку b, чтобы открыть линии a и b против белого короля.",
        "de": "Opfere den b-Bauern, um die a- und b-Linien gegen den weißen König zu öffnen.",
        "hi": "b प्यादा दें ताकि सफ़ेद राजा के विरुद्ध a और b फ़ाइलें खुलें।"
    },
    "latvian": {
        "es": "Contra Nf3, f5 entrega un peón para abrir la columna f y atacar e4.",
        "fr": "Contre Nf3, f5 sacrifie un pion pour ouvrir la colonne f et attaquer e4.",
        "ru": "Против Nf3 ход f5 жертвует пешку, открывая f-линию и атакуя e4.",
        "de": "Gegen Nf3 opfert f5 einen Bauern, öffnet die f-Linie und greift e4 an.",
        "hi": "Nf3 के विरुद्ध f5 एक प्यादा देता है, f-फ़ाइल खोलता है और e4 पर हमला करता है।"
    },
    "englund": {
        "es": "Contra 1.d4, e5 entrega un peón para que Qe7 y Qb4+ preparen la trampa.",
        "fr": "Contre 1.d4, e5 sacrifie un pion pour que Qe7 et Qb4+ tendent le piège.",
        "ru": "Против 1.d4 ход e5 жертвует пешку, чтобы Qe7 и Qb4+ устроили ловушку.",
        "de": "Gegen 1.d4 opfert e5 einen Bauern, damit Qe7 und Qb4+ die Falle stellen.",
        "hi": "1.d4 के विरुद्ध e5 एक प्यादा देता है ताकि Qe7 और Qb4+ जाल बिछाएँ।"
    },
    "smith-morra": {
        "es": "Contra la Siciliana, entrega un peón para desarrollar todo y atacar la columna c.",
        "fr": "Contre la Sicilienne, sacrifie un pion pour tout développer et attaquer la colonne c.",
        "ru": "Против сицилианской пожертвуйте пешку, чтобы быстро развиться и атаковать c-линию.",
        "de": "Gegen die Sizilianische Verteidigung opfere einen Bauern, entwickle alles und greife die c-Linie an.",
        "hi": "सिसिलियन के विरुद्ध एक प्यादा दें, सब कुछ विकसित करें और c-फ़ाइल पर हमला करें।"
    }
}


GAMBITS = [
    {
        "id": "kings", "side": "white", "eco": "C30–C39", "icon": "♔",
        "names": names("Gambito do Rei", "King's Gambit", "Gambito de rey", "Gambit du roi",
                       "Королевский гамбит", "Königsgambit", "राजा गैम्बिट"),
        "idea": {"pt": "Entrega o peão de f4 para abrir a coluna f, tirar o peão de e5 e atacar f7.",
                 "en": "Give up the f-pawn to open the f-file, deflect the e5 pawn and attack f7."},
        "lesson": "e4 e5 f4 exf4 Nf3 g5 Bc4",
        "notes": {
            "pt": ["Ocupe o centro e prepare f4.", "Ofereça o peão: se ele pegar, a coluna f abre.",
                   "Desenvolva atacando e5 e impedindo Qh4+.", "Mire em f7, o ponto mais fraco do rei preto."],
            "en": ["Take the centre and prepare f4.", "Offer the pawn: if it is taken, the f-file opens.",
                   "Develop, hit e5 and stop Qh4+.", "Aim at f7, the weakest point near Black's king."],
        },
        "variants": [
            ("Aceito clássico (Kieseritzky)", "h4 quebra a cadeia g5 e o cavalo entra em e5.",
             "h4 breaks the g5 chain and the knight lands on e5.",
             "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ne5 Nf6 d4 d6 Nd3 Nxe4 Bxf4 Bg7 Nc3 Nxc3 bxc3 c5"),
            ("Muzio", "Sacrifício de cavalo: roque, coluna f e dama entram com tudo.",
             "Knight sacrifice: castling, the f-file and the queen crash in.",
             "e4 e5 f4 exf4 Nf3 g5 Bc4 g4 O-O gxf3 Qxf3 Qf6 e5 Qxe5 d3 Bh6 Nc3 Ne7 Bd2 Nbc6"),
            ("Gambito do Bispo", "Bc4 sem Nf3: desenvolvimento rápido e pressão em f7.",
             "Bc4 without Nf3: fast development and pressure on f7.",
             "e4 e5 f4 exf4 Bc4 Nf6 d3 d5 exd5 Bd6 Nc3 O-O Nge2 c6 dxc6 Nxc6 O-O Bg4"),
            ("Contragambito Falkbeer", "Se as pretas jogam d5, devolva e ataque o peão avançado e4.",
             "If Black plays d5, give it back and attack the advanced e4 pawn.",
             "e4 e5 f4 d5 exd5 e4 d3 Nf6 dxe4 Nxe4 Nf3 Bc5 Qe2 Bf5 Nc3 Qe7 Be3 Bxe3 Qxe3 O-O"),
            ("Recusado clássico", "Contra Bc5, c3 e d4 ganham o centro com tempo.",
             "Against Bc5, c3 and d4 seize the centre with tempo.",
             "e4 e5 f4 Bc5 Nf3 d6 c3 Nf6 d4 exd4 cxd4 Bb6 Nc3 O-O Bd3 Nc6 Be3 Bg4"),
            ("Cunningham", "Contra Be7 e Bh4+, g3 e roque transformam o xeque em ataque.",
             "Against Be7 and Bh4+, g3 and castling turn the check into an attack.",
             "e4 e5 f4 exf4 Nf3 Be7 Bc4 Bh4+ g3 fxg3 O-O gxh2+ Kh1 d5 exd5 Nf6 Nc3 O-O d4 Bg4"),
            ("Allgaier", "Ng5 e Nxf7: sacrifício para expor o rei no centro.",
             "Ng5 and Nxf7: a sacrifice to expose the king in the centre.",
             "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ng5 h6 Nxf7 Kxf7 d4 d5 Bxf4 dxe4 Nc3 Nf6 Bc4+ Kg7"),
            ("Salvio", "Ne5 e d4: o centro abre enquanto a dama preta passeia.",
             "Ne5 and d4: the centre opens while Black's queen wanders.",
             "e4 e5 f4 exf4 Nf3 g5 Bc4 g4 Ne5 Qh4+ Kf1 Nh6 d4 d6 Nd3 f3 g3 Qh3+ Kf2 Qh5"),
            ("Hanstein", "Bc4 e d4 sólidos: recupere f4 com peças ativas.",
             "Solid Bc4 and d4: win f4 back with active pieces.",
             "e4 e5 f4 exf4 Nf3 g5 Bc4 Bg7 d4 d6 O-O h6 c3 Nc6 Qb3 Qe7 g3 Bh3 Bxf7+ Qxf7"),
            ("Breyer", "d4 cedo: abra o centro antes que as pretas se consolidem.",
             "Early d4: open the centre before Black consolidates.",
             "e4 e5 f4 exf4 Nf3 g5 d4 g4 Ne5 Qh4+ g3 fxg3 hxg3 Qxh1 Nc3 d6 Nd3 Be7 Bxf4 Qh5"),
        ],
    },
    {
        "id": "queens", "side": "white", "eco": "D06–D69", "icon": "♛",
        "names": names("Gambito da Dama", "Queen's Gambit", "Gambito de dama", "Gambit dame",
                       "Ферзевый гамбит", "Damengambit", "रानी गैम्बिट"),
        "idea": {"pt": "Ofereça c4 para desviar o peão de d5 e dominar o centro com e4 depois.",
                 "en": "Offer c4 to deflect the d5 pawn and dominate the centre with e4 later."},
        "lesson": "d4 d5 c4 e6 Nc3 Nf6 Bg5",
        "notes": {
            "pt": ["Controle o centro com d4.", "Desafie d5 oferecendo o peão c.",
                   "Desenvolva pressionando d5.", "Prenda o cavalo de f6, defensor de d5."],
            "en": ["Control the centre with d4.", "Challenge d5 by offering the c-pawn.",
                   "Develop while pressuring d5.", "Pin the f6 knight, the defender of d5."],
        },
        "variants": [
            ("Aceito", "Recupere c4 com o bispo e prepare e4 no centro.",
             "Win c4 back with the bishop and prepare central e4.",
             "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 Qe2 b5 Bb3 Bb7 a4 b4 Nbd2 Nbd7"),
            ("Recusado Ortodoxo", "Pressão clássica em d5 e minoria no flanco da dama.",
             "Classical pressure on d5 and a queenside minority attack.",
             "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6 Rc1 Bb7 cxd5 Nxd5 Bxe7 Qxe7"),
            ("Eslava", "a4 impede b5 e o bispo recupera c4 sem perder tempo.",
             "a4 stops b5 and the bishop recovers c4 without losing time.",
             "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O O-O Qe2 Nbd7 e4 Bg6"),
            ("Semi-Eslava", "e3 e Bd3: prepare e4 contra o centro preto.",
             "e3 and Bd3: prepare e4 against Black's centre.",
             "d4 d5 c4 c6 Nf3 Nf6 Nc3 e6 e3 Nbd7 Bd3 dxc4 Bxc4 b5 Bd3 Bb7 O-O a6 e4 c5"),
            ("Tarrasch", "Troque em d5 e explore o peão isolado com g3 e Bg2.",
             "Trade on d5 and squeeze the isolated pawn with g3 and Bg2.",
             "d4 d5 c4 e6 Nc3 c5 cxd5 exd5 Nf3 Nc6 g3 Nf6 Bg2 Be7 O-O O-O Bg5 cxd4 Nxd4 h6"),
            ("Chigorin", "Contra Nc6, cxd5 e e3 abrem linhas para as peças brancas.",
             "Against Nc6, cxd5 and e3 open lines for White's pieces.",
             "d4 d5 c4 Nc6 Nf3 Bg4 cxd5 Bxf3 gxf3 Qxd5 e3 e5 Nc3 Bb4 Bd2 Bxc3 Bxc3 exd4"),
            ("Contragambito Albin", "Contra e5, g3 e Bg2 cercam o peão avançado d4.",
             "Against e5, g3 and Bg2 surround the advanced d4 pawn.",
             "d4 d5 c4 e5 dxe5 d4 Nf3 Nc6 g3 Bg4 Bg2 Qd7 O-O O-O-O Qa4 Kb8 Rd1 Nge7"),
            ("Cambridge Springs", "Nd2 e Qc2 neutralizam a cravada e a dama em a5.",
             "Nd2 and Qc2 neutralise the pin and the queen on a5.",
             "d4 d5 c4 e6 Nc3 Nf6 Bg5 Nbd7 Nf3 c6 e3 Qa5 Nd2 Bb4 Qc2 O-O Be2 dxc4 Bxf6 Nxf6"),
            ("Ragozin", "Contra Bb4, Rc1 e e3 preparam a ruptura central.",
             "Against Bb4, Rc1 and e3 prepare the central break.",
             "d4 d5 c4 e6 Nf3 Nf6 Nc3 Bb4 Bg5 h6 Bxf6 Qxf6 e3 O-O Rc1 c6 Bd3 dxc4 Bxc4 Nd7"),
            ("Viena", "e4 e exf6: golpe tático contra o centro preto.",
             "e4 and exf6: a tactical blow against Black's centre.",
             "d4 d5 c4 e6 Nc3 Nf6 Bg5 dxc4 e4 c5 Bxc4 cxd4 Bd3 dxc3 bxc3 Qa5 Ne2 Nc6 O-O Be7"),
        ],
    },
    {
        "id": "evans", "side": "white", "eco": "C51–C52", "icon": "♝",
        "names": names("Gambito Evans", "Evans Gambit", "Gambito Evans", "Gambit Evans",
                       "Гамбит Эванса", "Evans-Gambit", "इवांस गैम्बिट"),
        "idea": {"pt": "Na Italiana, b4 desvia o bispo para jogar c3 e d4 ganhando o centro.",
                 "en": "In the Italian, b4 deflects the bishop so c3 and d4 seize the centre."},
        "lesson": "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3",
        "notes": {
            "pt": ["Centro e desenvolvimento.", "Ataque e5 com o cavalo.", "Mire em f7 com o bispo.",
                   "Ofereça b4: o bispo sai da diagonal.", "c3 vem com tempo e prepara d4."],
            "en": ["Centre and development.", "Attack e5 with the knight.", "Aim the bishop at f7.",
                   "Offer b4: the bishop leaves the diagonal.", "c3 comes with tempo and prepares d4."],
        },
        "variants": [
            ("Principal", "c3, d4 e roque: centro forte e ataque rápido.",
             "c3, d4 and castling: a strong centre and a fast attack.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O d6 cxd4 Bb6 Nc3 Nf6 e5 dxe5 Re1 Be6"),
            ("Defesa Comprometida", "Se pegarem tudo, e5 abre a posição contra o rei no centro.",
             "If Black grabs everything, e5 opens the position against the central king.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O dxc3 Qb3 Qf6 e5 Qg6 Nxc3 Nge7 Bg5 f6 exf6 gxf6 Bh6"),
            ("Defesa Lasker", "Qb3 ataca f7 e b7 enquanto as pretas devolvem o peão.",
             "Qb3 hits f7 and b7 while Black returns the pawn.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 d6 Qb3 Qd7 dxe5 Bb6 O-O Na5 Qc2 Nxc4 Be3 Nxe3 fxe3 Nf6 Nbd2 O-O Rad1"),
            ("Recusado", "Contra Bb6, a4 e Nc3 ganham espaço e o centro.",
             "Against Bb6, a4 and Nc3 gain space and the centre.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bb6 a4 a6 Nc3 Nf6 Nd5 Nxd5 exd5 Ne7 d4 exd4 O-O O-O Be3 Re8 Qd2 c6"),
            ("Aceito moderno (Be7)", "d4 e Bd3: centro e ataque mesmo sem o bispo em a5.",
             "d4 and Bd3: centre and attack even without the bishop on a5.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Be7 d4 Na5 Bd3 exd4 cxd4 d5 e5 c5 O-O cxd4 Bg5 h6 Bh4 g5 Bg3"),
            ("Stone-Ware", "Contra Bc5 de novo, d4 e e5 empurram as peças pretas.",
             "Against Bc5 again, d4 and e5 push Black's pieces back.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Bc5 d4 exd4 cxd4 Bb6 Nc3 Nf6 e5 d5 exf6 dxc4 fxg7 Rg8 Bg5 Qe7 Qe2 Kd8 O-O"),
            ("Anderssen", "Roque cedo e d4: desenvolvimento acima do material.",
             "Early castling and d4: development over material.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 O-O d6 d4 Bb6 dxe5 dxe5 Qxd8+ Nxd8 Bg5 f6 Be3 Ne7 Nbd2 c6 Rad1 Bd7"),
            ("Waller", "Contra Nge7, cxd4 e Nc3 completam o centro.",
             "Against Nge7, cxd4 and Nc3 complete the centre.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O Nge7 cxd4 d5 exd5 Nxd5 Nc3 Be6 Qb3 Qd7 a4 Bb6"),
            ("Mayet", "Qb3 cedo: pressão em f7 antes do roque preto.",
             "Early Qb3: pressure on f7 before Black castles.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 Qb3 Qe7 e5 Bb6 O-O Nh6 Ba3 d6 Nbd2 Qd8 exd6 cxd6"),
            ("Pierce", "Se pegarem c3, Nxc3 e Qb3 criam ameaças imediatas.",
             "If Black takes on c3, Nxc3 and Qb3 create immediate threats.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O dxc3 Nxc3 Nge7 Qb3 d6 Bxf7+ Kf8 Bg5 d5 exd5"),
        ],
    },
    {
        "id": "danish", "side": "white", "eco": "C21", "icon": "♟",
        "names": names("Gambito Dinamarquês", "Danish Gambit", "Gambito danés", "Gambit danois",
                       "Датский гамбит", "Dänisches Gambit", "डेनिश गैम्बिट"),
        "idea": {"pt": "Entregue dois peões para os dois bispos mirarem f7 e g7.",
                 "en": "Give up two pawns so both bishops aim at f7 and g7."},
        "lesson": "e4 e5 d4 exd4 c3 dxc3 Bc4",
        "notes": {
            "pt": ["Centro primeiro.", "Abra a posição com d4.", "Ofereça o segundo peão com c3.",
                   "O bispo entra mirando f7; o outro vai para b2."],
            "en": ["Centre first.", "Open the position with d4.", "Offer the second pawn with c3.",
                   "The bishop aims at f7; the other one lands on b2."],
        },
        "variants": [
            ("Principal", "Os dois bispos em diagonais longas contra o rei.",
             "Both bishops on long diagonals against the king.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 d6 Nf3 Nc6 O-O Be6 Bxe6 fxe6 Qb3 Qd7 Nc3 Nf6"),
            ("Recusado (d5)", "Contra d5, cxd4 devolve e fica com centro forte.",
             "Against d5, cxd4 gives it back with a strong centre.",
             "e4 e5 d4 exd4 c3 d5 exd5 Qxd5 cxd4 Nc6 Nf3 Bg4 Be2 Bb4+ Nc3 Bxf3 Bxf3 Qc4 Be3 Nf6"),
            ("Schlechter", "Bxd5 e Bxf7+: o golpe clássico do Dinamarquês.",
             "Bxd5 and Bxf7+: the classic Danish blow.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 d5 Bxd5 Nf6 Bxf7+ Kxf7 Qxd8 Bb4+ Qd2 Bxd2+ Nxd2 c5"),
            ("Aceito moderno", "Nxc3 e Bc4: só um peão pelo desenvolvimento.",
             "Nxc3 and Bc4: just one pawn for development.",
             "e4 e5 d4 exd4 c3 dxc3 Nxc3 Nc6 Bc4 Bc5 Nf3 d6 O-O Nf6 Bg5 h6 Bh4 O-O Nd5 Be6"),
            ("Sorensen", "e5 e exf6 abrem linhas contra o rei preto.",
             "e5 and exf6 open lines against Black's king.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 Nf6 e5 d5 exf6 dxc4 Qxd8+ Kxd8 fxg7 Bxg7 Nf3 Nc6 Bg5+ Ke8"),
            ("Com Nf3", "Nf3 antes de c3: ordem flexível, mesma ideia.",
             "Nf3 before c3: a flexible move order, same idea.",
             "e4 e5 d4 exd4 Nf3 Nc6 c3 dxc3 Bc4 cxb2 Bxb2 d6 O-O Nf6 Nc3 Be7 Qb3 O-O Rad1 Bd7"),
            ("Defesa d6", "Contra d6, Nf3 e roque mantêm a pressão dos bispos.",
             "Against d6, Nf3 and castling keep the bishops' pressure.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 d6 Nf3 Nc6 O-O Be6 Bxe6 fxe6 Qb3 Qd7 Nxc3 Nf6 Ng5 Nd8"),
            ("Defesa Bb4+", "Contra o xeque, Nc3 e e5 ganham tempo atacando.",
             "Against the check, Nc3 and e5 gain time by attacking.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 Bb4+ Nc3 Nf6 Nf3 O-O O-O d5 exd5 Nxd5 Ne4 Be7"),
            ("Contra-ataque d5", "Se d5 tardio, Bc4 e Nf3 seguem o plano dos bispos.",
             "If d5 comes late, Bc4 and Nf3 follow the bishops plan.",
             "e4 e5 d4 exd4 c3 d5 exd5 Nf6 Bc4 Nxd5 Nf3 Be6 Qe2 Nc6 O-O Be7 Bxd5 Bxd5 Rd1 Qd7 c4 Nb4 a3 Nc6"),
            ("Aceito com Bb4", "Qb3 ataca f7 e b7 ao mesmo tempo.",
             "Qb3 attacks f7 and b7 at the same time.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 Bb4+ Nc3 Nf6 Qb3 d5 exd5 O-O O-O-O Bd6 Nf3 Re8"),
        ],
    },
    {
        "id": "scotch", "side": "white", "eco": "C44", "icon": "♞",
        "names": names("Gambito Escocês", "Scotch Gambit", "Gambito escocés", "Gambit écossais",
                       "Шотландский гамбит", "Schottisches Gambit", "स्कॉच गैम्बिट"),
        "idea": {"pt": "d4 abre o centro e Bc4 transforma o peão em ataque a f7.",
                 "en": "d4 opens the centre and Bc4 turns the pawn into an attack on f7."},
        "lesson": "e4 e5 Nf3 Nc6 d4 exd4 Bc4",
        "notes": {
            "pt": ["Centro e desenvolvimento.", "Ataque e5.", "Abra o centro com d4.",
                   "Bc4 mira f7 em vez de recuperar o peão."],
            "en": ["Centre and development.", "Attack e5.", "Open the centre with d4.",
                   "Bc4 aims at f7 instead of recapturing the pawn."],
        },
        "variants": [
            ("Principal", "c3 e e5: o peão avançado empurra as peças pretas.",
             "c3 and e5: the advanced pawn pushes Black's pieces back.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 c3 Nf6 e5 d5 Bb5 Ne4 cxd4 Bb6 Nc3 O-O Be3 Bg4"),
            ("Dubois-Réti", "cxd4 e roque: centro forte contra o bispo em b4.",
             "cxd4 and castling: a strong centre against the b4 bishop.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 c3 Nf6 cxd4 Bb4+ Nc3 Nxe4 O-O Bxc3 bxc3 d5 Bd3 O-O"),
            ("Anderssen", "Roque e c3: Qb3 ataca f7 e b7.",
             "Castling and c3: Qb3 hits f7 and b7.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 O-O d6 c3 Bg4 cxd4 Bxd4 Qb3 Bxf3 gxf3 Bb6 Nc3 Nf6"),
            ("Haxo", "Contra Nf6, e5 e Nxd4 ganham o centro.",
             "Against Nf6, e5 and Nxd4 win the centre.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Nf6 e5 d5 Bb5 Ne4 Nxd4 Bc5 Be3 Bd7 Bxc6 bxc6 O-O O-O"),
            ("Transposição Göring", "c3 e Nxc3: desenvolvimento rápido por um peão.",
             "c3 and Nxc3: fast development for one pawn.",
             "e4 e5 Nf3 Nc6 d4 exd4 c3 dxc3 Nxc3 Bb4 Bc4 Nf6 O-O d6 Qb3 Bxc3 bxc3 O-O Ba3 Re8"),
            ("Max Lange", "e5 e exf6: ataque direto ao rei preto.",
             "e5 and exf6: a direct attack on Black's king.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 O-O Nf6 e5 d5 exf6 dxc4 fxg7 Rg8 Bg5 Qe7 Qe2 Kd8 Re1 Be6"),
            ("Defesa d6", "Contra d6, cxd4 e d5 ganham espaço.",
             "Against d6, cxd4 and d5 gain space.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 d6 c3 Nf6 cxd4 Nxe4 d5 Ne7 Qd4 Nf6 Nc3 Ng6 O-O Be7"),
            ("Defesa Bb4+", "Contra o xeque, c3 e roque com Qb3 em seguida.",
             "Against the check, c3 and castling followed by Qb3.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bb4+ c3 dxc3 bxc3 Ba5 O-O d6 Qb3 Qe7 e5 dxe5 Ba3 Qf6"),
            ("Defesa Bc5 com d6", "cxd4 e Bg5: pressão no centro e em f6.",
             "cxd4 and Bg5: pressure in the centre and on f6.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 c3 d6 cxd4 Bb6 Nc3 Nf6 O-O O-O Bg5 h6 Bh4 g5"),
            ("Defesa Na5", "Contra Na5, Bd3 mantém o bispo e o centro.",
             "Against Na5, Bd3 keeps the bishop and the centre.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Na5 Bd3 d5 exd5 Qxd5 O-O Be6 Nc3 Qd7 Re1 Nf6 Bg5 h6 Bh4 g5 Bg3"),
        ],
    },
    {
        "id": "budapest", "side": "black", "eco": "A51–A52", "icon": "♞",
        "names": names("Gambito Budapeste", "Budapest Gambit", "Gambito Budapest", "Gambit de Budapest",
                       "Будапештский гамбит", "Budapester Gambit", "बुडापेस्ट गैम्बिट"),
        "idea": {"pt": "Contra 1.d4, e5 entrega um peão para o cavalo ir a g4 e recuperar com ataque.",
                 "en": "Against 1.d4, e5 gives a pawn so the knight jumps to g4 and wins it back with attack."},
        "lesson": "d4 Nf6 c4 e5 dxe5 Ng4 Nf3 Bc5",
        "notes": {
            "pt": ["Desenvolva e prepare e5.", "Ofereça o peão central.", "O cavalo vai a g4 atacando e5.",
                   "Bc5 mira f2 e prepara o roque."],
            "en": ["Develop and prepare e5.", "Offer the central pawn.", "The knight jumps to g4 hitting e5.",
                   "Bc5 aims at f2 and prepares castling."],
        },
        "variants": [
            ("Adler", "Bc5 e Nc6: recupere e5 com peças ativas.",
             "Bc5 and Nc6: win e5 back with active pieces.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Nf3 Bc5 e3 Nc6 Be2 O-O O-O Re8 Nc3 Ngxe5 Nxe5 Nxe5 b3 a5"),
            ("Fajarowicz", "Ne4 em vez de Ng4: pressão imediata no centro.",
             "Ne4 instead of Ng4: immediate central pressure.",
             "d4 Nf6 c4 e5 dxe5 Ne4 Nf3 Nc6 a3 d6 exd6 Bxd6 e3 Bg4 Be2 Qf6 Nbd2 O-O-O O-O Rhe8"),
            ("Rubinstein", "Contra Bf4, Nc6 e Bb4+ recuperam o peão.",
             "Against Bf4, Nc6 and Bb4+ win the pawn back.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Bf4 Nc6 Nf3 Bb4+ Nbd2 Qe7 e3 Ngxe5 Nxe5 Nxe5 Be2 d6 O-O O-O"),
            ("Alekhine", "Contra e4, d6 abre o bispo e ataca o centro branco.",
             "Against e4, d6 opens the bishop and hits White's centre.",
             "d4 Nf6 c4 e5 dxe5 Ng4 e4 d6 exd6 Bxd6 Be2 h5 h3 Nxf2 Kxf2 Bc5+ Ke1 Qh4+ g3 Qxe4"),
            ("Recusado", "Se d5, Bc5 e d6 lutam pelo centro sem entregar peão.",
             "If d5, Bc5 and d6 fight for the centre without giving a pawn.",
             "d4 Nf6 c4 e5 d5 Bc5 Nc3 d6 Nf3 O-O e3 a5 Be2 Na6 O-O Nb4 Qc2 a4 a3 Nc6 Bd2 Qe7"),
            ("Armadilha Kieninger", "O mate famoso: Nd3# se as brancas pegarem o bispo.",
             "The famous mate: Nd3# if White grabs the bishop.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Bf4 Nc6 Nf3 Bb4+ Nbd2 Qe7 a3 Ngxe5 axb4 Nd3#"),
            ("Contra e4 e f4", "Contra o centro grande, Bb4+ e Qh4+ punem o rei branco.",
             "Against the big centre, Bb4+ and Qh4+ punish White's king.",
             "d4 Nf6 c4 e5 dxe5 Ng4 e4 Nxe5 f4 Nec6 Be3 Bb4+ Nc3 Qh4+ g3 Qe7 Bg2 d6 Nf3 Bg4"),
            ("Contra Bf4 com g5", "g5 expulsa o bispo e Bg7 mira o centro.",
             "g5 chases the bishop and Bg7 aims at the centre.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Bf4 g5 Bg3 Bg7 Nc3 Nxe5 e3 d6 Be2 Be6 Nf3 Qe7 O-O O-O"),
            ("Com d6", "d6 devolve o peão abrindo o bispo de c8.",
             "d6 returns the pawn while opening the c8 bishop.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Nf3 d6 exd6 Bxd6 Nc3 Nc6 Bg5 f6 Bh4 O-O e3 Re8 Be2 Be6"),
            ("Contra Qd4", "Contra Qd4, d6 e Nc6 ganham tempo na dama.",
             "Against Qd4, d6 and Nc6 gain tempo on the queen.",
             "d4 Nf6 c4 e5 dxe5 Ng4 Qd4 d6 exd6 Bxd6 Nc3 Nc6 Qe4+ Be6 Nf3 Qd7 e3 O-O-O Bd2 Rhe8"),
        ],
    },
    {
        "id": "benko", "side": "black", "eco": "A57–A59", "icon": "♜",
        "names": names("Gambito Benko", "Benko Gambit", "Gambito Benko", "Gambit Benko",
                       "Гамбит Бенко", "Benko-Gambit", "बेंको गैम्बिट"),
        "idea": {"pt": "Entregue o peão b para abrir as colunas a e b contra o rei branco.",
                 "en": "Give up the b-pawn to open the a- and b-files against White's king."},
        "lesson": "d4 Nf6 c4 c5 d5 b5 cxb5 a6",
        "notes": {
            "pt": ["Desenvolva e prepare c5.", "Desafie o centro com c5.", "Ofereça b5: o gambito Benko.",
                   "a6 abre a coluna a se ele pegar."],
            "en": ["Develop and prepare c5.", "Challenge the centre with c5.", "Offer b5: the Benko Gambit.",
                   "a6 opens the a-file if White takes."],
        },
        "variants": [
            ("Principal", "Colunas a e b abertas e bispo em g7: pressão eterna.",
             "Open a- and b-files plus the g7 bishop: eternal pressure.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 bxa6 Bxa6 Nc3 d6 e4 Bxf1 Kxf1 g6 g3 Bg7 Kg2 O-O Nge2 Nbd7"),
            ("Recusado", "Se recusarem, pegue em b5 e fique com as colunas.",
             "If White declines, take on b5 and keep the files.",
             "d4 Nf6 c4 c5 d5 b5 Nf3 g6 cxb5 a6 bxa6 Bxa6 Nc3 d6 e4 Bxf1 Kxf1 Bg7 g3 O-O Kg2 Nbd7"),
            ("Aceito moderno", "Contra e3, axb5 e Bb7 pressionam o centro.",
             "Against e3, axb5 and Bb7 pressure the centre.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 e3 axb5 Bxb5 Bb7 Nc3 e6 Nf3 exd5 Nxd5 Nxd5 Qxd5 Nc6 O-O Be7"),
            ("Fianchetto branco", "Contra g3, d6 e Bg7 disputam a diagonal longa.",
             "Against g3, d6 and Bg7 contest the long diagonal.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 bxa6 Bxa6 Nf3 d6 g3 g6 Bg2 Bg7 O-O O-O Nc3 Nbd7 Re1 Qa5"),
            ("Dlugy (b6)", "Contra b6, Bxb6 e g6 mantêm a pressão nas colunas.",
             "Against b6, Bxb6 and g6 keep the file pressure.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 b6 d6 e4 g6 Nc3 Bg7 Nf3 O-O Be2 Nbd7 O-O Rb8 Bg5 h6"),
            ("Zaitsev", "e6 em vez de Bxa6: abra o centro contra o peão d5.",
             "e6 instead of Bxa6: open the centre against the d5 pawn.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 bxa6 e6 Nc3 exd5 Nxd5 Nxd5 Qxd5 Nc6 Nf3 Rb8 e4 Be7 Bc4 O-O"),
            ("Nescafe Frappe", "Contra e4, Bb7 e e6 atacam o centro branco.",
             "Against e4, Bb7 and e6 attack White's centre.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 e4 axb5 Bxb5 Bb7 Nc3 e6 Nf3 exd5 exd5 Bd6 O-O O-O Bg5 h6"),
            ("Recusado com e3", "Contra e3, g6 e Bxa6 trocam o bispo bom branco.",
             "Against e3, g6 and Bxa6 trade White's good bishop.",
             "d4 Nf6 c4 c5 d5 b5 e3 g6 cxb5 a6 bxa6 Bxa6 Bxa6 Nxa6 Nc3 d6 Nf3 Bg7 e4 O-O g3 Nb4 a3 Nc6 Kf1 Rb8 Kg2"),
            ("Semi-Benko", "e6 e d6: estrutura Benoni com pressão em e4.",
             "e6 and d6: a Benoni structure with pressure on e4.",
             "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6 Nf3 g6 e4 Bg7 Be2 O-O O-O Re8 Nd2 Na6 f3 Nc7"),
            ("Contra Qa4+", "Contra Qa4+, Bd7 e Rb8 ganham tempo e a coluna b.",
             "Against Qa4+, Bd7 and Rb8 gain tempo and the b-file.",
             "d4 Nf6 c4 c5 d5 b5 cxb5 a6 Qa4+ Nc6 Qxa6 Rb8 Nc3 g6 Nf3 Bg7 e4 O-O Be2 Qc7 O-O"),
        ],
    },
    {
        "id": "latvian", "side": "black", "eco": "C40", "icon": "♟",
        "names": names("Gambito Letão", "Latvian Gambit", "Gambito letón", "Gambit letton",
                       "Латышский гамбит", "Lettisches Gambit", "लातवियाई गैम्बिट"),
        "idea": {"pt": "Contra Nf3, f5 entrega um peão para abrir a coluna f e atacar e4.",
                 "en": "Against Nf3, f5 gives a pawn to open the f-file and attack e4."},
        "lesson": "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6",
        "notes": {
            "pt": ["Centro primeiro.", "Ofereça f5: o Gambito Letão.", "e4 expulsa o cavalo e ganha espaço.",
                   "Nf6 ataca e4 e prepara d6 para recuperar f5."],
            "en": ["Centre first.", "Offer f5: the Latvian Gambit.", "e4 kicks the knight and gains space.",
                   "Nf6 hits e4 and prepares d6 to recover f5."],
        },
        "variants": [
            ("Principal", "d6 e Bxf5: recupere o peão com peças ativas.",
             "d6 and Bxf5: win the pawn back with active pieces.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6 d4 d6 Nc4 Bxf5 Nc3 d5 Ne3 Bd6 Bd3 O-O O-O c6"),
            ("Leonhardt", "Qf6 ataca f5 e e5 ao mesmo tempo.",
             "Qf6 attacks f5 and e5 at the same time.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Qf6 Nc4 Qxf5 Nc3 Qe6 Ne3 c6 d4 d5 Bd3 Bd6 O-O Nf6"),
            ("Mlotkowski", "Contra Be2, d6 e Ke7 seguram o ataque a f7.",
             "Against Be2, d6 and Ke7 hold the attack on f7.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6 Be2 d6 Bh5+ Ke7 Nc4 Bxf5 d4 Nc6 c3 Qd7 O-O g6"),
            ("Recusado", "Se Nc3, fxe4 e d5 ganham o centro.",
             "If Nc3, fxe4 and d5 win the centre.",
             "e4 e5 Nf3 f5 Nc3 fxe4 Nxe4 d5 Ng3 e4 Nd4 Nf6 d3 Bb4 Bd2 Bxc3 Bxc3 O-O Be2 Nc6"),
            ("Fraser", "Qf6 e Qg6: a dama entra no ataque ao rei.",
             "Qf6 and Qg6: the queen joins the king attack.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Qf6 d4 d6 Nc4 Qxf5 Be2 Qg6 O-O Nf6 f3 exf3 Bxf3 Be7"),
            ("Behting", "Qe7 e Qxe5: troque damas e fique com o centro.",
             "Qe7 and Qxe5: trade queens and keep the centre.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6 d3 Qe7 dxe4 Qxe5 Nc3 Bb4 Bd2 Nc6 f3 Qxf5 Bd3 Qe6"),
            ("Svedenborg", "d5 e Bd6: centro forte e bispo mirando h2.",
             "d5 and Bd6: a strong centre and a bishop aiming at h2.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6 Nc4 d5 Ne3 Bxf5 d4 Bd6 c4 c6 Nc3 O-O Be2 Qc7"),
            ("Mayet", "Nc6 e d5 completam o desenvolvimento com centro.",
             "Nc6 and d5 complete development with a centre.",
             "e4 e5 Nf3 f5 exf5 e4 Ne5 Nf6 d4 d6 Nc4 Bxf5 Be2 Nc6 O-O d5 Ne3 Bd6 c4 dxc4"),
            ("Corkscrew (Nxe5)", "Contra Nxe5, Qf6 e Qg6 atacam g2.",
             "Against Nxe5, Qf6 and Qg6 attack g2.",
             "e4 e5 Nf3 f5 Nxe5 Qf6 Nc4 fxe4 Nc3 Qg6 d3 exd3 Bxd3 Qxg2 Qh5+ g6 Qe5+ Be7 Qxh8 Bf6 Qxh7"),
            ("Greco", "Bc5 e Bxf2+: sacrifício clássico contra o rei branco.",
             "Bc5 and Bxf2+: the classic sacrifice against White's king.",
             "e4 e5 Nf3 f5 exf5 Bc5 Nxe5 Bxf2+ Kxf2 Qh4+ g3 Qd4+ Kg2 Qxe5 Qe2 d6 Qh5+ g6 g4 Qd4+ Kh3 Nf6"),
        ],
    },
    {
        "id": "englund", "side": "black", "eco": "A40", "icon": "♛",
        "names": names("Gambito Englund", "Englund Gambit", "Gambito Englund", "Gambit Englund",
                       "Гамбит Энглунда", "Englund-Gambit", "इंग्लुंड गैम्बिट"),
        "idea": {"pt": "Contra 1.d4, e5 entrega um peão para Qe7 e Qb4+ armarem a armadilha.",
                 "en": "Against 1.d4, e5 gives a pawn so Qe7 and Qb4+ set the trap."},
        "lesson": "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+",
        "notes": {
            "pt": ["Ofereça e5 logo no primeiro lance.", "Nc6 ataca o peão e5.",
                   "Qe7 prepara Qb4+ e a armadilha em b2.", "Qb4+ força Bd2 e a dama pega b2."],
            "en": ["Offer e5 on move one.", "Nc6 attacks the e5 pawn.",
                   "Qe7 prepares Qb4+ and the b2 trap.", "Qb4+ forces Bd2 and the queen takes b2."],
        },
        "variants": [
            ("Armadilha principal", "Qxb2 e Qc1#: a armadilha clássica do Englund.",
             "Qxb2 and Qc1#: the classic Englund trap.",
             "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+ Bd2 Qxb2 Bc3 Bb4 Qd2 Bxc3 Qxc3 Qc1#"),
            ("Hartlaub-Charlick", "d6 em vez de Nc6: bispo em d6 e ataque rápido.",
             "d6 instead of Nc6: bishop on d6 and a fast attack.",
             "d4 e5 dxe5 d6 exd6 Bxd6 Nf3 Nf6 Bg5 h6 Bxf6 Qxf6 Nc3 c6 e3 O-O Be2 Qg6 g3 Bh3"),
            ("Felbecker", "f6 abre a coluna f e o bispo vai a c5.",
             "f6 opens the f-file and the bishop goes to c5.",
             "d4 e5 dxe5 Nc6 Nf3 f6 exf6 Nxf6 Bg5 h6 Bxf6 Qxf6 e3 Bc5 Be2 d6 O-O O-O Nc3 Be6"),
            ("Soller", "f6 imediato: desenvolvimento rápido por um peão.",
             "Immediate f6: fast development for one pawn.",
             "d4 e5 dxe5 f6 exf6 Nxf6 Nf3 Bc5 Bf4 O-O e3 d6 Be2 Nc6 O-O Bg4 Nc3 Qe7"),
            ("Mosquito", "Qh4 e Qe4+: a dama incomoda o rei branco.",
             "Qh4 and Qe4+: the queen harasses White's king.",
             "d4 e5 dxe5 Qh4 Nf3 Qe4+ Be3 Qxc2 Nc3 Bb4 Rc1 Qa4 a3 Bxc3+ Rxc3 Ne7 Qd4 Nbc6"),
            ("Recusado", "Se d5, Bc5 e f5 lutam pelo centro.",
             "If d5, Bc5 and f5 fight for the centre.",
             "d4 e5 d5 Bc5 Nc3 d6 Nf3 f5 e4 fxe4 Nxe4 Nf6 Nxc5 dxc5 Bd3 O-O O-O Qe7 c4 Bg4"),
            ("Zilbermints", "Nge7 e g5: expulse o bispo e ganhe espaço.",
             "Nge7 and g5: chase the bishop and gain space.",
             "d4 e5 dxe5 Nc6 Nf3 Nge7 Bg5 h6 Bh4 g5 Bg3 Nf5 e3 d6 exd6 Bxd6 Bd3 Qf6 Nc3 Be6"),
            ("Blackburne-Hartlaub", "d6 e Nf6: recupere com Qxf6 ativa.",
             "d6 and Nf6: recapture with an active Qxf6.",
             "d4 e5 dxe5 d6 exd6 Nf6 Nf3 Bxd6 Bg5 h6 Bxf6 Qxf6 Nc3 c6 e3 O-O Be2 Qg6 g3 Re8"),
            ("Contra Bf4 cedo", "Qb4+ e Qxb2 mesmo sem Nf3 branco.",
             "Qb4+ and Qxb2 even without White's Nf3.",
             "d4 e5 dxe5 Nc6 Bf4 Qe7 Nf3 Qb4+ Bd2 Qxb2 Nc3 Bb4 Rb1 Qa3 Rb3 Qa5 e3 Nf6"),
            ("Contra Nc3", "Nxe5 e Ng6 atacam o bispo de f4.",
             "Nxe5 and Ng6 attack the f4 bishop.",
             "d4 e5 dxe5 Nc6 Nc3 Nxe5 Bf4 Ng6 Bg3 Nf6 Nf3 Bb4 Qd3 O-O e3 d6 Be2 Re8 O-O Bxc3"),
        ],
    },
    {
        "id": "smith-morra", "side": "white", "eco": "B21", "icon": "♟",
        "names": names("Gambito Smith-Morra", "Smith-Morra Gambit", "Gambito Smith-Morra", "Gambit Smith-Morra",
                       "Гамбит Смита-Морра", "Smith-Morra-Gambit", "स्मिथ-मोर्रा गैम्बिट"),
        "idea": {"pt": "Contra a Siciliana, entregue um peão para desenvolver tudo e atacar a coluna c.",
                 "en": "Against the Sicilian, give a pawn to develop everything and attack down the c-file."},
        "lesson": "e4 c5 d4 cxd4 c3 dxc3 Nxc3",
        "notes": {
            "pt": ["Centro primeiro.", "d4 abre a Siciliana.", "Ofereça c3 para abrir a coluna c.",
                   "Nxc3 desenvolve e a torre vem para c1."],
            "en": ["Centre first.", "d4 opens the Sicilian.", "Offer c3 to open the c-file.",
                   "Nxc3 develops and the rook comes to c1."],
        },
        "variants": [
            ("Principal", "Bc4, roque e Qe2: pressão na coluna c e em f7.",
             "Bc4, castling and Qe2: pressure on the c-file and f7.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 e6 O-O Nf6 Qe2 Be7 Rd1 e5 Bg5 O-O Qd2 a6 Rac1 Qc7"),
            ("Armadilha Siberiana", "Cuidado: Qc7 e Ng4 armam mate em h2 se errar.",
             "Careful: Qc7 and Ng4 set a mate on h2 if you slip.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 e6 Bc4 Qc7 O-O Nf6 Qe2 Ng4 h3 Nd4 Nxd4 Qh2#"),
            ("Recusado (d3)", "Contra d3, Bxd3 e c4 ganham o centro.",
             "Against d3, Bxd3 and c4 win the centre.",
             "e4 c5 d4 cxd4 c3 d3 Bxd3 Nc6 Nf3 d6 O-O Nf6 c4 g6 Nc3 Bg7 h3 O-O Be3 Bd7 Qd2 Qc7 Rad1 Rfd8"),
            ("Recusado (Nf6)", "Contra Nf6, e5 expulsa o cavalo e cxd4 abre o centro.",
             "Against Nf6, e5 kicks the knight and cxd4 opens the centre.",
             "e4 c5 d4 cxd4 c3 Nf6 e5 Nd5 Nf3 Nc6 cxd4 d6 Bc4 Nb6 Bb3 dxe5 dxe5 Qxd1+ Bxd1 Bf5 Nc3 e6 Be2 Be7 O-O O-O"),
            ("Defesa Chicago", "Rd1 e Bg5: ataque o peão d6 e o rei preto.",
             "Rd1 and Bg5: attack the d6 pawn and Black's king.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 Nf6 O-O e6 Qe2 Be7 Rd1 e5 Bg5 h6 Bh4 g5 Bg3 Nh5"),
            ("Defesa Taylor", "Contra Bg4, h3 e Qxf3 mantêm a iniciativa.",
             "Against Bg4, h3 and Qxf3 keep the initiative.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 Nf6 O-O Bg4 h3 Bxf3 Qxf3 e6 Be3 Be7 Qe2 O-O Rad1 Qc7"),
            ("Finegold", "Contra e6 cedo, Rd1 pressiona d6.",
             "Against early e6, Rd1 pressures d6.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 e6 Nf3 Nc6 Bc4 d6 O-O Nf6 Qe2 Be7 Rd1 e5 Bg5 h6 Bh4 Be6 Qd2 Rc8"),
            ("Formação Escandinava", "Contra a6, Rd1 e Bg5 seguem o plano.",
             "Against a6, Rd1 and Bg5 follow the plan.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 e6 O-O Nf6 Qe2 a6 Rd1 Qc7 Bg5 Be7 Qd2 O-O Rac1 b5"),
            ("Paulsen", "Contra b5, Bb3 mantém o bispo na diagonal de f7.",
             "Against b5, Bb3 keeps the bishop on the f7 diagonal.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 a6 Nf3 e6 Bc4 b5 Bb3 Bb7 O-O d6 Qe2 Nf6 Rd1 Be7 Bg5 O-O Qd2 a5"),
            ("Fianchetto preto", "Contra g6, Qe2 e Rd1 preparam e5.",
             "Against g6, Qe2 and Rd1 prepare e5.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 g6 Bc4 Bg7 Nf3 d6 O-O Nf6 Qe2 O-O Rd1 Nc6 h3 Bd7 Be3 Rc8 Qd2 Ne5"),
        ],
    },
]


def parse_line(san_line):
    board = chess.Board()
    ucis = []
    for san in san_line.split():
        move = board.parse_san(san)
        ucis.append(move.uci())
        board.push(move)
    return ucis


def player_plies(ucis, side):
    """Índices (plies) dos lances do lado que joga o gambito."""
    first = 0 if side == "white" else 1
    return list(range(first, len(ucis), 2))


def load_published():
    """Dados já publicados (para fundir o i18n), ou {} se não houver arquivo."""
    path = os.path.join(BASE_DIR, "static", "capybara-gambits.js")
    try:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read().strip()
        data = json.loads(raw.removeprefix("window.CAPYBARA_GAMBITS = ").removesuffix(";"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, list):
        return {}
    return {g["id"]: g for g in data if isinstance(g, dict) and g.get("id")}


def merge_text(generated, published):
    """Traduções publicadas sobrevivem; o gerador manda nos idiomas que tem."""
    merged = dict(published or {})
    merged.update(generated or {})
    return merged


def build():
    published = load_published()
    result = []
    for gambit in GAMBITS:
        old = published.get(gambit["id"], {})
        side = gambit["side"]
        lesson_ucis = parse_line(gambit["lesson"])
        lesson_player = player_plies(lesson_ucis, side)
        if len(lesson_player) not in (4, 5): raise RuntimeError((gambit["id"], "lição precisa de 4 ou 5 lances"))  # Beta 129 (500#410)
        if len(gambit["variants"]) != 10: raise RuntimeError(gambit["id"])

        exercises = []
        used_fens = set()
        variants_out = []
        for variant_index, (name, idea_pt, idea_en, san_line) in enumerate(gambit["variants"]):
            ucis = parse_line(san_line)
            plies = player_plies(ucis, side)
            # 5 exercícios por variante: posições espalhadas pela linha,
            # sem repetir a mesma posição dentro do gambito.
            preferred = [4, 5, 6, 7, 8, 9, 10, 11, 3, 2, 1, 0]
            chosen = []
            board = chess.Board()
            fens = {}
            for ply, uci in enumerate(ucis):
                fens[ply] = board.fen()
                board.push_uci(uci)
            for order in preferred:
                if order >= len(plies) or len(chosen) == 5:
                    continue
                ply = plies[order]
                if fens[ply] in used_fens:
                    continue
                chosen.append(ply)
                used_fens.add(fens[ply])
            if len(chosen) != 5: raise RuntimeError((gambit["id"], name, len(chosen)))
            chosen.sort()
            old_variants = old.get("variants") or []
            old_variant = old_variants[variant_index] if variant_index < len(old_variants) else {}
            old_exercises = old.get("exercises") or []
            for ply in chosen:
                moves = ucis[ply:ply + 3]
                exercise = {
                    "id": f"gambit:{gambit['id']}:{len(exercises) + 1:02d}",
                    "variant": name,
                    "idea": {"pt": idea_pt, "en": idea_en},
                    "fen": fens[ply],
                    "moves": moves,
                }
                # Beta 348: exercício publicado é contrato (sync/missões).
                # Se a linha mudou a ponto de trocar id/FEN/moves/variante,
                # parar em vez de publicar por cima do progresso de ninguém.
                index = len(exercises)
                if index < len(old_exercises):
                    old_exercise = old_exercises[index]
                    for field in ("id", "variant", "fen", "moves"):
                        if exercise[field] != old_exercise.get(field):
                            raise RuntimeError((
                                gambit["id"], name, exercise["id"],
                                f"exercício publicado mudaria ({field}); "
                                "não regenerar por cima do progresso"))
                    exercise["idea"] = merge_text(exercise["idea"], old_exercise.get("idea"))
                exercises.append(exercise)
            # Beta 348: publicar a linha de ensino da variante. Ensina até
            # a posição do 1º exercício (teach_until = ply dele, exclusivo:
            # o tabuleiro da lição termina onde o exercício começa).
            # Armadilha / linha que termina em mate ensina até o fim —
            # o mate é o prêmio (inclusive o Siberiano, mate CONTRA o
            # aluno: é o aviso que a lição existe para dar).
            trap = board.is_checkmate() or "armadilha" in name.lower()
            variant_out = {
                "name": name,
                "idea": merge_text({"pt": idea_pt, "en": idea_en}, old_variant.get("idea")),
                "first_exercise": variant_index * 5,
                "lesson": ucis,
                "teach_until": len(ucis) if trap else chosen[0],
            }
            if trap:
                variant_out["trap"] = True
            if old_variant.get("names"):
                # Nome traduzido da variante só existe no publicado.
                variant_out["names"] = merge_text({"pt": name}, old_variant["names"])
                variant_out["names"]["pt"] = name
            if old_variant.get("notes"):
                variant_out["notes"] = old_variant["notes"]
            variants_out.append(variant_out)

        if len(exercises) != 50: raise RuntimeError((gambit["id"], len(exercises)))
        if len({e["fen"] for e in exercises}) != 50: raise RuntimeError(gambit["id"])
        result.append({
            "id": gambit["id"],
            "side": side,
            "eco": gambit["eco"],
            "icon": gambit["icon"],
            "names": merge_text(gambit["names"], old.get("names")),
            "idea": merge_text({**gambit["idea"], **IDEA_I18N.get(gambit["id"], {})},
                               old.get("idea")),
            "lesson": lesson_ucis,
            "notes": merge_text(gambit["notes"], old.get("notes")),
            "variants": variants_out,
            "exercises": exercises,
        })
    return result


def main():
    gambits = build()
    output = os.path.join(BASE_DIR, "static", "capybara-gambits.js")
    tmp = output + ".tmp"  # Beta 129 (500#409): atomico
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write("window.CAPYBARA_GAMBITS = ")
        json.dump(gambits, handle, ensure_ascii=False, separators=(",", ":"))
        handle.write(";\n")
    os.replace(tmp, output)
    total = sum(len(g["exercises"]) for g in gambits)
    variants = sum(len(g["variants"]) for g in gambits)
    print(f"{len(gambits)} gambitos, {variants} variantes com lição, "
          f"{total} exercícios -> {output}")


if __name__ == "__main__":
    main()
