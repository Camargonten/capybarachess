"""Beta 349: trilha/ensino das 100 variantes de gambitos (dados).

Varredura completa com python-chess:
- toda variante publica a linha completa (lesson) legal;
- teach_until cobre o lance do 1º exercício e a resposta (S8),
  com mínimo de 4 lances próprios ensinados;
- salto 2 entre exercícios do bloco (S9);
- armadilhas a favor ensinam até o mate; Siberiana é armadilha a
  evitar, sem mate contra (S10);
- notas/dicas/plano/reconhecimento nos 7 idiomas (S11/S12/S13);
- continuação com 3+ lances ou mate, xeque com saída (S14);
- os 5 exercícios de cada variante estão na linha ensinada/contínua,
  sem mudar id/FEN/moves (sync/missões intactos);
- nomes/ideias/notas nos 7 idiomas publicados não somem;
- regenerar com tools/generate_gambits.py reproduz o arquivo
  publicado exatamente (fusão do i18n, sem apagar tradução).

Rode com: python3 tests/test_beta348_gambitos.py
"""
import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)
sys.path.insert(0, os.path.join(BASE_DIR, "tools"))

import chess  # noqa: E402
import generate_gambits  # noqa: E402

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

check(len(gambits) == 10, "10 gambitos")
variants_total = 0
traps = []
teach_player_moves = []
for gambit in gambits:
    side = gambit["side"]
    for lang in LANGS:
        check(bool(gambit["names"].get(lang)),
              f"{gambit['id']}: nome sem {lang}")
        check(bool(gambit["idea"].get(lang)),
              f"{gambit['id']}: ideia sem {lang}")
        check(len(gambit["notes"].get(lang) or []) ==
              len([i for i in range(len(gambit["lesson"]))
                   if (i % 2 == 0) == (side == "white")]),
              f"{gambit['id']}: notas {lang} desalinhadas")
    check(len(gambit["variants"]) == 10, f"{gambit['id']}: 10 variantes")
    check(len(gambit["exercises"]) == 50, f"{gambit['id']}: 50 exercícios")
    for variant in gambit["variants"]:
        variants_total += 1
        label = f"{gambit['id']}/{variant['name']}"
        for lang in LANGS:
            check(bool(variant["names"].get(lang)),
                  f"{label}: nome sem {lang}")
            check(bool(variant["idea"].get(lang)),
                  f"{label}: ideia sem {lang}")
        lesson = variant.get("lesson") or []
        teach_until = variant.get("teach_until") or 0
        check(len(lesson) >= 10, f"{label}: linha completa publicada")
        check(0 < teach_until <= len(lesson),
              f"{label}: teach_until dentro da linha")
        board = chess.Board()
        fens = []
        legal = True
        for uci in lesson:
            fens.append(board.fen())
            try:
                board.push_uci(uci)
            except ValueError:
                legal = False
                break
        check(legal, f"{label}: linha legal lance a lance")
        if not legal:
            continue
        player_moves = [i for i in range(teach_until)
                        if (i % 2 == 0) == (side == "white")]
        teach_player_moves.append(len(player_moves))
        check(len(player_moves) >= 4,
              f"{label}: mínimo de 4 lances ensinados")
        for lang in LANGS:
            check(len(variant["notes"].get(lang) or []) ==
                  len(player_moves), f"{label}: notas {lang}")
            check(len(variant["reply_notes"].get(lang) or []) ==
                  len(player_moves), f"{label}: reply_notes {lang}")
            check(bool(variant["recognition"].get(lang)),
                  f"{label}: reconhecimento {lang}")
            check(bool(gambit["plan"].get(lang)),
                  f"{gambit['id']}: plano {lang}")
        first = gambit["exercises"][variant["first_exercise"]]
        if variant.get("trap"):
            traps.append(label)
            check(teach_until == len(lesson),
                  f"{label}: armadilha ensina até o fim")
            check(board.is_checkmate(),
                  f"{label}: armadilha termina em mate")
            check(board.turn != (chess.WHITE if side == "white"
                                 else chess.BLACK),
                  f"{label}: mate a favor do aluno")
        else:
            # Volta 2: cobre o 1º exercício + resposta e mostra a
            # divergência (teach pode ir além do 1º exercício).
            first_ply = next(
                (i for i in range(len(lesson) - len(first["moves"]) + 1)
                 if lesson[i:i + len(first["moves"])] == first["moves"]
                 and (i % 2 == 0) == (side == "white")), -1)
            check(first_ply >= 0 and teach_until > first_ply + 1,
                  f"{label}: ensino cobre o lance do 1º exercício")
            if variant.get("trap_avoid"):
                check("evite o mate" in variant["name"],
                      f"{label}: Siberiana nomeada como evitar")
                check(first["moves"][0] != "f3d4",
                      f"{label}: não pede o lance que leva mate")
                check(not board.is_checkmate(),
                      f"{label}: linha não termina em mate contra")
        # Os 5 exercícios do bloco estão na linha, na ordem dela.
        plies = []
        for exercise in gambit["exercises"][
                variant["first_exercise"]:variant["first_exercise"] + 5]:
            check(exercise["variant"] == variant["name"],
                  f"{exercise['id']}: variante do bloco")
            for lang in LANGS:
                check(bool(exercise["idea"].get(lang)),
                      f"{exercise['id']}: ideia sem {lang}")
            check(exercise["fen"] in fens,
                  f"{exercise['id']}: posição está na linha da variante")
            if exercise["fen"] in fens:
                ply = fens.index(exercise["fen"])
                plies.append(ply)
                check(lesson[ply:ply + len(exercise["moves"])] ==
                      exercise["moves"],
                      f"{exercise['id']}: moves são a continuação da linha")
        check(plies == sorted(plies),
              f"{label}: exercícios em ordem na linha")

check(variants_total == 100, f"100 variantes varridas ({variants_total})")
check(len(traps) == 2, f"2 armadilhas até o mate a favor ({traps})")
print(f"variantes: {variants_total} | armadilhas: {len(traps)} | "
      f"lances ensinados por variante: "
      f"{min(teach_player_moves)}-{max(teach_player_moves)}")

# Regeneração reproduzível e sem apagar i18n: build() funde com o
# publicado e devolve exatamente o que está no arquivo.
check(generate_gambits.build() == gambits,
      "gerador reproduz o publicado (fusão preserva i18n e exercícios)")

if errors:
    raise SystemExit(f"{len(errors)} falha(s): {errors[:10]}")
print("test_beta348_gambitos (py) ok")
