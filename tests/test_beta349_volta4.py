"""Beta 349 volta 4: aceites dos juízes 1-2 (volta 3).
Volta 5 (J1-2b): plural/"abre a coluna X" nos padrões aberta/
semiaberta (multi-coluna), varredura dos campos de ideia de
variante/exercício e mutações das 2 frases velhas (Benko/Principal,
Englund/Felbecker) nos 7 idiomas; contagem open=0/semi=15/idioma.

- J1-2: varredura de verdade das notas x posição nos 7 idiomas.
  Cada molde de afirmação factual (coluna aberta/semiaberta,
  equilíbrio/recupera material, ataca, defende, ocupa centro,
  prepara o próximo lance, aceita o gambito) só pode aparecer se
  o predicado conferido com python-chess na posição após o lance
  for verdadeiro. Inclui lição principal + variantes + respostas,
  guarda de contradição do sacrifício (Pierce) e teste de mutação.
- J2 F1/F2: cascata REAL completa — todas as folhas na ordem de
  carga do template (inline 1, custom, inline 2, beta, learning,
  tailwind; a folha externa do chessboardjs não mira estes
  elementos), elementos com classes/ancestrais reais do template
  (body.p-4, .surface, btn btn-primary, min-h-6, text-sm,
  study-board-wrap...), ordem+especificidade+!important+media+
  :has/:not+variáveis. A pilha é derivada dos valores vencedores
  (nenhuma constante de pilha), rótulos quebrados por palavra com
  métrica de fonte real (larguras extraídas de Noto Sans Bold,
  Liberation Sans Bold e DejaVu Sans Bold), estados lição/
  exercício/fechar bloco/aviso/conclusão, status de 2 linhas
  reservado e rótulo principal mais longo. Mutação: tirar o
  vencedor escopado/body.p-4/borda da .surface da conta falha.
- S24 em aparelho: NÃO aprovado aqui (medição impossível neste
  ambiente); a conta fecha <=492/564 e o roteiro vai no relatório.
Rode com: PYTHONPATH=/tmp/pychess python3 tests/test_beta349_volta4.py
"""
import json
import os
import re
import sys
from collections import Counter
from functools import lru_cache

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
import chess  # noqa: E402

LANGS = ("pt", "en", "es", "fr", "ru", "de", "hi")
errors = []
checks = [0]


def check(cond, label):
    checks[0] += 1
    if not cond:
        errors.append(label)
        print("FALHA", label)
    return cond


raw = open(os.path.join(BASE_DIR, "static", "capybara-gambits.js"),
           encoding="utf-8").read().strip()
gambits = json.loads(
    raw.removeprefix("window.CAPYBARA_GAMBITS = ").removesuffix(";"))

# ================= J1-2: varredura de verdade =================
VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
          chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

# Moldes de afirmação por idioma. Grupo 1 (ou 2) = coluna/casa
# quando o molde a nomeia; sem grupo, vale a casa de destino.
OPEN_PAT = {
    "pt": r"colunas ([a-h]) e ([a-h]) abertas|abre a coluna ([a-h])|"
          r"coluna ([a-h]) fica aberta|na coluna aberta|"
          r"Coluna aberta ocupada|coluna ([a-h]) abre para",
    "en": r"(?<!semi-)open ([a-h])- and ([a-h])-files|"
          r"opens the ([a-h])-file|"
          r"the ([a-h])-file opens|on the open file|"
          r"(?<!semi-)Open file occupied|([a-h])-file opens for",
    "es": r"columnas ([a-h]) y ([a-h]) abiertas|"
          r"abre la columna ([a-h])|"
          r"columna ([a-h]) queda abierta|en la columna abierta|"
          r"Columna abierta ocupada|columna ([a-h]) se abre para",
    "fr": r"colonnes ([a-h]) et ([a-h]) ouvertes|"
          r"ouvre la colonne ([a-h])|"
          r"colonne ([a-h]) s'ouvre pour|sur la colonne ouverte|"
          r"Colonne ouverte occupée",
    "ru": r"(?<!полу)открытые линии ([a-h]) и ([a-h])|"
          r"открывает линию ([a-h])|"
          r"линия ([a-h]) открывается|на открытую линию|"
          r"(?<!полу)Открытая линия занята",
    "de": r"(?<!halb)offene ([a-h])- und ([a-h])-Linie|"
          r"öffnet die ([a-h])-Linie|"
          r"die ([a-h])-Linie öffnet sich|auf die offene Linie|"
          r"(?<!halb)Offene Linie auf",
    "hi": r"(?<!अर्ध-)खुली ([a-h]) और ([a-h]) फ़ाइलें|"
          r"([a-h])[- ]फ़ाइल खोलता है|"
          r"([a-h]) फ़ाइल भारी मोहरों के लिए खुलती है|"
          r"(?<!अर्ध-)खुली फ़ाइल पर|(?<!अर्ध-)खुली फ़ाइल ली गई",
}
SEMI_PAT = {
    "pt": r"colunas ([a-h]) e ([a-h]) semiabertas|"
          r"coluna ([a-h]) fica semiaberta|na coluna semiaberta|"
          r"Coluna semiaberta ocupada|coluna ([a-h]) semiaberta|"
          r"coluna ([a-h]) fica semiaberta contra",
    "en": r"semi-open ([a-h])- and ([a-h])-files|"
          r"the ([a-h])-file is semi-open|on the semi-open file|"
          r"Semi-open file occupied|([a-h])-file semi-open",
    "es": r"columnas ([a-h]) y ([a-h]) semiabiertas|"
          r"columna ([a-h]) queda semiabierta|"
          r"en la columna semiabierta|Columna semiabierta ocupada|"
          r"columna ([a-h]) semiabierta",
    "fr": r"colonnes ([a-h]) et ([a-h]) semi-ouvertes|"
          r"colonne ([a-h]) est semi-ouverte|"
          r"sur la colonne semi-ouverte|"
          r"Colonne semi-ouverte occupée|"
          r"colonne ([a-h]) semi-ouverte",
    "ru": r"полуоткрытые линии ([a-h]) и ([a-h])|"
          r"линия ([a-h]) полуоткрыта|на полуоткрытую линию|"
          r"Полуоткрытая линия занята|линию ([a-h]) полуоткрытой|"
          r"линия ([a-h]) полуоткрыта против",
    "de": r"halboffene ([a-h])- und ([a-h])-Linie|"
          r"die ([a-h])-Linie ist halboffen|"
          r"auf die halboffene Linie|Halboffene Linie auf|"
          r"die ([a-h])-Linie halboffen",
    "hi": r"अर्ध-खुली ([a-h]) और ([a-h]) फ़ाइलें|"
          r"([a-h]) फ़ाइल .*अर्ध-खुली|अर्ध-खुली फ़ाइल पर|"
          r"अर्ध-खुली फ़ाइल ली गई",
}
MAT_PAT = {
    "pt": "o equilíbrio material volta a seu favor",
    "en": "the material balance swings back your way",
    "es": "el equilibrio material vuelve a tu favor",
    "fr": "l'équilibre matériel revient en ta faveur",
    "ru": "материальный баланс возвращается в вашу пользу",
    "de": "das Materialgleichgewicht kippt zurück zu deinen Gunsten",
    "hi": "सामग्री संतुलन आपके पक्ष में लौटता है",
}
PARTIAL_PAT = {
    "pt": "recupera parte do material e segue com material a menos",
    "en": "wins back part of the material and is still down material",
    "es": "recupera parte del material y sigue con material de menos",
    "fr": "récupère une partie du matériel et reste en retard",
    "ru": "возвращает часть материала и всё ещё отстаёт",
    "de": "gewinnt einen Teil des Materials zurück und liegt "
          "weiter zurück",
    "hi": "सामग्री का कुछ हिस्सा वापस पाता है और फिर भी सामग्री में पीछे",
}
FULL_PAT = {
    "pt": r"recupera o material oferecido|o material do gambito volta",
    "en": r"wins the offered material back|the gambit material returns",
    "es": r"recupera el material ofrecido|el material del gambito vuelve",
    "fr": r"récupère le matériel offert|le matériel du gambit revient",
    "ru": r"возвращает предложенный материал|материал гамбита снова ваш",
    "de": r"gewinnt das angebotene Material zurück|"
          r"Das Gambitmaterial kehrt zurück",
    "hi": r"पेश की सामग्री वापस पाता है|गैम्बिट की सामग्री लौटती है",
}
ATTACK_PAT = {
    "pt": r"de lá ataca .*? em ([a-h][1-8])",
    "en": r"from there it attacks .*? on ([a-h][1-8])",
    "es": r"desde ahí ataca .*? en ([a-h][1-8])",
    "fr": r"de là elle attaque .*? en ([a-h][1-8])",
    "ru": r"оттуда атакует .*? на ([a-h][1-8])",
    "de": r"von dort greift sie .*? auf ([a-h][1-8]) an",
    "hi": r"वहाँ से ([a-h][1-8]) पर .*? पर हमला",
}
DEFEND_PAT = {
    "pt": r"defende .*? em ([a-h][1-8]), que estava sob ataque",
    "en": r"defends .*? on ([a-h][1-8]), which was under attack",
    "es": r"defiende .*? en ([a-h][1-8]), que estaba bajo ataque",
    "fr": r"défend .*? en ([a-h][1-8]), qui était sous attaque",
    "ru": r"защищает .*? на ([a-h][1-8]), которая была под атакой",
    "de": r"verteidigt .*? auf ([a-h][1-8]), (?:die|der) unter Angriff war",
    "hi": r"([a-h][1-8]) पर (?:प्यादे|घोड़े|ऊँट|रूख|रानी|राजा) की रक्षा करता है",
}
CENTER_PAT = {
    "pt": r"casa central ([a-h][1-8]) ocupada",
    "en": r"central square ([a-h][1-8]) occupied",
    "es": r"casilla central ([a-h][1-8]) ocupada",
    "fr": r"case centrale ([a-h][1-8]) occupée",
    "ru": r"центральное поле ([a-h][1-8]) занято",
    "de": r"Zentrumsfeld ([a-h][1-8]) besetzt",
    "hi": r"केंद्रीय खाना ([a-h][1-8]) लिया गया",
}
NEXT_PAT = {
    "pt": r"e prepara (\S+), o próximo passo",
    "en": r"and prepares (\S+), the line's next step",
    "es": r"y prepara (\S+), el siguiente paso",
    "fr": r"et prépare (\S+), la prochaine étape",
    "ru": r"и готовит (\S+), следующий шаг",
    "de": r"und bereitet (\S+) vor, den nächsten Schritt",
    "hi": r"और (\S+) तैयार करता है, लाइन का अगला कदम",
}
ACCEPT_PAT = {
    "pt": r"Ele aceita o gambito e (fica com o peão oferecido|abre linha para você)",
    "en": r"He accepts the gambit and keeps the offered pawn|He takes the offered pawn and opens a line",
    "es": "Acepta el gambito y se queda con el peón ofrecido",
    "fr": "Il accepte le gambit et garde le pion offert",
    "ru": "Он принимает гамбит и сохраняет предложенную пешку",
    "de": "Er nimmt das Gambit an und behält den angebotenen Bauern",
    "hi": "वह गैम्बिट स्वीकार करके पेश प्यादा रखता है",
}
SAC_WORD = {
    "pt": r"sacrifício|material fica oferecido|fica oferecido",
    "en": r"sacrifice|stays on offer",
    "es": r"sacrificio|queda ofrecido",
    "fr": r"sacrifice|reste offert",
    "ru": r"жертв|остаётся под боем",
    "de": r"Opfer|bleibt angeboten",
    "hi": r"बलिदान|पेश रहता है",
}


