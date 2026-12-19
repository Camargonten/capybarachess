"""Beta 249 (i18n): fatia 10 dos +4 idiomas — copiar/PGN, conta e perfil.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248). Nesta fatia, mais 40 frases
da pagina principal em additionalPagePhrases zh/uk/tr/ar:
copiar PGN/resumo, conta Google, perfil/foto/bio, conexao/
offline, empate e senha, notificacoes, recompensas e
calibracao (40 chaves novas por idioma; total 181). O
restante da pagina segue no fallback en registrado (proxima
fatia, sem fingir completo).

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
        # As 40 chaves da fatia 10 existem nos 4 idiomas.
    novas =[
    'Ainda não há lances nesta partida para copiar.',
    'PGN copiado para a área de transferência!',
    'Não foi possível copiar automaticamente. Selecione e copie o PGN exibido.',
    'Copie o PGN abaixo:',
    'Rating atual: {rating} Elo. O pareamento respeita a faixa escolhida.',
    'Copie o resumo:',
    'Menu',
    'Conversa com {friend}',
    'Google vinculado: {email}',
    '{name} ({id}) desafiou você para uma partida.',
    'Vincule o Google para entrar nesta conta em outros dispositivos.',
    'Gerenciar conta Google',
    'Carregando classificação online...',
    'Falha na conexão com o servidor.',
    'Copiar Link',
    'Bio atualizada.',
    'Confirmando o tempo do oponente…',
    'Confirmando o fim do tempo… toque de novo em instantes.',
    'Foto removida.',
    'Modo offline ativo.',
    'Modo offline ativo. O servidor online não está disponível.',
    'PGN copiado!',
    'Proposta de empate recusada.',
    'Não foi possível trocar a senha.',
    'Não foi possível remover a foto.',
    'Nenhuma notificação nova.',
    'Exclusivo de missão',
    'Continuar o guia',
    'Excluir mensagem',
    'Fechar enquete',
    'Resumo copiado para compartilhar.',
    'Preparando foto…',
    'Salvando foto…',
    'Não foi possível salvar a bio.',
    'Não foi possível salvar o nome.',
    '{count} recompensa(s) coletada(s): +{reward} moedas.',
    'Recompensa de {reward} moedas resgatada.',
    'Calibração inicial {step}/{total}: falta {remaining} partida(s) para definir seu rating.',
    'Calibração inicial concluída: seu rating foi definido.',
    'Rating definido ao fim da calibração',
    ]
    check (len (novas )==40 ,'fatia 10 com 40 chaves listadas')
    for chave in novas :
        for lang in ('zh','uk','tr','ar'):
            check (chave in pares [lang ],
            'fatia 10 presente em %s: %s'%(lang ,chave [:28 ]))
            # Fragmentos reais da fatia 10.
    for frag in ('此对局还没有棋步可以复制','无法连接到服务器','没有新通知',
    'ще немає ходів','Не вдалося підключитися','Немає нових сповіщень',
    'kopyalanacak hamle yok','Sunucuya bağlanılamadı','Yeni bildirim yok',
    'لا توجد حركات بعد','تعذر الاتصال بالخادم','لا إشعارات جديدة'):
        check (frag in seg ,'frase da fatia 10 presente: %s'%frag [:28 ])
        # Placeholder critico preservado nos +4.
    for lang in ('zh','uk','tr','ar'):
        v =pares [lang ].get (
        '{count} recompensa(s) coletada(s): +{reward} moedas.','')
        check (placeholders (v )==['count','reward'],
        'placeholder recompensa em %s'%lang )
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
        print ('\nBeta 249 (i18n fatia 10): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 249 (i18n fatia 10): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
