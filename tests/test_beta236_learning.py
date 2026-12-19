"""Beta 236 (rodada contínua, prioridade de Gabriel 2026-12-12):
fatia 4 do ABC do Xadrez — táticas básicas garfo, cravada e
espeto viram capítulos jogáveis (saiam da lista "em breve";
restam mate do pastor e defesa, finais simples, notação e
relógio). Junto, correção de bug reproduzido por probe Node:
no demo, a peça do capítulo aparecia duas vezes no último
passo (origem + destino); agora ela sai da origem ao percorrer
o caminho. Sem rota nova e sem escrita no servidor, como nas
fatias anteriores.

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
'changelog abre na Beta 236')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Os três capítulos novos, na ordem do curso ---
for chapter_id in ('fork','pin','skewer'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ("pieces: { b5: 'wN', a8: 'bR', e8: 'bK', e1: 'wK' }, from: 'b5', targets: ['c7']"in abc ,
'garfo: cavalo em b5 vai para c7 (xeque no rei e na torre)')
check ("pieces: { c4: 'wB', c6: 'bN', e8: 'bK', e1: 'wK' }, from: 'c4', targets: ['b5']"in abc ,
'cravada: bispo em c4 prende o cavalo em c6 contra o rei em e8')
check ("pieces: { d1: 'wR', e6: 'bK', e8: 'bQ', a1: 'wK' }"in abc 
and "from: 'd1', targets: ['e1']"in abc ,
'espeto: torre em d1 vai para e1 (xeque no rei, dama atrás; Beta 295)')
check ('Garfo, cravada e espeto'not in abc 
and 'Fork, pin and skewer'not in abc 
and 'Gabel, Fessel und Spieß'not in abc ,
'garfo/cravada/espeto fora da lista em breve')
check ('Notação · Relógio e etiqueta'not in abc ,'notação e relógio viraram capítulos jogáveis (curso completo)')# Beta 238  # Beta 237: mate do pastor/defesa/finais viraram capítulos

# --- Correção do demo: a peça sai da origem (sem duplicar) ---
check ('if (ch.from) delete pieces[ch.from];'in abc ,
'demo: peça sai da origem ao percorrer o caminho')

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


    # Garfo: Nc7+ ataca o rei (e8) e a torre (a8) ao mesmo tempo.
b =board_from ({'b5':'wN','a8':'bR','e8':'bK','e1':'wK'})
move =chess .Move .from_uci ('b5c7')
check (move in b .legal_moves ,'garfo: b5c7 é lance legal')
b .push (move )
check (b .is_check ()and chess .E8 in b .attacks (chess .C7 )and chess .A8 in b .attacks (chess .C7 ),
'garfo: xeque no rei em e8 e ataque à torre em a8')

# Cravada: Bb5 prende o cavalo de c6 à diagonal do rei em e8;
# o cavalo não tem nenhum lance legal para sair da linha.
b =board_from ({'c4':'wB','c6':'bN','e8':'bK','e1':'wK'})
move =chess .Move .from_uci ('c4b5')
check (move in b .legal_moves ,'cravada: c4b5 é lance legal')
b .push (move )
b .turn =chess .BLACK 
knight_moves =[m for m in b .legal_moves if m .from_square ==chess .C6 ]
check (not knight_moves ,'cravada: cavalo preto preso, sem lance legal')

# Espeto: Re1+ dá xeque no rei em e6 com a dama em e8 atrás dele.
# Beta 295: antes a torre ja comecava em e1 dando xeque (ilegal).
b =board_from ({'d1':'wR','e6':'bK','e8':'bQ','a1':'wK'})
check (not b .is_check (),'espeto: posicao inicial sem xeque')
move =chess .Move .from_uci ('d1e1')
check (move in b .legal_moves ,'espeto: d1e1 é lance legal')
b .push (move )
check (b .is_check ()and chess .E6 in b .attacks (chess .E1 ),
'espeto: xeque no rei em e6 pela coluna, dama em e8 atrás')

# --- Textos dos três capítulos nos 7 idiomas ---
for key in ('fork','pin','skewer'):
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

# --- Node: API completa + demo sem duplicar + exercício do garfo ---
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
window.__capybaraStudyState = () => ({ language: 'pt', username: 'probe236' });
global.localStorage = { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; } };
require(ROOT_PLACEHOLDER + '/static/capybara-abc.js');
const api = window.CapybaraAbc
  && typeof window.CapybaraAbc.open === 'function'
  && typeof window.CapybaraAbc.pause === 'function'
  && typeof window.CapybaraAbc.refreshLanguage === 'function';
window.CapybaraAbc.open();
function btn(attrs) { return { hasAttribute: (a) => a in attrs, getAttribute: (a) => attrs[a] }; }
function click(attrs) { clickHandler({ target: { closest: () => btn(attrs) } }); }
click({ 'data-chapter': 'knight' });
const demoDup = (rootEl.innerHTML.match(/wN\.svg/g) || []).length !== 1;
click({ 'data-chapter': 'fork' });
click({ 'data-action': 'exercise' });
click({ 'data-sq': 'b5' });
click({ 'data-sq': 'c7' });
const forkDone = rootEl.innerHTML.includes('concluído');
console.log(api && !demoDup && forkDone ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_probe_learning236.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulo ABC: API, demo sem duplicar e garfo concluível no Node')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 236 (ABC fatia 4: garfo, cravada e espeto + demo sem duplicar): tudo verde.')
