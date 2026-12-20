"""Beta 186 (frente frontend): 300#292/#297 + 300#300.

Quatro fatoracoes no beta.css, cascata identica (576 -> 572
regras nas 4 fontes, 1530 -> 1525 declaracoes textuais):

- scale(.98) no :active: `.choice:active, .bot-card:active` e
  `.study-theme-card:active, .study-gambit-card:active` tinham
  o mesmo corpo; viraram uma regra so;
- amarelo 700 dos textos pequenos: `.bot-card-rating` e
  `.study-theme-card small, .study-gambit-card small` tinham o
  mesmo corpo; viraram uma regra so;
- setas de analise: `#study-arrow` e `#gambit-arrow` tinham o
  mesmo z-index; viraram uma regra so;
- reduced-motion: `body, .board-wrap` e `#guide-capy` tinham
  transition: none no mesmo contexto; viraram uma regra so.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1914 entradas identicas (hash
8ddbe33f... nas duas). Aqui os vencedores tocados ficam
pinnados e os totais 572/1525 travados.

Auditoria estrutural nova (300#300): interacao que falha em
silencio VII, diferente das Betas 175-185: classe consultada
por querySelector('.classe')/getElementsByClassName que nao
existe no markup estatico nem e criada pelo JS (class= em
template, className, classList, setAttribute) — consulta
morta silenciosa, analoga ao #id literal da Beta 183. Excecoes
documentadas: legal-move-square, legal-capture-square e
square-<hash>, classes que a biblioteca chessboardjs poe nas
casas do tabuleiro em runtime (o CSS do repo as estiliza).

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta186_frontend.py
"""
import glob
import hashlib
import json
import os
import re
import sys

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
inlines = re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S)
# Ordem de carga real no <head>: inline1, custom, (Tailwind/
# chessboardjs externos), inline2, beta.css por ultimo.
fontes = [('inline1', inlines[0]), ('custom', custom),
          ('inline2', inlines[1]), ('beta', css)]

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')


def parse(css_text):
    """(contexto, seletor, corpo) de cada regra, incl. vazias."""
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.S)
    rules, buf, stack = [], '', []
    for ch in css_text:
        if ch == '{':
            stack.append(re.sub(r'\s+', ' ', buf.strip()))
            buf = ''
        elif ch == '}':
            body, buf = buf.strip(), ''
            pre = stack.pop() if stack else ''
            if not pre.startswith('@'):
                rules.append((tuple(stack), pre, body))
        else:
            buf += ch
    return rules


def split_sel(sel):
    parts, depth, cur = [], 0, ''
    for ch in sel:
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def winner_map():
    winners = {}
    for _name, text in fontes:
        for ctx, sel, body in parse(text):
            decls = {}
            for d in body.split(';'):
                if ':' in d:
                    k, v = d.split(':', 1)
                    decls[k.strip()] = re.sub(r'\s+', ' ', v.strip())
            for one in split_sel(sel):
                for k, v in decls.items():
                    winners[(ctx, one, k)] = v
    return winners


winners = winner_map()
check(len(winners) == 2897,  # Ciclo 9: +2 entradas moldura Sakura; Ciclo 8: +2 Junina
       'mapa de vencedores com 2897 entradas (Beta 345: +563 redesign Missoes/Titulos/Vitrine; antes 2334 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token; Ciclo 6: -13 c/ max-h-40; Ciclo 5) (Beta 321: regras pos-partida/timeout) (Beta 297: rolagem rank) (Beta 294: pos-jogo sticky)')
hash_map = hashlib.sha256(json.dumps(
    {str(k): v for k, v in sorted(winners.items())},
    sort_keys=True).encode()).hexdigest()
check(hash_map.startswith('2e17c89047536fd0b1906fab38e23bb200b415831a8fdf62c282b67ae1c132ad'),  # re-travado Beta 345 final (redesign juiz+cache beta345)  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); Ciclo 6: mapa molduras  # Ciclo 4: mapa atual  # re-travado ciclo 3: hash completo do mapa atual  # (antes Beta 297: rolagem rank  # Beta 321: regras pos-partida/timeout
      'mapa de vencedores re-travado no Ciclo 12 (URL c6/c9->c12 das 10 molduras classicas; contagens 861/2384/2897 (Beta 345 redesign))')
check(winners.get(((), '.study-theme-card:active', 'transform'))
      == 'scale(.98)',
      'vencedor transform do cartao de tema no :active')
check(winners.get(((), '.bot-card-rating', 'color')) == '#fcd34d',
      'vencedor color do rating do bot')
