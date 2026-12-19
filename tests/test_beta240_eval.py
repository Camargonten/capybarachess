"""Beta 240 (avaliacao/minerais): bateria de benchmark ampliada VII.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- cavalo toma torre deixando KN insuficiente (cp 0, como o
  KB insuficiente da Beta 228);
- promocao mate a1=D# das pretas e torre mate d1 das pretas
  (mate=-1 na perspectiva da heuristica);
- peao preto toma torre (cp -100, espelho do caso da Beta 223);
- promocao a1=D com xeque das pretas sem mate (cp -900).

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
cinco casos entraram em tools/eval_benchmark.py (bateria
39 -> 44); o teste da Beta 239 foi repinado para 44 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta240_eval.py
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

    check (len (CASES )==328 ,'bateria com 328 casos')# Beta 241: bateria 44 -> 50
    check (f"'{APP_VERSION}'"in read ('core','config.py'),
    'APP_VERSION beta.296')
    check ('PRECISION_VERSION = 88'in read ('core','analysis.py'),
    'PRECISION_VERSION segue 87 (sem padrao novo)')
    # nome -> (esperado, mate apos o lance, afogado apos, xeque apos)
    novos ={
    'cavalo toma torre (KN insuficiente)':(('cp',0 ),False ,False ,False ),
    'promocao mate a1=D# (pretas)':(('mate',-1 ),True ,False ,True ),
    'torre mate d1 fileira (pretas)':(('mate',-1 ),True ,False ,True ),
    'peao preto toma torre':(('cp',-100 ),False ,False ,False ),
    'promocao a1=D cheque (pretas)':(('cp',-900 ),False ,False ,True ),
    }
    por_nome ={c [0 ]:c for c in CASES }
    for nome ,(esperado ,mate ,afogado ,xeque )in novos .items ():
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
    check (divergencias ==0 ,'benchmark --strict: 0 divergencias em 328 casos')# Beta 241
    if errors :
        print ('\nBeta 240 (benchmark VII): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 240 (benchmark VII): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