def material(board, color):
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1)
               for p in board.piece_map().values())


def file_pawns(board, file_index, color):
    own = enemy = 0
    for sq, p in board.piece_map().items():
        if p.piece_type == chess.PAWN and \
                chess.square_file(sq) == file_index:
            if p.color == color:
                own += 1
            else:
                enemy += 1
    return own, enemy


def scan_entry(label, lesson, ply, side, is_reply, notes_by_lang,
               index, counts):
    """Afirmações falsas de uma nota (7 idiomas) na posição."""
    errs = []
    board = chess.Board()
    for uci in lesson[:ply]:
        board.push_uci(uci)
    move = chess.Move.from_uci(lesson[ply])
    san = board.san(move)
    mover = board.turn
    captured = board.piece_at(move.to_square)
    prev_own_pawn = False
    if ply >= 1:
        probe = chess.Board()
        for uci in lesson[:ply - 1]:
            probe.push_uci(uci)
        prev = chess.Move.from_uci(lesson[ply - 1])
        prev_piece = probe.piece_at(prev.from_square)
        prev_own_pawn = bool(
            prev_piece and prev_piece.piece_type == chess.PAWN
            and prev.to_square == move.to_square
            and not probe.piece_at(prev.to_square))
    attacked_before = {sq for sq, p in board.piece_map().items()
                       if p.color == mover
                       and board.attackers(not mover, sq)}
    board.push(move)
    mat = material(board, side)
    next_san = None
    if ply + 2 < len(lesson):
        probe = board.copy()
        if ply + 1 < len(lesson):
            probe.push_uci(lesson[ply + 1])
            next_san = probe.san(chess.Move.from_uci(lesson[ply + 2]))
    for lang in LANGS:
        if index >= len(notes_by_lang[lang]):
            continue
        text = notes_by_lang[lang][index]
        if not text:
            continue
        where = f"{label} {san} {lang}: {text}"
        for kind, pat, want in (
                ("open", OPEN_PAT[lang], (0, 0)),
                ("semi", SEMI_PAT[lang], None)):
            for m in re.finditer(pat, text, re.I):
                # Volta 5: plural nomeia 2 colunas; validar e
                # contar cada uma (sem grupo: casa de destino).
                letters = [g.lower() for g in m.groups() if g] or [
                    chr(97 + chess.square_file(move.to_square))]
                for letter in letters:
                    fidx = ord(letter) - 97
                    own, enemy = file_pawns(board, fidx, side)
                    counts[(lang, kind)] += 1
                    if kind == "open" and (own, enemy) != (0, 0):
                        errs.append(f"coluna aberta falsa ({own} próprios/"
                                    f"{enemy} dele) {where}")
                    if kind == "semi" and not (own == 0 and enemy > 0):
                        # Condicional autoral ("se ele pegar, fica
                        # semiaberta"): vale se o peão oferecido na
                        # coluna pode ser capturado por peão dele —
                        # capturado, some o próprio e fica o dele.
                        conditional = bool(re.search(
                            r"se ele pegar|if it is taken|si lo toma|"
                            r"s'il le prend|если возьмёт|Nimmt er ihn|"
                            r"अगर वह ले|se ele pegar|if White takes|"
                            r"si él lo toma|s'il le prend|если он возьмёт|"
                            r"wenn er nimmt|अगर वह ले तो|para deixar|to leave|"
                            r"para dejar|pour laisser|чтобы оставить|"
                            r"halboffen zu lassen|छोड़ने के लिए", text))
                        offered = (
                            board.piece_at(move.to_square)
                            and board.piece_at(move.to_square).piece_type
                            == chess.PAWN
                            and chess.square_file(move.to_square) == fidx
                            and any(board.piece_at(sq)
                                    and board.piece_at(sq).piece_type
                                    == chess.PAWN
                                    for sq in board.attackers(
                                        not mover, move.to_square)))
                        if not (conditional and offered):
                            errs.append(
                                f"coluna semiaberta falsa ({own}/"
                                f"{enemy}) {where}")
        if MAT_PAT[lang] in text:
            counts[(lang, "mat")] += 1
            if mat < 0:
                errs.append(f"equilíbrio falso (material {mat}) {where}")
            if re.search(SAC_WORD[lang], text, re.I):
                errs.append(f"contradição sacrifício+equilíbrio {where}")
        if PARTIAL_PAT[lang] in text:
            counts[(lang, "partial")] += 1
            if mat >= 0 or not captured:
                errs.append(f"recuperação parcial falsa (material "
                            f"{mat}) {where}")
        if re.search(FULL_PAT[lang], text):
            counts[(lang, "full")] += 1
            if mat < 0:
                errs.append(f"recuperação total falsa (material "
                            f"{mat}) {where}")
        for m in re.finditer(ATTACK_PAT[lang], text):
            counts[(lang, "attack")] += 1
            sq = chess.parse_square(m.group(1))
            target = board.piece_at(sq)
            if not (target and target.color != mover
                    and move.to_square in board.attackers(mover, sq)):
                errs.append(f"ataque falso em {m.group(1)} {where}")
        for m in re.finditer(DEFEND_PAT[lang], text):
            counts[(lang, "defend")] += 1
            sq = chess.parse_square(m.group(1))
            if sq not in attacked_before or \
                    move.to_square not in board.attackers(mover, sq):
                errs.append(f"defesa falsa em {m.group(1)} {where}")
        for m in re.finditer(CENTER_PAT[lang], text):
            counts[(lang, "center")] += 1
            sq = chess.parse_square(m.group(1))
            piece = board.piece_at(sq)
            if m.group(1) not in ("d4", "e4", "d5", "e5") or \
                    not piece or piece.color != mover:
                errs.append(f"centro falso em {m.group(1)} {where}")
        for m in re.finditer(NEXT_PAT[lang], text):
            counts[(lang, "next")] += 1
            if m.group(1) != next_san:
                errs.append(f"prepara falso ({m.group(1)} != "
                            f"{next_san}) {where}")
        if re.search(ACCEPT_PAT[lang], text):
            counts[(lang, "accept")] += 1
            if not (is_reply and captured
                    and captured.piece_type == chess.PAWN
                    and prev_own_pawn):
                errs.append(f"aceita o gambito falso {where}")
    return errs


def iter_entries():
    for gambit in gambits:
        side = chess.WHITE if gambit["side"] == "white" else chess.BLACK

        def emit(lesson, notes, reply, teach_until, label):
            taught = [p for p in range(teach_until)
                      if (p % 2 == 0) == (side == chess.WHITE)]
            for i, ply in enumerate(taught):
                yield label, lesson, ply, side, False, notes, i
                if ply + 1 < teach_until and i < len(reply["pt"]):
                    yield (label, lesson, ply + 1, side, True,
                           reply, i)
        yield from emit(gambit["lesson"], gambit["notes"],
                        gambit["reply_notes"], len(gambit["lesson"]),
                        gambit["id"] + "/principal")
        for variant in gambit["variants"]:
            yield from emit(variant["lesson"], variant["notes"],
                            variant["reply_notes"],
                            variant["teach_until"],
                            gambit["id"] + "/" + variant["name"])


counts = Counter()
note_errors = []
for entry in iter_entries():
    note_errors += scan_entry(*entry, counts)
