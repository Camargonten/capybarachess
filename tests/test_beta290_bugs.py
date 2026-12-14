"""Beta 290 — bugs do teste real do Gabriel na 289 (PC + celular).

1. Delay do mate: relogio congela no terminal local, recuperacao
   nao reenvia /move terminal, liquidacao de missoes em lote
   (1 INSERT VALUES + 1 SELECT, era 102+10 round-trips).
2. Pecas do perdedor caindo: 1,9 s escalonado, depois da espada,
   skip_animation pula, reduced-motion mantido.
3. Forca dos bots: piso de busca no relogio baixo (era 1 ms),
   nunca lance aleatorio p/ bot forte/falha do motor (503/resgate),
   timeout de protocolo com margem, sono limitado pelo relogio.
4. Precisao: partida Gabriel x Fish como caso fixo (pretas bem
   abaixo de 80), forcado so sai da media se jogado, sem desconto
   duplo, harmonica 50%.
5. PGN com nick atual (display_name), nao o username antigo.
6. Voltar ao Menu visivel: sai do foco no fim, barra fixa tablet,
   painel desktop rola, seta traduzida zh/uk/tr/ar.
7. Pooler do Neon: sem options de startup no host -pooler.
8. Lista de idiomas mobile: cabecalho nao corta, lista com teto/
   rolagem/alvo 44px, fecha ao tocar fora.
9. ABC capitulo 1 com posicao inicial completa (era vazio).
10. Ouvir toggle ABC/Kids: segundo toque para, estado visual.
11. Kids/ABC nunca vazios: carregando + erro com tentar de novo.
12. Voltar visivel no topo (gambito/puzzle) e aos Estudos (ABC/Kids).
13. Login persistente: /auth/me com retry (so 401 encerra).
14. Guia Camargo de boina em tudo; avatar do bot Camargo idem.

Rode contra um banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta294.db python3 tests/test_beta294_bugs.py
"""
import json
import os
import sys
import time
from contextlib import contextmanager

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

import chess  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    if not cond:
        errors.append(label)
        print('FALHA:', label)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6)
css = read('static', 'capybara-beta.css')

# --- 1/2/6/8 cliente: estrutura e CSS -------------------------------
check('localTerminalFreeze = localBoardFinished()' in tpl,
      'mate local congela o relogio na hora')
check('!clockEnabled || !matchActive || localTerminalFreeze' in tpl,
      'advanceClocks respeita o congelamento terminal')
# Beta 293 (item 4): samePosition no lugar do FEN cru.
check('samePosition(state.fen, fenBeforeLocal) && localTerminalFreeze' in tpl,
      'recuperacao terminal so consulta estado, nao reenvia /move')
check('localTerminalFreeze ? 20000 : 9000' in tpl,
      'abort do lance terminal espera a liquidacao')
check('beta-piece-fall 1.9s' in css and '--beta-fall-delay' in css,
      'queda das pecas 1,9s escalonada')
check('fallDelay = isCheckmate ? 2900 : 350' in tpl,
      'queda comeca depois do overlay da espada')
check('!userData.skip_animation && (winner' in tpl,
      'skip_animation tambem pula a queda')
check('prefers-reduced-motion: reduce' in css
      and 'body.beta-loser-white .board-piece' in css,
      'reduced-motion desliga a queda')
check(tpl.count('CapybaraBeta.exitFocus()') >= 3
      and 'fim de partida sai do modo foco' in tpl,
      'handleGameOverState sai do foco (Voltar ao Menu visivel)')
check('body.beta-game-over #post-game-controls' in css
      and 'min-width: 768px) and (max-width: 1023px' in css,
      'barra pos-jogo fixa tambem no tablet')
check('#game-screen > .surface { overflow-y: auto' in css,
      'painel desktop rola por dentro sem cortar o pos-jogo')
for phrase in ("'← Voltar ao Menu': '← 返回菜单'",
               "'← Voltar ao Menu': '← Повернутися в меню'",
               "'← Voltar ao Menu': '← Menüye Dön'",
               "'← Voltar ao Menu': '← العودة إلى القائمة'"):
    check(phrase in tpl, f'seta Voltar ao Menu traduzida: {phrase[:30]}')
check('#lobby-header-card { overflow: visible; }' in css,
      'cabecalho nao corta a lista de idiomas')
check('#lobby-language-menu, #auth-language-menu' in css
      and 'max-height: min(70dvh, 540px)' in css
      and '#lobby-language-menu button, #auth-language-menu button' in css,
      'lista de idiomas com teto, rolagem e alvo de 44px')
check("document.addEventListener('pointerdown'" in tpl
      and 'if (!inside) closePickerMenus();' in tpl,
      'tocar fora fecha a lista de idiomas')
