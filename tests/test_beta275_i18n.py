"""Beta 275 (i18n): fatia 36 dos +4 idiomas -- fallback real
do botao Sair da analise (replay-exit-button).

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
(274).
Nesta fatia: auditoria dos acessos [currentLanguage] restantes
achou UM defeito real de codigo — o fallback do mapa inline
do replay-exit-button estava DEPOIS de // na mesma linha
desde a fatia 31, ou seja, dentro do comentario: o
|| 'Sair da analise' nunca executava e um idioma futuro sem
texto mostraria undefined no botao. Corrigido para codigo de
verdade (|| antes do comentario). Hoje os 11 idiomas tem o
texto completo, entao o comportamento visivel nao muda; a
correcao e provada procurando o fallback fora do comentario.
Fallback PT dos 7 idiomas e frases dinamicas seguem no item
500#497, sem fingir completo.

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
    lines =tpl .splitlines ()

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')
    # Fatia 36: o fallback do replay-exit-button e codigo real.
    linha =next (l for l in lines 
    if 'replay-exit-button'in l and 'textContent'in l )
    codigo ,_ ,comentario =linha .partition ('//')
    check ("[currentLanguage] || '✕ Sair da análise';"in codigo ,
    'fallback do Sair da analise fora do comentario')
    check ('||'not in comentario .split ('Beta 275')[0 ]or 
    'nunca executou'in comentario ,
    'nenhum || executavel escondido no comentario')
    check ("// Beta 270 (fatia 31) ||"not in tpl ,
    'fallback comentado da fatia 31 nao restou')
    # Os 11 idiomas seguem completos no mapa do botao.
    for frag ,label in (
    ("pt:'✕ Sair da análise'",'texto pt presente'),
    ("en:'✕ Exit review'",'texto en presente'),
    ("zh:'✕ 退出复盘'",'texto zh presente'),
    ("uk:'✕ Вийти з розбору'",'texto uk presente'),
    ("tr:'✕ İncelemeden çık'",'texto tr presente'),
    ("ar:'✕ خروج من المراجعة'",'texto ar presente')):
        check (frag in tpl ,label )
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 275 (i18n fatia 36): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 275 (i18n fatia 36): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
