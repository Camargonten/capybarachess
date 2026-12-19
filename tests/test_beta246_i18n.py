"""Beta 246 (i18n): fatia 7 dos +4 idiomas — restante da pagina.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245). Nesta fatia, o proximo lote de
frases da pagina em additionalPagePhrases zh/uk/tr/ar:
lider/clube, calibracao, partidas ao vivo/espectador e
desafio direto (40 chaves novas por idioma; total 73).
O restante da pagina segue no fallback en registrado
(proxima fatia, sem fingir completo).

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


def placeholders (texto ):
    return sorted (re .findall (r'\{(\w+)\}',texto ))


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # additionalPagePhrases: 181 chaves por idioma nos +4,
    # placeholders iguais aos da chave em portugues.
    inicio =tpl .index ('const additionalPagePhrases = {')
    fim =tpl .index ('const featurePhrases = {')
    seg =tpl [inicio :fim ]
    pares ={}
    for lang in ('zh','uk','tr','ar'):
        bloco =seg [seg .index ('            %s: {'%lang ):]
        bloco =bloco [:bloco .index ('\n            }')]
        entradas =re .findall (r"^                '(.*?)': '(.*?)',?$",# Beta 293: helper
        bloco ,re .M )
        pares [lang ]=dict (entradas )
        check (len (entradas )==1592 ,# Ciclo 7: +1 frase multi-aba; Ciclo 6: +4 frases;  Ciclo 4: 1423+122+8+12+2+8 ciclo5 +3 capas ciclo5-final
        'additionalPagePhrases %s: 1592 frases (Ciclo 9: +3 nomes Sakura; Ciclo 8: +3 avisos Estudos +3 Junina) (%d)'
        %(lang ,len (entradas )))
        ruins =[k for k ,v in entradas 
        if not v .strip ()or placeholders (k )!=placeholders (v )]
        check (not ruins ,
        'additionalPagePhrases %s: sem vazia e placeholders '
        'iguais (%d problemas)'%(lang ,len (ruins )))
        # As 40 chaves da fatia 7 existem nos 4 idiomas.
    novas =[
    'Líder: {leader} • {count} membros • Mín: {min} Elo',
    'Filtro de Matchmaking Offline (FIDE):',
    'Calibração obrigatória do rating',
    'Rating atual: {rating} Elo. A faixa de pareamento aumenta '
    'gradualmente enquanto você aguarda.',
    'Conclua {count} partida(s) contra os bots oficiais 1 a 5 '
    'para definir seu rating inicial.',
    'Partidas ao vivo',
    'Modo observador · somente leitura',
    'Autenticação necessária para reivindicar timeout.',
    'Desafio direto é só entre amigos. Adicione este jogador '
    'como amigo para desafiar.',
    'Entre na sua conta para assistir a esta partida.',
    ]
    for chave in novas :
        for lang in ('zh','uk','tr','ar'):
            check (chave in pares [lang ],
            'fatia 7 presente em %s: %s'%(lang ,chave [:28 ]))
            # Fragmentos reais da fatia 7.
    for frag in ('离线匹配筛选器','直播对局','只有领袖或副领袖',
    'Фільтр офлайн-підбору','Партії наживо',
    'Лише лідер або співлідер',
    'Çevrimdışı Eşleştirme Filtresi','Canlı maçlar',
    'yalnızca lider veya yardımcı lider',
    'مرشح المطابقة دون اتصال','المباريات المباشرة',
    'يمكن للقائد أو نائب القائد فقط'):
        check (frag in seg ,'frase da fatia 7 presente: %s'%frag [:28 ])
        # Placeholders criticos preservados nos +4.
    for lang in ('zh','uk','tr','ar'):
        v =pares [lang ].get (
        'Líder: {leader} • {count} membros • Mín: {min} Elo','')
        check (placeholders (v )==['count','leader','min'],
        'placeholders lider/clube em %s'%lang )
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
        print ('\nBeta 246 (i18n fatia 7): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 246 (i18n fatia 7): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
