web: gunicorn --workers 1 --threads 64 --keep-alive 5 --timeout 60 --max-requests 1500 --max-requests-jitter 150 --worker-tmp-dir /dev/shm --bind 0.0.0.0:${PORT:-5000} app:app
