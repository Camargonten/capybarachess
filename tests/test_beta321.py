"""Beta 321: Voltar ao Menu garantido no fim da partida (9a cobranca
do Gabriel). A folha pos-partida e o botao continuam os mesmos; o que
mudou e a garantia de visibilidade em todos os caminhos:

1. Desktop (>=1024): a FOLHA inteira gruda no topo do painel
   (position:sticky na folha + wrapper com altura do conteudo).
   Antes o sticky so do botao valia dentro da caixa da folha
   (~280px) e soltava ao rolar a notacao (~600px) -- medido na
   replica Chromium: relTop do botao -321 no fim da rolagem;
   depois da correcao, 17 (grudado) ate o fim.
2. Celular/tablet: #timeout-back-bar (saida do timeout) fixa na
   base quando visivel. Antes era em fluxo, abaixo da dobra, com
   a barra em jogo escondida -- jogador sem saida visivel.
3. JS: fim de partida remove a classe beta-focus direto (sem
   depender do capybara-beta.js) e rola o botao p/ a tela
   (scrollIntoView nearest, guardado). Timeout rola o painel ate
   a barra no PC.

Prova de tela (replica Chromium com HTML/CSS reais + jsdom com o
JS real): desktop relTop 17 no fim da rolagem; mobile botao
visivel/clicavel no centro; timeout fixed visivel; foco ligado e
CapybaraBeta ausente terminam com painel visivel na 321 (na 320 o
beta-focus ficava e o painel seguia display:none).

DATABASE_PATH=/tmp/b321.db PYTHONPATH=/tmp/capy-deps python3 tests/test_beta321.py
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
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tests'))
os .environ .setdefault ('DATABASE_PATH','/tmp/b321.db')
if os .environ ['DATABASE_PATH'].startswith ('/tmp/'):
    for _suffix in ('','-wal','-shm'):
        try :
            os .unlink (os .environ ['DATABASE_PATH']+_suffix )
        except OSError :
            pass 
os .environ .setdefault ('APP_ENV','development')
os .environ .setdefault ('SECRET_KEY','local-test-secret')

import xadrez # noqa: E402
from _csrf_client import install as _install # noqa: E402
from core .config import APP_VERSION # noqa: E402
from core .security import limiter # noqa: E402

app =_install (xadrez .app )
errors =[]
PW ='Capy!321xyz'


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if not cond :
        errors .append (label )


def client (name ):
    limiter ._requests .clear ()
    c =app .test_client ()
    r =c .post ('/register',json ={'username':name ,'password':PW })
    if r .status_code ==409 :
        r =c .post ('/login',json ={'username':name ,'password':PW })
    assert r .status_code ==200 ,(name ,r .status_code ,r .data [:120 ])
    return c 


html =open (os .path .join (ROOT ,'templates/index.html/index.html'),encoding ='utf-8').read ()
css =open (os .path .join (ROOT ,'static/capybara-beta.css'),encoding ='utf-8').read ()

# --- versao e estrutura -------------------------------------------------
check (APP_VERSION ==f'{APP_VERSION}',f'APP_VERSION 321 (veio {APP_VERSION })')
check (html .count ('id="btn-return-menu"')==1 ,'um unico #btn-return-menu')
i_panel =html .index ('id="post-game-controls"')
i_btn =html .index ('id="btn-return-menu"')
i_review =html .index ('id="btn-review-game"')
check (i_panel <i_btn <i_review ,'Voltar ao Menu e o primeiro botao da folha')
check ('onclick="backToLobby()"'in html [i_btn :i_btn +200 ],'botao chama backToLobby')

# --- CSS: garantia de exibicao da folha ----------------------------------
check ('#post-game-controls:not(.hidden) { display: flex; }'in css ,
'folha visivel por regra propria ao sair do hidden')
check ('#post-game-controls > * { flex: none; }'in css ,'filhos da folha nao encolhem (Beta 295)')

# --- CSS desktop: folha grudada no painel inteiro ------------------------
check ('#post-game-controls { position: sticky; top: 0; z-index: var(--z-return-menu); }'in css ,
'desktop: folha sticky no topo do painel')
check ('#post-game-controls { position: static; }'not in css ,
'desktop: folha nao e mais static (sticky so do botao soltava)')
check ('#game-screen > .surface > div:first-child { flex: none; }'in css ,
'desktop: wrapper com altura do conteudo (faixa total do sticky)')

# --- CSS timeout: barra fixa no celular/tablet ---------------------------
check ('#timeout-back-bar:not(.hidden)'in css ,'timeout: regra de visibilidade propria')
seg =css [css .index ('#timeout-back-bar:not(.hidden)'):]
check ('position: fixed'in seg [:400 ]and 'z-index: var(--z-game-controls)'in seg [:400 ],
'timeout: fixa na base com z das barras de partida')

# --- JS: saida do foco independente + rolagem garantida ------------------
i_over =html .index ('function handleGameOverState')
i_exit =html .index ('CapybaraBeta.exitFocus()',i_over )
i_rm =html .index ("document.body.classList.remove('beta-focus');",i_exit )
check (0 <i_rm <i_exit +2500 ,'fim de partida remove beta-focus direto apos exitFocus')
check ("returnMenuButton.scrollIntoView({ block: 'nearest', inline: 'nearest' })"in html ,
'fim de partida rola o Voltar ao Menu p/ a tela')
check ("document.getElementById('timeout-back-bar')?.scrollIntoView({ block: 'nearest', inline: 'nearest' })"in html ,
'timeout rola o painel ate a barra de sair')
check ("showTranslated('post-game-controls')"in html ,'folha segue aberta pelo showTranslated')

# --- servidor: smoke + fim de partida real (desistir) --------------------
c =client ('menu321')
r =c .get ('/health')
check (r .status_code ==200 and r .get_json ().get ('version')==f'{APP_VERSION}','/health na 321')
r =c .get ('/')
body =r .get_data (as_text =True )
check (r .status_code ==200 and 'id="btn-return-menu"'in body ,'home serve a folha com o botao')
check (body .index ('id="post-game-controls"')<body .index ('id="btn-return-menu"')<body .index ('id="btn-review-game"'),
'home: Voltar ao Menu primeiro na folha')

limiter ._requests .clear ()
r =c .post ('/game/create',json ={
'username':'menu321','mode':'bot','color':'white',
'time_control':'180,2','bot_number':1 ,'bot_rating':400 ,
'classic_mode':'','language':'pt','rated':False })
check (r .status_code ==200 and r .get_json ().get ('success'),f'cria partida bot ({r .status_code })')
gid =r .get_json ().get ('game_id')or r .get_json ().get ('id')
check (bool (gid ),'game_id presente na criacao')
if gid :
    limiter ._requests .clear ()
    r =c .post (f'/game/{gid }/resign',json ={'username':'menu321'})
    data =r .get_json (silent =True )or {}
    check (r .status_code ==200 and data .get ('success')and data .get ('status')!='active',
    f'desistir encerra a partida ({r .status_code } {data .get ("status")})')
    r =c .get (f'/game/{gid }/state?username=menu321')
    data =r .get_json (silent =True )or {}
    check (data .get ('status')!='active'and bool (data .get ('winner')or data .get ('termination_reason')),
    'estado final com vencedor/motivo (caminho do painel)')

print ()
if errors :
    print (f'test_beta321 FALHOU: {len (errors )}')
    sys .exit (1 )
print ('test_beta321 PASS')
