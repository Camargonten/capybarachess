"""Beta 256 (i18n): fatia 17 dos +4 idiomas — frases fora de qualquer dicionario.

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
15 frases fora de dicionario (254),
16 frases fora de dicionario (255). Nesta fatia, mais 40
frases literais usadas via localizeStaticPhrase/
translateFeaturePhrase que nao existiam em nenhum dicionario
zh/uk/tr/ar (desvincular Google, erros de conexao, clube
privado, foto grande, link copiado), total 1247 frases (Beta 292) por
idioma nos +4 em additionalPagePhrases. Recontagem pela
mesma extracao do teste de cobertura: restavam 65 frases
na base da Beta 255 — 40 traduzidas aqui, restam 25 fora de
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
        # As 40 chaves da fatia 17 existem nos 4 idiomas.
    novas =[
    "Motivo da denúncia (opcional):",
    "Máx. membros",
    "Nenhum aparelho conectado encontrado.",
    "Nenhum clube encontrado. Seja o primeiro a fundar um!",
    "Nenhum desafio aberto no momento.",
    "Nenhum jogador no ranking ainda.",
    "Nenhuma missão disponível.",
    "Não",
    "Não foi possível aceitar o desafio.",
    "Não foi possível apagar a mensagem.",
    "Não foi possível carregar os usuários bloqueados.",
    "Não foi possível denunciar a mensagem.",
    "Não foi possível detectar o país agora.",
    "Não foi possível editar a mensagem.",
    "Não foi possível entrar no desafio.",
    "Não foi possível responder ao pedido.",
    "Não foi possível validar o código no servidor.",
    "O pedido de revanche expirou. Você pode pedir de novo.",
    "Para excluir sua conta para sempre, digite seu nome de usuário:",
    "Partida recuperada do seu navegador.",
    "Pausar",
    "Pedido de {candidate} recusado.",
    "Posição inicial",
    "Presente enviado! Seu amigo receberá uma notificação para aceitar ou recusar.",
    "Presente para {recipient}. O destinatário precisa aceitar.",
    "Privacidade",
    "Qualquer Elo para baixo",
    "Rankeada",
    "Rating mínimo",
    "Recordes",
    "Recusar pedido de {name}",
    "Reproduzir",
    "Resgatada",
    "Restam {seconds} segundos no seu relógio.",
    "Revanche de {name}",
    "Rever partida contra {name}",
    "Rápida · 10+0",
    "Sair de todos",
    "Sair de todos os aparelhos?",
    "Sair para o menu? A partida continua e o relógio segue correndo. Para encerrar, use Desistir.",
    ]
    check (len (novas )==40 ,'fatia 17 com 40 chaves (%d)'%len (novas ))
    for lang in ('zh','uk','tr','ar'):
        faltam =[k for k in novas if k not in pares [lang ]]
        check (not faltam ,
        'fatia 17 completa em %s (%d faltantes)'%(lang ,len (faltam )))
        # Fragmentos reais da fatia 17.
    for frag in ('举报原因（可选','未找到俱乐部','无法接受挑战',
    'Причина скарги','Клубів не знайдено',
    'Не вдалося прийняти виклик',
    'Şikayet nedeni','Kulüp bulunamadı',
    'Meydan okuma kabul edilemedi',
    'سبب البلاغ','لم يتم العثور على أي نادٍ',
    'تعذر قبول التحدي'):
        check (frag in seg ,'frase da fatia 17 presente: %s'%frag [:28 ])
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
        print ('\nBeta 256 (i18n fatia 17): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 256 (i18n fatia 17): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
