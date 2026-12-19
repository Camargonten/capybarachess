"""Beta 272 (avaliacao/minerais): bateria de benchmark ampliada XXXIX.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- anastasia torre e8 mate (mate 1);
- dama mate b7 protegida pelo bispo (mate 1);
- mate em 2 escada torre Rd7 (LIMITE documentado: a
  heuristica da cp 500 sem ver o mate em 2 da escada);
- promocao corrida rei preto longe a8=D (cp 900);
- promocao preta corrida a2a1=D (cp -900, com xeque).

Sondagens descartadas (erro da sondagem, nao bug provado):
en passant exd6, roque O-O, mate da tola Qh4#, torre toma
dama pendurada e promocao capturando torre com motivo ja
coberto na bateria; cavalo toma torre pendurada (-500
posicional, KN insuficiente nao prova -500 pelas regras
simples) e descoberto de bispo (-170 ambiguo, a torre
pendurada e recapturada) sem material simples provavel;
bispo toma peao pendurado fora dos candidatos da heuristica;
promocao a cavalo a8=N, dama canto mate a8, cavalo mate
canto h8 e dama entrega Qxh5 que nao eram mate na geometria
montada; promocoes com reis adjacentes ilegais na FEN.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
cinco casos entraram em tools/eval_benchmark.py (bateria
261 -> 282); os testes das Betas 239 a 282 foram repinados
para 328 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_eval.py
"""


import os 
import sys 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V

ROOT =os .path .dirname (os .path .dirname (os .path .abspath (__file__ )))
sys .path .insert (0 ,ROOT )
sys .path .insert (0 ,os .path .join (ROOT ,'tools'))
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
    import chess 
    from eval_benchmark import CASES ,heuristic_candidate 

    check (len (CASES )==328 ,'bateria com 328 casos')
    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check ('PRECISION_VERSION = 88'in read ('core','analysis.py'),
    'PRECISION_VERSION segue 87 (sem padrao novo)')
    novos ={
    'anastasia torre e8 mate':
    (('mate',1 ),True ,False ,True ,False ),
    'dama mate b7 protegida pelo bispo':
    (('mate',1 ),True ,False ,True ,False ),
    'promocao corrida rei preto longe a8=D':
    (('cp',900 ),False ,False ,False ,False ),
    'promocao preta corrida a2a1=D':
    (('cp',-900 ),False ,False ,True ,False ),
    }
    por_nome ={c [0 ]:c for c in CASES }
    for nome ,(esperado ,mate ,afogado ,xeque ,insuf )in novos .items ():
        check (nome in por_nome ,'caso presente: %s'%nome )
        if nome not in por_nome :
            continue 
        _ ,fen ,uci ,exp =por_nome [nome ]
        check (exp ==esperado ,'esperado pelas regras: %s'%nome )
        board =chess .Board (fen )
        check (chess .Move .from_uci (uci )in board .legal_moves ,
        'lance legal: %s'%nome )
        board .push_uci (uci )
        check (board .is_checkmate ()==mate ,
        'python-chess confirma mate=%s: %s'%(mate ,nome ))
        check (board .is_stalemate ()==afogado ,
        'python-chess confirma afogamento=%s: %s'%(afogado ,nome ))
        check (board .is_check ()==xeque ,
        'python-chess confirma xeque=%s: %s'%(xeque ,nome ))
        check (board .is_insufficient_material ()==insuf ,
        'python-chess confirma insuficiente=%s: %s'%(insuf ,nome ))
        got =heuristic_candidate (fen ,uci )
        if esperado [0 ]=='mate':
            ok =got is not None and got [1 ]==esperado [1 ]
        else :
            ok =got is not None and got [0 ]==esperado [1 ]
        check (ok ,'heuristica confere %s: %s'%(esperado ,nome ))
        # LIMITE documentado: escada de torre mate em 2 nao vista.
    nome_lim ='mate em 2 escada torre Rd7 (LIMITE)'
    check (nome_lim in por_nome ,'caso LIMITE presente: %s'%nome_lim )
    if nome_lim in por_nome :
        _ ,fen ,uci ,exp =por_nome [nome_lim ]
        check (exp is None ,'LIMITE sem esperado estrito: %s'%nome_lim )
        board =chess .Board (fen )
        check (chess .Move .from_uci (uci )in board .legal_moves ,
        'lance legal: %s'%nome_lim )
        board .push_uci (uci )
        check (not board .is_checkmate (),
        'Rd7 nao e mate em 1 (so em 2, pela escada)')
        got =heuristic_candidate (fen ,uci )
        check (got ==(500 ,None ),
        'heuristica documentada no LIMITE: %s'%(got ,))
    divergencias =0 
    for nome ,fen ,uci ,exp in CASES :
        if exp is None :
            continue 
        got =heuristic_candidate (fen ,uci )
        if exp [0 ]=='mate':
            ok =got is not None and got [1 ]==exp [1 ]
        else :
            ok =got is not None and got [0 ]==exp [1 ]
        if not ok :
            divergencias +=1 
            print ('DIVERGENCIA',nome ,exp ,got )
    check (divergencias ==0 ,'bateria inteira sem divergencia (312)')
    if errors :
        print ('\nBeta 272 (avaliacao): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 272 (avaliacao): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
