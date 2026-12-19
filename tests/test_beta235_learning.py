"""Beta 235 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 3 do ABC do Xadrez — valor das peças e trocas (capturar a
dama solta) e princípios de abertura (desenvolver o cavalo para
o centro) viram capítulos jogáveis. Junto, a narração do Modo
Kids melhora (pedido de Gabriel 2026-12-12 19:47): escolha da
melhor voz do aparelho por idioma (preferindo naturais/neurais),
ritmo por idioma e uma fala por frase com pausa na pontuação.
Sem rota nova e sem escrita no servidor, como nas fatias
anteriores.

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
kids =read ('static','capybara-kids.js')

# --- Versão consistente (config, SW, template) ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW shell-v296')
check (f'capybara-kids.js?v={ASSET_V}'in tpl and f'capybara-abc.js?v={ASSET_V}'in tpl ,
'loaders Kids/ABC versionados beta253')
check (read ('BETA_CHANGELOG.md').startswith (f'# Capybara Chess Beta {APP_VERSION}'),
'changelog abre na Beta 235')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Os dois capítulos novos, na ordem do curso ---
for chapter_id in ('values','openings'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ("pieces: { d1: 'wQ', d5: 'bQ', e1: 'wK', e8: 'bK' }, from: 'd1', targets: ['d5']"in abc ,
'valor: dama branca em d1 captura a dama preta solta em d5')
check ("pieces: { g1: 'wN', e1: 'wK', e8: 'bK', e7: 'bP' }, from: 'g1', targets: ['f3']"in abc ,
'abertura: cavalo em g1 desenvolve para f3')
check ('Valor das peças e trocas · Princípios de abertura'not in abc 
and 'Piece values and trades · Opening principles'not in abc ,
'valor/abertura fora da lista em breve')
check ('Notação · Relógio e etiqueta'not in abc ,'notação e relógio viraram capítulos jogáveis (curso completo)')# Beta 238  # Beta 237: mate do pastor/defesa/finais viraram capítulos  # Beta 236: garfo/cravada/espeto viraram capítulos

# --- Lances legais provados com python-chess ---
import chess # noqa: E402


def board_from (pieces ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    board .turn =chess .WHITE 
    return board 


    # Valor: Qxd5 legal, captura a dama (peça mais valiosa solta).
b =board_from ({'d1':'wQ','d5':'bQ','e1':'wK','e8':'bK'})
move =chess .Move .from_uci ('d1d5')
check (move in b .legal_moves and b .is_capture (move ),'valor: d1d5 é captura legal')
b .push (move )
check (str (b .piece_at (chess .D5 ))=='Q'and b .piece_at (chess .D1 )is None ,
'valor: dama branca fica em d5, d1 vazia')

# Abertura: Ng1-f3 legal (desenvolvimento clássico para o centro).
b =board_from ({'g1':'wN','e1':'wK','e8':'bK','e7':'bP'})
move =chess .Move .from_uci ('g1f3')
check (move in b .legal_moves ,'abertura: g1f3 é lance legal')
b .push (move )
check (str (b .piece_at (chess .F3 ))=='N'and b .piece_at (chess .G1 )is None ,
'abertura: cavalo em f3, g1 vazia')

# --- Textos dos dois capítulos nos 7 idiomas ---
for key in ('values','openings'):
    found =abc .count (f"{key }: {{ title:")
    check (found ==11 ,f'capítulo {key } traduzido nos 11 idiomas ({found })')
langs =set (re .findall (r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",abc ,re .M ))
check (langs =={'pt','en','es','fr','ru','de','hi',
'zh','uk','tr','ar'},
f'ABC: textos nos 11 idiomas ({sorted (langs )})')
check ('\ufffd'not in abc ,'ABC sem caractere de substituição nos textos')

# --- Narração do Kids: voz natural por idioma, ritmo, pausas ---
check ('function pickSpeechVoice(wanted)'in kids ,'Kids: escolha de melhor voz por idioma')
check ('natural|neural|premium|enhanced|google|microsoft'in kids ,
'Kids: prefere vozes naturais/neurais quando existirem')
check ('var SPEECH_RATES'in kids and 'hi: 0.88'in kids ,
'Kids: ritmo de fala por idioma')
check (r"match(/[^.!?]+[.!?]*\s*/g)"in kids ,
'Kids: uma fala por frase (pausa na pontuação)')
check ('window.speechSynthesis.cancel()'in kids ,
'Kids: fala anterior cancelada ao trocar de instrução')
check ('onvoiceschanged'in kids ,'Kids: lista de vozes aquecida uma vez')
check ("u.pitch = 1.0"in kids ,'Kids: tom neutro definido na fala')

# --- Segurança e regras simples intactas ---
check ('http://'not in abc and 'https://'not in abc ,'ABC sem links externos')
check ('http://'not in kids and 'https://'not in kids ,'Kids sem links externos')
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (abc ),'ABC sem emojis')
check (not emoji_re .search (kids ),'Kids sem emojis')

# --- Node: o módulo ABC carrega e expõe a API ---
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
probe_path =os .path .join (ROOT ,'tests','_probe_learning235.js')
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
print ('Beta 235 (ABC fatia 3: valor/trocas e abertura + narração Kids): tudo verde.')
