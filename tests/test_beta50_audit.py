"""Beta 50: revisão contínua — partidas de amigos sem redesenho à toa nem
consulta com a aba escondida (trava em andamento + assinatura), ranking
online sem piscar "carregando" a cada 15 s, desafios diretos e chat de
amigo pausados com a aba escondida, título de conversa, aviso de desafio
direto e vínculo Google traduzidos nos 7 idiomas, glifo ▶ fora do botão
Rever, IDs de partida sempre com encodeURIComponent; versão beta50.

Teste só de leitura (sem banco):
    python3 tests/test_beta50_audit.py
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

# Frases novas da Beta 50 existem nos 6 blocos de featurePhrases.
NEW_PHRASES =[
'Conversa com {friend}',
'{name} ({id}) desafiou você para uma partida.',
'Google vinculado: {email}',
'Vincule o Google para entrar nesta conta em outros dispositivos.',
'Gerenciar conta Google',
'Carregando classificação online...',
'Falha na conexão com o servidor.',
]
feature_region =html .split ('const featurePhrases = {',1 )[1 ].split ('function localizeStaticPhrase',1 )[0 ]
for phrase in NEW_PHRASES :
    check (feature_region .count (f"'{phrase }':")>=6 ,'frase nos 6 idiomas: '+phrase [:45 ])

    # Pontos de uso traduzidos.
check ("translateFeaturePhrase('Conversa com {friend}', { friend: selectedFriend })"in html ,
'título da conversa traduzido')
check ("translateFeaturePhrase('{name} ({id}) desafiou você para uma partida.', { name: challenge.display_name, id: challenge.formatted_id })"in html ,
'aviso de desafio direto traduzido')
check ("translateFeaturePhrase('Google vinculado: {email}', { email: data.google_email })"in html ,
'status do vínculo Google traduzido')
check ("localizeStaticPhrase('Vincule o Google para entrar nesta conta em outros dispositivos.')"in html ,
'texto de vincular Google traduzido')
check ("setLocalizedText(document.getElementById('google-link-button'), data.google_linked ? 'Gerenciar conta Google' : 'Vincular conta Google')"in html ,# Beta 116 (F5)
'botão do vínculo Google traduzido')
check ("localizeStaticPhrase('Carregando classificação online...')"in html ,
'carregando do ranking traduzido')
check ("localizeStaticPhrase('Falha na conexão com o servidor.')"in html ,
'erro do ranking traduzido')

# Partidas de amigos: trava em andamento, guarda de aba escondida e assinatura.
check ('let friendGamesInFlight = null;'in html ,'partidas de amigos com trava em andamento')
check ('if (document.hidden) return Promise.resolve();'in html ,'partidas de amigos respeitam aba escondida')
check ("games.map(g => `${g.game_id}:${g.white_user}:${g.black_user}:${g.white_display_name || ''}:${g.black_display_name || ''}:${g.white_banner || ''}`)"in html ,# Beta 294 identidade
'partidas de amigos com assinatura da lista')
check ('if (!container.dataset.signature) {'in html ,'erro não apaga lista de partidas exibida')

# Ranking online: "carregando" só na primeira vez; erro não apaga a lista.
check ("if (!list.innerHTML.trim()) list.innerHTML ="in html ,'ranking só mostra carregando na primeira vez')
check ("if (!list.dataset.loaded\n                            && onlineMode ==="in html ,'ranking preserva lista em erro de atualização (Ciclo 4: so no modo atual)')
check ("list.dataset.loaded = '1';"in html ,'ranking marca lista carregada')

# Desafios diretos e chat de amigo pausados com a aba escondida.
check ('directChallengePolling || document.hidden'in html ,'desafios diretos respeitam aba escondida')
check ("if (!document.hidden && !document.getElementById('friends-screen')"in html ,
'chat de amigo respeita aba escondida')

# Sem glifo ▶ no botão de rever partida do histórico.
check ('>▶ Rever</button>'not in html ,'sem glifo ▶ no botão Rever')

# IDs de partida sempre codificados na URL.
check ('/game/${currentGameId}/'not in html ,'currentGameId sempre com encodeURIComponent')
check ('/game/${joinGid}/'not in html ,'joinGid sempre com encodeURIComponent')
check ('/game/${gid}/state'not in html ,'gid sempre com encodeURIComponent')

# Versão 50 nos três lugares.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check ('?v=beta58'not in html and f'?v={ASSET_V}'in html ,'assets na versão beta51')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta50 ok')
