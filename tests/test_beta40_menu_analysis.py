"""Beta 40: menu pós-partida visível e análise Stockfish mais precisa."""
import os
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []
def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition: errors.append(label)
def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle: return handle.read()
html = read('templates', 'index.html', 'index.html')
post = html.index('id="post-game-controls"')
check(html.index('id="btn-return-menu"', post) < html.index('id="btn-review-game"', post),
      'Voltar ao Menu antes de Revisar partida')
check(html.count('id="btn-return-menu"') == 1, 'um único botão Voltar ao Menu pós-partida')
analysis = read('core', 'analysis.py')
# Beta 73: orçamento adaptativo em duas passadas substitui o tempo fixo
# por posição da Beta 40; a intenção (análise forte + cache invalidado
# + teoria fora da média) continua conferida aqui.
check('ANALYSIS_TOTAL_BUDGET_SECONDS = 42.0' in analysis, 'orçamento total fechado')
check('ANALYSIS_FIRST_PASS_MULTIPV = 5' in analysis, 'MultiPV=5 na varredura')
check('ANALYSIS_REFINEMENT_MULTIPV = 8' in analysis, 'MultiPV=8 no refinamento')
check('PRECISION_VERSION = 87' in analysis, 'cache antigo invalidado')  # Beta 219: precisao nova
check('not ctx.in_book' in analysis, 'teoria fora da média de precisão')
if errors: raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta40 ok')
