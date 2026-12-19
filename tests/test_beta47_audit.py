"""Beta 47: revisão contínua — alertas traduzidos, poll PvP sem duplicar
consulta e janela de presença maior que o ping.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta47.db python3 tests/test_beta47_audit.py
"""
import os 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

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
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6)
beta_js =read ('static','capybara-beta.js')
social_py =read ('blueprints','social.py')

# Alertas de voltar-lance/empate traduzidos nos 7 idiomas e usados via localize.
for phrase in ['Aguardando…','Lance desfeito.',
'O adversário aceitou: lance desfeito.',
'Você aceitou: lance desfeito.',
'O adversário recusou voltar o lance.',
'O adversário recusou o empate.',
'Seu adversário propôs empate. Aceite ou recuse logo abaixo do tabuleiro.']:
    check (f"'{phrase }': ["in html ,'frase nos dicionários en/es/fr: '+phrase )
    check (f"localizeStaticPhrase('{phrase }')"in html or f"? '{phrase }'"in html or f": '{phrase }')"in html ,
    'frase traduzida na tela: '+phrase )
for lang_word in ['Ожидание…','Warten…','प्रतीक्षा…','Ход отменён.','Zug zurückgenommen.']:
    check (lang_word in html ,'tradução ru/de/hi presente: '+lang_word )

    # Poll PvP: o tick de 2 s não busca o mesmo /state enquanto o poll de 800 ms roda,
    # e todo clearInterval do poll principal zera a variável (menos o do início, que
    # é substituído na linha seguinte).
check ('if (pvpPollInterval) return;'in html ,'tickTakeback pula consulta duplicada')
check ('renderTakebackUi(state);'in html and 'renderDrawUi(state);'in html ,
'poll principal atualiza voltar-lance/empate')
total_clears =html .count ('clearInterval(pvpPollInterval)')
nulled =html .count ('clearInterval(pvpPollInterval); pvpPollInterval = null;')
check (nulled >=total_clears -1 ,f'pvpPollInterval zerado ao parar ({nulled }/{total_clears })')

# Notificações: varredura de expirados com throttle de 60 s (não abre
# transação de escrita em toda consulta do cliente).
check ('_last_notification_sweep'in social_py and 'time.time() - _last_notification_sweep > EXPIRY_SWEEP_INTERVAL_SECONDS'in social_py ,# Beta 169: constante
'varredura de notificações com throttle de 60 s')

# Presença: janela de 90 s (dobro do ping de 45 s) em todas as consultas.
check ("'-45 seconds'"not in social_py ,'sem janela de presença de 45 s')
check (social_py .count ("'-{PRESENCE_ONLINE_WINDOW_SECONDS} seconds'")>=7 # Beta 169: constante nomeada
and 'PRESENCE_ONLINE_WINDOW_SECONDS = 90'in social_py ,
'janela de presença de 90 s nas consultas')

# Poll do primeiro lance também respeita a aba escondida.
check ('firstMoveGuardPolling || document.hidden'in html ,'primeiro lance não consulta com aba escondida')

# Timer morto da imersão removido (play() não tem mais efeito visual).
check ('setInterval(tick, 600)'not in beta_js ,'sem intervalo morto de 600 ms')

# Versão 47 nos três lugares.
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204 (atualizada na Beta 48)')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v63')
check ('?v=beta58'not in html and f'?v={ASSET_V}'in html ,'assets na versão beta49')

# Presença: quem pingou há 60 s continua online (antes piscava offline).
import xadrez # noqa: E402
from blueprints .social import is_user_online 
from core .db import get_db # noqa: E402

with get_db ()as conn :
    conn .execute ("INSERT OR IGNORE INTO users (username, password) VALUES (?, ?)",
    ('beta47presenca','x'))
    conn .execute ("DELETE FROM user_presence WHERE username = ?",('beta47presenca',))
    conn .execute ("""
        INSERT INTO user_presence (username, last_seen_at)
        VALUES (?, datetime('now', '-60 seconds'))
    """,('beta47presenca',))
    conn .commit ()
    check (is_user_online (conn ,'beta47presenca'),'online há 60 s continua online')

if errors :
    raise SystemExit (f'{len (errors )} falha(s): {errors }')
print ('beta47 ok')
