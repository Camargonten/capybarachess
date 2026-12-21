"""Beta 167 (frente frontend): 300#293 — z-index nomeados.

As 36 declaracoes de z-index dos CSS do projeto (26 no
capybara-beta.css, 8 nos <style> inline e 2 em style= do replay;
capybara-custom.css nao tinha nenhuma) viraram var(--z-*) com 27
variaveis definidas uma unica vez no :root do capybara-beta.css,
com os MESMOS valores numericos de antes. So nomeia, nao
normaliza: z-index de contextos de empilhamento diferentes nao
sao comparaveis, entao valores iguais em contextos diferentes
ganharam nomes diferentes (ex.: --z-guide e --z-study-promotion,
ambos 80; --z-focus-exit e --z-notifications, ambos 70).

Prova de cascata identica: o mapa ordenado (fonte, seletor com
contexto @media, valor resolvido, important) das 36 declaracoes
esta pinnado abaixo com os valores de antes da tokenizacao e o
teste resolve cada var() e compara — mesma ordem, mesmos valores,
mesmo unico !important (.board-piece-dragging, contra o
style.zIndex que o JS escreve nas pecas).

Fora do escopo CSS (relatado, nao tocado): o JS escreve
el.style.zIndex = '6' na peca que desliza (e '' ao terminar), e
7 classes utilitarias Tailwind z-10/z-20/z-40 no HTML geram
z-index pela folha do Tailwind, nao pelos CSS do projeto.

Sem texto novo visivel, sem emoji, sem JS alterado nesta frente.
A regra do toast de conexao em modo foco segue byte a byte.

python tests/test_beta167_frontend.py
"""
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

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- Variaveis: definidas 1x, so no :root do beta.css --------------
# Mapa camada -> valor pinnado (valores de antes da tokenizacao).
CAMADAS = {
    '--z-local': 1, '--z-local-raised': 2, '--z-board-hint': 2,
    '--z-board-pieces': 3, '--z-board-arrows': 4, '--z-board-badge': 5,
    '--z-board-dragging': 8, '--z-start-actions': 15,
    '--z-analysis-arrows': 20, '--z-replay-arrow': 30,
    '--z-replay-badge': 31, '--z-picker-menu': 40,
    '--z-replay-bars': 45, '--z-session-banner': 50,  # Ciclo 7 faixa
    '--z-game-controls': 54,
    '--z-bottom-nav': 55, '--z-more-sheet': 56,
    '--z-connection-toast': 58, '--z-language-menu': 60,
    '--z-focus-exit': 70, '--z-notifications': 70, '--z-guide': 80,
    '--z-study-promotion': 80, '--z-guide-character': 82,
    '--z-guide-panel': 83, '--z-menu-pos': 85,  # Beta 346: Menu pos-partida
    '--z-section-bar': 30,  # Beta 347: barra de acao grudada
    '--z-ui-toasts': 90, '--z-ui-dialog': 95,
    '--z-boot': 9999,
    '--z-return-menu': 3,  # Beta 294
    '--z-ban-notice': 99999,  # Ciclo 5: modal de banimento (era literal no JS)
}
inline = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S))
definicoes = re.findall(r'(--z-[a-z-]+)\s*:\s*(-?\d+)\s*;',
                        css + custom + inline)
check(Counter(nome for nome, _ in definicoes)
      == Counter({nome: 1 for nome in CAMADAS}),
      'cada --z-* definida exatamente 1x nos CSS cobertos')
check({nome: int(valor) for nome, valor in definicoes} == CAMADAS,
      'valores das camadas iguais aos de antes (31 camadas, Ciclo 7 faixa)')
check(all(nome in css for nome in CAMADAS),
      'definicoes todas no capybara-beta.css (lugar unico)')

# --- Nenhum z-index literal fora das definicoes --------------------
for nome, fonte in (('capybara-beta.css', css),
                    ('capybara-custom.css', custom),
                    ('index.html (<style> e style=)', tpl)):
    sem_comentarios = re.sub(r'/\*.*?\*/', '', fonte, flags=re.S)
    literais = re.findall(r'z-index\s*:\s*-?\d', sem_comentarios)
    check(not literais, 'sem z-index literal em ' + nome)
usos = re.findall(r'z-index\s*:\s*var\((--z-[a-z-]+)\)(\s*!important)?',
                  css + custom + tpl)
check(len(usos) == 46, '46 usos tokenizados (Beta 347: +2 barras/sticky) (antes 44: (Ciclo 7: faixa; Ciclo 6: overlay moldura) (Beta 298: faixa do link) (Beta 321: folha/timeout tokenizados) (Ciclo 5: modal de banimento) (Beta 346: Menu pos-partida)')  # Beta 186: setas fundidas (300#292)
check(all(nome in CAMADAS for nome, _ in usos),
      'todo uso aponta para camada definida')
check(sum(1 for _, imp in usos if imp) == 1,
      'unico important segue sendo o da peca arrastada')


# --- Mapa resolvido identico ao de antes ---------------------------
def parse(css_text):
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.S)
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(re.sub(r'\s+', ' ', buf.strip()))
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if body and not pre.startswith('@'):
                ctx = ' > '.join(s for s in stack if s.startswith('@'))
                rules.append((((ctx + ' :: ') if ctx else '') + pre, body))
        else:
            buf += ch
    return rules


