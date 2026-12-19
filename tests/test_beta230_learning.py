"""Beta 230 (prioridade de Gabriel, 2026-12-12 18:19): primeira
fatia do Modo Kids (4-10 anos) e do ABC do Xadrez (12-60+).

- Modo Kids: seção própria no menu principal, tema alegre, guia
  capivara em SVG, lições jogáveis de peão/cavalo/torre (pegar
  doces e capturar pecinha), mapa com estrelas e desbloqueio
  sequencial, modo livre, som opcional desligável, "ouvir"
  (speechSynthesis quando disponível), progresso por conta em
  localStorage. Bispo/dama/rei ficam como fases "em breve".
- ABC do Xadrez: entrada na aba Estudos (correção de Gabriel em
  2026-12-12 18:33: os dois em Estudos, não na aba Escudo).
  Capítulos: coordenadas, as seis peças e mate simples, cada um
  com demonstração animada e exercício com dica progressiva.
  Roque/en passant/promoção/valores/aberturas/táticas/finais/
  notação/relógio ficam listados como "em breve" (próximas
  rodadas). Progresso com check por capítulo salvo por conta.

Conferência 5x desta rodada está no log; aqui ficam as provas
estruturais + legais dos exercícios conferidas com python-chess.

DATABASE_PATH=<descartavel> python3 tests/test_beta230_learning.py
"""
import json 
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
abc =read ('static','capybara-abc.js')
css =read ('static','capybara-learning.css')

# --- Versão e navegação ---
check (f"'{APP_VERSION}'"in read ('core','config.py'),'APP_VERSION beta.296')
check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),'SW shell-v296')
# Correção de Gabriel (2026-12-12 18:33): Kids e ABC ficam na aba
# Estudos — sem botão próprio no menu principal e sem cartão nos Clubes.
check ('id="menu-kids"'not in tpl ,'sem botão Kids no menu principal')
check ('id="kids-entry-title"'in tpl and 'Modo Kids'in tpl ,'cartão Kids dentro de Estudos')
check ('id="kids-area"'in tpl and 'id="kids-root"'in tpl ,'área Kids no lobby')
check ('id="abc-area"'in tpl and 'id="abc-root"'in tpl ,'área ABC no lobby')
check (tpl .count ("showLobbyArea('abc', true)")==1 ,
'ABC só em Estudos (1 entrada, nada nos Clubes/Escudo)')
check (tpl .count ("showLobbyArea('kids', true)")==1 ,
'Kids só em Estudos (1 entrada)')
check ('abc-entry-clubs'not in tpl ,'nada do ABC na aba Escudo/Clubes')
check ("getElementById('kids-area')"in tpl and "getElementById('abc-area')"in tpl ,
'showLobbyArea alterna kids/abc')
check ('openKidsLazy'in tpl and 'openAbcLazy'in tpl ,'loaders lazy Kids/ABC')
check ('CapybaraKids.refreshLanguage'in tpl and 'CapybaraAbc.refreshLanguage'in tpl ,
'troca de idioma retraduz Kids/ABC')
check (tpl .count ('body.beta-focus #connection-toast')==1 ,
'regra CSS do toast em modo foco preservada (1x)')
check (f'capybara-learning.css?v={ASSET_V}'in tpl ,'CSS de ensino versionado')

# IDs duplicados no template (convenção das rodadas)
ids =re .findall (r'id="([^"]+)"',tpl )
check (len (ids )==len (set (ids )),f'IDs sem duplicar ({len (ids )} ids)')

# --- Kids: estrutura das lições e segurança infantil ---
check ('window.CapybaraKids'in kids ,'módulo Kids expõe CapybaraKids')
for lesson_id in ('pawn','knight','rook','bishop','queen','king'):
    check (f"id: '{lesson_id }'"in kids ,f'lição Kids {lesson_id }')
check ('SOON'not in kids ,'sem bloco em breve no Kids (bispo/dama/rei jogáveis desde a Beta 231)')
check ('capybara-kids-v1:'in kids ,'progresso Kids por conta (localStorage)')
check ('speechSynthesis'in kids ,'Kids: ouvir instrução opcional')
check ('prefers-reduced-motion'in css ,'CSS respeita prefers-reduced-motion')
check ('http://'not in kids and 'https://'not in kids ,'Kids sem links externos')
check ('chat'not in kids .lower ().split ('sem chat')[0 ][-200 :],'Kids sem chat (declaração)')

# --- ABC: capítulos, exercícios legais, progresso ---
check ('window.CapybaraAbc'in abc ,'módulo ABC expõe CapybaraAbc')
check ('capybara-abc-v1:'in abc ,'progresso ABC por conta (localStorage)')
for chapter_id in ('board','pawn','rook','knight','bishop','queen','king','mate'):
    check (f"id: '{chapter_id }'"in abc ,f'capítulo ABC {chapter_id }')
check ('Roque'in abc and 'En passant'in abc ,'capítulos futuros listados como em breve')

# Exercícios conferidos pelas regras (python-chess): o lance-alvo
# precisa ser legal na posição do exercício; o mate precisa ser mate.
import chess # noqa: E402

