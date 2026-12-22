"""Beta 346: selos MD/RF removidos, guia = Camargo, boneco nunca some.

Pedido do Gabriel (2026-12-20): tirar premiação MD e selo RF,
Capivara Guia é o Camargo, boneco às vezes some na animação.
"""
import json
import os
import re
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


from core.constants import (  # noqa: E402
    BOT_NUMBER_BY_SEAL, BOT_SEALS, GUIDE_BOT_NUMBER, GUIDE_NAME,
    GUIDE_RATING, GUIDE_SEAL, OFFICIAL_BOTS, REMOVED_BOT_SEALS)
from core.diplomas import DIPLOMAS  # noqa: E402
from core.engine import (  # noqa: E402
    bot_strength_parameters, get_bot_strength_profile)

# 1) Selos MD/RF fora da fonte única; bots 12/13 jogáveis sem selo
check('MD' not in BOT_SEALS and 'RF' not in BOT_SEALS, 'MD/RF fora de BOT_SEALS')
check(len(BOT_SEALS) == 11, f'11 selos restantes ({len(BOT_SEALS)})')
check(REMOVED_BOT_SEALS == {'MD', 'RF'}, 'REMOVED_BOT_SEALS = MD/RF')
bots = {n: (name, rating, seal) for n, name, rating, seal in OFFICIAL_BOTS}
check(bots[12] == ('Capivara Carinhosa', 2300, ''),
      'Capivara Carinhosa 2300 (pedido do Gabriel) jogável sem selo')
check(bots[13] == ('Rei da Lagoa', 1967, ''), 'Rei da Lagoa jogável sem selo')
# 2300 de verdade, nao so exibido: UCI_Elo e tier/tempo derivam do
# rating da fonte unica (era UCI_Elo 1900, tier 1850/1767 ms).
_params = bot_strength_parameters(bots[12][1])
_profile = get_bot_strength_profile(bots[12][1])
check(_params['mode'] == 'uci_elo' and _params['uci_elo'] == 2300
      and _params['blunder_chance'] == 0.0,
      f"Capivara Carinhosa joga em UCI_Elo 2300 ({_params})")
check(_profile == {'level': 13, 'rating': 2300, 'think_time_ms': 2300},
      f"Capivara Carinhosa tier 2300/2300 ms ({_profile})")
check(all(s not in BOT_NUMBER_BY_SEAL for s in ('MD', 'RF')),
      'MD/RF sem número de bot')
check(dict(DIPLOMAS and [(d[0], d[2]) for d in DIPLOMAS])['seals_all'] == 11,
      'diploma Todos os selos = 11')

# 2) Guia é o Camargo (bot 10, 2850, SP), sem duplicar
check((GUIDE_BOT_NUMBER, GUIDE_NAME, GUIDE_RATING, GUIDE_SEAL)
      == (10, 'Super GM Camargo', 2850, 'SP'), 'guia = Super GM Camargo 2850 SP (Beta 357: nome completo)')
check(bots[GUIDE_BOT_NUMBER][2] == GUIDE_SEAL, 'selo do guia é o do bot 10')

tpl = read('templates', 'index.html', 'index.html')
check('data-seal="RF"' not in tpl and 'data-seal="MD"' not in tpl,
      'grade sem data-seal RF/MD')
check('Selo RF' not in tpl and 'Selo MD' not in tpl, 'grade sem texto Selo RF/MD')
check('data-trait="Carinho e força"' in tpl
      and 'data-trait="Guardião da lagoa"' in tpl,
      'traço de personalidade no lugar do selo')
check('data-guide="1"' in tpl and 'Seu guia' in tpl,
      'etiqueta Seu guia no cartão do Camargo')
check("SP: 'Super Grande Mestre (título interno do jogo): venceu o Super GM Camargo, seu guia.'" in tpl,
      'título SP = venceu o guia')
check('venceu a Capivara Guia' not in tpl, 'sem título venceu a Capivara Guia')
check('RF:' not in tpl.split('sealDescriptions')[1].split('};')[0]
      and 'MD:' not in tpl.split('sealDescriptions')[1].split('};')[0],
      'sealDescriptions sem RF/MD')
