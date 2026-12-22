try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 276 (i18n): fatia 37 dos +4 idiomas -- verbo de
vitoria em pt/fr e fallback dos nomes de pecas do anuncio.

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
conquistas (271), 33 guardas do tutorial (272),
34 letras V/E/D de clube (273), 35 guardas do setLanguage
(274), 36 fallback do Sair da analise (275).
Nesta fatia: dois defeitos reais achados na auditoria dos
acessos [currentLanguage] restantes —
(1) o mapa do verbo de vitoria (beat) nao tinha pt nem fr:
os dois idiomas caíam no fallback 'beat' em ingles na
descricao localizada ("Capivarão: beat Capivara Carinhosa."); agora
pt='venceu' e fr='a battu', os 11 idiomas completos.
(2) describeBoardSquare (anuncio da casa pelo teclado/leitor
de tela) caía em || {} para idioma sem nomes: o anuncio
sairia "e4, cavalo undefined" (a cor vinha de names.w/
names.bColor, undefined). Agora cai para os nomes em
portugues, mesmo padrao do aria-label do tabuleiro.
Hoje os 11 idiomas tem os dois mapas completos, entao o
efeito visivel e so em pt/fr no verbo; o fallback e defesa
para idioma futuro. Fallback PT dos 7 idiomas e frases
dinamicas seguem no item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
"""


import os 
import sys 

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
    # Fatia 37 (1): verbo de vitoria completo nos 11 idiomas.
    for frag ,label in (
    ("pt:'venceu'",'verbo pt presente'),
    ("en:'beat'",'verbo en presente'),
    ("fr:'a battu'",'verbo fr presente'),
    ("zh:'击败'",'verbo zh presente'),
    ("uk:'переміг'",'verbo uk presente'),
    ("tr:'yendi'",'verbo tr presente'),
    ("ar:'هزم'",'verbo ar presente')):
        check (frag in tpl ,label )
    check ("const beat = { pt:'venceu'"in tpl ,
    'mapa do verbo comeca em pt (sem fallback beat p/ pt/fr)')
    # Fatia 37 (2): nomes de pecas do anuncio com fallback PT.
    check ('const names = squarePieceNames[currentLanguage] || squarePieceNames.pt;'in tpl ,
    'fallback PT nos nomes do describeBoardSquare')
    check ('}[currentLanguage] || {};\n            const piece = game'not in tpl ,
    'fallback {} do describeBoardSquare nao restou')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 276 (i18n fatia 37): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 276 (i18n fatia 37): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
