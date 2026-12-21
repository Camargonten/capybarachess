"""Beta 166 (frente frontend): 300#293 — important so onde precisa.

47 declaracoes do capybara-beta.css perderam o important (67 -> 20)
porque a especificidade do seletor ja vencia TODOS os concorrentes:
regras do autor (inline/custom/beta), utilitarios Tailwind (classe
0,1,0; hover 0,2,0) e preflight. Exemplos: #btn-start-* (ID) contra
bg-amber-600/hover:bg-amber-500/text-white; display:none de IDs no
max-767px; #beta-immersion (ID) contra o flex dele mesmo;
body.beta-game-over #board (1,1,1) contra #board touch-action none
do inline (1,0,0); pares de mesma especificidade com ordem
preservada (#move-notation-wrap incondicional x max-767px).

Os 20 restantes sao provadamente necessarios e ficam travados aqui:
- #menu-settings font-size/padding: inline max-767px declara os
  dois com important (font-size: 0) — sem important aqui, o inline
  venceria no celular.
- .beta-more-wide (0,1,0): .beta-more-grid button (0,1,1) declara
  min-height/flex-direction/font-size maiores.
- [hidden] e input/select/textarea: seletor generico contra classe
  Tailwind de mesma/maior especificidade (flex, text-sm).
- reduced-motion *: animacao de qualquer seletor.
- #game-screen padding max-767px: body.beta-focus #game-screen
  padding-bottom: 96px tem especificidade maior.
- max-width da coluna do tabuleiro (landscape e max-767px): o
  landscape vence tablet/desktop posteriores de mesma
  especificidade, e o max-767px posterior vence o landscape.
- sombras no-glow/hint/threat: inline declara .selected-square
  com important.
- #board img opacity e .board-piece-dragging z-index: o JS escreve
  style.opacity/style.zIndex inline nas pecas.
- .guide-target-highlight: classe generica aplicada a elementos
  com utilitarios Tailwind de mesma especificidade.

Sem texto novo, sem emoji, sem JS/template alterado nesta frente.

python tests/test_beta166_frontend.py
"""
import glob
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


tpl = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')
custom = read('static', 'capybara-custom.css')
css_nc = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
inline = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S))
fontes_js = tpl + ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- Contagem e allowlist dos restantes ----------------------------
check(css_nc.count('!important') == 21,
      'important no beta.css: 67 -> 21 (re-travado ciclo 3)')
check(re.sub(r'/\*.*?\*/', '', custom, flags=re.S)
      .count('!important') == 0, 'custom.css sem important')


def parse(css_text):
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(buf.strip())
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if body and not pre.startswith('@'):
                rules.append((re.sub(r'\s+', ' ', pre), body))
        else:
            buf += ch
    return rules


restantes = Counter()
for sel, body in parse(css_nc):
    for decl in body.split(';'):
        if ':' in decl and decl.strip().endswith('!important'):
            restantes[(sel, decl.split(':', 1)[0].strip())] += 1
esperados = Counter({
    ('#menu-settings', 'font-size'): 1,
    ('#menu-settings', 'padding'): 1,
    ('.beta-more-wide', 'min-height'): 1,
    ('.beta-more-wide', 'flex-direction'): 1,
    ('.beta-more-wide', 'font-size'): 1,
    ('[hidden]', 'display'): 1,
    ('input, select, textarea', 'font-size'): 1,
    ('#game-screen > div:first-child', 'max-width'): 2,
    ('*, *::before, *::after', 'animation-duration'): 1,
    ('*, *::before, *::after', 'animation-iteration-count'): 1,
    ('*, *::before, *::after', 'transition-duration'): 1,
    ('#game-screen', 'padding'): 1,
    ('body.beta-no-glow .selected-square, '
     'body.beta-no-glow .premove-square', 'box-shadow'): 1,
    ('#board img', 'opacity'): 1,
    ('.board-piece-dragging', 'z-index'): 1,
    ('#board .hint-from, #board .hint-to', 'box-shadow'): 1,
    ('#board .threat-square', 'box-shadow'): 1,
    ('.guide-target-highlight', 'outline'): 1,
    ('.guide-target-highlight', 'box-shadow'): 1,
    ('#bot-speech.hidden', 'display'): 1,  # re-travado ciclo 3: 21o important provado
})
check(restantes == esperados,
      'restantes so os 21 provados %s'
      % (sorted((restantes - esperados).elements()),))

