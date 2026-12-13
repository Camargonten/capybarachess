"""Beta 293 (item 6): fonte dos dicionarios para os testes antigos.

As traducoes sairam do HTML para static/i18n/<idioma>.js. Os testes
de betas anteriores leem os dicionarios do texto do template
(bloco/pares, presenca de frase, contagem de blocos). Este helper
reconstroi o texto no formato antigo (pagePhrases com arrays
en/es/fr, additionalPagePhrases e featurePhrases por idioma) a
partir dos arquivos novos, para esses testes seguirem provando o
mesmo conteudo sem reescrever cada um.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ['pt', 'en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar']


def carregar():
    dados = {}
    for lang in LANGS:
        with open(os.path.join(ROOT, 'static', 'i18n', lang + '.js'),
                  encoding='utf-8') as fh:
            texto = fh.read()
        dados[lang] = json.loads(
            texto.split('window.__capybaraI18n.' + lang + '=', 1)[1]
            .rstrip().rstrip(';'))
    return dados


def _q(texto):
    return "'" + str(texto).replace('\\', '\\\\').replace("'", "\\'") \
        .replace('\n', '\\n') + "'"


def _bloco(nome, por_idioma):
    linhas = ['        const %s = {' % nome]
    for lang, frases in por_idioma.items():
        if not frases:
            continue
        linhas.append('            %s: {' % lang)
        for fonte, traduzida in frases.items():
            linhas.append('                %s: %s,' % (_q(fonte), _q(traduzida)))
        linhas.append('            },')
    linhas.append('        };')
    return '\n'.join(linhas)


def texto_dicionarios():
    dados = carregar()
    # pagePhrases antigo: fonte -> [en, es, fr]
    fontes = []
    for lang in ('en', 'es', 'fr'):
        for fonte in dados[lang]['page']:
            if fonte not in fontes:
                fontes.append(fonte)
    linhas = ['        const pagePhrases = {']
    for fonte in fontes:
        # formato antigo tinha 6 posicoes (en/es/fr/ru/de/hi);
        # ru/de/hi hoje vivem no additional do proprio idioma.
        arr = [dados[lang]['page'].get(fonte, '') for lang in ('en', 'es', 'fr')]
        arr += [dados[lang]['additional'].get(fonte, '')
                for lang in ('ru', 'de', 'hi')]
        linhas.append('            %s: [%s],' % (
            _q(fonte), ', '.join(_q(v) for v in arr)))
    linhas.append('        };')
    # bloco proprio: nao duplica const no script inline (node --check)
    return ('\n{\n' + '\n'.join(linhas) + '\n'
            + _bloco('additionalPagePhrases',
                     {lang: dados[lang]['additional'] for lang in LANGS})
            + '\n'
            + _bloco('featurePhrases',
                     {lang: dados[lang]['feature'] for lang in LANGS})
            + '\n}\n')


def com_dicionarios(tpl):
    """Insere o texto reconstruido onde os dicionarios ficavam."""
    marcador = 'function localizeMissionTitle'
    if marcador in tpl:
        return tpl.replace(marcador, texto_dicionarios() + marcador, 1)
    return tpl + texto_dicionarios()
