"""Beta 272 (i18n): fatia 33 dos +4 idiomas -- guardas de
fallback nos acessos do tutorial guiado (languageText e
tutorialLabels).

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube (246), 8 restante de
featurePhrases (247), 9 fila/ritmos/clube (248), 10
copiar/PGN/conta/perfil (249), 11 restante de
additionalPagePhrases (250), 12-13 pagePhrases (251-252),
14-18 frases fora de dicionario (253-257), 19
featurePhrases.en (258), 20-26 chaves beta* (259-265),
27 nomes/falas (266), 28 clubTexts (267), 29 REVIEW_TEXTS
e _bootMsg (268), 30 selos e verbo de vitoria (269),
31 dicionarios inline restantes (270), 32 senha/missoes/
conquistas (271).
Nesta fatia: os acessos do tutorial guiado a
languageText[currentLanguage] e tutorialLabels[currentLanguage]
ganharam guarda `|| languageText.en` / `|| tutorialLabels.en`
(mesmo padrao defensivo das fatias 31-32). Hoje os 11 idiomas
tem os 19 passos traduzidos (fatia 6) e o boot/setLanguage
validam o idioma, entao nao e bug reproduzivel: e defesa para
um idioma futuro entrar no seletor sem texto do tutorial
nunca derrubar o guia com TypeError. Verbo de vitoria
(localizeSealDescription) confirmado nos +4.
Fallback PT dos 7 idiomas e frases dinamicas seguem no
item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
"""


import os 
import re 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def main ():
    tpl =read ('templates','index.html','index.html')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')
    # Fatia 33: guardas do tutorial guiado.
    check (tpl .count ('(languageText[currentLanguage] || '
    'languageText.en).tutorial.length - 1')==2 ,
    'guarda do tamanho do tutorial (2 acessos)')
    check ('(languageText[currentLanguage] || languageText.en)'
    '.tutorial;'in tpl ,
    'guarda dos passos do tutorial (renderTutorialStep)')
    check (tpl .count ('tutorialLabels[currentLanguage] || '
    'tutorialLabels.en')==2 ,
    'guarda dos rotulos do tutorial (2 acessos)')
    # Os 11 idiomas tem texto do tutorial hoje (fatia 6):
    # 7 no bloco inicial + 4 atribuicoes languageText.<lang>.
    for lang in ('pt','en','es','fr','ru','de','hi'):
        check (re .search (r'(?m)^ {12}%s: \{[^}]*tutorial:'%lang ,tpl )
        is not None ,'tutorial inicial presente: %s'%lang )
    for lang in ('zh','uk','tr','ar'):
        check ('languageText.%s = {'%lang in tpl ,
        'tutorial atribuido presente: %s'%lang )
        # tutorialLabels cobre os 11 idiomas.
    i =tpl .index ('const tutorialLabels = {')
    bloco =tpl [i :i +2000 ]
    for lang in ('pt','en','es','fr','ru','de','hi',
    'zh','uk','tr','ar'):
        check (re .search (r'(?m)^ {12}%s:'%lang ,bloco )is not None ,
        'tutorialLabels presente: %s'%lang )
        # Verbo de vitoria (fatia 30) segue nos +4.
    for frag in ("zh:'击败'","uk:'переміг'","tr:'yendi'",
    "ar:'هزم'"):
        check (frag in tpl ,'verbo de vitoria presente: %s'%frag [:14 ])
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 272 (i18n fatia 33): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 272 (i18n fatia 33): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