check('Dica do Super GM Camargo (tecla H)' in tpl and 'Dica da Capivara Carinhosa' not in tpl,
      'dica é do Camargo')
check('Contra mim, sem dica.' in tpl, 'contra o Camargo sem dica (tela)')
check('Eu sou o Super GM Camargo, seu guia aqui' in tpl
      and 'bot de 2850 na grade de Bots' in tpl,
      'tutorial apresenta guia = bot 2850')
check('Super GM Camargo, seu guia (e futuro desafio)' in tpl, 'assinatura do tutorial')
check('id="guide-see-bot"' in tpl and 'Ver o Super GM Camargo nos Bots' in tpl,
      'botão Ver o Super GM Camargo nos Bots')
check('guide-identity' in tpl and 'Super GM Camargo · seu guia' in tpl,
      'cabeçalho do guia com nome')

# 3) Boneco nunca some: sem opacity 0 no posicionamento
pos = tpl.split('function positionGuideCapy')[1].split('function renderTutorialStep')[0]
check("opacity = '0'" not in pos and 'opacity = "0"' not in pos,
      'positionGuideCapy sem opacity 0')
check('guideSafePosition' in tpl and 'panelTop' in pos,
      'ponto seguro visível acima do painel')
css = read('static', 'capybara-beta.css')
check('#guide-capy.guide-compact' in css, 'CSS guide-compact')
check('Capivara guia imersiva' not in css, 'CSS sem Capivara guia')
beta_js = read('static', 'capybara-beta.js')
check("data-guide-bot', '10'" in beta_js
      and 'capybara-guide-name">Super GM Camargo' in beta_js,
      'fala imersiva com nome do Camargo')
check('Contra mim, sem dica.' in read('blueprints', 'game.py'),
      'contra o Camargo sem dica (servidor)')

# 4) Migração: linha antiga MD/RF sai de achievements e vitrine
from core.db import revoke_unearned_seals  # noqa: E402
conn = sqlite3.connect(':memory:')
conn.row_factory = sqlite3.Row
conn.executescript("""
CREATE TABLE achievements (username TEXT, seal TEXT, earned_at TEXT);
CREATE TABLE user_showcase (username TEXT, item_key TEXT, position INTEGER);
CREATE TABLE games (game_type TEXT, restored INTEGER, assisted INTEGER,
  status TEXT, winner TEXT, white_user TEXT, black_user TEXT, bot_seal TEXT);
INSERT INTO achievements VALUES ('ana','MD',NULL),('ana','RF',NULL),('ana','SP',NULL);
INSERT INTO user_showcase VALUES ('ana','seal:MD',0),('ana','seal:SP',1);
""")
# SP sem vitórias também sai pela regra antiga; MD/RF saem sempre.
revoke_unearned_seals(conn)
seals = [r[0] for r in conn.execute('SELECT seal FROM achievements')]
show = [r[0] for r in conn.execute('SELECT item_key FROM user_showcase')]
check('MD' not in seals and 'RF' not in seals, f'migração apaga MD/RF ({seals})')
check(show == ['seal:SP'], f'vitrine volta ao nicho vazio ({show})')
revoke_unearned_seals(conn)  # idempotente
check([r[0] for r in conn.execute('SELECT item_key FROM user_showcase')]
      == ['seal:SP'], 'migração idempotente')

# 5) Frases novas nos 10 idiomas
phrases = ['Guardião da lagoa', 'Carinho e força', 'Seu guia',
           'Super GM Camargo · seu guia', 'Ver o Super GM Camargo nos Bots',
           'Dica do Super GM Camargo (tecla H). Só em partidas de treino.',
           'Contra mim, sem dica.']
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    txt = read('static', 'i18n', f'{lang}.js')
    data = json.loads(re.search(r'__capybaraI18n\.\w+=(\{.*\});?\s*$',
                                 txt, re.S).group(1))
    merged = {}
    for bucket in data.values():
        merged.update(bucket)
    missing = [p for p in phrases if p not in merged]
    check(not missing, f'i18n {lang} frases novas ({missing})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
