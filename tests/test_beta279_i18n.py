try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 279 (i18n): fatia 40 dos +4 idiomas -- guarda por
chave no mapa da bandeira do perfil (copy).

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
selos em fr (278).
Nesta fatia: a bandeira do perfil usava so a guarda do mapa
inteiro (copy[currentLanguage] || copy.pt) e consumia 5
chaves (label, linked, refresh, unlinked, note): um idioma
futuro com mapa parcial mostraria 'undefined' nesses
textos. Agora o mapa e mesclado por chave sobre o pt
(Object.assign({}, copy.pt, copy[currentLanguage])) —
mesmo padrao das fatias 37/38. Hoje os 11 idiomas estao
completos (5 chaves x 11, provado abaixo), sem mudanca
visual. Conferido e OK sem alteracao: os 3 acessos
[currentLanguage] sem || restantes (botEventLines com
ternario para 'en'; languageIndex das duas funcoes de
pagina) sao guardados a jusante (pagePhrases?.[index] com
undefined cai para o ingles/fonte, nunca para vazio).
Fallback PT dos 7 idiomas e frases dinamicas seguem no
item 500#497, sem fingir completo.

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
    check ('beta278'not in tpl ,'sem resto de beta278 no template')
    # Fatia 40: mescla por chave do mapa da bandeira do perfil.
    check ('const messages = Object.assign({}, copy.pt, copy[currentLanguage]);'in tpl ,
    'copy mesclado por chave sobre o pt (nunca undefined)')
    check ('const messages = copy[currentLanguage] || copy.pt;'not in tpl ,
    'guarda so-do-mapa-inteiro removida')
    # Os 11 idiomas tem as 5 chaves hoje (sem mudanca visual).
    bloco =tpl [tpl .index ('const copy = {'):tpl .index ('const messages = Object.assign')]
    for lang in ('pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'):
        m =re .search (r'\b%s:\s*\{'%lang ,bloco )
        check (m is not None ,'copy tem idioma %s'%lang )
        if m :
            seg =bloco [m .end ():m .end ()+1200 ]
            for chave in ('label:','refresh:','linked:','unlinked:','note:'):
                check (chave in seg ,'copy[%s] tem chave %s'%(lang ,chave ))
                # Fatia 39 segue provada (selos em fr + fallback en).
    check ("if (currentLanguage === 'fr') return description;"not in tpl ,
    'retorno antecipado do fr removido (nao mostra mais PT cru)')
    check ('const names = namesByLang[currentLanguage] || namesByLang.en;'in tpl ,
    'fallback en para idioma futuro sem mapa de selos')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 279 (i18n fatia 40): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 279 (i18n fatia 40): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
