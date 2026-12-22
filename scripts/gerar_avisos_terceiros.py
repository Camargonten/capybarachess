#!/usr/bin/env python3
"""Gera licenses/THIRD_PARTY.md e .json dos metadados instalados.

Fonte da verdade das versoes: requirements.lock.txt (pins). A licenca
vem dos metadados (License-Expression/License/classifiers) do pacote
instalado no ambiente que roda este script; divergencia de versao
entre lock e instalado e registrada, nunca escondida. Pacote ausente
ou sem licenca nos metadados entra como INCERTO (nao inventar SPDX).

Uso: python scripts/gerar_avisos_terceiros.py [--check]
--check nao escreve; sai 1 se o manifesto gravado difere do gerado.
"""
import importlib.metadata as md
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# JS/CDN e CSS de terceiros: conferidos em 2026-12-22 nas paginas de
# licenca dos projetos (ver NOTICE.md). "incerto" = nao confirmado na
# fonte primaria; nao tratar como SPDX garantido.
WEB = [
    {"nome": "jQuery", "versao": "3.7.1", "uso": "CDN code.jquery.com",
     "licenca": "MIT", "estado": "conferido"},
    {"nome": "chessboard.js (@chrisoakman/chessboardjs)", "versao": "1.0.0",
     "uso": "CDN unpkg (JS+CSS)", "licenca": "MIT", "estado": "conferido"},
    {"nome": "chess.js", "versao": "0.10.2",
     "uso": "CDN cdnjs + fallback jsdelivr", "licenca": "BSD-2-Clause",
     "estado": "conferido"},
    {"nome": "canvas-confetti", "versao": "1.9.4", "uso": "CDN jsdelivr",
     "licenca": "ISC", "estado": "conferido - pacote npm/GitHub do projeto (ISC)"},
    {"nome": "Tailwind CSS", "versao": "3.4.19",
     "uso": "static/capybara-tailwind.css (CSS gerado do Tailwind v3.4.19)",
     "licenca": "MIT", "estado": "conferido"},
    {"nome": "Pecas cburnett (Colin M.L. Burnett)", "versao": "-",
     "uso": "static/pieces/ e base das skins", "licenca": "BSD-3-Clause (eleita)",
     "estado": "conferido - tambem oferecidas sob GFDL/GPL/CC BY-SA; eleita BSD-3"},
    {"nome": "lichess-org/chess-openings (TSVs)", "versao": "commit no cabecalho do livro",
     "uso": "core/data/opening_book.tsv.gz", "licenca": "CC0-1.0",
     "estado": "conferido"},
    {"nome": "Stockfish (binario do Debian bookworm)", "versao": "15.1-4 (pin no Dockerfile)",
     "uso": "processo externo /usr/games/stockfish", "licenca": "GPL-3.0-or-later",
     "estado": "conferido - copyright do pacote preservado na imagem"},
    {"nome": "Fontes", "versao": "-",
     "uso": "nenhuma fonte embutida; pilha do sistema (Inter citada, nao servida)",
     "licenca": "-", "estado": "conferido - sem arquivo de fonte no repo"},
    {"nome": "Icones da interface", "versao": "-",
     "uso": "SVG desenhados no projeto (sem biblioteca de icones identificada)",
     "licenca": "proprietaria (arte original)", "estado": "incerto - auditar origem se algum veio de fora"},
]


def lock_pins():
    pins = {}
    for line in (ROOT / "requirements.lock.txt").read_text().splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+)==([^\s\\]+)", line)
        if m:
            pins[m.group(1).lower()] = (m.group(1), m.group(2))
    return pins


def python_deps():
    out = []
    for key, (name, version) in sorted(lock_pins().items()):
        entry = {"nome": name, "versao_lock": version}
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            entry.update(versao_instalada=None, licenca="INCERTO",
                         estado="nao instalado no ambiente gerador")
            out.append(entry)
            continue
        meta = dist.metadata
        lic = meta.get("License-Expression") or meta.get("License") or ""
        if not lic or lic.upper() == "UNKNOWN":
            cls = [c.split("::")[-1].strip() for c in (meta.get_all("Classifier") or [])
                   if "License" in c]
            lic = "; ".join(cls) or "INCERTO"
        entry["versao_instalada"] = dist.version
        entry["licenca"] = lic.strip()
        entry["estado"] = ("ok" if dist.version == version else
                           "DIVERGE do lock - conferir antes de publicar")
        if entry["licenca"] == "INCERTO":
            entry["estado"] = "sem licenca nos metadados - INCERTO"
        out.append(entry)
    return out


def render(deps):
    lines = [
        "# Componentes de terceiros",
        "",
        "Gerado por `scripts/gerar_avisos_terceiros.py` dos metadados dos",
        "pacotes instalados + `requirements.lock.txt`. Nao editar a mao;",
        "rodar o script apos mudar qualquer pin. Licencas integrais dos",
        "pacotes Python acompanham cada wheel (dist-info) na imagem; os",
        "textos GPL-3.0/CC0-1.0/BSD-3 estao nesta pasta `licenses/`.",
        "",
        "## Python (lock de producao)",
        "",
        "| Pacote | Versao (lock) | Instalada no gerador | Licenca (metadados) | Estado |",
        "|---|---|---|---|---|",
    ]
    for d in deps:
        lines.append(f"| {d['nome']} | {d['versao_lock']} | "
                     f"{d['versao_instalada'] or '-'} | {d['licenca']} | {d['estado']} |")
    lines += ["", "## Web, motor e dados", "",
              "| Componente | Versao | Uso | Licenca | Estado |",
              "|---|---|---|---|---|"]
    for w in WEB:
        lines.append(f"| {w['nome']} | {w['versao']} | {w['uso']} | "
                     f"{w['licenca']} | {w['estado']} |")
    lines += ["",
              "Notas: `chess` (python-chess) e GPL-3.0-or-later e e a razao",
              "central do codigo do jogo ser GPL-3.0-or-later. `psycopg2-binary`",
              "declara LGPL com excecoes nos metadados. Divergencia lock x",
              "instalado indica ambiente gerador desatualizado, nao licenca nova.",
              ""]
    return "\n".join(lines)


def main():
    deps = python_deps()
    md_text = render(deps)
    payload = {"python": deps, "web": WEB}
    json_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    targets = {ROOT / "licenses" / "THIRD_PARTY.md": md_text,
               ROOT / "licenses" / "third-party.json": json_text}
    if "--check" in sys.argv:
        bad = [str(p) for p, t in targets.items()
               if not p.exists() or p.read_text() != t]
        if bad:
            print("Manifesto desatualizado:", bad)
            return 1
        print("Manifesto de terceiros em dia.")
        return 0
    for path, text in targets.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    print(f"Gerados {len(deps)} pacotes Python + {len(WEB)} web/motor/dados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
