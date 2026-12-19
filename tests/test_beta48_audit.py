"""Beta 48: revisão contínua — poll do primeiro lance unificado com o poll
principal do PvP, alertas de partida traduzidos nos 7 idiomas (aviso de lance
ilegal/premove, voltar lance, empate e desistência), glifos decorativos fora
dos botões de Estudos e versão beta48 nos assets.

Teste só de leitura (sem banco):
    python3 tests/test_beta48_audit.py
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
studies_js =read ('static','capybara-studies.js')

# Aviso de lance ilegal traduz por dentro: todos os chamadores passam a valer
# nos 7 idiomas sem precisar embrulhar cada chamada.
check ("msg = localizeStaticPhrase(String(msg ?? ''));"in html ,
'showIllegalWarning traduz a mensagem por dentro')

# Alertas de conexão das ações de partida embrulhados em localizeStaticPhrase.
for phrase in ['Erro de conexão ao voltar lance.','Erro de conexão ao reivindicar empate.',
'Erro de conexão ao propor empate.','Erro de conexão ao desistir.']:
    check (f"localizeStaticPhrase('{phrase }')"in html ,'alerta traduzido: '+phrase )
check ("alert(localizeStaticPhrase(data.error || 'Não foi possível voltar o lance.'))"in html ,
'erro do servidor ao voltar lance traduzido')

# As 16 frases novas existem nos 6 blocos de featurePhrases (en/es/fr/ru/de/hi):
# a chave em português aparece uma vez por idioma.
feature_region =html .split ('const featurePhrases = {',1 )[1 ].split ('function localizeStaticPhrase',1 )[0 ]
for phrase in ['Lance ilegal!','Pré-lance inválido para essa peça.',
'Lance rejeitado pelo servidor.','Pedido recusado.',
'Pedido enviado ao adversário.','Empate ainda não reivindicável.',
'O Bot recusou a proposta de empate.','Proposta de empate enviada.',
'Não foi possível responder ao pedido.','Não foi possível voltar o lance.',
'Erro de conexão ao responder ao pedido.','Erro de conexão ao voltar lance.',
'Erro de conexão ao reivindicar empate.','Erro de conexão ao propor empate.',
'Erro de conexão ao desistir.','Não foi possível desistir da partida.']:
    check (feature_region .count (f"'{phrase }':")>=6 ,
    'frase nos 6 idiomas: '+phrase )

    # Poll do primeiro lance unificado: o poll principal (800 ms) atualiza o guarda
    # e o poll próprio (4 s) pula a busca enquanto o principal estiver ativo.
check ("if (state.status === 'active') applyFirstMoveState(state);"in html ,
'poll principal atualiza o guarda do primeiro lance')
check ('if (pvpPollInterval) return;'in html ,
'poll do primeiro lance pula a consulta duplicada')
check ('fetch(`/game/${encodeURIComponent(waitGameId)}/state?username=${encodeURIComponent(owner)}`)'in html ,  # Ciclo 16: poll de espera preso ao desafio/dono que criou
'poll principal usa encodeURIComponent no id')

# Estudos sem glifos decorativos de botão (texto limpo; símbolos de peça ficam).
for glyph in ['▶','☰','←']:
    check (glyph not in studies_js ,'sem glifo decorativo em Estudos: '+glyph )

    # Versão 48 nos três lugares.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check ('?v=beta58'not in html and f'?v={ASSET_V}'in html ,'assets na versão beta49')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta48 ok')
