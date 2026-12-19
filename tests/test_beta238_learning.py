"""Beta 238 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 6 do ABC do Xadrez — notação dos lances e relógio/etiqueta
viram capítulos jogáveis; com estes, o curso fica completo e a
lista "em breve" some (soonList vazia nos 7 idiomas). Sem rota
nova e sem escrita no servidor, como nas fatias anteriores.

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
'changelog abre na Beta 238')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Os dois capítulos novos, no fim do curso ---
for chapter_id in ('notation','clock'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ("pieces: { g1: 'wN', e1: 'wK', e2: 'wP', f1: 'wB', e8: 'bK', e7: 'bP', d8: 'bQ' }, from: 'g1', targets: ['f3']"in abc ,
'notação: cavalo em g1 vai para f3 (Cf3/Nf3)')
check ("pieces: { e2: 'wP', e1: 'wK', e8: 'bK', d7: 'bP' }, from: 'e2', targets: ['e4']"in abc ,
'relógio: peão em e2 avança para e4 e passa a vez')
check (abc .count ("soonList: ''")==11 ,'soonList vazia nos 11 idiomas (curso completo)')
check ('Notação · Relógio e etiqueta'not in abc 
and 'Notation · Clock and etiquette'not in abc 
and 'Notation · Uhr und Etikette'not in abc ,
'notação/relógio fora da lista em breve em todos os idiomas')
check ("if (L.soonList) {"in abc ,'caixa "em breve" só renderiza com lista não vazia')

# --- Lances legais provados com python-chess (SAN confere o texto) ---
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


    # Notação: g1-f3 é legal e o SAN é Nf3 (Cf3 em pt/es/fr, Sf3 em de).
b =board_from ({'g1':'wN','e1':'wK','e2':'wP','f1':'wB','e8':'bK','e7':'bP','d8':'bQ'})
move =chess .Move .from_uci ('g1f3')
check (move in b .legal_moves ,'notação: g1f3 é lance legal')
check (b .san (move )=='Nf3','notação: SAN de g1f3 é Nf3')
b .push (move )
check (not b .is_check (),'notação: Cf3 sem xeque ao rei preto')

# Relógio: e2-e4 (duas casas da fileira inicial) é legal, SAN e4.
b =board_from ({'e2':'wP','e1':'wK','e8':'bK','d7':'bP'})
move =chess .Move .from_uci ('e2e4')
check (move in b .legal_moves ,'relógio: e2e4 é lance legal')
check (b .san (move )=='e4','relógio: SAN de e2e4 é e4')
b .push (move )
check (b .turn ==chess .BLACK ,'relógio: depois do lance, a vez passa (apertar o relógio)')

# --- Textos dos dois capítulos nos 7 idiomas ---
for key in ('notation','clock'):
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

# --- Node: API + notação e relógio concluíveis; índice sem caixa em breve ---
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
window.__capybaraStudyState = () => ({ language: 'pt', username: 'probe238' });
global.localStorage = { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; } };
require(ROOT_PLACEHOLDER + '/static/capybara-abc.js');
const api = window.CapybaraAbc
  && typeof window.CapybaraAbc.open === 'function'
  && typeof window.CapybaraAbc.pause === 'function'
  && typeof window.CapybaraAbc.refreshLanguage === 'function';
window.CapybaraAbc.open();
const indexClean = !rootEl.innerHTML.includes('abc-soon');
function btn(attrs) { return { hasAttribute: (a) => a in attrs, getAttribute: (a) => attrs[a] }; }
function click(attrs) { clickHandler({ target: { closest: () => btn(attrs) } }); }
function exercise(id, from, to) {
  click({ 'data-chapter': id });
  click({ 'data-action': 'exercise' });
  click({ 'data-sq': from });
  click({ 'data-sq': to });
  return rootEl.innerHTML.includes('concluído');
}
const notationDone = exercise('notation', 'g1', 'f3');
const clockDone = exercise('clock', 'e2', 'e4');
// Último capítulo: sem botão "próximo", só voltar ao curso.
const lastNoNext = clockDone && !rootEl.innerHTML.includes('data-action="next"');
console.log(api && indexClean && notationDone && clockDone && lastNoNext ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning238.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo ABC: API, notação e relógio concluíveis no Node, índice sem caixa em breve')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 238 (ABC fatia 6: notação e relógio/etiqueta — curso completo): tudo verde.')