for lang in LANGS:
    print(f"notas {lang}: " + ", ".join(
        f"{k}={counts[(lang, k)]}" for k in
        ("open", "semi", "mat", "partial", "full", "attack",
         "defend", "center", "next", "accept")))
check(not note_errors,
      f"0 afirmações falsas nas notas 7 idiomas: {note_errors[:8]}")
# Volta 5 (J1-2b): contagem travada — aberta 0, semiaberta 15
# (13 da volta 4 + colunas a/b do Benko/Principal) por idioma.
for lang in LANGS:
    check(counts[(lang, "open")] == 0
          and counts[(lang, "semi")] == 15
          and counts[(lang, "mat")] == 3,
          f"contagem {lang} open=0/semi=15/mat=3: "
          f"{counts[(lang, 'open')]}/{counts[(lang, 'semi')]}/"
          f"{counts[(lang, 'mat')]}")
# Volta 5: a ideia é exibida fora da nota; nenhum campo de ideia
# de variante/exercício pode afirmar coluna aberta (sem allowlist).
idea_open = []
for gambit in gambits:
    fields = [(gambit["id"] + "/" + v["name"], v["idea"])
              for v in gambit["variants"]]
    fields += [(e["id"], e["idea"]) for e in gambit["exercises"]]
    for label, idea in fields:
        for lang in LANGS:
            if re.search(OPEN_PAT[lang], idea.get(lang, ""), re.I):
                idea_open.append(f"{label} {lang}: {idea.get(lang)}")
check(not idea_open,
      f"0 ideia de variante/exercício com coluna aberta: "
      f"{idea_open[:8]}")
# Guards de falso positivo: propósito/condicional/centro e o
# semiaberto HI não casam o padrão de aberta.
for lang, guard in (
        ("pt", "para abrir as colunas a e b"),
        ("en", "to open the f-file"),
        ("pt", "quando a coluna abrir"),
        ("pt", "abre o centro"),
        ("hi", "अर्ध-खुली a और b फ़ाइलें")):
    check(not re.search(OPEN_PAT[lang], guard, re.I),
          f"guard falso positivo {lang}: {guard}")

# Exemplos nomeados pelo juiz 1
by_variant = {(g["id"], v["name"]): v
              for g in gambits for v in g["variants"]}
queens = by_variant[("queens", "Aceito")]["notes"]["pt"][0]
check("diagonal" in queens and "coluna d fica aberta" not in queens,
      f"queens d4 diagonal, não coluna aberta: {queens}")
evans = [n for n in by_variant[("evans", "Principal")]["notes"]["pt"]
         if "Roque" in n]
check(evans and "atrás do peão de f" in evans[0]
      and "coluna f fica aberta" not in evans[0],
      f"Evans O-O torre atrás do peão: {evans}")
pierce = [n for n in by_variant[("evans", "Pierce")]["notes"]["pt"]
          if "Sacrifício de cavalo" in n]
check(pierce and "equilíbrio material volta" not in pierce[0]
      and "material a menos" in pierce[0]
      and "compensação é" in pierce[0],
      f"Pierce Nxc3 sem contradição: {pierce}")
muzio = [n for n in by_variant[("kings", "Muzio")]["notes"]["pt"]
         if "sacrifício" in n and "cavalo f3" in n]
check(muzio and "coluna f" in muzio[0]
      and "semiaberta" in muzio[0],
      f"Muzio O-O sacrifício + coluna f semiaberta: {muzio}")

# Mutação: nota forçada com afirmação falsa tem que falhar.
mut_counts = Counter()
queens_var = by_variant[("queens", "Aceito")]
fake = {lang: list(queens_var["notes"][lang]) for lang in LANGS}
fake["pt"][0] = "Peão em d4; a coluna d fica aberta para as peças."
fake["en"][0] = "Pawn on d4; the d-file opens for the heavy pieces."
mut = scan_entry("mutação", queens_var["lesson"], 0, chess.WHITE,
                 False, fake, 0, mut_counts)
check(len(mut) >= 2, f"mutação coluna aberta detectada: {mut}")
pierce_var = by_variant[("evans", "Pierce")]
taught = [p for p in range(pierce_var["teach_until"]) if p % 2 == 0]
idx = next(i for i, p in enumerate(taught)
           if pierce_var["lesson"][p] == "b1c3")
fake2 = {lang: list(pierce_var["notes"][lang]) for lang in LANGS}
fake2["pt"][idx] = ("Sacrifício de cavalo em c3; o equilíbrio "
                    "material volta a seu favor.")
mut2 = scan_entry("mutação", pierce_var["lesson"], taught[idx],
                  chess.WHITE, False, fake2, idx, mut_counts)
check(len(mut2) >= 2, f"mutação equilíbrio/Pierce detectada: {mut2}")

# Volta 5 (J1-2b): frases novas exatas nas 2 variantes (ideia da
# variante + ideia dos 5 exercícios, 7 idiomas) e mutações com as
# frases velhas literais injetadas na nota tecida.
NEW_IDEA = {
    ("benko", "Principal"): {
        "pt": "Colunas a e b semiabertas e bispo em g7: pressão eterna.",
        "en": "Semi-open a- and b-files plus the g7 bishop: eternal pressure.",
        "es": "Columnas a y b semiabiertas y alfil en g7: presión eterna.",
        "fr": "Colonnes a et b semi-ouvertes et fou en g7 : pression éternelle.",
        "ru": "Полуоткрытые линии a и b и слон на g7: вечное давление.",
        "de": "Halboffene a- und b-Linie plus Läufer auf g7: ewiger Druck.",
        "hi": "अर्ध-खुली a और b फ़ाइलें और g7 पर ऊँट: हमेशा का दबाव।"},
    ("englund", "Felbecker"): {
        "pt": "f6 desafia o peão de e5 e o bispo vai a c5.",
        "en": "f6 challenges the e5 pawn and the bishop goes to c5.",
        "es": "f6 desafía el peón de e5 y el alfil va a c5.",
        "fr": "f6 défie le pion e5 et le fou va en c5.",
        "ru": "f6 бросает вызов пешке e5, и слон идёт на c5.",
        "de": "f6 fordert den e5-Bauern heraus, und der Läufer geht nach c5.",
        "hi": "f6 e5 के प्यादे को चुनौती देता है और ऊँट c5 जाता है।"},
}
OLD_IDEA = {
    ("benko", "Principal"): {
        "pt": "Colunas a e b abertas e bispo em g7: pressão eterna.",
        "en": "Open a- and b-files plus the g7 bishop: eternal pressure.",
        "es": "Columnas a y b abiertas y alfil en g7: presión eterna.",
        "fr": "Colonnes a et b ouvertes et fou en g7 : pression éternelle.",
        "ru": "Открытые линии a и b и слон на g7: вечное давление.",
        "de": "Offene a- und b-Linie plus Läufer auf g7: ewiger Druck.",
        "hi": "खुली a और b फ़ाइलें और g7 पर ऊँट: हमेशा का दबाव।"},
    ("englund", "Felbecker"): {
        "pt": "f6 abre a coluna f e o bispo vai a c5.",
        "en": "f6 opens the f-file and the bishop goes to c5.",
        "es": "f6 abre la columna f y el alfil va a c5.",
        "fr": "f6 ouvre la colonne f et le fou va en c5.",
        "ru": "f6 открывает линию f, и слон идёт на c5.",
        "de": "f6 öffnet die f-Linie, und der Läufer geht nach c5.",
        "hi": "f6 f-फ़ाइल खोलता है और ऊँट c5 जाता है।"},
}
for (gid, vname), note_idx, ply_uci, min_errs in (
        (("benko", "Principal"), 4, "c8a6", 14),
        (("englund", "Felbecker"), 2, "f7f6", 7)):
    var = by_variant[(gid, vname)]
    check(var["idea"] == NEW_IDEA[(gid, vname)],
          f"{gid}/{vname} ideia nova 7 idiomas: {var['idea']}")
    block = [e for e in next(g for g in gambits if g["id"] == gid)
             ["exercises"] if e["variant"] == vname]
    check(len(block) == 5 and all(
        e["idea"] == NEW_IDEA[(gid, vname)] for e in block),
        f"{gid}/{vname} ideia nova nos 5 exercícios")
    taught = [p for p in range(var["teach_until"]) if p % 2 == 1]
    check(var["lesson"][taught[note_idx]] == ply_uci,
          f"{gid}/{vname} nota {note_idx} é {ply_uci}")
    fake_old = {lang: list(var["notes"][lang]) for lang in LANGS}
    for lang in LANGS:
        fake_old[lang][note_idx] = OLD_IDEA[(gid, vname)][lang]
    mut_old = scan_entry("mutação J1-2b", var["lesson"],
                         taught[note_idx], chess.BLACK, False,
                         fake_old, note_idx, Counter())
    check(len(mut_old) >= min_errs,
          f"mutação J1-2b {gid}/{vname} detectada "
          f"({len(mut_old)}>={min_errs}): {mut_old[:4]}")
# Positivo: nota corrigida do Benko conta semi=2, open=0, 0 erros.
benko_var = by_variant[("benko", "Principal")]
pos_counts = Counter()
pos_errs = scan_entry("benko/Principal", benko_var["lesson"], 9,
                      chess.BLACK, False, benko_var["notes"], 4,
                      pos_counts)
check(not pos_errs and all(
    pos_counts[(lang, "semi")] == 2
    and pos_counts[(lang, "open")] == 0 for lang in LANGS),
    f"Benko corrigido semi=2/open=0 sem erro: {pos_errs} "
    f"{dict(pos_counts)}")

