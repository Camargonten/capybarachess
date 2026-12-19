try:
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
except ImportError:
    import os as _os, sys as _sys
    _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__))))
    from _versao import APP_VERSION, BETA, ASSET_V, SW_V
"""Beta 269 (avaliacao/minerais): bateria de benchmark ampliada XXXVI.

Foco novo de Gabriel (2026-12-12 15:11): padrao novo de
avaliacao so com erro provado pelo benchmark. Esta rodada
sondou casos novos verificando o resultado pelas regras com
python-chess antes de cobrar da heuristica:

- torre branca toma peao pendurado coluna d (cp 500);
- promocao preta a cavalo capturando torre, KN insuficiente
  apos a captura (cp 0);
- mate Torre a8 fileira 8 pretas (mate 1);
- peao branco toma dama pendurada fileira 4 (cp 100);
- cavalo branco toma peao pendurado fileira 7, KN insuficiente
  apos a captura (cp 0);
- bispo branco toma cavalo pendurado diagonal b2, KB
  insuficiente apos a captura (cp 0);
- torre preta toma bispo pendurado fileira 6 coluna h
  (cp -500);
- dama preta toma peao pendurado coluna a (cp -900).

Sondagens descartadas (erro da sondagem, nao bug provado):
bispo branco c1b2 e cavalo preto f3g1 sem captura na geometria
inicial (alvos vazios; a do bispo, corrigida, entrou como KB
insuficiente); peao preto d2d1 e peao preto d3c4 ilegais
(peao nao anda/captura para tras); dama branca d1d7 x peao
(heuristica 0: a dama seria recapturada de graca pelo rei
e8); mate Dama h7g8 (nao era mate: a dama seria tomada pelo
rei h8); torre branca d1c3, cavalo preto d1h2, dama preta
f1e5 e dama branca d1c4 ilegais na geometria montada; torre
branca h1h8, bispo preto c1d2, cavalo branco g1f3, torre
preta a8a7 e bispo preto c4d3 sem captura (alvos vazios);
mate Dama a1a8 (nao era mate: o rei h8 escapa, so xeque);
torre preta h1h6 na primeira montagem sem captura (alvo na
coluna errada; corrigida, entrou como fileira 6 coluna h);
duplicadas ja na bateria: dama branca x torre fileira 5,
promocao branca a dama fileira 8, rei branco x dama, peao
branco x torre fileira 5 e promocao preta a dama capturando
torre (b2a1q).

Nenhum caso estrito divergiu do esperado pelas regras, logo
nenhum padrao novo entrou: PRECISION_VERSION segue 87. Os
oito casos entraram em tools/eval_benchmark.py (bateria
237 -> 245); os testes das Betas 239 a 268 foram repinados
para 328 casos.

DATABASE_PATH=<descartavel> python3 tests/test_beta271_eval.py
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
    'torre branca toma peao pendurado coluna d':
    (('cp',500 ),False ,False ,False ,False ),
    'promocao preta a cavalo capturando torre':
    (('cp',0 ),False ,False ,False ,True ),
    'mate Torre a8 fileira 8 pretas':
    (('mate',1 ),True ,False ,True ,False ),
    'peao branco toma dama pendurada fileira 4':
    (('cp',100 ),False ,False ,False ,False ),
    'cavalo branco toma peao pendurado fileira 7':
    (('cp',0 ),False ,False ,False ,True ),
    'bispo branco toma cavalo pendurado diagonal b2':
    (('cp',0 ),False ,False ,False ,True ),
    'torre preta toma bispo pendurado fileira 6 coluna h':
    (('cp',-500 ),False ,False ,False ,False ),
    'dama preta toma peao pendurado coluna a':
    (('cp',-900 ),False ,False ,False ,False ),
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
        print ('\nBeta 269 (benchmark XXXVI): %d FALHA(s)'%len (errors ))
        return 1 
    print ('\nBeta 269 (benchmark XXXVI): tudo verde.')
    return 0 


if __name__ =='__main__':
    sys .exit (main ())
