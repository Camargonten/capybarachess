"""Beta 250 (i18n): fatia 11 dos +4 idiomas — ultimas frases da pagina.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248), 10 copiar/PGN/conta/perfil
(249). Nesta fatia, as 55 frases restantes de
additionalPagePhrases zh/uk/tr/ar (moedas, nick gratis, bots
oficiais, musica/acessibilidade, pre-lance, conta, loja/guia,
conquistas e empate), fechando a diferenca contra os blocos
dos 7 idiomas originais (55 chaves por idioma; total 236).
Frases da pagina fora de qualquer dicionario e o fallback PT
dos 7 idiomas seguem registrados para a proxima fatia, sem
fingir completo.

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
        # As 55 chaves da fatia 11 existem nos 4 idiomas.
    novas =[
    'moedas',
    'O nick é grátis uma única vez. Contas inativas por mais de 1 mês são deletadas conforme os termos.',
    'Enfrente os bots 1 a 5 uma única vez para definir seu rating inicial.',
    'Ou Escolha o Bot Oficial:',
    'Bots Oficiais',
    'Iniciar Partida Contra Bot',
    'Gerar Link de Desafio Direto',
    'Música de Fundo (Pausa em partida, retoma no menu)',
    'Modo para Daltônicos (Paleta de Alto Contraste)',
    'Jogador',
    'Rating:',
    'Perfil',
    '♞ Áudio & BGM',
    '♟ Acessibilidade',
    '♜ Suporte & Conta',
    'Perfil & Capas',
    'Aceitar Voltar Lance',
    'Ver Lance Anterior',
    'Confirmar este lance?',
    'Pré-lance',
    'Limite de 2 pré-lances atingido.',
    'Pré-lance cancelado: lance ilegal.',
    'Pré-lance executado.',
    'Escolher foto',
    'Notificações',
    'Voltar',
    'Pular tutorial',
    'Próximo',
    'Concluir',
    'Idioma do jogo',
    'Nome de usuário único',
    'Senha (mínimo 7 caracteres e 1 símbolo)',
    'Criar Conta e Jogar',
    'Já tenho conta',
    'Sair',
    'Partidas',
    'Loja',
    'Guia',
    'Força da engine:',
    'Ritmo:',
    'Ranqueada',
    'Clássica',
    'Partida Online',
    'Gerar Link de Desafio',
    'Amigos e Conversas',
    'Voltar ao Menu',
    'Código Promocional Secreto',
    'Resgatar',
    'Sons da partida',
    'Música de fundo',
    'Conquistas',
    'Possui',
    'Encontrar pelo nick',
    'Cancelar Partida',
    'Oferecer Empate',
    ]
    check (len (novas )==55 ,'fatia 11 com 55 chaves listadas')
    for chave in novas :
        for lang in ('zh','uk','tr','ar'):
            check (chave in pares [lang ],
            'fatia 11 presente em %s: %s'%(lang ,chave [:28 ]))
            # Fragmentos reais da fatia 11.
    for frag in ('官方机器人','预走棋已执行','我已有账户',
    'офіційного бота','Попередній хід виконано','Вже маю обліковий запис',
    'Resmi Botlar','Ön hamle yapıldı','Zaten hesabım var',
    'الروبوتات الرسمية','تم تنفيذ الحركة المسبقة','لدي حساب بالفعل'):
        check (frag in seg ,'frase da fatia 11 presente: %s'%frag [:28 ])
        # Sem diferenca contra o bloco original (ru) nos +4.
    bloco_ru =seg [seg .index ('            ru: {'):]
    bloco_ru =bloco_ru [:bloco_ru .index ('\n            }')]
    chaves_ru =set (re .findall (r'^                "(.*?)":',
    bloco_ru ,re .M ))
    for lang in ('zh','uk','tr','ar'):
        check (chaves_ru <=set (pares [lang ]),
        'fatia 11 fecha a diferenca vs ru em %s'%lang )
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
        print ('\nBeta 250 (i18n fatia 11): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 250 (i18n fatia 11): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