# ================= J2: cascata real completa =================
template = open(os.path.join(
    BASE_DIR, "templates", "index.html", "index.html"),
    encoding="utf-8").read()
head = template[:template.index("</head>")]
sheets = []  # (nome, css) na ordem de carga do template
for m in re.finditer(
        r"<style>(.*?)</style>|"
        r'<link rel="stylesheet" href="([^"]+)"', head, re.S):
    if m.group(1) is not None:
        sheets.append((f"inline{len(sheets) + 1}", m.group(1)))
    elif m.group(2).startswith("/static/"):
        name = m.group(2).split("?")[0].removeprefix("/static/")
        sheets.append((name, open(os.path.join(
            BASE_DIR, "static", name), encoding="utf-8").read()))
    else:
        sheets.append(("externa:" + m.group(2), ""))
print("folhas na ordem:", [name for name, _css in sheets])
check([n for n, _c in sheets if n.startswith("capybara-")] == [
    "capybara-custom.css", "capybara-beta.css",
    "capybara-learning.css", "capybara-tailwind.css"],
    "ordem das folhas capybara no template")
beta_css = dict(sheets)["capybara-beta.css"]
check(beta_css.count("Beta 349: gambitos") == 1,
      "um único bloco Beta 349: gambitos")
_block_start = beta_css.rindex(
    "/*", 0, beta_css.index("Beta 349: gambitos"))
_block = beta_css[_block_start:]
_block = _block[:_block.index("#lobby-screen > *")]
check("!important" not in re.sub(
    r"/\*.*?\*/", "", _block, flags=re.S),
    "bloco Beta 349 sem !important novo")


def split_top(text, sep):
    parts, depth, quote, cur = [], 0, None, ""
    for ch in text:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    return parts


def expand_decl(prop, value):
    """Shorthands que afetam a pilha -> longhands."""
    if prop in ("padding", "margin"):
        vals = split_top(value, " ")
        vals = [v for v in vals if v]
        if len(vals) == 1:
            vals = vals * 4
        elif len(vals) == 2:
            vals = [vals[0], vals[1], vals[0], vals[1]]
        elif len(vals) == 3:
            vals = [vals[0], vals[1], vals[2], vals[1]]
        return [(f"{prop}-{side}", v) for side, v in zip(
            ("top", "right", "bottom", "left"), vals)]
    if prop in ("padding-inline", "margin-inline",
                "padding-block", "margin-block"):
        base, axis = prop.split("-")
        vals = [v for v in split_top(value, " ") if v]
        sides = (("left", "right") if axis == "inline"
                 else ("top", "bottom"))
        if len(vals) == 1:
            vals = vals * 2
        return [(f"{base}-{side}", v) for side, v in zip(sides, vals)]
    if prop == "border" or re.fullmatch(
            r"border-(top|right|bottom|left)", prop):
        width = next((t for t in split_top(value, " ")
                      if re.fullmatch(r"[\d.]+(px|rem|em)|0|thin|"
                                      r"medium|thick", t)), "0")
        if prop == "border":
            return [(f"border-{side}-width", width) for side in
                    ("top", "right", "bottom", "left")]
        return [(prop + "-width", width)]
    if prop == "border-width":
        vals = [v for v in split_top(value, " ") if v]
        if len(vals) == 1:
            vals = vals * 4
        elif len(vals) == 2:
            vals = [vals[0], vals[1], vals[0], vals[1]]
        elif len(vals) == 3:
            vals = [vals[0], vals[1], vals[2], vals[1]]
        return [(f"border-{side}-width", v) for side, v in zip(
            ("top", "right", "bottom", "left"), vals)]
    if prop == "gap":
        vals = [v for v in split_top(value, " ") if v]
        return [("row-gap", vals[0]),
                ("column-gap", vals[-1])]
    return [(prop, value)]


def parse_css(text, sheet, order_start):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rules = []
    order = [order_start]

    def walk(chunk, media):
        i = 0
        while i < len(chunk):
            brace = chunk.find("{", i)
            if brace < 0:
                return
            prelude = chunk[i:brace].strip()
            depth, j, quote = 1, brace + 1, None
            while j < len(chunk) and depth:
                ch = chunk[j]
                if quote:
                    if ch == quote:
                        quote = None
                elif ch in "\"'":
                    quote = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                j += 1
            body = chunk[brace + 1:j - 1]
            if prelude.startswith("@media"):
                walk(body, media + [prelude[6:].strip()])
            elif prelude.startswith("@supports"):
                walk(body, media + ["@supports " + prelude[9:].strip()])
            elif prelude.startswith("@"):
                pass  # keyframes/font-face: sem layout da pilha
            elif prelude:
                decls = []
                for decl in split_top(body, ";"):
                    if ":" not in decl:
                        continue
                    prop, value = decl.split(":", 1)
                    prop, value = prop.strip(), value.strip()
                    important = value.endswith("!important")
                    if important:
                        value = value[:-10].strip()
                    for long_prop, long_val in expand_decl(prop, value):
                        decls.append((long_prop, long_val, important))
                for selector in split_top(prelude, ","):
                    selector = selector.strip()
                    if selector:
                        rules.append({
                            "sheet": sheet, "media": media,
                            "selector": selector, "decls": decls,
                            "order": order[0]})
                        order[0] += 1
            i = j
    walk(text, [])
    return rules, order[0]


RULES = []
_order = 0
for _name, _css in sheets:
    _parsed, _order = parse_css(_css, _name, _order)
    RULES += _parsed
print(f"regras parseadas: {len(RULES)}")


@lru_cache(maxsize=None)
def media_ok(media, width, height):
    for cond in media:
        if cond.startswith("@supports"):
            # 100svh suportado no alvo; demais supports não miram
            # a pilha — tratar como verdadeiro só p/ svh/vh.
            if "svh" not in cond and "vh" not in cond:
                return False
            continue
        ok_any = False
        for alt in split_top(cond, ","):
            ok = True
            for part in re.split(r"\s+and\s+", alt.strip()):
                part = part.strip()
                if part in ("screen", "all", "only screen"):
                    continue
                if part.startswith("(") and part.endswith(")"):
                    part = part[1:-1].strip()
                if ":" in part:
                    key, val = [x.strip() for x in part.split(":", 1)]
                    num = float(re.sub(r"[^\d.]", "", val) or 0)
                    if key == "max-width":
                        ok = ok and width <= num
                    elif key == "min-width":
                        ok = ok and width >= num
                    elif key == "max-height":
                        ok = ok and height <= num
                    elif key == "min-height":
                        ok = ok and height >= num
                    elif key == "orientation":
                        ok = ok and ((val == "landscape"
                                      and width > height)
                                     or (val == "portrait"
                                         and width <= height))
                    elif key == "prefers-reduced-motion":
                        ok = ok and val == "no-preference"
                    else:
                        ok = False
                elif part:
                    ok = False
            ok_any = ok_any or ok
        if not ok_any:
            return False
    return True


@lru_cache(maxsize=None)
def specificity(selector):
    ids = classes = tags = 0
    rest = selector
    for func in ("has", "not", "is"):
        while f":{func}(" in rest:
            start = rest.index(f":{func}(")
            depth, j = 1, start + len(func) + 2
            while j < len(rest) and depth:
                depth += (rest[j] == "(") - (rest[j] == ")")
                j += 1
            inner = rest[start + len(func) + 2:j - 1]
            best = max((specificity(s) for s in split_top(inner, ",")),
                       default=(0, 0, 0))
            ids += best[0]
            classes += best[1]
            tags += best[2]
            rest = rest[:start] + " " + rest[j:]
    rest = re.sub(r":where\([^)]*\)", " ", rest)
    ids += len(re.findall(r"#[\w-]+", rest))
    classes += len(re.findall(r"\.[\w-]+", rest))
    classes += len(re.findall(r"\[[^\]]+\]", rest))
    classes += len(re.findall(r":(?!:)[\w-]+", rest))
    tags += len(re.findall(r"::[\w-]+", rest))
    no_pseudo = re.sub(r"::?[\w-]+(\([^)]*\))?", " ", rest)
    no_pseudo = re.sub(r"[#.][\w-]+|\[[^\]]+\]", " ", no_pseudo)
    tags += len(re.findall(r"(?:^|[\s>+~*])([a-z][\w-]*)", no_pseudo))
    return (ids, classes, tags)


class Node:
    def __init__(self, tag, id_="", classes=(), attrs=None,
                 parent=None):
        self.tag, self.id = tag, id_
        self.classes = set(classes)
        self.attrs = attrs or {}
        self.parent = parent
        self.children = []
        if parent is not None:
            parent.children.append(self)

    def descendants(self):
        for child in self.children:
            yield child
            yield from child.descendants()


def template_classes(id_):
    m = re.search(rf'<\w+[^>]*\bid="{re.escape(id_)}"[^>]*>',
                  template)
    assert m, id_
    cls = re.search(r'class="([^"]*)"', m.group(0))
    return cls.group(1).split() if cls else []


def template_tag(id_):
    m = re.search(rf'<(\w+)[^>]*\bid="{re.escape(id_)}"', template)
    return m.group(1)


body_m = re.search(r'<body class="([^"]*)"', template)
html = Node("html")
body = Node("body", classes=body_m.group(1).split(), parent=html)
lobby = Node("div", "lobby-screen",
             [c for c in template_classes("lobby-screen")
              if c != "hidden"], parent=body)
