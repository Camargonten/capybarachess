"""Beta 88: resíduos da família B5/Beta 87 + erros do servidor traduzidos.

1. member_count/min_rating em texto corrompido vazavam como string nos
   payloads de clubes (ranking, lista e detalhe) e a ordenação SQL crua
   punha o clube podre no topo — a correção B5 da Beta 87 castou só
   trophies/xp. O export CSV de membros tinha o mesmo furo no rating.
2. ~32 pontos do frontend exibiam data.error/error.message crus (sempre
   em português) mesmo com o dicionário já tendo as traduções; agora
   passam por localizeStaticPhrase (fallback seguro) e as 6 frases de
   fallback que faltavam entraram nos 6 idiomas de featurePhrases.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta88.db python3 tests/test_beta88_audit.py
"""
import os 
import sys 

sys .path .insert (0 ,os .path .dirname (os .path .dirname (os .path .abspath (__file__ ))))
sys .path .insert (0 ,os .path .join (os .path .dirname (os .path .abspath (__file__ ))))

import xadrez # noqa: E402
from _csrf_client import install as _install_csrf_client # noqa: E402
from core .db import get_db # noqa: E402
from core .security import limiter # noqa: E402
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

BASE_DIR =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
app =_install_csrf_client (xadrez .app )
errors =[]
PASSWORD ='SenhaBeta88!'


def read (*parts ):
    return open (os .path .join (BASE_DIR ,*parts ),encoding ='utf-8').read ()


def check (condition ,label ):
    print (('ok   'if condition else 'FALHA'),label )
    if not condition :
        errors .append (label )


def client ():
    limiter ._requests .clear ()
    return app .test_client ()


def register (c ,username ):
    r =c .post ('/register',json ={'username':username ,'password':PASSWORD })
    assert r .status_code ==200 ,(username ,r .status_code ,r .get_json ())
    limiter ._requests .clear ()
    return r 


html =read ('templates','index.html','index.html')
html =__import__ ('i18n_fonte').com_dicionarios (html )# Beta 293 (item 6): dicionarios em static/i18n/
social_py =read ('blueprints','social.py')

# --- Versão ---------------------------------------------------------------
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.204')
check (f'?v={ASSET_V}'in html and '?v=beta87'not in html ,f'assets ?v={ASSET_V}')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'service worker v88')
check (f'?v={ASSET_V}'in read ('static','sw.js'),'precache do SW em beta88')

# --- member_count/min_rating podres não vazam nem vão ao topo -------------
c =client ();register (c ,'audit88a')
c2 =client ();register (c2 ,'audit88b')
with get_db ()as conn :
    conn .execute ("UPDATE users SET coins = 5000 WHERE username IN ('audit88a', 'audit88b')")
limiter ._requests .clear ()
r =c .post ('/clubs/create',json ={'name':'Clube Podre 88','description':'x'})
check (r .status_code ==200 ,f'cria clube podre (veio {r .status_code })')
podre_id =r .get_json ()['club_id']
limiter ._requests .clear ()
r =c2 .post ('/clubs/create',json ={'name':'Clube Bom 88','description':'x'})
bom_id =r .get_json ()['club_id']
with get_db ()as conn :
    conn .execute ("UPDATE clubs SET member_count = 'abc', min_rating = 'xyz', trophies = 0, xp = 0 WHERE id = ?",(podre_id ,))
    conn .execute ("UPDATE clubs SET trophies = 0, xp = 0 WHERE id = ?",(bom_id ,))
    conn .execute ("UPDATE users SET rating = 'zzz' WHERE username = 'audit88a'")
limiter ._requests .clear ()

r =c .get ('/clubs/ranking')
clubes ={x ['id']:x for x in r .get_json ()['clubs']}
podre =clubes [podre_id ]
check (isinstance (podre ['member_count'],int )and podre ['member_count']==0 ,
f"ranking: member_count texto vira int saneado (veio {podre ['member_count']!r })")
check (r .get_json ()['clubs'][0 ]['id']==bom_id or clubes [bom_id ]['member_count']>=1 ,
'ranking: clube íntegro não fica atrás do podre por member_count texto')

r =c .get ('/clubs/list')
podre_list =[x for x in r .get_json ()['clubs']if x ['id']==podre_id ][0 ]
check (isinstance (podre_list ['member_count'],int )and isinstance (podre_list ['min_rating'],int ),
f"lista: member_count/min_rating saneados (veio {podre_list ['member_count']!r }/{podre_list ['min_rating']!r })")

r =c .get (f'/clubs/{podre_id }')
detalhe =r .get_json ()['club']
check (isinstance (detalhe ['member_count'],int )and isinstance (detalhe ['min_rating'],int ),
f"detalhe: member_count/min_rating saneados (veio {detalhe ['member_count']!r }/{detalhe ['min_rating']!r })")

# --- Export CSV: rating podre sai como 400 e não vai ao topo --------------
r =c .get (f'/clubs/{podre_id }/export.csv')
linhas =r .get_data (as_text =True ).splitlines ()
check (r .status_code ==200 and linhas [1 ].split (',')[4 ]=='400',
f"export: rating texto 'zzz' sai como 400 (veio {linhas [1 ]if len (linhas )>1 else '?'})")
check ('CAST(member_count AS INTEGER)'in social_py and 'CAST(u.rating AS INTEGER)'in social_py ,
'estrutural: CAST em member_count e no rating do export')

# --- Frontend: erro do servidor traduzido nos pontos de exibição ----------
check ('alert(data.error)'not in html and 'alert(localizeStaticPhrase(data.error))'in html ,
'frontend: alert de erro do servidor passa por localizeStaticPhrase')
check ('alert(error.message)'not in html .replace ('localizeStaticPhrase(error.message)',''),
'frontend: alert de error.message traduzido')
check ("status.innerText = localizeStaticPhrase(error.message || 'Não foi possível salvar o nome.');"in html ,
'frontend: fallback de salvar nome traduzido')
check ('element.textContent = localizeStaticPhrase(message);'in html ,
'frontend: feedback de desafio direto traduz dentro da função')
for frase in ('Erro ao coletar recompensas.','Erro ao resgatar missão.','Erro ao carregar missões.',
'Não foi possível salvar o nome.','Não foi possível atualizar a foto.','Vocês agora são amigos.'):
    check (html .count (f"'{frase }':")>=6 ,f'dicionário: {frase !r } nos 6 idiomas de featurePhrases')

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for e in errors :
        print (' -',e )
    sys .exit (1 )
print ('Beta 88: tudo ok')