# --- Removidas seguem declaradas, sem important ---------------------
for trecho in (
        '#menu-settings::before { content: none; }',
        'nav.main-menu { display: none; }',
        'body.beta-hide-coords #board .notation-322f9 '
        '{ display: none; }',
        'body.beta-focus #game-screen > .surface, body.beta-focus #beta-immersion { display: none; }',  # Beta 185: fundido
        'background: linear-gradient(180deg, #f2c14e, #cf8a1d);',
        'color: #1c211c; border-radius: 16px;',
        '#menu-accessibility, #menu-support, #menu-settings, '
        '#install-app-btn, #lobby-header-card button[onclick="logout()"] { display: none; }',  # Beta 185: fundido
        '#play-status-pill, #play-pvp-description, '
        '#ranked-rating-note { display: none; }',
        '#friends-screen .grid '
        '{ grid-template-columns: minmax(0, 1fr); }',
        'max-height: none; overflow: hidden; }',
        '#game-screen { gap: 4px;',
        'width: 100vw; margin-left: calc(50% - 50vw);',
        '#beta-immersion, #illegal-warning { display: none; }',
        '#game-screen .surface { padding: 6px; }',
        '#in-game-controls { padding: 4px; gap: 4px; }',
        '#in-game-controls button { min-height: 44px; '
        'font-size: .75rem; padding: 4px 2px; }',
        'body.beta-no-glow #board, body.beta-no-glow '
        '#replay-board { box-shadow: none; filter: none; }',
        '#auth-screen #terms-check { width: 20px; height: 20px;',
        '#time-menu, #color-menu { z-index: var(--z-picker-menu);',
        '#illegal-warning:empty, #match-result-banner:empty '
        '{ display: none; }',
        '#beta-immersion { background: transparent; border: 0; '
        'box-shadow: none; padding: 0; margin-top: 2px;',
        '#menu-achievements { font-size: .75rem; '
        'padding-left: .55rem; padding-right: .4rem; }',
        'touch-action: pan-y;',
        'max-height: none;\n  overflow: visible;',
        'body.replay-open { overflow: hidden; }',
        '#lobby-header-card { align-items: stretch; }',
        'flex-wrap: wrap;\n    justify-content: center;\n'
        '    overflow: visible;',
        'min-height: 96px;\n    max-height: 180px;\n'
        '    overflow-y: auto;'):
    check(trecho in css_nc, 'sem important fica: ' + trecho[:52])
check('Beta 166 (300#293)' in css, 'comentario Beta 166 no beta.css')

# --- Evidencia dos concorrentes que obrigam os 20 a ficar -----------
check('#menu-settings { font-size: 0 !important; '
      'padding: 0 .6rem !important; }' in inline,
      'inline important do #menu-settings (motivo de ficar)')
# Beta 180: flex-direction foi para a regra comum com a barra
# inferior; min-height/font-size seguem na regra da grade. Os dois
# corpos juntos continuam vencendo .beta-more-wide sem important.
_grid_comum = re.search(
    r'#beta-bottom-nav button, \.beta-more-grid button \{([^}]*)\}',
    css_nc)
_grid_btn = re.search(r'\n\.beta-more-grid button \{([^}]*)\}', css_nc)
check(_grid_comum is not None and _grid_btn is not None
      and 'flex-direction: column;' in _grid_comum.group(1)
      and all(t in _grid_btn.group(1) for t in
              ('min-height: 72px;', 'font-size: .78rem;')),
      '.beta-more-grid button vence .beta-more-wide sem important')
check('body.beta-focus #game-screen { padding-bottom: 96px; }'
      in css_nc, 'foco padding-bottom maior (motivo do padding ficar)')
check('#board .selected-square, #replay-board .selected-square {'
      in inline
      and 'box-shadow: inset 0 0 0 4px #fbbf24 !important;'
      in inline, 'inline selected-square important (sombras ficam)')
# Ciclo 4 (b) exato: opacity 5 = guia 1 (limpar inline, Beta 346:
# boneco nunca some, os 2 opacity 0 do guia sairam) + drag 3 + textarea 1.
check(fontes_js.count('style.opacity') == 5
      and fontes_js.count('style.zIndex') == 3,
      'JS escreve opacity/zIndex inline (guia/drag/textarea)')
# Ordem do par max-width: landscape antes do max-767px.
check(css_nc.index('max-width: min(96vw, 72dvh) !important')
      < css_nc.index('max-width: 100vw !important')
      < css_nc.index('max-width: 640px'),
      'ordem landscape < max-767px < tablet no max-width')

# --- Nenhum estilo inline nos elementos tocados ---------------------
# (estilo inline normal venceria declaracao sem important)
for id_ in ('menu-accessibility', 'menu-support', 'menu-settings',
            'play-status-pill', 'play-pvp-description',
            'ranked-rating-note', 'btn-start-bot',
            'btn-start-game-flow', 'beta-immersion',
            'illegal-warning', 'match-result-banner', 'terms-check',
            'time-menu', 'color-menu', 'menu-achievements',
            'in-game-controls', 'friends-screen', 'lobby-header-card',
            'move-notation-wrap', 'board', 'replay-board'):
    tag = re.search(r'<[^>]*id="%s"[^>]*>' % id_, tpl)
    check(tag is not None and 'style=' not in tag.group(0)
          if id_ != 'replay-board' else
          tag is not None
          and 'style="width:100%;height:100%"' in tag.group(0),
          'sem style inline conflitante: #' + id_)
# JS nao escreve as propriedades removidas via style.* generico novo:
# display so no fallback de skin (previousElementSibling).
# Ciclo 4 (b) exato: display 4 = 2 fallback de skin + 2 modal de banimento.
check(fontes_js.count('style.display') == 4
      and fontes_js.count("previousElementSibling.style.display") == 2
      and fontes_js.count('modal.style.display') == 2,
      'style.display so no fallback de skin + modal de banimento')
for prop in ('touchAction', 'gridTemplateColumns', 'alignItems',
             'flexWrap', 'justifyContent', 'minHeight',  # Beta 292: maxHeight so no picker
             'fontSize', 'overflow'):
    check(('style.' + prop) not in fontes_js,
          'JS nao escreve style.' + prop)

# Seguranca intacta: nenhum JS/template alterado nesta frente.
check(tpl.count('escapeHtml(') == 351, 'escapeHtml intacto (351, Beta 346 re-travado; antes 341/325, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 6: -2 vazios ilustrados sem escape duplicado, tudo escapado)')
check(tpl.count('innerHTML') == 105, 'innerHTML auditado (105, Beta 346 re-travado; antes 101/99, Ciclo 13: +2 placeholder secao adiada; re-travado ciclo 7: +2 limpezas vazias DM/cache; ciclo 6: +1 emptyStateNode)')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
