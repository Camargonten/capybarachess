"""Beta 49: revisão contínua — alertas literais de conta, loja, clubes e
conexão embrulhados em localizeStaticPhrase e traduzidos nos 7 idiomas;
glifo ☰ fora dos botões de Estudos e da revisão (botão de opções em SVG);
relógio de Estudos não reancora com a aba escondida; versão beta49.

Teste só de leitura (sem banco):
    python3 tests/test_beta49_audit.py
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

# Frases novas da Beta 49 (a de revanche já existia nos dicionários).
NEW_PHRASES =[
'Menu','Informe seu nome de usuário e aceite os termos para criar a conta.',
'Não foi possível criar a conta.','Não foi possível entrar.',
'Conta reiniciada. Entre novamente para começar do zero.',
'Essa conta Google já está vinculada a outro jogador.',
'Esta conta de jogo já está vinculada a outro Google.',
'Erro ao comprar item.','Erro ao equipar item.',
'Este item é exclusivo de missão: complete a missão na aba Missões para desbloquear.',
'Não foi possível validar o código no servidor.',
'Erro ao criar partida.','Erro de conexão ao criar partida contra o bot.',
'Erro ao gerar desafio.','Erro de conexão ao gerar link de desafio.',
'Link copiado para a área de transferência!','Não foi possível entrar no desafio.',
'Falha ao conectar à partida do link.','Não foi possível carregar o perfil.',
'Não foi possível abrir a partida.','Erro ao avaliar a partida.',
'Dê um nome ao seu clube.','Erro de conexão ao criar clube.',
'Desafio criado no clube! Aguarde um membro aceitar.','Não foi possível aceitar o desafio.',
'Você saiu do clube.','{candidate} entrou no clube.','Pedido de {candidate} recusado.',
'E-mail oficial: camaleocamargo@gmail.com',
]
# Frases que já estavam nos dicionários (Beta 48) e só precisavam do embrulho.
WRAPPED_ONLY =['Erro de conexão ao responder ao pedido.','Não foi possível responder ao pedido.',
'Encerre ou saia da partida atual antes de aceitar a revanche.']

for phrase in NEW_PHRASES +WRAPPED_ONLY :
# 'Menu' é texto estático traduzido pelo walker via dicionário; {candidate}
# vai por translateFeaturePhrase. Os demais passam por localizeStaticPhrase.
    exempt =phrase in ('Menu','{candidate} entrou no clube.','Pedido de {candidate} recusado.')
    # Beta 88: os fallbacks de error.message agora vão por
    # localizeStaticPhrase(error.message || 'frase') — as duas formas valem.
    # Ciclo 4 (c): frases Google em mapa dentro de
    # localizeStaticPhrase({...}[googleError] || ...) tambem valem.
    check (exempt or f"localizeStaticPhrase('{phrase }')"in html or f"error.message || '{phrase }')"in html or f"data.error || '{phrase }')"in html
    or (f": '{phrase }',"in html and '}[googleError]'in html) ,# Beta 298: faixa do link
    'alerta traduzido: '+phrase [:45 ])

    # As frases novas existem nos 6 blocos de featurePhrases (en/es/fr/ru/de/hi).
feature_region =html .split ('const featurePhrases = {',1 )[1 ].split ('function localizeStaticPhrase',1 )[0 ]
for phrase in NEW_PHRASES +WRAPPED_ONLY :
    check (feature_region .count (f"'{phrase }':")>=6 ,'frase nos 6 idiomas: '+phrase [:45 ])

    # Nenhum alert('literal') sobrou sem embrulho (os de servidor, alert(data.error), ficam).
import re 
leftovers =[m .group (0 )for m in re .finditer (r"alert\('[^']*'",html )]
check (not leftovers ,'sem alert literal sem tradução'+(''if not leftovers else f': {leftovers [:3 ]}'))

# Interpolação do clube usa translateFeaturePhrase com {candidate}.
check ("translateFeaturePhrase('{candidate} entrou no clube.', { candidate })"in html ,
'clube: entrou usa translateFeaturePhrase')
check ("translateFeaturePhrase('Pedido de {candidate} recusado.', { candidate })"in html ,
'clube: recusado usa translateFeaturePhrase')

# Glifo ☰ fora dos botões: Estudos só com a palavra Menu; opções da revisão em SVG.
check ('>☰'not in html ,'sem glifo ☰ como conteúdo de botão')
check ('>Menu</button>'in html ,'botões de Estudos só com a palavra Menu')
check ('aria-label="Opções da avaliação"'in html and '<svg width="20" height="20" viewBox="0 0 24 24"'in html ,
'botão de opções da revisão em SVG com rótulo acessível')
check ('toque no botão de opções'in html ,'ajuda da revisão sem o glifo')

# Relógio de Estudos: aba escondida não reancora o temporizador.
check ('timerStartedAt && !document.hidden'in studies_js ,'relógio de Estudos respeita aba escondida')

# Versão 49 nos três lugares.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check ('?v=beta58'not in html and f'?v={ASSET_V}'in html ,'assets na versão beta49')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta49 ok')
