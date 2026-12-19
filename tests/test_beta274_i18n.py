"""Beta 274 (i18n): fatia 35 dos +4 idiomas -- guardas de
fallback nos acessos restantes de setLanguage.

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
e _bootMsg (268), 30 selos e verbo de vitoria (269),
31 dicionarios inline restantes (270), 32 senha/missoes/
conquistas (271), 33 guardas do tutorial (272),
34 letras V/E/D de clube (273).
Nesta fatia: os dois ultimos acessos sem guarda do
setLanguage ganharam fallback para o ingles —
languageText[currentLanguage] (o texto alimenta todos os
rotulos do menu via setLocalizedText; sem texto, text.bots
derrubaria a troca de idioma) e languageNames[currentLanguage]
nos dois seletores de idioma (sem nome, o botao mostraria
vazio). NAO e bug reproduzivel hoje: os 11 idiomas tem
texto e nome completos e o boot valida o idioma salvo — a
guarda e defesa, no mesmo padrao das fatias 31-33, para um
idioma futuro entrar sem texto/nome nunca derrubar a tela.
languageIndex segue em ingles por desenho nos +4 via
additionalPagePhrases (registrado, nao tocado). Fallback PT
dos 7 idiomas e frases dinamicas seguem no item 500#497,
sem fingir completo.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_i18n.py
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

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')
    # Fatia 35: guardas restantes do setLanguage.
    check ('const text = languageText[currentLanguage] || languageText.en;'in tpl ,
    'guarda languageText no setLanguage')
    check ("setPickerLabel('language-trigger', languageNames[currentLanguage] || 'English');"in tpl ,
    'guarda languageNames no seletor do lobby')
    check ("setPickerLabel('auth-language-trigger', languageNames[currentLanguage] || 'English');"in tpl ,
    'guarda languageNames no seletor do login')
    # Os 11 idiomas seguem completos (guarda e defesa, nao mascara falta).
    for frag ,label in (
    ("zh: '中文（简体）'",'nome zh presente'),
    ("uk: 'Українська'",'nome uk presente'),
    ("tr: 'Türkçe'",'nome tr presente'),
    ("ar: 'العربية'",'nome ar presente')):
        check (frag in tpl ,label )
    check (tpl .count ('languageText[currentLanguage];')==0 ,
    'nenhum acesso languageText sem guarda restou')
    check ('\ufffd'not in tpl ,'sem U+FFFD no template')
    regra_toast =('body.beta-focus #connection-toast { bottom: '
    'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')
    if errors :
        print ('\nBeta 274 (i18n fatia 35): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 274 (i18n fatia 35): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
