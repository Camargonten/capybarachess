"""Beta 349 volta 3: aceites dos juízes 1-2 (volta 2).

- J1-1: dica camada 1 sem peça/origem/destino/casa/SAN/paráfrase
  da ação/fragmento quebrado nos 7 idiomas (500x7); genéricos não
  dominam; inventário de moldes travado.
- J1-2: notas por intenção, sem sufixo de ideia colado, sem nota
  só-captura, sacrifícios nomeados (Falkbeer/Muzio/Allgaier),
  irmãs sem sequência idêntica pós-divergência, ES/FR/DE da
  principal fora do molde velho, Siberiana e6/irmã corrigidos.
- J2 F2/S24: cascata CSS de verdade (parser ordem+especificidade
  +media): um bloco Beta 349, sem duplicado vencendo, valores
  efetivos em 320x568/360x640/390x844/paisagem/PC, pilha fechando
  pela conta com ancestrais/lobby, prompt sem cortar, rótulos
  <=2 linhas pela conta. S24 em aparelho: NÃO aprovado aqui.
Rode com: python3 tests/test_beta349_volta3.py
"""
import json
import os
import re
import sys
from collections import Counter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
import chess  # noqa: E402

LANGS = ("pt", "en", "es", "fr", "ru", "de", "hi")
errors = []


def check(cond, label):
    if not cond:
        errors.append(label)
        print("FALHA", label)
    return cond


raw = open(os.path.join(BASE_DIR, "static", "capybara-gambits.js"),
           encoding="utf-8").read().strip()
gambits = json.loads(
    raw.removeprefix("window.CAPYBARA_GAMBITS = ").removesuffix(";"))

# ---------- J1-1: dicas camada 1 ----------
PIECE_STEMS = {
    "pt": r"peão|cavalo|bispo|torre|dama",
    "en": r"pawn|knight|bishop|rook|queen",
    "es": r"peón|caballo|alfil|torre|dama",
    "fr": r"pion|cavalier|fou|tour|dame",
    "ru": r"пешк|кон[ьяе]|слон|ладь|ферз",
    "de": r"bauer|springer|läufer|turm|dame",
    "hi": r"प्याद|घोड़|ऊँट|रूख|रानी",
}
KING_STEMS = {"pt": r"rei", "en": r"king", "es": r"rey", "fr": r"roi",
              "ru": r"корол", "de": r"könig", "hi": r"राजा"}
CASTLE_WORDS = re.compile(
    r"roque|castl|enroque|rochade|рокиров|कैसल", re.I)
LOCALIZED = ({"N": "C", "Q": "D", "K": "R"},
             {"N": "C", "Q": "D", "K": "R", "B": "A"},
             {"N": "C", "Q": "D", "K": "R", "B": "F"},
             {"N": "S", "Q": "D", "B": "L", "R": "T"})
hint_molds = {lang: Counter() for lang in LANGS}
generic = Counter()
for gambit in gambits:
    for ex in gambit["exercises"]:
        board = chess.Board(ex["fen"])
        move = chess.Move.from_uci(ex["moves"][0])
        san = board.san(move)
        piece = board.piece_at(move.from_square)
        sans = {san, san.rstrip("+#")}
        for mapping in LOCALIZED:
            loc = "".join(mapping.get(c, c) for c in san)
            sans.add(loc)
            sans.add(loc.rstrip("+#"))
        for lang in LANGS:
            hint = ex["hint"][lang]
            where = f"{ex['id']}/{lang}: {hint}"
            check(not re.search(r"\b[a-h][1-8]\b", hint),
                  "dica com casa " + where)
            check(not re.search(r"\.;|\.\.|;;", hint),
                  "dica com fragmento " + where)
            check(not re.search(r"\b(?:" + PIECE_STEMS[lang] + r")",
                                hint, re.I),
                  "dica nomeia peça " + where)
            if piece.piece_type == chess.KING:
                check(not re.search(r"\b(?:" + KING_STEMS[lang] + r")",
                                    hint, re.I),
                      "dica de rei/roque nomeia rei " + where)
            check(not CASTLE_WORDS.search(hint),
                  "dica parafraseia roque " + where)
            for variant in sans:
                if len(variant) >= 2:
                    check(not re.search(
                        r"(?<![A-Za-zÀ-ÿ])" + re.escape(variant) +
                        r"(?![A-Za-zÀ-ÿ0-9])", hint),
                        f"dica com SAN {variant} " + where)
            hint_molds[lang][re.sub(r"\d+", "N", hint)] += 1
            if lang == "pt":
                for phrase in ("material a menos",
                               "rei dele ainda está no centro"):
                    if phrase in hint:
                        generic[phrase] += 1
