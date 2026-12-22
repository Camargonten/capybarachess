# Beta 223 (500#93 fechado): imagem base pinada pelo digest do
# manifest list (conferido no Docker Hub em 2026-12-12; a tag
# 3.14-slim-bookworm e movel e sozinha nao garante o mesmo
# sistema a cada build). O Dependabot (ecossistema docker,
# semanal) propoe o digest novo; o apt do stockfish segue sem
# versao pinada de proposito (500#94/#413): versao de apt some
# do repositorio quando o Debian atualiza e travaria o build —
# a garantia e o test -x + uciok logo abaixo.
# Conformidade 354/355: Stockfish pinado na versao exata do bookworm
# (15.1-4, conferida em packages.debian.org). Nao e snapshot.debian.org:
# se o bookworm remover essa versao, o build FALHA ALTO de proposito e
# o pin e atualizado conscientemente (nunca troca silenciosa de motor).
# Copyright do pacote e versao instalada sao gravados na imagem abaixo.
FROM python:3.14-slim-bookworm@sha256:b295aff0442bf828c71e01c8e6f4eab2076635fd84acc31099132efda6baffb7

ENV PATH="/usr/games:${PATH}"

# MALLOC_ARENA_MAX=2 evita que a memória das threads do gunicorn fique inchando com o tempo.
ENV PYTHONDONTWRITEBYTECODE=1 \
    MALLOC_ARENA_MAX=2 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    DATABASE_PATH=/tmp/capybara.db \
    STOCKFISH_PATH=/usr/local/bin/stockfish

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends stockfish=15.1-4 \
    && ln -sf /usr/games/stockfish /usr/bin/stockfish \
    && ln -sf /usr/games/stockfish /usr/local/bin/stockfish \
    && mkdir -p /app/licenses \
    && cp /usr/share/doc/stockfish/copyright /app/licenses/stockfish-copyright.txt \
    && dpkg-query -W -f='stockfish ${Version}\n' stockfish > /app/STOCKFISH_VERSION.txt \
    && rm -rf /var/lib/apt/lists/*

# Beta 135 (500#97): sem ajuste de permissao tolerante a erro — o test -x abaixo
# ja falha o build se o stockfish nao for executavel; tolerar o
# erro so escondia o problema.
RUN test -x /usr/games/stockfish \
    && test -x /usr/local/bin/stockfish \
    && test -x /usr/bin/stockfish \
    && printf 'uci\nquit\n' | /usr/local/bin/stockfish | grep -q '^uciok$'

# Beta 289 final (500#91/#411): lock com hashes (sha256 de todos os
# arquivos de cada versao no PyPI), instalacao verificada.
COPY requirements.lock.txt ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock.txt

COPY app.py xadrez.py ./
# Licencas/creditos entram na imagem (GPL: LICENSE+NOTICE+licenses/).
COPY LICENSE NOTICE.md ASSETS.md ./
COPY licenses ./licenses
COPY docs ./docs
COPY playstore ./playstore
COPY core ./core
COPY blueprints ./blueprints
COPY templates ./templates
COPY static ./static

USER nobody
EXPOSE 10000

# Beta 139: saude do container fora do Render tambem (docker inspect)
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request; p=os.environ.get('PORT','10000'); p=p if p.isdigit() and 1<=int(p)<=65535 else '10000'; urllib.request.urlopen('http://127.0.0.1:'+p+'/health', timeout=4)"

# Beta 135 (500#13/#14/#96): --max-requests alto (10000) — reciclar
# o worker a cada 1500 requisicoes zerava rate-limit, throttle de
# login e semaforo de hash (tudo em memoria do processo) e abria
# janela p/ martelada; o teto alto so protege contra vazamento
# lento de memoria. ATENCAO: --workers 1 de proposito — escalar
# workers MULTIPLICA todos os limites em memoria (rate-limit,
# throttle, semaforo scrypt) pelo numero de processos; p/ escalar
# de verdade, mover esses limites p/ Redis antes. Limites de linha
# e campos do request cortam header gigante/DoS de parsing.
# PORT conferida antes de montar o comando (igual ao painel): valor
# com espaco/opcao nao vira argumento extra do gunicorn.
CMD ["sh", "-c", "case \"${PORT:-10000}\" in ''|*[!0-9]*|??????*) PORT=10000;; *) PORT=${PORT:-10000};; esac; if [ \"$PORT\" -lt 1 ] || [ \"$PORT\" -gt 65535 ]; then PORT=10000; fi; exec gunicorn --workers 1 --threads 32 --keep-alive 5 --timeout 60 --max-requests 10000 --max-requests-jitter 500 --limit-request-line 4094 --limit-request-fields 100 --worker-tmp-dir /dev/shm --bind \"0.0.0.0:$PORT\" app:app"]