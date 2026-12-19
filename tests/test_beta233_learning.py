"""Beta 233 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 2 do ABC do Xadrez — roque, en passant e promoção do
peão viram capítulos jogáveis (na Beta 230 estavam na lista
"em breve"). Roque move rei e torre; en passant tira o peão
capturado do tabuleiro; promoção troca o peão por dama no
demo e no exercício concluído. Os três lances provados legais
com python-chess antes de entrar. Correção junto: ao concluir
um capítulo, a peça não fica mais duplicada (origem apagada).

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
abc =read ('static','capybara-abc.js')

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

# --- Os três capítulos novos, na ordem do curso ---
for chapter_id in ('castling','enpassant','promotion'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ("pieces: { e1: 'wK', h1: 'wR', e8: 'bK' }, from: 'e1', targets: ['g1'], rookFrom: 'h1', rookTo: 'f1'"in abc ,
'roque: rei em e1, torre em h1, destino g1 (torre para f1)')
check ("pieces: { e5: 'wP', d5: 'bP', e1: 'wK', e8: 'bK' }, from: 'e5', targets: ['d6'], epSq: 'd5'"in abc ,
'en passant: peão em e5, peão preto que avançou em d5, destino d6')
check ("pieces: { e7: 'wP', a1: 'wK', h8: 'bK' }, from: 'e7', targets: ['e8'], promoteTo: 'wQ'"in abc ,
'promoção: peão em e7 promovendo a dama em e8')
check ('Roque · En passant · Promoção'not in abc and 'Castling · En passant'not in abc ,
'roque/en passant/promotion fora da lista em breve')
check ('Valor das peças e trocas'in abc ,'lista em breve mantém os capítulos restantes')

# --- Lógica do lance especial no módulo ---
check ('if (ch.rookFrom || ch.epSq) opts.targets[currentTarget()] = true;'in abc ,# Beta 292 multi-passo
'casa do roque/en passant aparece como alvo ao selecionar')
check ('if (ch.promoteTo) pieces[stepSq] = ch.promoteTo;'in abc ,
'demo: peão promovido vira dama no último passo')
check ('delete pieces[ch.from];'in abc ,
'concluído: peça sai da origem (sem duplicar no tabuleiro)')
check ('if (ch.promoteTo) pieces[steps[steps.length - 1]] = ch.promoteTo;'in abc ,# Beta 292
'concluído: promoção pousa como a peça promovida')

# --- Lances legais provados com python-chess ---
import chess # noqa: E402

def board_from (pieces ,castling =None ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    if castling :
        board .set_castling_fen (castling )
    board .turn =chess .WHITE 
    return board 

    # Roque pequeno: e1g1 legal com direitos KQkq; torre vai para f1.
b =board_from ({'e1':'wK','h1':'wR','e8':'bK'},castling ='KQkq')
move =chess .Move .from_uci ('e1g1')
check (move in b .legal_moves and b .is_castling (move ),'roque: e1g1 é roque legal')
b .push (move )
check (str (b .piece_at (chess .G1 ))=='K'and str (b .piece_at (chess .F1 ))=='R'
and b .piece_at (chess .E1 )is None and b .piece_at (chess .H1 )is None ,
'roque: rei em g1, torre em f1, e1/h1 vazias')

# En passant: preto joga d7d5 (duas casas); e5d6 legal e tira d5.
b =board_from ({'e5':'wP','d7':'bP','e1':'wK','e8':'bK'})
b .turn =chess .BLACK 
b .push (chess .Move .from_uci ('d7d5'))
b .turn =chess .WHITE 
move =chess .Move .from_uci ('e5d6')
check (move in b .legal_moves and b .is_en_passant (move ),'en passant: e5d6 legal logo após d7d5')
b .push (move )
check (str (b .piece_at (chess .D6 ))=='P'and b .piece_at (chess .D5 )is None ,
'en passant: peão em d6 e casa d5 vazia')

# Promoção: e7e8q legal e a casa fica com uma dama.
b =board_from ({'e7':'wP','a1':'wK','h8':'bK'})
move =chess .Move .from_uci ('e7e8q')
check (move in b .legal_moves and move .promotion ==chess .QUEEN ,'promoção: e7e8q legal')
b .push (move )
check (str (b .piece_at (chess .E8 ))=='Q','promoção: dama branca em e8')

# --- Textos dos três capítulos nos 7 idiomas ---
for key in ('castling','enpassant','promotion'):
    found =abc .count (f"{key }: {{ title:")
    check (found ==11 ,f'capítulo {key } traduzido nos 11 idiomas ({found })')
langs =set (re .findall (r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",abc ,re .M ))
check (langs =={'pt','en','es','fr','ru','de','hi',
'zh','uk','tr','ar'},
f'ABC: textos nos 11 idiomas ({sorted (langs )})')

# --- Segurança e regras simples intactas ---
check ('http://'not in abc and 'https://'not in abc ,'ABC sem links externos')
check ('function legalTargets'in abc ,'regras simples de movimento presentes')
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (abc ),'ABC sem emojis')

# --- Node: o módulo carrega e expõe a API ---
node_probe =r'''
global.window = global;
global.document = { getElementById: () => null, createElement: () => ({}) };
require(ROOT_PLACEHOLDER + '/static/capybara-abc.js');
const ok = window.CapybaraAbc
  && typeof window.CapybaraAbc.open === 'function'
  && typeof window.CapybaraAbc.pause === 'function'
  && typeof window.CapybaraAbc.refreshLanguage === 'function';
console.log(ok ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning233.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo ABC carrega no Node com a API completa')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 233 (ABC fatia 2: roque, en passant e promoção): tudo verde.')
