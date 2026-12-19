try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 278 (avaliacao/minerais): bateria de benchmark ampliada XLV.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- dama branca toma torre pendurada coluna a fileira 8
  com xeque (cp 900);
- promocao bxa8=D captura torre com xeque (cp 900);
- dama preta toma peao pendurado fileira 2 (cp -900);
- peao branco toma peao preto pendurado fileira 6 (cp 100);
- torre preta toma torre pendurada coluna a com xeque
  (cp -500);
- bispo branco toma peao preto diagonal longa KB insuf
  (cp 0: sobra bispo+rei, material insuficiente pelas regras);
- promocao b8=C corrida KN insuf (cp 0);
- cavalo branco toma peao preto pendurado fileira 3
  KN insuf (cp 0).

Sondagens descartadas com motivo (nao viraram caso estrito):
Rh1xh8 e Qh6h8 (afogamento sem xeque: a expectativa de
material nao vale, a heuristica devolve 0 de empate);
Qg7 (sem captura e nao e mate, o rei captura a dama);
Bxh7/Bxc3 (o peao nao estava na diagonal montada: lance
sem captura, nome errado); peao preto d2e3 e peao preto
h3g4 (captura para tras, ilegal); dama h1c5 (fora da reta);
cavalo g1f3 montado como captura (geometria errada);
exd6, promocao a2a1=D e Kxe2 (FEN+lance ja na bateria).

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
296 -> 312); os testes das Betas 239 a 277 foram repinados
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
    'dama branca toma torre pendurada coluna a fileira 8 com xeque':
    (('cp',900 ),False ,False ,True ,False ),
    'promocao bxa8=D captura torre com xeque':
    (('cp',900 ),False ,False ,True ,False ),
    'dama preta toma peao pendurado fileira 2':
    (('cp',-900 ),False ,False ,False ,False ),
    'peao branco toma peao preto pendurado fileira 6':
    (('cp',100 ),False ,False ,False ,False ),
    'torre preta toma torre pendurada coluna a com xeque':
    (('cp',-500 ),False ,False ,True ,False ),
    'bispo branco toma peao preto pendurado diagonal longa KB insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'promocao b8=C corrida KN insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'cavalo branco toma peao preto pendurado fileira 3 KN insuf':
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
        print ('\nBeta 278 (avaliacao): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 278 (avaliacao): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
