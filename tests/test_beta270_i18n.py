"""Beta 270 (i18n): fatia 31 dos +4 idiomas -- dicionarios
inline restantes traduzidos nos 4 idiomas novos + guarda
nos dois acessos sem fallback.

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
e _bootMsg (268), 30 selos (269).
Nesta fatia: placeholders (14 textos), messages da senha
(invalid/valid), messages do vinculo Google, names das
pecas do tabuleiro acessivel, copy da bandeira do perfil
(5 chaves) e o botao de sair da analise ganharam zh/uk/tr/ar
de verdade. BUG corrigido (provado por inspecao + teste
estrutural): placeholders[currentLanguage] e
messages[currentLanguage] da senha eram acessados sem
fallback — em zh/uk/tr/ar davam undefined e quebravam
(setLanguage no walker / feedback de senha). Correcao:
traducoes reais nos +4 + guarda `|| placeholders.en` /
`|| messages.en` (mesmo padrao da Beta 244). Fallback PT
dos 7 idiomas e frases dinamicas seguem no item 500#497,
sem fingir completo.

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
    # Fatia 31a: placeholders completos nos +4 (14 textos) + guarda.
    bloco_ph =bloco_ate (tpl ,'const placeholders = {',
    'const localizedPlaceholders')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \[(.+?)\](?:,|  //)"%lang ,bloco_ph )
        check (m is not None ,'placeholders %s presente'%lang )
        if not m :
            continue 
        itens =re .findall (r"'((?:[^'\\]|\\.)*)'",m .group (1 ))
        check (len (itens )==14 and all (x .strip ()for x in itens ),
        'placeholders %s: 14 textos preenchidos'%lang )
    for frag in ("'唯一用户名'","'Унікальне ім’я користувача'",
    "'Benzersiz kullanıcı adı'","'اسم مستخدم فريد'",
    "'输入消息...'","'Напишіть повідомлення...'",
    "'Mesaj yazın...'","'اكتب رسالة...'"):
        check (frag in bloco_ph ,'placeholders fatia 31 presente: %s'%frag [:22 ])
    check ('placeholders[currentLanguage] || placeholders.en'in tpl ,
    'guarda de placeholders (bug undefined corrigido)')
    # Fatia 31b: messages da senha completos nos +4 + guarda.
    bloco_senha =bloco_ate (tpl ,'const messages = {','const valid =')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \{invalid: '((?:[^'\\]|\\.)*)', "
        r"valid: '((?:[^'\\]|\\.)*)'\}"%lang ,bloco_senha )
        check (m is not None and m .group (1 ).strip ()and m .group (2 ).strip (),
        'senha %s: invalid/valid preenchidos'%lang )
    check ("(messages[currentLanguage] || messages.en)[valid ? 'valid' : 'invalid']"in tpl ,
    'guarda das messages da senha (bug undefined corrigido)')
    # Fatia 31c: messages do vinculo Google nos +4.
    bloco_g =bloco_ate (tpl ,"const messages = {\n                pt: 'Para jogar online, você precisa vincular",
    'uiConfirm(messages[currentLanguage]')  # re-travado ciclo 3: texto/uiConfirm atuais
    for frag in ("zh: '要在线对弈","uk: 'Щоб грати онлайн",
    "tr: 'Çevrimiçi oynamak için","ar: 'للعب عبر الإنترنت"):
        check (frag in bloco_g ,'google-link fatia 31 presente: %s'%frag [:22 ])
        # Fatia 31d: names das pecas (tabuleiro acessivel) nos +4.
    bloco_pn =bloco_ate (tpl ,"const squarePieceNames = {\n                pt: { p: 'peão'",# Beta 276 (fatia 37): mapa renomeado p/ ganhar fallback PT
    'function announceBoard')
    for frag in ("zh: { p: '兵'","uk: { p: 'пішак'","tr: { p: 'piyon'",
    "ar: { p: 'بيدق'"):
        check (frag in bloco_pn ,'pecas fatia 31 presente: %s'%frag [:22 ])
        # Fatia 31e: copy da bandeira do perfil (5 chaves) nos +4.
    bloco_copy =bloco_ate (tpl ,'const copy = {','const messages = Object.assign')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r"(?m)^\s*%s: \{\n\s*label: '((?:[^'\\]|\\.)*)',"%lang ,
        bloco_copy )
        check (m is not None and bool (m .group (1 ).strip ()),
        'copy %s presente'%lang )
        for chave in ('refresh','linked','unlinked','note'):
            mm =re .search (r"%s: '((?:[^'\\]|\\.)*)'"%chave ,
            bloco_copy [m .start ():]if m else '')
            check (mm is not None and bool (mm .group (1 ).strip ()),
            'copy %s.%s preenchido'%(lang ,chave ))
            # Fatia 31f: botao sair da analise nos +4.
    for frag in ("zh:'✕ 退出复盘'","uk:'✕ Вийти з розбору'",
    "tr:'✕ İncelemeden çık'","ar:'✕ خروج من المراجعة'"):
        check (frag in tpl ,'sair da analise fatia 31 presente: %s'%frag [:22 ])
        # Fatia 30 segue completa (regressao): selos nos +4.
    bloco_selo =bloco_ate (tpl ,'function localizeSealDescription',
    'function switchAuthMode()')
    for frag in ("zh:'击败'","uk:'переміг'","tr:'yendi'","ar:'هزم'"):
        check (frag in bloco_selo ,'selos fatia 30 presente: %s'%frag [:22 ])
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 270 (i18n fatia 31): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 270 (i18n fatia 31): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