header_card = Node("div", "lobby-header-card",
                   template_classes("lobby-header-card"),
                   parent=lobby)
area = Node("div", "studies-area",
            [c for c in template_classes("studies-area")
             if c != "hidden"], parent=lobby)
view = Node("div", "study-gambit-view",
            [c for c in template_classes("study-gambit-view")
             if c != "hidden"], parent=area)
header_row = Node("div", classes=["gambit-header-row", "flex",
                                  "items-center", "justify-between",
                                  "gap-2"], parent=view)
back_top = Node("button", "gambit-back-top",
                template_classes("gambit-back-top"),
                parent=header_row)
title = Node("h3", "gambit-title",
             template_classes("gambit-title"), parent=header_row)
progress = Node("span", "gambit-progress",
                template_classes("gambit-progress"),
                parent=header_row)
guide = Node("div", "gambit-guide",
             template_classes("gambit-guide"), parent=view)
capy = Node("img", "gambit-guide-capy", parent=guide)
guide_wrap = Node("p", "gambit-guide-text-wrap", parent=guide)
guide_name = Node("strong", classes=["capybara-guide-name"],
                  parent=guide_wrap)
guide_text = Node("span", "gambit-guide-text", parent=guide_wrap)
prompt_row = Node("div", classes=["gambit-prompt-row"], parent=view)
prompt = Node("p", "gambit-prompt",
              template_classes("gambit-prompt"), parent=prompt_row)
step = Node("span", "gambit-step", classes=["gambit-step"],
            parent=prompt_row)
board_wrap = Node("div", "gambit-board-wrap",
                  template_classes("gambit-board-wrap"), parent=view)
board_el = Node("div", "gambit-board", parent=board_wrap)
status = Node("p", "gambit-status",
              template_classes("gambit-status"), parent=view)
bar = Node("div", classes=["gambit-action-bar"], parent=view)
controls = Node("div", classes=["gambit-controls"], parent=bar)
prev_btn = Node("button", "gambit-prev-button",
                template_classes("gambit-prev-button"),
                parent=controls)
next_btn = Node("button", "gambit-next-button",
                template_classes("gambit-next-button"),
                parent=controls)
subcontrols = Node("div", classes=["gambit-subcontrols"],
                   parent=bar)
back_btn = Node("button", "gambit-back-button",
                template_classes("gambit-back-button"),
                parent=subcontrols)
repeat_btn = Node("button", "gambit-repeat-button",
                  template_classes("gambit-repeat-button"),
                  parent=subcontrols)
exercises_btn = Node("button", "gambit-exercises-button",
                     template_classes("gambit-exercises-button"),
                     parent=subcontrols)
secondary_btn = Node("button", "gambit-secondary-button",
                     [c for c in template_classes(
                         "gambit-secondary-button") if c != "hidden"],
                     parent=subcontrols)
variants_el = Node("div", "gambit-variants",
                   classes=["gambit-variants"], parent=view)
check("p-4" in body.classes and "surface" in area.classes
      and "btn-primary" in next_btn.classes
      and "study-board-wrap" in board_wrap.classes
      and "min-h-6" in status.classes
      and "text-sm" in status.classes,
      "classes reais do template no modelo (p-4/surface/btn-primary/"
      "study-board-wrap/min-h-6/text-sm)")


def compound_ok(compound, node):
    compound = compound.strip()
    if not compound:
        return False
    # pseudo-elemento: não é o elemento da pilha
    if "::" in compound:
        return False
    for func in ("has", "not", "is", "where"):
        while f":{func}(" in compound:
            start = compound.index(f":{func}(")
            depth, j = 1, start + len(func) + 2
            while j < len(compound) and depth:
                depth += (compound[j] == "(") - (compound[j] == ")")
                j += 1
            inner = compound[start + len(func) + 2:j - 1]
            if func == "not":
                if any(selector_ok(s.strip(), node)
                       for s in split_top(inner, ",")):
                    return False
            elif func == "has":
                found = any(
                    selector_ok(s.strip(), desc)
                    for s in split_top(inner, ",")
                    for desc in node.descendants())
                if not found:
                    return False
            else:
                if not any(selector_ok(s.strip(), node)
                           for s in split_top(inner, ",")):
                    return False
            compound = compound[:start] + compound[j:]
    for attr in re.findall(r"\[([^\]]+)\]", compound):
        m = re.fullmatch(
            r'([\w-]+)(?:([~|^$*]?=)"?([^"\]]*)"?)?', attr.strip())
        if not m:
            return False
        name, op, val = m.groups()
        actual = node.attrs.get(name)
        if name == "id":
            actual = node.id
        elif name == "class":
            actual = " ".join(sorted(node.classes))
        if actual is None:
            return False
        if op == "=" and actual != val:
            return False
        if op == "^=" and not actual.startswith(val):
            return False
        if op == "$=" and not actual.endswith(val):
            return False
        if op == "*=" and val not in actual:
            return False
        if op == "~=" and val not in actual.split():
            return False
        if op == "|=" and not (actual == val
                                or actual.startswith(val + "-")):
            return False
    compound = re.sub(r"\[[^\]]+\]", "", compound)
    for pseudo in re.findall(r":([\w-]+)(?:\([^)]*\))?", compound):
        if pseudo == "root":
            if node is not html:
                return False
        elif pseudo in ("hover", "focus", "focus-visible", "active",
                        "disabled", "checked", "visited", "target"):
            return False  # estado não ativo na medição
        elif pseudo == "first-child":
            if node.parent and node.parent.children[0] is not node:
                return False
        elif pseudo == "last-child":
            if node.parent and node.parent.children[-1] is not node:
                return False
        elif pseudo == "empty":
            if node.children:
                return False
        else:
            return False
    compound = re.sub(r":[\w-]+(\([^)]*\))?", "", compound)
    for id_ in re.findall(r"#([\w-]+)", compound):
        if node.id != id_:
            return False
    for cls in re.findall(r"\.((?:\\.|[\w-]) +)".replace(" ", ""),
                          compound):
        if cls.replace("\\", "") not in node.classes:
            return False
    tag = re.match(r"^([a-z][\w-]*|\*)", compound)
    if tag and tag.group(1) != "*" and node.tag != tag.group(1):
        return False
    return True


def selector_ok(selector, node):
    return _selector_ok_cached(selector, id(node), node)


@lru_cache(maxsize=None)
def _selector_ok_cached(selector, _node_id, node):
    parts = []
    buf, depth = "", 0
    for ch in selector.strip():
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0 and ch in ">+~":
            if buf.strip():
                parts.append(buf.strip())
            parts.append(ch)
            buf = ""
        elif depth == 0 and ch.isspace():
            if buf.strip():
                parts.append(buf.strip())
                buf = ""
            if parts and parts[-1] not in (">", "+", "~", " "):
                parts.append(" ")
        else:
            buf += ch
    if buf.strip():
        parts.append(buf.strip())
    parts = [p for i, p in enumerate(parts)
             if not (p == " " and (i == 0 or i == len(parts) - 1
                                   or parts[i - 1] in ">+~"
                                   or parts[i + 1] in ">+~"))]
    if not parts or not compound_ok(parts[-1], node):
        return False
    current = node
    i = len(parts) - 1
    while i > 0:
        combinator = parts[i - 1] if parts[i - 1] in (
            ">", "+", "~", " ") else " "
        target = parts[i - 2] if parts[i - 1] in (
            ">", "+", "~", " ") else parts[i - 1]
        step_back = 2 if parts[i - 1] in (">", "+", "~", " ") else 1
        if combinator == ">":
            current = current.parent
            if current is None or not compound_ok(target, current):
                return False
        elif combinator in ("+", "~"):
            if current.parent is None:
                return False
            siblings = current.parent.children
            at = siblings.index(current)
            pool = siblings[at - 1:at] if combinator == "+" \
                else siblings[:at]
            found = [s for s in reversed(pool)
                     if compound_ok(target, s)]
            if not found:
                return False
            current = found[0]
        else:
            ancestor = current.parent
            while ancestor is not None and not compound_ok(
                    target, ancestor):
                ancestor = ancestor.parent
            if ancestor is None:
                return False
            current = ancestor
        i -= step_back
    return True


_EFFECTIVE_CACHE = {}


def effective(node, width, height, rules=None):
    cache_key = (id(node), width, height,
                 id(rules) if rules is not None else 0)
    if cache_key in _EFFECTIVE_CACHE:
        return _EFFECTIVE_CACHE[cache_key]
    winners = {}
    for rule in (RULES if rules is None else rules):
        if not media_ok(tuple(rule["media"]), width, height):
            continue
        if not selector_ok(rule["selector"], node):
            continue
        spec = specificity(rule["selector"])
        for prop, value, important in rule["decls"]:
            key = (important, spec, rule["order"])
            if prop not in winners or key >= winners[prop][0]:
                winners[prop] = (key, value, rule)
    result = {prop: (value, rule)
              for prop, (_k, value, rule) in winners.items()}
    _EFFECTIVE_CACHE[cache_key] = result
    return result


def custom_props(node, width, height, rules=None):
    props = {}
    chain = []
    current = node
    while current is not None:
        chain.append(current)
        current = current.parent
    for ancestor in reversed(chain):
        for prop, (value, _rule) in effective(
                ancestor, width, height, rules).items():
            if prop.startswith("--"):
                props[prop] = value
    return props


def resolve_vars(value, props):
    for _ in range(10):
        m = re.search(r"var\(\s*(--[\w-]+)\s*(?:,([^)]*))?\)", value)
        if not m:
            return value
        replacement = props.get(m.group(1), (m.group(2) or "").strip())
        value = value[:m.start()] + replacement + value[m.end():]
    return value