check(winners.get(((), '#gambit-arrow', 'z-index'))
      == 'var(--z-analysis-arrows)',
      'vencedor z-index da seta de gambitos')
check(winners.get((('@media (prefers-reduced-motion: reduce)',),
                   '#guide-capy', 'transition')) == 'none',
      'vencedor transition do guia em reduced-motion')

check(css.count('.choice:active, .bot-card:active, '
                '.study-theme-card:active, .study-gambit-card:active '
                '{ transform: scale(.98); }') == 1,
      'regra combinada do scale uma vez')
check(css.count('transform: scale(.98)') == 1,
      'corpo do scale uma vez so no beta.css')
check(css.count('.bot-card-rating, .study-theme-card small, '
                '.study-gambit-card small '
                '{ color: #fcd34d; font-weight: 700; }') == 1,
      'regra combinada do amarelo 700 uma vez')
check(css.count('{ color: #fcd34d; font-weight: 700; }') == 1,
      'corpo do amarelo 700 uma vez so no beta.css')
check(css.count('#study-arrow, #gambit-arrow '
                '{ z-index: var(--z-analysis-arrows); }') == 1,
      'regra combinada das setas uma vez')
check(css.count('z-index: var(--z-analysis-arrows)') == 1,
      'z-index das setas uma vez so no beta.css')
check(css.count('body, .board-wrap, #guide-capy '
                '{ transition: none; }') == 1,
      'regra combinada do reduced-motion uma vez')
check(css.count('  #guide-capy { transition: none; }\n') == 0,
      'regra gemea do guia removida')

total_regras = 0
total_decls = 0
for _name, text in fontes:
    for _ctx, _sel, body in parse(text):
        total_regras += 1
        total_decls += sum(1 for d in body.split(';') if ':' in d)
check(total_regras == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40; Ciclo 5: grade/selects/disabled) (Beta 321: folha/timeout) (Beta 298) (Beta 297: lista rola com a pagina no celular) nas 4 fontes (Beta 294)')
check(total_decls == 2384,  # Ciclo 9: +2 declaracoes moldura Sakura; Ciclo 8: +2 Junina
       '2384 declaracoes (Beta 345: +550 redesign; antes 1834 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token faixa; Ciclo 6: -14 c/ max-h-40 borda/outline molduras fora +overlay; Ciclo 5: +z-ban/grade/botoes/selects/disabled -clip) (Beta 321) (Beta 298) nas 4 fontes')

# --- auditoria estrutural VII: consulta JS por classe morta ------------
js_texts = re.findall(r'<script[^>]*>(.*?)</script>', tpl, re.S)
for path in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    # Ciclo 4 (c): particao admin (Ciclo 3) — admin.js/admin.html sao do
    # painel, nao do jogo; tab-btn/tab-panel vivem la.
    if os.path.basename(path) == 'admin.js':
        continue
    with open(path, encoding='utf-8') as f:
        js_texts.append(f.read())
js = '\n'.join(js_texts)

consultadas = set()
for m in re.finditer(r"querySelector(?:All)?\(\s*['\"`]([^'\"`]+)['\"`]",
                     js):
    for cm in re.finditer(r'\.([A-Za-z_][\w-]*)', m.group(1)):
        consultadas.add(cm.group(1))
for m in re.finditer(r"getElementsByClassName\(\s*['\"]([^'\"]+)['\"]",
                     js):
    consultadas.update(m.group(1).split())

presentes = set()
for m in re.finditer(r'class="([^"]+)"', tpl):
    presentes.update(m.group(1).split())
for m in re.finditer(r'class="([^"]+)"', js):
    presentes.update(m.group(1).split())
for m in re.finditer(r"className\s*=\s*['\"]([^'\"]+)['\"]", js):
    presentes.update(m.group(1).split())
for m in re.finditer(r"classList\.(?:add|toggle)\(\s*['\"]([^'\"]+)['\"]",
                     js):
    presentes.update(m.group(1).split())
for m in re.finditer(r"setAttribute\(\s*['\"]class['\"]\s*,\s*"
                     r"['\"]([^'\"]+)['\"]", js):
    presentes.update(m.group(1).split())


def _excecao_runtime(classe):
    # chessboardjs poe estas classes nas casas em runtime.
    return (classe in ('legal-move-square', 'legal-capture-square')
            or re.fullmatch(r'square-[0-9a-f]+', classe) is not None)


mortas = sorted(c for c in consultadas - presentes
                if not _excecao_runtime(c))
check(not mortas,
      'nenhuma classe consultada pelo JS sem elemento (%s)' % mortas)
check(consultadas, 'auditoria encontrou consultas por classe no JS')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 186 (frontend) verde.')
