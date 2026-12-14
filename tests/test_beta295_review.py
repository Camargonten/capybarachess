"""Beta 295: revisao da 294 (4 itens do Gabriel).

1) Banco dentro do pacote: empacotamento exclui *.db/*.db-wal/
   *.db-shm/.env e falha se algo proibido entrar no ZIP.
2) Tailwind desatualizado: classe usada no template ou em
   static/*.js tem que existir no CSS gerado (ou no CSS proprio).
3) Gzip nao atingia /static/: .js/.css/.svg com Accept-Encoding
   gzip sai comprimido; Range/206 e sem Accept-Encoding, nao.
4) SW baixava os 11 idiomas: precache so en; ativo via mensagem.

Rodar: python tests/test_beta296_review.py
"""
import glob
import os
import re
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')
os.environ.setdefault('DATABASE_PATH', '/tmp/beta296_review.db')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8',
              errors='ignore') as fh:
        return fh.read()


# --- Item 1: pacote sem banco nem segredo ---------------------------
import package_beta  # noqa: E402

for rel in ('capybara.db', 'capybara.db-wal', 'capybara.db-shm',
            '.env', '.env.local', 'sub/x.db', '__pycache__/a.pyc'):
    check(package_beta.is_forbidden(rel), f'proibido no pacote: {rel}')
check(not package_beta.is_forbidden('.env.example'),
      '.env.example pode ir no pacote')
check(not package_beta.is_forbidden('static/capybara-beta.js'),
      'asset normal pode ir no pacote')

with tempfile.TemporaryDirectory() as tmp:
    fake = os.path.join(tmp, 'capybara-chess-beta')
    os.makedirs(os.path.join(fake, 'static'))
    for name in ('capybara.db', 'capybara.db-wal', 'capybara.db-shm',
                 '.env', '.env.example', 'app.py'):
        with open(os.path.join(fake, name), 'w') as fh:
            fh.write('x')
    with open(os.path.join(fake, 'static', 'a.js'), 'w') as fh:
        fh.write('x')
    out = os.path.join(tmp, 'pacote.zip')
    entries = package_beta.build_package(fake, out)
    check(entries == ['capybara-chess-beta/.env.example',
                      'capybara-chess-beta/app.py',
                      'capybara-chess-beta/static/a.js'],
          f'ZIP so com o permitido (veio {entries})')
    with zipfile.ZipFile(out) as zf:
        check(not any(n.endswith(('.db', '.db-wal', '.db-shm'))
                      or n.endswith('/.env') for n in zf.namelist()),
              'ZIP final sem .db/.env dentro')

# --- Item 2: classes usadas existem no CSS --------------------------
# Extrator propositalmente simples: class=/className= e classList.
# Fragmento dinamico (${...}, prefixo terminado em '-') nao da pra
# provar estaticamente e fica fora; a safelist do config entra no
# CSS gerado e e conferida como qualquer classe.
_TW_PREFIXES = (
    'bg-', 'text-', 'border', 'rounded', 'p-', 'px-', 'py-', 'pt-',
    'pb-', 'pl-', 'pr-', 'm-', 'mx-', 'my-', 'mt-', 'mb-', 'ml-',
    'mr-', 'w-', 'h-', 'min-', 'max-', 'flex', 'grid', 'block',
    'hidden', 'inline', 'items-', 'justify-', 'gap-', 'space-',
    'font-', 'leading-', 'tracking-', 'uppercase', 'lowercase',
    'capitalize', 'truncate', 'overflow-', 'absolute', 'relative',
    'fixed', 'sticky', 'inset-', 'top-', 'bottom-', 'left-',
    'right-', 'z-', 'opacity-', 'shadow', 'ring', 'outline',
    'cursor-', 'select-', 'pointer-events-', 'transition',
    'duration-', 'ease-', 'transform', 'scale-', 'rotate-',
    'translate-', 'animate-', 'hover:', 'focus:', 'active:',
    'disabled:', 'sm:', 'md:', 'lg:', 'xl:', 'dark:', 'col-',
    'row-', 'order-', 'shrink', 'grow', 'basis-', 'self-', 'place-',
    'content-', 'object-', 'aspect-', 'list-', 'align-',
    'whitespace-', 'break-', 'sr-only', 'fill-', 'stroke-', 'from-',
    'via-', 'to-', 'divide-', 'placeholder-', 'caret-', 'accent-',
    'backdrop-', 'blur', 'brightness-', 'contrast-', 'grayscale',
    'invert', 'sepia', 'saturate-', 'drop-shadow', 'resize',
    'scroll-', 'snap-', 'touch-', 'line-clamp-', 'float-', 'clear-',
    'box-', 'visible', 'invisible', 'static', 'table',
)
# Classe morta conhecida desde a era do CDN (Beta 293): usada no
# template, nunca existiu em CSS nenhum. Fica explicita aqui para
# qualquer classe nova ausente quebrar o teste.
_KNOWN_DEAD = {'animate-fade-in'}


