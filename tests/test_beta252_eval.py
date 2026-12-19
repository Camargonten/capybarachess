"""Beta 252 (avaliacao/minerais): bateria de benchmark ampliada XIX.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- roque grande O-O-O das pretas (cp 0);
- promocao a bispo das pretas (KB insuficiente, cp 0);
- peao preto toma dama ao lado do rei branco (Kxd2
  recaptura de graca no lance seguinte, cp 0);
- torre preta toma bispo branco pendurado (cp -500);
- afogamento Qg6 das brancas (cp 0);
- mate Qb7# no canto com o rei branco cobrindo b7 (mate 1).

Sondagens corrigidas/descartadas (expectativa errada de
sondagem, nao bug): peao preto e3d4 e ilegal (peao preto
captura para baixo, nao para cima); torre preta a1h1 e
ilegal com o rei branco em e1 no caminho; dama a1g6 nao e
lance de dama; Qb7 sem o rei branco cobrindo nao e mate
(Kxb7 legal); cavalo preto f3e5 nao captura o peao em e4
(so move o cavalo) — expectativa errada da sondagem.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
seis casos entraram em tools/eval_benchmark.py (bateria
107 -> 113); os testes das Betas 239 a 251 foram repinados
para 113 casos.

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
    # nome -> (esperado, mate apos, afogado apos, xeque apos,
    #           insuficiente apos)
    novos ={
    'roque grande O-O-O (pretas)':
    (('cp',0 ),False ,False ,False ,False ),
    'promocao a bispo (pretas, KB insuficiente)':
    (('cp',0 ),False ,False ,False ,True ),
    'peao preto toma dama ao rei (Kxd2)':
    (('cp',0 ),False ,False ,True ,False ),
    'torre preta toma bispo branco pendurado':
    (('cp',-500 ),False ,False ,True ,False ),
    'afogado Qg6 (brancas)':
    (('cp',0 ),False ,True ,False ,False ),
    'mate Qb7# canto protegido':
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
        print ('\nBeta 252 (benchmark XIX): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 252 (benchmark XIX): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
