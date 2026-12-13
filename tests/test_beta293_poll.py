"""Beta 293 itens 1-3: poll leve na minha vez, timeout e fins completos.

Reproduzido antes: tickTakeback e pollFirstMoveState chamavam /state
sem history_len/history_sig/avatar_hash (historico inteiro + avatar
base64 a cada 2 s/4 s), sem timeout no tickTakeback (tbBusy preso) e
com lista de fins menor que FINISHED_STATUSES do servidor.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(root(), *parts), encoding='utf-8') as fh:
        return fh.read()


html = read('templates', 'index.html', 'index.html')


def fn(name):
    start = html.index(f'function {name}(')
    end = html.index('\n        function ', start + 10)
    return html[start:end]


tb = fn('tickTakeback')
fm = fn('pollFirstMoveState')
draw = fn('renderDrawUi')
takeback_ui = fn('renderTakebackUi')

check('pollFetchState(gid)' in tb and 'fetch(`/game/' not in tb,
      'tickTakeback usa pollFetchState (leve, timeout 5 s)')
check('pollFetchState(gid)' in fm and 'fetch(`/game/' not in fm,
      'pollFirstMoveState usa pollFetchState')
check('if (!r.ok)' in tb and 'if (!response.ok)' in fm,
      'r.ok conferido nas duas consultas')
check('state.history_len' in tb and 'history_unchanged ? currentGameHistory' in tb,
      'history_len + historico local quando unchanged')
check('state.history)' not in draw and 'state.history ||' not in draw
      and 'state.history' not in takeback_ui,
      'renderDrawUi/renderTakebackUi sem depender de state.history')
check('.finally(() => { tbBusy = false; })' in tb,
      'finally libera tbBusy (item 2)')

server = read('blueprints', 'game.py')
block = server[server.index('FINISHED_STATUSES'):server.index('})', server.index('FINISHED_STATUSES'))]
finished = set(re.findall(r"'([a-z_]+)'", block))
missing = [s for s in sorted(finished) if f"'{s}'" not in tb]
check(not missing, f'lista de fins completa no cliente (faltam: {missing})')
check("state.status === 'aborted'" in tb and 'stopFirstMoveGuard(true)' in tb,
      'aborted com mesmo tratamento de applyFirstMoveState')

# Item 4: FEN en passant chess.js (grava e3) vs python-chess (grava -).
check('function samePosition(fenA, fenB)' in html, 'samePosition existe (item 4)')
check('state.fen !== game.fen()' not in html and 'fenBeforeServer !== data.fen' not in html,
      'sem comparacao crua de FEN nos polls/apply')
check(html.count('samePosition(state.fen, game.fen())') == 4,
      '4 comparacoes de poll/sync usam samePosition')

print('ERROS:', errors if errors else 'nenhum')
sys.exit(1 if errors else 0)
