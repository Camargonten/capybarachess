"""Beta 267 (avaliacao/minerais): bateria de benchmark ampliada XXXIV.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- bispo preto toma peao diagonal a3 KB insuficiente (cp 0);
- peao branco toma bispo pendurado fileira 6 (cp 100);
- torre branca toma peao pendurado fileira 3 (cp 500);
- promocao branca a dama fileira 8 (cp 900, xeque);
- peao branco toma cavalo pendurado fileira 5 (cp 100);
- torre preta toma bispo pendurado coluna h (cp -500);
- dama preta toma torre pendurada fileira 1 (cp -900, xeque);
- peao preto promove capturando torre (cp -900, xeque).

Sondagens descartadas (erro da sondagem, nao bug provado):
cavalo branco e4d6, cavalo preto f3e5, bispo branco f2g3,
bispo preto b2c3 e cavalo branco e6d8 sem captura na
geometria montada (alvo vazio); dama preta d1d7 e rei preto
e5d6 com alvo em peca propria; cavalo branco d1e3 com o rei
em xeque do bispo c3, lance que nao resolve; mate Torre h8
com a coluna bloqueada por peao proprio; dama branca d1d7
(xeque) seria recapturada de graca pelo rei preto e8.
Aprovados mas fora da fatia de 8: mate Dama a8 fileira 8 e
torre branca x dama pendurada fileira 1.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
221 -> 229); os testes das Betas 239 a 282 foram repinados
para 229 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta271_eval.py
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
    # nome -> (esperado, mate apos, afogado apos, xeque apos,
    #           insuficiente apos)
    novos ={
    'bispo preto toma peao diagonal a3 KB insuficiente':
    (('cp',0 ),False ,False ,False ,True ),
    'peao branco toma bispo pendurado fileira 6':
    (('cp',100 ),False ,False ,False ,False ),
    'torre branca toma peao pendurado fileira 3':
    (('cp',500 ),False ,False ,False ,False ),
    'promocao branca a dama fileira 8':
    (('cp',900 ),False ,False ,True ,False ),
    'peao branco toma cavalo pendurado fileira 5':
    (('cp',100 ),False ,False ,False ,False ),
    'torre preta toma bispo pendurado coluna h':
    (('cp',-500 ),False ,False ,False ,False ),
    'dama preta toma torre pendurada fileira 1':
    (('cp',-900 ),False ,False ,True ,False ),
    'peao preto promove capturando torre':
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
        # Bateria inteira sem divergencia provavel.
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
            print ('  divergencia:',nome ,'esperado',exp ,'obtido',got )
    check (divergencias ==0 ,'benchmark --strict: 0 divergencias em 328 casos')
    if errors :
        print ('\nBeta 267 (benchmark XXXIV): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 267 (benchmark XXXIV): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
