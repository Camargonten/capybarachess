"""Beta 232 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 3 do Modo Kids — xeque simples e xeque-mate simples viram
fases jogáveis no mapa (na Beta 231 o mapa terminava no rei).
Na fase de xeque, a dama ataca o rei preto de longe (nunca o
captura); na de mate, a dama pousa em b7# com o rei branco
fechando o canto. Xeque e mate provados com python-chess.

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

# --- As oito fases jogáveis, na ordem do mapa ---
for lesson_id in ('pawn','knight','rook','bishop','queen','king','check','mate'):
    check (f"id: '{lesson_id }'"in kids ,f'lição Kids {lesson_id }')
check ('SOON'not in kids ,'sem bloco SOON no mapa do Kids')
check ("at: [3, 0], sweets: [[3, 4], [7, 4]], foes: [], kingAt: [4, 7], goalKind: 'check', par: 2"in kids ,
'xeque: dama em d1, doces em d5/h5, rei preto em e8')
check ("at: [1, 5], sweets: [], foes: [], kingAt: [0, 7], friendAt: [2, 6], goalSq: [1, 6], goalKind: 'mate', par: 1"in kids ,
'mate: dama em b6, rei preto em a8, rei branco em c7, casa b7')

# --- Guarda do rei e fim por objetivo na lógica do módulo ---
check ("if (k === state.kingKey || k === state.friendKey)"in kids ,
'guarda: rei preto/branco nunca é capturado')
check ("state.goalKind === 'mate' && k === state.goalKey"in kids ,
'mate: pousar na casa do mate termina a fase')
check ("state.goalKind === 'check' && state.kingKey"in kids ,
'xeque: atacar o rei da casa nova termina a fase')
check ("pieceImg('bK')"in kids and "pieceImg('wK')"in kids ,
'reis desenhados como cenário nas fases de xeque/mate')

# --- Caminhos legais e xeque/mate provados com python-chess ---
import chess # noqa: E402

def board_from (pieces ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    return board 

def play (pieces ,moves ):
    """Joga a cadeia com turno sempre das brancas; devolve o tabuleiro."""
    board =board_from (pieces )
    cur =moves [0 ]
    for dest in moves [1 :]:
        board .turn =chess .WHITE 
        move =chess .Move .from_uci (cur +dest )
        assert move in board .legal_moves ,f'{cur }->{dest } ilegal'
        board .push (move )
        cur =dest 
    return board 

    # Xeque: d1->d5 ainda sem xeque; d5->h5 dá xeque (não é mate).
b =play ({'d1':'wQ','e8':'bK'},['d1','d5'])
check (not b .is_check (),'xeque: dama em d5 ainda não ataca o rei')
b =play ({'d1':'wQ','e8':'bK'},['d1','d5','h5'])
check (b .is_check ()and not b .is_checkmate (),'xeque: dama em h5 ataca o rei (xeque, não mate)')
b =play ({'d1':'wQ','e8':'bK'},['d1','h5'])
check (b .is_check (),'xeque: atalho d1->h5 na diagonal também dá xeque')

# Mate: b6->b7 é xeque-mate de verdade (rei branco em c7 fecha o canto).
b =play ({'b6':'wQ','c7':'wK','a8':'bK'},['b6','b7'])
check (b .is_check ()and b .is_checkmate (),'mate: dama em b7 é xeque-mate')

# --- Textos das lições e mensagens nos 7 idiomas ---
for key in ('check','mate'):
    found =kids .count (f"{key }: {{ name:")
    check (found ==11 ,f'lição {key } traduzida nos 11 idiomas ({found })')# Beta 241: +zh/uk/tr/ar
check (kids .count ("checkMsg: '")==11 ,'mensagem de xeque nos 11 idiomas')# Beta 241
check (kids .count ("mateMsg: '")==11 ,'mensagem de mate nos 11 idiomas')# Beta 241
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
probe_path =os .path .join (ROOT ,'tests','_probe_learning232.js')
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
print ('Beta 232 (Modo Kids fatia 3: xeque e mate simples): tudo verde.')
