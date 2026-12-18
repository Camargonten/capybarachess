"""Beta 243 (i18n): fatia 4 dos +4 idiomas — Estudos completo.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatia 1 (Beta 240): infraestrutura + fallback ingles.
Fatia 2 (Beta 241): Modo Kids completo nos +4.
Fatia 3 (Beta 242): ABC do Xadrez completo nos +4.
Nesta fatia os TEXT do Estudos (capybara-studies.js: TEXT,
GAMBIT_TEXT e PROMOTION_TEXT) ganham os quatro idiomas por
completo — chrome dos problemas, dos gambitos e do seletor
de promocao — e os tres acessores (text, gambitText,
promotionText) deixam de cair para o ingles nesses idiomas
(sem TEXT, volta ao portugues). Nomes/notas dos gambitos vem
dos dados do servidor (fallback en dos dados segue, nao e
texto da interface). As frases da pagina principal seguem
na fatia seguinte, ainda caindo para o ingles onde faltar
traducao — registrado como faltante, sem tela vazia.

DATABASE_PATH=<descartavel> python3 tests/test_beta253_i18n.py
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


def main():
    tpl = read('templates', 'index.html', 'index.html')
    kids = read('static', 'capybara-kids.js')
    abc = read('static', 'capybara-abc.js')
    studies = read('static', 'capybara-studies.js')

    check("'0.9.0-beta.335'" in read('core', 'config.py'),
          'APP_VERSION beta.296')
    # Estudos nos 11 idiomas: os tres blocos TEXT completos.
    for bloco, inicio in (('TEXT', "  var TEXT = {"),
                          ('GAMBIT_TEXT', "  var GAMBIT_TEXT = {"),
                          ('PROMOTION_TEXT', "  var PROMOTION_TEXT = {")):
        trecho = studies[studies.find(inicio):]
        trecho = trecho[:trecho.find('\n  };')]
        langs = set(re.findall(
            r"^    (pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{", trecho, re.M))
        check(langs == {'pt', 'en', 'es', 'fr', 'ru', 'de', 'hi',
                        'zh', 'uk', 'tr', 'ar'},
              'Estudos %s: textos nos 11 idiomas (%s)'
              % (bloco, sorted(langs)))
    for key in ('title', 'menu', 'next', 'solution', 'solved', 'wrong',
                'yourTurn', 'boardLabel', 'gambitBoardLabel', 'selected',
                'emptySquare'):
        check(studies.count("%s: '" % key) >= 11,
              'Estudos TEXT: chave %s nos 11 idiomas' % key)
    for key in ('daily', 'dailySub', 'reviewed', 'alternative',
                'checking', 'subtitle', 'back', 'exercises', 'lesson',
                'variants', 'findMove', 'repeatPrompt', 'watch',
                'lessonDone', 'exerciseDone', 'withWhite', 'withBlack',
                'move'):
        check(studies.count("%s: '" % key) >= 11,
              'Estudos GAMBIT_TEXT: chave %s nos 11 idiomas' % key)
    check(studies.count("choose: '") == 11,
          'Estudos PROMOTION_TEXT: chave choose nos 11 idiomas')
    # Frases novas reais em cada idioma (nao copia do ingles).
    for frag in ('下一题', '每日一题', '兵的升变',
                 'Наступна задача', 'Задача дня', 'Перетворення',
                 'Sonraki soru', 'Günün sorusu', 'Terfi',
                 'المشكلة التالية', 'مشكلة اليوم', 'الترقية'):
        check(frag in studies, 'Estudos: frase nova presente: %s' % frag)
    # Acessores sem ramo en para os +4 (Beta 243); Kids (Beta 241)
    # e ABC (Beta 242) ja nao tinham — regressao travada aqui.
    check("lg === 'zh' || lg === 'uk' || lg === 'tr' || lg === 'ar' ? 'en' : 'pt'"
          not in studies, 'Estudos: acessores sem fallback en nos +4')
    check("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
          not in abc, 'ABC: lang() segue sem fallback en (regressao)')
    check("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
          not in kids, 'Kids: lang() segue sem fallback en (regressao)')
    # Nada de caractere de substituicao nem regressao no CSS do toast.
    for nome, txt in [('template', tpl), ('kids', kids), ('abc', abc),
                      ('studies', studies)]:
        check('\ufffd' not in txt, 'sem U+FFFD no %s' % nome)
    regra_toast = ('body.beta-focus #connection-toast { bottom: '
                   'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check(tpl.count(regra_toast) == 1,
          'regra CSS do toast em modo foco preservada (1x)')
    if errors:
        print('\nBeta 243 (i18n fatia 4): %d FALHA(s)' % len(errors))
        return 1
    print('\nBeta 243 (i18n fatia 4): tudo verde.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
