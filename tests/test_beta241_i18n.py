"""Beta 241 (i18n): fatia 2 dos +4 idiomas — Modo Kids completo.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Na fatia 1 (Beta 240) os quatro entraram na infraestrutura
e caiam para o ingles nas frases sem traducao. Nesta fatia
o TEXT do Modo Kids (capybara-kids.js) ganha os quatro
idiomas por completo — chrome, nomes das pecas-personagem,
as 9 licoes (historia curta + tarefa), memoria e diploma —
e o lang() do Kids deixa de cair para o ingles nesses
idiomas (o ramo en sai; sem TEXT, volta ao portugues).
ABC, Estudos e as frases da pagina principal seguem na
fatia seguinte, ainda caindo para o ingles onde faltar
traducao — registrado como faltante, sem tela vazia.

DATABASE_PATH=<descartavel> python3 tests/test_beta253_i18n.py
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
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # Kids nos 11 idiomas: conjunto de codigos e contagens por chave.
    langs =set (re .findall (
    r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",kids ,re .M ))
    check (langs =={'pt','en','es','fr','ru','de','hi',
    'zh','uk','tr','ar'},
    'Kids: textos nos 11 idiomas (%s)'%sorted (langs ))
    for key in ('title','subtitle','map','freePlay','listen',
    'soundOn','soundOff','back','again','next',
    'wellDone','tryAgain','tapPiece','tapDest',
    'collected','captured','allCollected','checkMsg',
    'mateMsg','choosePiece','moreSweets','boardLabel',
    'soon','locked','memory','memoryTask','memoryWin',
    'memoryDone','diploma','diplomaMsg','diplomaBtn',
    'starsWord'):
        needle ="{ title: '"if key =='title'else "%s: '"%key 
        check (kids .count (needle )==11 ,
        'Kids: chave %s nos 11 idiomas'%key )
    for key in ('pawn','knight','rook','bishop','queen','king',
    'check','mate','free'):
        check (kids .count ("%s: { name:"%key )==11 ,
        'Kids: licao %s nos 11 idiomas'%key )
    for piece in ('p','n','r','b','q','k'):
        check (kids .count (" %s: '"%piece )>=11 ,
        'Kids: nome da peca %s nos 11 idiomas'%piece )
        # Frases novas reais em cada idioma (nao copia do ingles).
    for frag in ('儿童模式','跳跳马','Дитячий режим','Хоробрий пішак',
    'Çocuk Modu','Zıplayan At','وضع الأطفال',
    'البيدق الشجاع'):
        check (frag in kids ,'Kids: frase nova presente: %s'%frag )
        # lang() do Kids: sem ramo en para os +4 (Beta 241); ABC mantem
        # o fallback da fatia 1 ate a propria traducao chegar.
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in kids ,'Kids: lang() sem fallback en nos +4 idiomas')
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in abc ,'ABC: lang() sem fallback en (Beta 242 fatia 3)')
    # Tabuleiros Kids/ABC travados em LTR no CSS (Beta 241): com a
    # pagina em RTL (arabe), o grid espelharia as casas a-h; o
    # tabuleiro principal ja era travado no template desde a 240.
    css =read ('static','capybara-learning.css')
    for sel in ('.kids-board {','.abc-board {','.abc-coords {'):
        idx =css .find (sel )
        trecho =css [idx :idx +400 ]if idx >=0 else ''
        check ('direction: ltr'in trecho ,
        'CSS %s com direction: ltr (tabuleiro nao espelha)'%sel )
        # Vozes do Kids ja cobrem os +4 desde a Beta 240.
    for tag in ('zh-CN','uk-UA','tr-TR','ar-EG'):
        check ("'%s'"%tag in kids ,'Kids SPEECH_LANGS com %s'%tag )
        # Nada de caractere de substituicao nem regressao no CSS do toast.
    for nome ,txt in [('template',tpl ),('kids',kids ),('abc',abc )]:
        check ('\ufffd'not in txt ,'sem U+FFFD no %s'%nome )
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 241 (i18n fatia 2): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 241 (i18n fatia 2): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