check(tpl.count("onclick=\"setLanguage('") >= 22,
      '11 idiomas nos dois seletores (auth + lobby)')

# --- 3 forca dos bots ------------------------------------------------
import core.engine as engine_mod  # noqa: E402
from core.engine import EngineBusyError, get_bot_move_fide  # noqa: E402

board = chess.Board()
seen = {}


class FakeEngine:
    def configure(self, options):
        seen['configure'] = options

    def play(self, _board, limit, info=None):
        seen['limit_time'] = limit.time
        move = next(iter(_board.legal_moves))

        class Result:
            pass
        result = Result()
        result.move = move
        return result


@contextmanager
def fake_stockfish(timeout=10.0, wait_timeout=2.0):
    seen['timeout'] = timeout
    yield FakeEngine()


_real_candidates = engine_mod.STOCKFISH_CANDIDATES
_real_stockfish = engine_mod.stockfish_engine
try:
    engine_mod.STOCKFISH_CANDIDATES = ('/fake/stockfish',)
    engine_mod.stockfish_engine = fake_stockfish
    # Fish com relogio baixo: piso de 250 ms, nao 1 ms.
    move, think_ms = get_bot_move_fide(board, 3000, remaining_time=10)
    check(seen['limit_time'] >= 0.25,
          f"Fish relogio baixo busca >=250ms (foi {seen['limit_time']})")
    # Beta 292: Fish 3000 e forca total. Pedir UCI_Elo=3000 quebrava
    # no Stockfish 15.1 de producao (max 2850) e o Fish nao jogava.
    check(seen['configure'].get('UCI_LimitStrength') is False
          and 'UCI_Elo' not in seen['configure'],
          'Fish 3000 configura forca total sem UCI_Elo')
    # Fish relogio cheio: busca nominal e timeout com margem.
    move, think_ms = get_bot_move_fide(board, 3000, remaining_time=600,
                                       min_think_seconds=0)
    check(seen['limit_time'] == 3.0 and seen['timeout'] >= 7.0,
          f"Fish busca 3s com timeout folgado ({seen['timeout']})")
    # Falha do motor em bot forte: EngineBusyError, nunca aleatorio.
    @contextmanager
    def broken_stockfish(timeout=10.0, wait_timeout=2.0):
        raise RuntimeError('motor morreu')
        yield  # pragma: no cover
    engine_mod.stockfish_engine = broken_stockfish
    try:
        get_bot_move_fide(board, 3000, remaining_time=600)
        check(False, 'falha do motor no Fish levanta EngineBusyError')
    except EngineBusyError:
        check(True, 'falha do motor no Fish levanta EngineBusyError')
    # Sem binario, bot forte tambem nao inventa lance.
    engine_mod.STOCKFISH_CANDIDATES = ()
    try:
        get_bot_move_fide(board, 3000, remaining_time=600)
        check(False, 'sem Stockfish o Fish nao joga aleatorio')
    except EngineBusyError:
        check(True, 'sem Stockfish o Fish nao joga aleatorio')
    # Bot fraco casual sem motor: segue jogando lance legal.
    move, _think = get_bot_move_fide(board, 500, remaining_time=600,
                                     min_think_seconds=0)
    check(move in [m.uci() for m in board.legal_moves],
          'bot fraco casual sem motor joga lance legal')
finally:
    engine_mod.STOCKFISH_CANDIDATES = _real_candidates
    engine_mod.stockfish_engine = _real_stockfish

# Sono limitado pelo relogio (bullet nao queima 4s/lance).
t0 = time.monotonic()
get_bot_move_fide(board, 500, remaining_time=60)
check(time.monotonic() - t0 < 3.2,
      'sono do bot limitado pelo relogio em bullet')

# --- 4 precisao -------------------------------------------------------
from core.analysis import (  # noqa: E402
    PRECISION_VERSION, MoveContext, _accuracy_entry,
    game_accuracies_heuristic, move_accuracy, overall_accuracy)
check(PRECISION_VERSION == 88, 'PRECISION_VERSION 88 invalida cache')
white_acc, black_acc = game_accuracies_heuristic(
    'e2e4 b7b5 f1b5 h7h6 d2d4 b8c6 g1f3 h6h5 e1g1 e7e6 d4d5 f8b4 '
    'd5c6 a8b8 c6d7 e8e7 d7c8q d8d6 c8b8 c7c5 c1g5 g8f6 d1d6'.split())
check(white_acc is not None and white_acc >= 90,
      f'Gabriel x Fish: brancas altas ({white_acc})')