def length(value, width, height, percent_base=0.0, font_px=16.0,
           props=None):
    """Avalia comprimento CSS (px/rem/em/vw/vh/svh/%/calc/min/max)."""
    if value is None:
        return 0.0
    value = resolve_vars(str(value).strip(), props or {})
    value = re.sub(r"env\([^)]*\)", "0px", value)
    tokens = re.findall(
        r"\d*\.?\d+(?:px|rem|em|vw|vh|svh|dvh|%)?|[()+\-*/,]|"
        r"[a-z]+", value)
    pos = [0]

    def peek():
        return tokens[pos[0]] if pos[0] < len(tokens) else None

    def parse_expr():
        result = parse_term()
        while peek() in ("+", "-"):
            op = tokens[pos[0]]
            pos[0] += 1
            rhs = parse_term()
            result = result + rhs if op == "+" else result - rhs
        return result

    def parse_term():
        result = parse_factor()
        while peek() in ("*", "/"):
            op = tokens[pos[0]]
            pos[0] += 1
            rhs = parse_factor()
            result = result * rhs if op == "*" else result / rhs
        return result

    def parse_factor():
        token = peek()
        if token is None:
            return 0.0
        if token == "-":
            pos[0] += 1
            return -parse_factor()
        if token == "+":
            pos[0] += 1
            return parse_factor()
        if token == "(":
            pos[0] += 1
            result = parse_expr()
            if peek() == ")":
                pos[0] += 1
            return result
        if token in ("calc", "min", "max", "clamp"):
            pos[0] += 1
            if peek() == "(":
                pos[0] += 1
            args = [parse_expr()]
            while peek() == ",":
                pos[0] += 1
                args.append(parse_expr())
            if peek() == ")":
                pos[0] += 1
            if token == "calc":
                return args[0]
            if token == "min":
                return min(args)
            if token == "max":
                return max(args)
            return max(args[0], min(args[1], args[2]))
        pos[0] += 1
        m = re.fullmatch(r"(\d*\.?\d+)(px|rem|em|vw|vh|svh|dvh|%)?",
                         token)
        if not m:
            return 0.0
        number, unit = float(m.group(1)), m.group(2) or "px"
        return {
            "px": number, "rem": number * 16,
            "em": number * font_px, "vw": number * width / 100,
            "vh": number * height / 100,
            "svh": number * height / 100,
            "dvh": number * height / 100,
            "%": number * percent_base / 100,
        }[unit]

    return parse_expr()


_STYLE_CACHE = {}


def _style_cached(node, width, height, rules=None):
    key = (id(node), width, height, id(rules) if rules else 0)
    if key not in _STYLE_CACHE:
        _STYLE_CACHE[key] = Style(node, width, height, rules)
    return _STYLE_CACHE[key]


class Style:
    """Valores vencedores + fonte/line-height computados herdados."""

    def __init__(self, node, width, height, rules=None):
        self.node, self.width, self.height = node, width, height
        self.rules = rules
        self.eff = effective(node, width, height, rules)
        self.props = custom_props(node, width, height, rules)
        parent = (_style_cached(node.parent, width, height, rules)
                  if node.parent is not None else None)
        parent_font = parent.font_px if parent else 16.0
        raw_font = self.value("font-size")
        self.font_px = (length(raw_font, width, height,
                               percent_base=parent_font,
                               font_px=parent_font, props=self.props)
                        if raw_font else parent_font)
        raw_lh = self.value("line-height")
        if raw_lh:
            if re.fullmatch(r"\d*\.?\d+", raw_lh.strip()):
                self.line_px = float(raw_lh) * self.font_px
            else:
                self.line_px = length(
                    raw_lh, width, height, percent_base=self.font_px,
                    font_px=self.font_px, props=self.props)
        elif parent:
            self.line_px = parent.line_px
        else:
            self.line_px = 1.5 * self.font_px

    def value(self, prop):
        entry = self.eff.get(prop)
        return entry[0] if entry else None

    def winner(self, prop):
        entry = self.eff.get(prop)
        return entry[1]["selector"] if entry else None

    def len(self, prop, percent_base=0.0):
        return length(self.value(prop), self.width, self.height,
                      percent_base=percent_base,
                      font_px=self.font_px, props=self.props)

    def box(self, kind, side, percent_base=0.0):
        return self.len(f"{kind}-{side}", percent_base)

    def border(self, side):
        return self.len(f"border-{side}-width")


# Larguras de avanço (em) extraídas das fontes reais Bold.
NOTO = {' ': 0.26, '(': 0.339, ')': 0.339, '+': 0.572, '-': 0.322, '/': 0.413, '1': 0.572, '3': 0.572, '4': 0.572, '5': 0.572, '6': 0.572, '7': 0.572, ':': 0.285, 'A': 0.69, 'B': 0.672, 'C': 0.637, 'D': 0.74, 'E': 0.56, 'F': 0.549, 'G': 0.724, 'H': 0.765, 'J': 0.331, 'K': 0.664, 'L': 0.565, 'M': 0.943, 'N': 0.813, 'O': 0.796, 'P': 0.628, 'Q': 0.796, 'R': 0.66, 'S': 0.551, 'T': 0.579, 'V': 0.65, 'W': 0.967, 'Z': 0.579, 'a': 0.604, 'b': 0.633, 'c': 0.514, 'd': 0.633, 'e': 0.591, 'f': 0.387, 'g': 0.633, 'h': 0.657, 'i': 0.305, 'j': 0.305, 'k': 0.62, 'l': 0.305, 'm': 0.982, 'n': 0.657, 'o': 0.619, 'p': 0.633, 'q': 0.633, 'r': 0.454, 's': 0.497, 't': 0.434, 'u': 0.657, 'v': 0.569, 'w': 0.856, 'x': 0.578, 'y': 0.569, 'z': 0.488, '{': 0.394, '}': 0.394, 'Ç': 0.637, 'Ü': 0.756, 'á': 0.604, 'ã': 0.604, 'ç': 0.514, 'é': 0.591, 'ê': 0.591, 'ó': 0.619, 'ö': 0.619, 'ú': 0.657, 'ü': 0.657, 'ı': 0.305, 'ş': 0.497, 'В': 0.672, 'М': 0.943, 'Н': 0.765, 'П': 0.745, 'Р': 0.628, 'С': 0.637, 'У': 0.663, 'Х': 0.667, 'а': 0.604, 'б': 0.622, 'в': 0.629, 'г': 0.478, 'д': 0.664, 'е': 0.591, 'з': 0.555, 'и': 0.72, 'к': 0.619, 'л': 0.645, 'н': 0.662, 'о': 0.619, 'п': 0.652, 'р': 0.633, 'т': 0.553, 'у': 0.569, 'ч': 0.656, 'ш': 0.969, 'ы': 0.85, 'ю': 0.877, 'я': 0.593, 'і': 0.305, '’': 0.217}
LIB = {' ': 0.2778, '(': 0.333, ')': 0.333, '+': 0.584, '-': 0.333, '/': 0.2778, '1': 0.5562, '3': 0.5562, '4': 0.5562, '5': 0.5562, '6': 0.5562, '7': 0.5562, ':': 0.333, 'A': 0.7222, 'B': 0.7222, 'C': 0.7222, 'D': 0.7222, 'E': 0.667, 'F': 0.6108, 'G': 0.7778, 'H': 0.7222, 'J': 0.5562, 'K': 0.7222, 'L': 0.6108, 'M': 0.833, 'N': 0.7222, 'O': 0.7778, 'P': 0.667, 'Q': 0.7778, 'R': 0.7222, 'S': 0.667, 'T': 0.6108, 'V': 0.667, 'W': 0.9438, 'Z': 0.6108, 'a': 0.5562, 'b': 0.6108, 'c': 0.5562, 'd': 0.6108, 'e': 0.5562, 'f': 0.333, 'g': 0.6108, 'h': 0.6108, 'i': 0.2778, 'j': 0.2778, 'k': 0.5562, 'l': 0.2778, 'm': 0.8892, 'n': 0.6108, 'o': 0.6108, 'p': 0.6108, 'q': 0.6108, 'r': 0.3892, 's': 0.5562, 't': 0.333, 'u': 0.6108, 'v': 0.5562, 'w': 0.7778, 'x': 0.5562, 'y': 0.5562, 'z': 0.5, '{': 0.3892, '}': 0.3892, 'Ç': 0.7222, 'Ü': 0.7222, 'á': 0.5562, 'ã': 0.5562, 'ç': 0.5562, 'é': 0.5562, 'ê': 0.5562, 'ó': 0.6108, 'ö': 0.6108, 'ú': 0.6108, 'ü': 0.6108, 'ı': 0.2778, 'ş': 0.5562, 'В': 0.7222, 'М': 0.833, 'Н': 0.7222, 'П': 0.7188, 'Р': 0.667, 'С': 0.7222, 'У': 0.6221, 'Х': 0.667, 'а': 0.5562, 'б': 0.6177, 'в': 0.6147, 'г': 0.4165, 'д': 0.6348, 'е': 0.5562, 'з': 0.4971, 'и': 0.6147, 'к': 0.5005, 'л': 0.6353, 'н': 0.604, 'о': 0.6108, 'п': 0.604, 'р': 0.6108, 'т': 0.4897, 'у': 0.5562, 'ч': 0.5806, 'ш': 0.8335, 'ы': 0.854, 'ю': 0.854, 'я': 0.5835, 'і': 0.2778, '’': 0.2778}
DEJAVU = {' ': 0.3481, '(': 0.457, ')': 0.457, '+': 0.8379, '-': 0.415, '/': 0.3652, '1': 0.6958, '3': 0.6958, '4': 0.6958, '5': 0.6958, '6': 0.6958, '7': 0.6958, ':': 0.3999, 'A': 0.7739, 'B': 0.7622, 'C': 0.7339, 'D': 0.8301, 'E': 0.6831, 'F': 0.6831, 'G': 0.8208, 'H': 0.8369, 'J': 0.3721, 'K': 0.7749, 'L': 0.6372, 'M': 0.9951, 'N': 0.8369, 'O': 0.8501, 'P': 0.7329, 'Q': 0.8501, 'R': 0.77, 'S': 0.7202, 'T': 0.6821, 'V': 0.7739, 'W': 1.103, 'Z': 0.7251, 'a': 0.6748, 'b': 0.7158, 'c': 0.5928, 'd': 0.7158, 'e': 0.6782, 'f': 0.4351, 'g': 0.7158, 'h': 0.7119, 'i': 0.3428, 'j': 0.3428, 'k': 0.665, 'l': 0.3428, 'm': 1.042, 'n': 0.7119, 'o': 0.687, 'p': 0.7158, 'q': 0.7158, 'r': 0.4932, 's': 0.5952, 't': 0.478, 'u': 0.7119, 'v': 0.6519, 'w': 0.9238, 'x': 0.645, 'y': 0.6519, 'z': 0.582, '{': 0.7119, '}': 0.7119, 'Ç': 0.7339, 'Ü': 0.812, 'á': 0.6748, 'ã': 0.6748, 'ç': 0.5928, 'é': 0.6782, 'ê': 0.6782, 'ó': 0.687, 'ö': 0.687, 'ú': 0.7119, 'ü': 0.7119, 'ı': 0.3428, 'ş': 0.5952, 'В': 0.7622, 'М': 0.9951, 'Н': 0.8369, 'П': 0.8369, 'Р': 0.7329, 'С': 0.7339, 'У': 0.771, 'Х': 0.771, 'а': 0.6748, 'б': 0.6982, 'в': 0.6328, 'г': 0.5225, 'д': 0.8076, 'е': 0.6782, 'з': 0.5811, 'и': 0.7007, 'к': 0.6787, 'л': 0.7324, 'н': 0.6909, 'о': 0.687, 'п': 0.6909, 'р': 0.7158, 'т': 0.5796, 'у': 0.6519, 'ч': 0.6865, 'ш': 1.062, 'ы': 0.9043, 'ю': 0.9722, 'я': 0.6421, 'і': 0.3428, 'ئ': 0.9165, 'ا': 0.3428, 'ب': 1.0049, 'ة': 0.5903, 'ت': 1.0049, 'ج': 0.7207, 'ح': 0.7207, 'خ': 0.7207, 'د': 0.5132, 'ر': 0.5757, 'س': 1.3799, 'ط': 1.0386, 'ع': 0.6831, 'غ': 0.6831, 'ق': 0.894, 'ك': 0.9165, 'ل': 0.8677, 'م': 0.7329, 'ن': 0.8535, 'و': 0.6216, 'ي': 0.9165, '’': 0.3799}
FONTS = {"Noto": NOTO, "Liberation": LIB, "DejaVu": DEJAVU}


