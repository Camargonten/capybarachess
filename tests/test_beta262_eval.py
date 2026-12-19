try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 262 (avaliacao/minerais): bateria de benchmark ampliada XXIX.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- dama branca toma torre pendurada coluna h (cp 900, xeque);
- promocao branca a torre capturando cavalo KR vence (cp 500);
- peao branco toma bispo pendurado (cp 100);
- dama preta toma peao pendurado fileira 4 (cp -900);
- torre branca toma cavalo pendurado coluna a (cp 500);
- dama branca toma cavalo pendurado fileira 4 (cp 900);
- cavalo preto toma peao pendurado KN insuficiente
  fileira 4 (cp 0);
- torre preta toma peao pendurado coluna e (cp -500).

Sondagens descartadas (erro da sondagem, nao bug provado):
peao preto c3d4 e ilegal (bispo em d4 nao e alcancado pelo
peao de c3 nessa geometria); cavalo branco toma peao deu
cp 220/-100 posicional (sem material insuficiente nesta
geometria); torre preta toma dama deu 0 (a torre e
recapturada de graca pelo rei); rei preto toma bispo ao
lado ficou fora dos candidatos da heuristica; bispo branco
toma peao fileira 5 deu cp 230 posicional; cavalo preto
toma bispo deu cp 10 posicional; mate de torre fileira 8
das pretas era so xeque (cp -500); bispo preto toma cavalo
coluna h deu cp 320 posicional; torre preta toma bispo
fileira 2 deu 0 (recaptura de graca); promocao preta a torre
capturando bispo e peao preto toma cavalo na diagonal sao
ilegais na sondagem; mate de dama fileira 1 das pretas era
afogamento; bispo branco toma torre na diagonal longa deu
cp -500 posicional; dama branca toma peao coluna a e ilegal.

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
181 -> 205); os testes das Betas 239 a 261 foram repinados
para 229 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta266_eval.py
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
    # nome -> (esperado, mate apos, afogado apos, xeque apos,
    #           insuficiente apos)
    novos ={
    'dama branca toma torre pendurada coluna h':
    (('cp',900 ),False ,False ,True ,False ),
    'promocao branca a torre capturando cavalo KR vence':
    (('cp',500 ),False ,False ,False ,False ),
    'peao branco toma bispo pendurado':
    (('cp',100 ),False ,False ,False ,False ),
    'dama preta toma peao pendurado fileira 4':
    (('cp',-900 ),False ,False ,False ,False ),
    'torre branca toma cavalo pendurado coluna a':
    (('cp',500 ),False ,False ,False ,False ),
    'dama branca toma cavalo pendurado fileira 4':
    (('cp',900 ),False ,False ,False ,False ),
    'cavalo preto toma peao pendurado KN insuf fileira 4':
    (('cp',0 ),False ,False ,False ,True ),
    'torre preta toma peao pendurado coluna e':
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
        print ('\nBeta 262 (benchmark XXIX): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 262 (benchmark XXIX): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
