import os
import sys

project_root = os.environ.get('CAPYBARA_PROJECT_ROOT', '/home/yourusername/capybara-chess')
if project_root not in sys.path:
    sys.path.insert(0, project_root)

os.environ.setdefault('APP_ENV', 'production')
os.environ.setdefault('COOKIE_SECURE', 'true')
# Beta 135 (500#99): exige banco persistente (nome conferido em
# core/config.py: REQUIRE_PERSISTENT_DB). Sem isto, producao sem
# DATABASE_URL PostgreSQL subia com SQLite local so com aviso — e
# num disco que nao persiste, contas/partidas somem no reinicio sem
# ninguem perceber. Com a flag, o boot falha alto ate configurar.
# (setdefault: quem define a variavel no painel continua mandando —
# ex.: SQLite de proposito no disco persistente do PythonAnywhere
# define REQUIRE_PERSISTENT_DB=false + DATABASE_PATH absoluto.)
os.environ.setdefault('REQUIRE_PERSISTENT_DB', 'true')
from xadrez import app as application
