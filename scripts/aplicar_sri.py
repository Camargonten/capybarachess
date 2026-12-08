#!/usr/bin/env python3
"""Adiciona integridade (SRI, sha384) às bibliotecas carregadas de CDN em templates/index.html/index.html.

Rode UMA VEZ na pasta do projeto, com internet:
    python3 scripts/aplicar_sri.py

Para cada arquivo, baixa o conteúdo exato do CDN, calcula o hash e grava os atributos
integrity="sha384-..." e crossorigin="anonymous". Se o CDN um dia trocar o arquivo
(ou alguém invadir o CDN), o navegador passa a bloquear o arquivo alterado.
Depois de rodar, faça o deploy normalmente.
"""
import base64
import hashlib
import pathlib
import sys
import urllib.request

HTML = pathlib.Path(__file__).resolve().parent.parent / "templates" / "index.html" / "index.html"

RECURSOS = [
    "https://code.jquery.com/jquery-3.5.1.min.js",
    "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.css",
    "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.js",
    "https://cdnjs.cloudflare.com/ajax/libs/chess.js/0.10.2/chess.js",
    "https://cdn.jsdelivr.net/npm/canvas-confetti@1.5.1/dist/confetti.browser.min.js",
]


def main():
    html = HTML.read_text(encoding="utf-8")
    for url in RECURSOS:
        data = urllib.request.urlopen(url, timeout=30).read()
        digest = base64.b64encode(hashlib.sha384(data).digest()).decode("ascii")
        atributo = f'"{url}"'
        if html.count(atributo) != 1:
            sys.exit(f"Não achei {url} exatamente uma vez no HTML (já aplicado? conferir antes).")
        html = html.replace(atributo, f'"{url}" integrity="sha384-{digest}" crossorigin="anonymous"')
        print("ok:", url)
    HTML.write_text(html, encoding="utf-8")
    print("\nPronto. Tailwind (cdn.tailwindcss.com) não recebe SRI porque o script muda a cada acesso.")


if __name__ == "__main__":
    main()
