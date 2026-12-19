try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 277 (i18n): fatia 38 dos +4 idiomas -- fallback dos
selos em frances e das pecas/cores do tabuleiro por chave.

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
vitoria e nomes do anuncio (276).
Nesta fatia: auditoria dos acessos [currentLanguage]
restantes achou dois defeitos defensivos reais —
(1) os 3 acessos a sealDescriptionsFr[seal] nao tinham
fallback: um selo novo sem traducao fr quebraria o
renderAchievementsArea no split (crash), mostraria
'undefined' no tooltip do lobby ou titulo vazio; agora os
3 caem para a descricao localizada. Hoje o mapa fr esta
completo (12/12), entao nada muda visualmente.
(2) cleanBoardTooltips guardava o mapa (|| pieceNames.pt)
mas nao cada chave: idioma futuro com mapa parcial
anunciaria 'undefined' no alt/aria do tabuleiro, o gemeo
do defeito corrigido na fatia 37 no describeBoardSquare;
agora peca e cor faltando caem para o PT (e a cor do
describeBoardSquare ganhou a mesma guarda por chave).
Fallback PT dos 7 idiomas e frases dinamicas seguem no
item 500#497, sem fingir completo.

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
    check ('beta276'not in tpl ,'sem resto de beta276 no template')
    # Fatia 38 (1): selos em fr com fallback nos 3 sites.
    check ("(sealDescriptionsFr[seal] || localizeSealDescription(description))"in tpl ,
    'fallback fr nos selos (conquistas)')
    check ("(sealDescriptionsFr[userData.seal] || localizeSealDescription(sealDescriptions[userData.seal]))"in tpl ,
    'fallback fr no tooltip do selo do lobby')
    check ("? sealDescriptionsFr[seal] : localizeSealDescription"not in tpl ,
    'acesso fr sem fallback nao restou')
    # Fatia 38 (2): pecas/cores do tabuleiro com fallback por chave.
    check ("(names.w || pieceNames.pt.w)"in tpl ,
    'fallback de cor w nos tooltips do tabuleiro')
    check ("(names.bColor || pieceNames.pt.bColor)"in tpl ,
    'fallback de cor bColor nos tooltips do tabuleiro')
    check ("names[match[2].toLowerCase()] || pieceNames.pt[match[2].toLowerCase()]"in tpl ,
    'fallback de peca no alt do tabuleiro')
    check ("names[piece.type] || pieceNames.pt[piece.type] || piece.type"in tpl ,
    'fallback de peca no aria-label do tabuleiro')
    check ("(names.w || squarePieceNames.pt.w)"in tpl ,
    'fallback de cor w no describeBoardSquare')
    check ("(names.bColor || squarePieceNames.pt.bColor)"in tpl ,
    'fallback de cor bColor no describeBoardSquare')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 277 (i18n fatia 38): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 277 (i18n fatia 38): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
