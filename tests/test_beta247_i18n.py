"""Beta 247 (i18n): fatia 8 dos +4 idiomas — restante da pagina.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246). Nesta fatia, as 28 frases
restantes de featurePhrases em additionalPagePhrases
zh/uk/tr/ar: missoes concluidas, copiar nick/FEN/PGN,
preferencias do aparelho, atalhos da revisao (F/H/T/Esc/
setas), versao, selo, desbloqueio, calibracao e rating
online (28 chaves novas por idioma; total 101). O restante
da pagina segue no fallback en registrado (proxima fatia,
sem fingir completo).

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
        # As 28 chaves da fatia 8 existem nos 4 idiomas.
    novas =[
    '{n} missão(ões) concluída(s)!',
    'Copie abaixo:',
    'Reiniciar conta',
    'Atualizando…',
    'Seu desafio de clube foi aceito!',
    'Partida sem lances',
    'Erro de conexão ao enviar a mensagem.',
    'Abortar',
    'Nenhum usuário encontrado.',
    'Partida concluída.',
    'Copiar meu nick',
    'Restaurar preferências deste aparelho',
    'FEN copiado!',
    'Nick copiado!',
    'PGN baixado!',
    'Preferências restauradas. Recarregando...',
    'Restaurar as preferências deste aparelho? Estudos, '
    'idioma e conta não mudam.',
    'F: modo foco',
    'H: dica (treino)',
    'T: peças ameaçadas',
    'Esc: fechar a revisão',
    'Setas: navegar na revisão',
    'Versão',
    'sessão salva neste aparelho',
    'Selo',
    'Desbloqueou: {items}!',
    'Calibração {step}/{total}',
    'Rating Online',
    ]
    for chave in novas :
        for lang in ('zh','uk','tr','ar'):
            check (chave in pares [lang ],
            'fatia 8 presente em %s: %s'%(lang ,chave [:28 ]))
            # Fragmentos reais da fatia 8.
    for frag in ('已完成 {n} 项任务','无走子对局','FEN 已复制',
    'Виконано місій','Партія без ходів','FEN скопійовано',
    '{n} görev tamamlandı','Hamlesiz maç',
    'FEN kopyalandı',
    'تم إكمال {n} مهمة','مباراة بلا حركات','تم نسخ FEN'):
        check (frag in seg ,'frase da fatia 8 presente: %s'%frag [:28 ])
        # Placeholders criticos preservados nos +4.
    for lang in ('zh','uk','tr','ar'):
        v =pares [lang ].get ('Desbloqueou: {items}!','')
        check (placeholders (v )==['items'],
        'placeholder desbloqueio em %s'%lang )
        v =pares [lang ].get ('Calibração {step}/{total}','')
        check (placeholders (v )==['step','total'],
        'placeholders calibracao em %s'%lang )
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
        print ('\nBeta 247 (i18n fatia 8): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 247 (i18n fatia 8): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
