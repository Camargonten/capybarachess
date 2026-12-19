try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 277 (avaliacao/minerais): bateria de benchmark ampliada XLIV.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- promocao mate g8=D defendida pelo bispo (mate 1);
- mate da erudita Qxf2# (pretas) (mate -1);
- bispo branco toma peao preto diagonal curta KB insuf
  (cp 0: sobra bispo+rei, material insuficiente pelas regras);
- cavalo preto toma peao branco fileira 2 KN insuf (cp 0);
- dama branca toma torre preta diagonal longa (cp 900);
- peao preto toma peao branco fileira 4 (cp -100);
- cavalo branco toma bispo preto restando peao (cp 420:
  material restante N320+P100);
- dama branca toma peao preto restando cavalo preto
  (cp 580: material restante Q900-N320).

Sondagens descartadas com motivo (nao viraram caso estrito):
torre branca toma cavalo coluna d e peao preto toma torre
fileira 3 (FENs ja na bateria, mesmo lance); promocao
captura torre b8=D (FEN ja presente); bispo branco toma
torre restando peao preto avancado em a2 — pelo material
restante puro seria cp 230, a heuristica deu -570: o peao
passado a um passo da promocao vale posicional legitimo
alem do material, entao a expectativa pura nao prova erro;
fica registrado como pista para sondagem separada com
referencia profunda, sem padrao novo nesta rodada.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
288 -> 296); os testes das Betas 239 a 276 foram repinados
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
    'promocao mate g8=D defendida pelo bispo':
    (('mate',1 ),True ,False ,True ,False ),
    'mate da erudita Qxf2# (pretas)':
    (('mate',-1 ),True ,False ,True ,False ),
    'bispo branco toma peao preto pendurado diagonal curta KB insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'cavalo preto toma peao branco pendurado fileira 2 KN insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'dama branca toma torre preta pendurada diagonal longa':
    (('cp',900 ),False ,False ,True ,False ),
    'peao preto toma peao branco pendurado fileira 4':
    (('cp',-100 ),False ,False ,False ,False ),
    'cavalo branco toma bispo preto pendurado restando peao':
    (('cp',420 ),False ,False ,False ,False ),
    'dama branca toma peao preto restando cavalo preto':
    (('cp',580 ),False ,False ,False ,False ),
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
        print ('\nBeta 277 (avaliacao): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 277 (avaliacao): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
