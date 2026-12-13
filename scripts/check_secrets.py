#!/usr/bin/env python3
"""Beta 140 (500#92, parcial): varredura de segredos no repositorio.

Somente biblioteca padrao, sem rede. Procura formatos conhecidos de
credencial (chave privada, tokens GitHub/Slack/Google/AWS) e
atribuicao longa de secret/password/token com literal entre aspas
(ou estilo .env/YAML sem aspas). Nao imprime o valor encontrado,
so arquivo:linha e o tipo. Sai 1 se achar algo, 0 se estiver limpo.

Allowlist: placeholders e valores de CI/teste (ci-only-secret,
example, placeholder, replace, troque, dummy, fake, hash de senha
pbkdf2/scrypt usado em teste) e nome de variavel de ambiente em
caixa alta (o valor real vem do ambiente, nao do codigo).

Uso: python3 scripts/check_secrets.py [caminhos...]
Sem caminho, varre a raiz do repositorio (pai de scripts/).
"""
import os
import re
import sys

# Padroes montados por concatenacao para o proprio scanner nao se
# acusar ao varrer a arvore.
PATTERNS = [
    ("chave-privada", re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE" + r" KEY-----")),
    ("github-token", re.compile(r"ghp" + r"_[A-Za-z0-9]{20,}")),
    ("github-token", re.compile(r"github" + r"_pat_[A-Za-z0-9_]{20,}")),
    ("aws-access-key", re.compile(r"AK" + r"IA[0-9A-Z]{16}")),
    ("slack-token", re.compile(r"xox" + r"[baprs]-[A-Za-z0-9-]{10,}")),
    ("google-api-key", re.compile(r"AI" + r"za[0-9A-Za-z_-]{20,}")),
]

# Atribuicao com literal longo: NOME = "..." / 'nome': "..."
ASSIGN_QUOTED = re.compile(
    r"(?i)\b[A-Za-z0-9_]*(?:secret|password|passwd|token|api[_-]?key)"
    r"[A-Za-z0-9_]*\b\s*[:=]\s*([\"'])([^\"']{20,})\1")
# Estilo .env/YAML sem aspas, no comeco da linha: NOME=valor / NOME: valor
ASSIGN_BARE = re.compile(
    r"(?im)^\s*[A-Za-z0-9_]*(?:secret|password|passwd|token|api[_-]?key)"
    # Sem parenteses/ponto de chamada: token = gerar_token() e codigo,
    # nao literal. Valor de .env/YAML e uma palavra so.
    r"[A-Za-z0-9_]*\s*[:=]\s*([A-Za-z0-9][A-Za-z0-9._\-+/=]{19,})\s*$")

PLACEHOLDER = re.compile(
    r"(?i)ci-only-secret|example|placeholder|replace|troque|changeme|"
    r"dummy|fake|sample|redacted|your[-_]|xxx|\.\.\.|<[^>]+>|\$\{[^}]+\}|"
    r"environ|getenv|pbkdf2:|scrypt\$")
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]{2,}$")

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".venv-local"}
SKIP_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".zip",
             ".gz", ".woff", ".woff2", ".ttf", ".mp3", ".mp4", ".pdf",
             ".pyc", ".db", ".sqlite", ".sqlite3"}


def valor_permitido(valor):
    """True para placeholder, valor de CI/teste ou nome de env."""
    return bool(PLACEHOLDER.search(valor) or ENV_NAME.match(valor))


def varrer_arquivo(caminho, achados):
    # Beta 141: extensao binaria pula mesmo se o arquivo for passado
    # direto na linha de comando (antes so a varredura de pasta pulava).
    if os.path.splitext(caminho)[1].lower() in SKIP_EXTS:
        return
    try:
        fh = open(caminho, "rb")
    except OSError:
        return  # ilegivel: fora do escopo da varredura
    # Beta 141: streaming binario linha a linha, errors="replace" —
    # arquivo grande (>2 MB) e byte invalido nao escondem segredo
    # mais adiante (antes o arquivo inteiro era pulado nos dois casos).
    with fh:
        linhas = (bruta.decode("utf-8", errors="replace") for bruta in fh)
        for numero, linha in enumerate(linhas, 1):
            for tipo, padrao in PATTERNS:
                if padrao.search(linha):
                    achados.append((caminho, numero, tipo))
            for padrao in (ASSIGN_QUOTED, ASSIGN_BARE):
                for match in padrao.finditer(linha):
                    valor = match.group(match.lastindex)
                    if not valor_permitido(valor):
                        achados.append((caminho, numero, "atribuicao-longa"))


def varrer(raizes):
    achados = []
    for raiz in raizes:
        if os.path.isfile(raiz):
            varrer_arquivo(raiz, achados)
            continue
        for pasta, dirs, arquivos in os.walk(raiz):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for nome in arquivos:
                if os.path.splitext(nome)[1].lower() in SKIP_EXTS:
                    continue
                varrer_arquivo(os.path.join(pasta, nome), achados)
    return achados


def main(argv):
    raizes = argv[1:] or [os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))]
    achados = varrer(raizes)
    for caminho, numero, tipo in achados:
        print(f"{caminho}:{numero}: possivel segredo ({tipo})")
    if achados:
        print(f"check_secrets: {len(achados)} achado(s); "
              "remova o segredo e rotacione a credencial.")
        return 1
    print("check_secrets: nenhum segredo encontrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
