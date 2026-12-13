#!/usr/bin/env python3
"""Adiciona integridade (SRI, sha384) às bibliotecas carregadas de CDN em templates/index.html/index.html.

Rode UMA VEZ na pasta do projeto, com internet:
    python3 scripts/aplicar_sri.py

Para cada arquivo, baixa o conteúdo exato do CDN, calcula o hash e grava os atributos
integrity="sha384-..." e crossorigin="anonymous". Se o CDN um dia trocar o arquivo
(ou alguém invadir o CDN), o navegador passa a bloquear o arquivo alterado.
Depois de rodar, faça o deploy normalmente.

Beta 135 (500#54) — pin, content-type e escrita atômica:
- Pin: os hashes esperados são os que já estão no template. Rodar de
  novo confere o download contra o integrity gravado e FALHA sem
  escrever nada se divergir (CDN trocou o arquivo: conferir na mão
  antes de aceitar o hash novo, nunca atualizar no automático).
  Limite honesto: na PRIMEIRA rodada o template ainda não tem
  integrity nenhum, então não há pin prévio para conferir — os
  hashes gravados nessa rodada nascem do download daquele momento
  (TOFU) e viram o pin das rodadas seguintes. Não dá para pinar
  hashes conhecidos aqui sem baixar os arquivos uma vez e conferir
  a origem; quem rodar a primeira vez deve fazer isso numa rede
  confiável e revisar o diff antes do deploy.
- Content-Type: resposta que não é JavaScript/CSS (ex.: página HTML
  de erro do CDN com status 200) falha em vez de virar hash de lixo.
- Escrita atômica: grava em arquivo temporário na mesma pasta e
  troca com os.replace — queda no meio não deixa o template cortado.
"""
import base64
import hashlib
import os
import pathlib
import re
import sys
import tempfile
import urllib.request

HTML = pathlib.Path(__file__).resolve().parent.parent / "templates" / "index.html" / "index.html"

RECURSOS = [
    "https://code.jquery.com/jquery-3.7.1.min.js",
    "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.css",
    "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.js",
    "https://cdnjs.cloudflare.com/ajax/libs/chess.js/0.10.2/chess.js",
    "https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.4/dist/confetti.browser.min.js",
]

# Tipos aceitos por extensão: CDN devolvendo HTML/JSON no lugar do
# arquivo (erro disfarçado de 200) não pode virar integrity.
_TIPOS_ACEITOS = {
    ".js": {"application/javascript", "text/javascript",
            "application/ecmascript", "text/ecmascript"},
    ".css": {"text/css"},
}
_TAMANHO_MAXIMO = 5 * 1024 * 1024


def baixar(url):
    """Baixa e devolve os bytes, conferindo tipo e tamanho."""
    with urllib.request.urlopen(url, timeout=30) as resposta:
        tipo = resposta.headers.get_content_type()
        aceitos = _TIPOS_ACEITOS.get(pathlib.PurePosixPath(url).suffix, set())
        if tipo not in aceitos:
            sys.exit(f"Content-Type inesperado de {url}: {tipo!r} "
                     f"(esperado um de {sorted(aceitos)}). Nada foi gravado.")
        data = resposta.read(_TAMANHO_MAXIMO + 1)
    if not data or len(data) > _TAMANHO_MAXIMO:
        sys.exit(f"Conteúdo vazio ou grande demais de {url}. Nada foi gravado.")
    return data


def hash_sri(data, algoritmo="sha384"):
    # Beta 142: o jQuery ja vem com SRI sha256 oficial no template;
    # conferir o pin exige calcular no MESMO algoritmo, senao o
    # script duplicava o atributo integrity em vez de conferir.
    digest = getattr(hashlib, algoritmo)(data).digest()
    return algoritmo + "-" + base64.b64encode(digest).decode("ascii")


def processar(html, baixar_url=baixar):
    """Aplica/confere o SRI de cada recurso; devolve o HTML novo.

    Se o template já tem integrity para a URL (o pin), o download
    precisa bater com ele — divergência levanta SystemExit antes de
    qualquer escrita."""
    for url in RECURSOS:
        # URL citada uma vez, com integrity opcional logo depois.
        padrao = re.compile(
            re.escape(f'"{url}"')
            + r'(?:\s+integrity="(?P<integrity>(?:sha256|sha384|sha512)-[A-Za-z0-9+/=]+)")?'
            + r'(?:\s+crossorigin="anonymous")?')
        achados = list(padrao.finditer(html))
        if len(achados) != 1:
            sys.exit(f"Não achei {url} exatamente uma vez no HTML "
                     f"(achei {len(achados)}). Nada foi gravado.")
        achado = achados[0]
        pinado = achado.group("integrity")
        # Confere no algoritmo do pin existente (sha256 do jQuery);
        # sem pin, grava sha384 como antes.
        algoritmo = pinado.split("-", 1)[0] if pinado else "sha384"
        calculado = hash_sri(baixar_url(url), algoritmo)
        if pinado and pinado != calculado:
            sys.exit(f"Hash de {url} divergiu do pinado no template.\n"
                     f"  pinado:   {pinado}\n  baixado:  {calculado}\n"
                     "O CDN trocou o arquivo ou foi comprometido: "
                     "conferir na mão antes de aceitar. Nada foi gravado.")
        html = (html[:achado.start()]
                + f'"{url}" integrity="{calculado}" crossorigin="anonymous"'
                + html[achado.end():])
        print("ok:", url, "(pin conferido)" if pinado else "(hash novo)")
    return html


def escrever_atomico(caminho, texto):
    # Temporário na MESMA pasta (mesmo sistema de arquivos) +
    # os.replace: ou o template velho, ou o novo inteiro.
    fd, temporario = tempfile.mkstemp(
        dir=str(caminho.parent), prefix=caminho.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(temporario, caminho)
    except BaseException:
        try:
            os.unlink(temporario)
        except OSError:
            pass
        raise


def main():
    html = HTML.read_text(encoding="utf-8")
    novo = processar(html)
    if novo != html:
        escrever_atomico(HTML, novo)
    print("\nPronto. Tailwind (cdn.tailwindcss.com) não recebe SRI porque o script muda a cada acesso.")


if __name__ == "__main__":
    main()
