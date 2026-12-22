#!/usr/bin/env python3
"""Gera static/capybara-gambits.js: 10 gambitos, lição guiada e 50 exercícios cada.

Cada gambito tem 10 variantes/subvariantes curadas. De cada variante saem
5 exercícios (posições reais da linha, com o lance certo e a continuação),
totalizando 50 exercícios por gambito e 500 no total.

Beta 349: ensino cobre o lance do 1º exercício (teach_until), janelas com salto 2, Siberiana como armadilha a evitar, notas/dicas/plano por variante nos 7 idiomas. Beta 348: cada variante também publica a linha completa (``lesson``, UCIs)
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
import re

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
            "pt": ["Ocupe o centro e prepare f4.", "Ofereça o peão: se ele pegar, a coluna f fica semiaberta contra o peão dele.",
                   "Desenvolva atacando e5 e impedindo Qh4+.", "Mire em f7, o ponto mais fraco do rei preto."],
            "en": ["Take the centre and prepare f4.", "Offer the pawn: if it is taken, the f-file is semi-open against his pawn.",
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
             "e4 e5 f4 exf4 Bc4 Nf6 d3 d5 exd5 Bd6 Nc3 O-O Nge2 c6 dxc6 Nxc6 O-O Bg4 Bxf4 Qb6+"),
            ("Contragambito Falkbeer", "Se as pretas jogam d5, devolva e ataque o peão avançado e4.",
             "If Black plays d5, give it back and attack the advanced e4 pawn.",
             "e4 e5 f4 d5 exd5 e4 d3 Nf6 dxe4 Nxe4 Nf3 Bc5 Qe2 Bf5 Nc3 Qe7 Be3 Bxe3 Qxe3 O-O"),
            ("Recusado clássico", "Contra Bc5, c3 e d4 ganham o centro com tempo (atacar uma peça dele e ele gastar um lance fugindo).",
             "Against Bc5, c3 and d4 seize the centre with tempo.",
             "e4 e5 f4 Bc5 Nf3 d6 c3 Nf6 d4 exd4 cxd4 Bb6 Nc3 O-O Bd3 Nc6 Be3 Bg4 Qb3 Na5"),
            ("Cunningham", "Contra Be7 e Bh4+, g3 e roque transformam o xeque em ataque.",
             "Against Be7 and Bh4+, g3 and castling turn the check into an attack.",
             "e4 e5 f4 exf4 Nf3 Be7 Bc4 Bh4+ g3 fxg3 O-O gxh2+ Kh1 d5 exd5 Nf6 Nc3 O-O d4 Bg4"),
            ("Allgaier", "Ng5 e Nxf7: sacrifício para expor o rei no centro.",
             "Ng5 and Nxf7: a sacrifice to expose the king in the centre.",
             "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ng5 h6 Nxf7 Kxf7 d4 d5 Bxf4 dxe4 Nc3 Nf6 Bc4+ Kg7 Be5 Bb4"),
            ("Salvio", "Ne5 e d4: o centro abre enquanto a dama preta passeia.",
             "Ne5 and d4: the centre opens while Black's queen wanders.",
             "e4 e5 f4 exf4 Nf3 g5 Bc4 g4 Ne5 Qh4+ Kf1 Nh6 d4 d6 Nd3 f3 g3 Qh3+ Kf2 Qh5 h4 Ng8"),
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
            ("Eslava", "a4 impede b5 e o bispo recupera c4 sem perder tempo (sem gastar um lance à toa).",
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
             "d4 d5 c4 Nc6 Nf3 Bg4 cxd5 Bxf3 gxf3 Qxd5 e3 e5 Nc3 Bb4 Bd2 Bxc3 Bxc3 exd4 h4 Qc5"),
            ("Contragambito Albin", "Contra e5, g3 e Bg2 cercam o peão avançado d4.",
             "Against e5, g3 and Bg2 surround the advanced d4 pawn.",
             "d4 d5 c4 e5 dxe5 d4 Nf3 Nc6 g3 Bg4 Bg2 Qd7 O-O O-O-O Qa4 Kb8 Rd1 Nge7 Rxd4 Nxd4"),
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
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O Nge7 cxd4 d5 exd5 Nxd5 Nc3 Be6 Qb3 Qd7 a4 Bb6 Nxd5 Bxd5"),
            ("Mayet", "Qb3 cedo: pressão em f7 antes do roque preto.",
             "Early Qb3: pressure on f7 before Black castles.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 Qb3 Qe7 e5 Bb6 O-O Nh6 Ba3 d6 Nbd2 Qd8 exd6 cxd6 Rfe1+ Be6"),
            ("Pierce", "Se pegarem c3, Nxc3 e Qb3 criam ameaças imediatas.",
             "If Black takes on c3, Nxc3 and Qb3 create immediate threats.",
             "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O dxc3 Nxc3 Nge7 Qb3 d6 Bxf7+ Kf8 Bg5 d5 exd5 Bxc3 Qxc3 Kxf7 dxc6 bxc6"),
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
             "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 d5 Bxd5 Nf6 Bxf7+ Kxf7 Qxd8 Bb4+ Qd2 Bxd2+ Nxd2 c5 Be5 Bd7"),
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
            ("Defesa Bb4+", "Contra o xeque, Nc3 e e5 ganham tempo atacando (ele gasta um lance fugindo da peça atacada).",
             "Against the check, Nc3 and e5 gain time by attacking.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 Bb4+ Nc3 Nf6 Nf3 O-O O-O d5 exd5 Nxd5 Ne4 Be7 Bxd5 Be6"),
            ("Contra-ataque d5", "Se d5 tardio, Bc4 e Nf3 seguem o plano dos bispos.",
             "If d5 comes late, Bc4 and Nf3 follow the bishops plan.",
             "e4 e5 d4 exd4 c3 d5 exd5 Nf6 Bc4 Nxd5 Nf3 Be6 Qe2 Nc6 O-O Be7 Bxd5 Bxd5 Rd1 Qd7 c4 Nb4 a3 Nc6"),
            ("Aceito com Bb4", "Qb3 ataca f7 e b7 ao mesmo tempo.",
             "Qb3 attacks f7 and b7 at the same time.",
             "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 Bb4+ Nc3 Nf6 Qb3 d5 exd5 O-O O-O-O Bd6 Nf3 Re8 g3 Bg4"),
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
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 c3 Nf6 cxd4 Bb4+ Nc3 Nxe4 O-O Bxc3 bxc3 d5 Bd3 O-O Qc2 g6 Rfe1"),
            ("Anderssen", "Roque e c3: Qb3 ataca f7 e b7.",
             "Castling and c3: Qb3 hits f7 and b7.",
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 O-O d6 c3 Bg4 cxd4 Bxd4 Qb3 Bxf3 gxf3 Bb6 Nc3 Nf6 Bxf7+ Kf8"),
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
             "e4 e5 Nf3 Nc6 d4 exd4 Bc4 Bc5 c3 d6 cxd4 Bb6 Nc3 Nf6 O-O O-O Bg5 h6 Bh4 g5 Bg3 Bg4"),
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
            ("Contra Qd4", "Contra Qd4, d6 e Nc6 ganham tempo na dama (atacam a dama e ele gasta um lance fugindo com ela).",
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
                   "a6 deixa a coluna a semiaberta se ele pegar."],
            "en": ["Develop and prepare c5.", "Challenge the centre with c5.", "Offer b5: the Benko Gambit.",
                   "a6 leaves the a-file semi-open if White takes."],
        },
        "variants": [
            ("Principal", "Colunas a e b semiabertas e bispo em g7: pressão eterna.",
             "Semi-open a- and b-files plus the g7 bishop: eternal pressure.",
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
            ("Contra Qa4+", "Contra Qa4+, Bd7 e Rb8 ganham tempo (atacam a dama e ele gasta um lance fugindo) e a coluna b.",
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
            ("Felbecker", "f6 desafia o peão de e5 e o bispo vai a c5.",
             "f6 challenges the e5 pawn and the bishop goes to c5.",
             "d4 e5 dxe5 Nc6 Nf3 f6 exf6 Nxf6 Bg5 h6 Bxf6 Qxf6 e3 Bc5 Be2 d6 O-O O-O Nc3 Be6"),
            ("Soller", "f6 imediato: desenvolvimento rápido por um peão.",
             "Immediate f6: fast development for one pawn.",
             "d4 e5 dxe5 f6 exf6 Nxf6 Nf3 Bc5 Bf4 O-O e3 d6 Be2 Nc6 O-O Bg4 Nc3 Qe7 Bc4+ Kh8"),
            ("Mosquito", "Qh4 e Qe4+: a dama incomoda o rei branco.",
             "Qh4 and Qe4+: the queen harasses White's king.",
             "d4 e5 dxe5 Qh4 Nf3 Qe4+ Be3 Qxc2 Nc3 Bb4 Rc1 Qa4 a3 Bxc3+ Rxc3 Ne7 Qd4 Qa5 Qb6 Nbc6"),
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
            "pt": ["Centro primeiro.", "d4 abre a Siciliana.", "Ofereça c3 para deixar a coluna c semiaberta.",
                   "Nxc3 desenvolve e a torre vem para c1."],
            "en": ["Centre first.", "d4 opens the Sicilian.", "Offer c3 to leave the c-file semi-open.",
                   "Nxc3 develops and the rook comes to c1."],
        },
        "variants": [
            ("Principal", "Bc4, roque e Qe2: pressão na coluna c e em f7.",
             "Bc4, castling and Qe2: pressure on the c-file and f7.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 e6 O-O Nf6 Qe2 Be7 Rd1 e5 Bg5 O-O Qd2 a6 Rac1 Qc7"),
            ("Armadilha Siberiana (evite o mate)", "Armadilha a evitar: contra Qc7, h3 impede Ng4 e o mate em h2; nunca capture em d4 com o cavalo de f3, que defende h2.",
             "Trap to avoid: against Qc7, h3 stops Ng4 and the mate on h2; never take on d4 with the f3 knight, which guards h2.",
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 e6 Bc4 Qc7 h3 Nf6 O-O d6 Qe2 Be7 Rd1 O-O Bg5 a6 Rac1 Qb8"),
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
             "e4 c5 d4 cxd4 c3 dxc3 Nxc3 Nc6 Nf3 d6 Bc4 Nf6 O-O Bg4 h3 Bxf3 Qxf3 e6 Be3 Be7 Qe2 O-O Rad1 Qc7 Bg5 Nxe4"),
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


# ---------- Beta 349: conteúdo de ensino por lance (S11/S12/S13) ----------
# Notas autorais geradas dos fatos reais de cada lance (peça, captura,
# xeque, casas atacadas, centro, roque) nos 7 idiomas publicados, com
# plano sem notação e sinal de reconhecimento por variante. Nada de
# narração de casa: cada nota diz o porquê e o que muda na posição.
PIECE_NAMES = {
    "pt": {"p": "peão", "n": "cavalo", "b": "bispo", "r": "torre", "q": "dama", "k": "rei"},
    "en": {"p": "pawn", "n": "knight", "b": "bishop", "r": "rook", "q": "queen", "k": "king"},
    "es": {"p": "peón", "n": "caballo", "b": "alfil", "r": "torre", "q": "dama", "k": "rey"},
    "fr": {"p": "pion", "n": "cavalier", "b": "fou", "r": "tour", "q": "dame", "k": "roi"},
    "ru": {"p": "пешка", "n": "конь", "b": "слон", "r": "ладья", "q": "ферзь", "k": "король"},
    "de": {"p": "Bauer", "n": "Springer", "b": "Läufer", "r": "Turm", "q": "Dame", "k": "König"},
    "hi": {"p": "प्यादा", "n": "घोड़ा", "b": "ऊँट", "r": "रूख", "q": "रानी", "k": "राजा"},
}
# Plano do gambito em palavras, sem notação (S13 camada 1).
GAMBIT_PLAN = {
    "kings": {
        "pt": "Entregue um peão da ala do rei para abrir a coluna da torre, tirar o defensor do centro e mirar o ponto fraco ao lado do rei adversário.",
        "en": "Give up a kingside pawn to open the rook file, deflect the centre defender and aim at the weak point beside the enemy king.",
        "es": "Entrega un peón del flanco de rey para abrir la columna de la torre, desviar al defensor del centro y apuntar al punto débil junto al rey rival.",
        "fr": "Sacrifie un pion de l'aile roi pour ouvrir la colonne de la tour, dévier le défenseur du centre et viser le point faible près du roi adverse.",
        "ru": "Отдайте пешку королевского фланга, чтобы открыть ладейную линию, отвлечь защитника центра и бить по слабому пункту рядом с королём соперника.",
        "de": "Opfere einen Königsflügelbauern, um die Turmlinie zu öffnen, den Zentrumsverteidiger abzulenken und den Schwachpunkt neben dem gegnerischen König anzugreifen.",
        "hi": "राजा पक्ष का प्यादा देकर रूख की फ़ाइल खोलें, केंद्र के रक्षक को हटाएँ और विरोधी राजा के पास के कमज़ोर बिंदु पर निशाना साधें।"},
    "queens": {
        "pt": "Ofereça o peão lateral para desviar o peão central adversário e depois dominar o centro com suas peças desenvolvidas.",
        "en": "Offer the side pawn to deflect the enemy centre pawn, then dominate the centre with your developed pieces.",
        "es": "Ofrece el peón lateral para desviar el peón central rival y dominar después el centro con tus piezas desarrolladas.",
        "fr": "Propose le pion latéral pour dévier le pion central adverse, puis domine le centre avec tes pièces développées.",
        "ru": "Предложите боковую пешку, чтобы отвлечь центральную пешку соперника, а затем захватите центр развитыми фигурами.",
        "de": "Biete den Seitenbauern an, um den gegnerischen Zentrumsbauern abzulenken, und beherrsche dann mit entwickelten Figuren das Zentrum.",
        "hi": "किनारे का प्यादा देकर विरोधी के केंद्रीय प्यादे को हटाएँ और फिर विकसित मोहरों से केंद्र पर कब्ज़ा करें।"},
    "evans": {
        "pt": "Ofereça o peão da ala da dama para desviar o bispo, ganhar tempo com o peão central e abrir o jogo contra o rei ainda no meio.",
        "en": "Offer the queenside pawn to deflect the bishop, gain tempo with the centre pawn and open the game against the king still in the middle.",
        "es": "Ofrece el peón del flanco de dama para desviar el alfil, ganar tiempo con el peón central y abrir el juego contra el rey aún en el centro.",
        "fr": "Propose le pion de l'aile dame pour dévier le fou, gagner un temps avec le pion central et ouvrir le jeu contre le roi encore au centre.",
        "ru": "Предложите пешку ферзевого фланга, чтобы отвлечь слона, выиграть темп центральной пешкой и вскрыть игру против короля в центре.",
        "de": "Biete den Damenflügelbauern an, um den Läufer abzulenken, mit dem Zentrumsbauern Tempo zu gewinnen und gegen den König in der Mitte zu öffnen.",
        "hi": "रानी पक्ष का प्यादा देकर ऊँट को हटाएँ, केंद्रीय प्यादे से समय पाएँ और बीच में फँसे राजा के विरुद्ध खेल खोलें।"},
    "danish": {
        "pt": "Entregue dois peões para que seus dois bispos apontem para as casas fracas ao lado do rei adversário, com desenvolvimento rápido.",
        "en": "Give up two pawns so both your bishops point at the weak squares beside the enemy king, with fast development.",
        "es": "Entrega dos peones para que tus dos alfiles apunten a las casillas débiles junto al rey rival, con desarrollo rápido.",
        "fr": "Sacrifie deux pions pour que tes deux fous visent les cases faibles près du roi adverse, avec un développement rapide.",
        "ru": "Отдайте две пешки, чтобы оба слона били по слабым полям рядом с королём соперника, при быстром развитии.",
        "de": "Opfere zwei Bauern, damit beide Läufer auf die schwachen Felder neben dem gegnerischen König zielen, bei schneller Entwicklung.",
        "hi": "दो प्यादे देकर दोनों ऊँटों को विरोधी राजा के पास के कमज़ोर खानों पर लगाएँ, तेज़ विकास के साथ।"},
    "scotch": {
        "pt": "Abra o centro cedo, troque o peão central e desenvolva o bispo mirando o ponto fraco do rei, ganhando espaço e iniciativa.",
        "en": "Open the centre early, trade the centre pawn and develop the bishop toward the king's weak point, gaining space and initiative.",
        "es": "Abre el centro pronto, cambia el peón central y desarrolla el alfil hacia el punto débil del rey, ganando espacio e iniciativa.",
        "fr": "Ouvre le centre tôt, échange le pion central et développe le fou vers le point faible du roi, en gagnant espace et initiative.",
        "ru": "Рано вскройте центр, разменяйте центральную пешку и выведите слона к слабому пункту короля, получая пространство и инициативу.",
        "de": "Öffne früh das Zentrum, tausche den Zentrumsbauern und entwickle den Läufer zum Schwachpunkt des Königs, mit Raum und Initiative.",
        "hi": "केंद्र जल्दी खोलें, केंद्रीय प्यादा बदलें और ऊँट को राजा के कमज़ोर बिंदु की ओर लगाकर जगह और पहल पाएँ।"},
    "budapest": {
        "pt": "Contra o peão central branco, entregue um peão para o cavalo saltar com ataque, recuperar o material e incomodar o rei branco.",
        "en": "Against White's centre pawn, give up a pawn so the knight jumps in with attack, wins the material back and harasses the white king.",
        "es": "Contra el peón central blanco, entrega un peón para que el caballo salte con ataque, recupere el material e incomode al rey blanco.",
        "fr": "Contre le pion central blanc, sacrifie un pion pour que le cavalier saute avec attaque, récupère le matériel et gêne le roi blanc.",
        "ru": "Против центральной пешки белых отдайте пешку, чтобы конь прыгнул с атакой, вернул материал и беспокоил белого короля.",
        "de": "Gegen den weißen Zentrumsbauern opfere einen Bauern, damit der Springer mit Angriff einspringt, Material zurückgewinnt und den weißen König stört.",
        "hi": "सफ़ेद के केंद्रीय प्यादे के विरुद्ध प्यादा दें ताकि घोड़ा हमले के साथ कूदे, सामग्री वापस ले और सफ़ेद राजा को परेशान करे।"},
    "benko": {
        "pt": "Entregue o peão da ala da dama para abrir as duas colunas laterais contra o rei branco, com pressão duradoura das peças pesadas.",
        "en": "Give up the queenside pawn to open both side files against the white king, with lasting pressure from the heavy pieces.",
        "es": "Entrega el peón del flanco de dama para abrir las dos columnas laterales contra el rey blanco, con presión duradera de las piezas pesadas.",
        "fr": "Sacrifie le pion de l'aile dame pour ouvrir les deux colonnes latérales contre le roi blanc, avec une pression durable des pièces lourdes.",
        "ru": "Отдайте пешку ферзевого фланга, чтобы открыть обе боковые линии против белого короля, с длительным давлением тяжёлых фигур.",
        "de": "Opfere den Damenflügelbauern, um beide Seitenlinien gegen den weißen König zu öffnen, mit dauerhaftem Druck der Schwerfiguren.",
        "hi": "रानी पक्ष का प्यादा देकर सफ़ेद राजा के विरुद्ध दोनों किनारे की फ़ाइलें खोलें, भारी मोहरों के लंबे दबाव के साथ।"},
    "latvian": {
        "pt": "Contra o cavalo branco, entregue o peão da ala do rei para abrir a coluna da torre e atacar o centro branco antes que ele se consolide.",
        "en": "Against White's knight, give up the kingside pawn to open the rook file and attack White's centre before it consolidates.",
        "es": "Contra el caballo blanco, entrega el peón del flanco de rey para abrir la columna de la torre y atacar el centro blanco antes de que se consolide.",
        "fr": "Contre le cavalier blanc, sacrifie le pion de l'aile roi pour ouvrir la colonne de la tour et attaquer le centre blanc avant qu'il se consolide.",
        "ru": "Против белого коня отдайте пешку королевского фланга, чтобы открыть ладейную линию и атаковать центр белых до его укрепления.",
        "de": "Gegen den weißen Springer opfere den Königsflügelbauern, um die Turmlinie zu öffnen und das weiße Zentrum anzugreifen, bevor es sich festigt.",
        "hi": "सफ़ेद घोड़े के विरुद्ध राजा पक्ष का प्यादा देकर रूख की फ़ाइल खोलें और सफ़ेद केंद्र के मज़बूत होने से पहले हमला करें।"},
    "englund": {
        "pt": "Contra o peão central branco, entregue um peão para a dama sair cedo com xeque e armar a armadilha no canto do tabuleiro.",
        "en": "Against White's centre pawn, give up a pawn so the queen comes out early with check and sets the trap in the corner.",
        "es": "Contra el peón central blanco, entrega un peón para que la dama salga pronto con jaque y arme la trampa en la esquina.",
        "fr": "Contre le pion central blanc, sacrifie un pion pour que la dame sorte tôt avec échec et tende le piège dans le coin.",
        "ru": "Против центральной пешки белых отдайте пешку, чтобы ферзь рано вышел с шахом и устроил ловушку в углу.",
        "de": "Gegen den weißen Zentrumsbauern opfere einen Bauern, damit die Dame früh mit Schach herauskommt und die Falle in der Ecke stellt.",
        "hi": "सफ़ेद के केंद्रीय प्यादे के विरुद्ध प्यादा दें ताकि रानी जल्दी शह के साथ निकले और कोने में जाल लगाए।"},
    "smith-morra": {
        "pt": "Contra a defesa siciliana, entregue um peão para desenvolver todas as peças rápido e atacar pela coluna aberta contra o rei preto.",
        "en": "Against the Sicilian, give up a pawn to develop every piece fast and attack down the open file against the black king.",
        "es": "Contra la siciliana, entrega un peón para desarrollar todas las piezas rápido y atacar por la columna abierta contra el rey negro.",
        "fr": "Contre la sicilienne, sacrifie un pion pour développer toutes les pièces vite et attaquer par la colonne ouverte contre le roi noir.",
        "ru": "Против сицилианской защиты отдайте пешку, чтобы быстро развить все фигуры и атаковать по открытой линии короля чёрных.",
        "de": "Gegen die Sizilianische Verteidigung opfere einen Bauern, entwickle alle Figuren schnell und greife über die offene Linie den schwarzen König an.",
        "hi": "सिसिलियन के विरुद्ध प्यादा देकर सभी मोहरे जल्दी विकसित करें और खुली फ़ाइल से काले राजा पर हमला करें।"},
}
# Volta 3 (juízes 1/2): ensino por intenção da variante.
# Nota = o que muda neste lance + por que agora + ligação com o plano
# (ideia tecida uma vez no lance-chave, nunca sufixo colado; captura
# sempre com o que ela ganha; sacrifício nomeado como sacrifício).
# Resposta = o que ele quer com o lance + como o plano responde.
# Dica camada 1 = fato verdadeiro da posição atual + objetivo
# abstrato/consequência de não agir, SEM peça que move, sem origem,
# sem destino, sem SAN, sem paráfrase da ação e sem fato que só vira
# verdade depois da solução. Peça/casa só nas camadas 2/3 da escada.
NOTE_T = {
    "pt": {
        "mate": ["Xeque-mate em {to}: a rede fecha e o rei dele não tem casa de fuga",
                 "{san} é mate: a armadilha da linha se fecha aqui"],
        "castle": ["Roque: seu rei sai das linhas do centro e a torre entra no jogo pela coluna {file}",
                   "Roque agora, antes que o centro abra: rei seguro e torre pronta para a coluna {file}"],
        "castle_sac": ["Roque sacrificando {hanging}: ele pega o material oferecido, mas a torre entra na coluna {file} e o ataque ganha tempo",
            "Roque é o sacrifício aqui: {hanging} fica oferecido, e em troca sua torre e sua dama entram no ataque contra o rei dele"],
        "sacrifice_king": ["Sacrifício de {piece} em {to}: o rei dele é forçado a capturar e fica exposto no centro, sem roque",
                           "{piece} se entrega em {to}: se o rei pegar, ele perde o roque e vira alvo das linhas que abrem"],
        "sacrifice": ["Sacrifício de {piece} em {to}: o material fica oferecido para abrir linhas e ganhar tempos de ataque",
                      "{piece} entra em {to} como sacrifício: a compensação é iniciativa, não material imediato"],
        "promotion": ["Promoção em {to}: o peão vira peça forte e a posição muda de dono",
                      "O peão chega em {to} e promove: é o fim da corrida a seu favor"],
        "capture_check": ["Captura {captured} em {to} com xeque: ele responde ao xeque e perde o lance de defesa",
                          "{san} captura com xeque e força a resposta dele na hora"],
        "capture_recover": ["Captura {captured} em {to} e recupera o material oferecido sem perder a iniciativa",
                            "Recupera em {to}: o material do gambito volta e suas peças seguem ativas"],
        "capture_partial": ["Captura {captured} em {to} e recupera parte do material, sem perder a iniciativa",
            "Recupera parte em {to}: ainda falta material, e a compensação segue no jogo"],
        "capture_open": ["Captura {captured} em {to} abrindo linha para suas peças atrás",
                         "A captura em {to} tira o bloqueio e abre a linha do plano"],
        "capture_center": ["Captura {captured} em {to} e fica com o centro: é o espaço que o gambito comprou",
                           "Captura no centro em {to}: sem esse peão, ele não disputa mais o meio"],
        "capture_deflect": ["Captura {captured} em {to} tirando o defensor do ponto fraco dele",
                            "A captura em {to} desvia quem defendia a casa importante dele"],
        "capture": ["Captura {captured} em {to}",
                    "{san} toma {captured} e muda o equilíbrio da posição"],
        "check": ["{piece} dá xeque em {to} e força a resposta dele, ganhando um lance de iniciativa",
                  "Xeque em {to}: ele gasta o lance se defendendo enquanto você desenvolve o ataque"],
        "develop_pin": ["Desenvolve {piece} para {to} cravando o defensor dele: ele não pode sair sem expor o que está atrás",
                        "{piece} entra em {to} com cravada: o defensor fica preso ao ponto que protege"],
        "develop": ["Desenvolve {piece} para {to}, entrando no jogo com alvo no centro",
                    "{piece} sai para {to}: desenvolvimento com pressão, não só sair de casa"],
        "pawn_offer": ["Oferece o peão em {to}: se ele pegar, abre linha e desvia o defensor do centro",
                       "Peão oferecido em {to} é o preço do gambito: linhas abertas e desenvolvimento rápido"],
        "pawn_center": ["Peão no centro em {to}: espaço, linhas abertas e o meio disputado a seu favor",
                        "Ocupa o centro em {to} antes que ele feche a posição"],
        "pawn_break": ["Ruptura em {to}: o peão desafia a cadeia dele e abre o centro para suas peças",
                       "Peão avança para {to} quebrando a estrutura que segurava seu ataque"],
        "pawn_shield": ["Peão em {to} fecha a casa de ataque dele e protege o lado do seu rei",
                        "Profilaxia em {to}: tira o salto dele e mantém seu rei coberto"],
        "pawn_advance": ["Peão avança para {to} ganhando espaço e abrindo caminho para as peças",
                         "Avanço em {to}: mais espaço no centro e uma casa a menos para ele"],
        "queen_center": ["Dama para {to}, no meio do jogo: daí ela pressiona o centro e mira os dois lados",
                         "Centraliza a dama em {to} ligando ataque e defesa no mesmo lance"],
        "rook_file": ["{piece} vai para {to}, na coluna aberta: pressão atrás de pressão no ponto fraco dele",
                      "Coluna aberta ocupada em {to}: cada lance dele agora precisa responder à pressão"],
        "rook_semi": ["{piece} vai para {to}, na coluna semiaberta: pressão no peão dele, atrás de pressão",
            "Coluna semiaberta ocupada em {to}: o peão dele vira o alvo da pressão"],
        "king_move": ["Rei para {to}, saindo das linhas abertas sem perder o contato com o centro",
                      "O rei se reposiciona em {to}: segurança primeiro, ataque depois"],
        "retreat": ["{piece} recua para {to} saindo do ataque sem abandonar a defesa do centro",
                    "Recuo útil em {to}: a peça sai da mira e continua participando do plano"],
        "outpost": ["{piece} em {to}, posto avançado apoiado: ele precisa gastar lance e material para expulsar",
                    "Posto em {to}: peça instalada no campo dele, difícil de tirar"],
        "move_attack": ["{piece} vai para {to} criando ameaça que ele precisa responder",
                        "{san} melhora a peça e já pergunta algo à posição dele"],
        "move_defend": ["{piece} vai para {to} cobrindo o ponto atacado sem perder iniciativa",
                        "{san} defende atacando: o ponto fraco fica coberto e a pressão continua"],
        "move_improve": ["{piece} vai para {to}, onde participa mais do plano da variante",
                         "{san} reorganiza para o plano: peça ativa vale mais que material parado"],
        "p_attacks": "de lá ataca {target} em {square}",
        "p_attacks_pawn": "de lá ataca o peão em {square}",
        "p_tempo": "de lá ataca {target} em {square} e ele gasta um lance defendendo ou fugindo (tempo: ele gasta um lance fugindo)",
        "p_defends": "defende {target} em {square}, que estava sob ataque",
        "p_defends_pawn": "defende o peão em {square}, que estava sob ataque",
        "p_opens_file": "a coluna {file} fica aberta para as peças pesadas",
        "p_semi_file": "a coluna {file} fica semiaberta contra o peão dele",
        "p_castle_behind": "rei em segurança e a torre atrás do peão de {file}, pronta para quando a coluna abrir",
        "p_opens_diag": "a diagonal atrás abre para suas peças",
        "p_controls": "casa central {square} ocupada, que ele queria",
        "p_king_near": "fica perto do rei dele, onde cada ameaça pesa mais",
        "p_removes_defender": "tira o defensor de {square}",
        "p_material": "o equilíbrio material volta a seu favor sem travar o ataque",
        "p_material_partial": "recupera parte do material e segue com material a menos — a compensação é {comp}",
        "p_comp_dev": "o desenvolvimento à frente",
        "p_comp_king": "o rei dele ainda no centro",
        "p_comp_semi": "a coluna semiaberta para as peças pesadas",
        "p_comp_open": "a coluna aberta para as peças pesadas",
        "p_comp_initiative": "a iniciativa",
        "p_wedge": "o peão avançado vira cunha na posição dele",
        "p_space": "ganha espaço e tira casas das peças dele",
        "p_join": "entra no jogo mirando o centro e o ponto fraco",
        "p_aim": "mirando o centro e o ponto fraco dele",
        "why_king_center": "com o rei dele ainda no centro, cada linha aberta vale um lance",
        "why_before_castle": "agora, antes que ele roque e feche as linhas",
        "why_material_down": "é assim que o material investido vira iniciativa",
        "why_dev_lead": "aproveitando que suas peças já estão no jogo e as dele não",
        "why_center_opening": "antes que ele feche o centro e trave suas peças",
        "why_next": "e prepara {next_san}, o próximo passo da linha",
        "why_variant": "é aqui que a linha vira {variant}: {idea}",
        "why_plan": "no plano de {variant}, esse é o lance que mantém a pressão",
        "why_weak": "o ponto fraco dele não se defende sozinho",
        "why_race": "cada lance de desenvolvimento agora vale dois depois",
        "why_window": "a janela fecha quando ele terminar de desenvolver",
    },
    "en": {
        "mate": ["Checkmate on {to}: the net closes and his king has no escape square",
                 "{san} is mate: the line's trap closes here"],
        "castle": ["Castle: your king leaves the central lines and the rook joins on the {file}-file",
                   "Castle now, before the centre opens: king safe and rook ready for the {file}-file"],
        "castle_sac": ["Castling sacrifices {hanging}: he takes the offered material, but the rook joins on the {file}-file and the attack gains tempo",
            "Castling is the sacrifice here: {hanging} stays on offer, and in return your rook and queen join the attack against his king"],
        "sacrifice_king": ["{piece} sacrifice on {to}: his king is forced to capture and stays exposed in the centre, without castling",
                           "{piece} gives itself up on {to}: if the king takes it, he loses castling and becomes the target of the lines that open"],
        "sacrifice": ["{piece} sacrifice on {to}: the material stays on offer to open lines and gain attacking tempos",
                      "{piece} lands on {to} as a sacrifice: the compensation is initiative, not immediate material"],
        "promotion": ["Promotion on {to}: the pawn becomes a strong piece and the position changes hands",
                      "The pawn reaches {to} and promotes: the race ends in your favour"],
        "capture_check": ["Captures {captured} on {to} with check: he answers the check and loses the defensive move",
                          "{san} captures with check and forces his reply at once"],
        "capture_recover": ["Captures {captured} on {to} and wins the offered material back without losing the initiative",
                            "Wins it back on {to}: the gambit material returns and your pieces stay active"],
        "capture_partial": ["Captures {captured} on {to} and wins back part of the material, without losing the initiative",
            "Wins part of it back on {to}: still down material, and the compensation is still in play"],
        "capture_open": ["Captures {captured} on {to}, opening a line for the pieces behind",
                         "The capture on {to} removes the block and opens the plan's line"],
        "capture_center": ["Captures {captured} on {to} and keeps the centre: that space is what the gambit bought",
                           "Capture in the centre on {to}: without that pawn he no longer fights for the middle"],
        "capture_deflect": ["Captures {captured} on {to}, removing the defender of his weak point",
                            "The capture on {to} deflects whoever guarded his important square"],
        "capture": ["Captures {captured} on {to}",
                    "{san} takes {captured} and changes the balance of the position"],
        "check": ["{piece} gives check on {to} and forces his reply, gaining a move of initiative",
                  "Check on {to}: he spends the move defending while you build the attack"],
        "develop_pin": ["Develops {piece} to {to} pinning his defender: it cannot move without exposing what is behind",
                        "{piece} comes to {to} with a pin: the defender is tied to the point it protects"],
        "develop": ["Develops {piece} to {to}, joining the game with a target in the centre",
                    "{piece} comes out to {to}: development with pressure, not just leaving home"],
        "pawn_offer": ["Offers the pawn on {to}: if he takes it, a line opens and the centre defender is deflected",
                       "Pawn offered on {to} is the gambit's price: open lines and fast development"],
        "pawn_center": ["Pawn in the centre on {to}: space, open lines and the middle fought for in your favour",
                        "Takes the centre on {to} before he closes the position"],
        "pawn_break": ["Break on {to}: the pawn challenges his chain and opens the centre for your pieces",
                       "Pawn advances to {to}, breaking the structure that held your attack"],
        "pawn_shield": ["Pawn on {to} closes his attacking square and shields your king's side",
                        "Prophylaxis on {to}: takes away his jump and keeps your king covered"],
        "pawn_advance": ["Pawn advances to {to}, gaining space and opening paths for the pieces",
                         "Advance on {to}: more central space and one square less for him"],
        "queen_center": ["Queen to {to}, in the middle of the game: from there she pressures the centre and eyes both sides",
                         "Centralises the queen on {to}, linking attack and defence in one move"],
        "rook_file": ["{piece} goes to {to}, on the open file: pressure after pressure on his weak point",
                      "Open file occupied on {to}: every move of his now has to answer the pressure"],
        "rook_semi": ["{piece} goes to {to}, on the semi-open file: pressure on his pawn, again and again",
            "Semi-open file occupied on {to}: his pawn becomes the target of the pressure"],
        "king_move": ["King to {to}, leaving the open lines without losing contact with the centre",
                      "The king repositions on {to}: safety first, attack next"],
        "retreat": ["{piece} retreats to {to}, leaving the attack without dropping the centre defence",
                    "Useful retreat on {to}: the piece leaves the aim and keeps taking part in the plan"],
        "outpost": ["{piece} on {to}, a supported outpost: he must spend a move and material to drive it away",
                    "Outpost on {to}: a piece installed in his camp, hard to remove"],
        "move_attack": ["{piece} goes to {to} creating a threat he has to answer",
                        "{san} improves the piece and already asks his position a question"],
        "move_defend": ["{piece} goes to {to} covering the attacked point without losing initiative",
                        "{san} defends by attacking: the weak point stays covered and the pressure continues"],
        "move_improve": ["{piece} goes to {to}, where it takes more part in the variant's plan",
                         "{san} reorganises for the plan: an active piece is worth more than idle material"],
        "p_attacks": "from there it attacks {target} on {square}",
        "p_attacks_pawn": "from there it attacks the pawn on {square}",
        "p_tempo": "from there it attacks {target} on {square} and he spends a move defending or running (tempo: he spends a move running)",
        "p_defends": "defends {target} on {square}, which was under attack",
        "p_defends_pawn": "defends the pawn on {square}, which was under attack",
        "p_opens_file": "the {file}-file opens for the heavy pieces",
        "p_semi_file": "the {file}-file is semi-open against his pawn",
        "p_castle_behind": "king safe and the rook behind the {file}-pawn, ready for when the file opens",
        "p_opens_diag": "the diagonal behind opens for your pieces",
        "p_controls": "central square {square} occupied, the one he wanted",
        "p_king_near": "lands near his king, where every threat weighs more",
        "p_removes_defender": "removes the defender of {square}",
        "p_material": "the material balance swings back your way without stalling the attack",
        "p_material_partial": "wins back part of the material and is still down material — the compensation is {comp}",
        "p_comp_dev": "the lead in development",
        "p_comp_king": "his king still in the centre",
        "p_comp_semi": "the semi-open file for the heavy pieces",
        "p_comp_open": "the open file for the heavy pieces",
        "p_comp_initiative": "the initiative",
        "p_wedge": "the advanced pawn becomes a wedge in his position",
        "p_space": "gains space and takes squares from his pieces",
        "p_join": "joins the game aiming at the centre and the weak point",
        "p_aim": "aiming at the centre and his weak point",
        "why_king_center": "with his king still in the centre, every open line is worth a move",
        "why_before_castle": "now, before he castles and closes the lines",
        "why_material_down": "that is how the invested material becomes initiative",
        "why_dev_lead": "using the fact that your pieces are already in play and his are not",
        "why_center_opening": "before he closes the centre and locks your pieces out",
        "why_next": "and prepares {next_san}, the line's next step",
        "why_variant": "this is where the line becomes {variant}: {idea}",
        "why_plan": "in the {variant} plan, this is the move that keeps the pressure",
        "why_weak": "his weak point cannot defend itself",
        "why_race": "every developing move now is worth two later",
        "why_window": "the window closes once he finishes developing",
    },
}
NOTE_T["es"] = {
        "mate": ["Jaque mate en {to}: la red se cierra y su rey no tiene casilla de escape",
                 "{san} es mate: la trampa de la línea se cierra aquí"],
        "castle": ["Enroque: tu rey sale de las líneas del centro y la torre entra en la columna {file}",
                   "Enroca ahora, antes de que el centro se abra: rey seguro y torre lista para la columna {file}"],
        "castle_sac": ["Enrocar sacrifica {hanging}: él toma el material ofrecido, pero la torre entra en la columna {file} y el ataque gana tiempo",
            "El enroque es el sacrificio aquí: {hanging} queda ofrecido y, a cambio, tu torre y tu dama entran en el ataque contra su rey"],
        "sacrifice_king": ["Sacrificio de {piece} en {to}: su rey se ve forzado a capturar y queda expuesto en el centro, sin enroque",
                           "{piece} se entrega en {to}: si el rey lo toma, pierde el enroque y se vuelve blanco de las líneas que se abren"],
        "sacrifice": ["Sacrificio de {piece} en {to}: el material queda ofrecido para abrir líneas y ganar tiempos de ataque",
                      "{piece} entra en {to} como sacrificio: la compensación es iniciativa, no material inmediato"],
        "promotion": ["Coronación en {to}: el peón se vuelve pieza fuerte y la posición cambia de dueño",
                      "El peón llega a {to} y corona: la carrera termina a tu favor"],
        "capture_check": ["Captura {captured} en {to} con jaque: él responde al jaque y pierde la jugada de defensa",
                          "{san} captura con jaque y fuerza su respuesta al instante"],
        "capture_recover": ["Captura {captured} en {to} y recupera el material ofrecido sin perder la iniciativa",
                            "Recupera en {to}: el material del gambito vuelve y tus piezas siguen activas"],
        "capture_partial": ["Captura {captured} en {to} y recupera parte del material, sin perder la iniciativa",
            "Recupera parte en {to}: aún falta material y la compensación sigue en juego"],
        "capture_open": ["Captura {captured} en {to} abriendo línea para las piezas de atrás",
                         "La captura en {to} quita el bloqueo y abre la línea del plan"],
        "capture_center": ["Captura {captured} en {to} y se queda con el centro: ese espacio es lo que compró el gambito",
                           "Captura en el centro en {to}: sin ese peón ya no disputa el medio"],
        "capture_deflect": ["Captura {captured} en {to} quitando al defensor de su punto débil",
                            "La captura en {to} desvía a quien defendía su casilla importante"],
        "capture": ["Captura {captured} en {to}",
                    "{san} toma {captured} y cambia el equilibrio de la posición"],
        "check": ["{piece} da jaque en {to} y fuerza su respuesta, ganando una jugada de iniciativa",
                  "Jaque en {to}: él gasta la jugada defendiéndose mientras armas el ataque"],
        "develop_pin": ["Desarrolla {piece} a {to} clavando a su defensor: no puede salir sin exponer lo de atrás",
                        "{piece} entra en {to} con clavada: el defensor queda atado al punto que protege"],
        "develop": ["Desarrolla {piece} a {to}, entrando en juego con objetivo en el centro",
                    "{piece} sale a {to}: desarrollo con presión, no solo salir de casa"],
        "pawn_offer": ["Ofrece el peón en {to}: si lo toma, se abre una línea y se desvía al defensor del centro",
                       "El peón ofrecido en {to} es el precio del gambito: líneas abiertas y desarrollo rápido"],
        "pawn_center": ["Peón en el centro en {to}: espacio, líneas abiertas y el medio disputado a tu favor",
                        "Ocupa el centro en {to} antes de que cierre la posición"],
        "pawn_break": ["Ruptura en {to}: el peón desafía su cadena y abre el centro para tus piezas",
                       "El peón avanza a {to} rompiendo la estructura que frenaba tu ataque"],
        "pawn_shield": ["Peón en {to} cierra su casilla de ataque y protege el lado de tu rey",
                        "Profilaxis en {to}: quita su salto y mantiene tu rey cubierto"],
        "pawn_advance": ["El peón avanza a {to} ganando espacio y abriendo camino a las piezas",
                         "Avance en {to}: más espacio en el centro y una casilla menos para él"],
        "queen_center": ["Dama a {to}, en medio del juego: desde ahí presiona el centro y mira a ambos lados",
                         "Centraliza la dama en {to} uniendo ataque y defensa en una jugada"],
        "rook_file": ["{piece} va a {to}, en la columna abierta: presión tras presión sobre su punto débil",
                      "Columna abierta ocupada en {to}: cada jugada suya ahora debe responder a la presión"],
        "rook_semi": ["{piece} va a {to}, en la columna semiabierta: presión sobre su peón, una y otra vez",
            "Columna semiabierta ocupada en {to}: su peón se vuelve el blanco de la presión"],
        "king_move": ["Rey a {to}, saliendo de las líneas abiertas sin perder contacto con el centro",
                      "El rey se recoloca en {to}: seguridad primero, ataque después"],
        "retreat": ["{piece} retrocede a {to} saliendo del ataque sin abandonar la defensa del centro",
                    "Retroceso útil en {to}: la pieza sale de la mira y sigue participando en el plan"],
        "outpost": ["{piece} en {to}, puesto avanzado apoyado: él debe gastar jugada y material para expulsarla",
                    "Puesto en {to}: pieza instalada en su campo, difícil de quitar"],
        "move_attack": ["{piece} va a {to} creando una amenaza que él debe responder",
                        "{san} mejora la pieza y ya hace una pregunta a su posición"],
        "move_defend": ["{piece} va a {to} cubriendo el punto atacado sin perder iniciativa",
                        "{san} defiende atacando: el punto débil queda cubierto y la presión sigue"],
        "move_improve": ["{piece} va a {to}, donde participa más en el plan de la variante",
                         "{san} reorganiza para el plan: una pieza activa vale más que material parado"],
        "p_attacks": "desde ahí ataca {target} en {square}",
        "p_attacks_pawn": "desde ahí ataca el peón en {square}",
        "p_tempo": "desde ahí ataca {target} en {square} y él gasta una jugada defendiendo o huyendo (tiempo: gasta una jugada huyendo)",
        "p_defends": "defiende {target} en {square}, que estaba bajo ataque",
        "p_defends_pawn": "defiende el peón en {square}, que estaba bajo ataque",
        "p_opens_file": "la columna {file} queda abierta para las piezas pesadas",
        "p_semi_file": "la columna {file} queda semiabierta contra su peón",
        "p_castle_behind": "rey seguro y la torre detrás del peón de {file}, lista para cuando se abra la columna",
        "p_opens_diag": "la diagonal de atrás se abre para tus piezas",
        "p_controls": "casilla central {square} ocupada, la que él quería",
        "p_king_near": "queda cerca de su rey, donde cada amenaza pesa más",
        "p_removes_defender": "quita al defensor de {square}",
        "p_material": "el equilibrio material vuelve a tu favor sin frenar el ataque",
        "p_material_partial": "recupera parte del material y sigue con material de menos: la compensación es {comp}",
        "p_comp_dev": "la ventaja de desarrollo",
        "p_comp_king": "su rey aún en el centro",
        "p_comp_semi": "la columna semiabierta para las piezas pesadas",
        "p_comp_open": "la columna abierta para las piezas pesadas",
        "p_comp_initiative": "la iniciativa",
        "p_wedge": "el peón avanzado se vuelve cuña en su posición",
        "p_space": "gana espacio y quita casillas a sus piezas",
        "p_join": "entra en juego apuntando al centro y al punto débil",
        "p_aim": "apuntando al centro y a su punto débil",
        "why_king_center": "con su rey aún en el centro, cada línea abierta vale una jugada",
        "why_before_castle": "ahora, antes de que enroque y cierre las líneas",
        "why_material_down": "así el material invertido se vuelve iniciativa",
        "why_dev_lead": "aprovechando que tus piezas ya están en juego y las suyas no",
        "why_center_opening": "antes de que cierre el centro y trabe tus piezas",
        "why_next": "y prepara {next_san}, el siguiente paso de la línea",
        "why_variant": "aquí la línea se vuelve {variant}: {idea}",
        "why_plan": "en el plan de {variant}, esta es la jugada que mantiene la presión",
        "why_weak": "su punto débil no se defiende solo",
        "why_race": "cada jugada de desarrollo ahora vale dos después",
        "why_window": "la ventana se cierra cuando termine de desarrollar",
}
NOTE_T["fr"] = {
        "mate": ["Échec et mat en {to} : le filet se ferme et son roi n'a aucune case de fuite",
                 "{san} est mat : le piège de la ligne se referme ici"],
        "castle": ["Roque : ton roi quitte les lignes du centre et la tour entre sur la colonne {file}",
                   "Roque maintenant, avant que le centre s'ouvre : roi en sécurité et tour prête pour la colonne {file}"],
        "castle_sac": ["Roquer sacrifie {hanging} : il prend le matériel offert, mais la tour entre sur la colonne {file} et l'attaque gagne un temps",
            "Le roque est le sacrifice ici : {hanging} reste offert et, en échange, ta tour et ta dame entrent dans l'attaque contre son roi"],
        "sacrifice_king": ["Sacrifice de {piece} en {to} : son roi est forcé de capturer et reste exposé au centre, sans roque",
                           "{piece} se donne en {to} : si le roi le prend, il perd le roque et devient la cible des lignes qui s'ouvrent"],
        "sacrifice": ["Sacrifice de {piece} en {to} : le matériel reste offert pour ouvrir des lignes et gagner des temps d'attaque",
                      "{piece} arrive en {to} en sacrifice : la compensation est l'initiative, pas le matériel immédiat"],
        "promotion": ["Promotion en {to} : le pion devient une pièce forte et la position change de camp",
                      "Le pion atteint {to} et promeut : la course se termine en ta faveur"],
        "capture_check": ["Capture {captured} en {to} avec échec : il répond à l'échec et perd le coup de défense",
                          "{san} capture avec échec et force sa réponse aussitôt"],
        "capture_recover": ["Capture {captured} en {to} et récupère le matériel offert sans perdre l'initiative",
                            "Récupère en {to} : le matériel du gambit revient et tes pièces restent actives"],
        "capture_partial": ["Capture {captured} en {to} et récupère une partie du matériel, sans perdre l'initiative",
            "Récupère une partie en {to} : il manque encore du matériel, et la compensation reste en jeu"],
        "capture_open": ["Capture {captured} en {to} en ouvrant une ligne pour les pièces derrière",
                         "La capture en {to} enlève le blocage et ouvre la ligne du plan"],
        "capture_center": ["Capture {captured} en {to} et garde le centre : cet espace est ce que le gambit a acheté",
                           "Capture au centre en {to} : sans ce pion, il ne dispute plus le milieu"],
        "capture_deflect": ["Capture {captured} en {to} en enlevant le défenseur de son point faible",
                            "La capture en {to} dévie celui qui défendait sa case importante"],
        "capture": ["Capture {captured} en {to}",
                    "{san} prend {captured} et change l'équilibre de la position"],
        "check": ["{piece} donne échec en {to} et force sa réponse, gagnant un coup d'initiative",
                  "Échec en {to} : il dépense le coup à se défendre pendant que tu montes l'attaque"],
        "develop_pin": ["Développe {piece} en {to} en clouant son défenseur : il ne peut pas bouger sans exposer ce qui est derrière",
                        "{piece} arrive en {to} avec un clouage : le défenseur est lié au point qu'il protège"],
        "develop": ["Développe {piece} en {to}, entrant en jeu avec une cible au centre",
                    "{piece} sort en {to} : développement avec pression, pas seulement quitter la maison"],
        "pawn_offer": ["Offre le pion en {to} : s'il le prend, une ligne s'ouvre et le défenseur du centre est dévié",
                       "Le pion offert en {to} est le prix du gambit : lignes ouvertes et développement rapide"],
        "pawn_center": ["Pion au centre en {to} : espace, lignes ouvertes et le milieu disputé en ta faveur",
                        "Occupe le centre en {to} avant qu'il ferme la position"],
        "pawn_break": ["Rupture en {to} : le pion défie sa chaîne et ouvre le centre pour tes pièces",
                       "Le pion avance en {to} en brisant la structure qui retenait ton attaque"],
        "pawn_shield": ["Pion en {to} ferme sa case d'attaque et protège le côté de ton roi",
                        "Prophylaxie en {to} : enlève son saut et garde ton roi couvert"],
        "pawn_advance": ["Le pion avance en {to} en gagnant de l'espace et en ouvrant le chemin aux pièces",
                         "Avancée en {to} : plus d'espace au centre et une case de moins pour lui"],
        "queen_center": ["Dame en {to}, au milieu du jeu : de là elle presse le centre et vise les deux côtés",
                         "Centralise la dame en {to} en liant attaque et défense en un coup"],
        "rook_file": ["{piece} va en {to}, sur la colonne ouverte : pression après pression sur son point faible",
                      "Colonne ouverte occupée en {to} : chacun de ses coups doit maintenant répondre à la pression"],
        "rook_semi": ["{piece} va en {to}, sur la colonne semi-ouverte : pression sur son pion, encore et encore",
            "Colonne semi-ouverte occupée en {to} : son pion devient la cible de la pression"],
        "king_move": ["Roi en {to}, quittant les lignes ouvertes sans perdre le contact avec le centre",
                      "Le roi se replace en {to} : sécurité d'abord, attaque ensuite"],
        "retreat": ["{piece} recule en {to} en quittant l'attaque sans abandonner la défense du centre",
                    "Recul utile en {to} : la pièce sort de la mire et continue de participer au plan"],
        "outpost": ["{piece} en {to}, avant-poste soutenu : il doit dépenser un coup et du matériel pour l'expulser",
                    "Avant-poste en {to} : pièce installée dans son camp, difficile à enlever"],
        "move_attack": ["{piece} va en {to} en créant une menace à laquelle il doit répondre",
                        "{san} améliore la pièce et pose déjà une question à sa position"],
        "move_defend": ["{piece} va en {to} en couvrant le point attaqué sans perdre l'initiative",
                        "{san} défend en attaquant : le point faible reste couvert et la pression continue"],
        "move_improve": ["{piece} va en {to}, où elle participe davantage au plan de la variante",
                         "{san} réorganise pour le plan : une pièce active vaut plus que du matériel immobile"],
        "p_attacks": "de là elle attaque {target} en {square}",
        "p_attacks_pawn": "de là elle attaque le pion en {square}",
        "p_tempo": "de là elle attaque {target} en {square} et il dépense un coup à défendre ou fuir (tempo : il dépense un coup à fuir)",
        "p_defends": "défend {target} en {square}, qui était sous attaque",
        "p_defends_pawn": "défend le pion en {square}, qui était sous attaque",
        "p_opens_file": "la colonne {file} s'ouvre pour les pièces lourdes",
        "p_semi_file": "la colonne {file} est semi-ouverte contre son pion",
        "p_castle_behind": "roi en sécurité et tour derrière le pion {file}, prête pour l'ouverture de la colonne",
        "p_opens_diag": "la diagonale derrière s'ouvre pour tes pièces",
        "p_controls": "case centrale {square} occupée, celle qu'il voulait",
        "p_king_near": "arrive près de son roi, où chaque menace pèse davantage",
        "p_removes_defender": "enlève le défenseur de {square}",
        "p_material": "l'équilibre matériel revient en ta faveur sans freiner l'attaque",
        "p_material_partial": "récupère une partie du matériel et reste en retard de matériel — la compensation, c'est {comp}",
        "p_comp_dev": "l'avance de développement",
        "p_comp_king": "son roi encore au centre",
        "p_comp_semi": "la colonne semi-ouverte pour les pièces lourdes",
        "p_comp_open": "la colonne ouverte pour les pièces lourdes",
        "p_comp_initiative": "l'initiative",
        "p_wedge": "le pion avancé devient un coin dans sa position",
        "p_space": "gagne de l'espace et enlève des cases à ses pièces",
        "p_join": "entre en jeu en visant le centre et le point faible",
        "p_aim": "en visant le centre et son point faible",
        "why_king_center": "avec son roi encore au centre, chaque ligne ouverte vaut un coup",
        "why_before_castle": "maintenant, avant qu'il roque et ferme les lignes",
        "why_material_down": "c'est ainsi que le matériel investi devient initiative",
        "why_dev_lead": "en profitant du fait que tes pièces sont déjà en jeu et pas les siennes",
        "why_center_opening": "avant qu'il ferme le centre et bloque tes pièces",
        "why_next": "et prépare {next_san}, la prochaine étape de la ligne",
        "why_variant": "c'est ici que la ligne devient {variant} : {idea}",
        "why_plan": "dans le plan de {variant}, c'est le coup qui maintient la pression",
        "why_weak": "son point faible ne se défend pas tout seul",
        "why_race": "chaque coup de développement vaut double maintenant",
        "why_window": "la fenêtre se ferme quand il aura développé",
}
NOTE_T["ru"] = {
        "mate": ["Мат на {to}: сеть закрывается, и его королю некуда бежать",
                 "{san} — мат: ловушка линии закрывается здесь"],
        "castle": ["Рокировка: ваш король уходит с центральных линий, а ладья входит на линию {file}",
                   "Рокируйте сейчас, до вскрытия центра: король в безопасности, ладья готова к линии {file}"],
        "castle_sac": ["Рокировка жертвует {hanging}: он берёт предложенный материал, но ладья входит на линию {file}, и атака получает темп",
            "Рокировка здесь — жертва: {hanging} остаётся под боем, а взамен ваши ладья и ферзь входят в атаку против его короля"],
        "sacrifice_king": ["Жертва {piece} на {to}: его король вынужден взять и остаётся открытым в центре, без рокировки",
                           "{piece} отдаётся на {to}: если король возьмёт, он потеряет рокировку и станет целью открывающихся линий"],
        "sacrifice": ["Жертва {piece} на {to}: материал остаётся предложенным, чтобы открыть линии и выиграть темпы атаки",
                      "{piece} приходит на {to} как жертва: компенсация — инициатива, а не немедленный материал"],
        "promotion": ["Превращение на {to}: пешка становится сильной фигурой, и позиция меняет хозяина",
                      "Пешка достигает {to} и превращается: гонка заканчивается в вашу пользу"],
        "capture_check": ["Берёт {captured} на {to} с шахом: он отвечает на шах и теряет защитный ход",
                          "{san} берёт с шахом и сразу вынуждает его ответ"],
        "capture_recover": ["Берёт {captured} на {to} и возвращает предложенный материал, не теряя инициативы",
                            "Возвращает на {to}: материал гамбита снова ваш, а фигуры остаются активными"],
        "capture_partial": ["Берёт {captured} на {to} и возвращает часть материала, не теряя инициативы",
            "Возвращает часть на {to}: материала всё ещё не хватает, а компенсация остаётся в игре"],
        "capture_open": ["Берёт {captured} на {to}, открывая линию фигурам позади",
                         "Взятие на {to} убирает блокаду и открывает линию плана"],
        "capture_center": ["Берёт {captured} на {to} и сохраняет центр: это пространство и купил гамбит",
                           "Взятие в центре на {to}: без этой пешки он больше не спорит за середину"],
        "capture_deflect": ["Берёт {captured} на {to}, убирая защитника его слабого пункта",
                            "Взятие на {to} отвлекает того, кто защищал его важное поле"],
        "capture": ["Берёт {captured} на {to}",
                    "{san} берёт {captured} и меняет баланс позиции"],
        "check": ["{piece} даёт шах на {to} и вынуждает его ответ, выигрывая ход инициативы",
                  "Шах на {to}: он тратит ход на защиту, пока вы строите атаку"],
        "develop_pin": ["Развивает {piece} на {to}, связывая его защитника: тот не может уйти, не открыв то, что позади",
                        "{piece} приходит на {to} со связкой: защитник привязан к пункту, который охраняет"],
        "develop": ["Развивает {piece} на {to}, вступая в игру с целью в центре",
                    "{piece} выходит на {to}: развитие с давлением, а не просто выход из дома"],
        "pawn_offer": ["Предлагает пешку на {to}: если он возьмёт, откроется линия и защитник центра отвлечётся",
                       "Пешка, предложенная на {to}, — цена гамбита: открытые линии и быстрое развитие"],
        "pawn_center": ["Пешка в центре на {to}: пространство, открытые линии и середина, за которую спорят в вашу пользу",
                        "Занимает центр на {to}, пока он не закрыл позицию"],
        "pawn_break": ["Прорыв на {to}: пешка бросает вызов его цепи и открывает центр вашим фигурам",
                       "Пешка идёт на {to}, ломая структуру, которая сдерживала вашу атаку"],
        "pawn_shield": ["Пешка на {to} закрывает его поле атаки и прикрывает сторону вашего короля",
                        "Профилактика на {to}: убирает его прыжок и держит вашего короля прикрытым"],
        "pawn_advance": ["Пешка идёт на {to}, выигрывая пространство и открывая пути фигурам",
                         "Продвижение на {to}: больше места в центре и на одно поле меньше у него"],
        "queen_center": ["Ферзь на {to}, в середине игры: оттуда он давит на центр и смотрит в обе стороны",
                         "Централизует ферзя на {to}, связывая атаку и защиту одним ходом"],
        "rook_file": ["{piece} идёт на {to}, на открытую линию: давление за давлением на его слабый пункт",
                      "Открытая линия занята на {to}: каждый его ход теперь должен отвечать на давление"],
        "rook_semi": ["{piece} идёт на {to}, на полуоткрытую линию: давление на его пешку, снова и снова",
            "Полуоткрытая линия занята на {to}: его пешка становится целью давления"],
        "king_move": ["Король на {to}, уходя с открытых линий и не теряя связи с центром",
                      "Король переставляется на {to}: сначала безопасность, потом атака"],
        "retreat": ["{piece} отступает на {to}, уходя из-под атаки и не бросая защиту центра",
                    "Полезное отступление на {to}: фигура уходит из прицела и продолжает участвовать в плане"],
        "outpost": ["{piece} на {to}, поддержанный форпост: ему придётся потратить ход и материал, чтобы прогнать",
                    "Форпост на {to}: фигура установлена в его лагере, убрать трудно"],
        "move_attack": ["{piece} идёт на {to}, создавая угрозу, на которую он должен ответить",
                        "{san} улучшает фигуру и уже задаёт вопрос его позиции"],
        "move_defend": ["{piece} идёт на {to}, прикрывая атакованный пункт и не теряя инициативы",
                        "{san} защищается атакой: слабый пункт прикрыт, а давление продолжается"],
        "move_improve": ["{piece} идёт на {to}, где больше участвует в плане варианта",
                         "{san} перестраивается под план: активная фигура дороже неподвижного материала"],
        "p_attacks": "оттуда атакует {target} на {square}",
        "p_attacks_pawn": "оттуда атакует пешку на {square}",
        "p_tempo": "оттуда атакует {target} на {square}, и он тратит ход на защиту или бегство (темп: он тратит ход на бегство)",
        "p_defends": "защищает {target} на {square}, которая была под атакой",
        "p_defends_pawn": "защищает пешку на {square}, которая была под атакой",
        "p_opens_file": "линия {file} открывается для тяжёлых фигур",
        "p_semi_file": "линия {file} полуоткрыта против его пешки",
        "p_castle_behind": "король в безопасности, а ладья за пешкой {file}, готова к открытию линии",
        "p_opens_diag": "диагональ позади открывается для ваших фигур",
        "p_controls": "центральное поле {square} занято, то самое, которое он хотел",
        "p_king_near": "оказывается рядом с его королём, где каждая угроза весит больше",
        "p_removes_defender": "убирает защитника поля {square}",
        "p_material": "материальный баланс возвращается в вашу пользу, не тормозя атаку",
        "p_material_partial": "возвращает часть материала и всё ещё отстаёт по материалу — компенсация: {comp}",
        "p_comp_dev": "опережение в развитии",
        "p_comp_king": "его король всё ещё в центре",
        "p_comp_semi": "полуоткрытая линия для тяжёлых фигур",
        "p_comp_open": "открытая линия для тяжёлых фигур",
        "p_comp_initiative": "инициатива",
        "p_wedge": "продвинутая пешка становится клином в его позиции",
        "p_space": "выигрывает пространство и отнимает поля у его фигур",
        "p_join": "вступает в игру с прицелом на центр и слабый пункт",
        "p_aim": "с прицелом на центр и его слабый пункт",
        "why_king_center": "пока его король ещё в центре, каждая открытая линия стоит хода",
        "why_before_castle": "сейчас, пока он не рокировал и не закрыл линии",
        "why_material_down": "так вложенный материал превращается в инициативу",
        "why_dev_lead": "используя то, что ваши фигуры уже в игре, а его — нет",
        "why_center_opening": "пока он не закрыл центр и не запер ваши фигуры",
        "why_next": "и готовит {next_san}, следующий шаг линии",
        "why_variant": "здесь линия становится вариантом {variant}: {idea}",
        "why_plan": "в плане варианта {variant} это ход, который держит давление",
        "why_weak": "его слабый пункт сам себя не защитит",
        "why_race": "каждый ход развития сейчас стоит двух потом",
        "why_window": "окно закроется, когда он завершит развитие",
}
NOTE_T["de"] = {
        "mate": ["Schachmatt auf {to}: Das Netz schließt sich und sein König hat kein Fluchtfeld",
                 "{san} ist Matt: Die Falle der Linie schließt sich hier"],
        "castle": ["Rochade: Dein König verlässt die Zentrallinien und der Turm kommt auf die {file}-Linie",
                   "Rochiere jetzt, bevor sich das Zentrum öffnet: König sicher, Turm bereit für die {file}-Linie"],
        "castle_sac": ["Die Rochade opfert {hanging}: Er nimmt das angebotene Material, aber der Turm kommt auf die {file}-Linie und der Angriff gewinnt ein Tempo",
            "Die Rochade ist hier das Opfer: {hanging} bleibt angeboten, und dafür kommen dein Turm und deine Dame in den Angriff gegen seinen König"],
        "sacrifice_king": ["{piece}-Opfer auf {to}: Sein König muss schlagen und bleibt offen im Zentrum, ohne Rochade",
                           "{piece} gibt sich auf {to}: Nimmt der König, verliert er die Rochade und wird Ziel der sich öffnenden Linien"],
        "sacrifice": ["{piece}-Opfer auf {to}: Das Material bleibt angeboten, um Linien zu öffnen und Angriffstempi zu gewinnen",
                      "{piece} landet als Opfer auf {to}: Die Kompensation ist Initiative, nicht sofortiges Material"],
        "promotion": ["Umwandlung auf {to}: Der Bauer wird eine starke Figur und die Stellung wechselt den Besitzer",
                      "Der Bauer erreicht {to} und wandelt um: Das Rennen endet zu deinen Gunsten"],
        "capture_check": ["Schlägt {captured} auf {to} mit Schach: Er antwortet auf das Schach und verliert den Verteidigungszug",
                          "{san} schlägt mit Schach und erzwingt sofort seine Antwort"],
        "capture_recover": ["Schlägt {captured} auf {to} und gewinnt das angebotene Material zurück, ohne die Initiative zu verlieren",
                            "Gewinnt auf {to} zurück: Das Gambitmaterial kehrt zurück und deine Figuren bleiben aktiv"],
        "capture_partial": ["Schlägt {captured} auf {to} und gewinnt einen Teil des Materials zurück, ohne die Initiative zu verlieren",
            "Gewinnt auf {to} einen Teil zurück: Es fehlt weiter Material, und die Kompensation bleibt im Spiel"],
        "capture_open": ["Schlägt {captured} auf {to} und öffnet eine Linie für die Figuren dahinter",
                         "Das Schlagen auf {to} entfernt die Blockade und öffnet die Linie des Plans"],
        "capture_center": ["Schlägt {captured} auf {to} und behält das Zentrum: Dieser Raum ist, was das Gambit gekauft hat",
                           "Schlagen im Zentrum auf {to}: Ohne diesen Bauern kämpft er nicht mehr um die Mitte"],
        "capture_deflect": ["Schlägt {captured} auf {to} und entfernt den Verteidiger seines Schwachpunkts",
                            "Das Schlagen auf {to} lenkt den ab, der sein wichtiges Feld verteidigte"],
        "capture": ["Schlägt {captured} auf {to}",
                    "{san} nimmt {captured} und verändert das Gleichgewicht der Stellung"],
        "check": ["{piece} gibt Schach auf {to} und erzwingt seine Antwort, gewinnt einen Zug Initiative",
                  "Schach auf {to}: Er verbraucht den Zug zur Verteidigung, während du den Angriff aufbaust"],
        "develop_pin": ["Entwickelt {piece} nach {to} und fesselt seinen Verteidiger: Er kann nicht weg, ohne zu öffnen, was dahinter ist",
                        "{piece} kommt mit Fesselung nach {to}: Der Verteidiger ist an den Punkt gebunden, den er schützt"],
        "develop": ["Entwickelt {piece} nach {to} und kommt mit Ziel im Zentrum ins Spiel",
                    "{piece} kommt nach {to} heraus: Entwicklung mit Druck, nicht nur das Haus verlassen"],
        "pawn_offer": ["Bietet den Bauern auf {to} an: Nimmt er ihn, öffnet sich eine Linie und der Zentrumsverteidiger wird abgelenkt",
                       "Der auf {to} angebotene Bauer ist der Preis des Gambits: offene Linien und schnelle Entwicklung"],
        "pawn_center": ["Bauer im Zentrum auf {to}: Raum, offene Linien und die Mitte zu deinen Gunsten umkämpft",
                        "Besetzt das Zentrum auf {to}, bevor er die Stellung schließt"],
        "pawn_break": ["Durchbruch auf {to}: Der Bauer fordert seine Kette heraus und öffnet das Zentrum für deine Figuren",
                       "Bauer geht nach {to} und bricht die Struktur, die deinen Angriff hielt"],
        "pawn_shield": ["Bauer auf {to} schließt sein Angriffsfeld und schirmt die Seite deines Königs ab",
                        "Prophylaxe auf {to}: Nimmt seinen Sprung weg und hält deinen König gedeckt"],
        "pawn_advance": ["Bauer geht nach {to}, gewinnt Raum und öffnet Wege für die Figuren",
                         "Vorstoß auf {to}: mehr Raum im Zentrum und ein Feld weniger für ihn"],
        "queen_center": ["Dame nach {to}, mitten ins Spiel: Von dort drückt sie aufs Zentrum und schaut auf beide Seiten",
                         "Zentralisiert die Dame auf {to} und verbindet Angriff und Verteidigung in einem Zug"],
        "rook_file": ["{piece} geht nach {to}, auf die offene Linie: Druck nach Druck auf seinen Schwachpunkt",
                      "Offene Linie auf {to} besetzt: Jeder seiner Züge muss jetzt auf den Druck antworten"],
        "rook_semi": ["{piece} geht nach {to}, auf die halboffene Linie: Druck auf seinen Bauern, immer wieder",
            "Halboffene Linie auf {to} besetzt: Sein Bauer wird zum Ziel des Drucks"],
        "king_move": ["König nach {to}, weg von den offenen Linien, ohne den Kontakt zum Zentrum zu verlieren",
                      "Der König stellt sich auf {to} neu auf: erst Sicherheit, dann Angriff"],
        "retreat": ["{piece} zieht sich nach {to} zurück, weg vom Angriff, ohne die Zentrumsverteidigung aufzugeben",
                    "Nützlicher Rückzug auf {to}: Die Figur verlässt das Visier und bleibt im Plan"],
        "outpost": ["{piece} auf {to}, gestützter Vorposten: Er muss Zug und Material ausgeben, um ihn zu vertreiben",
                    "Vorposten auf {to}: Figur in seinem Lager installiert, schwer zu entfernen"],
        "move_attack": ["{piece} geht nach {to} und schafft eine Drohung, die er beantworten muss",
                        "{san} verbessert die Figur und stellt seiner Stellung schon eine Frage"],
        "move_defend": ["{piece} geht nach {to} und deckt den angegriffenen Punkt, ohne Initiative zu verlieren",
                        "{san} verteidigt durch Angriff: Der Schwachpunkt bleibt gedeckt und der Druck geht weiter"],
        "move_improve": ["{piece} geht nach {to}, wo sie mehr am Plan der Variante teilnimmt",
                         "{san} ordnet sich für den Plan neu: Eine aktive Figur ist mehr wert als stilles Material"],
        "p_attacks": "von dort greift sie {target} auf {square} an",
        "p_attacks_pawn": "von dort greift sie den Bauern auf {square} an",
        "p_tempo": "von dort greift sie {target} auf {square} an und er verbraucht einen Zug zur Verteidigung oder Flucht (Tempo: er verbraucht einen Zug zur Flucht)",
        "p_defends": "verteidigt {target} auf {square}, die unter Angriff war",
        "p_defends_pawn": "verteidigt den Bauern auf {square}, der unter Angriff war",
        "p_opens_file": "die {file}-Linie öffnet sich für die Schwerfiguren",
        "p_semi_file": "die {file}-Linie ist halboffen gegen seinen Bauern",
        "p_castle_behind": "König sicher und der Turm hinter dem {file}-Bauern, bereit für die Öffnung der Linie",
        "p_opens_diag": "die Diagonale dahinter öffnet sich für deine Figuren",
        "p_controls": "Zentrumsfeld {square} besetzt, das er wollte",
        "p_king_near": "landet nahe seinem König, wo jede Drohung mehr wiegt",
        "p_removes_defender": "entfernt den Verteidiger von {square}",
        "p_material": "das Materialgleichgewicht kippt zurück zu deinen Gunsten, ohne den Angriff zu bremsen",
        "p_material_partial": "gewinnt einen Teil des Materials zurück und liegt weiter zurück — die Kompensation ist {comp}",
        "p_comp_dev": "der Entwicklungsvorsprung",
        "p_comp_king": "sein König noch im Zentrum",
        "p_comp_semi": "die halboffene Linie für die Schwerfiguren",
        "p_comp_open": "die offene Linie für die Schwerfiguren",
        "p_comp_initiative": "die Initiative",
        "p_wedge": "der vorgeschobene Bauer wird ein Keil in seiner Stellung",
        "p_space": "gewinnt Raum und nimmt seinen Figuren Felder",
        "p_join": "kommt mit Ziel Zentrum und Schwachpunkt ins Spiel",
        "p_aim": "mit Ziel Zentrum und sein Schwachpunkt",
        "why_king_center": "solange sein König noch im Zentrum steht, ist jede offene Linie einen Zug wert",
        "why_before_castle": "jetzt, bevor er rochiert und die Linien schließt",
        "why_material_down": "so wird das investierte Material zu Initiative",
        "why_dev_lead": "weil deine Figuren schon im Spiel sind und seine nicht",
        "why_center_opening": "bevor er das Zentrum schließt und deine Figuren aussperrt",
        "why_next": "und bereitet {next_san} vor, den nächsten Schritt der Linie",
        "why_variant": "hier wird die Linie zu {variant}: {idea}",
        "why_plan": "im Plan von {variant} ist dies der Zug, der den Druck hält",
        "why_weak": "sein Schwachpunkt verteidigt sich nicht selbst",
        "why_race": "jeder Entwicklungszug zählt jetzt doppelt",
        "why_window": "das Fenster schließt sich, wenn er entwickelt ist",
}
NOTE_T["hi"] = {
        "mate": ["{to} पर शहमात: जाल बंद होता है और उसके राजा के पास भागने का खाना नहीं",
                 "{san} मात है: लाइन का जाल यहीं बंद होता है"],
        "castle": ["कैसल: आपका राजा केंद्र की लाइनें छोड़ता है और रूख {file} फ़ाइल पर आता है",
                   "केंद्र खुलने से पहले अभी कैसल करें: राजा सुरक्षित और रूख {file} फ़ाइल के लिए तैयार"],
        "castle_sac": ["कैसल {hanging} का बलिदान देता है: वह पेश की सामग्री लेता है, लेकिन रूख {file} फ़ाइल पर आता है और हमला समय पाता है",
            "यहाँ कैसल ही बलिदान है: {hanging} पेश रहता है, और बदले में आपका रूख और रानी उसके राजा के विरुद्ध हमले में आते हैं"],
        "sacrifice_king": ["{to} पर {piece} का बलिदान: उसका राजा लेने पर मजबूर होता है और बिना कैसल केंद्र में खुला रहता है",
                           "{piece} {to} पर खुद को देता है: अगर राजा ले, तो वह कैसल खोता है और खुलती लाइनों का निशाना बनता है"],
        "sacrifice": ["{to} पर {piece} का बलिदान: लाइनें खोलने और हमले का समय पाने के लिए सामग्री पेश रहती है",
                      "{piece} बलिदान के रूप में {to} पर आता है: भरपाई पहल है, तुरंत सामग्री नहीं"],
        "promotion": ["{to} पर पदोन्नति: प्यादा मज़बूत मोहरा बनता है और स्थिति का मालिक बदलता है",
                      "प्यादा {to} तक पहुँचकर पदोन्नत होता है: दौड़ आपके पक्ष में खत्म होती है"],
        "capture_check": ["शह के साथ {to} पर {captured} लेता है: वह शह का जवाब देता है और बचाव की चाल खोता है",
                          "{san} शह के साथ लेकर तुरंत उसका जवाब मजबूर करता है"],
        "capture_recover": ["{to} पर {captured} लेकर पहल खोए बिना पेश की सामग्री वापस पाता है",
                            "{to} पर वापस पाता है: गैम्बिट की सामग्री लौटती है और आपके मोहरे सक्रिय रहते हैं"],
        "capture_partial": ["{to} पर {captured} लेकर पहल खोए बिना सामग्री का कुछ हिस्सा वापस पाता है",
            "{to} पर कुछ हिस्सा वापस पाता है: अभी सामग्री कम है, और भरपाई खेल में बनी है"],
        "capture_open": ["पीछे के मोहरों के लिए लाइन खोलते हुए {to} पर {captured} लेता है",
                         "{to} पर लेना रुकावट हटाकर योजना की लाइन खोलता है"],
        "capture_center": ["{to} पर {captured} लेकर केंद्र रखता है: यही जगह गैम्बिट ने खरीदी है",
                           "केंद्र में {to} पर लेना: उस प्यादे के बिना वह बीच के लिए नहीं लड़ता"],
        "capture_deflect": ["उसके कमज़ोर बिंदु का रक्षक हटाकर {to} पर {captured} लेता है",
                            "{to} पर लेना उसके महत्वपूर्ण खाने के रक्षक को हटाता है"],
        "capture": ["{to} पर {captured} लेता है",
                    "{san} {captured} लेकर स्थिति का संतुलन बदलता है"],
        "check": ["{piece} {to} पर शह देकर उसका जवाब मजबूर करता है और पहल की एक चाल पाता है",
                  "{to} पर शह: जब आप हमला बनाते हैं, वह चाल बचाव में खर्च करता है"],
        "develop_pin": ["उसके रक्षक को बाँधते हुए {piece} को {to} पर विकसित करता है: पीछे का खुलासा किए बिना वह हट नहीं सकता",
                        "{piece} बंधन के साथ {to} पर आता है: रक्षक उस बिंदु से बँधा है जिसकी वह रक्षा करता है"],
        "develop": ["केंद्र में निशाने के साथ खेल में आते हुए {piece} को {to} पर विकसित करता है",
                    "{piece} {to} पर बाहर आता है: दबाव के साथ विकास, सिर्फ़ घर छोड़ना नहीं"],
        "pawn_offer": ["{to} पर प्यादा पेश करता है: अगर वह ले, तो लाइन खुलती है और केंद्र का रक्षक हटता है",
                       "{to} पर पेश प्यादा गैम्बिट की कीमत है: खुली लाइनें और तेज़ विकास"],
        "pawn_center": ["{to} पर केंद्र में प्यादा: जगह, खुली लाइनें और बीच आपके पक्ष में लड़ा गया",
                        "उसके स्थिति बंद करने से पहले {to} पर केंद्र लेता है"],
        "pawn_break": ["{to} पर तोड़: प्यादा उसकी शृंखला को चुनौती देकर आपके मोहरों के लिए केंद्र खोलता है",
                       "प्यादा {to} पर जाकर उस ढाँचे को तोड़ता है जो आपके हमले को रोकता था"],
        "pawn_shield": ["{to} पर प्यादा उसका हमले का खाना बंद करके आपके राजा की ओर की रक्षा करता है",
                        "{to} पर रोकथाम: उसकी छलांग हटाती है और आपके राजा को ढका रखती है"],
        "pawn_advance": ["प्यादा जगह पाकर और मोहरों के रास्ते खोलकर {to} पर आगे बढ़ता है",
                         "{to} पर बढ़त: केंद्र में अधिक जगह और उसके लिए एक खाना कम"],
        "queen_center": ["रानी {to} पर, खेल के बीच में: वहाँ से वह केंद्र पर दबाव डालती है और दोनों ओर देखती है",
                         "रानी को {to} पर केंद्रित करके एक चाल में हमला और बचाव जोड़ता है"],
        "rook_file": ["{piece} खुली फ़ाइल पर {to} जाता है: उसके कमज़ोर बिंदु पर दबाव पर दबाव",
                      "{to} पर खुली फ़ाइल ली गई: अब उसकी हर चाल को दबाव का जवाब देना होगा"],
        "rook_semi": ["{piece} अर्ध-खुली फ़ाइल पर {to} जाता है: उसके प्यादे पर बार-बार दबाव",
            "{to} पर अर्ध-खुली फ़ाइल ली गई: उसका प्यादा दबाव का निशाना बनता है"],
        "king_move": ["राजा केंद्र से संपर्क खोए बिना खुली लाइनें छोड़कर {to} जाता है",
                      "राजा {to} पर फिर बैठता है: पहले सुरक्षा, फिर हमला"],
        "retreat": ["{piece} केंद्र की रक्षा छोड़े बिना हमले से हटकर {to} लौटता है",
                    "{to} पर उपयोगी वापसी: मोहरा निशाने से हटकर योजना में भाग लेता रहता है"],
        "outpost": ["{to} पर {piece}, समर्थित चौकी: उसे भगाने के लिए चाल और सामग्री खर्च करनी होगी",
                    "{to} पर चौकी: उसके खेमे में लगाया मोहरा, हटाना कठिन"],
        "move_attack": ["{piece} ऐसी धमकी बनाकर {to} जाता है जिसका उसे जवाब देना होगा",
                        "{san} मोहरे को सुधारकर उसकी स्थिति से पहले ही सवाल पूछता है"],
        "move_defend": ["पहल खोए बिना हमले वाले बिंदु को ढककर {piece} {to} जाता है",
                        "{san} हमला करके बचाव करता है: कमज़ोर बिंदु ढका रहता है और दबाव जारी रहता है"],
        "move_improve": ["{piece} {to} जाता है, जहाँ वह प्रकार की योजना में अधिक भाग लेता है",
                         "{san} योजना के लिए फिर व्यवस्थित होता है: सक्रिय मोहरा रुकी सामग्री से अधिक मूल्यवान है"],
        "p_attacks": "वहाँ से {square} पर {target} पर हमला करता है",
        "p_attacks_pawn": "वहाँ से {square} पर प्यादे पर हमला करता है",
        "p_tempo": "वहाँ से {square} पर {target} पर हमला करता है और वह बचाव या भागने में चाल खर्च करता है (टेम्पो: वह भागने में चाल खर्च करे)",
        "p_defends": "{square} पर {target} की रक्षा करता है, जो हमले में था",
        "p_defends_pawn": "{square} पर प्यादे की रक्षा करता है, जो हमले में था",
        "p_opens_file": "{file} फ़ाइल भारी मोहरों के लिए खुलती है",
        "p_semi_file": "{file} फ़ाइल उसके प्यादे के विरुद्ध अर्ध-खुली है",
        "p_castle_behind": "राजा सुरक्षित और रूख {file} प्यादे के पीछे, फ़ाइल खुलने पर तैयार",
        "p_opens_diag": "पीछे का विकर्ण आपके मोहरों के लिए खुलता है",
        "p_controls": "केंद्रीय खाना {square} लिया गया, जो वह चाहता था",
        "p_king_near": "उसके राजा के पास पहुँचता है, जहाँ हर धमकी अधिक भारी होती है",
        "p_removes_defender": "{square} का रक्षक हटाता है",
        "p_material": "हमला रोके बिना सामग्री संतुलन आपके पक्ष में लौटता है",
        "p_material_partial": "सामग्री का कुछ हिस्सा वापस पाता है और फिर भी सामग्री में पीछे है — भरपाई {comp} है",
        "p_comp_dev": "विकास में बढ़त",
        "p_comp_king": "उसका राजा अभी केंद्र में",
        "p_comp_semi": "भारी मोहरों के लिए अर्ध-खुली फ़ाइल",
        "p_comp_open": "भारी मोहरों के लिए खुली फ़ाइल",
        "p_comp_initiative": "पहल",
        "p_wedge": "आगे बढ़ा प्यादा उसकी स्थिति में कील बनता है",
        "p_space": "जगह पाकर उसके मोहरों से खाने छीनता है",
        "p_join": "केंद्र और कमज़ोर बिंदु पर निशाना लगाकर खेल में आता है",
        "p_aim": "केंद्र और उसके कमज़ोर बिंदु पर निशाना लगाकर",
        "why_king_center": "जब उसका राजा अभी केंद्र में है, हर खुली लाइन एक चाल के बराबर है",
        "why_before_castle": "अभी, उसके कैसल करके लाइनें बंद करने से पहले",
        "why_material_down": "इसी तरह लगाई सामग्री पहल बनती है",
        "why_dev_lead": "इसका लाभ उठाकर कि आपके मोहरे पहले से खेल में हैं और उसके नहीं",
        "why_center_opening": "उसके केंद्र बंद करके आपके मोहरे रोकने से पहले",
        "why_next": "और {next_san} तैयार करता है, लाइन का अगला कदम",
        "why_variant": "यहीं लाइन {variant} बनती है: {idea}",
        "why_plan": "{variant} की योजना में यही चाल दबाव बनाए रखती है",
        "why_weak": "उसका कमज़ोर बिंदु खुद नहीं बचता",
        "why_race": "अभी का हर विकास चाल बाद में दोगुनी कीमत रखती है",
        "why_window": "वह विकास पूरा कर ले तो मौका बंद हो जाएगा",
}

REPLY_T = {
 "pt": {
  "accept_gambit": ["Ele aceita o gambito e fica com o peão oferecido: a compensação é desenvolvimento e linhas abertas, não recuperar já",
                    "Ele aceita o gambito e abre linha para você: material dele, iniciativa sua"],
  "recapture": ["Ele recaptura {target} em {square} e não deixa você ficar com o material da troca",
                "Ele toma de volta em {square}: a troca não rende material, rende posição"],
  "recapture_pawn": ["Ele recaptura o peão em {square} e fecha a linha que você queria abrir",
                     "Ele toma de volta em {square}: o centro volta a ficar disputado"],
  "sacrifice_accepted": ["Ele aceita o sacrifício e fica com {target} em {square}: agora seu ataque precisa aparecer já",
                         "Ele pega o material do sacrifício em {square}: a compensação tem que vir em ameaças, não em espera"],
  "capture_check": ["Ele captura {target} em {square} com xeque e empurra seu rei para longe do centro",
                    "Captura com xeque em {square}: ele ganha um lance e desorganiza sua defesa"],
  "capture_pawn": ["Ele captura seu peão em {square} e fica com material por enquanto: sua compensação é a linha que abre",
                   "Ele toma o peão em {square} para travar seu centro antes que ele abra"],
  "capture_piece": ["Ele captura {target} em {square} para tirar a peça que sustentava seu plano",
                    "Ele toma {target} em {square}: sem ela, seu ataque precisa de outra linha"],
  "check": ["Ele dá xeque para empurrar seu rei e ganhar um lance de respiro",
            "Xeque dele: ele quer tempo para desenvolver enquanto você se defende"],
  "castle": ["Ele roca para tirar o rei do centro e ligar as torres: seu ataque precisa mudar de alvo",
             "Ele roca e fecha as linhas do centro: a pressão agora é no lado do rei"],
  "attack_undef": ["Ele ataca {target} em {square}, sem defensor: proteja ou contra-ataque com ameaça maior",
                   "Ele mira {target} em {square} sem defesa: é a ameaça que sua próxima jogada responde"],
  "attack_def": ["Ele ataca {target} em {square}, mas está defendido: ele quer prender seu defensor",
                 "Ele pressiona {target} em {square} mesmo defendido, para amarrar suas peças"],
  "develop": ["Ele desenvolve {piece} para {to} para defender o ponto fraco e disputar o centro",
              "Ele traz {piece} para {to}: desenvolvimento dele é o relógio do seu ataque"],
  "center": ["Ele ocupa o centro para não ficar apertado e fechar suas linhas",
             "Ele joga no centro para travar o jogo antes que suas peças entrem"],
  "pawn_break": ["Ele avança o peão para {to} desafiando seu centro e abrindo linha para as peças dele",
                 "Ruptura dele em {to}: ele quer abrir o centro nos termos dele"],
  "pawn_shield": ["Ele avança o peão para {to} protegendo o lado do rei e tirando sua casa de ataque",
                  "Ele fecha a casa em {to}: profilaxia contra o salto que você preparava"],
  "pawn": ["Ele avança o peão para {to} ganhando espaço e abrindo caminho para desenvolver",
           "Peão dele em {to}: espaço e uma linha a mais para as peças dele"],
  "retreat": ["Ele recua {piece} para {to}, saindo do seu ataque sem perder a defesa",
              "Ele tira {piece} da mira em {to}: seu tempo de ataque precisa de novo alvo"],
  "king": ["Ele move o rei para {to} procurando segurança longe das linhas abertas",
           "Rei dele em {to}: ele foge do centro antes que a linha abra"],
  "queen_out": ["Ele traz a dama para {to} cedo: ela pressiona, mas também vira alvo de tempos",
                "Dama dele em {to} no meio do jogo: cada ataque seu a ela ganha um lance"],
  "move": ["Ele reorganiza {piece} para {to} defendendo o ponto fraco do plano dele",
           "Ele melhora {piece} em {to} para segurar o centro e o rei ao mesmo tempo"],
  "r_counter": "você já ataca {target} em {square} com {piece} em {from_square}",
  "r_defends": "ele cobre {target} em {square}, que você atacava",
  "r_signal": "é o sinal desta linha: a partir daqui o plano é o de {variant}",
  "r_response": "sua resposta da linha, {next_san}, mantém o plano sem devolver a iniciativa",
  "r_compensation": "sua compensação segue sendo desenvolvimento, linhas abertas e o rei dele no caminho",
 },
 "en": {
  "accept_gambit": ["He accepts the gambit and keeps the offered pawn: the compensation is development and open lines, not winning it back at once",
                    "He takes the offered pawn and opens a line for you: his material, your initiative"],
  "recapture": ["He recaptures {target} on {square} and does not let you keep the exchange material",
                "He takes back on {square}: the trade yields position, not material"],
  "recapture_pawn": ["He recaptures the pawn on {square} and closes the line you wanted to open",
                     "He takes back on {square}: the centre is contested again"],
  "sacrifice_accepted": ["He accepts the sacrifice and keeps {target} on {square}: now your attack has to appear at once",
                         "He takes the sacrifice material on {square}: compensation must come as threats, not waiting"],
  "capture_check": ["He captures {target} on {square} with check and pushes your king away from the centre",
                    "Capture with check on {square}: he gains a move and disorganises your defence"],
  "capture_pawn": ["He captures your pawn on {square} and keeps material for now: your compensation is the line that opens",
                   "He takes the pawn on {square} to lock your centre before it opens"],
  "capture_piece": ["He captures {target} on {square} to remove the piece that sustained your plan",
                    "He takes {target} on {square}: without it, your attack needs another line"],
  "check": ["He gives check to push your king and gain a breathing move",
            "His check: he wants time to develop while you defend"],
  "castle": ["He castles to take the king out of the centre and connect the rooks: your attack must change target",
             "He castles and closes the central lines: pressure now goes to the king's side"],
  "attack_undef": ["He attacks {target} on {square}, undefended: protect it or counterattack with a bigger threat",
                   "He aims at {target} on {square} with no defender: that is the threat your next move answers"],
  "attack_def": ["He attacks {target} on {square}, but it is defended: he wants to tie down your defender",
                 "He pressures {target} on {square} even though defended, to bind your pieces"],
  "develop": ["He develops {piece} to {to} to defend the weak point and fight for the centre",
              "He brings {piece} to {to}: his development is the clock on your attack"],
  "center": ["He takes the centre so as not to be cramped and to close your lines",
             "He plays in the centre to lock the game before your pieces come in"],
  "pawn_break": ["He advances the pawn to {to} challenging your centre and opening a line for his pieces",
                 "His break on {to}: he wants to open the centre on his terms"],
  "pawn_shield": ["He advances the pawn to {to} shielding his king's side and taking away your attacking square",
                  "He closes the square on {to}: prophylaxis against the jump you were preparing"],
  "pawn": ["He advances the pawn to {to} gaining space and opening a path to develop",
           "His pawn on {to}: space and one more line for his pieces"],
  "retreat": ["He retreats {piece} to {to}, leaving your attack without dropping the defence",
              "He takes {piece} out of aim on {to}: your attacking tempo needs a new target"],
  "king": ["He moves the king to {to} looking for safety away from the open lines",
           "His king on {to}: he flees the centre before the line opens"],
  "queen_out": ["He brings the queen to {to} early: she pressures, but also becomes a tempo target",
                "His queen on {to} in mid-game: every attack of yours on her gains a move"],
  "move": ["He reorganises {piece} to {to} defending his plan's weak point",
           "He improves {piece} on {to} to hold centre and king at the same time"],
  "r_counter": "you already attack {target} on {square} with {piece} on {from_square}",
  "r_defends": "he covers {target} on {square}, which you were attacking",
  "r_signal": "this is the line's sign: from here the plan is {variant}'s",
  "r_response": "your line reply, {next_san}, keeps the plan without giving the initiative back",
  "r_compensation": "your compensation remains development, open lines and his king in the way",
 },
}
REPLY_T["es"] = {
  "accept_gambit": ["Acepta el gambito y se queda con el peón ofrecido: la compensación es desarrollo y líneas abiertas, no recuperarlo ya"],
  "recapture": ["Recaptura {target} en {square} y no te deja quedarte con el material del cambio"],
  "recapture_pawn": ["Recaptura el peón en {square} y cierra la línea que querías abrir"],
  "sacrifice_accepted": ["Acepta el sacrificio y se queda con {target} en {square}: ahora tu ataque debe aparecer ya"],
  "capture_check": ["Captura {target} en {square} con jaque y empuja tu rey lejos del centro"],
  "capture_pawn": ["Captura tu peón en {square} y se queda con material por ahora: tu compensación es la línea que se abre"],
  "capture_piece": ["Captura {target} en {square} para quitar la pieza que sostenía tu plan"],
  "check": ["Da jaque para empujar tu rey y ganar una jugada de respiro"],
  "castle": ["Enroca para sacar el rey del centro y unir las torres: tu ataque debe cambiar de objetivo"],
  "attack_undef": ["Ataca {target} en {square}, sin defensor: protégelo o contraataca con una amenaza mayor"],
  "attack_def": ["Ataca {target} en {square}, pero está defendido: quiere atar a tu defensor"],
  "develop": ["Desarrolla {piece} a {to} para defender el punto débil y disputar el centro"],
  "center": ["Ocupa el centro para no quedar apretado y cerrar tus líneas"],
  "pawn_break": ["Avanza el peón a {to} desafiando tu centro y abriendo línea a sus piezas"],
  "pawn_shield": ["Avanza el peón a {to} protegiendo el lado de su rey y quitando tu casilla de ataque"],
  "pawn": ["Avanza el peón a {to} ganando espacio y abriendo camino para desarrollar"],
  "retreat": ["Retrocede {piece} a {to}, saliendo de tu ataque sin perder la defensa"],
  "king": ["Mueve el rey a {to} buscando seguridad lejos de las líneas abiertas"],
  "queen_out": ["Trae la dama a {to} pronto: presiona, pero también se vuelve objetivo de tiempos"],
  "move": ["Reorganiza {piece} a {to} defendiendo el punto débil de su plan"],
  "r_counter": "ya atacas {target} en {square} con {piece} en {from_square}",
  "r_defends": "cubre {target} en {square}, que tú atacabas",
  "r_signal": "es la señal de esta línea: desde aquí el plan es el de {variant}",
  "r_response": "tu respuesta de la línea, {next_san}, mantiene el plan sin devolver la iniciativa",
  "r_compensation": "tu compensación sigue siendo desarrollo, líneas abiertas y su rey en el camino",
}
REPLY_T["fr"] = {
  "accept_gambit": ["Il accepte le gambit et garde le pion offert : la compensation est le développement et les lignes ouvertes, pas le récupérer aussitôt"],
  "recapture": ["Il reprend {target} en {square} et ne te laisse pas garder le matériel de l'échange"],
  "recapture_pawn": ["Il reprend le pion en {square} et ferme la ligne que tu voulais ouvrir"],
  "sacrifice_accepted": ["Il accepte le sacrifice et garde {target} en {square} : maintenant ton attaque doit apparaître aussitôt"],
  "capture_check": ["Il capture {target} en {square} avec échec et pousse ton roi loin du centre"],
  "capture_pawn": ["Il capture ton pion en {square} et garde du matériel pour l'instant : ta compensation est la ligne qui s'ouvre"],
  "capture_piece": ["Il capture {target} en {square} pour enlever la pièce qui soutenait ton plan"],
  "check": ["Il donne échec pour pousser ton roi et gagner un coup de répit"],
  "castle": ["Il roque pour sortir le roi du centre et lier les tours : ton attaque doit changer de cible"],
  "attack_undef": ["Il attaque {target} en {square}, sans défenseur : protège ou contre-attaque avec une menace plus grande"],
  "attack_def": ["Il attaque {target} en {square}, mais c'est défendu : il veut lier ton défenseur"],
  "develop": ["Il développe {piece} en {to} pour défendre le point faible et disputer le centre"],
  "center": ["Il occupe le centre pour ne pas être à l'étroit et fermer tes lignes"],
  "pawn_break": ["Il avance le pion en {to} en défiant ton centre et en ouvrant une ligne à ses pièces"],
  "pawn_shield": ["Il avance le pion en {to} en protégeant le côté de son roi et en enlevant ta case d'attaque"],
  "pawn": ["Il avance le pion en {to} en gagnant de l'espace et en ouvrant le chemin pour développer"],
  "retreat": ["Il recule {piece} en {to}, quittant ton attaque sans perdre la défense"],
  "king": ["Il déplace le roi en {to} en cherchant la sécurité loin des lignes ouvertes"],
  "queen_out": ["Il amène la dame en {to} tôt : elle presse, mais devient aussi une cible de temps"],
  "move": ["Il réorganise {piece} en {to} en défendant le point faible de son plan"],
  "r_counter": "tu attaques déjà {target} en {square} avec {piece} en {from_square}",
  "r_defends": "il couvre {target} en {square}, que tu attaquais",
  "r_signal": "c'est le signe de cette ligne : à partir d'ici le plan est celui de {variant}",
  "r_response": "ta réponse de la ligne, {next_san}, maintient le plan sans rendre l'initiative",
  "r_compensation": "ta compensation reste le développement, les lignes ouvertes et son roi sur le chemin",
}
REPLY_T["ru"] = {
  "accept_gambit": ["Он принимает гамбит и сохраняет предложенную пешку: компенсация — развитие и открытые линии, а не немедленный возврат"],
  "recapture": ["Он отыгрывает {target} на {square} и не даёт вам сохранить материал размена"],
  "recapture_pawn": ["Он отыгрывает пешку на {square} и закрывает линию, которую вы хотели открыть"],
  "sacrifice_accepted": ["Он принимает жертву и сохраняет {target} на {square}: теперь ваша атака должна появиться сразу"],
  "capture_check": ["Он берёт {target} на {square} с шахом и оттесняет вашего короля от центра"],
  "capture_pawn": ["Он берёт вашу пешку на {square} и пока сохраняет материал: ваша компенсация — открывающаяся линия"],
  "capture_piece": ["Он берёт {target} на {square}, чтобы убрать фигуру, державшую ваш план"],
  "check": ["Он даёт шах, чтобы оттеснить вашего короля и выиграть ход передышки"],
  "castle": ["Он рокирует, чтобы увести короля из центра и соединить ладьи: вашей атаке нужна новая цель"],
  "attack_undef": ["Он атакует {target} на {square}, без защитника: защитите или контратакуйте большей угрозой"],
  "attack_def": ["Он атакует {target} на {square}, но она защищена: он хочет связать вашего защитника"],
  "develop": ["Он развивает {piece} на {to}, чтобы защитить слабый пункт и спорить за центр"],
  "center": ["Он занимает центр, чтобы не быть стеснённым и закрыть ваши линии"],
  "pawn_break": ["Он идёт пешкой на {to}, бросая вызов вашему центру и открывая линию своим фигурам"],
  "pawn_shield": ["Он идёт пешкой на {to}, прикрывая сторону своего короля и убирая ваше поле атаки"],
  "pawn": ["Он идёт пешкой на {to}, выигрывая пространство и открывая путь развитию"],
  "retreat": ["Он отводит {piece} на {to}, уходя из-под вашей атаки и не теряя защиты"],
  "king": ["Он уводит короля на {to} в поисках безопасности вдали от открытых линий"],
  "queen_out": ["Он рано выводит ферзя на {to}: он давит, но и становится целью темпов"],
  "move": ["Он переставляет {piece} на {to}, защищая слабый пункт своего плана"],
  "r_counter": "вы уже атакуете {target} на {square} фигурой {piece} с {from_square}",
  "r_defends": "он прикрывает {target} на {square}, которую вы атаковали",
  "r_signal": "это признак этой линии: отсюда план — как в варианте {variant}",
  "r_response": "ваш ответ по линии, {next_san}, держит план, не отдавая инициативу",
  "r_compensation": "ваша компенсация по-прежнему развитие, открытые линии и его король на пути",
}
REPLY_T["de"] = {
  "accept_gambit": ["Er nimmt das Gambit an und behält den angebotenen Bauern: Die Kompensation ist Entwicklung und offene Linien, nicht sofortiges Zurückgewinnen"],
  "recapture": ["Er schlägt {target} auf {square} zurück und lässt dich das Tauschmaterial nicht behalten"],
  "recapture_pawn": ["Er schlägt den Bauern auf {square} zurück und schließt die Linie, die du öffnen wolltest"],
  "sacrifice_accepted": ["Er nimmt das Opfer an und behält {target} auf {square}: Jetzt muss dein Angriff sofort erscheinen"],
  "capture_check": ["Er schlägt {target} auf {square} mit Schach und drängt deinen König vom Zentrum weg"],
  "capture_pawn": ["Er schlägt deinen Bauern auf {square} und behält vorerst Material: Deine Kompensation ist die sich öffnende Linie"],
  "capture_piece": ["Er schlägt {target} auf {square}, um die Figur zu entfernen, die deinen Plan trug"],
  "check": ["Er gibt Schach, um deinen König zu drängen und einen Atemzug zu gewinnen"],
  "castle": ["Er rochiert, um den König aus dem Zentrum zu bringen und die Türme zu verbinden: Dein Angriff braucht ein neues Ziel"],
  "attack_undef": ["Er greift {target} auf {square} an, ohne Verteidiger: Schütze sie oder kontere mit größerer Drohung"],
  "attack_def": ["Er greift {target} auf {square} an, aber sie ist verteidigt: Er will deinen Verteidiger binden"],
  "develop": ["Er entwickelt {piece} nach {to}, um den Schwachpunkt zu verteidigen und ums Zentrum zu kämpfen"],
  "center": ["Er besetzt das Zentrum, um nicht eingeengt zu sein und deine Linien zu schließen"],
  "pawn_break": ["Er geht mit dem Bauern nach {to}, fordert dein Zentrum heraus und öffnet eine Linie für seine Figuren"],
  "pawn_shield": ["Er geht mit dem Bauern nach {to}, schirmt die Seite seines Königs ab und nimmt dein Angriffsfeld"],
  "pawn": ["Er geht mit dem Bauern nach {to}, gewinnt Raum und öffnet den Weg zur Entwicklung"],
  "retreat": ["Er zieht {piece} nach {to} zurück, weg von deinem Angriff, ohne die Verteidigung zu verlieren"],
  "king": ["Er zieht den König nach {to} auf der Suche nach Sicherheit fern der offenen Linien"],
  "queen_out": ["Er bringt die Dame früh nach {to}: Sie drückt, wird aber auch Tempoziel"],
  "move": ["Er ordnet {piece} nach {to} neu und verteidigt den Schwachpunkt seines Plans"],
  "r_counter": "du greifst {target} auf {square} schon mit {piece} von {from_square} an",
  "r_defends": "er deckt {target} auf {square}, die du angegriffen hast",
  "r_signal": "das ist das Zeichen dieser Linie: Von hier ist der Plan der von {variant}",
  "r_response": "deine Antwort der Linie, {next_san}, hält den Plan, ohne die Initiative zurückzugeben",
  "r_compensation": "deine Kompensation bleibt Entwicklung, offene Linien und sein König im Weg",
}
REPLY_T["hi"] = {
  "accept_gambit": ["वह गैम्बिट स्वीकार करके पेश प्यादा रखता है: भरपाई विकास और खुली लाइनें हैं, तुरंत वापस लेना नहीं"],
  "recapture": ["वह {square} पर {target} वापस लेकर आपको बदले की सामग्री नहीं रखने देता"],
  "recapture_pawn": ["वह {square} पर प्यादा वापस लेकर वह लाइन बंद करता है जो आप खोलना चाहते थे"],
  "sacrifice_accepted": ["वह बलिदान स्वीकार करके {square} पर {target} रखता है: अब आपका हमला तुरंत दिखना चाहिए"],
  "capture_check": ["वह शह के साथ {square} पर {target} लेकर आपके राजा को केंद्र से दूर धकेलता है"],
  "capture_pawn": ["वह {square} पर आपका प्यादा लेकर अभी सामग्री रखता है: आपकी भरपाई खुलती लाइन है"],
  "capture_piece": ["वह आपकी योजना संभालने वाला मोहरा हटाने के लिए {square} पर {target} लेता है"],
  "check": ["वह आपके राजा को धकेलने और साँस की चाल पाने के लिए शह देता है"],
  "castle": ["वह राजा को केंद्र से निकालने और रूख जोड़ने के लिए कैसल करता है: आपके हमले को नया निशाना चाहिए"],
  "attack_undef": ["वह बिना रक्षक {square} पर {target} पर हमला करता है: रक्षा करें या बड़ी धमकी से जवाबी हमला करें"],
  "attack_def": ["वह {square} पर {target} पर हमला करता है, लेकिन वह सुरक्षित है: वह आपके रक्षक को बाँधना चाहता है"],
  "develop": ["वह कमज़ोर बिंदु की रक्षा और केंद्र की लड़ाई के लिए {piece} को {to} पर विकसित करता है"],
  "center": ["वह तंग न होने और आपकी लाइनें बंद करने के लिए केंद्र लेता है"],
  "pawn_break": ["वह आपके केंद्र को चुनौती देकर और अपने मोहरों के लिए लाइन खोलकर प्यादा {to} ले जाता है"],
  "pawn_shield": ["वह अपने राजा की ओर की रक्षा करके और आपका हमले का खाना हटाकर प्यादा {to} ले जाता है"],
  "pawn": ["वह जगह पाकर और विकास का रास्ता खोलकर प्यादा {to} ले जाता है"],
  "retreat": ["वह बचाव खोए बिना आपके हमले से हटकर {piece} को {to} लौटाता है"],
  "king": ["वह खुली लाइनों से दूर सुरक्षा खोजते हुए राजा को {to} ले जाता है"],
  "queen_out": ["वह रानी को जल्दी {to} लाता है: वह दबाव डालती है, लेकिन समय का निशाना भी बनती है"],
  "move": ["वह अपनी योजना के कमज़ोर बिंदु की रक्षा करके {piece} को {to} फिर व्यवस्थित करता है"],
  "r_counter": "आप {from_square} से {piece} द्वारा {square} पर {target} पर पहले से हमला करते हैं",
  "r_defends": "वह {square} पर {target} को ढकता है, जिस पर आप हमला कर रहे थे",
  "r_signal": "यह इस लाइन का संकेत है: यहाँ से योजना {variant} की है",
  "r_response": "लाइन का आपका जवाब, {next_san}, पहल लौटाए बिना योजना बनाए रखता है",
  "r_compensation": "आपकी भरपाई विकास, खुली लाइनें और रास्ते में उसका राजा ही रहती है",
}

HINT_T = {
 "pt": {
  "fact_attacked_def": ["Material seu está sob ataque, mas defendido; recuar sem criar ameaça entrega a iniciativa",
                        "Ele atacou material seu que tem defensor: a resposta boa cria ameaça em vez de só fugir"],
  "fact_attacked_undef": ["Material seu está sob ataque e sem defensor: esse é o problema imediato da posição",
                          "Há material seu atacado sem defesa; ignorar custa material de graça"],
  "fact_mate_threat": ["Há ameaça perto do seu rei, na esquina: gastar o lance atacando pode chegar tarde",
                       "A esquina do seu rei está na mira dele: a defesa vem antes do ataque"],
  "fact_material_down1": ["Você investiu material: a compensação é desenvolvimento e linhas abertas, não pressa em recuperar",
                          "Com material a menos, seu trunfo é tempo e linhas, não material"],
  "fact_material_down2": ["Você investiu material em dobro: só ameaças seguidas justificam o investimento",
                          "Material em dobro a menos pede iniciativa contínua; lance quieto devolve tudo"],
  "fact_material_up": ["Você está com material a mais: trocar sem criar fraqueza nele desperdiça a vantagem",
                       "Material a mais a seu favor: o plano é transformar em pressão, não devolver"],
  "fact_enemy_king_center": ["O rei dele ainda está no centro, com linhas prestes a abrir",
                             "Ele ainda não tirou o rei do meio: cada linha aberta pesa"],
  "fact_enemy_king_corner": ["O rei dele já está no canto, mas a cobertura tem casa fraca",
                             "Ele já se abrigou no canto; o alvo agora é a casa fraca da cobertura"],
  "fact_own_king_center": ["Seu rei ainda está no centro, com linhas abertas por perto",
                           "Você ainda não se abrigou: abrir o centro agora tem custo"],
  "fact_own_king_corner": ["Seu rei já está abrigado no canto: dá para atacar sem olhar para trás",
                           "Com seu rei no canto, o lance pode ser todo de ataque"],
  "fact_center_tension": ["Há tensão no centro, com material se atacando: quem resolver bem fica com as linhas",
                          "O centro está travado em tensão; a resolução decide quem abre o jogo"],
  "fact_center_ours": ["O centro é mais seu que dele: espaço e linhas estão a seu favor",
                       "Você controla mais o meio que ele: é hora de transformar em ameaça"],
  "fact_center_theirs": ["Ele controla mais o centro que você: sem desafiar, suas peças ficam apertadas",
                         "O meio é dele por enquanto; seu plano precisa disputar esse espaço"],
  "fact_dev_lead": ["Suas peças estão mais desenvolvidas que as dele ({own} contra {enemy} no jogo)",
                    "Você lidera o desenvolvimento ({own} contra {enemy}): essa vantagem some se não virar ameaça"],
  "fact_dev_lag": ["Ele desenvolveu mais que você ({enemy} contra {own} no jogo): lance perdido à toa aumenta o atraso",
                   "Você está atrás no desenvolvimento ({own} contra {enemy}): cada lance precisa entrar no jogo ou criar ameaça"],
  "fact_open_file": ["Há uma coluna aberta a seu favor, sem material bloqueando",
                     "Uma coluna já está aberta para pressão pesada"],
  "fact_weak_king": ["Há casa fraca ao lado do rei dele, já ao alcance da sua pressão",
                     "A cobertura do rei dele tem um ponto fraco atacável"],
  "fact_enemy_advanced": ["Material dele avançou demais para o seu campo e pode virar alvo",
                          "Ele tem material adiantado e exposto: alvo para ganhar tempo"],
  "fact_wedge": ["Seu material avançado é uma cunha na posição dele: apoie a cunha ou ela cai",
                 "Há uma cunha sua dentro da posição dele; ela vale enquanto tiver apoio"],
  "fact_last_accept": ["Ele acabou de aceitar o material oferecido e abriu linha para você",
                       "Ele pegou o que você ofereceu: a linha aberta é o pagamento"],
  "fact_last_check": ["Ele acabou de dar xeque e empurrar sua posição: a resposta precisa recuperar o ritmo",
                      "O xeque dele ganhou um lance; sua resposta decide se ele consolida"],
  "fact_last_capture": ["Ele acabou de capturar material seu: a posição pede resposta com ameaça, não lamento",
                        "Ele tomou material agora há pouco; a compensação está nas linhas que abriram"],
  "fact_last_develop": ["Ele acabou de desenvolver mais uma peça para defender o ponto fraco",
                        "Ele trouxe mais um defensor: o relógio do ataque está andando"],
  "fact_last_pawn": ["Ele acabou de avançar material no centro e disputar o meio",
                     "O avanço dele no centro muda quem controla as linhas"],
  "fact_space": ["Você tem mais espaço que ele: peças dele apertadas são alvo de pressão",
                 "Espaço a seu favor significa casas a menos para ele se defender"],
  "obj_mate": ["Há mate no ar: procure o fechamento da rede, sem dar casa de fuga",
               "A rede em volta do rei dele pode fechar agora; lance de espera solta a rede"],
  "obj_sacrifice": ["O lance da linha oferece material: confira o ataque e o desenvolvimento que vêm em troca",
                    "Material pode ser investido aqui se cada lance seguinte criar ameaça"],
  "obj_recover": ["O equilíbrio material pode mudar agora sem perder a iniciativa",
                  "Há material ao alcance de voltar, mas só vale se junto vier pressão"],
  "obj_open_line": ["Uma linha pode abrir contra a posição dele: quem abrir primeiro dita o ataque",
                    "Abrir linha agora vale mais que ganhar casa: a pressão entra por ela"],
  "obj_tempo": ["Uma ameaça agora faz ele gastar o lance respondendo, e você desenvolve de graça",
                "Ganhar tempo aqui é atacar algo que ele precisa defender ou fugir"],
  "obj_center": ["Quem ocupar o meio agora dita o ritmo do ataque; deixar para depois entrega o centro",
                 "O centro está em disputa e este é o lance de ficar com ele"],
  "obj_king_safety": ["Ele está pronto para abrir o centro; gastar o lance atacando deixa você no caminho das linhas que vão abrir",
                      "As linhas do centro vão abrir: ficar no meio delas custa mais que um lance de ataque"],
  "obj_development": ["Entrar no jogo com pressão vale mais que recuperar material já",
                      "Peça fora do jogo é material parado: o plano pede tudo em campo, mirando o ponto fraco"],
  "obj_prophylaxis": ["A ameaça dele tem prazo: fechar a casa do salto sem tirar o defensor mantém tudo defendido",
                      "Antes do ataque, feche a ameaça dele mantendo a esquina coberta"],
  "obj_deflect": ["O defensor do ponto fraco dele pode ser desviado: sem ele, o ponto cai",
                  "Tirar quem defende vale tanto quanto atacar o ponto direto"],
  "obj_break": ["A cadeia dele pode ser quebrada agora, abrindo o centro para suas peças",
                "Romper a estrutura dele muda quem tem as linhas abertas"],
  "obj_weak": ["O ponto fraco perto do rei dele é o alvo: pressão ali obriga defesa passiva",
               "Mirar a casa fraca dele força resposta e abre caminho para o resto"],
  "obj_defend": ["Defender criando ameaça mantém a iniciativa; defender recuando entrega o ritmo",
                 "A cobertura boa é a que também pergunta algo à posição dele"],
  "obj_regroup": ["Material sob ataque precisa de posto útil, sem abandonar a defesa nem perder o plano",
                  "Sair da mira mantendo pressão é melhor que fugir para casa morta"],
  "obj_promotion": ["A corrida está perto do fim: apoio agora decide quem promove primeiro",
                    "Material avançado perto de virar peça forte pede apoio, não desvio"],
  "obj_plan": ["Volte ao plano da linha: centro, linhas abertas e o ponto fraco perto do rei dele",
               "O plano segue o mesmo: pressão no centro e nas linhas, sem pressa material"],
 },
 "en": {
  "fact_attacked_def": ["Your material is under attack but defended; retreating without creating a threat hands over the initiative",
                        "He attacked your material that has a defender: the good reply creates a threat instead of just running"],
  "fact_attacked_undef": ["Your material is under attack and undefended: that is the position's immediate problem",
                          "Some of your material is attacked with no defence; ignoring it costs material for free"],
  "fact_mate_threat": ["There is a threat near your king, in the corner: spending the move attacking may come too late",
                       "Your king's corner is in his aim: defence comes before attack"],
  "fact_material_down1": ["You invested material: the compensation is development and open lines, not hurrying to win it back",
                          "Material down, your trump is time and lines, not material"],
  "fact_material_down2": ["You invested material twice over: only threat after threat justifies the investment",
                          "Material twice over down demands continuous initiative; a quiet move gives it all back"],
  "fact_material_up": ["You are up material: trading without creating a weakness in his camp wastes the advantage",
                       "Material in your favour: the plan is turning it into pressure, not giving it back"],
  "fact_enemy_king_center": ["His king is still in the centre, with lines about to open",
                             "He has not taken his king out of the middle yet: every open line weighs"],
  "fact_enemy_king_corner": ["His king is already in the corner, but the cover has a weak square",
                             "He has sheltered in the corner; the target now is the cover's weak square"],
  "fact_own_king_center": ["Your king is still in the centre, with open lines nearby",
                           "You have not sheltered yet: opening the centre now has a cost"],
  "fact_own_king_corner": ["Your king is already sheltered in the corner: you can attack without looking back",
                           "With your king in the corner, the move can be all attack"],
  "fact_center_tension": ["There is tension in the centre, with material attacking each other: whoever resolves it well keeps the lines",
                          "The centre is locked in tension; the resolution decides who opens the game"],
  "fact_center_ours": ["The centre is more yours than his: space and lines are in your favour",
                       "You control the middle more than he does: time to turn it into a threat"],
  "fact_center_theirs": ["He controls the centre more than you: without challenging, your pieces stay cramped",
                         "The middle is his for now; your plan must fight for that space"],
  "fact_dev_lead": ["Your pieces are more developed than his ({own} against {enemy} in play)",
                    "You lead development ({own} against {enemy}): that edge vanishes if it does not become a threat"],
  "fact_dev_lag": ["He has developed more than you ({enemy} against {own} in play): a wasted move grows the lag",
                   "You trail in development ({own} against {enemy}): every move must enter the game or create a threat"],
  "fact_open_file": ["There is an open file in your favour, with no material blocking it",
                     "A file is already open for heavy pressure"],
  "fact_weak_king": ["There is a weak square beside his king, already within reach of your pressure",
                     "His king's cover has an attackable weak point"],
  "fact_enemy_advanced": ["His material advanced too far into your camp and can become a target",
                          "He has advanced, exposed material: a target for gaining time"],
  "fact_wedge": ["Your advanced material is a wedge in his position: support the wedge or it falls",
                 "You have a wedge inside his position; it is worth while it has support"],
  "fact_last_accept": ["He just accepted the offered material and opened a line for you",
                       "He took what you offered: the open line is the payment"],
  "fact_last_check": ["He just gave check and pushed your position: the reply must recover the rhythm",
                      "His check gained a move; your reply decides whether he consolidates"],
  "fact_last_capture": ["He just captured your material: the position asks for a reply with threat, not lament",
                        "He took material a moment ago; compensation lies in the lines that opened"],
  "fact_last_develop": ["He just developed another piece to defend the weak point",
                        "He brought another defender: the attack's clock is ticking"],
  "fact_last_pawn": ["He just advanced material in the centre and fights for the middle",
                     "His central advance changes who controls the lines"],
  "fact_space": ["You have more space than he does: his cramped pieces are pressure targets",
                 "Space in your favour means fewer squares for him to defend with"],
  "obj_mate": ["Mate is in the air: look for closing the net, without giving an escape square",
               "The net around his king can close now; a waiting move loosens it"],
  "obj_sacrifice": ["The line's move offers material: check the attack and development that come in return",
                    "Material can be invested here if every following move creates a threat"],
  "obj_recover": ["The material balance can change now without losing the initiative",
                  "Material is within reach of coming back, but only worth it if pressure comes with it"],
  "obj_open_line": ["A line can open against his position: whoever opens first dictates the attack",
                    "Opening a line now is worth more than gaining a square: pressure enters through it"],
  "obj_tempo": ["A threat now makes him spend the move answering, and you develop for free",
                "Gaining time here means attacking something he must defend or run from"],
  "obj_center": ["Whoever takes the middle now dictates the attack's rhythm; leaving it for later gives the centre away",
                 "The centre is in dispute and this is the move to keep it"],
  "obj_king_safety": ["He is ready to open the centre; spending the move attacking leaves you in the path of the lines that will open",
                      "The central lines are about to open: staying in their middle costs more than an attacking move"],
  "obj_development": ["Joining the game with pressure is worth more than winning material back at once",
                      "A piece out of the game is idle material: the plan wants everything in play, aiming at the weak point"],
  "obj_prophylaxis": ["His threat has a deadline: closing the jump square without removing the defender keeps everything guarded",
                      "Before attacking, close his threat while keeping the corner covered"],
  "obj_deflect": ["The defender of his weak point can be deflected: without it, the point falls",
                  "Removing whoever defends is worth as much as attacking the point directly"],
  "obj_break": ["His chain can be broken now, opening the centre for your pieces",
                "Breaking his structure changes who has the open lines"],
  "obj_weak": ["The weak point near his king is the target: pressure there forces passive defence",
               "Aiming at his weak square forces a reply and opens the way for the rest"],
  "obj_defend": ["Defending while creating a threat keeps the initiative; defending by retreating gives away the rhythm",
                 "Good cover is cover that also asks his position a question"],
  "obj_regroup": ["Material under attack needs a useful post, without dropping the defence or losing the plan",
                  "Leaving the aim while keeping pressure beats running to a dead square"],
  "obj_promotion": ["The race is near its end: support now decides who promotes first",
                    "Advanced material close to becoming a strong piece asks for support, not a detour"],
  "obj_plan": ["Return to the line's plan: centre, open lines and the weak point near his king",
               "The plan stays the same: pressure in the centre and on the lines, without material hurry"],
 },
}
HINT_T["es"] = {
  "fact_attacked_def": ["Tu material está bajo ataque, pero defendido; retroceder sin crear amenaza entrega la iniciativa"],
  "fact_attacked_undef": ["Tu material está bajo ataque y sin defensor: ese es el problema inmediato de la posición"],
  "fact_mate_threat": ["Hay amenaza cerca de tu rey, en la esquina: gastar la jugada atacando puede llegar tarde"],
  "fact_material_down1": ["Invertiste material: la compensación es desarrollo y líneas abiertas, no prisa por recuperarlo"],
  "fact_material_down2": ["Invertiste material por partida doble: solo amenazas seguidas justifican la inversión"],
  "fact_material_up": ["Estás con material de más: cambiar sin crear debilidad en su campo desperdicia la ventaja"],
  "fact_enemy_king_center": ["Su rey aún está en el centro, con líneas a punto de abrirse"],
  "fact_enemy_king_corner": ["Su rey ya está en la esquina, pero la cobertura tiene casilla débil"],
  "fact_own_king_center": ["Tu rey aún está en el centro, con líneas abiertas cerca"],
  "fact_own_king_corner": ["Tu rey ya está abrigado en la esquina: puedes atacar sin mirar atrás"],
  "fact_center_tension": ["Hay tensión en el centro, con material atacándose: quien la resuelva bien se queda con las líneas"],
  "fact_center_ours": ["El centro es más tuyo que suyo: espacio y líneas están a tu favor"],
  "fact_center_theirs": ["Él controla más el centro que tú: sin desafiar, tus piezas quedan apretadas"],
  "fact_dev_lead": ["Tus piezas están más desarrolladas que las suyas ({own} contra {enemy} en juego)"],
  "fact_dev_lag": ["Él desarrolló más que tú ({enemy} contra {own} en juego): una jugada perdida aumenta el atraso"],
  "fact_open_file": ["Hay una columna abierta a tu favor, sin material bloqueándola"],
  "fact_weak_king": ["Hay casilla débil junto a su rey, ya al alcance de tu presión"],
  "fact_enemy_advanced": ["Su material avanzó demasiado a tu campo y puede volverse objetivo"],
  "fact_wedge": ["Tu material avanzado es una cuña en su posición: apoya la cuña o cae"],
  "fact_last_accept": ["Acaba de aceptar el material ofrecido y abrió línea para ti"],
  "fact_last_check": ["Acaba de dar jaque y empujar tu posición: la respuesta debe recuperar el ritmo"],
  "fact_last_capture": ["Acaba de capturar material tuyo: la posición pide respuesta con amenaza, no lamento"],
  "fact_last_develop": ["Acaba de desarrollar otra pieza para defender el punto débil"],
  "fact_last_pawn": ["Acaba de avanzar material en el centro y disputar el medio"],
  "fact_space": ["Tienes más espacio que él: sus piezas apretadas son objetivo de presión"],
  "obj_mate": ["Hay mate en el aire: busca cerrar la red, sin dar casilla de escape"],
  "obj_sacrifice": ["La jugada de la línea ofrece material: revisa el ataque y el desarrollo que vienen a cambio"],
  "obj_recover": ["El equilibrio material puede cambiar ahora sin perder la iniciativa"],
  "obj_open_line": ["Una línea puede abrirse contra su posición: quien abra primero dicta el ataque"],
  "obj_tempo": ["Una amenaza ahora lo hace gastar la jugada respondiendo, y tú desarrollas gratis"],
  "obj_center": ["Quien ocupe el medio ahora dicta el ritmo del ataque; dejarlo para después entrega el centro"],
  "obj_king_safety": ["Él está listo para abrir el centro; gastar la jugada atacando te deja en el camino de las líneas que se abrirán"],
  "obj_development": ["Entrar en juego con presión vale más que recuperar material ya"],
  "obj_prophylaxis": ["Su amenaza tiene plazo: cerrar la casilla del salto sin quitar al defensor mantiene todo defendido"],
  "obj_deflect": ["El defensor de su punto débil puede ser desviado: sin él, el punto cae"],
  "obj_break": ["Su cadena puede romperse ahora, abriendo el centro para tus piezas"],
  "obj_weak": ["El punto débil cerca de su rey es el objetivo: presión ahí obliga a defensa pasiva"],
  "obj_defend": ["Defender creando amenaza mantiene la iniciativa; defender retrocediendo entrega el ritmo"],
  "obj_regroup": ["El material bajo ataque necesita puesto útil, sin abandonar la defensa ni perder el plan"],
  "obj_promotion": ["La carrera está cerca del fin: el apoyo ahora decide quién corona primero"],
  "obj_plan": ["Vuelve al plan de la línea: centro, líneas abiertas y el punto débil cerca de su rey"],
}
HINT_T["fr"] = {
  "fact_attacked_def": ["Ton matériel est sous attaque, mais défendu ; reculer sans créer de menace donne l'initiative"],
  "fact_attacked_undef": ["Ton matériel est sous attaque et sans défenseur : c'est le problème immédiat de la position"],
  "fact_mate_threat": ["Il y a une menace près de ton roi, dans le coin : dépenser le coup à attaquer peut arriver trop tard"],
  "fact_material_down1": ["Tu as investi du matériel : la compensation est le développement et les lignes ouvertes, pas la hâte de le récupérer"],
  "fact_material_down2": ["Tu as investi du matériel en double : seules des menaces enchaînées justifient l'investissement"],
  "fact_material_up": ["Tu as du matériel en plus : échanger sans créer de faiblesse chez lui gaspille l'avantage"],
  "fact_enemy_king_center": ["Son roi est encore au centre, avec des lignes sur le point de s'ouvrir"],
  "fact_enemy_king_corner": ["Son roi est déjà dans le coin, mais la couverture a une case faible"],
  "fact_own_king_center": ["Ton roi est encore au centre, avec des lignes ouvertes à proximité"],
  "fact_own_king_corner": ["Ton roi est déjà abrité dans le coin : tu peux attaquer sans regarder en arrière"],
  "fact_center_tension": ["Il y a de la tension au centre, avec du matériel qui s'attaque : qui la résout bien garde les lignes"],
  "fact_center_ours": ["Le centre est plus à toi qu'à lui : espace et lignes sont en ta faveur"],
  "fact_center_theirs": ["Il contrôle plus le centre que toi : sans défier, tes pièces restent à l'étroit"],
  "fact_dev_lead": ["Tes pièces sont plus développées que les siennes ({own} contre {enemy} en jeu)"],
  "fact_dev_lag": ["Il a plus développé que toi ({enemy} contre {own} en jeu) : un coup perdu augmente le retard"],
  "fact_open_file": ["Il y a une colonne ouverte en ta faveur, sans matériel qui la bloque"],
  "fact_weak_king": ["Il y a une case faible près de son roi, déjà à portée de ta pression"],
  "fact_enemy_advanced": ["Son matériel a trop avancé dans ton camp et peut devenir une cible"],
  "fact_wedge": ["Ton matériel avancé est un coin dans sa position : soutiens le coin ou il tombe"],
  "fact_last_accept": ["Il vient d'accepter le matériel offert et a ouvert une ligne pour toi"],
  "fact_last_check": ["Il vient de donner échec et de pousser ta position : la réponse doit retrouver le rythme"],
  "fact_last_capture": ["Il vient de capturer ton matériel : la position demande une réponse avec menace, pas des regrets"],
  "fact_last_develop": ["Il vient de développer une autre pièce pour défendre le point faible"],
  "fact_last_pawn": ["Il vient d'avancer du matériel au centre et de disputer le milieu"],
  "fact_space": ["Tu as plus d'espace que lui : ses pièces à l'étroit sont des cibles de pression"],
  "obj_mate": ["Le mat est dans l'air : cherche à fermer le filet, sans donner de case de fuite"],
  "obj_sacrifice": ["Le coup de la ligne offre du matériel : vérifie l'attaque et le développement qui viennent en échange"],
  "obj_recover": ["L'équilibre matériel peut changer maintenant sans perdre l'initiative"],
  "obj_open_line": ["Une ligne peut s'ouvrir contre sa position : qui ouvre d'abord dicte l'attaque"],
  "obj_tempo": ["Une menace maintenant le fait dépenser le coup à répondre, et tu développes gratuitement"],
  "obj_center": ["Qui occupe le milieu maintenant dicte le rythme de l'attaque ; le laisser à plus tard donne le centre"],
  "obj_king_safety": ["Il est prêt à ouvrir le centre ; dépenser le coup à attaquer te laisse sur le chemin des lignes qui vont s'ouvrir"],
  "obj_development": ["Entrer en jeu avec pression vaut plus que récupérer du matériel aussitôt"],
  "obj_prophylaxis": ["Sa menace a une échéance : fermer la case du saut sans enlever le défenseur garde tout défendu"],
  "obj_deflect": ["Le défenseur de son point faible peut être dévié : sans lui, le point tombe"],
  "obj_break": ["Sa chaîne peut être brisée maintenant, ouvrant le centre pour tes pièces"],
  "obj_weak": ["Le point faible près de son roi est la cible : la pression là force une défense passive"],
  "obj_defend": ["Défendre en créant une menace garde l'initiative ; défendre en reculant donne le rythme"],
  "obj_regroup": ["Le matériel sous attaque a besoin d'un poste utile, sans abandonner la défense ni perdre le plan"],
  "obj_promotion": ["La course est près de sa fin : le soutien maintenant décide qui promeut d'abord"],
  "obj_plan": ["Reviens au plan de la ligne : centre, lignes ouvertes et le point faible près de son roi"],
}
HINT_T["ru"] = {
  "fact_attacked_def": ["Ваш материал под атакой, но защищён; отступление без угрозы отдаёт инициативу"],
  "fact_attacked_undef": ["Ваш материал под атакой и без защитника: это немедленная проблема позиции"],
  "fact_mate_threat": ["Есть угроза рядом с вашим королём, в углу: потратить ход на атаку может быть поздно"],
  "fact_material_down1": ["Вы вложили материал: компенсация — развитие и открытые линии, а не спешка вернуть"],
  "fact_material_down2": ["Вы вложили материал дважды: только угроза за угрозой оправдывает вложение"],
  "fact_material_up": ["У вас больше материала: размен без создания слабости у него тратит преимущество"],
  "fact_enemy_king_center": ["Его король ещё в центре, а линии вот-вот откроются"],
  "fact_enemy_king_corner": ["Его король уже в углу, но в прикрытии есть слабое поле"],
  "fact_own_king_center": ["Ваш король ещё в центре, рядом открытые линии"],
  "fact_own_king_corner": ["Ваш король уже укрыт в углу: можно атаковать, не оглядываясь"],
  "fact_center_tension": ["В центре напряжение, материал атакует друг друга: кто разрешит хорошо, сохранит линии"],
  "fact_center_ours": ["Центр больше ваш, чем его: пространство и линии в вашу пользу"],
  "fact_center_theirs": ["Он контролирует центр больше вас: без вызова ваши фигуры останутся стеснены"],
  "fact_dev_lead": ["Ваши фигуры развиты больше его ({own} против {enemy} в игре)"],
  "fact_dev_lag": ["Он развился больше вас ({enemy} против {own} в игре): потерянный ход увеличивает отставание"],
  "fact_open_file": ["Есть открытая линия в вашу пользу, без блокирующего материала"],
  "fact_weak_king": ["Есть слабое поле рядом с его королём, уже в пределах вашего давления"],
  "fact_enemy_advanced": ["Его материал слишком продвинулся в ваш лагерь и может стать целью"],
  "fact_wedge": ["Ваш продвинутый материал — клин в его позиции: поддержите клин, иначе он упадёт"],
  "fact_last_accept": ["Он только что принял предложенный материал и открыл вам линию"],
  "fact_last_check": ["Он только что дал шах и надавил на вашу позицию: ответ должен вернуть ритм"],
  "fact_last_capture": ["Он только что взял ваш материал: позиция просит ответ с угрозой, а не сожаление"],
  "fact_last_develop": ["Он только что развил ещё одну фигуру для защиты слабого пункта"],
  "fact_last_pawn": ["Он только что продвинул материал в центре и спорит за середину"],
  "fact_space": ["У вас больше пространства, чем у него: его стеснённые фигуры — цель давления"],
  "obj_mate": ["Мат в воздухе: ищите закрытие сети, не давая поля бегства"],
  "obj_sacrifice": ["Ход линии предлагает материал: проверьте атаку и развитие, которые придут взамен"],
  "obj_recover": ["Материальный баланс может измениться сейчас, не теряя инициативы"],
  "obj_open_line": ["Линия может открыться против его позиции: кто откроет первым, диктует атаку"],
  "obj_tempo": ["Угроза сейчас заставляет его потратить ход на ответ, а вы развиваетесь бесплатно"],
  "obj_center": ["Кто займёт середину сейчас, диктует ритм атаки; оставить на потом — отдать центр"],
  "obj_king_safety": ["Он готов открыть центр; потратить ход на атаку — остаться на пути открывающихся линий"],
  "obj_development": ["Вступить в игру с давлением дороже, чем сразу вернуть материал"],
  "obj_prophylaxis": ["У его угрозы есть срок: закрыть поле прыжка, не убирая защитника, — всё останется защищено"],
  "obj_deflect": ["Защитника его слабого пункта можно отвлечь: без него пункт упадёт"],
  "obj_break": ["Его цепь можно сломать сейчас, открыв центр вашим фигурам"],
  "obj_weak": ["Слабый пункт рядом с его королём — цель: давление там вынуждает пассивную защиту"],
  "obj_defend": ["Защита с угрозой сохраняет инициативу; защита отступлением отдаёт ритм"],
  "obj_regroup": ["Материалу под атакой нужен полезный пост, без отказа от защиты и плана"],
  "obj_promotion": ["Гонка близка к концу: поддержка сейчас решает, кто превратится первым"],
  "obj_plan": ["Вернитесь к плану линии: центр, открытые линии и слабый пункт рядом с его королём"],
}
HINT_T["de"] = {
  "fact_attacked_def": ["Dein Material ist unter Angriff, aber verteidigt; Rückzug ohne Drohung gibt die Initiative ab"],
  "fact_attacked_undef": ["Dein Material ist unter Angriff und ohne Verteidiger: Das ist das unmittelbare Problem der Stellung"],
  "fact_mate_threat": ["Es gibt eine Drohung nahe deinem König, in der Ecke: Den Zug zum Angreifen zu verbrauchen kann zu spät kommen"],
  "fact_material_down1": ["Du hast Material investiert: Die Kompensation ist Entwicklung und offene Linien, nicht Eile beim Zurückgewinnen"],
  "fact_material_down2": ["Du hast Material doppelt investiert: Nur Drohung nach Drohung rechtfertigt die Investition"],
  "fact_material_up": ["Du hast mehr Material: Tauschen ohne Schwäche in seinem Lager zu schaffen verschwendet den Vorteil"],
  "fact_enemy_king_center": ["Sein König steht noch im Zentrum, und Linien öffnen sich gleich"],
  "fact_enemy_king_corner": ["Sein König ist schon in der Ecke, aber die Deckung hat ein schwaches Feld"],
  "fact_own_king_center": ["Dein König steht noch im Zentrum, mit offenen Linien in der Nähe"],
  "fact_own_king_corner": ["Dein König ist schon in der Ecke geschützt: Du kannst angreifen, ohne zurückzuschauen"],
  "fact_center_tension": ["Im Zentrum ist Spannung, Material greift sich gegenseitig an: Wer gut auflöst, behält die Linien"],
  "fact_center_ours": ["Das Zentrum gehört mehr dir als ihm: Raum und Linien sind zu deinen Gunsten"],
  "fact_center_theirs": ["Er kontrolliert das Zentrum mehr als du: Ohne Herausforderung bleiben deine Figuren eingeengt"],
  "fact_dev_lead": ["Deine Figuren sind mehr entwickelt als seine ({own} gegen {enemy} im Spiel)"],
  "fact_dev_lag": ["Er hat mehr entwickelt als du ({enemy} gegen {own} im Spiel): Ein verlorener Zug vergrößert den Rückstand"],
  "fact_open_file": ["Es gibt eine offene Linie zu deinen Gunsten, ohne blockierendes Material"],
  "fact_weak_king": ["Es gibt ein schwaches Feld neben seinem König, schon in Reichweite deines Drucks"],
  "fact_enemy_advanced": ["Sein Material ist zu weit in dein Lager vorgedrungen und kann Ziel werden"],
  "fact_wedge": ["Dein vorgeschobenes Material ist ein Keil in seiner Stellung: Stütze den Keil, sonst fällt er"],
  "fact_last_accept": ["Er hat gerade das angebotene Material angenommen und eine Linie für dich geöffnet"],
  "fact_last_check": ["Er hat gerade Schach gegeben und deine Stellung gedrängt: Die Antwort muss den Rhythmus zurückholen"],
  "fact_last_capture": ["Er hat gerade dein Material geschlagen: Die Stellung verlangt Antwort mit Drohung, nicht Klage"],
  "fact_last_develop": ["Er hat gerade eine weitere Figur zur Verteidigung des Schwachpunkts entwickelt"],
  "fact_last_pawn": ["Er hat gerade Material im Zentrum vorgeschoben und kämpft um die Mitte"],
  "fact_space": ["Du hast mehr Raum als er: Seine eingeengten Figuren sind Druckziele"],
  "obj_mate": ["Matt liegt in der Luft: Suche das Schließen des Netzes, ohne Fluchtfeld zu geben"],
  "obj_sacrifice": ["Der Zug der Linie bietet Material an: Prüfe Angriff und Entwicklung, die im Gegenzug kommen"],
  "obj_recover": ["Das Materialgleichgewicht kann sich jetzt ändern, ohne die Initiative zu verlieren"],
  "obj_open_line": ["Eine Linie kann sich gegen seine Stellung öffnen: Wer zuerst öffnet, diktiert den Angriff"],
  "obj_tempo": ["Eine Drohung jetzt lässt ihn den Zug zur Antwort verbrauchen, und du entwickelst kostenlos"],
  "obj_center": ["Wer die Mitte jetzt besetzt, diktiert den Rhythmus des Angriffs; es auf später zu lassen gibt das Zentrum ab"],
  "obj_king_safety": ["Er ist bereit, das Zentrum zu öffnen; den Zug zum Angreifen zu verbrauchen lässt dich im Weg der sich öffnenden Linien"],
  "obj_development": ["Mit Druck ins Spiel zu kommen ist mehr wert, als sofort Material zurückzugewinnen"],
  "obj_prophylaxis": ["Seine Drohung hat eine Frist: Das Sprungfeld zu schließen, ohne den Verteidiger zu entfernen, hält alles verteidigt"],
  "obj_deflect": ["Der Verteidiger seines Schwachpunkts kann abgelenkt werden: Ohne ihn fällt der Punkt"],
  "obj_break": ["Seine Kette kann jetzt gebrochen werden und öffnet das Zentrum für deine Figuren"],
  "obj_weak": ["Der Schwachpunkt nahe seinem König ist das Ziel: Druck dort erzwingt passive Verteidigung"],
  "obj_defend": ["Verteidigen mit Drohung hält die Initiative; Verteidigen durch Rückzug gibt den Rhythmus ab"],
  "obj_regroup": ["Material unter Angriff braucht einen nützlichen Posten, ohne Verteidigung oder Plan aufzugeben"],
  "obj_promotion": ["Das Rennen ist nahe am Ende: Unterstützung jetzt entscheidet, wer zuerst umwandelt"],
  "obj_plan": ["Zurück zum Plan der Linie: Zentrum, offene Linien und der Schwachpunkt nahe seinem König"],
}
HINT_T["hi"] = {
  "fact_attacked_def": ["आपकी सामग्री हमले में है, लेकिन सुरक्षित है; धमकी बनाए बिना लौटना पहल देता है"],
  "fact_attacked_undef": ["आपकी सामग्री हमले में है और बिना रक्षक है: यही स्थिति की तत्काल समस्या है"],
  "fact_mate_threat": ["आपके राजा के पास, कोने में धमकी है: चाल हमले में खर्च करना देर कर सकता है"],
  "fact_material_down1": ["आपने सामग्री लगाई है: भरपाई विकास और खुली लाइनें हैं, वापस लेने की जल्दी नहीं"],
  "fact_material_down2": ["आपने सामग्री दोगुनी लगाई है: केवल धमकी पर धमकी ही निवेश को सही ठहराती है"],
  "fact_material_up": ["आपके पास अधिक सामग्री है: उसके खेमे में कमज़ोरी बनाए बिना बदलना लाभ बर्बाद करता है"],
  "fact_enemy_king_center": ["उसका राजा अभी केंद्र में है, और लाइनें खुलने वाली हैं"],
  "fact_enemy_king_corner": ["उसका राजा पहले से कोने में है, लेकिन आवरण में कमज़ोर खाना है"],
  "fact_own_king_center": ["आपका राजा अभी केंद्र में है, पास में खुली लाइनें हैं"],
  "fact_own_king_corner": ["आपका राजा पहले से कोने में सुरक्षित है: पीछे देखे बिना हमला कर सकते हैं"],
  "fact_center_tension": ["केंद्र में तनाव है, सामग्री एक-दूसरे पर हमला करती है: जो अच्छी तरह सुलझाए, लाइनें रखता है"],
  "fact_center_ours": ["केंद्र उसका से अधिक आपका है: जगह और लाइनें आपके पक्ष में हैं"],
  "fact_center_theirs": ["वह आपसे अधिक केंद्र नियंत्रित करता है: चुनौती के बिना आपके मोहरे तंग रहेंगे"],
  "fact_dev_lead": ["आपके मोहरे उसके से अधिक विकसित हैं (खेल में {own} बनाम {enemy})"],
  "fact_dev_lag": ["वह आपसे अधिक विकसित हुआ है (खेल में {enemy} बनाम {own}): खोई चाल पिछड़ापन बढ़ाती है"],
  "fact_open_file": ["आपके पक्ष में खुली फ़ाइल है, बिना रोकने वाली सामग्री के"],
  "fact_weak_king": ["उसके राजा के पास कमज़ोर खाना है, पहले से आपके दबाव की पहुँच में"],
  "fact_enemy_advanced": ["उसकी सामग्री आपके खेमे में बहुत आगे बढ़ी है और निशाना बन सकती है"],
  "fact_wedge": ["आपकी आगे बढ़ी सामग्री उसकी स्थिति में कील है: कील को सहारा दें वरना वह गिरेगी"],
  "fact_last_accept": ["उसने अभी पेश की सामग्री स्वीकार करके आपके लिए लाइन खोली है"],
  "fact_last_check": ["उसने अभी शह देकर आपकी स्थिति धकेली है: जवाब को लय वापस लानी होगी"],
  "fact_last_capture": ["उसने अभी आपकी सामग्री ली है: स्थिति धमकी के साथ जवाब माँगती है, शोक नहीं"],
  "fact_last_develop": ["उसने अभी कमज़ोर बिंदु की रक्षा के लिए एक और मोहरा विकसित किया है"],
  "fact_last_pawn": ["उसने अभी केंद्र में सामग्री आगे बढ़ाकर बीच के लिए लड़ाई की है"],
  "fact_space": ["आपके पास उससे अधिक जगह है: उसके तंग मोहरे दबाव के निशाने हैं"],
  "obj_mate": ["मात हवा में है: भागने का खाना दिए बिना जाल बंद करना खोजें"],
  "obj_sacrifice": ["लाइन की चाल सामग्री पेश करती है: बदले में आने वाला हमला और विकास जाँचें"],
  "obj_recover": ["पहल खोए बिना सामग्री संतुलन अभी बदल सकता है"],
  "obj_open_line": ["उसकी स्थिति के विरुद्ध लाइन खुल सकती है: जो पहले खोले, हमला तय करता है"],
  "obj_tempo": ["अभी धमकी उसे जवाब में चाल खर्च कराती है, और आप मुफ़्त विकसित होते हैं"],
  "obj_center": ["जो अभी बीच ले, हमले की लय तय करता है; बाद के लिए छोड़ना केंद्र देता है"],
  "obj_king_safety": ["वह केंद्र खोलने को तैयार है; चाल हमले में खर्च करना आपको खुलती लाइनों के रास्ते में छोड़ता है"],
  "obj_development": ["दबाव के साथ खेल में आना तुरंत सामग्री वापस लेने से अधिक मूल्यवान है"],
  "obj_prophylaxis": ["उसकी धमकी की समय-सीमा है: रक्षक हटाए बिना छलांग का खाना बंद करना सब सुरक्षित रखता है"],
  "obj_deflect": ["उसके कमज़ोर बिंदु का रक्षक हटाया जा सकता है: उसके बिना बिंदु गिरता है"],
  "obj_break": ["उसकी शृंखला अभी तोड़ी जा सकती है, आपके मोहरों के लिए केंद्र खोलकर"],
  "obj_weak": ["उसके राजा के पास कमज़ोर बिंदु निशाना है: वहाँ दबाव निष्क्रिय बचाव मजबूर करता है"],
  "obj_defend": ["धमकी बनाकर बचाव पहल रखता है; लौटकर बचाव लय देता है"],
  "obj_regroup": ["हमले में सामग्री को उपयोगी चौकी चाहिए, बचाव या योजना छोड़े बिना"],
  "obj_promotion": ["दौड़ अंत के पास है: अभी सहारा तय करता है कौन पहले पदोन्नत होगा"],
  "obj_plan": ["लाइन की योजना पर लौटें: केंद्र, खुली लाइनें और उसके राजा के पास कमज़ोर बिंदु"],
}

# Lição principal autoral nos 7 idiomas (volta 3: ES/FR/DE/RU/HI fora
# do molde velho, mesma semântica do PT/EN autoral).
MAIN_NOTES_I18N = {
 "kings": {
  "es": ["Ocupa el centro y prepara f4.", "Ofrece el peón: si lo toma, la columna f queda semiabierta contra su peón.", "Desarrolla atacando e5 e impidiendo Qh4+.", "Apunta a f7, el punto más débil del rey negro."],
  "fr": ["Occupe le centre et prépare f4.", "Offre le pion : s'il le prend, la colonne f est semi-ouverte contre son pion.", "Développe en attaquant e5 et en empêchant Qh4+.", "Vise f7, le point le plus faible du roi noir."],
  "ru": ["Займите центр и готовьте f4.", "Предложите пешку: если возьмёт, линия f полуоткрыта против его пешки.", "Развивайтесь, атакуя e5 и мешая Qh4+.", "Цельтесь в f7, самое слабое место чёрного короля."],
  "de": ["Besetze das Zentrum und bereite f4 vor.", "Biete den Bauern an: Nimmt er ihn, ist die f-Linie halboffen gegen seinen Bauern.", "Entwickle, greife e5 an und verhindere Qh4+.", "Ziele auf f7, den schwächsten Punkt des schwarzen Königs."],
  "hi": ["केंद्र लें और f4 तैयार करें।", "प्यादा पेश करें: अगर वह ले, तो f फ़ाइल उसके प्यादे के विरुद्ध अर्ध-खुली है।", "e5 पर हमला करके और Qh4+ रोककर विकसित करें।", "काले राजा के सबसे कमज़ोर बिंदु f7 पर निशाना साधें।"]},
 "queens": {
  "es": ["Controla el centro con d4.", "Desafía d5 ofreciendo el peón c.", "Desarrolla presionando d5.", "Clava el caballo de f6, defensor de d5."],
  "fr": ["Contrôle le centre avec d4.", "Défie d5 en offrant le pion c.", "Développe en pressant d5.", "Cloue le cavalier de f6, défenseur de d5."],
  "ru": ["Контролируйте центр ходом d4.", "Бросьте вызов d5, предложив пешку c.", "Развивайтесь, давя на d5.", "Свяжите коня на f6, защитника d5."],
  "de": ["Kontrolliere das Zentrum mit d4.", "Fordere d5 heraus, indem du den c-Bauern anbietest.", "Entwickle und drücke auf d5.", "Fessle den Springer auf f6, den Verteidiger von d5."],
  "hi": ["d4 से केंद्र नियंत्रित करें।", "c प्यादा पेश करके d5 को चुनौती दें।", "d5 पर दबाव डालते हुए विकसित करें।", "d5 के रक्षक, f6 के घोड़े को बाँधें।"]},
 "evans": {
  "es": ["Centro y desarrollo.", "Ataca e5 con el caballo.", "Apunta a f7 con el alfil.", "Ofrece b4: el alfil sale de la diagonal.", "c3 viene con tiempo y prepara d4."],
  "fr": ["Centre et développement.", "Attaque e5 avec le cavalier.", "Vise f7 avec le fou.", "Offre b4 : le fou quitte la diagonale.", "c3 vient avec un temps et prépare d4."],
  "ru": ["Центр и развитие.", "Атакуйте e5 конём.", "Цельтесь слоном в f7.", "Предложите b4: слон уходит с диагонали.", "c3 приходит с темпом и готовит d4."],
  "de": ["Zentrum und Entwicklung.", "Greife e5 mit dem Springer an.", "Ziele mit dem Läufer auf f7.", "Biete b4 an: Der Läufer verlässt die Diagonale.", "c3 kommt mit Tempo und bereitet d4 vor."],
  "hi": ["केंद्र और विकास।", "घोड़े से e5 पर हमला करें।", "ऊँट से f7 पर निशाना साधें।", "b4 पेश करें: ऊँट विकर्ण छोड़ता है।", "c3 समय के साथ आता है और d4 तैयार करता है।"]},
 "danish": {
  "es": ["Centro primero.", "Abre la posición con d4.", "Ofrece el segundo peón con c3.", "El alfil entra apuntando a f7; el otro va a b2."],
  "fr": ["Centre d'abord.", "Ouvre la position avec d4.", "Offre le deuxième pion avec c3.", "Le fou entre en visant f7 ; l'autre va en b2."],
  "ru": ["Сначала центр.", "Вскройте позицию ходом d4.", "Предложите вторую пешку ходом c3.", "Слон входит с прицелом на f7; другой идёт на b2."],
  "de": ["Zuerst das Zentrum.", "Öffne die Stellung mit d4.", "Biete den zweiten Bauern mit c3 an.", "Der Läufer kommt mit Ziel f7; der andere geht nach b2."],
  "hi": ["पहले केंद्र।", "d4 से स्थिति खोलें।", "c3 से दूसरा प्यादा पेश करें।", "ऊँट f7 पर निशाना लगाकर आता है; दूसरा b2 जाता है।"]},
 "scotch": {
  "es": ["Centro y desarrollo.", "Ataca e5.", "Abre el centro con d4.", "Bc4 apunta a f7 en vez de recuperar el peón."],
  "fr": ["Centre et développement.", "Attaque e5.", "Ouvre le centre avec d4.", "Bc4 vise f7 au lieu de reprendre le pion."],
  "ru": ["Центр и развитие.", "Атакуйте e5.", "Вскройте центр ходом d4.", "Bc4 целится в f7 вместо отыгрыша пешки."],
  "de": ["Zentrum und Entwicklung.", "Greife e5 an.", "Öffne das Zentrum mit d4.", "Bc4 zielt auf f7, statt den Bauern zurückzunehmen."],
  "hi": ["केंद्र और विकास।", "e5 पर हमला करें।", "d4 से केंद्र खोलें।", "प्यादा वापस लेने के बजाय Bc4 f7 पर निशाना साधता है।"]},
 "budapest": {
  "es": ["Desarrolla y prepara e5.", "Ofrece el peón central.", "El caballo va a g4 atacando e5.", "Bc5 apunta a f2 y prepara el enroque."],
  "fr": ["Développe et prépare e5.", "Offre le pion central.", "Le cavalier va en g4 en attaquant e5.", "Bc5 vise f2 et prépare le roque."],
  "ru": ["Развивайтесь и готовьте e5.", "Предложите центральную пешку.", "Конь идёт на g4, атакуя e5.", "Bc5 целится в f2 и готовит рокировку."],
  "de": ["Entwickle und bereite e5 vor.", "Biete den Zentrumsbauern an.", "Der Springer geht nach g4 und greift e5 an.", "Bc5 zielt auf f2 und bereitet die Rochade vor."],
  "hi": ["विकसित करें और e5 तैयार करें।", "केंद्रीय प्यादा पेश करें।", "घोड़ा e5 पर हमला करके g4 जाता है।", "Bc5 f2 पर निशाना साधकर कैसल तैयार करता है।"]},
 "benko": {
  "es": ["Desarrolla y prepara c5.", "Desafía el centro con c5.", "Ofrece b5: el gambito Benko.", "a6 deja la columna a semiabierta si él lo toma."],
  "fr": ["Développe et prépare c5.", "Défie le centre avec c5.", "Offre b5 : le gambit Benko.", "a6 laisse la colonne a semi-ouverte s'il le prend."],
  "ru": ["Развивайтесь и готовьте c5.", "Бросьте вызов центру ходом c5.", "Предложите b5: гамбит Бенко.", "a6 оставляет линию a полуоткрытой, если он возьмёт."],
  "de": ["Entwickle und bereite c5 vor.", "Fordere das Zentrum mit c5 heraus.", "Biete b5 an: das Benko-Gambit.", "a6 lässt die a-Linie halboffen, wenn er nimmt."],
  "hi": ["विकसित करें और c5 तैयार करें।", "c5 से केंद्र को चुनौती दें।", "b5 पेश करें: Benko गैम्बिट।", "अगर वह ले तो a6 a फ़ाइल अर्ध-खुली छोड़ता है।"]},
 "latvian": {
  "es": ["Centro primero.", "Ofrece f5: el gambito letón.", "e4 expulsa al caballo y gana espacio.", "Nf6 ataca e4 y prepara d6 para recuperar f5."],
  "fr": ["Centre d'abord.", "Offre f5 : le gambit letton.", "e4 chasse le cavalier et gagne de l'espace.", "Nf6 attaque e4 et prépare d6 pour récupérer f5."],
  "ru": ["Сначала центр.", "Предложите f5: латышский гамбит.", "e4 прогоняет коня и выигрывает пространство.", "Nf6 атакует e4 и готовит d6, чтобы вернуть f5."],
  "de": ["Zuerst das Zentrum.", "Biete f5 an: das Lettische Gambit.", "e4 vertreibt den Springer und gewinnt Raum.", "Nf6 greift e4 an und bereitet d6 vor, um f5 zurückzugewinnen."],
  "hi": ["पहले केंद्र।", "f5 पेश करें: लातवियाई गैम्बिट।", "e4 घोड़े को भगाकर जगह पाता है।", "Nf6 e4 पर हमला करके f5 वापस पाने के लिए d6 तैयार करता है।"]},
 "englund": {
  "es": ["Ofrece e5 ya en la primera jugada.", "Nc6 ataca el peón e5.", "Qe7 prepara Qb4+ y la trampa en b2.", "Qb4+ fuerza Bd2 y la dama toma b2."],
  "fr": ["Offre e5 dès le premier coup.", "Nc6 attaque le pion e5.", "Qe7 prépare Qb4+ et le piège en b2.", "Qb4+ force Bd2 et la dame prend b2."],
  "ru": ["Предложите e5 уже первым ходом.", "Nc6 атакует пешку e5.", "Qe7 готовит Qb4+ и ловушку на b2.", "Qb4+ вынуждает Bd2, и ферзь берёт b2."],
  "de": ["Biete e5 schon im ersten Zug an.", "Nc6 greift den e5-Bauern an.", "Qe7 bereitet Qb4+ und die Falle auf b2 vor.", "Qb4+ erzwingt Bd2 und die Dame nimmt b2."],
  "hi": ["पहली चाल में ही e5 पेश करें।", "Nc6 e5 प्यादे पर हमला करता है।", "Qe7 Qb4+ और b2 जाल तैयार करता है।", "Qb4+ Bd2 मजबूर करता है और रानी b2 लेती है।"]},
 "smith-morra": {
  "es": ["Centro primero.", "d4 abre la Siciliana.", "Ofrece c3 para dejar la columna c semiabierta.", "Nxc3 desarrolla y la torre viene a c1."],
  "fr": ["Centre d'abord.", "d4 ouvre la Sicilienne.", "Offre c3 pour laisser la colonne c semi-ouverte.", "Nxc3 développe et la tour vient en c1."],
  "ru": ["Сначала центр.", "d4 вскрывает сицилианскую.", "Предложите c3, чтобы оставить линию c полуоткрытой.", "Nxc3 развивает, и ладья идёт на c1."],
  "de": ["Zuerst das Zentrum.", "d4 öffnet die Sizilianische.", "Biete c3 an, um die c-Linie halboffen zu lassen.", "Nxc3 entwickelt und der Turm kommt nach c1."],
  "hi": ["पहले केंद्र।", "d4 सिसिलियन खोलता है।", "c फ़ाइल अर्ध-खुली छोड़ने के लिए c3 पेश करें।", "Nxc3 विकसित करता है और रूख c1 आता है।"]},
}

RECOG_T = {
    "pt": {"opp": "Sinal desta linha: ele joga {san} — é esse lance dele que define esta variante (separa de {sibling}). Se ele jogar outra coisa, volte ao plano: desenvolver e rocar.",
           "choice": "Sinal desta linha: ele joga {san}; é aí que você escolhe {choice} — é esta linha, diferente de {sibling}. Se ele não jogar {san}, volte ao plano: desenvolver e rocar."},
    "en": {"opp": "Sign of this line: he plays {san} — that move of his defines this variant (it splits from {sibling}). If he plays something else, return to the plan: develop and castle.",
           "choice": "Sign of this line: he plays {san}; that is where you choose {choice} — this is the line, different from {sibling}. If he does not play {san}, return to the plan: develop and castle."},
    "es": {"opp": "Señal de esta línea: juega {san} — esa jugada suya define esta variante (se separa de {sibling}). Si juega otra cosa, vuelve al plan: desarrollar y enrocar.",
           "choice": "Señal de esta línea: juega {san}; ahí eliges {choice} — es esta línea, diferente de {sibling}. Si no juega {san}, vuelve al plan: desarrollar y enrocar."},
    "fr": {"opp": "Signe de cette ligne : il joue {san} — c'est ce coup à lui qui définit cette variante (elle se sépare de {sibling}). S'il joue autre chose, reviens au plan : développer et roquer.",
           "choice": "Signe de cette ligne : il joue {san} ; c'est là que tu choisis {choice} — c'est cette ligne, différente de {sibling}. S'il ne joue pas {san}, reviens au plan : développer et roquer."},
    "ru": {"opp": "Признак этой линии: он играет {san} — именно этот его ход определяет вариант (отделяется от {sibling}). Если он сыграет иначе, вернитесь к плану: развиваться и рокировать.",
           "choice": "Признак этой линии: он играет {san}; здесь вы выбираете {choice} — это эта линия, отличная от {sibling}. Если он не сыграет {san}, вернитесь к плану: развиваться и рокировать."},
    "de": {"opp": "Zeichen dieser Linie: Er spielt {san} — dieser Zug von ihm definiert diese Variante (sie trennt sich von {sibling}). Spielt er etwas anderes, zurück zum Plan: entwickeln und rochieren.",
           "choice": "Zeichen dieser Linie: Er spielt {san}; dort wählst du {choice} — das ist diese Linie, anders als {sibling}. Spielt er nicht {san}, zurück zum Plan: entwickeln und rochieren."},
    "hi": {"opp": "इस लाइन का संकेत: वह {san} खेलता है — उसकी यही चाल इस प्रकार को परिभाषित करती है (यह {sibling} से अलग होती है)। अगर वह कुछ और खेले, योजना पर लौटें: विकसित करें और कैसल करें।",
           "choice": "इस लाइन का संकेत: वह {san} खेलता है; यहीं आप {choice} चुनते हैं — यही वह लाइन है, {sibling} से अलग। अगर वह {san} न खेले, योजना पर लौटें: विकसित करें और कैसल करें।"},
}
# S15 + volta 3: perda material aparente explicada como fato +
# objetivo abstrato, sem peça/origem/destino/SAN/ação, nos 7 idiomas.
HINT_OVERRIDES = {
    "gambit:danish:14": {
        "pt": "Material valioso seu está no caminho do ataque dele: sair da mira sem perder desenvolvimento mantém a compensação, mesmo se a troca seguinte custar material por um lance.",
        "en": "Your valuable material stands in his attack: leaving the aim without losing development keeps the compensation, even if the next trade costs material for a move.",
        "es": "Tu material valioso está en el camino de su ataque: salir de la mira sin perder desarrollo mantiene la compensación, aunque el cambio siguiente cueste material por una jugada.",
        "fr": "Ton matériel précieux est sur le chemin de son attaque : quitter la mire sans perdre de développement garde la compensation, même si l'échange suivant coûte du matériel pour un coup.",
        "ru": "Ваш ценный материал стоит на пути его атаки: уйти из прицела, не теряя развития, сохраняет компенсацию, даже если следующий размен будет стоить материала на ход.",
        "de": "Dein wertvolles Material steht im Weg seines Angriffs: Das Visier zu verlassen, ohne Entwicklung zu verlieren, hält die Kompensation, selbst wenn der nächste Tausch einen Zug lang Material kostet.",
        "hi": "आपकी मूल्यवान सामग्री उसके हमले के रास्ते में है: विकास खोए बिना निशाने से हटना भरपाई बनाए रखता है, भले अगला बदला एक चाल के लिए सामग्री खर्च करे।"},
    "gambit:latvian:45": {
        "pt": "A casa de fuga do rei dele pode ser coberta agora: mesmo se ele pegar material no canto, quem pegar fica longe do rei e sem volta fácil.",
        "en": "His king's escape square can be covered now: even if he takes material in the corner, whoever takes it stays far from the king with no easy way back.",
        "es": "La casilla de escape de su rey puede cubrirse ahora: aunque tome material en la esquina, quien lo tome queda lejos del rey y sin vuelta fácil.",
        "fr": "La case de fuite de son roi peut être couverte maintenant : même s'il prend du matériel dans le coin, celui qui le prend reste loin du roi sans retour facile.",
        "ru": "Поле бегства его короля можно прикрыть сейчас: даже если он возьмёт материал в углу, взявший останется далеко от короля без лёгкого возврата.",
        "de": "Das Fluchtfeld seines Königs kann jetzt gedeckt werden: Selbst wenn er Material in der Ecke nimmt, bleibt der Nehmer fern vom König ohne leichten Rückweg.",
        "hi": "उसके राजा का भागने का खाना अभी ढका जा सकता है: भले वह कोने में सामग्री ले, लेने वाला राजा से दूर रहेगा और आसान वापसी नहीं होगी।"},
    "gambit:kings:48": {
        "pt": "Material dele ameaça seu rei e o canto está na mira: eliminar a ameaça vale mesmo se o canto cair, porque quem pegar fica fora do jogo e o centro é seu.",
        "en": "His material threatens your king and the corner is in aim: removing the threat is worth it even if the corner falls, because whoever takes it is out of play and the centre is yours.",
        "es": "Su material amenaza tu rey y la esquina está en la mira: eliminar la amenaza vale aunque caiga la esquina, porque quien la tome queda fuera de juego y el centro es tuyo.",
        "fr": "Son matériel menace ton roi et le coin est dans la mire : éliminer la menace vaut même si le coin tombe, car celui qui le prend est hors jeu et le centre est à toi.",
        "ru": "Его материал угрожает вашему королю, а угол в прицеле: убрать угрозу стоит, даже если угол упадёт, потому что взявший окажется вне игры, а центр ваш.",
        "de": "Sein Material bedroht deinen König und die Ecke ist im Visier: Die Drohung zu entfernen lohnt sich, selbst wenn die Ecke fällt, weil der Nehmer aus dem Spiel ist und das Zentrum dir gehört.",
        "hi": "उसकी सामग्री आपके राजा को धमकाती है और कोना निशाने में है: धमकी हटाना worthwhile है भले कोना गिरे, क्योंकि लेने वाला खेल से बाहर रहेगा और केंद्र आपका है।".replace("worthwhile", "सार्थक")},
    "gambit:evans:14": {
        "pt": "Material valioso seu está atacado: sair do ataque trocando a peça atacada por desenvolvimento e pressão no centro mantém a compensação.",
        "en": "Your valuable material is attacked: leaving the attack by trading the attacked piece for development and central pressure keeps the compensation.",
        "es": "Tu material valioso está atacado: salir del ataque cambiando la pieza atacada por desarrollo y presión en el centro mantiene la compensación.",
        "fr": "Ton matériel précieux est attaqué : quitter l'attaque en échangeant la pièce attaquée contre développement et pression au centre garde la compensation.",
        "ru": "Ваш ценный материал атакован: уйти из-под атаки, обменяв атакованную фигуру на развитие и давление в центре, сохраняет компенсацию.",
        "de": "Dein wertvolles Material ist angegriffen: Den Angriff zu verlassen und die angegriffene Figur gegen Entwicklung und Zentrumsdruck zu tauschen hält die Kompensation.",
        "hi": "आपकी मूल्यवान सामग्री हमले में है: हमले वाली सामग्री को विकास और केंद्र दबाव से बदलकर हमले से हटना भरपाई बनाए रखता है।"},
    "gambit:latvian:19": {
        "pt": "Uma troca forçada no centro pode deixar o rei dele no meio enquanto suas peças já estão desenvolvidas: material igual, iniciativa sua.",
        "en": "A forcing trade in the centre can leave his king in the middle while your pieces are already developed: equal material, your initiative.",
        "es": "Un cambio forzado en el centro puede dejar su rey en el medio mientras tus piezas ya están desarrolladas: material igual, iniciativa tuya.",
        "fr": "Un échange forcé au centre peut laisser son roi au milieu pendant que tes pièces sont déjà développées : matériel égal, initiative à toi.",
        "ru": "Вынужденный размен в центре может оставить его короля в середине, пока ваши фигуры уже развиты: материал равен, инициатива ваша.",
        "de": "Ein erzwungener Tausch im Zentrum kann seinen König in der Mitte lassen, während deine Figuren schon entwickelt sind: gleiches Material, deine Initiative.",
        "hi": "केंद्र में मजबूर बदला उसके राजा को बीच में छोड़ सकता है जबकि आपके मोहरे पहले से विकसित हैं: सामग्री बराबर, पहल आपकी।"},
    "gambit:danish:26": {
        "pt": "O ponto fraco do rei dele é o alvo: mesmo se ele pegar material no canto, a recaptura desenvolve e as diagonais apontam para o rei.",
        "en": "His king's weak point is the target: even if he takes material in the corner, the recapture develops and the diagonals point at the king.",
        "es": "El punto débil de su rey es el objetivo: aunque tome material en la esquina, la recaptura desarrolla y las diagonales apuntan al rey.",
        "fr": "Le point faible de son roi est la cible : même s'il prend du matériel dans le coin, la reprise développe et les diagonales visent le roi.",
        "ru": "Слабый пункт его короля — цель: даже если он возьмёт материал в углу, отыгрыш развивает, а диагонали целятся в короля.",
        "de": "Der Schwachpunkt seines Königs ist das Ziel: Selbst wenn er Material in der Ecke nimmt, entwickelt das Zurückschlagen und die Diagonalen zielen auf den König.",
        "hi": "उसके राजा का कमज़ोर बिंदु निशाना है: भले वह कोने में सामग्री ले, वापस लेना विकसित करता है और विकर्ण राजा पर निशाना साधते हैं।"},
    "gambit:scotch:21": {
        "pt": "Recuperar material desenvolvendo mantém o centro seu: a peça que falta entra depois mirando o ponto fraco.",
        "en": "Winning material back while developing keeps the centre yours: the missing piece comes next aiming at the weak point.",
        "es": "Recuperar material desarrollando mantiene el centro tuyo: la pieza que falta entra después apuntando al punto débil.",
        "fr": "Récupérer du matériel en développant garde le centre à toi : la pièce manquante arrive ensuite en visant le point faible.",
        "ru": "Вернуть материал с развитием сохраняет центр вашим: недостающая фигура придёт потом с прицелом на слабый пункт.",
        "de": "Material mit Entwicklung zurückzugewinnen hält das Zentrum deins: Die fehlende Figur kommt danach mit Ziel Schwachpunkt.",
        "hi": "विकास के साथ सामग्री वापस पाना केंद्र आपका रखता है: बचा मोहरा बाद में कमज़ोर बिंदु पर निशाना लगाकर आता है।"},
    "gambit:englund:25": {
        "pt": "Material valioso seu está ao alcance do ataque dele: desenvolver outra coisa agora perde esse material de graça; a prioridade é sair da mira mantendo pressão.",
        "en": "Your valuable material is within reach of his attack: developing something else now loses that material for free; the priority is leaving the aim while keeping pressure.",
        "es": "Tu material valioso está al alcance de su ataque: desarrollar otra cosa ahora pierde ese material gratis; la prioridad es salir de la mira manteniendo presión.",
        "fr": "Ton matériel précieux est à portée de son attaque : développer autre chose maintenant perd ce matériel gratuitement ; la priorité est de quitter la mire en gardant la pression.",
        "ru": "Ваш ценный материал в пределах его атаки: развивать что-то другое сейчас — потерять этот материал даром; приоритет — уйти из прицела, сохраняя давление.",
        "de": "Dein wertvolles Material ist in Reichweite seines Angriffs: Jetzt etwas anderes zu entwickeln verliert dieses Material umsonst; Priorität ist, das Visier zu verlassen und Druck zu halten.",
        "hi": "आपकी मूल्यवान सामग्री उसके हमले की पहुँच में है: अभी कुछ और विकसित करना वह सामग्री मुफ़्त खोता है; प्राथमिकता दबाव रखते हुए निशाने से हटना है।"},
}
SIBERIAN_NAMES = {
    "pt": "Armadilha Siberiana (evite o mate)", "en": "Siberian Trap (avoid the mate)",
    "es": "Trampa siberiana (evita el mate)", "fr": "Piège sibérien (évite le mat)",
    "ru": "Сибирская ловушка (избегайте мата)", "de": "Sibirische Falle (Matt vermeiden)",
    "hi": "साइबेरियाई जाल (मात से बचें)"}
SIBERIAN_IDEA = {
    "es": "Trampa a evitar: contra la dama en la diagonal, el peón lateral impide el salto del caballo y el mate en la esquina; nunca captures en el centro con el caballo que defiende la esquina.",
    "fr": "Piège à éviter : contre la dame sur la diagonale, le pion latéral empêche le saut du cavalier et le mat dans le coin ; ne capture jamais au centre avec le cavalier qui défend le coin.",
    "ru": "Ловушка, которой надо избегать: против ферзя на диагонали боковая пешка мешает прыжку коня и мату в углу; никогда не берите в центре конём, который защищает угол.",
    "de": "Falle zum Vermeiden: Gegen die Dame auf der Diagonale verhindert der Seitenbauer den Springersprung und das Matt in der Ecke; schlage nie im Zentrum mit dem Springer, der die Ecke verteidigt.",
    "hi": "बचने वाला जाल: विकर्ण पर रानी के विरुद्ध किनारे का प्यादा घोड़े की छलांग और कोने में मात रोकता है; कोने की रक्षा करने वाले घोड़े से केंद्र में कभी न लें।"}
# J1-2b (volta 5): ideias de variante corrigidas nos 7 idiomas.
# As tuplas só têm PT/EN e merge_text preservaria ES/FR/RU/DE/HI
# velhos do JS publicado; este override é aplicado nos 3 pontos
# de merge da ideia (exercício, nota tecida, variante), como o
# SIBERIAN_IDEA. Benko: peões brancos a2/b2 = semiabertas, não
# abertas. Englund: peões f6/f2 = nem aberta nem semiaberta.
VARIANT_IDEA_I18N = {
    ("benko", "Principal"): {
        "es": "Columnas a y b semiabiertas y alfil en g7: presión eterna.",
        "fr": "Colonnes a et b semi-ouvertes et fou en g7 : pression éternelle.",
        "ru": "Полуоткрытые линии a и b и слон на g7: вечное давление.",
        "de": "Halboffene a- und b-Linie plus Läufer auf g7: ewiger Druck.",
        "hi": "अर्ध-खुली a और b फ़ाइलें और g7 पर ऊँट: हमेशा का दबाव।"},
    ("englund", "Felbecker"): {
        "es": "f6 desafía el peón de e5 y el alfil va a c5.",
        "fr": "f6 défie le pion e5 et le fou va en c5.",
        "ru": "f6 бросает вызов пешке e5, и слон идёт на c5.",
        "de": "f6 fordert den e5-Bauern heraus, und der Läufer geht nach c5.",
        "hi": "f6 e5 के प्यादे को चुनौती देता है और ऊँट c5 जाता है।"}}
# Siberiana autoral (J1-6): plano próprio, reconhecimento …Dc7,
# notas que ensinam ameaça (…Dc7/…Cg4 -> mate em h2) e defesa.
SIBERIAN_PLAN = {
    "pt": "Aqui você não ataca primeiro: você se defende. A dama dele vai mirar a casa do mate ao lado do seu rei e o cavalo dele quer saltar para perto dela; o peão lateral impede esse salto, o cavalo que defende a esquina fica onde está e só então você desenvolve e roca.",
    "en": "Here you do not attack first: you defend. His queen will aim at the mate square beside your king and his knight wants to jump near it; the side pawn stops that jump, the knight guarding the corner stays put, and only then do you develop and castle.",
    "es": "Aquí no atacas primero: te defiendes. Su dama apuntará a la casilla de mate junto a tu rey y su caballo querrá saltar cerca; el peón lateral impide ese salto, el caballo que defiende la esquina se queda y solo entonces desarrollas y enrocas.",
    "fr": "Ici tu n'attaques pas d'abord : tu te défends. Sa dame visera la case de mat près de ton roi et son cavalier voudra sauter près d'elle ; le pion latéral empêche ce saut, le cavalier qui défend le coin reste en place, et seulement alors tu développes et tu roques.",
    "ru": "Здесь вы не атакуете первым: вы защищаетесь. Его ферзь нацелится на поле мата рядом с вашим королём, а его конь захочет прыгнуть рядом; боковая пешка мешает этому прыжку, конь, защищающий угол, остаётся на месте, и только потом вы развиваетесь и рокируете.",
    "de": "Hier greifst du nicht zuerst an: Du verteidigst. Seine Dame wird auf das Mattfeld neben deinem König zielen und sein Springer will daneben springen; der Seitenbauer verhindert diesen Sprung, der Springer, der die Ecke verteidigt, bleibt stehen, und erst dann entwickelst du und rochierst.",
    "hi": "यहाँ आप पहले हमला नहीं करते: आप बचाव करते हैं। उसकी रानी आपके राजा के पास मात वाले खाने पर निशाना लगाएगी और उसका घोड़ा पास कूदना चाहेगा; किनारे का प्यादा वह छलांग रोकता है, कोने की रक्षा करने वाला घोड़ा वहीं रहता है, और तभी आप विकसित करके कैसल करते हैं।"}
SIBERIAN_RECOGNITION = {
    "pt": "Sinal desta linha: ele joga Qc7 mirando h2, a casa do mate ao lado do seu rei — é a Armadilha Siberiana. A defesa é h3, impedindo …Ng4; nunca capture em d4 com o cavalo de f3, que é quem defende h2.",
    "en": "Sign of this line: he plays Qc7 aiming at h2, the mate square beside your king — this is the Siberian Trap. The defence is h3, stopping …Ng4; never take on d4 with the f3 knight, which is the piece guarding h2.",
    "es": "Señal de esta línea: juega Qc7 apuntando a h2, la casilla de mate junto a tu rey — es la Trampa siberiana. La defensa es h3, impidiendo …Ng4; nunca captures en d4 con el caballo de f3, que defiende h2.",
    "fr": "Signe de cette ligne : il joue Qc7 en visant h2, la case de mat près de ton roi — c'est le Piège sibérien. La défense est h3, empêchant …Ng4 ; ne capture jamais en d4 avec le cavalier de f3, qui défend h2.",
    "ru": "Признак этой линии: он играет Qc7, целясь в h2, поле мата рядом с вашим королём, — это Сибирская ловушка. Защита — h3, мешающая …Ng4; никогда не берите на d4 конём с f3, который защищает h2.",
    "de": "Zeichen dieser Linie: Er spielt Qc7 und zielt auf h2, das Mattfeld neben deinem König — das ist die Sibirische Falle. Die Verteidigung ist h3 und verhindert …Ng4; schlage nie auf d4 mit dem Springer von f3, der h2 verteidigt.",
    "hi": "इस लाइन का संकेत: वह आपके राजा के पास मात वाले खाने h2 पर निशाना लगाकर Qc7 खेलता है — यही साइबेरियाई जाल है। बचाव h3 है, जो …Ng4 रोकता है; f3 के घोड़े से d4 पर कभी न लें, वही h2 की रक्षा करता है।"}
SIBERIAN_NOTES = {
    "pt": ["Ocupe o centro: a Siciliana começa e você quer desenvolvimento rápido, mas de olho na esquina do seu rei.",
           "Abra o centro com d4: ele pega o peão e o centro abre para o seu desenvolvimento.",
           "Ofereça c3: se ele pegar, seu cavalo recaptura desenvolvendo e o centro fica seu.",
           "Recapture com o cavalo desenvolvendo: esse cavalo vai defender a esquina do mate — lembre disso.",
           "Desenvolva o cavalo para f3: ele defende h2, a casa do mate. Nunca capture em d4 com ele, ou h2 fica sem defensor.",
           "Bispo para c4 mirando f7, mas sem pressa de atacar: a dama dele vem mirar h2 e a defesa vem primeiro.",
           "h3 é a defesa: o peão impede …Ng4, o salto que fecharia o mate em h2 com a dama dele na diagonal. Sem h3, …Ng4 ameaça Dh2#."],
    "en": ["Take the centre: the Sicilian begins and you want fast development, with an eye on your king's corner.",
           "Open the centre with d4: he takes the pawn and the centre opens for your development.",
           "Offer c3: if he takes it, your knight recaptures with development and the centre is yours.",
           "Recapture with the knight while developing: that knight will guard the mate corner — remember it.",
           "Develop the knight to f3: it guards h2, the mate square. Never take on d4 with it, or h2 loses its defender.",
           "Bishop to c4 aiming at f7, but no hurry to attack: his queen is coming to aim at h2 and defence comes first.",
           "h3 is the defence: the pawn stops …Ng4, the jump that would close the mate on h2 with his queen on the diagonal. Without h3, …Ng4 threatens Qh2#."],
    "es": ["Ocupa el centro: empieza la Siciliana y quieres desarrollo rápido, con un ojo en la esquina de tu rey.",
           "Abre el centro con d4: él toma el peón y el centro se abre para tu desarrollo.",
           "Ofrece c3: si lo toma, tu caballo recaptura desarrollando y el centro es tuyo.",
           "Recaptura con el caballo desarrollando: ese caballo defenderá la esquina del mate, recuérdalo.",
           "Desarrolla el caballo a f3: defiende h2, la casilla de mate. Nunca captures en d4 con él o h2 queda sin defensor.",
           "Alfil a c4 apuntando a f7, sin prisa por atacar: su dama viene a apuntar a h2 y la defensa va primero.",
           "h3 es la defensa: el peón impide …Ng4, el salto que cerraría el mate en h2 con su dama en la diagonal. Sin h3, …Ng4 amenaza Qh2#."],
    "fr": ["Occupe le centre : la Sicilienne commence et tu veux un développement rapide, un œil sur le coin de ton roi.",
           "Ouvre le centre avec d4 : il prend le pion et le centre s'ouvre pour ton développement.",
           "Propose c3 : s'il le prend, ton cavalier reprend en développant et le centre est à toi.",
           "Reprends avec le cavalier en développant : ce cavalier défendra le coin du mat, souviens-t'en.",
           "Développe le cavalier en f3 : il défend h2, la case de mat. Ne capture jamais en d4 avec lui, ou h2 perd son défenseur.",
           "Fou en c4 visant f7, sans hâte d'attaquer : sa dame vient viser h2 et la défense passe d'abord.",
           "h3 est la défense : le pion empêche …Ng4, le saut qui fermerait le mat en h2 avec sa dame sur la diagonale. Sans h3, …Ng4 menace Qh2#."],
    "ru": ["Займите центр: начинается сицилианская, и вам нужно быстрое развитие, с оглядкой на угол вашего короля.",
           "Вскройте центр ходом d4: он берёт пешку, и центр открывается для вашего развития.",
           "Предложите c3: если он возьмёт, ваш конь отыграет с развитием, и центр ваш.",
           "Отыграйте конём с развитием: этот конь будет защищать угол мата — запомните это.",
           "Развейте коня на f3: он защищает h2, поле мата. Никогда не берите им на d4, иначе h2 останется без защитника.",
           "Слон на c4 с прицелом на f7, но без спешки атаковать: его ферзь идёт целиться в h2, и защита прежде всего.",
           "h3 — защита: пешка мешает …Ng4, прыжку, который закрыл бы мат на h2 при его ферзе на диагонали. Без h3 ход …Ng4 грозит Qh2#."],
    "de": ["Besetze das Zentrum: Die Sizilianische beginnt und du willst schnelle Entwicklung, mit Blick auf die Ecke deines Königs.",
           "Öffne das Zentrum mit d4: Er nimmt den Bauern und das Zentrum öffnet sich für deine Entwicklung.",
           "Biete c3 an: Nimmt er, schlägt dein Springer mit Entwicklung zurück und das Zentrum gehört dir.",
           "Schlage mit dem Springer zurück und entwickle dabei: Dieser Springer wird die Mattecke verteidigen — merk dir das.",
           "Entwickle den Springer nach f3: Er verteidigt h2, das Mattfeld. Schlage nie mit ihm auf d4, sonst verliert h2 seinen Verteidiger.",
           "Läufer nach c4 mit Ziel f7, aber ohne Eile beim Angriff: Seine Dame kommt, um auf h2 zu zielen, und Verteidigung geht vor.",
           "h3 ist die Verteidigung: Der Bauer verhindert …Ng4, den Sprung, der das Matt auf h2 mit seiner Dame auf der Diagonale schließen würde. Ohne h3 droht …Ng4 mit Qh2#."],
    "hi": ["केंद्र लें: सिसिलियन शुरू होती है और आप तेज़ विकास चाहते हैं, अपने राजा के कोने पर नज़र रखकर।",
           "d4 से केंद्र खोलें: वह प्यादा लेता है और केंद्र आपके विकास के लिए खुलता है।",
           "c3 पेश करें: अगर वह ले, तो आपका घोड़ा विकास के साथ वापस लेता है और केंद्र आपका है।",
           "विकास के साथ घोड़े से वापस लें: वही घोड़ा मात वाले कोने की रक्षा करेगा — याद रखें।",
           "घोड़े को f3 पर विकसित करें: वह मात वाले खाने h2 की रक्षा करता है। उससे d4 पर कभी न लें, वरना h2 बिना रक्षक रह जाएगा।",
           "ऊँट c4 पर f7 पर निशाना लगाकर, लेकिन हमले की जल्दी नहीं: उसकी रानी h2 पर निशाना लगाने आ रही है और बचाव पहले है।",
           "h3 बचाव है: प्यादा …Ng4 रोकता है, वह छलांग जो विकर्ण पर उसकी रानी के साथ h2 पर मात बंद कर देती। h3 के बिना …Ng4 से Qh2# की धमकी है।"],
}
SIBERIAN_REPLY_NOTES = {
    "pt": ["Ele joga a Siciliana e disputa o centro de lado, sem entregar o peão central de graça.",
           "Ele aceita o gambito: é o preço do seu desenvolvimento rápido.",
           "Ele aceita o gambito outra vez e pega o segundo peão oferecido: agora seu cavalo recaptura desenvolvendo.",
           "Ele desenvolve o cavalo pressionando o centro: fique de olho em quem defende sua esquina.",
           "Ele joga e6: abre caminho para o bispo dele e prepara d5; a dama ainda pode vir mirar a casa do mate ao lado do seu rei — fique de olho.",
           "Ele joga Qc7 mirando h2: a ameaça é …Ng4 e mate em h2. Defenda agora, antes de desenvolver mais.",
           "Ele desenvolve o cavalo, mas o salto para perto do seu rei já está impedido pelo seu peão lateral: agora sim, roque e desenvolva."],
    "en": ["He plays the Sicilian and fights for the centre from the side, without giving the centre pawn away.",
           "He accepts the pawn: that is the price of your fast development.",
           "He takes the second offered pawn: now your knight recaptures with development.",
           "He develops the knight pressuring the centre: keep an eye on who guards your corner.",
           "He plays e6: it opens a path for his bishop and prepares d5; the queen can still come aiming at the mate square beside your king — keep an eye out.",
           "He plays Qc7 aiming at h2: the threat is …Ng4 and mate on h2. Defend now, before developing more.",
           "He develops the knight, but the jump near your king is already stopped by your side pawn: now castle and develop."],
    "es": ["Juega la Siciliana y disputa el centro de lado, sin entregar el peón central gratis.",
           "Acepta el peón: es el precio de tu desarrollo rápido.",
           "Toma el segundo peón ofrecido: ahora tu caballo recaptura desarrollando.",
           "Desarrolla el caballo presionando el centro: vigila quién defiende tu esquina.",
           "Juega e6: abre camino a su alfil y prepara d5; la dama aún puede venir apuntando a la casilla de mate junto a tu rey, vigila.",
           "Juega Qc7 apuntando a h2: la amenaza es …Ng4 y mate en h2. Defiende ahora, antes de desarrollar más.",
           "Desarrolla el caballo, pero el salto cerca de tu rey ya está impedido por tu peón lateral: ahora sí, enroca y desarrolla."],
    "fr": ["Il joue la Sicilienne et dispute le centre de côté, sans donner le pion central gratuitement.",
           "Il accepte le pion : c'est le prix de ton développement rapide.",
           "Il prend le deuxième pion offert : maintenant ton cavalier reprend en développant.",
           "Il développe le cavalier en pressant le centre : surveille qui défend ton coin.",
           "Il joue e6 : cela ouvre le chemin à son fou et prépare d5 ; la dame peut encore venir viser la case de mat près de ton roi, surveille.",
           "Il joue Qc7 en visant h2 : la menace est …Ng4 et mat en h2. Défends maintenant, avant de développer davantage.",
           "Il développe le cavalier, mais le saut près de ton roi est déjà empêché par ton pion latéral : maintenant roque et développe."],
    "ru": ["Он играет сицилианскую и борется за центр сбоку, не отдавая центральную пешку даром.",
           "Он принимает пешку: это цена вашего быстрого развития.",
           "Он берёт вторую предложенную пешку: теперь ваш конь отыгрывает с развитием.",
           "Он развивает коня, давя на центр: следите, кто защищает ваш угол.",
           "Он играет e6: открывает путь своему слону и готовит d5; ферзь всё ещё может прийти с прицелом на поле мата рядом с вашим королём — следите.",
           "Он играет Qc7, целясь в h2: угроза — …Ng4 и мат на h2. Защищайтесь сейчас, до дальнейшего развития.",
           "Он развивает коня, но прыжок рядом с вашим королём уже остановлен вашей боковой пешкой: теперь рокируйте и развивайтесь."],
    "de": ["Er spielt Sizilianisch und kämpft von der Seite ums Zentrum, ohne den Zentrumsbauern umsonst zu geben.",
           "Er nimmt den Bauern an: Das ist der Preis deiner schnellen Entwicklung.",
           "Er nimmt den zweiten angebotenen Bauern: Jetzt schlägt dein Springer mit Entwicklung zurück.",
           "Er entwickelt den Springer und drückt aufs Zentrum: Achte darauf, wer deine Ecke verteidigt.",
           "Er spielt e6: Das öffnet seinem Läufer den Weg und bereitet d5 vor; die Dame kann noch mit Ziel Mattfeld neben deinem König kommen — achte darauf.",
           "Er spielt Qc7 und zielt auf h2: Die Drohung ist …Ng4 und Matt auf h2. Verteidige jetzt, bevor du weiter entwickelst.",
           "Er entwickelt den Springer, aber der Sprung nahe deinem König ist schon durch deinen Seitenbauern gestoppt: Jetzt rochiere und entwickle."],
    "hi": ["वह सिसिलियन खेलकर किनारे से केंद्र के लिए लड़ता है, केंद्रीय प्यादा मुफ़्त दिए बिना।",
           "वह प्यादा स्वीकार करता है: यही आपके तेज़ विकास की कीमत है।",
           "वह दूसरा पेश किया प्यादा लेता है: अब आपका घोड़ा विकास के साथ वापस लेता है।",
           "वह केंद्र पर दबाव डालते हुए घोड़ा विकसित करता है: नज़र रखें कि आपके कोने की रक्षा कौन करता है।",
           "वह e6 खेलता है: यह उसके ऊँट का रास्ता खोलकर d5 तैयार करता है; रानी अभी भी आपके राजा के पास मात वाले खाने पर निशाना लगाकर आ सकती है — नज़र रखें।",
           "वह h2 पर निशाना लगाकर Qc7 खेलता है: धमकी …Ng4 और h2 पर मात है। और विकसित करने से पहले अभी बचाव करें।",
           "वह घोड़ा विकसित करता है, लेकिन आपके राजा के पास की छलांग आपके किनारे के प्यादे से पहले ही रुकी है: अब कैसल करके विकसित करें।"],
}
SIBERIAN_HINTS = {
    "gambit:smith-morra:06": {
        "pt": "Há ameaça de mate na esquina do seu rei em poucos lances: gastar o lance atacando chega tarde; a prioridade é fechar essa ameaça mantendo a esquina defendida.",
        "en": "There is a mate threat in your king's corner within a few moves: spending the move attacking comes too late; the priority is closing that threat while keeping the corner guarded.",
        "es": "Hay amenaza de mate en la esquina de tu rey en pocas jugadas: gastar la jugada atacando llega tarde; la prioridad es cerrar esa amenaza manteniendo la esquina defendida.",
        "fr": "Il y a une menace de mat dans le coin de ton roi en quelques coups : dépenser le coup à attaquer arrive trop tard ; la priorité est de fermer cette menace en gardant le coin défendu.",
        "ru": "Есть угроза мата в углу вашего короля через несколько ходов: потратить ход на атаку — поздно; приоритет — закрыть угрозу, сохраняя угол защищённым.",
        "de": "Es gibt eine Mattdrohung in der Ecke deines Königs in wenigen Zügen: Den Zug zum Angreifen zu verbrauchen kommt zu spät; Priorität ist, diese Drohung zu schließen und die Ecke verteidigt zu halten.",
        "hi": "कुछ चालों में आपके राजा के कोने में मात की धमकी है: चाल हमले में खर्च करना देर करेगा; प्राथमिकता कोना सुरक्षित रखते हुए वह धमकी बंद करना है।"},
    "gambit:smith-morra:07": {
        "pt": "A ameaça na esquina já está fechada: as linhas do centro vão abrir, e ficar no meio delas custa mais que um lance de ataque.",
        "en": "The corner threat is already closed: the central lines are about to open, and staying in their middle costs more than an attacking move.",
        "es": "La amenaza en la esquina ya está cerrada: las líneas del centro van a abrirse, y quedarse en medio de ellas cuesta más que una jugada de ataque.",
        "fr": "La menace dans le coin est déjà fermée : les lignes du centre vont s'ouvrir, et rester au milieu coûte plus qu'un coup d'attaque.",
        "ru": "Угроза в углу уже закрыта: центральные линии вот-вот откроются, и оставаться посреди них дороже атакующего хода.",
        "de": "Die Drohung in der Ecke ist schon geschlossen: Die Zentrallinien öffnen sich gleich, und in ihrer Mitte zu bleiben kostet mehr als ein Angriffszug.",
        "hi": "कोने की धमकी पहले से बंद है: केंद्र की लाइनें खुलने वाली हैं, और उनके बीच रहना हमले की चाल से अधिक खर्च करता है।"},
    "gambit:smith-morra:08": {
        "pt": "Seu rei já está abrigado e a esquina defendida: pressão no centro e na coluna aberta é o plano, sem desfazer a defesa.",
        "en": "Your king is already sheltered and the corner guarded: pressure in the centre and on the open file is the plan, without undoing the defence.",
        "es": "Tu rey ya está abrigado y la esquina defendida: presión en el centro y en la columna abierta es el plan, sin deshacer la defensa.",
        "fr": "Ton roi est déjà abrité et le coin défendu : pression au centre et sur la colonne ouverte est le plan, sans défaire la défense.",
        "ru": "Ваш король уже укрыт, а угол защищён: давление в центре и на открытой линии — план, не разрушая защиту.",
        "de": "Dein König ist schon geschützt und die Ecke verteidigt: Druck im Zentrum und auf der offenen Linie ist der Plan, ohne die Verteidigung aufzugeben.",
        "hi": "आपका राजा पहले से सुरक्षित है और कोना रक्षित है: बचाव तोड़े बिना केंद्र और खुली फ़ाइल पर दबाव योजना है।"},
    "gambit:smith-morra:09": {
        "pt": "Há uma coluna aberta contra o centro dele: pressão pesada nela cria ameaça atrás de ameaça.",
        "en": "There is an open file against his centre: heavy pressure on it creates threat after threat.",
        "es": "Hay una columna abierta contra su centro: presión pesada en ella crea amenaza tras amenaza.",
        "fr": "Il y a une colonne ouverte contre son centre : une pression lourde dessus crée menace après menace.",
        "ru": "Есть открытая линия против его центра: тяжёлое давление на ней создаёт угрозу за угрозой.",
        "de": "Es gibt eine offene Linie gegen sein Zentrum: Schwerer Druck darauf schafft Drohung nach Drohung.",
        "hi": "उसके केंद्र के विरुद्ध खुली फ़ाइल है: उस पर भारी दबाव धमकी पर धमकी बनाता है।"},
    "gambit:smith-morra:10": {
        "pt": "Falta material seu entrar no jogo mirando o centro, sem desfazer a defesa da esquina.",
        "en": "Some of your material still has to join the game aiming at the centre, without undoing the corner defence.",
        "es": "Falta material tuyo por entrar en juego apuntando al centro, sin deshacer la defensa de la esquina.",
        "fr": "Il reste de ton matériel à entrer en jeu en visant le centre, sans défaire la défense du coin.",
        "ru": "Части вашего материала ещё предстоит вступить в игру с прицелом на центр, не разрушая защиту угла.",
        "de": "Ein Teil deines Materials muss noch mit Ziel Zentrum ins Spiel kommen, ohne die Eckenverteidigung aufzugeben.",
        "hi": "आपकी कुछ सामग्री को कोने का बचाव तोड़े बिना केंद्र पर निशाना लगाकर खेल में आना बाकी है।"},
}
for _ex_id, _hints in SIBERIAN_HINTS.items():
    HINT_OVERRIDES[_ex_id] = _hints


def _square_name(sq):
    return chess.square_name(sq)


VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
          chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def _material(board, color):
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1)
               for p in board.piece_map().values())


def _file_pawns(board, file_index, color):
    """(peões próprios, peões dele) na coluna, na posição dada.

    Volta 4 (J1-2): "coluna aberta" só sem peão nenhum na coluna;
    sem peão próprio e com peão dele é semiaberta; com peão próprio
    não é nenhuma das duas — a nota troca pelo fato real do lance.
    """
    own = enemy = 0
    for sq, p in board.piece_map().items():
        if p.piece_type == chess.PAWN and \
                chess.square_file(sq) == file_index:
            if p.color == color:
                own += 1
            else:
                enemy += 1
    return own, enemy


def _developed(board, color):
    home = 0 if color == chess.WHITE else 7
    return sum(1 for sq, p in board.piece_map().items()
               if p.color == color
               and p.piece_type in (chess.KNIGHT, chess.BISHOP)
               and chess.square_rank(sq) != home)


def _move_facts(board, move):
    piece = board.piece_at(move.from_square)
    captured = board.piece_at(move.to_square)
    if board.is_en_passant(move):
        captured = chess.Piece(chess.PAWN, not piece.color)
    san = board.san(move)
    after = board.copy()
    after.push(move)
    attacks = []
    defends = []
    for sq in after.attacks(move.to_square):
        target = after.piece_at(sq)
        if target and target.color != piece.color:
            attacks.append((target.piece_type, sq))
        elif target and target.color == piece.color and sq != move.to_square:
            defends.append((target.piece_type, sq))
    _ek = board.king(not piece.color)
    attacks.sort(key=lambda item: (
        -VALUES[item[0]],
        chess.square_distance(item[1], _ek) if _ek is not None else 9))
    defends.sort(key=lambda item: -VALUES[item[0]])
    # Peças próprias atacadas antes/depois (defesa real do lance).
    def attacked_own(bd, color):
        out = {}
        for sq, p in bd.piece_map().items():
            if p.color == color and bd.attackers(not color, sq):
                out[sq] = p.piece_type
        return out
    # Linha aberta pelo lance: peça deslizante própria que passa a
    # atacar através da casa de origem.
    opens_diag = opens_file = False
    if piece.piece_type == chess.PAWN or captured:
        for sq, p in after.piece_map().items():
            if p.color != piece.color or sq == move.to_square:
                continue
            # Volta 4: diagonal/coluna abre de verdade quando a
            # deslizante passa a atacar ALÉM da casa de origem
            # (d4 abre a diagonal do bispo de c1, mesmo ele já
            # defendendo d2 antes).
            df = chess.square_file(move.from_square) - chess.square_file(sq)
            dr = chess.square_rank(move.from_square) - chess.square_rank(sq)
            if df == 0 and dr == 0:
                continue
            step_f = (df > 0) - (df < 0)
            step_r = (dr > 0) - (dr < 0)
            beyond = []
            f = chess.square_file(move.from_square) + step_f
            r = chess.square_rank(move.from_square) + step_r
            while 0 <= f < 8 and 0 <= r < 8:
                beyond.append(chess.square(f, r))
                f += step_f
                r += step_r
            gained = any(t in after.attacks(sq)
                         and t not in board.attacks(sq) for t in beyond)
            if not gained:
                continue
            if p.piece_type in (chess.BISHOP, chess.QUEEN) and \
                    abs(df) == abs(dr):
                opens_diag = True
            if p.piece_type in (chess.ROOK, chess.QUEEN) and \
                    (df == 0 or dr == 0):
                opens_file = True
    king_sq = after.king(not piece.color)
    own_king_sq = after.king(piece.color)
    pawn_shield = False
    if piece.piece_type == chess.PAWN and own_king_sq is not None:
        kf = chess.square_file(own_king_sq)
        tf = chess.square_file(move.to_square)
        rank = chess.square_rank(move.to_square)
        home_rank = 2 if piece.color == chess.WHITE else 5
        same_side = (kf >= 4 and tf >= 5) or (kf <= 3 and tf <= 2)
        if rank == home_rank and same_side:
            pawn_shield = True
        if chess.square_distance(move.to_square, own_king_sq) <= 1:
            pawn_shield = True
    return {
        "piece": piece, "captured": captured, "san": san, "after": after,
        "check": after.is_check(), "mate": after.is_checkmate(),
        "castle": board.is_castling(move),
        "promotion": bool(move.promotion),
        "attacks": attacks, "defends": defends,
        "develop": piece.piece_type in (chess.KNIGHT, chess.BISHOP)
        and chess.square_rank(move.from_square) in (0, 7),
        "center": chess.square_name(move.to_square) in ("d4", "e4", "d5", "e5"),
        "pawn_break": piece.piece_type == chess.PAWN and any(
            t == chess.PAWN and _square_name(sq) in ("d4", "e4", "d5", "e5")
            for t, sq in attacks),
        "pawn_shield": pawn_shield,
        "retreat": (chess.square_rank(move.to_square)
                    - chess.square_rank(move.from_square))
                   * (1 if piece.color == chess.WHITE else -1) < 0
                   and bool(board.attackers(not piece.color, move.from_square)),
        # Volta 4: aberta = sem peão nenhum; semiaberta = sem peão
        # próprio e com peão dele na coluna de destino.
        "rook_file": piece.piece_type in (chess.ROOK, chess.QUEEN)
        and _file_pawns(after, chess.square_file(move.to_square),
                        piece.color) == (0, 0),
        "rook_semi": piece.piece_type in (chess.ROOK, chess.QUEEN)
        and _file_pawns(after, chess.square_file(move.to_square),
                        piece.color)[0] == 0
        and _file_pawns(after, chess.square_file(move.to_square),
                        piece.color)[1] > 0,
        "opens_diag": opens_diag, "opens_file": opens_file,
        "outpost": piece.piece_type in (chess.KNIGHT, chess.BISHOP)
        and (chess.square_rank(move.to_square) >= 4
             if piece.color == chess.WHITE
             else chess.square_rank(move.to_square) <= 3)
        and any(after.piece_at(sq) and after.piece_at(sq).piece_type == chess.PAWN
                for sq in after.attackers(piece.color, move.to_square)),
        "king_near": king_sq is not None
        and chess.square_distance(move.to_square, king_sq) <= 2,
        "en_prise": bool(after.attackers(not piece.color, move.to_square))
        and VALUES[piece.piece_type] >= 3,
        "attacked_before": attacked_own(board, piece.color),
        "attacked_after": attacked_own(after, piece.color),
    }


def _cap(text):
    return text[0].upper() + text[1:] if text else text


def _frame(frames, seed):
    if isinstance(frames, str):
        return frames
    return frames[seed % len(frames)]


def _seed(*parts):
    value = 0
    for part in parts:
        for ch in str(part):
            value = (value * 31 + ord(ch)) % 1000003
    return value


def _see(board, move):
    """Troca simplificada na casa de destino: ganho líquido de quem
    move se o adversário capturar com a peça mais barata e a troca
    seguir. Negativo = material oferecido de verdade."""
    piece = board.piece_at(move.from_square)
    captured = board.piece_at(move.to_square)
    gain = VALUES[captured.piece_type] if captured else 0
    if board.is_en_passant(move):
        gain = 1
    after = board.copy()
    after.push(move)
    attackers = sorted(
        (VALUES[after.piece_at(sq).piece_type], sq)
        for sq in after.attackers(not piece.color, move.to_square))
    if not attackers:
        return gain
    cheapest, atk_sq = attackers[0]
    defenders = sorted(
        VALUES[after.piece_at(sq).piece_type]
        for sq in after.attackers(piece.color, move.to_square))
    if not defenders:
        return gain - VALUES[piece.piece_type]
    # Ele captura com a mais barata; você recaptura com a mais barata.
    if cheapest >= VALUES[piece.piece_type]:
        return gain
    return gain - VALUES[piece.piece_type] + cheapest


def _hanging(board, color):
    """Peça própria valiosa atacada por peça mais barata (oferecida)."""
    out = []
    for sq, p in board.piece_map().items():
        if p.color != color or p.piece_type in (chess.KING, chess.PAWN):
            continue
        attackers = [board.piece_at(a) for a in
                     board.attackers(not color, sq)]
        if attackers and min(VALUES[a.piece_type] for a in attackers) \
                < VALUES[p.piece_type]:
            out.append((VALUES[p.piece_type], sq, p))
    out.sort(reverse=True)
    return out


def _pin(board, move):
    """Lance deslizante que crava peça adversária contra rei/dama."""
    piece = board.piece_at(move.from_square)
    if piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        return False
    after = board.copy()
    after.push(move)
    df = chess.square_file(move.to_square) - chess.square_file(move.from_square)
    dr = chess.square_rank(move.to_square) - chess.square_rank(move.from_square)
    if df == 0 and dr == 0:
        return False
    step_f = (df > 0) - (df < 0)
    step_r = (dr > 0) - (dr < 0)
    f, r = chess.square_file(move.to_square), chess.square_rank(move.to_square)
    seen_enemy = None
    while True:
        f += step_f
        r += step_r
        if not (0 <= f < 8 and 0 <= r < 8):
            return False
        target = after.piece_at(chess.square(f, r))
        if target is None:
            continue
        if seen_enemy is None:
            if target.color == piece.color:
                return False
            seen_enemy = target
            continue
        return target.color != piece.color and target.piece_type in (
            chess.KING, chess.QUEEN)
    return False


def _intention(board, move, facts, context):
    """Categoria de intenção do lance + propósito + porquê agora.

    context: variant, idea, key (tecer ideia), next_san, next_reply
    (UCI da resposta dele na linha), ply, divergence."""
    piece = facts["piece"]
    captured = facts["captured"]
    color = piece.color
    see = _see(board, move)
    next_reply = (context or {}).get("next_reply")
    # Material oferecido fora da casa do lance e capturado na resposta
    # da linha (Muzio: roque deixando o cavalo; gambitos de peão).
    hanging = None
    after = facts["after"]
    for _value, sq, p in _hanging(after, color):
        if sq == move.to_square:
            continue
        if next_reply and chess.Move.from_uci(next_reply).to_square == sq:
            hanging = (sq, p)
            break
    king_can_capture = bool(after.attackers(not color, move.to_square)) and \
        any(after.piece_at(sq).piece_type == chess.KING
            for sq in after.attackers(not color, move.to_square))
    material_before = _material(board, color)
    material_after = _material(after, color)
    if facts["mate"]:
        category = "mate"
    elif facts["castle"] and hanging:
        category = "castle_sac"
    elif facts["castle"]:
        category = "castle"
    elif facts["promotion"]:
        category = "promotion"
    elif see <= -2 and king_can_capture:
        category = "sacrifice_king"
    elif see <= -2 or (see == -1 and (facts["check"] or facts["king_near"])):
        category = "sacrifice"
    elif captured and facts["check"]:
        category = "capture_check"
    elif captured:
        if material_before < 0 and VALUES[captured.piece_type] >= 1:
            # Volta 4: recuperação só é "o material volta" com a
            # contagem após o lance >= a dele; abaixo é parcial.
            category = ("capture_recover" if material_after >= 0
                        else "capture_partial")
        elif facts["opens_file"] or facts["opens_diag"]:
            category = "capture_open"
        elif facts["center"]:
            category = "capture_center"
        elif _captured_defended_weak(board, move):
            category = "capture_deflect"
        else:
            category = "capture"
    elif facts["check"]:
        category = "check"
    elif piece.piece_type == chess.PAWN and see <= -1:
        category = "pawn_offer"
    elif facts["pawn_shield"]:
        category = "pawn_shield"
    elif piece.piece_type == chess.PAWN and facts["center"]:
        category = "pawn_center"
    elif facts["pawn_break"]:
        category = "pawn_break"
    elif piece.piece_type == chess.PAWN:
        category = "pawn_advance"
    elif _pin(board, move):
        category = "develop_pin"
    elif facts["develop"]:
        category = "develop"
    elif piece.piece_type == chess.QUEEN and \
            chess.square_file(move.to_square) in (2, 3, 4, 5):
        category = "queen_center"
    elif facts["rook_file"]:
        category = "rook_file"
    elif facts["rook_semi"]:
        category = "rook_semi"
    elif piece.piece_type == chess.KING:
        category = "king_move"
    elif facts["retreat"]:
        category = "retreat"
    elif facts["outpost"]:
        category = "outpost"
    elif facts["attacks"]:
        category = "move_attack"
    elif any(sq in facts["attacked_before"] for _t, sq in facts["defends"]):
        category = "move_defend"
    else:
        category = "move_improve"
    return {"category": category, "see": see, "hanging": hanging,
            "material_before": material_before,
            "material_after": material_after}


def _captured_defended_weak(board, move):
    captured = board.piece_at(move.to_square)
    if captured is None:
        return False
    enemy_king = board.king(captured.color)
    for sq in board.attacks(move.to_square):
        if enemy_king is not None and \
                chess.square_distance(sq, enemy_king) <= 1:
            return True
        if chess.square_name(sq) in ("d4", "e4", "d5", "e5"):
            return True
    return False


TARGET_NAMES = {
    "pt": {"p": "o peão", "n": "o cavalo", "b": "o bispo",
           "r": "a torre", "q": "a dama", "k": "o rei"},
    "en": {"p": "the pawn", "n": "the knight", "b": "the bishop",
           "r": "the rook", "q": "the queen", "k": "the king"},
    "es": {"p": "el peón", "n": "el caballo", "b": "el alfil",
           "r": "la torre", "q": "la dama", "k": "el rey"},
    "fr": {"p": "le pion", "n": "le cavalier", "b": "le fou",
           "r": "la tour", "q": "la dame", "k": "le roi"},
    "ru": {"p": "пешку", "n": "коня", "b": "слона",
           "r": "ладью", "q": "ферзя", "k": "короля"},
    "de": {"p": "den Bauern", "n": "den Springer", "b": "den Läufer",
           "r": "den Turm", "q": "die Dame", "k": "den König"},
    "hi": {"p": "प्यादे", "n": "घोड़े", "b": "ऊँट",
           "r": "रूख", "q": "रानी", "k": "राजा"},
}


def _compensation(after, color, tpl):
    """Compensação real nomeada quando segue material a menos:
    cada cláusula só entra com o predicado dela verdadeiro."""
    if _developed(after, color) > _developed(after, not color):
        return tpl["p_comp_dev"]
    enemy_king = after.king(not color)
    if enemy_king is not None and \
            chess.square_file(enemy_king) in (3, 4) and \
            chess.square_rank(enemy_king) in (0, 7):
        return tpl["p_comp_king"]
    for sq, p in after.piece_map().items():
        if p.color == color and p.piece_type in (chess.ROOK, chess.QUEEN):
            own, enemy = _file_pawns(after, chess.square_file(sq), color)
            if own == 0 and enemy > 0:
                return tpl["p_comp_semi"]
            if own == 0 and enemy == 0:
                return tpl["p_comp_open"]
    return tpl["p_comp_initiative"]


def _purpose(facts, intention, lang, board, move):
    """Cláusula do que muda (obrigatória em captura: o que ela ganha)."""
    tpl = NOTE_T[lang]
    names = PIECE_NAMES[lang]
    piece = facts["piece"]
    # Ataque com tempo / ataque simples (não em sacrifício: lá o
    # ensino é o rei exposto/linha aberta, não tempo na peça).
    if facts["attacks"] and not facts["mate"] and \
            intention["category"] not in ("sacrifice_king", "sacrifice"):
        target_type, target_sq = facts["attacks"][0]
        if target_type == chess.PAWN:
            return tpl["p_attacks_pawn"].format(
                square=_square_name(target_sq))
        if VALUES[target_type] > VALUES[piece.piece_type]:
            return tpl["p_tempo"].format(
                target=TARGET_NAMES[lang][chess.piece_symbol(target_type)],
                square=_square_name(target_sq))
        return tpl["p_attacks"].format(
            target=TARGET_NAMES[lang][chess.piece_symbol(target_type)],
            square=_square_name(target_sq))
    for target_type, target_sq in facts["defends"]:
        if target_sq in facts["attacked_before"]:
            if target_type == chess.PAWN:
                return tpl["p_defends_pawn"].format(
                    square=_square_name(target_sq))
            return tpl["p_defends"].format(
                target=TARGET_NAMES[lang][chess.piece_symbol(target_type)],
                square=_square_name(target_sq))
    after = facts["after"]
    color = piece.color
    # Sacrifício capturando e ainda atrás (Pierce Nxc3): o fato
    # que ensina é a recuperação parcial + compensação, nunca
    # equilíbrio a favor nem só a coluna.
    if intention["category"] in ("sacrifice", "sacrifice_king") and \
            facts["captured"] and intention["material_after"] < 0:
        return tpl["p_material_partial"].format(
            comp=_compensation(after, color, tpl))
    if facts["castle"]:
        rook_file = "f" if chess.square_file(move.to_square) == 6 else "d"
        own, enemy = _file_pawns(after, ord(rook_file) - 97, color)
        if own == 0 and enemy == 0:
            return tpl["p_opens_file"].format(file=rook_file)
        if own == 0:
            return tpl["p_semi_file"].format(file=rook_file)
        # Peão próprio na frente da torre (Evans O-O, peão em f2):
        # nada de coluna aberta — o fato é rei seguro + torre atrás.
        return tpl["p_castle_behind"].format(file=rook_file)
    if facts["opens_file"]:
        file_index = chess.square_file(move.from_square)
        own, enemy = _file_pawns(after, file_index, color)
        if own == 0 and enemy == 0:
            return tpl["p_opens_file"].format(
                file=_square_name(move.from_square)[0])
        if own == 0:
            return tpl["p_semi_file"].format(
                file=_square_name(move.from_square)[0])
        # Peão próprio sobra na coluna (d4/a4/d6: o próprio peão
        # recém-chegado bloqueia a peça pesada) — cai para o fato
        # seguinte (diagonal/centro/espaço), sem afirmar abertura.
    if facts["opens_diag"]:
        return tpl["p_opens_diag"]
    if facts["king_near"] and not facts["mate"]:
        return tpl["p_king_near"]
    if facts["center"]:
        return tpl["p_controls"].format(
            square=_square_name(move.to_square))
    if piece.piece_type == chess.PAWN and (
            chess.square_rank(move.to_square) >= 4
            if piece.color == chess.WHITE
            else chess.square_rank(move.to_square) <= 3):
        return tpl["p_wedge"]
    if facts["captured"]:
        # Volta 4: equilíbrio a favor só com material após >= o
        # dele e nunca numa nota de sacrifício (guarda Pierce).
        if intention["material_after"] >= 0 and \
                intention["category"] not in (
                    "sacrifice", "sacrifice_king", "castle_sac"):
            return tpl["p_material"]
        if intention["material_after"] < 0:
            return tpl["p_material_partial"].format(
                comp=_compensation(after, color, tpl))
        return tpl["p_aim"]
    if piece.piece_type == chess.PAWN:
        return tpl["p_space"]
    return tpl["p_aim"]


def _why(board, move, facts, intention, lang, context, seed):
    tpl = NOTE_T[lang]
    context = context or {}
    if context.get("key") and context.get("idea") and context.get("variant"):
        idea = context["idea"].rstrip(".")
        if idea and not re.match(r"([A-Z][a-h][1-8]|O-O)", idea):
            idea = idea[0].lower() + idea[1:]
        return tpl["why_variant"].format(
            variant=context["variant"], idea=idea)
    options = []
    enemy_king = board.king(not facts["piece"].color)
    if enemy_king is not None and chess.square_file(enemy_king) in (3, 4) \
            and chess.square_rank(enemy_king) in (0, 7):
        options.append(tpl["why_king_center"])
        if board.has_castling_rights(not facts["piece"].color):
            options.append(tpl["why_before_castle"])
    if intention["material_before"] < 0:
        options.append(tpl["why_material_down"])
    def developed(c):
        home = 0 if c == chess.WHITE else 7
        return sum(1 for sq, p in board.piece_map().items()
                   if p.color == c
                   and p.piece_type in (chess.KNIGHT, chess.BISHOP)
                   and chess.square_rank(sq) != home)
    if developed(facts["piece"].color) > developed(not facts["piece"].color):
        options.append(tpl["why_dev_lead"])
    options.append(tpl["why_center_opening"])
    options.append(tpl["why_weak"])
    options.append(tpl["why_race"])
    options.append(tpl["why_window"])
    if context.get("next_san"):
        options.append(tpl["why_next"].format(
            next_san=context["next_san"]))
    if context.get("variant") and context.get("post_divergence"):
        options.append(tpl["why_plan"].format(variant=context["variant"]))
    return options[seed % len(options)] if options else ""


def note_for_move(board, move, lang, context=None):
    """Nota do lance próprio: intenção + o que muda + por que agora."""
    facts = _move_facts(board, move)
    context = context or {}
    intention = _intention(board, move, facts, context)
    tpl = NOTE_T[lang]
    names = PIECE_NAMES[lang]
    seed = _seed(context.get("variant"), context.get("ply"),
                 move.uci(), intention["category"])
    to = _square_name(move.to_square)
    hanging_text = ""
    if intention["hanging"]:
        sq, p = intention["hanging"]
        hanging_text = names[chess.piece_symbol(p.piece_type)] + \
            " " + _square_name(sq)
    main = _frame(tpl[intention["category"]], seed).format(
        piece=names[chess.piece_symbol(facts["piece"].piece_type)],
        to=to, san=facts["san"],
        file=("f" if chess.square_file(move.to_square) == 6 else "d")
        if facts["castle"] else to[0],
        hanging=hanging_text,
        captured=names[chess.piece_symbol(facts["captured"].piece_type)]
        if facts["captured"] else "")
    purpose = _purpose(facts, intention, lang, board, move)
    why = _why(board, move, facts, intention, lang, context, seed // 3)
    text = _cap(main)
    if purpose and purpose.lower() not in text.lower():
        text += "; " + purpose
    if why:
        text += " — " + why
    return text.rstrip(".") + "."


def reply_note_for_move(board, move, lang, prev_move=None,
                        prev_was_capture=False, context=None):
    """Nota da resposta dele: o que ele quer + como o plano responde.
    Sem sufixo de ideia; sinal da linha nomeado quando é o sinal."""
    facts = _move_facts(board, move)
    context = context or {}
    tpl = REPLY_T[lang]
    names = PIECE_NAMES[lang]
    seed = _seed(context.get("variant"), context.get("ply"), move.uci())
    to = _square_name(move.to_square)
    captured = facts["captured"]
    prev_piece = board.piece_at(prev_move.to_square) \
        if prev_move is not None else None
    just_moved = prev_move is not None and prev_move.to_square == move.to_square
    if captured and captured.piece_type == chess.PAWN and just_moved \
            and prev_piece is not None \
            and prev_piece.piece_type == chess.PAWN \
            and not prev_was_capture:
        category = "accept_gambit"
    elif captured and just_moved and prev_was_capture:
        category = "recapture_pawn" if captured.piece_type == chess.PAWN \
            else "recapture"
    elif captured and just_moved and not prev_was_capture and \
            VALUES[captured.piece_type] > VALUES[facts["piece"].piece_type]:
        category = "sacrifice_accepted"
    elif captured and facts["check"]:
        category = "capture_check"
    elif captured and captured.piece_type == chess.PAWN:
        category = "capture_pawn"
    elif captured:
        category = "capture_piece"
    elif facts["check"]:
        category = "check"
    elif facts["castle"]:
        category = "castle"
    elif facts["attacks"]:
        target_type, target_sq = facts["attacks"][0]
        defended = bool(facts["after"].attackers(
            not facts["piece"].color, target_sq))
        category = "attack_def" if defended else "attack_undef"
    elif facts["piece"].piece_type == chess.QUEEN and \
            chess.square_rank(move.from_square) in (0, 7):
        category = "queen_out"
    elif facts["develop"]:
        category = "develop"
    elif facts["piece"].piece_type == chess.PAWN and facts["center"]:
        category = "center"
    elif facts["pawn_shield"]:
        category = "pawn_shield"
    elif facts["pawn_break"]:
        category = "pawn_break"
    elif facts["piece"].piece_type == chess.PAWN:
        category = "pawn"
    elif facts["retreat"]:
        category = "retreat"
    elif facts["piece"].piece_type == chess.KING:
        category = "king"
    else:
        category = "move"
    target_type = target_sq = None
    if category in ("attack_undef", "attack_def") and facts["attacks"]:
        target_type, target_sq = facts["attacks"][0]
    elif captured:
        target_type, target_sq = captured.piece_type, move.to_square
    main = _frame(tpl[category], seed).format(
        piece=names[chess.piece_symbol(facts["piece"].piece_type)],
        to=to,
        target=names[chess.piece_symbol(target_type)]
        if target_type else "",
        square=_square_name(target_sq) if target_sq is not None else to)
    extras = []
    if context.get("signal") and context.get("variant"):
        extras.append(tpl["r_signal"].format(variant=context["variant"]))
    counter = _reply_counter(facts, lang)
    if counter:
        extras.append(counter[0].lower() + counter[1:])
    if context.get("next_san"):
        extras.append(tpl["r_response"].format(
            next_san=context["next_san"]))
    elif category in ("accept_gambit", "sacrifice_accepted",
                      "capture_pawn"):
        extras.append(tpl["r_compensation"])
    text = _cap(main)
    for extra in extras[:2]:
        text += "; " + extra.rstrip(".")
    return text.rstrip(".") + "."


def _reply_counter(facts, lang):
    """Contra-ataque real do aluno após a resposta (especificidade)."""
    after = facts["after"]
    student = not facts["piece"].color
    best = None
    for sq, p in after.piece_map().items():
        if p.color != student or p.piece_type == chess.KING:
            continue
        for target_sq in after.attacks(sq):
            target = after.piece_at(target_sq)
            if target and target.color != student and (
                    VALUES[target.piece_type] >= 3
                    or _square_name(target_sq) in ("d4", "e4", "d5", "e5")):
                score = VALUES[target.piece_type]
                if best is None or score > best[0]:
                    best = (score, p.piece_type, sq,
                            target.piece_type, target_sq)
    if not best:
        return ""
    _score, piece_type, sq, target_type, target_sq = best
    names = PIECE_NAMES[lang]
    return REPLY_T[lang]["r_counter"].format(
        target=names[chess.piece_symbol(target_type)],
        square=_square_name(target_sq),
        piece=names[chess.piece_symbol(piece_type)],
        from_square=_square_name(sq))


# ---------- Dica camada 1 (volta 3) ----------
KING_WORDS = {
    "pt": ("rei",), "en": ("king",), "es": ("rey",), "fr": ("roi",),
    "ru": ("корол",), "de": ("könig",), "hi": ("राजा",),
}


def _hint_objective_category(intention, facts):
    category = intention["category"]
    if category == "mate":
        return "obj_mate"
    if category in ("sacrifice", "sacrifice_king", "castle_sac",
                    "pawn_offer"):
        return "obj_sacrifice"
    if category in ("capture_recover", "capture_partial"):
        return "obj_recover"
    if category in ("capture_open", "rook_file", "rook_semi"):
        return "obj_open_line"
    if category in ("capture_deflect",):
        return "obj_deflect"
    if category in ("castle", "king_move"):
        return "obj_king_safety"
    if category in ("pawn_shield",):
        return "obj_prophylaxis"
    if category in ("pawn_break",):
        return "obj_break"
    if category in ("pawn_center", "queen_center", "capture_center"):
        return "obj_center"
    if category in ("develop", "develop_pin"):
        return "obj_development"
    if category in ("promotion",):
        return "obj_promotion"
    if category in ("retreat",):
        return "obj_regroup"
    if category in ("move_defend",):
        return "obj_defend"
    if facts["attacks"] or facts["check"]:
        return "obj_tempo"
    if facts["king_near"]:
        return "obj_weak"
    return "obj_plan"


def _hint_facts(board, move, facts, intention, lang, context):
    """Fatos verdadeiros da posição ATUAL, abstratos (sem peça/casa),
    pontuados por relevância para o objetivo — genérico não domina."""
    color = facts["piece"].color
    tpl = HINT_T[lang]
    scored = []

    def add(score, key, **params):
        scored.append((score, key, params))

    attacked = [(bool(board.attackers(color, sq)), p)
                for sq, p in board.piece_map().items()
                if p.color == color and p.piece_type != chess.KING
                and board.attackers(not color, sq)]
    if any(not defended for defended, _p in attacked):
        add(90, "fact_attacked_undef")
    elif attacked:
        add(80, "fact_attacked_def")
    own_king = board.king(color)
    enemy_king = board.king(not color)
    if own_king is not None:
        for sq in chess.SquareSet(chess.BB_KING_ATTACKS[own_king]):
            if any(board.piece_at(a) and board.piece_at(a).piece_type
                   in (chess.QUEEN, chess.ROOK)
                   for a in board.attackers(not color, sq)):
                add(95, "fact_mate_threat")
                break
    material = _material(board, color)
    objective = _hint_objective_category(intention, facts)
    if material <= -2:
        add(70 if objective in ("obj_sacrifice", "obj_tempo") else 35,
            "fact_material_down2")
    elif material == -1:
        add(65 if objective in ("obj_sacrifice", "obj_recover",
                                "obj_tempo") else 30,
            "fact_material_down1")
    elif material >= 2:
        add(40, "fact_material_up")
    def king_zone(king_sq):
        if king_sq is None:
            return None
        if chess.square_file(king_sq) in (3, 4) and \
                chess.square_rank(king_sq) in (0, 7):
            return "center"
        if chess.square_file(king_sq) in (1, 2, 6) and \
                chess.square_rank(king_sq) in (0, 7):
            return "corner"
        return None
    if king_zone(enemy_king) == "center":
        add(60 if objective in ("obj_open_line", "obj_sacrifice",
                                "obj_tempo", "obj_center") else 35,
            "fact_enemy_king_center")
    elif king_zone(enemy_king) == "corner":
        add(45, "fact_enemy_king_corner")
    if king_zone(own_king) == "center":
        add(55 if objective == "obj_king_safety" else 30,
            "fact_own_king_center")
    elif king_zone(own_king) == "corner":
        add(25, "fact_own_king_corner")
    # Centro: tensão e controle.
    center = [chess.parse_square(s) for s in ("d4", "e4", "d5", "e5")]
    ours = sum(1 for sq in center if board.attackers(color, sq))
    theirs = sum(1 for sq in center if board.attackers(not color, sq))
    tension = any(
        board.piece_at(sq) and board.piece_at(sq).piece_type == chess.PAWN
        and any(board.piece_at(t) and board.piece_at(t).color != color
                and board.piece_at(t).piece_type == chess.PAWN
                for t in board.attacks(sq))
        for sq in center)
    if tension:
        add(50, "fact_center_tension")
    elif ours > theirs:
        add(40, "fact_center_ours")
    elif theirs > ours:
        add(45, "fact_center_theirs")
    def developed(c):
        home = 0 if c == chess.WHITE else 7
        return sum(1 for sq, p in board.piece_map().items()
                   if p.color == c
                   and p.piece_type in (chess.KNIGHT, chess.BISHOP)
                   and chess.square_rank(sq) != home)
    own_dev, enemy_dev = developed(color), developed(not color)
    if own_dev - enemy_dev >= 2:
        add(55, "fact_dev_lead", own=own_dev, enemy=enemy_dev)
    elif enemy_dev - own_dev >= 2:
        add(55, "fact_dev_lag", own=own_dev, enemy=enemy_dev)
    for file_index in range(8):
        if not any(p.piece_type == chess.PAWN
                   and chess.square_file(sq) == file_index
                   for sq, p in board.piece_map().items()) and any(
                p.color == color and p.piece_type in (chess.ROOK, chess.QUEEN)
                and chess.square_file(sq) == file_index
                for sq, p in board.piece_map().items()):
            add(50 if objective == "obj_open_line" else 35,
                "fact_open_file")
            break
    if enemy_king is not None and any(
            board.attackers(color, sq) and not board.piece_at(sq)
            for sq in chess.SquareSet(chess.BB_KING_ATTACKS[enemy_king])):
        add(50 if objective == "obj_weak" else 35, "fact_weak_king")
    if any(p.color != color and p.piece_type in
           (chess.KNIGHT, chess.BISHOP, chess.QUEEN)
           and (chess.square_rank(sq) <= 3 if color == chess.WHITE
                else chess.square_rank(sq) >= 4)
           for sq, p in board.piece_map().items()):
        add(40, "fact_enemy_advanced")
    if any(p.piece_type == chess.PAWN and p.color == color and
           (chess.square_rank(sq) >= 4 if color == chess.WHITE
            else chess.square_rank(sq) <= 3)
           for sq, p in board.piece_map().items()):
        add(40, "fact_wedge")
    # Último lance dele (contexto da linha): fato específico.
    last = (context or {}).get("last_opponent")
    if last:
        add(75, last)
    scored.sort(key=lambda item: -item[0])
    # Sem nomear o rei quando a solução é lance/roque do rei.
    if facts["piece"].piece_type == chess.KING:
        scored = [item for item in scored
                  if not any(word in _frame(tpl[item[1]], 0).lower()
                             for word in KING_WORDS[lang])]
    return scored


def _last_opponent_key(ucis, ply):
    """Fato abstrato do último lance dele antes do exercício."""
    if ply <= 0:
        return None
    board = chess.Board()
    for uci in ucis[:ply - 1]:
        board.push_uci(uci)
    move = chess.Move.from_uci(ucis[ply - 1])
    facts = _move_facts(board, move)
    prev_own = None
    if ply >= 2:
        probe = chess.Board()
        for uci in ucis[:ply - 2]:
            probe.push_uci(uci)
        prev_own = probe.piece_at(
            chess.Move.from_uci(ucis[ply - 2]).from_square)
    if facts["captured"] and prev_own is not None and \
            prev_own.piece_type == chess.PAWN and \
            facts["captured"].piece_type == chess.PAWN and \
            chess.Move.from_uci(ucis[ply - 2]).to_square == move.to_square:
        return "fact_last_accept"
    if facts["check"]:
        return "fact_last_check"
    if facts["captured"]:
        return "fact_last_capture"
    if facts["develop"] or facts["piece"].piece_type in (
            chess.KNIGHT, chess.BISHOP, chess.QUEEN, chess.ROOK):
        return "fact_last_develop"
    return "fact_last_pawn"


def hint_for_exercise(fen, uci, exercise_id, lang, context=None, extra=0):
    override = HINT_OVERRIDES.get(exercise_id, {})
    if lang in override:
        return override[lang]
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    facts = _move_facts(board, move)
    intention = _intention(board, move, facts, context or {})
    tpl = HINT_T[lang]
    seed = _seed(exercise_id, extra)
    objective_key = _hint_objective_category(intention, facts)
    objective = _frame(tpl[objective_key], seed)
    fact_list = _hint_facts(board, move, facts, intention, lang, context)
    parts = []
    chosen_fact = None
    if fact_list:
        top = fact_list[0][0]
        relevant = [item for item in fact_list if item[0] >= top - 20]
        chosen_fact = relevant[(seed + extra) % len(relevant)] \
            if extra else relevant[seed % len(relevant)]
        _score, key, params = chosen_fact
        parts.append(_frame(tpl[key], seed // 7).format(**params)
                     .rstrip("."))
    parts.append(_cap(objective.rstrip(".")))
    # Segundo fato só se acrescenta informação nova e não repete o
    # genérico dominante; distinto por bloco vem do extra/frame.
    rest = [item for item in fact_list if item is not chosen_fact]
    for offset in range(len(rest)):
        _score, key, params = rest[(seed // 5 + offset) % len(rest)] \
            if rest else (0, None, {})
        if key is None:
            break
        text = _frame(tpl[key], seed // 11).format(**params).rstrip(".")
        if text not in parts and len(parts) < 3:
            parts.append(text)
            break
    return ". ".join(parts) + "."


def divergence_info(ucis, siblings, side, sibling_names):
    """Ply em que a variante se separa da irmã mais próxima."""
    best_prefix = -1
    best_sibling = ""
    for index, other in enumerate(siblings):
        if other is ucis:
            continue
        prefix = 0
        while (prefix < min(len(ucis), len(other))
               and ucis[prefix] == other[prefix]):
            prefix += 1
        if prefix > best_prefix:
            best_prefix = prefix
            best_sibling = sibling_names[index]
    div = max(0, min(best_prefix, len(ucis) - 1))
    own = (div % 2 == 0) == (side == "white")
    # Sinal = lance do adversário; se a divergência é escolha do
    # aluno, o sinal é o lance dele logo antes + a escolha nomeada.
    signal_ply = div - 1 if own and div > 0 else div
    choice_ply = div if own else None
    return {"divergence": div, "signal_ply": signal_ply,
            "choice_ply": choice_ply, "sibling": best_sibling or "—"}


def _san_at(ucis, ply):
    board = chess.Board()
    for uci in ucis[:ply]:
        board.push_uci(uci)
    return board.san(chess.Move.from_uci(ucis[ply]))


def recognition_for_variant(ucis, info, lang):
    san = _san_at(ucis, info["signal_ply"])
    if info["choice_ply"] is not None:
        choice = _san_at(ucis, info["choice_ply"])
        return RECOG_T[lang]["choice"].format(
            san=san, choice=choice, sibling=info["sibling"])
    return RECOG_T[lang]["opp"].format(san=san, sibling=info["sibling"])



# Beta 349 (S8/S9/S10): janela de exercícios com salto 2 e ensino que
# cobre o lance do 1º exercício. Janelas explícitas das variantes que
# tinham salto >2 (tabela S9) e da Siberiana (armadilha a evitar, S10);
# as demais mantêm a janela publicada (FENs intactos). IDs de exercício
# nunca mudam; quem já resolveu mantém resolvido mesmo nas janelas novas.
WINDOW_START = {
    ("evans", "Pierce"): 16,  # S9 deslocada: 8-14 colidem FEN com Principal/Comprometida
    ("scotch", "Dubois-Réti"): 12,  # S9 deslocada: 8/10 colidem com Principal (esperado diverso em 10)
    ("latvian", "Mayet"): 9,
    ("englund", "Blackburne-Hartlaub"): 9,
    ("englund", "Contra Bf4 cedo"): 7,
    ("smith-morra", "Finegold"): 8,
    ("smith-morra", "Formação Escandinava"): 8,
    ("budapest", "Armadilha Kieninger"): 7,
    ("smith-morra", "Armadilha Siberiana (evite o mate)"): 12,
    # Volta 2 (J3-2): mesma janela, mas a linha muda no fim
    # (Qa5 salva a dama; antes Nbc6 perdia a dama sem explicação).
    ("englund", "Mosquito"): 9,
}
TRAP_AVOID = {("smith-morra", "Armadilha Siberiana (evite o mate)")}
# Transposições reais entre variantes irmãs (S32 dentro do gambito):
# mesma posição E mesmo lance esperado em outro bloco; repetição com
# contexto/dica próprios, sem contradição. Fora desta lista, FEN
# repetido dentro do gambito continua erro.
DUP_FEN_ALLOWED = {
    "gambit:latvian:36", "gambit:latvian:37",
    "gambit:englund:37", "gambit:englund:38", "gambit:englund:39",
    "gambit:englund:40", "gambit:englund:41", "gambit:englund:42",
    "gambit:smith-morra:33", "gambit:smith-morra:34",
    "gambit:smith-morra:35", "gambit:smith-morra:36",
    "gambit:smith-morra:37", "gambit:smith-morra:38",
    "gambit:smith-morra:39",
    "gambit:budapest:27", "gambit:budapest:28",
}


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
        sibling_ucis = [parse_line(v[3]) for v in gambit["variants"]]
        sibling_names = [v[0] for v in gambit["variants"]]

        exercises = []
        used_fens = set()
        variants_out = []
        for variant_index, (name, idea_pt, idea_en, san_line) in enumerate(gambit["variants"]):
            ucis = sibling_ucis[variant_index]
            board = chess.Board()
            fens = {}
            for ply, uci in enumerate(ucis):
                fens[ply] = board.fen()
                board.push_uci(uci)
            trap_avoid = (gambit["id"], name) in TRAP_AVOID
            trap = (not trap_avoid
                    and (board.is_checkmate() or "armadilha" in name.lower()))
            # Janela de 5 exercícios consecutivos (salto 2, S9): acertar
            # o n/5 mostra a continuação que o (n+1)/5 cobra.
            if (gambit["id"], name) in WINDOW_START:
                start = WINDOW_START[(gambit["id"], name)]
            elif trap:
                start = len(ucis) - 9  # último exercício é o mate
            else:
                start = 8 if side == "white" else 9
                while (start + 8 < len(ucis)
                       and any(fens[start + 2 * i] in used_fens
                               for i in range(5))):
                    start += 2
            chosen = [start + 2 * i for i in range(5)]
            if chosen[-1] >= len(ucis):
                raise RuntimeError((gambit["id"], name, "janela fora da linha"))
            for offset, ply in enumerate(chosen):
                exercise_id = (f"gambit:{gambit['id']}:"
                               f"{variant_index * 5 + offset + 1:02d}")
                if (fens[ply] in used_fens
                        and exercise_id not in DUP_FEN_ALLOWED):
                    raise RuntimeError((gambit["id"], name, "FEN repetido"))
                used_fens.add(fens[ply])
            # S8: ensina o lance do 1º exercício e a resposta (chega à
            # posição do 2/5); armadilha a favor ensina até o mate.
            # Volta 2 (J1-4): o trecho ensinado também mostra a
            # divergência da irmã (sinal de reconhecimento dentro da
            # lição, nunca fora dela).
            info = divergence_info(ucis, sibling_ucis, side, sibling_names)
            if trap_avoid:
                # Siberiana: sinal é …Qc7 (ply 11), escolha h3 (ply 12).
                # Volta 3: a Principal já diverge 2 plies antes do
                # sinal; nenhuma irmã é nomeada como se divergisse ali.
                info = {"divergence": 11, "signal_ply": 11,
                        "choice_ply": 12, "sibling": ""}
            teach_until = len(ucis) if trap else max(
                chosen[0] + 2, info["divergence"] + 1,
                (info["choice_ply"] or 0) + 1)
            old_variants = old.get("variants") or []
            old_variant = old_variants[variant_index] if variant_index < len(old_variants) else {}
            old_exercises = old.get("exercises") or []
            window_changed = (gambit["id"], name) in WINDOW_START
            for ply in chosen:
                moves = ucis[ply:ply + 3]
                # S14: continuação em xeque mostra a saída (4º lance);
                # truncado só em mate.
                probe = chess.Board(fens[ply])
                for uci in moves:
                    probe.push_uci(uci)
                if (len(moves) == 3 and probe.is_check()
                        and not probe.is_checkmate()
                        and ply + 3 < len(ucis)):
                    moves = ucis[ply:ply + 4]
                if len(moves) < 3 and not probe.is_checkmate():
                    raise RuntimeError((gambit["id"], name,
                                        "continuação truncada sem mate"))
                exercise_id = f"gambit:{gambit['id']}:{len(exercises) + 1:02d}"
                exercise = {
                    "id": exercise_id,
                    "variant": name,
                    "idea": {"pt": idea_pt, "en": idea_en},
                    "fen": fens[ply],
                    "moves": moves,
                    "hint": {lang: hint_for_exercise(
                        fens[ply], moves[0], exercise_id, lang,
                        context={
                            "last_opponent": _last_opponent_key(ucis, ply),
                            "next_reply": ucis[ply + 1]
                            if ply + 1 < len(ucis) else None,
                            "variant": name, "ply": ply})
                        for lang in LANGS},
                }
                # Contrato de progresso: fora das janelas S9/S10, FEN e
                # variante publicados não mudam e moves só ganha a
                # continuação (prefixo preservado). IDs nunca mudam.
                index = len(exercises)
                if index < len(old_exercises):
                    old_exercise = old_exercises[index]
                    if old_exercise.get("id") != exercise_id:
                        raise RuntimeError((gambit["id"], name, exercise_id,
                                            "id publicado mudaria"))
                    if not window_changed:
                        if exercise["fen"] != old_exercise.get("fen"):
                            raise RuntimeError((gambit["id"], name, exercise_id,
                                                "FEN publicado mudaria"))
                        old_moves = old_exercise.get("moves") or []
                        if moves[:len(old_moves)] != old_moves:
                            raise RuntimeError((gambit["id"], name, exercise_id,
                                                "moves publicado mudaria"))
                    exercise["idea"] = merge_text(
                        exercise["idea"], old_exercise.get("idea"))
                    if trap_avoid:
                        exercise["idea"].update(SIBERIAN_IDEA)
                    if (gambit["id"], name) in VARIANT_IDEA_I18N:
                        exercise["idea"].update(
                            VARIANT_IDEA_I18N[(gambit["id"], name)])
                exercises.append(exercise)
            # Dicas distintas nos 5 do bloco (J1-7): se duas dicas
            # colidirem num idioma, a segunda ganha outro fato real
            # da posição (nunca casa/SAN da solução).
            block_exercises = exercises[-5:]
            for lang in LANGS:
                seen_hints = set()
                for _offset, exercise in enumerate(block_exercises):
                    extra = 0
                    while exercise["hint"][lang] in seen_hints and extra < 6:
                        extra += 1
                        _ply = chosen[_offset]
                        exercise["hint"][lang] = hint_for_exercise(
                            exercise["fen"], exercise["moves"][0],
                            exercise["id"], lang,
                            context={
                                "last_opponent": _last_opponent_key(
                                    ucis, _ply),
                                "next_reply": ucis[_ply + 1]
                                if _ply + 1 < len(ucis) else None,
                                "variant": name, "ply": _ply},
                            extra=extra)
                    seen_hints.add(exercise["hint"][lang])
            # Notas por lance ensinado + nota da resposta (volta 3,
            # J1-2): intenção da variante por lance (o que muda +
            # por que agora + plano), ideia tecida UMA vez no
            # lance-chave pós-divergência, sem sufixo colado.
            taught = [ply for ply in player_plies(ucis, side)
                      if ply < teach_until]
            variant_idea = merge_text(
                {"pt": idea_pt, "en": idea_en}, old_variant.get("idea"))
            if trap_avoid:
                variant_idea.update(SIBERIAN_IDEA)
            if (gambit["id"], name) in VARIANT_IDEA_I18N:
                variant_idea.update(
                    VARIANT_IDEA_I18N[(gambit["id"], name)])
            variant_names = merge_text(
                {"pt": name}, old_variant.get("names"))
            if trap_avoid:
                variant_names = dict(SIBERIAN_NAMES)
            key_ply = next(
                (ply for ply in taught if ply >= info["divergence"]),
                taught[-1] if taught else None)
            notes = {lang: [] for lang in LANGS}
            reply_notes = {lang: [] for lang in LANGS}
            for step_index, ply in enumerate(taught):
                before = chess.Board()
                for uci in ucis[:ply]:
                    before.push_uci(uci)
                move = chess.Move.from_uci(ucis[ply])
                prev_capture = bool(before.piece_at(move.to_square)) \
                    or before.is_en_passant(move)
                for lang in LANGS:
                    if trap_avoid:
                        notes[lang].append(SIBERIAN_NOTES[lang][step_index])
                    else:
                        notes[lang].append(note_for_move(
                            before, move, lang, context={
                                "variant": variant_names.get(lang) or name,
                                "idea": variant_idea.get(lang)
                                or variant_idea.get("en"),
                                "key": ply == key_ply,
                                "ply": ply,
                                "post_divergence":
                                    ply > info["divergence"],
                                "next_san": _san_at(ucis, ply + 2)
                                if ply + 2 < len(ucis) else None,
                                "next_reply": ucis[ply + 1]
                                if ply + 1 < len(ucis) else None}))
                if ply + 1 < teach_until:
                    after = before.copy()
                    after.push(move)
                    reply_move = chess.Move.from_uci(ucis[ply + 1])
                    for lang in LANGS:
                        if trap_avoid:
                            reply_notes[lang].append(
                                SIBERIAN_REPLY_NOTES[lang][step_index])
                        else:
                            reply_notes[lang].append(reply_note_for_move(
                                after, reply_move, lang,
                                prev_move=move,
                                prev_was_capture=prev_capture,
                                context={
                                    "variant": variant_names.get(lang)
                                    or name,
                                    "ply": ply + 1,
                                    "signal": ply + 1
                                    == info["signal_ply"],
                                    "next_san": _san_at(ucis, ply + 2)
                                    if ply + 2 < teach_until else None}))
                else:
                    for lang in LANGS:
                        reply_notes[lang].append("")
            variant_out = {
                "name": name,
                "idea": merge_text({"pt": idea_pt, "en": idea_en},
                                   old_variant.get("idea")),
                "first_exercise": variant_index * 5,
                "lesson": ucis,
                "teach_until": teach_until,
                "notes": notes,
                "reply_notes": reply_notes,
                "recognition": (
                    dict(SIBERIAN_RECOGNITION) if trap_avoid else {
                        lang: recognition_for_variant(ucis, info, lang)
                        for lang in LANGS}),
                # Sinal estruturado (volta 2): ply/SAN do lance do
                # adversário + escolha do aluno quando houver.
                "recognition_ply": info["signal_ply"],
                "recognition_san": _san_at(ucis, info["signal_ply"]),
                "recognition_choice_san": (
                    _san_at(ucis, info["choice_ply"])
                    if info["choice_ply"] is not None else ""),
                "recognition_sibling": info["sibling"],
            }
            if trap_avoid:
                variant_out["plan"] = dict(SIBERIAN_PLAN)
            if trap:
                variant_out["trap"] = True
            if trap_avoid:
                variant_out["trap_avoid"] = True
                variant_out["idea"].update(SIBERIAN_IDEA)
            if (gambit["id"], name) in VARIANT_IDEA_I18N:
                variant_out["idea"].update(
                    VARIANT_IDEA_I18N[(gambit["id"], name)])
            if old_variant.get("names"):
                variant_out["names"] = merge_text(
                    {"pt": name}, old_variant["names"])
                variant_out["names"]["pt"] = name
            if trap_avoid:
                variant_out["names"] = dict(SIBERIAN_NAMES)
            variants_out.append(variant_out)

        if len(exercises) != 50: raise RuntimeError((gambit["id"], len(exercises)))
        seen_fens = {}
        for exercise in exercises:
            other = seen_fens.get(exercise["fen"])
            if other and exercise["id"] not in DUP_FEN_ALLOWED:
                raise RuntimeError((gambit["id"], exercise["id"], "FEN repetido"))
            if other and other["moves"][0] != exercise["moves"][0]:
                raise RuntimeError((gambit["id"], exercise["id"],
                                    "transposição com esperado diverso"))
            seen_fens[exercise["fen"]] = exercise
        # Lição principal (volta 3, J1-2): notas autorais nos 7
        # idiomas (ES/FR/DE/RU/HI fora do molde velho) e resposta
        # do adversário por intenção, sem sufixo de ideia.
        main_notes = {lang: list(
            gambit["notes"].get(lang)
            or MAIN_NOTES_I18N[gambit["id"]].get(lang) or [])
            for lang in LANGS}
        main_reply_notes = {lang: [] for lang in LANGS}
        for ply in lesson_player:
            before = chess.Board()
            for uci in lesson_ucis[:ply]:
                before.push_uci(uci)
            move = chess.Move.from_uci(lesson_ucis[ply])
            prev_capture = bool(before.piece_at(move.to_square)) \
                or before.is_en_passant(move)
            for lang in LANGS:
                if len(main_notes[lang]) < len(lesson_player):
                    main_notes[lang].append(note_for_move(
                        before, move, lang, context={
                            "ply": ply,
                            "next_san": _san_at(lesson_ucis, ply + 2)
                            if ply + 2 < len(lesson_ucis) else None,
                            "next_reply": lesson_ucis[ply + 1]
                            if ply + 1 < len(lesson_ucis) else None}))
            if ply + 1 < len(lesson_ucis):
                after = before.copy()
                after.push(move)
                reply_move = chess.Move.from_uci(lesson_ucis[ply + 1])
                for lang in LANGS:
                    main_reply_notes[lang].append(reply_note_for_move(
                        after, reply_move, lang, prev_move=move,
                        prev_was_capture=prev_capture,
                        context={
                            "ply": ply + 1,
                            "next_san": _san_at(lesson_ucis, ply + 2)
                            if ply + 2 < len(lesson_ucis) else None}))
            else:
                for lang in LANGS:
                    main_reply_notes[lang].append("")
        result.append({
            "id": gambit["id"],
            "side": side,
            "eco": gambit["eco"],
            "icon": gambit["icon"],
            "names": merge_text(gambit["names"], old.get("names")),
            "idea": merge_text({**gambit["idea"], **IDEA_I18N.get(gambit["id"], {})},
                               old.get("idea")),
            "plan": dict(GAMBIT_PLAN[gambit["id"]]),
            "lesson": lesson_ucis,
            "notes": main_notes,
            "reply_notes": main_reply_notes,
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
