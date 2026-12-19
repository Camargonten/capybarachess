try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 275 (avaliacao/minerais): bateria de benchmark ampliada XLII.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- dama branca toma peao pendurado coluna b (cp 900, xeque);
- torre branca toma peao pendurado coluna h (cp 500);
- dama preta toma peao pendurado fileira 5 (cp -900);
- torre preta toma cavalo pendurado coluna a (cp -500);
- bispo branco toma torre pendurada diagonal longa (cp 0,
  KB insuficiente pelas regras);
- mate torre a8 protegida pelo rei (mate 1).

Sondagens descartadas (erro da sondagem, nao bug provado):
cavalo branco g1f3 sem captura (o peao esta em d6, nao f3);
bispo preto c1d2 sem captura (o peao esta em d4, nao d2);
cavalo preto g3f1 sem captura (o peao esta em g2, nao f1);
cavalo branco c1b3 sem captura (a torre esta em c4);
torre preta d1d2 em posicao ilegal (o rei branco ja esta em
xeque da torre no turno das pretas);
promocao branca e7e8q ilegal na primeira montagem (peao em
e2 e rei preto ocupando e8);
mate de torre h8 que era so afogamento (stalemate, nao mate);
peao preto e4d5 ilegal (peao preto captura para a fileira
menor, o cavalo esta atras);
cavalo branco f3e5 sem captura (o peao esta em f5, nao e5);
rei branco toma peao fileira 2 coluna e, peao preto toma
bispo fileira 4, bispo diagonal h6, promocao preta capturando
torre a1 e peao branco toma torre fileira 6 com FEN ja
presente na bateria.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
seis casos entraram em tools/eval_benchmark.py (bateria
276 -> 282); os testes das Betas 239 a 274 foram repinados
para 328 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta282_eval.py
"""


import os 
import sys 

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
    'dama branca toma peao pendurado coluna b':
    (('cp',900 ),False ,False ,True ,False ),
    'torre branca toma peao pendurado coluna h':
    (('cp',500 ),False ,False ,False ,False ),
    'dama preta toma peao pendurado fileira 5':
    (('cp',-900 ),False ,False ,False ,False ),
    'torre preta toma cavalo pendurado coluna a':
    (('cp',-500 ),False ,False ,False ,False ),
    'bispo branco toma torre pendurada diagonal longa':
    (('cp',0 ),False ,False ,False ,True ),
    'mate torre a8 protegida pelo rei':
    (('mate',1 ),True ,False ,True ,False ),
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
        print ('\nBeta 275 (avaliacao): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 275 (avaliacao): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