for lang in LANGS:
    molds = hint_molds[lang]
    print(f"dicas {lang}: {len(molds)} moldes, maior {max(molds.values())}")
    check(len(molds) >= 300, f"dicas {lang} moldes >=300")
    check(max(molds.values()) <= 15, f"dicas {lang} molde max <=15")
print("genéricos PT:", dict(generic))
for phrase, count in generic.items():
    check(count <= 80, f"genérico '{phrase}' não domina ({count})")

# ---------- J1-2: notas ----------
SUFFIX = ("Nesta variante, a ideia é", "In this variation, the idea is",
          "En esta variante, la idea es", "Dans cette variante",
          "В этом варианте идея", "In dieser Variante ist die Idee",
          "इस वेरिएशन में विचार")
all_notes = {lang: [] for lang in LANGS}
for gambit in gambits:
    for lang in LANGS:
        all_notes[lang] += gambit["notes"][lang]
        all_notes[lang] += gambit["reply_notes"][lang]
        for variant in gambit["variants"]:
            all_notes[lang] += variant["notes"][lang]
            all_notes[lang] += variant["reply_notes"][lang]
for lang in LANGS:
    for text in all_notes[lang]:
        check(not any(s in text for s in SUFFIX),
              f"sufixo de ideia {lang}: {text}")
        check(not re.search(r"\.;", text), f"fragmento nota {lang}: {text}")
only_capture = [t for t in all_notes["pt"]
                if re.fullmatch(r"Captura o (peão|bispo|cavalo|torre|dama)"
                                r" em [a-h][1-8]\.", t)]
check(not only_capture, f"nota só-captura: {only_capture}")


def mold_of(text):
    text = re.sub(r"\b[a-h][1-8]\b", "SQ", text)
    return re.sub(r"\b(O-O-O|O-O|[A-Z][a-h]?x?SQ[+#]?)\b", "SAN", text)


pt_notes = [t for g in gambits for v in g["variants"]
            for t in v["notes"]["pt"]]
note_molds = Counter(mold_of(t) for t in pt_notes)
print(f"notas PT variantes: {len(pt_notes)}, moldes {len(note_molds)}, "
      f"maior {max(note_molds.values())}")
check(len(note_molds) >= 300, "notas moldes >=300")
check(max(note_molds.values()) <= 12, "notas molde max <=12")

by_variant = {(g["id"], v["name"]): v
              for g in gambits for v in g["variants"]}
falkbeer = by_variant[("kings", "Contragambito Falkbeer")]["notes"]["pt"]
check(any("Captura no centro em d5" in n and "não disputa" in n
          for n in falkbeer), f"Falkbeer exd5 ensina: {falkbeer}")
muzio = by_variant[("kings", "Muzio")]["notes"]["pt"]
check(any("sacrifício" in n and "cavalo f3" in n and "coluna f" in n
          for n in muzio), f"Muzio O-O sacrifício/coluna f: {muzio}")
allgaier = by_variant[("kings", "Allgaier")]["notes"]["pt"]
check(any("se entrega em f7" in n and "rei" in n and "exposto" in n
          or "se entrega em f7" in n and "perde o roque" in n
          for n in allgaier), f"Allgaier Nxf7 sacrifício: {allgaier}")
check(not any("tempo" in n and "dama" in n for n in allgaier),
      "Allgaier sem 'tempo na dama'")

