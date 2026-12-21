"""Beta 259 (i18n): fatia 20 dos +4 idiomas -- chaves dos
dicionarios beta*Phrases que faltavam nos +4.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube (246), 8 restante de
featurePhrases (247), 9 fila/ritmos/clube (248), 10
copiar/PGN/conta/perfil (249), 11 restante de
additionalPagePhrases (250), 12 primeiras 40 do pagePhrases
(251), 13 restantes do pagePhrases (252), 14-18 frases fora
de dicionario (253-257), 19 chaves do featurePhrases.en
(258). Nesta fatia, as 40 primeiras chaves (em ordem de
aparicao no template) dos dicionarios beta*Phrases que nao
existiam em nenhum dicionario zh/uk/tr/ar, traduzidas de
verdade e inseridas em additionalPagePhrases, total 887
frases por idioma nos +4. Recontagem pela extracao do
teste: restam 170 chaves beta* faltando nos +4; o fallback
PT dos 7 idiomas e frases dinamicas seguem registrados no
item 500#497, sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta266_i18n.py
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


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # featurePhrases.en: base da fatia (581 chaves).
    feat_en =pares (bloco (tpl ,'featurePhrases','en'))
    check (len (feat_en )==1159 ,# Beta 345: +6 redesign  # Beta 298: desafio/link  # Beta 293: feature mesclado
    'featurePhrases.en: 1159 chaves (%d)'%len (feat_en ))
    # additionalPagePhrases: 887 chaves por idioma nos +4,
    # placeholders iguais aos da chave em portugues, e nenhuma
    # chave do featurePhrases.en faltando.
    par_por_lang ={}
    for lang in ('zh','uk','tr','ar'):
        d =pares (bloco (tpl ,'additionalPagePhrases',lang ))
        par_por_lang [lang ]=d 
        check (len (d )==1592 ,# Ciclo 7: +1 frase multi-aba; Ciclo 6: +4 frases;  Ciclo 4: 1423+122+8+12+2+8 ciclo5 +3 capas ciclo5-final
        'additionalPagePhrases %s: 1592 frases (Ciclo 9: +3 nomes Sakura; Ciclo 8: +3 avisos Estudos +3 Junina) (%d)'
        %(lang ,len (d )))
        ruins =[k for k ,v in d .items ()
        if not v .strip ()or placeholders (k )!=placeholders (v )]
        check (not ruins ,
        'additionalPagePhrases %s: sem vazia e placeholders '
        'iguais (%d problemas)'%(lang ,len (ruins )))
        faltam =[k for k in feat_en if k not in d ]
        check (len (faltam )==11 ,# Ciclo 4: as 11 estao na feature dos +4
        'additionalPagePhrases %s: 11 chaves do featurePhrases '
        'faltando (%d)'%(lang ,len (faltam )))
        # As 40 chaves da fatia 20 existem nos 4 idiomas.
    novas =[
    "Gerar novo link",
    "A avaliação desta partida ainda não foi calculada por um dos jogadores.",
    "Partida abortada automaticamente: primeiro lance não feito em 60 segundos.",
    "Partida abortada automaticamente: primeiro lance não feito em 120 segundos.",
    "Tempos",
    "Mostrar o tempo gasto e o relógio restante de cada lance",
    "Muitas análises em andamento. Tente de novo em instantes.",
    "Você saiu da fila ranqueada.",
    "A bio não pode conter links.",
    "Muitas tentativas. Aguarde alguns minutos e tente de novo.",
    "Você já fundou o limite de 5 clubes.",
    "Você já participa do limite de 20 clubes. Saia de um clube para entrar em outro.",
    "A meta semanal não pode ser reduzida para um valor já alcançado nesta semana.",
    "O clube já fez 3 upgrades de XP hoje. Tente de novo amanhã.",
    "Entre de novo com sua conta para transferir a liderança.",
    "Não foi possível desvincular o Google.",
    "Mensagens anteriores",
    "Aceite os termos atuais para criar a conta.",
    "Denunciar",
    "Mensagem denunciada. Obrigado por avisar.",
    "Você já denunciou esta mensagem.",
    "Mensagem não encontrada.",
    "Bloquear {name}",
    "Bloquear {name}?",
    "Desbloquear {name}?",
    "A pessoa não poderá enviar mensagens, pedidos de amizade nem desafios para você. A amizade, se houver, será desfeita. Você pode desbloquear depois na tela Amigos.",
    "A pessoa poderá voltar a enviar mensagens, pedidos de amizade e desafios para você.",
    "{name}: bloqueio ativado.",
    "{name}: bloqueio removido.",
    "Não foi possível bloquear.",
    "Não foi possível desbloquear.",
    "Dados inválidos.",
    "Não receber desafios diretos",
    "Ligado: ninguém pode te desafiar direto e convites pendentes são recusados. Desafios por link e partidas online continuam normais.",
    "Você não está recebendo desafios diretos.",
    "Você pode receber desafios diretos.",
    "Não foi possível salvar essa preferência.",
    "Não foi possível carregar essa preferência.",
    "Salvando…",
    "Silenciar chat",
    ]
    check (len (novas )==40 ,'fatia 20 com 40 chaves (%d)'%len (novas ))
    for lang in ('zh','uk','tr','ar'):
        faltam =[k for k in novas if k not in par_por_lang [lang ]]
        check (not faltam ,
        'fatia 20 completa em %s (%d faltantes)'%(lang ,len (faltam )))
    for frag in ('生成新链接','举报','静音聊天',
    'Згенерувати нове посилання','Поскаржитися','Вимкнути звук чату',
    'Yeni bağlantı oluştur','Bildir','Sohbeti sessize al',
    'إنشاء رابط جديد','إبلاغ','كتم صوت المحادثة'):
        check (frag in tpl ,'frase da fatia 20 presente: %s'%frag [:28 ])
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
        print ('\nBeta 259 (i18n fatia 20): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 259 (i18n fatia 20): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