def _used_class_tokens():
    tokens = set()
    files = [os.path.join(ROOT, 'templates', 'index.html', 'index.html')]
    files += sorted(glob.glob(os.path.join(ROOT, 'static', '*.js')))
    for path in files:
        src = open(path, encoding='utf-8', errors='ignore').read()
        for match in re.finditer(r'class(?:Name)?\s*=\s*(["\'])(.*?)\1',
                                 src, re.S):
            for tok in match.group(2).split():
                tokens.add(tok.strip('\'"'))
        for match in re.finditer(
                r'classList\.(?:add|toggle|remove|replace)\(([^)]*)\)', src):
            for quoted in re.finditer(r'(["\'])(.*?)\1', match.group(1)):
                for tok in quoted.group(2).split():
                    tokens.add(tok.strip('\'"'))
    return tokens


def _css_corpus():
    corpus = ''
    for path in sorted(glob.glob(os.path.join(ROOT, 'static', '*.css'))):
        corpus += open(path, encoding='utf-8', errors='ignore').read()
    # <style> inline do template tambem define classe (animate-sword-slash)
    corpus += read('templates', 'index.html', 'index.html')
    return corpus


def _class_in_css(cls, corpus):
    escaped = ''.join(
        '\\2c ' if ch == ',' else '\\' + ch if ch in ':/.[]()%#\''
        else ch for ch in cls)
    return ('.' + escaped) in corpus


_corpus = _css_corpus()
_missing = []
for _tok in sorted(_used_class_tokens()):
    if any(ch in _tok for ch in '${}`<>=+;'):
        continue
    if _tok.endswith(('-', ':')) or _tok in _KNOWN_DEAD:
        continue
    _base = _tok.split(':')[-1]
    if _tok.startswith(_TW_PREFIXES) or _base.startswith(_TW_PREFIXES):
        if not _class_in_css(_tok, _corpus):
            _missing.append(_tok)
check(not _missing,
      f'toda classe Tailwind usada existe no CSS (faltam: {_missing})')
# Beta 295: grid-cols-[1fr_auto_auto] saiu do template (tabela
# de minerais alinhada); a classe nova entra na lista citada.
for _cls in ('bg-violet-600', 'bg-violet-700', 'border-violet-700',
             'text-violet-300', 'lg:grid-cols-3',
             'grid-cols-[minmax(0,1fr)_3.5rem_3.5rem]', 'max-h-[92dvh]', 'rounded-md',
             'h-8', 'bg-sky-600', 'hover:bg-sky-500'):
    check(_class_in_css(_cls, read('static', 'capybara-tailwind.css')),
          f'classe citada pelo Gabriel no CSS: {_cls}')

# --- Item 3: gzip atinge estaticos ----------------------------------
import xadrez  # noqa: E402

_client = xadrez.app.test_client()
for _path in ('/static/capybara-puzzles.js', '/static/capybara-studies.js',
              '/static/capybara-tailwind.css', '/static/i18n/en.js',
              '/static/capybara-icon.svg'):
    _resp = _client.get(_path, headers={'Accept-Encoding': 'gzip'})
    check(_resp.status_code == 200
          and _resp.headers.get('Content-Encoding') == 'gzip'
          and 'accept-encoding' in _resp.headers.get('Vary', '').lower(),
          f'gzip em {_path} ({len(_resp.data)} bytes)')
    _plain = _client.get(_path)
    check(_plain.headers.get('Content-Encoding') is None
          and len(_plain.data) > len(_resp.data),
          f'sem Accept-Encoding nao comprime: {_path}')
_range = _client.get('/static/i18n/en.js',
                     headers={'Accept-Encoding': 'gzip',
                              'Range': 'bytes=0-99'})
check(_range.status_code == 206
      and _range.headers.get('Content-Encoding') is None,
      'Range/206 nunca comprimido')
_png = _client.get('/static/icons/icon-192.png',
                   headers={'Accept-Encoding': 'gzip'})
check(_png.headers.get('Content-Encoding') is None,
      'PNG (ja comprimido) nao passa pelo gzip')

# --- Item 4: SW precache so en --------------------------------------
_sw = read('static', 'sw.js')
check("'/static/i18n/en.js?v=beta330'" in _sw,
      'precache do SW tem i18n/en')
check("['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']\n    .map"
      not in _sw and '.map(lang =>' not in _sw,
      'precache do SW nao lista os 11 idiomas')
check("'cache-i18n'" in _sw and 'I18N_LANGS' in _sw,
      'SW guarda o idioma ativo via mensagem cache-i18n')
_tpl = read('templates', 'index.html', 'index.html')
check("postMessage({ type: 'cache-i18n', lang: currentLanguage })" in _tpl,
      'pagina avisa o idioma ativo ao SW')

print()
if errors:
    print(f'{len(errors)} FALHA(S): {errors}')
    sys.exit(1)
print('TODOS OK')
