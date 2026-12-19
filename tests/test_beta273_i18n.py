"""Beta 273 (i18n): fatia 34 dos +4 idiomas -- letras V/E/D
de clube (clubWdlLetters) traduzidas em zh/uk/tr/ar.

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
conquistas (271), 33 guardas do tutorial (272).
Nesta fatia: clubWdlLetters ganhou zh/uk/tr/ar de verdade
(zh 胜/和/负, uk В/Н/П, tr G/B/M, ar ف/ت/خ) — antes os 4
idiomas caiam no portugues V/E/D pelo fallback. As letras
sao usadas no resumo do membro do clube e no duelo de
clubes (head_to_head), sempre na ordem vitorias/empates/
derrotas. O fallback em portugues fica so para um idioma
futuro entrar sem letra. Fallback PT dos 7 idiomas e frases
dinamicas seguem no item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
"""


import os 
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
    # Fatia 34: letras V/E/D de clube nos +4.
    for frag ,label in (
    ("zh: ['胜','和','负']",'letras zh presentes'),
    ("uk: ['В','Н','П']",'letras uk presentes'),
    ("tr: ['G','B','M']",'letras tr presentes'),
    ("ar: ['ف','ت','خ']",'letras ar presentes')):
        check (frag in tpl ,label )
    check ("hi: ['जी','ड्रॉ','हार']"in tpl ,
    'letras hi preservadas')
    check ("[currentLanguage] || ['V','E','D']; }"in tpl ,
    'fallback PT mantido para idioma futuro sem letra')
    check (tpl .count ('clubWdlLetters()')>=3 ,
    'clubWdlLetters definida e usada (membro + duelo)')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 273 (i18n fatia 34): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 273 (i18n fatia 34): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