check(black_acc is not None and 55 <= black_acc < 78,
      f'Gabriel x Fish: pretas bem abaixo de 80 ({black_acc})')
# Forcado nao jogado entra na media; forcado jogado sai.
ctx_missed = MoveContext(expected_best=17.6, expected_played=5.9,
                         rank=2, forced=True, legal_count=5)
check(_accuracy_entry(ctx_missed, 60.0, [50, 50, 50], 1) is not None,
      'forcado nao achado entra na media')
ctx_played = MoveContext(expected_best=17.6, expected_played=17.6,
                         rank=1, forced=True, legal_count=5)
check(_accuracy_entry(ctx_played, 100.0, [50, 50, 50], 1) is None,
      'forcado jogado sai da media')
# Sem desconto duplo: perda bruta manda na precisao.
ctx_lost = MoveContext(expected_best=5.9, expected_played=0.4, rank=3)
check(move_accuracy(5.9, 0.4, ctx_lost) < 85,
      'lance em posicao perdida nao vira precisao alta')
check(overall_accuracy([(100, 1), (34, 1)]) < 70,
      'harmonica 50% segura a gafe na media curta')

# --- 7 pooler Neon -----------------------------------------------------
import core.db_postgres as pg_mod  # noqa: E402
check(pg_mod._is_pooled_dsn(
    'postgresql://u:p@ep-x-pooler.sa-east-1.aws.neon.tech/db'),
    'detecta host -pooler do Neon')
check(not pg_mod._is_pooled_dsn(
    'postgresql://u:p@ep-x.sa-east-1.aws.neon.tech/db'),
    'host direto do Neon nao e pooler')
captured = {}


class FakePool:
    def __init__(self, minconn, maxconn, dsn, **kwargs):
        captured.update(kwargs)


_real_pool = pg_mod.psycopg2.pool.ThreadedConnectionPool
try:
    pg_mod.psycopg2.pool.ThreadedConnectionPool = FakePool
    pg_mod.PostgresPool(
        'postgresql://u:p@ep-x-pooler.sa-east-1.aws.neon.tech/db')
    check('options' not in captured,
          'pooler: sem options de startup (boot nao morre)')
    pg_mod.PostgresPool(
        'postgresql://u:p@ep-x.sa-east-1.aws.neon.tech/db')
    check('statement_timeout' in captured.get('options', ''),
          'direta: tetos de timeout mantidos')
finally:
    pg_mod.psycopg2.pool.ThreadedConnectionPool = _real_pool

# --- 5 PGN nick atual + 1 missoes em lote (integracao) ----------------
import xadrez  # noqa: E402
from _csrf_client import install as _install_csrf_client  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install_csrf_client(xadrez.app)
app.testing = True
client = app.test_client()
client.get('/auth/config')
limiter._requests.clear()
resp = client.post('/register', json={
    'username': 'Biel_Jogos_Gamer', 'password': 'Trilha!987'})
check(resp.status_code == 200, f'registro p/ teste PGN ({resp.status_code})')
limiter._requests.clear()
resp = client.post('/profile/name', json={'display_name': 'papinoelLouco'})
check(resp.status_code == 200, 'troca de nick')
history = [{'uci': u, 'san': s, 'turn': t} for u, s, t in [
    ('e2e4', 'e4', 'w'), ('e7e5', 'e5', 'b'), ('g1f3', 'Nf3', 'w'),
    ('b8c6', 'Nc6', 'b'), ('f1b5', 'Bb5', 'w'), ('a7a6', 'a6', 'b'),
    ('b5a4', 'Ba4', 'w'), ('g8f6', 'Nf6', 'b'), ('e1g1', 'O-O', 'w'),
    ('f8e7', 'Be7', 'b')]]
with get_db() as conn:
    game_id = 'beta294-pgn-game'
    cursor = conn.execute(
        "INSERT INTO games (id, creator_user, white_user, black_user, game_type, fen, history, "
        "status, winner, termination_reason, time_initial, time_increment) "
        "VALUES (?, 'Biel_Jogos_Gamer', ?, ?, 'bot', ?, ?, 'resigned', 'white', 'Desistencia', 600, 5)",
        (game_id, 'Biel_Jogos_Gamer', 'Bot: Fish',
         'r1bqk2r/1ppp1ppp/p1n2n2/4p3/B3P3/5N2/PPPP1PPP/RNBQ1RK1 b kq - 4 5',
         json.dumps(history)))
limiter._requests.clear()
resp = client.get(f'/game/{game_id}/replay')
data = resp.get_json() or {}
check(resp.status_code == 200, f'replay 200 ({resp.status_code})')
check('[White "papinoelLouco"]' in (data.get('pgn') or ''),
      'PGN usa o nick atual, nao o antigo')
