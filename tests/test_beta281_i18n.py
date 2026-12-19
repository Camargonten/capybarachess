try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 281 (i18n): fatia 42 dos +4 idiomas -- guardas do
personality inteiro e do indice de pagePhrases.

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
fr e pecas/cores do tabuleiro (277), 39 descricao dos
selos em fr (278), 40 bandeira do perfil por chave (279),
41 guardas do sub-mapa nas falas dos bots (280).
Nesta fatia: (a) o botSpeak acessava personality.start e
personality.catch com ?. no sub-mapa, mas personality em si
vinha de botPersonality() sem guarda — se o mapa de bots
mudasse e a funcao devolvesse undefined, a fala derrubaria
a partida com TypeError; agora personality?.start?. e
personality?.catch?. (mesmo padrao da fatia 41). (b) o
translateStaticPage substituia o texto por
pagePhrases[trimmed][languageIndex] so guardando o mapa:
uma entrada de pagePhrases mais curta que o indice inseria
a string 'undefined' no DOM; agora a troca so acontece com
o valor presente. Hoje os 12 bots (start+catch) e os 5
eventos (hurt/thinking/win/lose/draw) seguem completos nos
11 idiomas (provado abaixo), sem mudanca visual. Fallback
PT dos 7 idiomas e frases dinamicas seguem no item
500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
"""


import os 
import re 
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
    check ('beta280'not in tpl ,'sem resto de beta280 no template')
    # Fatia 42a: personality inteiro guardado no botSpeak.
    check ("personality?.start?.[currentLanguage] || personality?.start?.en || ''"in tpl ,
    'start com personality?. e fallback vazio')
    check ("personality?.catch?.[currentLanguage] || personality?.catch?.en || ''"in tpl ,
    'catch com personality?. e fallback vazio')
    check ('personality.start?.'not in tpl ,
    'acesso start sem guarda do personality removido')
    check ('personality.catch?.'not in tpl ,
    'acesso catch sem guarda do personality removido')
    # Fatia 42b: pagePhrases[languageIndex] undefined nao vira texto.
    check ('pagePhrases[trimmed]?.[languageIndex]) nextValue = original.replace(trimmed, pagePhrases[trimmed][languageIndex])'in tpl ,
    'troca de pagePhrases so com valor presente')
    check ("pagePhrases[trimmed]) nextValue = original.replace(trimmed, pagePhrases[trimmed][languageIndex])"not in tpl ,
    'troca sem guarda do valor removida')
    # Os 12 bots tem start+catch nos 11 idiomas hoje.
    bloco =tpl [tpl .index ('const botPersonalities = {'):tpl .index ('const botEventLines = {')]
    bots =re .findall (r'^\s+\d+:\s*\{ start:',bloco ,re .M )
    check (len (bots )==12 ,'12 bots com start (achou %d)'%len (bots ))
    for m in re .finditer (r'^\s+(\d+):\s*\{ start:(.*)$',bloco ,re .M ):
        num ,linha =m .group (1 ),m .group (2 )
        for lang in ('pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'):
            check (linha .count (lang +':')>=2 ,
            'bot %s tem %s em start+catch'%(num ,lang ))
            # Os 5 eventos tem os 11 idiomas hoje.
    bloco_ev =tpl [tpl .index ('const botEventLines = {'):tpl .index ('function botPersonality')]
    for ev in ('hurt','thinking','win','lose','draw'):
        m =re .search (r'\b%s:\s*\{(.*)$'%ev ,bloco_ev ,re .M )
        check (m is not None ,'evento %s existe'%ev )
        if m :
            for lang in ('pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'):
                check (lang +':'in m .group (1 ),'evento %s tem %s'%(ev ,lang ))
                # Fatia 41 segue provada (guardas do sub-mapa).
    check ('botEventLines.thinking?.en'in tpl ,
    'thinking com ?. (fatia 41)')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 281 (i18n fatia 42): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 281 (i18n fatia 42): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
