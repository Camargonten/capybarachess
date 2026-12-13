"""Beta 72: auditoria completa do backend (game/social/user-auth-core).

Roda as três suítes da auditoria, cada uma com banco descartável próprio:
- test_beta72_game.py   (partidas, rating, análise, motor)
- test_beta72_social.py (clubes, guerras, amigos, presentes)
- test_beta72_user.py   (conta, loja, Estudos, boot, sessões, pool)

Uso:
    python3 tests/test_beta72_backend_audit.py
"""
import os
import subprocess
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = ('test_beta72_game.py', 'test_beta72_social.py', 'test_beta72_user.py')

errors = []
for part in PARTS:
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, DATABASE_PATH=os.path.join(tmp, 'beta72.db'))
        result = subprocess.run(
            [sys.executable, os.path.join(BASE_DIR, 'tests', part)],
            cwd=BASE_DIR, env=env, capture_output=True, text=True)
    print(result.stdout, end='')
    if result.returncode != 0:
        print(result.stderr, end='')
        errors.append(part)
    print(('ok   ' if result.returncode == 0 else 'FALHA'), part)

if errors:
    print('FALHOU:', ', '.join(errors))
    sys.exit(1)
print('Beta 72 backend audit: todas as partes passaram.')
