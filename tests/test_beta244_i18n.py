"""Beta 244 (i18n): fatia 5 dos +4 idiomas — pagina principal.

Pedido de Gabriel em 2026-12-12 18:35: somar chines
simplificado, ucraniano, turco e arabe (RTL) aos 7 idiomas,
traduzindo o jogo inteiro em fatias, sem fingir completo.
Fatias: 1 infra (Beta 240), 2 Kids (241), 3 ABC (242),
4 Estudos (243). Nesta fatia, a pagina principal:

- BUG corrigido: updateAuthCopy lia allLabels[idioma] sem
  os +4 — labels undefined derrubava o setLanguage no meio
  ao trocar para zh/uk/tr/ar. allLabels ganha os 4 idiomas
  completos (tela de login) e a leitura tem guarda || en.
- tutorialLabels reais nos +4 (sem alias para o ingles).
- Rotulos de navegacao do languageText reais nos +4; os
  19 passos do tutorial seguem em ingles (fatia seguinte).
- Frases centrais da pagina (33 chaves: navegacao, lobby e
  botoes basicos) em additionalPagePhrases zh/uk/tr/ar.
  O restante da pagina segue no fallback en registrado.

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
    tpl =__import__ ('i18n_fonte').com_dicionarios (tpl )# Beta 293 (item 6): dicionarios em static/i18n/
    kids =read ('static','capybara-kids.js')
    abc =read ('static','capybara-abc.js')
    studies =read ('static','capybara-studies.js')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    # Bug da fatia 5: allLabels completo nos 11 idiomas + guarda.
    inicio =tpl .index ('const allLabels = {')
    trecho =tpl [inicio :tpl .index ('};',inicio )]
    for lang in ('pt','en','es','fr','ru','de','hi',
    'zh','uk','tr','ar'):
        check (re .search (r'\b%s: \{ submit:'%lang ,trecho )is not None ,
        'allLabels com %s (login completo)'%lang )
    check ('allLabels[currentLanguage] || allLabels.en'in tpl ,
    'updateAuthCopy com guarda (nunca quebra o setLanguage)')
    check ('allLabels[currentLanguage];'not in tpl ,
    'leitura sem guarda removida')
    # tutorialLabels reais nos +4, sem alias en.
    check ('tutorialLabels.zh = tutorialLabels.en'not in tpl ,
    'tutorialLabels sem alias en nos +4')
    for frag in ("next: '下一步'","next: 'Далі'",
    "next: 'İleri'","next: 'التالي'"):
        check (frag in tpl ,'tutorialLabels real presente: %s'%frag )
        # languageText: navegacao real nos +4; tutorial segue en.
    check ('languageText.zh = languageText.en'not in tpl 
    and 'languageText.uk = languageText.en'not in tpl 
    and 'languageText.tr = languageText.en'not in tpl 
    and 'languageText.ar = languageText.en'not in tpl ,
    'languageText sem alias en nos +4')
    # Beta 245: o tutorial dos +4 deixou de ser alias do ingles
    # (fatia 6); o frag do alias foi removido desta lista.
    for frag in ("bots: '机器人'","bots: 'Боти'",
    "bots: 'Botlar'","bots: 'البوتات'"):
        check (frag in tpl ,'languageText presente: %s'%frag )
        # Frases centrais nos +4: 33 chaves por idioma, placeholders iguais.
    inicio =tpl .index ('const additionalPagePhrases = {')
    fim =tpl .index ('const featurePhrases = {')
    seg =tpl [inicio :fim ]
    for lang in ('zh','uk','tr','ar'):
        bloco =seg [seg .index ('            %s: {'%lang ):]
        bloco =bloco [:bloco .index ('\n            }')]
        chaves =re .findall (r"^                '(.*?)': ",bloco ,re .M )# Beta 293: helper aspas simples
        check (len (chaves )==1592 ,# Ciclo 7: +1 frase multi-aba; Ciclo 6: +4 frases;  Ciclo 4: 1423+122+8+12+2+8 ciclo5 +3 capas ciclo5-final, sem duplicada
        'additionalPagePhrases %s: 1592 frases centrais (Ciclo 9: +3 nomes Sakura; Ciclo 8: +3 avisos Estudos +3 Junina) (%d)'
        %(lang ,len (chaves )))
    check ("'Tier Stockfish {level}/16': 'Stockfish 等级 {level}/16'"in seg ,
    'placeholder {level} preservado em zh')
    check ("'Tier Stockfish {level}/16': 'Рівень Stockfish {level}/16'"in seg ,
    'placeholder {level} preservado em uk')
    for frag in ('探索','准备开始','胜利！',
    'Готово до гри','Перемога!',
    'Oynamaya hazır','Zafer!',
    'جاهز للعب','فوز!'):
        check (frag in seg ,'frase nova presente: %s'%frag )
        # Kids/ABC/Estudos seguem completos nos +4 (regressao travada).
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
        print ('\nBeta 244 (i18n fatia 5): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 244 (i18n fatia 5): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
