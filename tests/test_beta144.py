"""Beta 144: avaliacao (empate automatico na heuristica), sessao/
remember separados (500#34), nomes claros da analise (300#201),
consultas calibrated descartadas e ramo de cor morto (300#36) e
regra do relogio na promocao/confirmacao (500#441).

Reproduzido antes: com relogio de meios-lances em 149 e dama a mais,
a heuristica punha lance de dama (empate pelos 75 lances) no topo
com cp de material cheio e o mineral saia "melhor"; o lance de peao
que zerava o relogio ficava fora dos candidatos.
DATABASE_PATH=/tmp/beta144.db python3 tests/test_beta144.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- Avaliacao/minerais: empate automatico na heuristica -----------
import chess  # noqa: E402
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, _build_contexts, _heuristic_evaluation,
    _position_features, classify_move, effective_loss)

check(PRECISION_VERSION == 88, 'PRECISION_VERSION 12 (beta147) invalida cache antigo')


def context_of(fen, uci):
    board = chess.Board(fen)
    move = chess.Move.from_uci(uci)
    after = board.copy()
    after.push(move)
    return _build_contexts(
        [board, after], [move], [uci],
        [_heuristic_evaluation(board), _heuristic_evaluation(after)],
        [_position_features(board), _position_features(after)], [None])[0]


# Brancas ganhando, relogio em 149: so lance de peao/captura mantem.
FEN_W = '6k1/8/Q7/8/8/8/7P/6K1 w - - 149 80'
ev = _heuristic_evaluation(chess.Board(FEN_W))
check(ev['candidates'][0]['uci'] == 'h2h3'
      and ev['candidates'][0]['cp'] == 1000,
      'heuristica poe lance de peao (zera relogio) como melhor')
check(all(c['cp'] == 0 for c in ev['candidates'][2:]),
      'lances que disparam 75 lances valem empate (cp 0)')
ctx = context_of(FEN_W, 'a6a1')
check(effective_loss(ctx) >= 30.0 and classify_move(ctx) == 'capivara',
      'empatar posicao ganha pela regra dos 75 nao e rubi')
ctx = context_of(FEN_W, 'h2h3')
check(ctx.rank == 1 and effective_loss(ctx) == 0.0
      and classify_move(ctx) == 'melhor',
      'lance que mantem a vitoria e o melhor')
# Espelho pretas.
FEN_B = '6k1/7p/8/8/8/8/q7/6K1 b - - 149 80'
ev = _heuristic_evaluation(chess.Board(FEN_B))
check(ev['candidates'][0]['cp'] == -1000
      and all(c['cp'] == 0 for c in ev['candidates'][2:]),
      'espelho pretas: peao mantem, dama empata (cp 0)')
ctx = context_of(FEN_B, 'a2a1')
check(classify_move(ctx) == 'capivara',
      'pretas empatando posicao ganha tambem e capivara')
# Mate em 1 continua tendo precedencia sobre o empate automatico:
# relogio em 149 mas ha mate em 1 (Re1-e8# nao e lance reversivel?
# torre da mate; mate vence o empate na regra dos 75).
FEN_MATE = '6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 149 80'
ev = _heuristic_evaluation(chess.Board(FEN_MATE))
check(ev['candidates'][0]['uci'] == 'e1e8'
      and ev['candidates'][0]['mate'] == 1,
      'mate em 1 tem precedencia sobre empate automatico')

# --- 500#34: sessao e remember com vidas separadas ------------------
# Padroes em processo limpo (sem env herdado).
out = subprocess.run(
    [sys.executable, '-c',
     'from core.config import SESSION_LIFETIME_DAYS, REMEMBER_LIFETIME_DAYS;'
     'print(SESSION_LIFETIME_DAYS, REMEMBER_LIFETIME_DAYS)'],
    cwd=ROOT, capture_output=True, text=True,
    env={k: v for k, v in os.environ.items()
         if k not in ('SESSION_LIFETIME_DAYS', 'REMEMBER_LIFETIME_DAYS')})
check(out.stdout.strip() == '30 180',
      f'padroes sessao 30d / remember 180d ({out.stdout.strip()!r})')
out = subprocess.run(
    [sys.executable, '-c',
     'from core.config import SESSION_LIFETIME_DAYS, REMEMBER_LIFETIME_DAYS;'
     'print(SESSION_LIFETIME_DAYS, REMEMBER_LIFETIME_DAYS)'],
    cwd=ROOT, capture_output=True, text=True,
    env={**os.environ, 'SESSION_LIFETIME_DAYS': '7',
         'REMEMBER_LIFETIME_DAYS': '9999'})
check(out.stdout.strip() == '7 365',
      f'envs independentes com teto 365 ({out.stdout.strip()!r})')
auth_sessions = read('core', 'auth_sessions.py')
check('max_age=REMEMBER_LIFETIME_DAYS' in auth_sessions
      and 'now - started > SESSION_LIFETIME_DAYS' in auth_sessions
      and 'now - born > REMEMBER_LIFETIME_DAYS' in auth_sessions,
      'cookie/familia pelo remember, sessao pelo teto curto')
check('SESSION_LIFETIME_DAYS=30' in read('.env.example')
      and 'REMEMBER_LIFETIME_DAYS=180' in read('.env.example'),
      '.env.example documenta os dois prazos')

# Cookie remember carrega o prazo do remember (180d), nao o da sessao.
os.environ.setdefault('DATABASE_PATH', '/tmp/beta144.db')
from xadrez import create_app  # noqa: E402
from core.auth_sessions import set_remember_cookie  # noqa: E402
from core.config import REMEMBER_LIFETIME_DAYS  # noqa: E402
from flask import Response  # noqa: E402

app = create_app()
app.config['TESTING'] = True
with app.test_request_context('/'):
    resp = set_remember_cookie(Response('ok'), 'token-de-teste')
    cookie = resp.headers.get('Set-Cookie', '')
check(f'Max-Age={REMEMBER_LIFETIME_DAYS * 24 * 60 * 60}' in cookie,
      'cookie remember com Max-Age do remember (180d)')

# --- 300#201: so nomes claros na emissao; cache antigo aceito -------
analysis_src = read('core', 'analysis.py')
check("'win_before':" not in analysis_src
      and "'cp_after':" not in analysis_src
      and "'expected_best':" in analysis_src
      and "'cp_next_best':" in analysis_src,
      'payload da analise sem nomes legados enganosos')
game_src = read('blueprints', 'game.py')
check("item.get('expected_best', item.get('win_before'))" in game_src
      and "item.get('expected_played', item.get('win_after'))" in game_src,
      'validador de cache aceita nome novo ou legado')
html = read('templates', 'index.html', 'index.html')
check('m.expected_best = m.win_before' in html
      and 'reviewed.expected_played' in html
      and html.count("chance:'") == 11,
      'cliente normaliza cache antigo, usa nome novo, chance em 11 idiomas (Beta 268: +4 idiomas na revisao)')

# --- 300#36: sem consulta calibrated descartada / ramo de cor morto --
check('SELECT calibrated FROM users' not in game_src
      and 'rating, calibrated, google_sub' not in game_src
      and "if color_choice == 'white':" not in game_src,
      'game.py sem calibrated descartado nem ramo de cor inalcancavel')
rating_src = read('core', 'rating.py')
# Beta 155 (300#44): calibracao 1 removida; resta 1 da semente
# Bermuda, que usa calibrated de verdade.
check(rating_src.count('SELECT rating, calibrated') == 1
      and 'calibration_games, calib_base_rating' not in rating_src,
      'rating.py vivo sem calibrated/calibration_games descartados')
check('inventory, calibrated, avatar' not in read('blueprints', 'auth.py'),
      'auth payload sem calibrated descartado')

# --- 500#441: regra do relogio + elapsed congelado ------------------
check('REGRA DO RELOGIO' in html
      and 'clientElapsedMs === null' in html
      and 'client_elapsed_ms: clientElapsedMs' in html
      and html.count('clientElapsedMs, isPremove, animDelayMs);  // Beta 93; Beta 144') == 2,
      'elapsed congela na 1a tentativa e retry reusa o mesmo valor')
# Nenhuma funcao de promocao/confirmacao reseta turnStartedAt.
for fn in ('function confirmPromotionPiece', 'function stageMoveForConfirmation',
           'function resolveConfirmMove'):
    trecho = html[html.index(fn):html.index(fn) + 1600]
    check('turnStartedAt =' not in trecho,
          f'{fn.split()[-1]} nao reseta o relogio (tempo conta)')
check('(0,25 s)' in read('DOCUMENTATION.md')
      and 'escolhendo a peça da promoção' in read('DOCUMENTATION.md'),
      'DOCUMENTATION com teto 0,25s e regra da promocao')

print(f"\n{len(errors)} falhas")
sys.exit(1 if errors else 0)
