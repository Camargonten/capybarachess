"""Beta 288 (500#56 fechado + 500#350 parcial): revisao EOL das
libs de CDN com SRI nas 4 sem integridade, e a sonda offline de
calibracao do UCI_Elo (tools/calibrate_uci_elo.py).

500#56: o template carregava 5 libs de CDN com versao exata,
mas so o jQuery tinha SRI. Agora chessboard CSS/JS, chess.js e
confetti tem integrity sha384 + crossorigin (aplicado por
scripts/aplicar_sri.py, que falha se o CDN divergir do pin).
A revisao EOL esta documentada em SEGURANCA.md (Nota Beta 288):
confetti 1.9.4 e a versao atual; chessboardjs 1.0.0 e a unica
publicada; chess.js 0.10.2 segue pinado porque a 1.x quebra a
API (migracao = redesenho, nao troca de URL).

500#350 (parcial): tools/calibrate_uci_elo.py joga pares
casados limitado-vs-referencia e estima o espacamento real do
UCI_Elo. A sonda 1 (referencia ilimitada) saturou 0/8 em todos
os niveis — documentado no script; o item segue aberto ate a
calibracao completa (amostra grande + ancora absoluta).

DATABASE_PATH=<descartavel> python3 tests/test_beta288_cdn_review.py
"""


import importlib .util 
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
    with open (os .path .join (ROOT ,*parts ),encoding ='utf-8')as fh :
        return fh .read ()


def main ():
    tpl =read ('templates','index.html','index.html')

    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check (f'capybara-beta-shell-{SW_V}'in read ('static','sw.js'),
    'SW shell-v296')
    check (f'?v={ASSET_V}'in tpl ,f'assets ?v={ASSET_V} no template')

    # SRI nas 5 libs de CDN do inventario de scripts/aplicar_sri.py.
    spec =importlib .util .spec_from_file_location (
    'aplicar_sri',os .path .join (ROOT ,'scripts','aplicar_sri.py'))
    sri =importlib .util .module_from_spec (spec )
    spec .loader .exec_module (sri )
    check (len (sri .RECURSOS )==5 ,'inventario SRI tem 5 recursos')
    for url in sri .RECURSOS :
        padrao =(re .escape ('"%s"'%url )
        +r'\s+integrity="(?:sha256|sha384|sha512)-[A-Za-z0-9+/=]+"'
        +r'\s+crossorigin="anonymous"')
        check (re .search (padrao ,tpl )is not None ,
        'SRI+crossorigin em %s'%url )
        check (tpl .count (url )==1 ,'URL pinada 1x no template: %s'%url )

        # Versoes exatas pinadas (nada de @latest flutuante nestas libs).
    for trecho in ('jquery-3.7.1.min.js','@chrisoakman/chessboardjs@1.0.0',
    'chess.js/0.10.2/chess.js','canvas-confetti@1.9.4'):
        check (trecho in tpl ,'versao pinada: %s'%trecho )
    check ('@latest'not in tpl ,'sem @latest flutuante no template')
    # Fallback do chess.js (jsdelivr) segue na MESMA versao pinada.
    check ('chess.js@0.10.2/chess.js'in tpl ,
    'fallback jsdelivr do chess.js pinado em 0.10.2')

    # Revisao EOL documentada e item fechado na lista.
    check ('Nota Beta 288'in read ('SEGURANCA.md'),
    'SEGURANCA.md tem a Nota Beta 288 (revisao EOL)')
    check (any (l .startswith ('- [x] 56.')
    for l in read ('MELHORIAS_500.md').splitlines ()),
    'MELHORIAS_500 item 56 fechado')

    # 500#350 parcial: a sonda offline existe, e deterministica na
    # abertura semeada e o Elo do placar e monotono/saturado com
    # a suavizacao (placar zerado nao explode nem inverte).
    spec_cal =importlib .util .spec_from_file_location (
    'calibrate_uci_elo',
    os .path .join (ROOT ,'tools','calibrate_uci_elo.py'))
    cal =importlib .util .module_from_spec (spec_cal )
    spec_cal .loader .exec_module (cal )
    import random as _random 
    import chess as _chess 
    fen1 =cal .abertura_aleatoria (_random .Random (42 ))
    fen2 =cal .abertura_aleatoria (_random .Random (42 ))
    check (fen1 ==fen2 ,'abertura semeada deterministica (par casado)')
    check (not _chess .Board (fen1 ).is_game_over (),
    'abertura da sonda nao e terminal')
    elo_zero ,_ =cal .elo_do_placar (0.0 ,8 )
    elo_meio ,_ =cal .elo_do_placar (4.0 ,8 )
    elo_cheio ,_ =cal .elo_do_placar (8.0 ,8 )
    check (elo_zero <elo_meio <elo_cheio ,
    'Elo do placar monotono (0 < meio < cheio)')
    check (abs (elo_meio )<1.0 ,'placar 4/8 = ~0 Elo vs referencia')
    check (any (l .startswith ('- [ ] 350.')
    for l in read ('MELHORIAS_500.md').splitlines ()),
    'item 350 segue aberto (calibracao completa pendente)')

    # Regra CSS do toast em modo foco preservada (ZIP do Gabriel).
    regra_toast =('body.beta-focus #connection-toast { bottom: ')
    check (tpl .count (regra_toast )==1 ,
    'regra CSS do toast em modo foco preservada (1x)')

    if errors :
        print (f'\n{len (errors )} FALHA(s)')
        return 1 
    print ('\nTudo ok (Beta 288, 500#56 fechado; 500#350 parcial).')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
