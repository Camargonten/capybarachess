"""Pacote core do Capybara Chess.

Beta 138 (300#173): importar `core` nao executa config nem importa
db (antes qualquer `from core import analysis` pagava config+banco
e podia falhar por ambiente). Os re-exports antigos seguem
disponiveis sob demanda via __getattr__ (PEP 562).
"""
import importlib as _importlib

_LAZY = {
    'BASE_DIR': 'core.config', 'APP_ENV': 'core.config',
    'APP_DEBUG': 'core.config', 'PORT': 'core.config',
    'DATABASE_PATH': 'core.config', 'SECRET_KEY': 'core.config',
    'COOKIE_SECURE': 'core.config',
    'get_db': 'core.db', 'init_db': 'core.db',
}
__all__ = sorted(_LAZY)


def __getattr__(name):
    module_name = _LAZY.get(name)
    if module_name is None:
        raise AttributeError(f"module 'core' has no attribute {name!r}")
    return getattr(_importlib.import_module(module_name), name)


def __dir__():
    return sorted(set(globals()) | set(_LAZY))
