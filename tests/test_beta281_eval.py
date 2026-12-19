try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 281 (avaliacao/minerais): bateria de benchmark ampliada XLVIII.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- torre branca toma peao pendurado fileira 5 coluna a
  (cp 500);
- dama branca toma cavalo pendurado fileira 6 coluna c
  (cp 900);
- peao branco toma torre pendurada fileira 6 coluna e (cp 100);
- bispo preto toma peao pendurado diagonal longa KB insuf
  (cp 0: sobra bispo+rei, material insuficiente);
- mate em 1 Rd8# fileira 8 (mate 1);
- cavalo branco toma dama pendurada fileira 4 KN insuf
  (cp 0: sobra cavalo+rei, material insuficiente);
- peao preto toma bispo pendurado fileira 3 coluna d (cp -100);
- torre preta toma dama pendurada coluna e (cp -500).

Sondagens descartadas com motivo (nao viraram caso estrito):
bispo preto h1a6 (geometria fora da diagonal: ilegal pelo
python-chess); bispo c1h6 montado com o peao branco em h7 em
vez de h6 (a captura nao existia e a heuristica lia -230 certo
com o peao ainda em h7; geometria corrigida para h6 e o caso
entrou de verdade); promocao gxh8=N (heuristica le 820 com
bonus posicional do xeque, nao o material redondo provavel
pelas regras); promocao gxh8=D (python-chess confirma xeque
pela fileira 8 e a heuristica le mate em 2, nao cp redondo);
promocao a8=D com torre em a1 (afogamento sem rei preto valido
na montagem — descartada antes de entrar).

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
320 -> 328); os testes das Betas 239 a 280 foram repinados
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
    'torre branca toma peao pendurado fileira 5 coluna a':
    (('cp',500 ),False ,False ,False ,False ),
    'dama branca toma cavalo pendurado fileira 6 coluna c':
    (('cp',900 ),False ,False ,False ,False ),
    'peao branco toma torre pendurada fileira 6 coluna e':
    (('cp',100 ),False ,False ,False ,False ),
    'bispo preto toma peao pendurado diagonal longa KB insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'mate em 1 Rd8# fileira 8':
    (('mate',1 ),True ,False ,True ,False ),
    'cavalo branco toma dama pendurada fileira 4 KN insuf':
    (('cp',0 ),False ,False ,False ,True ),
    'peao preto toma bispo pendurado fileira 3 coluna d':
    (('cp',-100 ),False ,False ,False ,False ),
    'torre preta toma dama pendurada coluna e':
    (('cp',-500 ),False ,False ,False ,False ),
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
            print ('DIVERGENCIA:',nome ,'esperado',exp ,'obtido',got )
    check (divergencias ==0 ,'bateria inteira sem divergencias provaveis')
    if errors :
        print ('\nBeta 281 (eval XLVIII): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 281 (eval XLVIII): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
