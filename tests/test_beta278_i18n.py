"""Beta 278 (i18n): fatia 39 dos +4 idiomas -- descricao
localizada dos selos traduzida de verdade em frances.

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
(274), 36 fallback do Sair da analise (275), 37 verbo de
vitoria e nomes do anuncio (276), 38 fallback dos selos em
fr e pecas/cores do tabuleiro (277).
Nesta fatia: localizeSealDescription retornava a descricao
crua em portugues para o frances (retorno antecipado da
fatia 30) e nao tinha mapa de nomes em fr: quem usa frances
via o titulo do selo em portugues. Agora o fr traduz de
verdade (12 titulos; o verbo 'a battu' ja existia da fatia
37) e um idioma futuro sem mapa cai para os nomes em
ingles, nunca para o titulo cru. Conferido e OK sem
alteracao: os indices de pagePhrases (en/es/fr) sao
undefined de proposito em zh/uk/tr/ar e os dois usos ja
guardam '!== undefined' — nao e bug.
Fallback PT dos 7 idiomas e frases dinamicas seguem no
item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
"""


import os 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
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
    check ('beta277'not in tpl ,'sem resto de beta277 no template')
    # Fatia 39: selos localizados em fr de verdade + fallback en.
    check ("if (currentLanguage === 'fr') return description;"not in tpl ,
    'retorno antecipado do fr removido (nao mostra mais PT cru)')
    check ("if (currentLanguage === 'pt') return description;"in tpl ,
    'retorno do pt preservado')
    check ("fr: { 'Capivarão':'Grand Capybara'"in tpl ,
    'mapa de nomes dos selos em fr (Capivarao)')
    check ("'Super Grande Mestre':'Super Grand Maître'"in tpl ,
    'mapa fr completo ate Super Grande Mestre')
    check ('const namesByLang = {'in tpl ,'mapa por idioma nomeado')
    check ('const names = namesByLang[currentLanguage] || namesByLang.en;'in tpl ,
    'fallback en para idioma futuro sem mapa de selos')
    # Fatia 38 segue provada (fallback fr nos 3 sites + tabuleiro).
    check ("(sealDescriptionsFr[seal] || localizeSealDescription(description))"in tpl ,
    'fallback fr nos selos (conquistas)')
    check ("(names.w || pieceNames.pt.w)"in tpl ,
    'fallback de cor w nos tooltips do tabuleiro')
    check ("(names.bColor || squarePieceNames.pt.bColor)"in tpl ,
    'fallback de cor bColor no describeBoardSquare')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 278 (i18n fatia 39): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 278 (i18n fatia 39): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
