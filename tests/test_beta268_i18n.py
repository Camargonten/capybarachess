"""Beta 268 (i18n): fatia 29 dos +4 idiomas -- textos da
revisao da partida (REVIEW_TEXTS) e mensagem de boot
(_bootMsg) traduzidos nos 4 idiomas novos.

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
27 nomes/falas (266), 28 clubTexts (267).
Nesta fatia: REVIEW_TEXTS (8 chaves + 11 categorias de
mineral) e _bootMsg (1 frase) ganharam zh/uk/tr/ar de
verdade; antes caiam no fallback PT de reviewText()/_bootMsg.
clubTexts/pieceNames/botEventLines/botPersonalities seguem
completos (regressao abaixo); fallback PT dos 7 idiomas e
frases dinamicas seguem no item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta271_i18n.py
"""


import json 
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


def bloco_ate (tpl ,inicio ,fim ):
    i =tpl .index (inicio )
    j =tpl .index (fim ,i )
    return tpl [i :j ]


def main ():
    tpl =read ('templates','index.html','index.html')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')
    # Fatia 29a: REVIEW_TEXTS completo nos +4 (8 chaves + cats 11).
    bloco_rt =bloco_ate (tpl ,'const REVIEW_TEXTS','function reviewText()')
    chaves_rt =['analyze','loading','done','precision','chance',
    'opening','best','note']
    cats_rt =['livro','super_brilhante','brilhante','excelente',
    'melhor','bom','ok','imprecisao','erro','gafe',
    'capivara']
    for lang in ('pt','en','es','fr','ru','de','hi',
    'zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \{ (.+?) \},?$"%lang ,bloco_rt )
        check (m is not None ,'REVIEW_TEXTS %s presente'%lang )
        if not m :
            continue 
        seg =m .group (1 )
        for chave in chaves_rt :
            mm =re .search (r"%s:'((?:[^'\\]|\\.)*)'"%chave ,seg )
            check (mm is not None and bool (mm .group (1 ).strip ()),
            'REVIEW_TEXTS %s.%s preenchido'%(lang ,chave ))
        for cat in cats_rt :
            mm =re .search (r"%s:'((?:[^'\\]|\\.)*)'"%cat ,seg )
            check (mm is not None and bool (mm .group (1 ).strip ()),
            'REVIEW_TEXTS %s.cats.%s preenchido'%(lang ,cat ))
    for frag in ("zh: { analyze:'复盘对局","uk: { analyze:'Розбір партії",
    "tr: { analyze:'Maçı incele","ar: { analyze:'مراجعة المباراة",
    "best:'最佳'","best:'найкращий'","best:'en iyi'",
    "best:'الأفضل'","capivara:'石头'","capivara:'Камінь'",
    "capivara:'Taş'","capivara:'حجر'"):
        check (frag in bloco_rt ,'REVIEW_TEXTS fatia 29 presente: %s'%frag [:26 ])
    check ('(REVIEW_TEXTS[currentLanguage] || REVIEW_TEXTS.pt)'in tpl 
    or 'REVIEW_TEXTS[currentLanguage] || REVIEW_TEXTS.pt'in tpl ,
    'reviewText() com fallback pt preservado (regressao)')
    # Fatia 29b: _bootMsg completo nos +4 (1 frase por idioma).
    bloco_boot =bloco_ate (tpl ,'const _bootMsg','const _bootEl')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: '([^']*)'"%lang ,bloco_boot )
        check (m is not None and bool (m .group (1 ).strip ()),
        '_bootMsg %s preenchido'%lang )
    for frag in ("zh: '棋盘引擎加载失败","uk: 'Движок дошки не завантажився",
    "tr: 'Tahta motoru yüklenmedi","ar: 'لم يتم تحميل محرك اللوحة"):
        check (frag in bloco_boot ,'_bootMsg fatia 29 presente: %s'%frag [:26 ])
        # Fatia 28 segue completa (regressao): clubTexts 80 chaves nos +4.
    ini_ct =tpl .index ('const clubTexts = ')
    fim_ct =tpl .index ('function ct(',ini_ct )
    seg_ct =tpl [ini_ct :fim_ct ].strip ()
    seg_ct =seg_ct [len ('const clubTexts = '):].rstrip (';')
    club =json .loads (seg_ct )
    for lang in ('zh','uk','tr','ar'):
        check (lang in club and len (club [lang ])==80 
        and sorted (club [lang ])==sorted (club ['pt']),
        'clubTexts %s: 80 chaves (regressao fatia 28)'%lang )
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 268 (i18n fatia 29): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 268 (i18n fatia 29): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
