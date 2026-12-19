"""Beta 255 (i18n): fatia 16 dos +4 idiomas — frases fora de qualquer dicionario.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal login/lobby (244),
6 tutorial guiado (245), 7 lider/clube, calibracao, partidas
ao vivo e desafio direto (246), 8 restante de featurePhrases
(247), 9 fila/ritmos/clube (248), 10 copiar/PGN/conta/perfil
(249), 11 restante de additionalPagePhrases (250), 12
primeiras 40 do pagePhrases (251), 13 restantes do
pagePhrases (252), 14 frases fora de dicionario (253),
15 frases fora de dicionario (254). Nesta fatia, mais 40
frases literais usadas via localizeStaticPhrase/
translateFeaturePhrase que nao existiam em nenhum dicionario
zh/uk/tr/ar (desvincular Google, erros de conexao, clube
privado, foto grande, link copiado), total 1247 frases (Beta 292) por
idioma nos +4 em additionalPagePhrases. Recontagem pela
mesma extracao do teste de cobertura: restavam 105 frases
na base da Beta 254 — 40 traduzidas aqui, restam 65 fora de
qualquer dicionario nos +4 e o fallback PT dos 7 idiomas,
registrados no item 500#497, sem fingir completo.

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


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # additionalPagePhrases: 516 chaves por idioma nos +4,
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
        # As 40 chaves da fatia 16 existem nos 4 idiomas.
    novas =[
    "Desvincular conta Google","Dias ativos",
    "Digite sua senha para desvincular o Google.",
    "Dê um nome ao seu clube.",
    "E-mail oficial: camaleocamargo@gmail.com",
    "Editar mensagem",
    "Encerre ou saia da partida atual antes de aceitar a revanche.",
    "Enviando pedido...",
    "Enviar {item} para {recipient} por {total} Camarcoins?",
    "Erro ao comprar item.","Erro ao criar partida.",
    "Erro ao equipar item.","Erro ao gerar desafio.",
    "Erro de conexão ao criar clube.",
    "Erro de conexão ao criar partida contra o bot.",
    "Erro de conexão ao detectar a bandeira.",
    "Erro de conexão ao gerar link de desafio.",
    "Erro de conexão ao reivindicar empate.",
    "Erro de conexão ao responder ao pedido.",
    "Erro de conexão ao responder o empate.",
    "Erro de conexão. Tente de novo.",
    "Escolha o ritmo do desafio:",
    "Essa conta Google já está vinculada a outro jogador.",
    "Esta conta de jogo já está vinculada a outro Google.",
    "Esta pessoa enviou um pedido. Veja as notificações.",
    "Estado da partida inválido. Sincronizando de novo...",
    "Este aparelho",
    "Este clube é privado. Digite a senha de acesso:",
    "Este item é exclusivo de missão: complete a missão na aba Missões para desbloquear.",
    "Este é o seu perfil.",
    "Falha ao conectar à partida do link.",
    "Faça seu primeiro lance ou a partida será abortada.",
    "Foto muito grande. Escolha uma imagem menor.",
    "IP mascarado: {ip}","Ilimitado",
    "Informe seu nome de usuário e aceite os termos para criar a conta.",
    "Link copiado para a área de transferência!",
    "Mensagem inválida.","Missão:",
    "Mostrar mais membros ({shown} de {total})",
    ]
    check (len (novas )==40 ,'fatia 16 com 40 chaves (%d)'%len (novas ))
    for lang in ('zh','uk','tr','ar'):
        faltam =[k for k in novas if k not in pares [lang ]]
        check (not faltam ,
        'fatia 16 completa em %s (%d faltantes)'%(lang ,len (faltam )))
        # Fragmentos reais da fatia 16.
    for frag in ('解绑 Google 账号','创建俱乐部时连接出错',
    '链接已复制到剪贴板',
    'Відв\'язати обліковий запис Google',
    'Помилка з\'єднання під час створення клубу',
    'Посилання скопійовано',
    'Google hesabının bağlantısını kes',
    'Kulüp oluşturulurken bağlantı hatası',
    'Bağlantı panoya kopyalandı',
    'إلغاء ربط حساب Google','خطأ في الاتصال أثناء إنشاء النادي',
    'تم نسخ الرابط إلى الحافظة'):
        check (frag in seg or frag .replace ("'","\\'")in seg ,# Beta 293: escape do helper
        'frase da fatia 16 presente: %s'%frag [:28 ])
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
        print ('\nBeta 255 (i18n fatia 16): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 255 (i18n fatia 16): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