def text_width(text, font_px, font):
    table = FONTS[font]
    total = 0.0
    for ch in text:
        if ch in table:
            total += table[ch]
        elif "\u4e00" <= ch <= "\u9fff":
            total += 1.0
        elif ch in ("\u0902\u0901\u093f\u0941\u0942\u0947\u094b"
                    "\u094c\u094d\u093e"):
            total += 0.0
        else:
            total += 0.6
    return total * font_px


def wrap_lines(text, font_px, font, available):
    """Quebra por palavra; (linhas, palavra_quebrada)."""
    words = text.split()
    if not words:
        return 1, False
    lines, current, broken = 1, 0.0, False
    space = text_width(" ", font_px, font)
    for word in words:
        word_w = text_width(word, font_px, font)
        if word_w > available + 0.01:
            broken = True
        if current == 0:
            current = word_w
        elif current + space + word_w <= available + 0.01:
            current += space + word_w
        else:
            lines += 1
            current = word_w
    return lines, broken


def button_height(style, label, button_width, font="Noto"):
    text_w = (button_width - style.box("padding", "left")
              - style.box("padding", "right")
              - style.border("left") - style.border("right"))
    lines, broken = wrap_lines(label, style.font_px, font, text_w)
    content = (lines * style.line_px
               + style.box("padding", "top")
               + style.box("padding", "bottom")
               + style.border("top") + style.border("bottom"))
    return max(style.len("min-height"), content), lines, broken, text_w


# Rótulos reais: curtos visíveis + completos do JS, principais dos
# dados (próxima lição de cada variante + próximo gambito).
studies_js = open(os.path.join(
    BASE_DIR, "static", "capybara-studies.js"),
    encoding="utf-8").read()
pt_line = next(line for line in studies_js.split("\n")
               if line.startswith("    pt: { daily:"))
pt_text = dict(re.findall(r"(\w+): '((?:[^'\\]|\\.)*)'", pt_line))
primary_labels = (
    ["Próxima lição: " + v["names"]["pt"]
     for g in gambits for v in g["variants"]]
    + ["Próximo gambito: " + g["names"]["pt"] for g in gambits]
    + [pt_text[k] for k in ("nextMove", "repeat", "goExercises",
                            "goLineExercises", "skipExercise",
                            "nextExercise", "reviewNext",
                            "completeGambit", "learnNow", "back")])
longest_primary = max(primary_labels, key=len)
secondary_4col = [pt_text[k] for k in (
    "menuShort", "trainShort", "repeatShort", "lessonShort",
    "moveShort", "solShort", "reviewBlockShort",
    "restartShort")] + ["Voltar 1/5", "Voltar passo 3"]
secondary_3col = [pt_text["menuShort"], pt_text["learnNow"],
                  pt_text["exerciseAnyway"]]
secondary_2col = [pt_text["menuShort"],
                  pt_text["reviewVariantsShort"]]


def derive_stack(width, height, rules=None, font="Noto"):
    """Pilha derivada dos vencedores da cascata (sem constantes)."""
    def st(node):
        return Style(node, width, height, rules)
    body_s, lobby_s, area_s = st(body), st(lobby), st(area)
    header_s, back_top_s = st(header_row), st(back_top)
    title_s, progress_s = st(title), st(progress)
    guide_s, capy_s, guide_wrap_s = st(guide), st(capy), st(guide_wrap)
    guide_text_s = st(guide_text)
    prompt_row_s, prompt_s, step_s = st(prompt_row), st(prompt), st(step)
    board_s, status_s, bar_s = st(board_wrap), st(status), st(bar)
    controls_s, prev_s, next_s = st(controls), st(prev_btn), st(next_btn)
    sub_s = st(subcontrols)
    secondary_styles = [st(back_btn), st(repeat_btn),
                        st(exercises_btn), st(secondary_btn)]

    inner = (width - body_s.box("padding", "left")
             - body_s.box("padding", "right")
             - area_s.border("left") - area_s.border("right")
             - area_s.box("padding", "left")
             - area_s.box("padding", "right"))
    # Cabeçalho da view
    header_h = max(
        header_s.len("min-height"),
        button_height(back_top_s, pt_text["back"], 90, font)[0],
        title_s.line_px, progress_s.line_px)
    # Guia: clamp vencedor x linhas, capy, padding/borda
    clamp_raw = guide_text_s.value("-webkit-line-clamp")
    clamp = int(clamp_raw) if clamp_raw and clamp_raw.isdigit() else 3
    guide_h = (guide_s.box("margin", "top")
               + guide_s.border("top") + guide_s.border("bottom")
               + guide_s.box("padding", "top")
               + guide_s.box("padding", "bottom")
               + max(capy_s.len("height"),
                     clamp * guide_wrap_s.line_px))
    # Prompt: 2 linhas reservadas pelo min-height vencedor
    prompt_h = (prompt_row_s.box("margin", "top")
                + max(prompt_row_s.len("min-height"),
                      2 * prompt_s.line_px, step_s.line_px))
    # Tabuleiro: fórmula vencedora, teto da largura útil, quadrado
    board_w = length(board_s.value("width"), width, height,
                     percent_base=inner, font_px=board_s.font_px,
                     props=board_s.props)
    max_w = board_s.value("max-width")
    if max_w and max_w != "none":
        board_w = min(board_w, length(
            max_w, width, height, percent_base=inner,
            font_px=board_s.font_px, props=board_s.props))
    board_w = min(board_w, inner)
    board_h = (board_s.box("margin", "top") + board_w
               + board_s.box("margin", "bottom"))
    # Status: pior caso 2 linhas (reserva vencedora)
    status_h = (status_s.box("margin", "top")
                + max(status_s.len("min-height"),
                      2 * status_s.line_px)
                + status_s.box("margin", "bottom"))
    # Barra: principal mais longo + Anterior; secundários 4 colunas
    grid = controls_s.value("grid-template-columns") or ""
    prev_col = length(grid.split()[0], width, height,
                      percent_base=inner, props=controls_s.props) \
        if grid and grid.split()[0].endswith("px") else 0.0
    controls_gap = controls_s.len("column-gap")
    primary_w = inner - prev_col - controls_gap
    primary_h, primary_lines, primary_broken, primary_text_w = \
        button_height(next_s, longest_primary, primary_w, font)
    prev_h, prev_lines, prev_broken, prev_text_w = button_height(
        prev_s, pt_text["previous"], prev_col, font)
    sub_gap = sub_s.len("column-gap")
    secondary_results = {}
    for cols, labels in ((4, secondary_4col), (3, secondary_3col),
                         (2, secondary_2col)):
        col_w = (inner - (cols - 1) * sub_gap) / cols
        worst = 0.0
        for label in labels:
            for style in secondary_styles:
                h, lines, broken, text_w = button_height(
                    style, label, col_w, font)
                worst = max(worst, h)
                secondary_results[(cols, label)] = (
                    lines, broken, text_w, col_w)
        secondary_results[("height", cols)] = worst
    bar_h = (bar_s.box("padding", "top")
             + max(primary_h, prev_h)
             + sub_s.box("margin", "top")
             + secondary_results[("height", 4)]
             + bar_s.box("padding", "bottom"))
    lobby_header_s = st(header_card)
    lobby_gap = 0.0
    if lobby_header_s.value("display") != "none":
        lobby_gap = lobby_s.len("row-gap")
    stack = (body_s.box("padding", "top")
             + lobby_s.box("margin", "top") + lobby_gap
             + area_s.border("top") + area_s.box("padding", "top")
             + header_h + guide_h + prompt_h + board_h + status_h
             + bar_h)
    sticky_bottom = length(bar_s.value("bottom"), width, height,
                           props=bar_s.props)
    return {
        "stack": stack, "inner": inner, "board": board_w,
        "header": header_h, "guide": guide_h, "prompt": prompt_h,
        "status": status_h, "bar": bar_h,
        "primary_h": primary_h, "primary_lines": primary_lines,
        "primary_broken": primary_broken,
        "primary_text_w": primary_text_w, "primary_w": primary_w,
        "prev_lines": prev_lines, "prev_broken": prev_broken,
        "prev_text_w": prev_text_w, "prev_col": prev_col,
        "secondary": secondary_results,
        "sticky_bottom": sticky_bottom,
        "body_pad_top": body_s.box("padding", "top"),
        "body_pad_inline": body_s.box("padding", "left"),
        "area_border": area_s.border("top"),
        "next_font": next_s.font_px,
        "next_min_height": next_s.len("min-height"),
        "next_winner": next_s.winner("font-size"),
        "body_winner": body_s.winner("padding-left"),
        "area_winner": area_s.winner("border-top-width"),
        "bar_bottom_raw": bar_s.value("bottom"),
        "bar_z": bar_s.value("z-index"),
        "prompt_nowrap": prompt_s.value("white-space"),
        "prompt_ellipsis": prompt_s.value("text-overflow"),
        "status_min_height": status_s.len("min-height"),
        "status_line": status_s.line_px,
    }


