"""Beta 240 (i18n): fatia 1 dos +4 idiomas (zh-CN, uk, tr, ar).

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Esta fatia e infraestrutura: codigos zh/uk/tr/ar nos dois
seletores e nos dois menus, nomes nativos, localeTag do Intl,
aliases de languageText/tutorialLabels pelo ingles, fallback
para o ingles (registrado como faltante) nas frases sem
traducao, dir=rtl so para o arabe com o tabuleiro travado em
LTR, fallback en no Kids/ABC/Estudos e mapas de voz do Kids.
A traducao completa das frases existentes fica para as
proximas fatias (o fallback segue visivel no console).

DATABASE_PATH=<descartavel> python3 tests/test_beta240_i18n.py
"""
import os 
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


def main ():
    tpl =read ('templates','index.html','index.html')
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    for code ,nome in [('zh','中文（简体）'),('uk','Українська'),
    ('tr','Türkçe'),('ar','العربية')]:
        check ("%s: '%s'"%(code ,nome )in tpl ,
        'languageNames com %s (%s)'%(code ,nome ))
        check ('languageText.%s = { bots:'%code in tpl ,
        'languageText.%s com navegacao real (Beta 244 fatia 5)'%code )
        check ('%s: { of:'%code in tpl ,
        'tutorialLabels.%s real (Beta 244 fatia 5)'%code )
        check ('<option value="%s">'%code in tpl ,
        'seletor com option %s'%code )
        check (tpl .count ("setLanguage('%s')"%code )==2 ,
        'menus auth+lobby com botao %s (2x)'%code )
    for tag in ['zh-CN','uk-UA','tr-TR','ar-EG']:
        check ("'%s'"%tag in tpl ,'localeTag com %s'%tag )
    check ("zh: 'zh-CN'"in tpl and "ar: 'ar-EG'"in tpl ,
    'localeTag mapeia zh/ar para BCP47')
    check ("featurePhrases.en?.[source]"in tpl 
    and "currentLanguage === 'zh'"in tpl ,
    'localize cai para o ingles nos +4 idiomas (fatia 1)')
    check (tpl .count ("['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']")==3 ,# Beta 293: +loader i18n
    'whitelist de boot (salvo + navegador) com os 11 idiomas')
    check ("document.documentElement.dir = currentLanguage === 'ar' ? 'rtl' : 'ltr';"in tpl ,
    'setLanguage liga RTL so no arabe')
    check ("mainBoard.style.direction = 'ltr'"in tpl ,
    'tabuleiro travado em LTR no RTL')
    check ('<option value="zh">ZH</option>'in tpl 
    and '<option value="ar">AR</option>'in tpl ,
    'seletor curto do lobby com ZH/AR')
    # Kids/ABC/Estudos: idioma novo sem texto cai para o ingles.
    trecho_novo ="l === 'zh' || l === 'uk' || l === 'tr' || l === 'ar' ? 'en' : 'pt'"
    check (trecho_novo not in kids ,'Kids traduzido nos +4 idiomas (Beta 241 fatia 2)')
    check (trecho_novo not in abc ,'ABC traduzido nos +4 idiomas (Beta 242 fatia 3)')
    check (studies .count ("lg === 'zh' || lg === 'uk' || lg === 'tr' || lg === 'ar' ? 'en' : 'pt'")==0 ,
    'Estudos (texto/promocao/gambito) traduzido nos +4 idiomas (Beta 243 fatia 4)')
    for tag in ['zh-CN','uk-UA','tr-TR','ar-EG']:
        check ("'%s'"%tag in kids ,'Kids SPEECH_LANGS com %s'%tag )
    check ('zh: 0.95'in kids and 'ar: 0.95'in kids ,
    'Kids SPEECH_RATES com zh/ar')
    # Nada de texto novo quebrado nem regressao no CSS do toast.
    for nome ,txt in [('template',tpl ),('kids',kids ),
    ('abc',abc ),('studies',studies )]:
        check ('\ufffd'not in txt ,'sem U+FFFD no %s'%nome )
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 240 (i18n fatia 1): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 240 (i18n fatia 1): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
