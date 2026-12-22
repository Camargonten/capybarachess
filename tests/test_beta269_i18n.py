"""Beta 269 (i18n): fatia 30 dos +4 idiomas -- nomes e verbo
dos selos de bot (localizeSealDescription) traduzidos nos 4
idiomas novos.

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
e _bootMsg (268).
Nesta fatia: localizeSealDescription ganhou zh/uk/tr/ar de
verdade (verbo 'beat' e os 12 nomes de selo); antes o verbo
caia no ingles e os nomes no portugues (fallback silencioso
do mapa vazio). languageText ja tinha os +4 (fatia 6);
REVIEW_TEXTS/_bootMsg seguem completos (regressao abaixo);
fallback PT dos 7 idiomas e frases dinamicas seguem no item
500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta271_i18n.py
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
    # Fatia 30: selos completos nos +4 (verbo + 12 nomes).
    bloco_selo =bloco_ate (tpl ,'function localizeSealDescription',
    'function switchAuthMode()')
    nomes_pt =['Capivarão','Pirata','Marinheiro','Governador',
    'Imperador','Mestre Nacional','Mestre FIDE',
    'Mestre Internacional','Grande Mestre',
    'Super Grande Mestre','Stockfish','Capivara Carinhosa']
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \{ (.+?) \},?$"%lang ,bloco_selo )
        check (m is not None ,'selos %s presente'%lang )
        if not m :
            continue 
        seg =m .group (1 )
        for nome in nomes_pt :
            mm =re .search (r"'%s':'((?:[^'\\]|\\.)*)'"%re .escape (nome ),seg )
            check (mm is not None and bool (mm .group (1 ).strip ()),
            'selos %s.%s preenchido'%(lang ,nome ))
    for frag in ("zh:'击败'","uk:'переміг'","tr:'yendi'","ar:'هزم'",
    "'Capivarão':'大水豚'","'Capivarão':'Велика капібара'",
    "'Capivarão':'Büyük Kapibara'",
    "'Capivarão':'كابيبارا كبيرة'",
    "'Super Grande Mestre':'超级特级大师'",
    "'Super Grande Mestre':'Супергросмейстер'",
    "'Super Grande Mestre':'Süper Büyük Usta'",
    "'Super Grande Mestre':'أستاذ كبير ممتاز'"):
        check (frag in bloco_selo ,'selos fatia 30 presente: %s'%frag [:26 ])
        # Beta 278 (fatia 39): o fallback '|| {};' virou o mapa em ingles
        # (namesByLang.en) e o fr ganhou mapa proprio; o verbo segue.
    check ("|| 'beat';"in bloco_selo and 'namesByLang[currentLanguage] || namesByLang.en'in bloco_selo ,
    'fallbacks de localizeSealDescription preservados (regressao)')
    # Fatia 29 segue completa (regressao): REVIEW_TEXTS nos +4.
    bloco_rt =bloco_ate (tpl ,'const REVIEW_TEXTS','function reviewText()')
    for frag in ("zh: { analyze:'复盘对局","uk: { analyze:'Розбір партії",
    "tr: { analyze:'Maçı incele","ar: { analyze:'مراجعة المباراة"):
        check (frag in bloco_rt ,'REVIEW_TEXTS fatia 29 presente: %s'%frag [:26 ])
        # Fatia 28 segue completa (regressao): clubTexts 80 chaves nos +4.
    import json 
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
        print ('\nBeta 269 (i18n fatia 30): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 269 (i18n fatia 30): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
