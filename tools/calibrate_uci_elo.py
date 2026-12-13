#!/usr/bin/env python3
"""Sonda offline de calibração do UCI_Elo do Stockfish (500#350).

Pergunta que este script responde: o espaçamento nominal do
UCI_Elo (ex.: 200 pontos entre dois níveis) corresponde ao
espaçamento real de força, medido contra um adversário comum
(Stockfish sem limite, mesmo movetime)?

Desenho (pares casados):
- Para cada nível de UCI_Elo, joga N partidas contra o adversário
  comum (--ref-elo; padrão 2100 limitado, 0 = ilimitado), metade
  com brancas e metade com pretas, sempre a partir da MESMA
  abertura aleatória semeada (par casado por abertura).
- Beta 288 (sonda 1): contra o Stockfish ILIMITADO no mesmo
  movetime, todos os níveis 1350-2900 marcaram 0/8 — o placar
  satura e não carrega informação de espaçamento (esperado:
  mesmo o 2900 limitado está ~600+ Elo abaixo do ilimitado).
  Por isso o adversário comum padrão é um UCI_Elo fixo no meio
  da faixa: os placares voltam a variar e o espaçamento aparece.
- Aberturas: 6 a 10 lances legais aleatórios (semente fixa) a
  partir da posição inicial; se a posição for terminal, sorteia
  de novo. Sem isso, dois motores determinísticos repetem a
  mesma partida e a amostra não vale nada.
- movetime igual dos dois lados: o que se mede é a perda de
  força do modo limitado contra o mesmo motor no mesmo tempo,
  não velocidade de máquina.
- Resultado vira diferença de Elo pela logística clássica
  (Elo = 400*log10(s/(1-s))), com suavização (placar+0,5)/(n+1)
  para placar zerado/cheio não explodir. O intervalo de
  confiança aproximado usa o erro padrão do placar.

Limite honesto: isto mede ESPAÇAMENTO (diferença entre níveis
e distância até o Stockfish ilimitado no mesmo movetime), não
a âncora absoluta em Elo humano — para a âncora seria preciso
um adversário externo calibrado (humano ou bot de rating
conhecido), que não existe nesta VM. Se o espaçamento medido
divergir muito do nominal de forma consistente, a correção é
uma função de mapeamento em core/engine.py (UCI_Elo = f(rating))
— nunca mexer no mapeamento com base em amostra pequena.

Uso:
  python3 tools/calibrate_uci_elo.py \
      --stockfish /caminho/stockfish --games-per-level 8 \
      --movetime-ms 60 --out /tmp/calib.json
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import chess
import chess.engine


def abertura_aleatoria(rng):
    """Posição inicial diversificada e não terminal (par casado)."""
    for _ in range(50):
        board = chess.Board()
        for _ in range(rng.randint(6, 10)):
            moves = list(board.legal_moves)
            if not moves:
                break
            board.push(rng.choice(moves))
        if not board.is_game_over():
            return board.fen()
    return chess.Board().fen()


def jogar(engine_lim, engine_ref, fen, elo_limite, elo_ref, movetime_ms, limite_plies=300):
    """Uma partida limitada vs referência; devolve o placar do limitado."""
    board = chess.Board(fen)
    engine_lim.configure({'UCI_LimitStrength': True, 'UCI_Elo': elo_limite})
    if elo_ref:
        engine_ref.configure({'UCI_LimitStrength': True, 'UCI_Elo': elo_ref})
    else:
        engine_ref.configure({'UCI_LimitStrength': False})
    limit = chess.engine.Limit(time=movetime_ms / 1000.0)
    # O lado limitado alterna por partida; quem move com qual motor
    # é decidido pela cor do limitado (par casado cobre os dois).
    cor_lim = engine_lim_turno['cor']
    plies = 0
    while not board.is_game_over() and plies < limite_plies:
        engine = engine_lim if board.turn == cor_lim else engine_ref
        result = engine.play(board, limit, info=chess.engine.INFO_NONE)
        if result.move is None or not board.is_legal(result.move):
            break
        board.push(result.move)
        plies += 1
    if board.is_checkmate():
        # Quem está em xeque-mate perdeu; board.turn é o lado mate.
        return 1.0 if board.turn != cor_lim else 0.0
    resultado = board.result()
    if resultado == '1-0':
        return 1.0 if cor_lim == chess.WHITE else 0.0
    if resultado == '0-1':
        return 1.0 if cor_lim == chess.BLACK else 0.0
    return 0.5


# A cor do lado limitado é parâmetro da partida; variável de módulo
# simples para não mudar a assinatura curta usada no laço principal.
engine_lim_turno = {'cor': chess.WHITE}


def elo_do_placar(score, n):
    """Diferença de Elo do placar (suavizado) + intervalo aprox. de 95%."""
    s = (score + 0.5) / (n + 1.0)
    elo = 400.0 * math.log10(s / (1.0 - s))
    # Erro padrão do placar binomial; deriva da logística no ponto.
    se = math.sqrt(max(s * (1.0 - s), 1e-9) / max(n, 1))
    derivada = 400.0 / (math.log(10.0) * s * (1.0 - s)) if 0 < s < 1 else 0.0
    return elo, 1.96 * se * derivada


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--stockfish', default=os.environ.get('STOCKFISH_PATH')
                        or shutil.which('stockfish') or '')
    parser.add_argument('--levels', default='1350,1700,2100,2500,2900')
    parser.add_argument('--ref-elo', type=int, default=2100,
                        help='UCI_Elo do adversário comum (0 = ilimitado)')
    parser.add_argument('--games-per-level', type=int, default=8)
    parser.add_argument('--movetime-ms', type=int, default=60)
    parser.add_argument('--seed', type=int, default=20261213)
    parser.add_argument('--out', default='')
    args = parser.parse_args()
    if not args.stockfish or not os.path.exists(args.stockfish):
        sys.exit('Binário do Stockfish não encontrado: %r '
                 '(use --stockfish ou STOCKFISH_PATH).' % args.stockfish)
    niveis = [int(x) for x in args.levels.split(',') if x.strip()]
    rng = random.Random(args.seed)
    # Um par casado por abertura: cada FEN é jogada duas vezes, uma
    # com o limitado de brancas e outra de pretas.
    pares = max(1, args.games_per_level // 2)
    aberturas = [abertura_aleatoria(rng) for _ in range(pares)]

    engine_lim = chess.engine.SimpleEngine.popen_uci(args.stockfish)
    engine_ref = chess.engine.SimpleEngine.popen_uci(args.stockfish)
    try:
        linhas = []
        for elo in niveis:
            score = 0.0
            n = 0
            for fen in aberturas:
                for cor in (chess.WHITE, chess.BLACK):
                    engine_lim_turno['cor'] = cor
                    score += jogar(engine_lim, engine_ref, fen, elo,
                                   args.ref_elo, args.movetime_ms)
                    n += 1
            elo_med, margem = elo_do_placar(score, n)
            linhas.append({'uci_elo': elo, 'jogos': n, 'placar': score,
                           'elo_vs_referencia': round(elo_med, 1),
                           'margem_95': round(margem, 1)})
            print('UCI_Elo %4d: placar %4.1f/%d  Elo vs referência %+.0f (±%.0f)'
                  % (elo, score, n, elo_med, margem), flush=True)
    finally:
        engine_lim.quit()
        engine_ref.quit()

    # Espaçamento medido entre níveis vizinhos vs nominal.
    espacos = []
    for a, b in zip(linhas, linhas[1:]):
        espacos.append({
            'de': a['uci_elo'], 'para': b['uci_elo'],
            'nominal': b['uci_elo'] - a['uci_elo'],
            'medido': round(b['elo_vs_referencia'] - a['elo_vs_referencia'], 1),
        })
    relatorio = {'movetime_ms': args.movetime_ms, 'seed': args.seed,
                 'ref_elo': args.ref_elo,
                 'niveis': linhas, 'espacamentos': espacos}
    print(json.dumps(relatorio, ensure_ascii=False, indent=1))
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            json.dump(relatorio, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
