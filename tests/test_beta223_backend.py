"""Beta 223 (backend/infra) — MELHORIAS_500 #93, #95 e #414 fechados.

- #93: imagem base do Dockerfile pinada pelo digest do manifest
  list de python:3.14-slim-bookworm (conferido no Docker Hub em
  2026-12-12), em vez da tag movel sozinha.
- #95/#414: toda action dos workflows pinada pelo SHA do commit
  da tag (conferido via git ls-remote em 2026-12-12), com a
  versao legivel em comentario; permissions restrito ja existia
  (Beta 134) e o Dependabot de github-actions/docker (semanal)
  propoe SHA/digest novos.
- Versao beta226 consistente em config, service worker e
  template (padrao das rodadas anteriores).

DATABASE_PATH=<descartavel> python3 tests/test_beta226_backend.py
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
sys .path .insert (0 ,ROOT )
errors =[]


def check (cond ,label ):
    print (('ok   'if cond else 'FALHA'),label )
    if cond :
        return 
    errors .append (label )


def read (*parts ):
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as f :
        return f .read ()


        # --- #93: digest da imagem base --------------------------------------
docker =read ('Dockerfile')
check (re .search (
r'FROM python:3\.14-slim-bookworm@sha256:[0-9a-f]{64}\b',docker )
is not None ,
'imagem base pinada por digest sha256')
check ('FROM python:3.14-slim-bookworm\n'not in docker ,
'sem FROM so com a tag movel')
check ('test -x /usr/games/stockfish'in docker ,
'garantia do stockfish do apt mantida (test -x)')

# --- #95/#414: actions pinadas por SHA --------------------------------
for wf in ('deploy.yml','codeql.yml'):
    text =read ('.github','workflows',wf )
    uses =re .findall (r'uses:\s*(\S+)',text )
    check (bool (uses ),'%s declara actions (%d)'%(wf ,len (uses )))
    for use in uses :
        check (re .search (r'@[0-9a-f]{40}\b',use )is not None ,
        '%s pinada por SHA: %s'%(wf ,use ))
    check (re .search (r'uses:\s*\S+@(v\d+)\b',text )is None ,
    '%s sem tag movel de action'%wf )

    # --- versao beta226 consistente ----------------------------------------
config =read ('core','config.py')
check (f"APP_VERSION = '{APP_VERSION}'"in config ,
'APP_VERSION beta226 no config')
sw =read ('static','sw.js')
check (f'capybara-beta-shell-{SW_V}'in sw and f'?v={ASSET_V}'in sw ,
'SW v226 + precache beta226')
tpl =read ('templates','index.html','index.html')
check (f'?v={ASSET_V}'in tpl and '?v=beta222'not in tpl ,
'template so com assets beta226')

if errors :
    print ('\n%d verificacao(oes) falharam'%len (errors ))
    sys .exit (1 )
print ('\nbackend Beta 223 ok')