check('[Black "Bot: Fish"]' in (data.get('pgn') or ''),
      'PGN do bot mantem o nome do bot')
check((data.get('game') or {}).get('white') == 'Biel_Jogos_Gamer'
      and (data.get('game') or {}).get('white_display') == 'papinoelLouco',
      'payload: white=username, white_display=nick atual')

# Missoes: lote cria as 102 linhas e credita progresso sem duplicar.
from blueprints.game import update_missions_progress  # noqa: E402
with get_db() as conn:
    completed = update_missions_progress(
        conn, 'Biel_Jogos_Gamer', 'rapid', 3000, 'win', 'white',
        'checkmate', history, game_id=game_id)
    total = conn.execute(
        "SELECT COUNT(*) AS n FROM missions WHERE username = ?",
        ('Biel_Jogos_Gamer',)).fetchone()['n']
    conn.commit()
check(total >= 100, f'missoes criadas em lote ({total})')
with get_db() as conn:
    update_missions_progress(
        conn, 'Biel_Jogos_Gamer', 'rapid', 3000, 'win', 'white',
        'checkmate', history, game_id=game_id)
    total2 = conn.execute(
        "SELECT COUNT(*) AS n FROM missions WHERE username = ?",
        ('Biel_Jogos_Gamer',)).fetchone()['n']
    conn.commit()
check(total2 == total, 'segunda liquidacao nao duplica missoes')

# --- Bugs do celular (12:01-12:03): ABC/Kids/guia/login -------------
abc_js = open(os.path.join(BASE_DIR, 'static/capybara-abc.js'),
              encoding='utf-8').read()
kids_js = open(os.path.join(BASE_DIR, 'static/capybara-kids.js'),
               encoding='utf-8').read()
studies_js = open(os.path.join(BASE_DIR, 'static/capybara-studies.js'),
                  encoding='utf-8').read()
beta_js = open(os.path.join(BASE_DIR, 'static/capybara-beta.js'),
               encoding='utf-8').read()
# 9. ABC capitulo 1: 32 pecas da posicao inicial
check("a1: 'wR'" in abc_js and "h8: 'bR'" in abc_js
      and "e1: 'wK'" in abc_js and "e8: 'bK'" in abc_js
      and 'pieces: {}' not in abc_js,
      'ABC capitulo 1 com posicao inicial completa')
# 10. Ouvir toggle nos dois, stop nos 11 idiomas
for nome, js in (('ABC', abc_js), ('Kids', kids_js)):
    check('if (speaking) { stopSpeech(); return; }' in js
          and 'paintListen' in js and "aria-pressed" in js
          and js.count('stop:') >= 11,
          f'Ouvir toggle + stop 11 idiomas ({nome})')
# 11. Kids/ABC carregando/erro/retry
check('learningAreaState' in tpl and 'learningAreaError' in tpl
      and "learningAreaError('kids-root')" in tpl
      and "learningAreaError('abc-root')" in tpl,
      'Kids/ABC com carregando e erro com tentar de novo')
# 12. Voltar no topo + aos Estudos
check('id="gambit-back-top"' in tpl and 'id="study-menu-top"' in tpl
      and 'gambit-back-top' in studies_js and 'study-menu-top' in studies_js,
      'voltar visivel no topo do gambito e do puzzle')
check("data-action=\"studies\"" in abc_js
      and "data-action=\"studies\"" in kids_js,
      'ABC/Kids com voltar aos Estudos')
# 13. Login: retry do /auth/me, so 401/403 encerra
check('tryRestore' in tpl and 'attempt < 6' in tpl
      and "credentials: 'same-origin'" in tpl,
      '/auth/me com retry na restauracao da sessao')
# 14. Guia Camargo em tudo + avatar do bot
check('camargo-guide.svg' in tpl and 'camargo-guide.svg' in beta_js
      and 'camargo-guide.svg' in kids_js
      and 'capybara-icon.svg" alt="" class="capybara-guide-img"' not in beta_js
      and 'gambit-guide-capy" src="/static/capybara-icon.svg"' not in tpl,
      'guia e o Camargo de boina (gambito, bolha, Kids)')
avatar = open(os.path.join(BASE_DIR, 'static/avatars/camargo.svg'),
              encoding='utf-8').read()
check('SUPER GM' in avatar and '#6d97bd' in avatar
      and 'avatars/camargo.svg?v=beta300' in tpl,
      'avatar do bot Camargo = bonequinho de boina, sem cache velho')
check(os.path.exists(os.path.join(BASE_DIR, 'static/camargo-guide.svg')),
      'asset camargo-guide.svg existe')


if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta294 ok')
