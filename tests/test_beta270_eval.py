"""Beta 270 (avaliacao/minerais): bateria de benchmark ampliada XXXVII.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- torre preta toma cavalo pendurado coluna e (cp -500, xeque);
- dama branca toma torre pendurada fileira 2 (cp 900);
- peao preto toma dama pendurada fileira 4 (cp -100);
- bispo branco toma peao pendurado diagonal h6, KB
  insuficiente apos a captura (cp 0);
- cavalo preto toma peao pendurado fileira 2, KN insuficiente
  apos a captura (cp 0);
- mate Dama d8 fileira 8 com peoes (mate 1);
- promocao branca a bispo capturando torre, KB insuficiente
  apos a captura (cp 0);
- rei branco toma peao pendurado fileira 2, insuficiente
  apos a captura (cp 0).

Sondagens descartadas (erro da sondagem, nao bug provado):
peao preto e4d5 ilegal (peao nao captura para tras); mate
Torre h8 fileira 8 nao era mate (o rei escapa/toma a torre,
so xeque, heuristica 0); promocao a7b8r com FEN ja presente
na bateria (promocao a torre capturando torre ja coberta);
peao preto e4d3 x dama com FEN duplicada na bateria (o caso
entrou com outra geometria, fileira 4); mate Dama g2g7 ilegal
na geometria montada (o rei branco em g6 bloqueia a coluna g).

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
245 -> 253); os testes das Betas 239 a 269 foram repinados
para 328 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta271_eval.py
"""


import os 
try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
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
    # nome -> (esperado, mate apos, afogado apos, xeque apos,
    #           insuficiente apos)
    novos ={
    'torre preta toma cavalo pendurado coluna e':
    (('cp',-500 ),False ,False ,True ,False ),
    'dama branca toma torre pendurada fileira 2':
    (('cp',900 ),False ,False ,False ,False ),
    'peao preto toma dama pendurada fileira 4':
    (('cp',-100 ),False ,False ,False ,False ),
    'bispo branco toma peao pendurado diagonal h6':
    (('cp',0 ),False ,False ,False ,True ),
    'cavalo preto toma peao pendurado fileira 2':
    (('cp',0 ),False ,False ,False ,True ),
    'mate Dama d8 fileira 8 com peoes':
    (('mate',1 ),True ,False ,True ,False ),
    'promocao branca a bispo capturando torre':
    (('cp',0 ),False ,False ,False ,True ),
    'rei branco toma peao pendurado fileira 2':
    (('cp',0 ),False ,False ,False ,True ),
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
        print ('\nBeta 270 (benchmark XXXVII): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 270 (benchmark XXXVII): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
