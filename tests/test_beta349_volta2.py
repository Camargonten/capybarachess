"""Beta 349 volta 2: aceites dos juízes 1-3 sobre os dados.

Varreduras (python-chess) travando cada correção:
- J1-1/J3-1: dica camada 1 sem casa de destino nem SAN (localizado)
  da solução em 500/500 nos 7 idiomas; 5 dicas distintas por bloco.
- J3-2: englund:25 não perde a dama; swing material <= -3 só nos 5
  IDs do S15 (com dica autoral de compensação).
- J1-4: reconhecimento = lance do adversário dentro do trecho
  ensinado em 100/100 (ply/SAN estruturados conferem com a linha).
- J1-3: nota de resposta sem afirmação falsa (captura de peão
  oferecido = aceita o gambito; alvo peão nomeado peão; sem
  "recuperar material" genérico).
- J1-2: notas específicas (distintos reportados e travados),
  reply_notes também na lição principal.
- J1-6: Siberiana ensina ameaça/defesa (plano próprio, …Qc7, h3).
- J1-7: "tempo" com glossário nas ideias PT.
Rode com: python3 tests/test_beta349_volta2.py
"""
import json
import os
import re
import sys
from collections import Counter

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, "tools"))

import chess  # noqa: E402

LANGS = ("pt", "en", "es", "fr", "ru", "de", "hi")
errors = []


def check(condition, label):
    if not condition:
        errors.append(label)
        print("FALHA", label)
    return condition


raw = open(os.path.join(BASE_DIR, "static", "capybara-gambits.js"),
           encoding="utf-8").read().strip()
gambits = json.loads(
    raw.removeprefix("window.CAPYBARA_GAMBITS = ").removesuffix(";"))

VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
          chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
S15 = {"gambit:danish:14", "gambit:latvian:45", "gambit:kings:48",
       "gambit:evans:14", "gambit:latvian:19"}
LOCALIZED = ({"N": "C", "Q": "D", "K": "R"},
             {"N": "C", "Q": "D", "K": "R", "B": "A"},
             {"N": "C", "Q": "D", "K": "R", "B": "F"},
             {"N": "S", "Q": "D", "B": "L", "R": "T"})


def material(board, color):
    return sum(VALUES[p.piece_type] * (1 if p.color == color else -1)
               for p in board.piece_map().values())


def san_variants(san):
    out = {san, san.rstrip("+#")}
    for mapping in LOCALIZED:
        local = mapping.get(san[:1], san[:1]) + san[1:] if san else san
        out.add(local)
        out.add(local.rstrip("+#"))
    return {s for s in out if s}


hint_leaks = 0
swings = []
for gambit in gambits:
    color = chess.WHITE if gambit["side"] == "white" else chess.BLACK
    # Lição principal: reply_notes nos 7 idiomas (J1-2).
    player_moves = [i for i in range(len(gambit["lesson"]))
                    if (i % 2 == 0) == (gambit["side"] == "white")]
    for lang in LANGS:
        check(len(gambit["reply_notes"].get(lang) or []) ==
              len(player_moves),
              f"{gambit['id']}: reply_notes principal {lang}")
        check(all(gambit["reply_notes"][lang][i]
                  for i, ply in enumerate(player_moves)
                  if ply + 1 < len(gambit["lesson"])),
              f"{gambit['id']}: resposta principal sem nota {lang}")
    for exercise in gambit["exercises"]:
        board = chess.Board(exercise["fen"])
        move = chess.Move.from_uci(exercise["moves"][0])
        san = board.san(move)
        dest = exercise["moves"][0][2:4]
        for lang in LANGS:
            hint = exercise["hint"][lang]
            if re.search(r"\b" + dest + r"\b", hint):
                hint_leaks += 1
                check(False, f"{exercise['id']}: dica entrega {dest} {lang}")
            for variant_san in san_variants(san):
                if re.search(r"(?<![A-Za-zÀ-ÿ])" + re.escape(variant_san) +
                             r"(?![A-Za-zÀ-ÿ0-9])", hint):
                    hint_leaks += 1
                    check(False, f"{exercise['id']}: dica entrega SAN "
                                 f"{variant_san} {lang}")
        before = material(board, color)
        probe = board.copy()
        for uci in exercise["moves"][:3]:
            probe.push_uci(uci)
        swings.append((material(probe, color) - before, exercise["id"]))
check(hint_leaks == 0, f"dica camada 1 sem casa/SAN (vazamentos {hint_leaks})")

bad_swing = sorted((s, i) for s, i in swings if s <= -3 and i not in S15)
check(not bad_swing, f"swing <= -3 fora do S15: {bad_swing}")
check(sorted(i for s, i in swings if s <= -3) == sorted(S15),
      "swing <= -3 só nos 5 do S15")
englund25 = next(e for g in gambits for e in g["exercises"]
                 if e["id"] == "gambit:englund:25")
check(englund25["moves"][0] == "a4a5",
      f"englund:25 salva a dama (Qa5): {englund25['moves']}")
# Volta 3 (J1-1): dica camada 1 não nomeia a peça; englund:25
# ensina a prioridade (material valioso sob ataque, sair da mira).
check("dama" not in englund25["hint"]["pt"].lower()
      and "ataque" in englund25["hint"]["pt"]
      and "sair da mira" in englund25["hint"]["pt"],
      "englund:25 dica de prioridade sem nomear a peça")