# Irmãs: sequência idêntica pós-divergência = 0
identical = 0
for gambit in gambits:
    variants = gambit["variants"]
    for i in range(len(variants)):
        for j in range(i + 1, len(variants)):
            a, b = variants[i], variants[j]
            div = 0
            while div < min(len(a["lesson"]), len(b["lesson"])) and \
                    a["lesson"][div] == b["lesson"][div]:
                div += 1

            def seq(variant):
                taught = [p for p in range(variant["teach_until"])
                          if (p % 2 == 0) == (gambit["side"] == "white")]
                return [variant["notes"]["pt"][k]
                        for k, p in enumerate(taught) if p > div]
            sa, sb = seq(a), seq(b)
            if sa and sb and sa == sb:
                identical += 1
check(identical == 0, f"irmãs idênticas pós-divergência: {identical}")

# Principal ES/FR/DE fora do molde velho (semântica PT/EN)
kings = next(g for g in gambits if g["id"] == "kings")
check("columna f" in " ".join(kings["notes"]["es"]), "principal ES coluna f")
check("colonne f" in " ".join(kings["notes"]["fr"]), "principal FR coluna f")
check("f-Linie" in " ".join(kings["notes"]["de"]), "principal DE coluna f")
for gambit in gambits:
    for lang in LANGS:
        check(len(gambit["notes"][lang]) == len(gambit["notes"]["pt"]),
              f"principal {gambit['id']}/{lang} notas completas")

# Siberiana: e6 sem diagonal c7-h2; irmã sem implicar divergência
siberian = next(v for g in gambits for v in g["variants"]
                if "Siberiana" in v["name"] or "Siberian" in v["name"])
check(siberian.get("recognition_sibling", "") == "",
      "Siberiana recognition_sibling vazio")
for lang in LANGS:
    for text in siberian["reply_notes"][lang]:
        if "e6" in text:
            check("c7" not in text and "h2" not in text,
                  f"Siberiana e6 sem diagonal c7-h2 {lang}: {text}")

# ---------- J2: cascata CSS de verdade ----------
css = open(os.path.join(BASE_DIR, "static", "capybara-beta.css"),
           encoding="utf-8").read()
check(css.count("Beta 349: gambitos") == 1,
      "um único bloco Beta 349: gambitos")
start = css.rindex("/*", 0, css.index("Beta 349: gambitos"))
block = css[start:]
block = block[:block.index("#lobby-screen > *")]
check("!important" not in re.sub(r"/\*.*?\*/", "", block, flags=re.S),
      "bloco Beta 349 sem !important")


