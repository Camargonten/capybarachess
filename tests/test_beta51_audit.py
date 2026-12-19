"""Beta 51: revisão contínua — ranking clássico e online com uma consulta
por vez (timer de 15 s + botão Atualizar não empilham em rede lenta), ranking
clássico sem rolar a tela a cada atualização e sem apagar a lista em erro,
busca da fila ranqueada pausada com a aba escondida, textos de perfil/
conta/missões e do botão de copiar traduzidos nos 7 idiomas; versão beta51.

Teste só de leitura (sem banco):
    python3 tests/test_beta51_audit.py
"""
import os 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
errors =[]


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def read (*parts ):
    with open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8')as handle :
        return handle .read ()


html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6): dicionarios em static/i18n/

# Ranking clássico: trava em andamento, sem rolagem automatica (Beta 289)
# e erro que preserva a lista já exibida.
check ('let classicRankingInFlight = null;'in html ,'ranking clássico com trava em andamento')
check ('if (classicRankingInFlight) return classicRankingInFlight;'in html ,
'ranking clássico não empilha consultas')
check ('let classicRankingLoadedMode = null;'in html ,'ranking clássico lembra o modo carregado')
check ('cached._owner === userData.username'in html
and 'classicRankingLoadedMode !== classicMode' in html ,# Ciclo 4: cache por conta
'ranking clássico detecta primeira carga do modo')
# Beta 289: carga assincrona nao rola a pagina sozinha (auditoria de
# rolagem pedida por Gabriel); a trava da primeira carga segue.
check ("classic-player-entry')?.scrollIntoView"not in html ,
'ranking clássico não rola a tela sozinho ao carregar')
check ("if (classicList && !classicList.innerHTML.trim())"in html ,
'erro do ranking clássico preserva a lista exibida')

# Ranking online: mesma trava de consulta única.
check ('let onlineRankingInFlight = null;'in html ,'ranking online com trava em andamento')
check ('if (onlineRankingInFlight) return onlineRankingInFlight;'in html ,
'ranking online não empilha consultas')

# Fila ranqueada: pausa com a aba escondida.
check ('if (document.hidden) return;'in html .split ('function pollRankedQueue()',1 )[1 ].split ('function leaveRankedQueue',1 )[0 ],
'busca da fila ranqueada respeita aba escondida')

# Botão de copiar link: texto restaurado traduzido e frase nos 6 idiomas.
check ("btn.innerText = localizeStaticPhrase('Copiar Link');"in html ,
'texto restaurado do botão de copiar traduzido')
check ("btn.innerText = 'Copiar Link';"not in html ,'sem texto literal em português no botão de copiar')
feature_region =html .split ('const featurePhrases = {',1 )[1 ].split ('function localizeStaticPhrase',1 )[0 ]
check (feature_region .count ("'Copiar Link':")>=6 ,'frase Copiar Link nos 6 idiomas')

# Textos de perfil/conta/missões traduzidos nos 6 idiomas e nos pontos de uso.
NEW_PHRASES_51 =[
'Bio atualizada.','Preparando foto…','Salvando foto…',
'Não foi possível salvar a bio.',
'1 de 3 confirmações: você perderá todos os dados de jogo permanentemente.',
'2ª confirmação: perder tudo',
'2 de 3 confirmações: não será possível recuperar seus itens, rating ou amizades.',
'3ª confirmação: reiniciar minha conta',
'3 de 3 confirmações: reiniciando sua conta...',
'Não foi possível reiniciar a conta.',
'1ª confirmação: quero continuar',
'Complete a missão','Coletando...','Resgatando...','Copiar',
]
for phrase in NEW_PHRASES_51 :
    check (feature_region .count (f"'{phrase }':")>=6 ,'frase nos 6 idiomas: '+phrase [:45 ])
for phrase in NEW_PHRASES_51 :
# Beta 88: fallback de error.message embrulhado junto (localizeStaticPhrase(error.message || 'frase')).
    check (f"localizeStaticPhrase('{phrase }')"in html or f"error.message || '{phrase }')"in html 
    or f"setLocalizedText(actionBtn, '{phrase }')"in html ,'uso traduzido: '+phrase [:45 ])# Beta 116 (F5)

    # Versão 51 nos três lugares.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check ('?v=beta58'not in html and f'?v={ASSET_V}'in html ,'assets na versão beta51')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta51 ok')