# Reconhecimento + dicas distintas + notas/respostas verdadeiras.
notes_pt, replies_pt = [], []
false_claims = []
for gambit in gambits:
    for variant in gambit["variants"]:
        label = f"{gambit['id']}/{variant['name']}"
        ply = variant["recognition_ply"]
        check((ply % 2 == 0) != (gambit["side"] == "white"),
              f"{label}: sinal é lance do adversário")
        check(ply < variant["teach_until"],
              f"{label}: sinal dentro do trecho ensinado")
        board = chess.Board()
        for uci in variant["lesson"][:ply]:
            board.push_uci(uci)
        check(board.san(chess.Move.from_uci(variant["lesson"][ply])) ==
              variant["recognition_san"],
              f"{label}: SAN do sinal confere com a linha")
        for lang in LANGS:
            hints = [gambit["exercises"][variant["first_exercise"] + i]
                     ["hint"][lang] for i in range(5)]
            check(len(set(hints)) == 5,
                  f"{label}: 5 dicas distintas ({lang})")
        notes_pt.extend(variant["notes"]["pt"])
        taught = [i for i in range(variant["teach_until"])
                  if (i % 2 == 0) == (gambit["side"] == "white")]
        for index, taught_ply in enumerate(taught):
            if taught_ply + 1 >= variant["teach_until"]:
                continue
            note = variant["reply_notes"]["pt"][index]
            replies_pt.append(note)
            board = chess.Board()
            for uci in variant["lesson"][:taught_ply + 1]:
                board.push_uci(uci)
            reply = chess.Move.from_uci(variant["lesson"][taught_ply + 1])
            captured = board.piece_at(reply.to_square)
            if "recuperar material e tirar" in note:
                false_claims.append((label, index, note))
            if captured and captured.piece_type == chess.PAWN and \
                    ("sua peça" in note.split(";")[0]):
                false_claims.append((label, index, note))
            match = re.search(r"ataca seu peão em ([a-h][1-8])", note)
            if match:
                after = board.copy()
                after.push(reply)
                piece = after.piece_at(chess.parse_square(match.group(1)))
                if not piece or piece.piece_type != chess.PAWN:
                    false_claims.append((label, index, note))
            # Aceitar o gambito descrito como aceitar o gambito.
            prev = chess.Move.from_uci(variant["lesson"][taught_ply])
            prev_board = chess.Board()
            for uci in variant["lesson"][:taught_ply]:
                prev_board.push_uci(uci)
            prev_piece = prev_board.piece_at(prev.from_square)
            prev_capture = bool(prev_board.piece_at(prev.to_square))
            if captured and captured.piece_type == chess.PAWN and \
                    prev.to_square == reply.to_square and \
                    prev_piece and prev_piece.piece_type == chess.PAWN and \
                    not prev_capture:
                check("aceita o gambito" in note,
                      f"{label} passo {index}: aceitar o gambito nomeado")
check(not false_claims, f"afirmações falsas nas respostas: {false_claims[:5]}")
print(f"notas PT: {len(notes_pt)} ({len(set(notes_pt))} distintas, "
      f"molde mais repetido x{Counter(notes_pt).most_common(1)[0][1]})")
print(f"respostas PT: {len(replies_pt)} ({len(set(replies_pt))} distintas)")
check(len(set(notes_pt)) >= 250, "notas específicas (distintos PT >= 250)")
check(len(set(replies_pt)) >= 130, "respostas específicas (distintos >= 130)")

# Siberiana (J1-6).
siberian = next(v for g in gambits if g["id"] == "smith-morra"
                for v in g["variants"] if v.get("trap_avoid"))
check(siberian["recognition_san"] == "Qc7", "Siberiana sinal …Qc7")
check(siberian["recognition_choice_san"] == "h3", "Siberiana escolha h3")
check("defende" in siberian["plan"]["pt"] and "mate" in siberian["plan"]["pt"],
      "Siberiana plano próprio de defesa")
check("impede" in siberian["notes"]["pt"][-1] and
      "Ng4" in siberian["notes"]["pt"][-1] and
      "h2" in siberian["notes"]["pt"][-1],
      "Siberiana nota do h3 ensina impedir …Ng4/mate em h2")
check(any("Qc7" in n and "mate" in n for n in siberian["reply_notes"]["pt"]),
      "Siberiana resposta …Qc7 nomeia ameaça de mate")
check("nunca capture em d4" in siberian["recognition"]["pt"],
      "Siberiana recap/reconhecimento: nunca Cxd4")
check(all(v["lesson"][v["first_exercise"] if False else 12] != "f3d4"
          for v in [siberian]), "Siberiana não cobra Cxd4")

# "tempo" com glossário nas ideias PT (J1-7).
for gambit in gambits:
    for variant in gambit["variants"]:
        idea = variant["idea"]["pt"]
        if re.search(r"(ganham|ganha|ganhar|com) tempo\b", idea):
            check("gasta um lance" in idea or "gastar um lance" in idea,
                  f"{gambit['id']}/{variant['name']}: tempo com glossário")
        if "sem perder tempo" in idea:
            check("à toa" in idea,
                  f"{gambit['id']}/{variant['name']}: tempo com glossário")

if errors:
    raise SystemExit(f"{len(errors)} falha(s): {errors[:10]}")
print("test_beta349_volta2 (py) ok")
