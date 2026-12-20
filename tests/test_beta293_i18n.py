"""Beta 293 item 6: traducoes fora do HTML + gzip.

Antes: pagePhrases/additionalPagePhrases/featurePhrases inline
(~995 KB de um HTML de 2,2 MB, no-store, sem compressao no app).
Depois: static/i18n/<idioma>.js, boot carrega en + ativo, troca
baixa sob demanda. Contagens abaixo sao as extraidas dos
dicionarios mesclados da Beta 292 (prova de completude).
"""
import gzip as gzip_mod
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


html = read('templates', 'index.html', 'index.html')
check('const pagePhrases = Object.create(null);' in html
      and 'const featurePhrases = Object.create(null);' in html
      and 'const additionalPagePhrases = Object.create(null);' in html,
      'dicionarios fora do HTML')
check('/static/i18n/en.js?v=' in html and 'loadI18nLanguage' in html
      and 'applyI18nData' in html,
      'loader en + ativo no boot, troca sob demanda')
check(len(html.encode('utf-8')) < 1400000,
      'HTML abaixo de 1,4 MB (era 2,21 MB): %d bytes' % len(html.encode('utf-8')))

# contagens extraidas da 292: (page, additional, feature)
ESPERADO = {  # re-travado ciclo 6: +4 additional; ciclo 5: +8 na additional (ciclo 4: 122+8+12+2 etc.)
    'pt': (0, 0, 0), 'en': (317, 188, 1142), 'es': (317, 188, 1142),  # Beta 345: +6 redesign; Ciclo 9: +3 additional Sakura; Ciclo 8: +3 page avisos Estudos, +3 additional Junina
    'fr': (317, 188, 1142), 'ru': (20, 497, 1142), 'de': (20, 497, 1142),
    'hi': (20, 497, 1142), 'zh': (22, 1604, 22), 'uk': (22, 1604, 22),
    'tr': (22, 1604, 22), 'ar': (22, 1604, 22),
}
for lang, esperado in ESPERADO.items():
    texto = read('static', 'i18n', lang + '.js')
    dados = json.loads(
        texto.split('window.__capybaraI18n.' + lang + '=', 1)[1]
        .rstrip().rstrip(';'))
    contagens = (len(dados['page']), len(dados['additional']),
                 len(dados['feature']))
    check(contagens == esperado,
          '%s completo %s (esperado %s)' % (lang, contagens, esperado))
    vazias = [k for bucket in dados.values() for k, v in bucket.items()
              if not str(v).strip()]
    check(not vazias, '%s sem traducao vazia' % lang)

sw = read('static', 'sw.js')
check('/static/i18n/en.js' in sw and 'cache-i18n' in sw,  # Beta 295: precache so en, ativo via mensagem
      'i18n en no precache + ativo via cache-i18n (offline)')

# gzip: resposta de texto grande com Accept-Encoding sai comprimida
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')
from xadrez import create_app  # noqa: E402

app = create_app()
client = app.test_client()
resp = client.get('/', headers={'Accept-Encoding': 'gzip'})
check(resp.headers.get('Content-Encoding') == 'gzip',
      'HTML com gzip quando o cliente aceita')
if resp.headers.get('Content-Encoding') == 'gzip':
    cru = gzip_mod.decompress(resp.get_data())
    check(b'Capybara' in cru and len(cru) > len(resp.get_data()),
          'gzip descomprime para o HTML (%d -> %d bytes)'
          % (len(resp.get_data()), len(cru)))
resp2 = client.get('/')
check(resp2.headers.get('Content-Encoding') is None,
      'sem Accept-Encoding, sem gzip')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