for width, height, limit in ((320, 568, 492), (360, 640, 564)):
    for font in ("Noto", "Liberation"):
        d = derive_stack(width, height, font=font)
        print(f"pilha {width}x{height} {font}: {d['stack']:.1f} "
              f"<= {limit} (tabuleiro {d['board']:.0f}, barra "
              f"{d['bar']:.1f}, status {d['status']:.1f}, guia "
              f"{d['guide']:.1f}, principal {d['primary_lines']} "
              f"linhas, texto {d['primary_text_w']:.0f}px)")
        check(d["stack"] <= limit,
              f"pilha {width}x{height} {font} <= {limit}: "
              f"{d['stack']:.1f}")
        check(d["stack"] <= height - d["sticky_bottom"] + 0.01,
              f"pilha sem sobrepor status/nav {width}x{height} "
              f"{font}: {d['stack']:.1f} vs "
              f"{height - d['sticky_bottom']:.1f}")
        check(d["primary_lines"] <= 2 and not d["primary_broken"],
              f"principal mais longo <=2 linhas {width} {font}: "
              f"{longest_primary}")
        check(d["prev_lines"] <= 1 and not d["prev_broken"],
              f"Anterior inteiro {width} {font}")
        for (cols, label), result in d["secondary"].items():
            if not isinstance(cols, int):
                continue
            lines, broken, _tw, _cw = result
            check(lines <= 2 and not broken,
                  f"secundário {cols} colunas '{label}' <=2 linhas "
                  f"sem quebrar palavra {width} {font}: {lines}")
    d = derive_stack(width, height)
    check(abs(d["next_font"] - 15.2) < 0.01
          and d["next_min_height"] == 48,
          f"principal escopado vence .btn-primary {width}: "
          f"{d['next_font']}px/{d['next_min_height']}px via "
          f"{d['next_winner']}")
    check(d["body_pad_inline"] == 6 and d["area_border"] == 1,
          f"body.p-4/borda .surface na conta {width}: inline "
          f"{d['body_pad_inline']}, borda {d['area_border']}")
    check(d["status_min_height"] >= 2 * d["status_line"] - 0.01,
          f"status reserva 2 linhas {width}")
    check("var(--beta-nav-height)" in (d["bar_bottom_raw"] or "")
          and d["bar_z"] == "var(--z-section-bar)",
          f"barra sticky acima da nav {width}")
    check(d["prompt_nowrap"] != "nowrap"
          and d["prompt_ellipsis"] != "ellipsis",
          f"prompt sem cortar {width}")
    check(d["board"] / 8 >= 29, f"casa tocável {width}: "
          f"{d['board'] / 8:.1f}px")

# Todos os 110+ rótulos de principal a 320px, quebra por palavra
d320 = derive_stack(320, 568)
for font in ("Noto", "Liberation"):
    bad = []
    for label in primary_labels:
        lines, broken = wrap_lines(
            label, d320["next_font"], font, d320["primary_text_w"])
        if lines > 2 or broken:
            bad.append((label, lines, broken))
    check(not bad, f"{len(primary_labels)} rótulos de principal "
                   f"<=2 linhas a 320px {font}: {bad[:4]}")
# Secundários curtos nos outros idiomas: palavra mais longa cabe
# na coluna de 4 a 320px (métrica Noto; zh/hi/ar por estimativa).
sec_text_w = d320["secondary"][(4, secondary_4col[0])][2]
for m in re.finditer(r"(\w+Short): '([^']*)'", studies_js):
    if m.group(1) == "solutionShort":
        continue  # completo no aria; visível é solShort
    label = m.group(2).replace("{n}", "3")
    avail = (d320["secondary"][(2, secondary_2col[0])][2]
             if m.group(1) == "reviewVariantsShort" else sec_text_w)
    for word in label.split():
        check(text_width(word, 12, "Noto") <= avail + 6,
              f"rótulo curto {m.group(1)} '{label}' palavra cabe: "
              f"{word} {text_width(word, 12, 'Noto'):.0f}px vs "
              f"{avail:.0f}px")

# Outros tamanhos: sem regressão de fórmula/barra/PC
for width, height in ((390, 844), (844, 390), (1280, 800)):
    d = derive_stack(width, height)
    print(f"pilha {width}x{height}: {d['stack']:.1f}, tabuleiro "
          f"{d['board']:.0f}, bottom {d['bar_bottom_raw']}")
    check(d["primary_lines"] <= 2,
          f"principal <=2 linhas {width}x{height}")
pc_variants = Style(variants_el, 1280, 800)
check("repeat(2" in (pc_variants.value(
    "grid-template-columns") or ""), "PC variantes 2 colunas")
check(Style(bar, 1280, 800).value("bottom") == "8px",
      "PC barra bottom 8px")

# Mutação da cascata: sem os vencedores, a conta tem que falhar.
def mutated_rules(drop):
    return [r for r in RULES if not drop(r)]


mut = derive_stack(320, 568, rules=mutated_rules(
    lambda r: ".gambit-action-bar .btn.btn-primary" in r["selector"]))
check(abs(mut["next_font"] - 16) < 0.01
      and mut["stack"] > d320["stack"],
      f"mutação sem regra escopada: principal volta a 16px e a "
      f"pilha cresce ({mut['stack']:.1f} > {d320['stack']:.1f})")
mut = derive_stack(320, 568, rules=mutated_rules(
    lambda r: "body:has(#study-gambit-view" in r["selector"]
    and any(p.startswith("padding") for p, _v, _i in r["decls"])))
check(mut["body_pad_inline"] > 6 and mut["inner"] < d320["inner"],
      f"mutação sem foco do body: body.p-4 vence "
      f"({mut['body_pad_inline']}px) e a largura útil cai")
mut = derive_stack(320, 568, rules=mutated_rules(
    lambda r: r["selector"] == ".surface"))
check(mut["area_border"] == 0
      and abs(mut["stack"] - d320["stack"]) > 0.5,
      "mutação sem .surface: borda de 1px some da conta "
      "(a conta real a enxerga)")

# JS: aria completo + sem describedby enganoso
check("aria-describedby', 'gambit-status'" not in studies_js
      and 'aria-describedby", "gambit-status"' not in studies_js,
      "sem aria-describedby apontando p/ gambit-status")
check("dataset.fullLabel" in studies_js
      and "reviewBlockShort" in studies_js,
      "rótulo curto visível + destino completo no aria")
check(">Menu</button>" in template and ">Treinar</button>" in template,
      "template nasce com rótulos curtos")

print(f"\n{checks[0]} verificações, {len(errors)} falhas")
sys.exit(1 if errors else 0)
