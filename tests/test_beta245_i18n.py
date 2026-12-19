"""Beta 245 (i18n): fatia 6 dos +4 idiomas — passos do tutorial.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243), 5 pagina principal (244). Nesta fatia:

- Os 19 passos do tutorial guiado (titulo + texto do guia
  Camargo) ganham traducao real em zh/uk/tr/ar em
  languageText; o alias `tutorial: languageText.en.tutorial`
  sai dos 4 idiomas.
- O restante da pagina segue no fallback en registrado
  (fatia 7).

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


def main ():
    tpl =read ('templates','index.html','index.html')
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # Sem alias do ingles: os 19 passos sao reais nos +4.
    check ('tutorial: languageText.en.tutorial'not in tpl ,
    'tutorial sem alias en nos +4')
    for lang in ('zh','uk','tr','ar'):
        m =re .search (r'languageText\.%s = \{[^}]*tutorial: \[(.*)\] \};'
        %lang ,tpl )
        check (m is not None ,'tutorial presente em %s'%lang )
        if m :
            passos =m .group (1 ).count ('], [')+1 
            check (passos ==6 ,
            'tutorial %s: 6 passos (%d)'%(lang ,passos ))# Ciclo 2: tutorial de 19 -> 6 passos
    # Ciclo 4: fragmentos dos 6 passos atuais (antes: tutorial de 19).
    for frag in ('欢迎来到 Capybara Chess','你的第一局：对战机器人',
    '设置用于照片、语言和无障碍',
    'Ласкаво просимо до Capybara Chess',
    'Перша партія: проти бота',
    'Налаштування для фото, мови й доступності',
    "Capybara Chess'e hoş geldin",
    'İlk oyunun: bir bota karşı',
    'fotoğraf, dil, erişilebilirlik için Ayarlar',
    'مرحبًا بك في Capybara Chess',
    'أول مباراة: ضد روبوت',
    'الإعدادات للصورة واللغة وإمكانية الوصول'):
        check (frag in tpl ,'passo do tutorial presente: %s'%frag [:32 ])
        # Passo final preserva a assinatura do guia nos 4 idiomas.
    for frag in ('祝对弈愉快！— Camargo','Гарних партій! — Камарго',
    'İyi oyunlar! — Camargo','مباريات سعيدة! — كامارغو'):
        check (frag in tpl ,'assinatura do guia presente: %s'%frag [:24 ])
        # Kids/ABC/Estudos/pagina seguem completos nos +4 (regressao).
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
        print ('\nBeta 245 (i18n fatia 6): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 245 (i18n fatia 6): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
