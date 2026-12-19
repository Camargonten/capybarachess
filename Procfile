# Espelho do CMD do Dockerfile p/ host sem Docker, SEM a validacao
# de PORT de la: ao mudar o comando num, mudar no outro (E8).
web: gunicorn --workers 1 --threads 32 --keep-alive 5 --timeout 60 --max-requests 10000 --max-requests-jitter 500 --limit-request-line 4094 --limit-request-fields 100 --worker-tmp-dir /dev/shm --bind 0.0.0.0:${PORT:-10000} app:app
