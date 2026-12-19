"""Beta 251 (i18n): fatia 12 dos +4 idiomas — frases do pagePhrases.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248), 10 copiar/PGN/conta/perfil
(249), 11 restante de additionalPagePhrases (250). Nesta
fatia, as 40 primeiras frases do dicionario pagePhrases que
ainda nao tinham traducao zh/uk/tr/ar (fluxo da partida:
promocao, espera de adversario, empate, voltar lance,
desistir, revanche, copiar PGN, login Google, ritmos e
trilhas sonoras), total 1247 frases (Beta 292) por idioma nos +4 em
additionalPagePhrases. Restam 74 frases do pagePhrases para
a fatia 13; o fallback PT dos 7 idiomas segue registrado,
sem fingir completo.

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
    # additionalPagePhrases: 436 chaves por idioma nos +4,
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
        # As 40 chaves da fatia 12 existem nos 4 idiomas.
    novas =[
    'Rápidas',
    'Promoção de Peão FIDE',
    'Seu peão chegou à última fileira. Escolha a peça:',
    'Envie o link abaixo para um amigo. Assim que ele clicar, a partida iniciará automaticamente no servidor!',
    'Aguardando adversário conectar...',
    'Propor Empate',
    'Cancelar proposta',
    'Aguardando…',
    'Lance desfeito.',
    'O adversário aceitou: lance desfeito.',
    'Você aceitou: lance desfeito.',
    'O adversário recusou voltar o lance.',
    'O adversário recusou o empate.',
    'Seu adversário propôs empate. Aceite ou recuse logo abaixo do tabuleiro.',
    'Foto de perfil atualizada.',
    'Copiado! ✓',
    'Botão direito: desenha setas. Clique esquerdo vazio: limpa setas.',
    'Contra Bot',
    'Online PvP',
    'Voltar Lance',
    'Desistir',
    'Jogar Revanche',
    'Copiar PGN',
    'Li e aceito os termos de exclusão por inatividade.',
    'Google: configuração necessária',
    'Continuar com Google',
    'O login Google será ativado quando o servidor receber as credenciais OAuth.',
    'Escolha sua Cor:',
    'Ritmo de Jogo / Relógio:',
    'Modo de Jogo:',
    'Configurar Partida',
    'Configurações do Jogo',
    'Desafio',
    'Partida em Andamento',
    'Partida Concluída',
    '1. Capivara Serena (Lofi acústico relaxante)',
    '2. Café & Xadrez (Piano clássico melódico)',
    '3. Batalha Medieval (Marcha épica)',
    '4. Sintetizador 8-Bit (Retrô arcade nostálgico)',
    'Pular animação pós-jogo de xeque-mate',
    ]
    check (len (novas )==40 ,'fatia 12 com 40 chaves listadas')
    for chave in novas :
        for lang in ('zh','uk','tr','ar'):
            check (chave in pares [lang ],
            'fatia 12 presente em %s: %s'%(lang ,chave [:28 ]))
            # Fragmentos reais da fatia 12.
    for frag in ('已悔棋','提议和棋','静谧水豚',
    'Хід скасовано','Запропонувати нічию','Спокійна капібара',
    'Hamle geri alındı','Beraberlik Öner','Sakin Kapibara',
    'تم التراجع عن النقلة','اقتراح التعادل','كابيبارا هادئة'):
        check (frag in seg ,'frase da fatia 12 presente: %s'%frag [:28 ])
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
        print ('\nBeta 251 (i18n fatia 12): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 251 (i18n fatia 12): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
