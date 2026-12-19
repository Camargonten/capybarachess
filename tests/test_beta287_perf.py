"""Beta 287 (500#470 fechado): translateStaticPage sem varredura do
documento inteiro nos fluxos frequentes.

Antes: (1) o TreeWalker visitava CADA no de texto do root e rejeitava
um a um os que estavam sob subarvore oculta/script/editavel — numa
tela grande oculta isso e uma visita por no; (2) a troca de idioma
(setLanguage) caia para `document.body` quando nenhuma das 6 telas
estava visivel, varrendo o documento inteiro.

Agora: (a) o walker expoe ELEMENT+TEXT e rejeita a subarvore na raiz
dela (oculta ou nao-traduzivel) — o TreeWalker nem desce nesses ramos;
a raiz em si nunca e rejeitada (area recem-exibida, Beta 116) e o cache
por pai segue como rede de seguranca no nivel do texto; (b) sem tela
visivel, setLanguage nao traduz nada (cada tela/modal traduz na
exibicao via showScreen/showTranslated/toggleTranslated); (c) o
overlay do presente, unico modal que abria sem traduzir (textos em PT
em qualquer idioma), agora traduz na abertura em playGiftReveal.

DATABASE_PATH=<descartavel> python3 tests/test_beta287_perf.py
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

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')

    # (a) Walker com poda por elemento.
    check ('NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT'in tpl ,
    'walker expoe ELEMENT+TEXT (poda por subarvore)')
    check ("if (node.classList && node.classList.contains('hidden')) return NodeFilter.FILTER_REJECT;"in tpl ,
    'elemento oculto rejeitado na raiz da subarvore')
    check ('if (node.nodeType !== 3) continue;'in tpl ,
    'loop traduz so nos de texto (elemento so poda)')
    check ('if (node === rootEl) return NodeFilter.FILTER_ACCEPT;'in tpl ,
    'raiz nunca rejeitada (area recem-exibida)')

    # (b) Sem fallback para o documento inteiro na troca de idioma.
    check ('translateStaticPage(visibleScreen || document.body)'not in tpl ,
    'sem fallback document.body no setLanguage')
    check ('if (visibleScreen) translateStaticPage(visibleScreen);'in tpl ,
    'troca de idioma traduz so a tela visivel')

    # (c) Presente traduz na abertura.
    m =re .search (r'function playGiftReveal\(\) \{(.*?)\n        \}',
    tpl ,re .S )
    check (bool (m ),'playGiftReveal encontrado')
    if m :
        check ('translateStaticPage(overlay)'in m .group (1 ),
        'playGiftReveal traduz o overlay ao abrir')

        # Regra CSS do toast em modo foco preservada (ZIP do Gabriel).
    regra_toast =('body.beta-focus #connection-toast { bottom: ')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')

    if errors :
        print (f'\n{len (errors )} FALHA(s)')
        return 1 
    print ('\nTudo ok (Beta 287, 500#470).')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
