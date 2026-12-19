"""Beta 257 (i18n): fatia 18 dos +4 idiomas — ultimas frases fora de dicionario.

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
16 frases fora de dicionario (255),
17 frases fora de dicionario (256). Nesta fatia, as ultimas
25 frases literais usadas via localizeStaticPhrase/
translateFeaturePhrase que nao existiam em nenhum dicionario
zh/uk/tr/ar, traduzidas de verdade (clube, senha, selos,
tabuleiro acessivel, total de Camarcoins e troca de conta),
total 1247 frases (Beta 292) por idioma nos +4 em additionalPagePhrases.
Recontagem pela mesma extracao do teste de cobertura:
restavam 25 frases na base da Beta 256 — todas traduzidas
aqui, restam 0 frases literais fora de qualquer dicionario
nos +4; o fallback PT dos 7 idiomas e frases dinamicas
seguem registrados no item 500#497, sem fingir completo.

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
    # additionalPagePhrases: 887 chaves por idioma nos +4,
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
        # As 25 chaves da fatia 18 existem nos 4 idiomas.
    novas =[
    "{candidate} entrou no clube.",
    "{creator} criou um desafio no clube {club}.",
    "{low} até {high}",
    "{name} enviou {item}",
    "{name} enviou pedido",
    "{played} partidas · {wins} vitórias · {draws} empates · {losses} derrotas",
    "casa vazia",
    "editada",
    "qualquer Elo para cima",
    "restam {left}",
    "Seleção limpa",
    "Selo Oficial {seal}",
    "Selo Premium",
    "Sem descrição.",
    "Senha",
    "Seu desafio",
    "Seu Selo Ativo: {seal}",
    "Sim",
    "Tabuleiro de xadrez. Toque numa peça e depois na casa de destino, ou arraste a peça. Com o teclado, use as setas para mover o cursor, Enter ou Espaço para selecionar a casa e Esc para limpar a seleção.",
    "Toque rápido para mover. Toque longo não move a peça.",
    "Total: {itemPrice} do item + 50 de taxa = {total} Camarcoins.",
    "Transferir a liderança do clube para {username}? Você deixa de ser o líder e isso não pode ser desfeito por você.",
    "Último uso em {date}",
    "usou {used} · restam {left}",
    "Você trocou de conta: {from} para {to}",
    ]
    check (len (novas )==25 ,'fatia 18 com 25 chaves (%d)'%len (novas ))
    for lang in ('zh','uk','tr','ar'):
        faltam =[k for k in novas if k not in pares [lang ]]
        check (not faltam ,
        'fatia 18 completa em %s (%d faltantes)'%(lang ,len (faltam )))
        # Fragmentos reais da fatia 18.
    for frag in ('加入了俱乐部','密码','你已切换账号',
    'приєднався до клубу','Пароль',
    'Ви змінили обліковий запис',
    'kulübe katıldı','Şifre','Hesap değiştirildi',
    'انضم','كلمة المرور','بدّلت الحساب'):
        check (frag in seg ,'frase da fatia 18 presente: %s'%frag [:28 ])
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
        print ('\nBeta 257 (i18n fatia 18): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 257 (i18n fatia 18): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
