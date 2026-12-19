"""Beta 231 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 2 do Modo Kids — bispo, dama e rei viram fases jogáveis
(na Beta 230 eram "em breve" no mapa). Cada fase nova coleta
doces no caminho da peça e captura a pecinha aprendendo captura;
todos os caminhos são provados legais com python-chess.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_learning.py
"""
import os 
import re 
import subprocess 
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
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


tpl =read ('templates','index.html','index.html')
kids =read ('static','capybara-kids.js')

# --- Versão consistente (config, SW, template) ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW shell-v296')
check (f'capybara-kids.js?v={ASSET_V}'in tpl and f'capybara-abc.js?v={ASSET_V}'in tpl ,
'loaders Kids/ABC versionados beta253')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- As seis fases jogáveis, sem bloco "em breve" ---
for lesson_id in ('pawn','knight','rook','bishop','queen','king'):
    check (f"id: '{lesson_id }'"in kids ,f'lição Kids {lesson_id }')
check ('SOON'not in kids ,'sem bloco SOON no mapa do Kids')
check ("at: [2, 0], sweets: [[4, 2], [6, 4], [7, 5]], foes: [[1, 1]]"in kids ,
'bispo: doces na diagonal e pecinha em b2')
check ("at: [3, 0], sweets: [[3, 4], [7, 4], [7, 0]], foes: [[5, 2]]"in kids ,
'dama: doces em d5/h5/h1 e pecinha em f3')
check ("at: [4, 0], sweets: [[4, 1], [5, 2], [6, 3]], foes: [[4, 2]]"in kids ,
'rei: doces passo a passo e pecinha em e3')

# --- Caminhos legais provados com python-chess (turno sempre das
# brancas, como no tabuleiro kids) ---
import chess # noqa: E402

def board_from (pieces ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    return board 

def chain_legal (pieces ,moves ):
    board =board_from (pieces )
    cur =moves [0 ]
    for dest in moves [1 :]:
        board .turn =chess .WHITE 
        move =chess .Move .from_uci (cur +dest )
        if move not in board .legal_moves :
            return False 
        board .push (move )
        cur =dest 
    return True 

check (chain_legal ({'c1':'wB','b2':'bP'},['c1','e3','g5','h6']),
'bispo: c1->e3->g5->h6 coleta os doces na diagonal')
check (chain_legal ({'c1':'wB','b2':'bP'},['c1','b2']),
'bispo: c1xb2 captura a pecinha')
check (chain_legal ({'d1':'wQ','f3':'bP'},['d1','d5','h5','h1']),
'dama: d1->d5->h5->h1 coleta os doces')
check (chain_legal ({'d1':'wQ','f3':'bP'},['d1','f3']),
'dama: d1xf3 captura a pecinha')
check (chain_legal ({'e1':'wK','e3':'bP'},['e1','e2','e3','f3','g4']),
'rei: e1->e2->e3(captura)->f3->g4 passo a passo')

# --- Textos das lições novas nos 7 idiomas ---
for key in ('bishop','queen','king'):
    found =kids .count (f"{key }: {{ name:")
    check (found ==11 ,f'lição {key } traduzida nos 11 idiomas ({found })')# Beta 241: +zh/uk/tr/ar
langs =set (re .findall (r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",kids ,re .M ))
check (langs =={'pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'},
f'Kids: textos nos 11 idiomas ({sorted (langs )})')# Beta 241

# --- Segurança infantil e regras simples intactas ---
check ('http://'not in kids and 'https://'not in kids ,'Kids sem links externos')
check ('function legalTargets'in kids ,'regras simples de movimento presentes')
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (kids ),'Kids sem emojis')

# --- Node: o módulo carrega e expõe a API ---
node_probe =r'''
global.window = global;
global.document = { getElementById: () => null, createElement: () => ({}) };
require(ROOT_PLACEHOLDER + '/static/capybara-kids.js');
const ok = window.CapybaraKids
  && typeof window.CapybaraKids.open === 'function'
  && typeof window.CapybaraKids.pause === 'function'
  && typeof window.CapybaraKids.refreshLanguage === 'function';
console.log(ok ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning231.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo Kids carrega no Node com a API completa')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 231 (Modo Kids fatia 2: bispo, dama e rei): tudo verde.')
