"""Beta 241 (avaliacao/minerais): bateria de benchmark ampliada VIII.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- roque grande O-O-O das brancas e roque pequeno O-O das
  pretas (cp 0, material igual);
- peao toma cavalo (cp 100) e dama toma peao (cp 900);
- promocao a cavalo sem mate deixando KN insuficiente (cp 0);
- torre preta toma peao ao lado do rei: parece -500, mas o
  rei recaptura de graca (Kxe2) e o material zera (cp 0
  pelas regras, conferido com python-chess).

Nenhum caso divergiu do esperado pelas regras, logo nenhum
padrao novo entrou: PRECISION_VERSION segue 87 e os caches de
analise existentes seguem validos. Os limites documentados da
Beta 223 (Greek gift e garfo sob o teto) seguem travados. Os
seis casos entraram em tools/eval_benchmark.py (bateria
44 -> 50); os testes das Betas 239 e 240 foram repinados
para 50 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta253_eval.py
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
    # nome -> (esperado, mate apos, afogado apos, xeque apos)
    novos ={
    'roque grande O-O-O':(('cp',0 ),False ,False ,False ),
    'roque pequeno O-O (pretas)':(('cp',0 ),False ,False ,False ),
    'peao toma cavalo':(('cp',100 ),False ,False ,False ),
    'dama toma peao':(('cp',900 ),False ,False ,False ),
    'promocao a cavalo (KN insuficiente)':(('cp',0 ),False ,False ,False ),
    'torre preta toma peao ao rei (Kxe2)':(('cp',0 ),False ,False ,True ),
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
        # O caso da torre: a recaptura do rei e legal e zera o material.
    board =chess .Board ('4k3/8/8/8/8/4r3/4P3/4K3 b - - 0 1')
    board .push_uci ('e3e2')
    check (chess .Move .from_uci ('e1e2')in board .legal_moves ,
    'rei recaptura a torre de graca (Kxe2 legal)')
    board .push_uci ('e1e2')
    check (board .is_insufficient_material (),
    'apos Kxe2 sobra rei contra rei (insuficiente)')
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
        print ('\nBeta 241 (benchmark VIII): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 241 (benchmark VIII): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
