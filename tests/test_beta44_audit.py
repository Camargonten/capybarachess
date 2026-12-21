"""Beta 44: revisão contínua — fluidez, sem emojis/dingbats como ícone,
traduções das telas principais e correções do servidor.

Rode contra um banco VAZIO/descartável:
    DATABASE_PATH=/tmp/beta44.db python3 tests/test_beta44_audit.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(condition, label):
    print(('ok   ' if condition else 'FALHA'), label)
    if not condition:
        errors.append(label)


def read(*parts):
    with open(os.path.join(BASE_DIR, *parts), encoding='utf-8') as handle:
        return handle.read()


html = read('templates', 'index.html', 'index.html')
game_py = read('blueprints', 'game.py')
user_py = read('blueprints', 'user.py')
db_py = read('core', 'db.py')
analysis_py = read('core', 'analysis.py')
beta_js = read('static', 'capybara-beta.js')
studies_js = read('static', 'capybara-studies.js')
beta_css = read('static', 'capybara-beta.css')

# Sem dingbats com cara de emoji como ícone visível (⚡ ✨ ⭐ ⏳ ⏱ ⏸).
dingbats = '⚡✨⭐⏳⏱⏸'
for label, text in [('template', html), ('capybara-beta.js', beta_js),
                    ('capybara-studies.js', studies_js)]:
    check(not any(ch in text for ch in dingbats), 'sem dingbat-emoji em ' + label)
check('⚡' not in read('core', 'constants.py'), 'brasão de clube sem glifo de emoji')
check("'icon': '●'" in analysis_py, 'carvão da análise usa glifo de texto, não ⚫')
check('<svg' in html and 'gift-reveal-title' in html, 'presente usa brilho em SVG')
check("icon === '★'" in html, 'estrela de missão desenhada em SVG')

# Telas principais traduzidas (frases já existiam nos dicionários dos 7 idiomas).
for phrase in ['Iniciar Partida Contra Bot', 'Gerar Link de Desafio Direto',
               'Partida Concluída', 'Jogar Revanche', 'Cancelar proposta',
               'Foto de perfil atualizada.', 'Copiado! ✓']:
    check(f"localizeStaticPhrase('{phrase}')" in html, 'traduz na tela: ' + phrase)

# Fluidez do frontend.
check("if (area !== 'ranks') clearInterval(window._rankTimer);" in html,
      'timer do ranking desliga ao sair de Ranks')
check('if (document.hidden) return undefined;' in html,
      'ranking não consulta com a aba escondida')
check(html.count('clearInterval(friendsGamesPollInterval)') >= 2
      and html.count('friendsGamesPollInterval = setInterval(() => { if (!document.hidden) loadFriendActiveGames().catch(() => {}); }, 15000);') == 2,  # Beta 85 + guarda document.hidden
      'poll de jogos de amigos não empilha intervalos')
check('challengeWaitInFlight' in html and 'document.hidden' in html,
      'espera de link de desafio não empilha consultas')
check('box.dataset.signature' in html, 'chat só remonta quando a conversa muda')
check('list.dataset.markup !== newMarkup' in html, 'notificações só remontam se mudou')
check('materialEl.dataset.materialSig' in beta_js, 'faixa de material não reconstrói sem mudança')
check('#post-game-controls' in beta_css and 'position: fixed' in beta_css.split('#post-game-controls')[1].split('}')[0],
      'pós-jogo fixo no celular (Voltar ao Menu sem rolar)')

# Servidor: resgate do bot com guarda, sem reconstruir histórico à toa.
# Beta 78: a guarda do resgate trocou o JSON bruto do histórico (linha
# legada nunca casava) por turno + last_move_time — anti lost-update igual.
check('history_before_move_time' in game_py and "AND CAST(turn AS TEXT) = ? AND COALESCE(last_move_time, -1) = COALESCE(?, -1)" in game_py,  # Beta 114: turn em CAST
      'resgate do bot tem guarda anti lost-update')
check('board = chess.Board(fen)' in game_py, 'resgate usa a posição atual, não o histórico inteiro')
# Ciclo 16: reconstrucao do relogio virou condicional (reuso do
# tabuleiro estrito do terminal) — mesmo except, um nivel dentro.
check('except ValueError:\n                    state_board = None' in game_py,
      'consulta de estado não derruba com histórico divergente')
ranked_status_fn = game_py.split('def ranked_queue_status')[1].split('def rematch_waiting_player')[0]
check(ranked_status_fn.count("UPDATE ranked_queue SET heartbeat_at") == 1,
      'heartbeat da fila ranqueada sem escrita duplicada')
check('_last_queue_cleanup' in db_py, 'limpeza da fila com throttle de 1 min')
# Beta 73: orçamento fechado em duas passadas substitui a divisão fixa
# por posição da Beta 44; a intenção (análise longa cabe no tempo) segue.
check('ANALYSIS_TOTAL_BUDGET_SECONDS = 30.0' in analysis_py
      and '_refinement_allocations' in analysis_py,
      'análise longa cabe no orçamento de tempo')
check('game_chat_created_idx' in db_py and 'auth_sessions_expires_idx' in db_py
      and 'games_status_type_idx' in db_py, 'índices de limpeza/busca criados')
check("password NOT LIKE 'pbkdf2:%'" in db_py, 'boot só lê senhas legadas em texto puro')
check('user_is_calibrated' not in user_py and 'partidas de calibração antes' not in user_py,
      'sem portão de calibração no servidor')

# Índices existem no banco criado.
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402

with get_db() as conn:
    names = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()}
check({'game_chat_created_idx', 'auth_sessions_expires_idx', 'games_status_type_idx'} <= names,
      'índices presentes no banco')

if errors:
    raise SystemExit(f'{len(errors)} falha(s): {errors}')
print('beta44 ok')
