"""Beta 271 (i18n): fatia 32 dos +4 idiomas -- botoes de
senha, titulos de missao e resumo de conquistas nos 4
idiomas novos + guardas nos acessos sem fallback.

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
e _bootMsg (268), 30 selos (269), 31 dicionarios inline
restantes (270).
Nesta fatia: labels do botao mostrar/ocultar senha,
titulos de missao (localizeMissionTitle, 15 chaves) e
resumo de conquistas ganharam zh/uk/tr/ar de verdade.
BUG corrigido (provado por inspecao + teste estrutural):
labels[currentLanguage] sem fallback quebrava o botao de
senha em zh/uk/tr/ar (undefined[0]); conquistas mostravam
undefined; titulos de missao caiam no portugues. Correcao:
traducoes reais nos +4 + guardas `|| labels.en` /
`|| {...}.en` / `|| en` (mesmo padrao da Beta 270).
Fallback PT dos 7 idiomas e frases dinamicas seguem no
item 500#497, sem fingir completo.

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
    # Fatia 32a: labels da senha completos nos +4 + guarda.
    bloco_lab =bloco_ate (tpl ,'const labels = {','const isVisible')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \['((?:[^'\\]|\\.)*)', "
        r"'((?:[^'\\]|\\.)*)'\]"%lang ,bloco_lab )
        check (m is not None and m .group (1 ).strip ()and m .group (2 ).strip (),
        'senha-labels %s: mostrar/ocultar preenchidos'%lang )
    for frag in ("'显示密码'","'隐藏密码'","'Показати пароль'",
    "'Приховати пароль'","'Şifreyi göster'",
    "'Şifreyi gizle'","'إظهار كلمة المرور'",
    "'إخفاء كلمة المرور'"):
        check (frag in bloco_lab ,'senha-labels fatia 32 presente: %s'%frag [:22 ])
    check ('(labels[currentLanguage] || labels.en)[Number(isVisible)]'in tpl ,
    'guarda dos labels da senha (bug undefined corrigido)')
    # Fatia 32b: titulos de missao (L) completos nos +4 + guarda.
    bloco_l =bloco_ate (tpl ,'function localizeMissionTitle',
    'if (!L) return title;')
    chaves =('studies','gambits','puzzles','exercises','mate',
    'eachTheme','eachGambit','allPuzzles','allExercises',
    'complete','allGambits','ratingPeak','againstTime',
    'puzzle','in15')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \{(.+?)\},?$"%lang ,bloco_l )
        check (m is not None ,'missoes %s presente'%lang )
        if not m :
            continue 
        for chave in chaves :
            mm =re .search (r"%s:'((?:[^'\\]|\\.)*)'"%chave ,m .group (1 ))
            check (mm is not None and bool (mm .group (1 ).strip ()),
            'missoes %s.%s preenchido'%(lang ,chave ))
    check ('}[currentLanguage] || { en:'in bloco_l ,
    'guarda do L de missoes para o ingles')
    # Fatia 32c: resumo de conquistas nos +4 + guarda.
    for frag in ("zh:`${done} 项成就，共 ${total} 项`",
    "uk:`${done} з ${total} досягнень`",
    "tr:`${done} / ${total} başarı`",
    "ar:`${done} من ${total} إنجاز`"):
        check (frag in tpl ,'conquistas fatia 32 presente: %s'%frag [:22 ])
    check ("})[currentLanguage] || `${done} of ${total} achievements`"in tpl ,
    'guarda do resumo de conquistas (bug undefined corrigido)')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 271 (i18n fatia 32): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 271 (i18n fatia 32): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
