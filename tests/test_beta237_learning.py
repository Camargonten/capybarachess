"""Beta 237 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 5 do ABC do Xadrez — mate do pastor, como defender o mate
do pastor e finais simples (peão passado) viram capítulos
jogáveis (saem da lista "em breve"; restam notação e
relógio/etiqueta). Sem rota nova e sem escrita no servidor,
como nas fatias anteriores.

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
'changelog abre na Beta 237')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Os três capítulos novos, na ordem do curso ---
for chapter_id in ('scholarsmate','defend','endgame'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ("pieces: { h5: 'wQ', c4: 'wB', f7: 'bP', d7: 'bP', d8: 'bQ', e8: 'bK', e1: 'wK' }, from: 'h5', targets: ['f7']"in abc ,
'mate do pastor: dama em h5 captura f7 (bispo de c4 defende)')
check ("pieces: { d8: 'bQ', h5: 'wQ', c4: 'wB', f7: 'bP', e8: 'bK', e1: 'wK' }, from: 'd8', targets: ['f6']"in abc ,
'defesa: dama preta em d8 protege f7 indo para f6')
check ("pieces: { e6: 'wP', e4: 'wK', a8: 'bK' }, from: 'e6', targets: ['e7']"in abc ,
'finais: peão passado em e6 avança para e7 com o rei ajudando')
check ('Mate do pastor e defesa · Finais simples'not in abc 
and "Scholar's mate and defense · Simple endgames"not in abc 
and 'Schäfermatt und Verteidigung · Einfache Endspiele'not in abc ,
'mate do pastor/defesa/finais fora da lista em breve')
check ('Notação · Relógio e etiqueta'not in abc ,'notação e relógio viraram capítulos jogáveis (curso completo)')# Beta 238

# --- Lances legais provados com python-chess ---
import chess # noqa: E402


def board_from (pieces ,turn =chess .WHITE ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    board .turn =turn 
    return board 


    # Mate do pastor: Qxf7 é mate (bispo c4 defende f7, d8 ocupada
    # pela própria dama preta, e7/g7/f8 cobertos pela dama).
b =board_from ({'h5':'wQ','c4':'wB','f7':'bP','d7':'bP','d8':'bQ','e8':'bK','e1':'wK'})
move =chess .Move .from_uci ('h5f7')
check (move in b .legal_moves ,'mate do pastor: h5f7 é lance legal')
b .push (move )
check (b .is_checkmate (),'mate do pastor: Qxf7 é xeque-mate')

# Defesa: Qf6 protege f7; depois de Qxf7+ as pretas capturam a
# dama (não é mais mate).
b =board_from ({'d8':'bQ','h5':'wQ','c4':'wB','f7':'bP','e8':'bK','e1':'wK'},turn =chess .BLACK )
move =chess .Move .from_uci ('d8f6')
check (move in b .legal_moves ,'defesa: d8f6 é lance legal')
b .push (move )
check (chess .F7 in b .attacks (chess .F6 ),'defesa: dama em f6 protege o peão de f7')
b .turn =chess .WHITE 
b .push (chess .Move .from_uci ('h5f7'))
check (not b .is_checkmate ()and chess .Move .from_uci ('f6f7')in b .legal_moves ,
'defesa: após Qf6, Qxf7+ não é mate (dama capturada)')

# Finais: peão passado e6-e7 avança sem xeque no próprio rei.
b =board_from ({'e6':'wP','e4':'wK','a8':'bK'})
move =chess .Move .from_uci ('e6e7')
check (move in b .legal_moves ,'finais: e6e7 é lance legal')
b .push (move )
check (not b .is_check (),'finais: e7 sem xeque ao rei preto')

# --- Textos dos três capítulos nos 7 idiomas ---
for key in ('scholarsmate','defend','endgame'):
    found =abc .count (f"{key }: {{ title:")
    check (found ==11 ,f'capítulo {key } traduzido nos 11 idiomas ({found })')
langs =set (re .findall (r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",abc ,re .M ))
check (langs =={'pt','en','es','fr','ru','de','hi',
'zh','uk','tr','ar'},
f'ABC: textos nos 11 idiomas ({sorted (langs )})')
check ('\ufffd'not in abc ,'ABC sem caractere de substituição nos textos')

# --- Segurança e regras simples intactas ---
check ('http://'not in abc and 'https://'not in abc ,'ABC sem links externos')
check ('http://'not in kids and 'https://'not in kids ,'Kids sem links externos')
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (abc ),'ABC sem emojis')
check (not emoji_re .search (kids ),'Kids sem emojis')

# --- Node: API + mate do pastor, defesa e peão passado concluíveis ---
node_probe =r'''
let clickHandler = null;
const store = {};
const rootEl = {
  innerHTML: '', attrs: {},
  hasAttribute(k) { return k in this.attrs; },
  setAttribute(k, v) { this.attrs[k] = v; },
  addEventListener(ev, fn) { if (ev === 'click') clickHandler = fn; },
  querySelector() { return null; },
  contains() { return true; }
};
global.window = global;
global.document = {
  getElementById: (id) => id === 'abc-root' ? rootEl : null,
  createElement: () => ({})
};
global.window.matchMedia = () => ({ matches: true });
window.__capybaraStudyState = () => ({ language: 'pt', username: 'probe237' });
global.localStorage = { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; } };
require(ROOT_PLACEHOLDER + '/static/capybara-abc.js');
const api = window.CapybaraAbc
  && typeof window.CapybaraAbc.open === 'function'
  && typeof window.CapybaraAbc.pause === 'function'
  && typeof window.CapybaraAbc.refreshLanguage === 'function';
window.CapybaraAbc.open();
function btn(attrs) { return { hasAttribute: (a) => a in attrs, getAttribute: (a) => attrs[a] }; }
function click(attrs) { clickHandler({ target: { closest: () => btn(attrs) } }); }
function exercise(id, from, to) {
  click({ 'data-chapter': id });
  click({ 'data-action': 'exercise' });
  click({ 'data-sq': from });
  click({ 'data-sq': to });
  return rootEl.innerHTML.includes('concluído');
}
const mateDone = exercise('scholarsmate', 'h5', 'f7');
const defendDone = exercise('defend', 'd8', 'f6');
const endDone = exercise('endgame', 'e6', 'e7');
console.log(api && mateDone && defendDone && endDone ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning237.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo ABC: API, mate do pastor, defesa e peão passado concluíveis no Node')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 237 (ABC fatia 5: mate do pastor, defesa e finais simples): tudo verde.')
