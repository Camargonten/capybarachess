"""Beta 267 (i18n): fatia 28 dos +4 idiomas -- textos de
clube (clubTexts) traduzidos nos 4 idiomas novos.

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
featurePhrases.en (258), 20-26 chaves beta* (259-265), 27 nomes/falas (266).
Nesta fatia: clubTexts (80 chaves dos textos de clube)
ganhou zh/uk/tr/ar de verdade; antes caia no fallback PT
da funcao ct(). pieceNames/botEventLines/botPersonalities
seguem completos (regressao abaixo); fallback PT dos 7
idiomas e frases dinamicas seguem no item 500#497, sem
fingir completo.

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


def placeholders (texto ):
    return sorted (re .findall (r'\{(\w+)\}',texto ))


def bloco (tpl ,nome ,lang ):
    ini =tpl .index ('const %s = {'%nome )
    j =tpl .index ('            %s: {'%lang ,ini )
    rest =tpl [j :]
    m =re .search (r'\n            \},?\n',rest )
    return rest [:m .start ()]if m else rest [:60000 ]


def pares (b ):
    out ={}
    for m in re .finditer (
    r'''^\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')\s*:\s*(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')''',
    b ,re .M ):
        out [m .group (1 )or m .group (2 )]=m .group (3 )or m .group (4 )
    return out 


def bloco_ate (tpl ,inicio ,fim ):
    i =tpl .index (inicio )
    j =tpl .index (fim ,i )
    return tpl [i :j ]


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # featurePhrases.en: base (581 chaves).
    feat_en =pares (bloco (tpl ,'featurePhrases','en'))
    check (len (feat_en )==1159 ,# Beta 345: +6 redesign  # Beta 298: desafio/link  # Beta 293: feature mesclado
    'featurePhrases.en: 1159 chaves (%d)'%len (feat_en ))
    # additionalPagePhrases segue com 887 por idioma nos +4 (regressao).
    par_por_lang ={}
    for lang in ('zh','uk','tr','ar'):
        d =pares (bloco (tpl ,'additionalPagePhrases',lang ))
        par_por_lang [lang ]=d 
        check (len (d )==1592 ,# Ciclo 7: +1 frase multi-aba; Ciclo 6: +4 frases;  Ciclo 4: 1423+122+8+12+2+8 ciclo5 +3 capas ciclo5-final
        'additionalPagePhrases %s: 1592 frases (Ciclo 9: +3 nomes Sakura; Ciclo 8: +3 avisos Estudos +3 Junina) (%d)'%(lang ,len (d )))
        ruins =[k for k ,v in d .items ()
        if not v .strip ()or placeholders (k )!=placeholders (v )]
        check (not ruins ,
        'additionalPagePhrases %s: sem vazia e placeholders '
        'iguais (%d problemas)'%(lang ,len (ruins )))
        faltam =[k for k in feat_en if k not in d ]
        check (len (faltam )==11 ,# Ciclo 4: as 11 estao na feature dos +4
        'additionalPagePhrases %s: 11 chaves do featurePhrases '
        'faltando (%d)'%(lang ,len (faltam )))
        # Chaves beta* seguem fechadas nos +4 (regressao da fatia 26).
    beta_keys =set ()
    for nome_dict in sorted (set (re .findall (r"const (beta\d+Phrases|v33Phrases)\s*=\s*\{",tpl ))):
        ini_d =tpl .index ('const %s'%nome_dict )
        fim_d =tpl .find ("\n        };",ini_d )
        bloco_d =tpl [ini_d :fim_d ]if fim_d !=-1 else tpl [ini_d :ini_d +30000 ]
        for m_d in re .finditer (r"(?m)^\s*\"((?:[^\"\\]|\\.)*)\"\s*:\s*\[",bloco_d ):
            beta_keys .add (m_d .group (1 ))
        for m_d in re .finditer (r"(?m)^\s*'((?:[^'\\]|\\.)*)'\s*:\s*\[",bloco_d ):
            beta_keys .add (m_d .group (1 ))
    for lang in ('zh','uk','tr','ar'):
        restam =[k for k in beta_keys if k not in par_por_lang [lang ]]
        check (len (restam )==0 ,
        'chaves beta* faltando em %s: 0 (%d)'%(lang ,len (restam )))
        # Fatia 27a: pieceNames completo nos +4 (8 chaves por idioma).
    bloco_pn =bloco_ate (tpl ,'const pieceNames','const names = pieceNames')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r'(?m)^\s*%s:\s*\{([^}]*)\}'%lang ,bloco_pn )
        check (m is not None ,'pieceNames %s presente'%lang )
        if m :
            d =pares (m .group (1 ).replace ("'",'"'))if False else dict (re .findall (r"(\w+):\s*'([^']*)'",m .group (1 )))
            check (sorted (d )==['b','bColor','k','n','p','q','r','w'],
            'pieceNames %s: 8 chaves (%s)'%(lang ,sorted (d )))
            check (all (v .strip ()for v in d .values ()),
            'pieceNames %s: sem valor vazio'%lang )
    for frag in ("p: '兵'","q: 'ферзь'","k: 'şah'","b: 'فيل'"):
        check (frag in bloco_pn ,'pieceNames fatia 27 presente: %s'%frag )
        # Fatia 27b: botEventLines completo nos +4 (7 eventos x 4).
    bloco_ev =bloco_ate (tpl ,'const botEventLines','let currentGameIsBot')
    for lang in ('zh','uk','tr','ar'):
        achados =re .findall (r"%s:'([^']*)'"%lang ,bloco_ev )
        check (len (achados )==7 ,
        'botEventLines %s: 7 eventos (%d)'%(lang ,len (achados )))
        check (all (v .strip ()for v in achados ),
        'botEventLines %s: sem valor vazio'%lang )
    for frag in ("zh:'这个棋子现在归我了。'","uk:'Справедлива нічия. Ніхто не кліпнув.'",
    "tr:'Kazandın. Hak ettin!'","ar:'تعادل عادل. لم يرمش أحد.'"):
        check (frag in bloco_ev ,'botEventLines fatia 27 presente: %s'%frag [:26 ])
        # Fatia 27c: botPersonalities completo nos +4 (12 bots x start/catch x 4).
    bloco_bp =bloco_ate (tpl ,'const botPersonalities','const botEventLines')
    for lang in ('zh','uk','tr','ar'):
        achados =re .findall (r",%s:'((?:[^'\\]|\\.)*)'"%lang ,bloco_bp )
        check (len (achados )==26 ,
        'botPersonalities %s: 26 falas (Beta 295: Rei da Lagoa) (%d)'%(lang ,len (achados )))
        check (all (v .strip ()for v in achados ),
        'botPersonalities %s: sem valor vazio'%lang )
    for frag in ("zh:'慢慢下，但别想占便宜。'","uk:'Імперія не відступає.'",
    "tr:'Dümeni sıkı tut!'","ar:'المرشد Camargo ينافس أيضًا.'",
    "zh:'……'"):
        check (frag in bloco_bp ,'botPersonalities fatia 27 presente: %s'%frag [:26 ])
        # Fatia 28: clubTexts completo nos +4 (80 chaves por idioma).
    ini_ct =tpl .index ('const clubTexts = ')
    fim_ct =tpl .index ('function ct(',ini_ct )
    seg_ct =tpl [ini_ct :fim_ct ].strip ()
    seg_ct =seg_ct [len ('const clubTexts = '):].rstrip (';')
    club =json .loads (seg_ct )
    for lang in ('zh','uk','tr','ar'):
        check (lang in club ,'clubTexts %s presente'%lang )
        if lang in club :
            d =club [lang ]
            check (len (d )==80 ,
            'clubTexts %s: 80 chaves (%d)'%(lang ,len (d )))
            check (sorted (d )==sorted (club ['pt']),
            'clubTexts %s: mesmas chaves do pt'%lang )
            check (all (v .strip ()for v in d .values ()),
            'clubTexts %s: sem valor vazio'%lang )
            ruins =[k for k in d if placeholders (k )!=placeholders (d [k ])]
            check (not ruins ,
            'clubTexts %s: placeholders iguais (%d problemas)'
            %(lang ,len (ruins )))
    check (club .get ('zh',{}).get ('war')=='俱乐部战争',
    'clubTexts zh war traduzido')
    check (club .get ('uk',{}).get ('war')=='Війна клубів',
    'clubTexts uk war traduzido')
    check (club .get ('tr',{}).get ('war')=='Kulüp savaşı',
    'clubTexts tr war traduzido')
    check (club .get ('ar',{}).get ('war')=='حرب النوادي',
    'clubTexts ar war traduzido')
    check (club .get ('zh',{}).get ('treasury')=='金库',
    'clubTexts zh treasury traduzido')
    check ('(clubTexts[currentLanguage] || clubTexts.pt)'in tpl ,
    'ct() com fallback pt preservado (regressao)')
    # Fatias anteriores seguem completas nos +4 (regressao).
    check ('allLabels[currentLanguage] || allLabels.en'in tpl ,
    'login com guarda de fallback (regressao)')
    check ('tutorialLabels.zh = tutorialLabels.en'not in tpl ,
    'tutorialLabels sem alias en nos +4 (regressao)')
    for frag in ('祝对弈愉快！— Camargo','Гарних партій! — Камарго',
    'İyi oyunlar! — Camargo','مباريات سعيدة! — كامارغو'):
        check (frag in tpl ,'assinatura do guia presente: %s'%frag [:24 ])
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in kids ,'Kids segue sem fallback en (regressao)')
    check ("l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    not in abc ,'ABC segue sem fallback en (regressao)')
    check ("lg === 'zh' || lg === 'uk' || lg === 'tr' || lg === 'ar' ? 'en' : 'pt'"
    not in studies ,'Estudos segue sem fallback en (regressao)')
    for nome ,txt in [('template',tpl ),('kids',kids ),
    ('abc',abc ),('studies',studies )]:
        check ('\ufffd'not in txt ,'sem U+FFFD no %s'%nome )
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 267 (i18n fatia 28): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 267 (i18n fatia 28): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