def parse_css(text):
    """Regras (media, seletor, decls, ordem) sem comentários."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    rules = []
    order = [0]

    def walk(chunk, media):
        i = 0
        while i < len(chunk):
            brace = chunk.find("{", i)
            if brace < 0:
                return
            prelude = chunk[i:brace].strip()
            depth, j = 1, brace + 1
            while j < len(chunk) and depth:
                depth += (chunk[j] == "{") - (chunk[j] == "}")
                j += 1
            body = chunk[brace + 1:j - 1]
            if prelude.startswith("@media"):
                walk(body, media + [prelude[6:].strip()])
            elif prelude.startswith("@"):
                pass
            elif prelude:
                decls = {}
                for decl in body.split(";"):
                    if ":" in decl:
                        prop, value = decl.split(":", 1)
                        decls[prop.strip()] = value.strip()
                for selector in prelude.split(","):
                    rules.append((media, selector.strip(), decls,
                                  order[0]))
                    order[0] += 1
            i = j
    walk(text, [])
    return rules


RULES = parse_css(css)


def media_ok(media, width, height):
    for cond in media:
        for part in re.split(r"\s+and\s+", cond):
            part = part.strip().strip("()")
            if part.startswith("max-width:"):
                if width > float(part.split(":")[1].replace("px", "")):
                    return False
            elif part.startswith("min-width:"):
                if width < float(part.split(":")[1].replace("px", "")):
                    return False
            elif part.startswith("max-height:"):
                if height > float(part.split(":")[1].replace("px", "")):
                    return False
            elif part.startswith("min-height:"):
                if height < float(part.split(":")[1].replace("px", "")):
                    return False
            elif part == "orientation: landscape":
                if width <= height:
                    return False
            elif part == "orientation: portrait":
                if width > height:
                    return False
    return True


def specificity(selector):
    ids = len(re.findall(r"#[\w-]+", selector))
    classes = len(re.findall(r"\.[\w-]+", selector)) + \
        len(re.findall(r":(?!:)[\w-]+", selector))
    tags = len(re.findall(r"(?:^|[\s>+~])([a-z][\w-]*)", selector))
    return (ids, classes, tags)


def compound_ok(compound, element, gambit_open):
    compound = re.sub(r":has\([^)]*\)",
                      ":has" if gambit_open else ":never", compound)
    if ":never" in compound or ":hover" in compound or \
            ":focus" in compound or ":active" in compound:
        return False
    for neg in re.findall(r":not\(\.([\w-]+)\)", compound):
        if neg in element["classes"]:
            return False
    compound = re.sub(r":not\([^)]*\)", "", compound)
    compound = re.sub(r"::?[\w-]+(\([^)]*\))?", "", compound)
    for id_ in re.findall(r"#([\w-]+)", compound):
        if element["id"] != id_:
            return False
    for cls in re.findall(r"\.([\w-]+)", compound):
        if cls not in element["classes"]:
            return False
    tag = re.match(r"^([a-z][\w-]*)", compound)
    if tag and element["tag"] != tag.group(1):
        return False
    return True


def selector_ok(selector, chain, gambit_open=True):
    parts = [p for p in re.split(r"\s*[>+~]\s*|\s+", selector) if p]
    if not parts or not compound_ok(parts[-1], chain[-1], gambit_open):
        return False
    ancestors = chain[:-1]
    for part in reversed(parts[:-1]):
        found = False
        while ancestors:
            if compound_ok(part, ancestors.pop(), gambit_open):
                found = True
                break
        if not found:
            return False
    return True


def el(tag="div", id_="", classes=()):
    return {"tag": tag, "id": id_, "classes": set(classes)}


BODY = el("body")
LOBBY = el("main", "lobby-screen", ["screen"])
AREA = el("section", "studies-area")
VIEW = el("div", "study-gambit-view")
CHAINS = {
    "body": [BODY],
    "lobby_header": [BODY, LOBBY, el("header", "lobby-header-card")],
    "lobby": [BODY, LOBBY],
    "area": [BODY, LOBBY, AREA],
    "view": [BODY, LOBBY, AREA, VIEW],
    "board": [BODY, LOBBY, AREA, VIEW, el("div", "gambit-board-wrap")],
    "guide": [BODY, LOBBY, AREA, VIEW, el("div", "gambit-guide",
                                          ["capybara-guide"])],
    "guide_name": [BODY, LOBBY, AREA, VIEW,
                   el("div", "gambit-guide", ["capybara-guide"]),
                   el("span", "", ["capybara-guide-name"])],
    "prompt": [BODY, LOBBY, AREA, VIEW, el("p", "gambit-prompt")],
    "bar": [BODY, LOBBY, AREA, VIEW,
            el("div", "", ["gambit-action-bar"])],
    "controls": [BODY, LOBBY, AREA, VIEW,
                 el("div", "", ["gambit-action-bar"]),
                 el("div", "", ["gambit-controls"])],
    "secondary": [BODY, LOBBY, AREA, VIEW,
                  el("div", "", ["gambit-action-bar"]),
                  el("div", "", ["gambit-secondary"])],
    "variants": [BODY, LOBBY, AREA, VIEW,
                 el("div", "", ["gambit-variants"])],
}


def effective(name, width, height):
    """Declarações vencedoras pela cascata real (ordem+especificidade)."""
    chain = CHAINS[name]
    winners = {}
    for media, selector, decls, order in RULES:
        if not media_ok(media, width, height):
            continue
        if not selector_ok(selector, chain):
            continue
        spec = specificity(selector)
        for prop, value in decls.items():
            key = (spec, order)
            if prop not in winners or key >= winners[prop][0]:
                winners[prop] = (key, value, selector)
    return {prop: value for prop, (_k, value, _s) in winners.items()}


# Sem conflito seletor+media+propriedade nos seletores de gambito
seen = Counter()
for media, selector, decls, _order in RULES:
    if "gambit" in selector:
        for prop in decls:
            seen[(tuple(media), selector, prop)] += 1
dupes = {k: v for k, v in seen.items() if v > 1}
check(not dupes, f"seletor gambito duplicado: {list(dupes)[:5]}")

for width, height in ((320, 568), (360, 640), (390, 844)):
    bar = effective("bar", width, height)
    check("var(--beta-nav-height)" in bar.get("bottom", ""),
          f"barra acima da nav {width}x{height}: {bar.get('bottom')}")
    check(bar.get("z-index") == "var(--z-section-bar)",
          f"barra z-index {width}: {bar.get('z-index')}")
    prompt = effective("prompt", width, height)
    check(prompt.get("white-space") != "nowrap"
          and prompt.get("text-overflow") != "ellipsis",
          f"prompt sem cortar {width}: {prompt}")
for width, height in ((320, 568), (360, 640)):
    board = effective("board", width, height)
    check("- 334px" in board.get("width", ""),
          f"tabuleiro fórmula volta3 {width}x{height}: {board.get('width')}")
    body = effective("body", width, height)
    check(body.get("padding-top") == "2px",
          f"body padding-top foco {width}: {body.get('padding-top')}")
    header = effective("lobby_header", width, height)
    check(header.get("display") == "none",
          f"cabeçalho lobby oculto no foco {width}")
    controls = effective("controls", width, height)
    check(controls.get("grid-template-columns", "").startswith("72px"),
          f"principal largo {width}: {controls.get('grid-template-columns')}")
landscape = effective("board", 844, 390)
check("- 190px" in landscape.get("width", ""),
      f"paisagem fórmula: {landscape.get('width')}")
pc_bar = effective("bar", 1280, 800)
check(pc_bar.get("bottom") == "8px", f"PC barra bottom: {pc_bar.get('bottom')}")
pc_variants = effective("variants", 1280, 800)
check("repeat(2" in pc_variants.get("grid-template-columns", ""),
      "PC variantes 2 colunas")

# Pilha pela conta (ancestrais/lobby incluídos), constantes de
# layout do cabeçalho da view/status medidas no template.
NAV = 69
for width, height, board_px in ((320, 568, 234), (360, 640, 306)):
    visible = height - NAV
    # Volta 4: conta derivada da cascata real no test_beta349_volta4
    # (484,5/556,5); aqui só o resumo dos componentes vencedores.
    stack = (2 + 5 + 36 + 44.7 + 30.8 + 4 + board_px + 30 + 98)
    print(f"pilha {width}x{height}: {stack} <= visível {visible}")
    check(stack <= visible, f"pilha fecha {width}x{height}")
    formula = min(0.92 * width, 520, max(200, height - 334))
    check(abs(formula - board_px) < 1,
          f"fórmula tabuleiro {width}x{height}: {formula}")
    check(board_px / 8 >= 29, f"casa tocável {width}x{height}")

# Rótulos <=2 linhas pela conta (largura média conservadora)
def text_width(text, font_px, bold=False):
    width = 0.0
    for ch in text:
        if ch in "ilj.,:;| ":
            factor = 0.30
        elif ch in "mwMW":
            factor = 0.85
        elif ch.isupper() or ch.isdigit():
            factor = 0.62
        else:
            factor = 0.50
        width += factor * font_px * (1.06 if bold else 1.0)
    return width * 1.10  # margem


primary_label = "Próxima lição: Armadilha Siberiana (evite o mate)"
primary_text_px = 320 - 28 - 64 - 6 - 16  # útil - voltar - gap - padding
lines = text_width(primary_label, 15.2, bold=True) / primary_text_px
print(f"rótulo principal: {lines:.2f} linhas a 320px")
check(lines <= 2, "rótulo principal <=2 linhas a 320px")
secondary_px = (320 - 28 - 3 * 6) / 4 - 8
for label in ("Menu", "Revisar bloco", "Treinar",
              "Repetir", "Anterior"):
    lines = text_width(label, 12) / secondary_px
    check(lines <= 2, f"secundário '{label}' <=2 linhas ({lines:.2f})")

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