def board_from (pieces ):
    board =chess .Board (fen =None )
    board .clear ()
    for sq ,code in pieces .items ():
        board .set_piece_at (chess .parse_square (sq ),
        chess .Piece ({'k':6 ,'q':5 ,'r':4 ,'b':3 ,'n':2 ,'p':1 }[code [1 ].lower ()],
        chess .WHITE if code [0 ]=='w'else chess .BLACK ))
    return board 

exercises ={
'pawn':({'e2':'wP','d3':'bP'},'e2','e4'),
'rook':({'d1':'wR'},'d1','d5'),
'knight':({'g1':'wN'},'g1','f3'),
'bishop':({'f1':'wB'},'f1','c4'),
'queen':({'d1':'wQ','h5':'bR'},'d1','h5'),
'king':({'e1':'wK'},'e1','e2'),
'mate':({'a8':'bK','b6':'wQ','c7':'wK'},'b6','b7'),
}
for chapter_id ,(pieces ,frm ,to )in exercises .items ():
    board =board_from (pieces )
    board .turn =chess .WHITE 
    move =chess .Move .from_uci (frm +to )
    check (move in board .legal_moves ,f'exercício {chapter_id }: {frm }->{to } é legal')
    if chapter_id =='mate':
        board .push (move )
        check (board .is_checkmate (),'exercício mate: b7 é mate de verdade')

        # Lições do Kids: doces alcançáveis pela peça (sem bloqueios no caminho).
        # No tabuleiro kids é sempre a vez da criança: após cada lance a vez
        # volta às brancas (o peão anda de casa em casa, como no módulo).
kid_lessons ={
'pawn':({'e2':'wP'},'e2',['e3','e4','e5','e6','e7']),
'knight':({'g1':'wN'},'g1',['f3','e5','g6']),
'rook':({'a1':'wR'},'a1',['a5','e5','h5']),
'bishop':({'c1':'wB','b2':'bP'},'c1',['e3','g5','h6']),
'queen':({'d1':'wQ','f3':'bP'},'d1',['d5','h5','h1']),
'king':({'e1':'wK','e3':'bP'},'e1',['e2','e3','f3','g4']),
}
for lesson_id ,(pieces ,start ,path )in kid_lessons .items ():
    board =board_from (pieces )
    cur =start 
    ok =True 
    for dest in path :
        board .turn =chess .WHITE 
        move =chess .Move .from_uci (cur +dest )
        if move not in board .legal_moves :
            ok =False 
            break 
        board .push (move )
        cur =dest 
    check (ok ,f'lição Kids {lesson_id }: caminho de doces alcançável ({start } -> {", ".join (path )})')

    # --- Textos nos 7 idiomas (paridade de chaves principais) ---
def lang_keys (src ,marker ):
    match =re .search (marker ,src )
    return match .group (1 )if match else ''


    # Beta 241: Kids ganhou zh/uk/tr/ar (fatia 2). Beta 242: ABC tambem (fatia 3).
for name ,src ,esperado in (
('Kids',kids ,{'pt','en','es','fr','ru','de','hi',
'zh','uk','tr','ar'}),
('ABC',abc ,{'pt','en','es','fr','ru','de','hi',
'zh','uk','tr','ar'})):
    langs =set (re .findall (
    r"^\s{4}(pt|en|es|fr|ru|de|hi|zh|uk|tr|ar): \{",src ,re .M ))
    check (langs ==esperado ,
    f'{name }: textos nos {len (esperado )} idiomas ({sorted (langs )})')

    # Sem emojis pictográficos nos módulos novos (só SVG desenhado)
emoji_re =re .compile ('[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]')
check (not emoji_re .search (kids ),'Kids sem emojis')
check (not emoji_re .search (abc ),'ABC sem emojis')

# --- Node: os dois módulos carregam e expõem a API ---
node_probe =r'''
global.window = global;
global.document = { getElementById: () => null, createElement: () => ({}) };
require(ROOT_PLACEHOLDER + '/static/capybara-kids.js');
require(ROOT_PLACEHOLDER + '/static/capybara-abc.js');
const ok = window.CapybaraKids && window.CapybaraAbc
  && typeof window.CapybaraKids.open === 'function'
  && typeof window.CapybaraAbc.open === 'function'
  && typeof window.CapybaraKids.pause === 'function'
  && typeof window.CapybaraAbc.pause === 'function'
  && typeof window.CapybaraKids.refreshLanguage === 'function'
  && typeof window.CapybaraAbc.refreshLanguage === 'function';
console.log(ok ? 'API-OK' : 'API-FALHA');
'''.replace ('ROOT_PLACEHOLDER',repr (ROOT ))
probe_path =os .path .join (ROOT ,'tests','_beta230_probe.js')
with open (probe_path ,'w',encoding ='utf-8')as fh :
    fh .write (node_probe )
try :
    out =subprocess .run (['node',probe_path ],cwd =ROOT ,capture_output =True ,text =True ,timeout =60 )
    check ('API-OK'in out .stdout ,'módulos Kids/ABC carregam no Node com a API completa')
finally :
    os .remove (probe_path )

print ()
if errors :
    print (f'{len (errors )} FALHA(s):')
    for label in errors :
        print (' -',label )
    sys .exit (1 )
print ('Beta 231 (Modo Kids fatia 2 + ABC, base Beta 230): tudo verde.')
