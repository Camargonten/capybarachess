"""Beta 242 (i18n): fatia 3 dos +4 idiomas — ABC do Xadrez completo.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatia 1 (Beta 240): infraestrutura + fallback ingles.
Fatia 2 (Beta 241): Modo Kids completo nos +4.
Nesta fatia o TEXT do ABC do Xadrez (capybara-abc.js) ganha
os quatro idiomas por completo — chrome e os 21 capitulos
(titulo, texto e tarefa) — e o lang() do ABC deixa de cair
para o ingles nesses idiomas (sem TEXT, volta ao portugues).
Estudos e as frases da pagina principal seguem na fatia
seguinte, ainda caindo para o ingles onde faltar traducao —
registrado como faltante, sem tela vazia.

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
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # ABC nos 11 idiomas: conjunto de codigos e contagens por chave.
    langs =set (re .findall (
    r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",abc ,re .M ))
    check (langs =={'pt','en','es','fr','ru','de','hi',
    'zh','uk','tr','ar'},
    'ABC: textos nos 11 idiomas (%s)'%sorted (langs ))
    for key in ('subtitle','chapters','soonNote','back','demo',
    'exercise','done','next','finish','wrong',
    'hint1','hint2','tapPiece','tapTarget','tapSquare',
    'boardLabel','chapterOf','check','demoText'):
        check (abc .count ("%s: '"%key )==11 ,
        'ABC: chave %s nos 11 idiomas'%key )
    for cap in ('board','pawn','rook','knight','bishop','queen',
    'king','mate','castling','enpassant','promotion',
    'values','openings','fork','pin','skewer',
    'scholarsmate','defend','endgame','notation',
    'clock'):
    # Ancora com os 6 espacos da indentacao: sem ela,
    # "mate: { title:" casaria dentro de "scholarsmate: ...".
        check (abc .count ("      %s: { title:"%cap )==11 ,
        'ABC: capitulo %s nos 11 idiomas'%cap )
        check (abc .count ("      %s: { title:"%cap )==11 
        and abc .count ("task: '")>=11 *21 ,
        'ABC: tarefas dos capitulos presentes (%s)'%cap )
        # Frases novas reais em cada idioma (nao copia do ingles).
    for frag in ('国际象棋入门','棋盘和坐标','Абетка шахів',
    'Дошка та координати','Satranç ABC',
    'Tahta ve koordinatlar','أبجدية الشطرنج',
    'اللوحة والإحداثيات'):
        check (frag in abc ,'ABC: frase nova presente: %s'%frag )
        # lang() do ABC: sem ramo en para os +4 (Beta 242); o Kids ja
        # nao tinha (Beta 241) e os Estudos mantem o fallback da
        # fatia 1 ate a propria traducao chegar.
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in abc ,'ABC: lang() sem fallback en nos +4 idiomas')
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in kids ,'Kids: lang() segue sem fallback en (regressao)')
    check ("lg === 'zh' || lg === 'uk' || lg === 'tr' || lg === 'ar' ? 'en' : 'pt'"
    not in studies ,'Estudos: fallback en removido na fatia 4 (Beta 243)')
    # Nada de caractere de substituicao nem regressao no CSS do toast.
    for nome ,txt in [('template',tpl ),('kids',kids ),('abc',abc ),
    ('studies',studies )]:
        check ('\ufffd'not in txt ,'sem U+FFFD no %s'%nome )
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 242 (i18n fatia 3): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 242 (i18n fatia 3): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