def mapa():
    out = []
    fontes = [('beta', css), ('custom', custom)]
    fontes += [('inline', s) for s in
               re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S)]
    for nome, fonte in fontes:
        for sel, body in parse(fonte):
            for decl in body.split(';'):
                m = re.match(r'\s*z-index\s*:\s*(.+?)\s*$', decl)
                if m:
                    valor = m.group(1)
                    imp = valor.endswith('!important')
                    valor = valor.replace('!important', '').strip()
                    vm = re.fullmatch(r'var\((--z-[a-z-]+)\)', valor)
                    check(vm is not None,
                          'z-index tokenizado: %s %s' % (nome, sel))
                    out.append((nome, sel,
                                CAMADAS[vm.group(1)] if vm else None, imp))
    for tag in re.findall(r'<[^>]*style="[^"]*z-index[^"]*"[^>]*>', tpl):
        idm = re.search(r'id="([^"]+)"', tag)
        for valor in re.findall(r'z-index\s*:\s*([^;"]+)', tag):
            vm = re.fullmatch(r'var\((--z-[a-z-]+)\)', valor.strip())
            out.append(('style-attr', '#' + idm.group(1),
                        CAMADAS[vm.group(1)] if vm else None, False))
    return out


# (fonte, seletor, valor de antes, important) na ordem das folhas.
ESPERADO = [
    ('beta', '#beta-bottom-nav', 55, False),
    ('beta', '#beta-more-sheet', 56, False),
    ('beta', '@media (max-width: 767px) :: '
     '#btn-start-bot, #btn-start-game-flow', 15, False),
    ('beta', '@media (max-width: 767px) :: #in-game-controls', 54, False),
    ('beta', '@media (max-width: 767px) :: #post-game-controls', 54, False),
    ('beta', 'body.beta-focus #beta-exit-focus', 70, False),
    ('beta', '#capybara-guide', 80, False),
    ('beta', 'body.beta-game-over:not(.replay-open) #btn-menu-pos', 85, False),  # Beta 346
    ('beta', '#replay-move-badge', 5, False),
    ('beta', '#replay-best-arrow', 4, False),
    ('beta', '#study-arrow, #gambit-arrow', 20, False),  # Beta 186: fundida
    ('beta', '#board-piece-layer', 3, False),
    ('beta', '.board-piece-dragging', 8, True),
    ('beta', '#arrow-layer', 4, False),
    ('beta', '#board .legal-move-square::after', 2, False),
    ('beta', '#board .legal-capture-square::after', 2, False),
    ('beta', '#time-picker, #color-picker', 2, False),
    ('beta', '#time-menu, #color-menu', 40, False),
    ('beta', '#replay-header', 45, False),
    ('beta', '#replay-exit-bar', 45, False),
    ('beta', '#guide-tour', 80, False),
    ('beta', '#guide-capy', 82, False),
    ('beta', '#guide-panel', 83, False),
    ('beta', '@media (max-width: 767px) :: #lobby-language-menu',
     60, False),
    ('beta', '@media (max-width: 767px) :: #notifications-panel',
     70, False),
    ('beta', '.study-promotion-overlay', 80, False),
    ('beta', '@media (min-width: 1024px) :: #post-game-controls', 3, False),  # Beta 321: folha grudada no painel
    ('beta', '@media (min-width: 1024px) :: #btn-return-menu', 3, False),  # Beta 294
    ('beta', '@media (max-width: 1023px) :: #btn-return-menu', 3, False),  # Beta 294
    ('beta', '@media (max-width: 1023px) :: #timeout-back-bar:not(.hidden)', 54, False),  # Beta 321: saida do timeout fixa
    ('beta', '.frame-wrap::after', 2, False),  # Ciclo 6 overlay
    ('beta', '.z-50', 50, False),  # Ciclo 7 faixa sessao
    ('beta', '@media (max-width: 767px) :: #draw-offer-bar:not(.hidden), #takeback-request-bar:not(.hidden)', 54, False),  # Beta 347 barras fixas
    ('beta', '.section-action-bar', 30, False),  # Beta 347 barra grudada
    ('inline', '#boot-loading', 9999, False),
    ('inline', '#connection-toast', 58, False),
    ('inline', '#ui-toast-stack', 90, False),
    ('inline', '.ui-dialog', 95, False),
    ('inline', '.skin-mini-board img', 1, False),
    ('inline', '.skin-pair img', 1, False),
    ('inline', '.gift-stage', 1, False),
    ('inline', '.gift-lid', 2, False),
    ('style-attr', '#replay-best-arrow', 30, False),
    ('style-attr', '#replay-move-badge', 31, False),
]
obtido = mapa()
check(obtido == ESPERADO,
      'mapa seletor->z-index resolvido identico ao de antes '
      '(44 entradas, Beta 347: +barras/sticky; antes 42, Ciclo 7: +faixa; Ciclo 6: +overlay; Beta 346: +Menu pos)%s'
      % ('' if obtido == ESPERADO else
         ' difere: %r' % ([(a, b) for a, b in zip(obtido, ESPERADO)
                           if a != b],)))

# IDs sem duplicar (a frente nao cria nem renomeia id).
ids = re.findall(r' id="([^"]+)"', tpl)
check(len(ids) == len(set(ids)), 'sem IDs duplicados no index.html')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
