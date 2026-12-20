"""Beta 183 (frente frontend): 300#292/#297 + 300#300.

Uma fatoracao de subconjunto comum no beta.css, cascata
identica (578 -> 579 regras nas 4 fontes, a mais e o resto
dos tabuleiros; 1536 -> 1534 declaracoes textuais, 2 a menos):

- largura/altura dos tabuleiros de Estudos/gambitos e das
  setas: #study-board/#gambit-board e #study-arrow/
  #gambit-arrow/.board-arrow-svg dividiam width/height 100%;
  o comum virou uma regra so na posicao dos tabuleiros e o
  resto de cada grupo ficou em regra propria, na ordem de
  sempre (touch-action nos tabuleiros; position/inset/
  pointer-events nas setas). Entre as posicoes so ha o
  comentario da Beta 176, nenhuma regra mira nos cinco.

Prova de cascata (feita na rodada, antes/depois com o mapa
em /tmp): mapa vencedor por (contexto, seletor, propriedade)
nas 4 fontes na ordem de carga, 1914 entradas identicas
(hash d1346dad... nas duas): zero adicionada, zero removida,
zero alterada. Aqui os vencedores tocados e os concorrentes
ficam pinnados, a fatoracao e UMA regra comum so e o resto
touch-action dos tabuleiros vira gemeo da regra
button/select/input (mesma declaracao unica), dupla agora
pinnada nos testes das Betas 175 a 182.

Auditoria estrutural nova (300#300): alvo que nao existe e
falha em silencio IV, diferente das Betas 175 (IDs de
getElementById), 177 (var/animation), 180 (refs ARIA),
181 (HTML descartado) e 182 (handler/evento/arquivo):
- id="" duplicado no markup estatico do template (o
  getElementById/querySelector acha so o primeiro e o resto
  da pagina vira elemento fantasma);
- href="#ancora" do markup apontando para id inexistente
  (link morto silencioso, sem erro no console);
- <label for="id"> apontando para id inexistente (rotulo
  que nao foca o campo, clique sem efeito);
- seletor de ID literal em querySelector/querySelectorAll
  ('#id ...') e $('#id') no template e nos static/*.js cujo
  primeiro id nao existe nem no markup nem criado pelo JS
  (.id = '...', setAttribute('id', ...) ou id="..." em
  string montada pelo JS, como o #beta-bottom-nav que a
  navegacao cria na mao).

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta184_frontend.py
"""
import glob
import os
import re
from collections import Counter, defaultdict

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
        if ch in ')]':
            depth -= 1
        if ch == ',' and depth == 0:
            parts.append(cur.strip())
            cur = ''
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def decls(body):
    out = []
    for d in body.split(';'):
        if ':' in d:
            p, v = d.split(':', 1)
            out.append((p.strip(), re.sub(r'\s+', ' ', v.strip())))
    return out


def vencedor(seletor, prop, ctx=()):
    """Mesmo seletor = mesma especificidade: important, depois ordem."""
    melhor = None
    idx = 0
    for _nome, texto in fontes:
        for c, sel, body in parse(texto):
            for s in split_sel(sel):
                for p, v in decls(body):
                    idx += 1
                    if s != seletor or c != ctx or p != prop:
                        continue
                    chave = (v.endswith('!important'), idx)
                    if melhor is None or chave >= melhor[0]:
                        melhor = (chave, v)
    return melhor[1] if melhor else None


def regras_com(texto, seletor_exato, ctx):
    return [r for r in parse(texto)
            if r[1] == seletor_exato and r[0] == ctx]


# --- 1. Fatoracao ----------------------------------------------------
total = sum(len(parse(texto)) for _nome, texto in fontes)
check(total == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40 molduras/sticker-guerra -gemea; Ciclo 5: grade/selects/disabled) (Beta 298: game-screen sem ancora + pos-jogo) (Beta 297: lista rola com a pagina no celular) (Beta 292: picker-menu-up) (Beta 290) nas 4 fontes (achou %d)' % total)
total_decls = sum(len(decls(r[2])) for _nome, texto in fontes
                  for r in parse(texto))
check(total_decls == 2384,  # Ciclo 9: +2 declaracoes moldura Sakura; Ciclo 8: +2 Junina
        # Beta 298: game-screen/pos-jogo  # Beta 297: rolagem rank  # Beta 290: idioma mobile + pos-jogo tablet + queda + Ouvir
      '2384 declaracoes (Beta 345: +550 redesign; antes 1834 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token faixa; Ciclo 6: -14 c/ max-h-40 borda/outline molduras fora +overlay; Ciclo 5: +z-ban/grade/botoes/selects/disabled -clip) textuais (Beta 298) (achou %d)' % total_decls)
COMUM = ('#study-board, #gambit-board, #study-arrow, #gambit-arrow, '
         '.board-arrow-svg')
regras = regras_com(css, COMUM, ())
check(len(regras) == 1
      and decls(regras[0][2]) == [('width', '100%'), ('height', '100%')],
      'comum largura/altura numa regra so (2 declaracoes)')
check([decls(r[2]) for r in regras_com(
        css, '#study-board, #gambit-board', ())]
      == [[('touch-action', 'manipulation')]],
      'resto dos tabuleiros exato (touch-action)')
check([decls(r[2]) for r in regras_com(
        css, '#study-arrow, #gambit-arrow, .board-arrow-svg', ())]
      == [[('position', 'absolute'), ('inset', '0'),
           ('pointer-events', 'none')]],
      'resto das setas exato (sem largura/altura)')
for sel, prop, valor in (
        ('#study-board', 'width', '100%'),
        ('#gambit-board', 'height', '100%'),
        ('#study-arrow', 'width', '100%'),
        ('#gambit-arrow', 'height', '100%'),
        ('.board-arrow-svg', 'width', '100%'),
        ('#study-board', 'touch-action', 'manipulation'),
        ('#gambit-board', 'touch-action', 'manipulation'),
        ('#study-arrow', 'touch-action', None),
        ('.board-arrow-svg', 'touch-action', None),
        ('#study-arrow', 'position', 'absolute'),
        ('#gambit-arrow', 'inset', '0'),
        ('.board-arrow-svg', 'pointer-events', 'none'),
        ('#study-arrow', 'z-index', 'var(--z-analysis-arrows)'),
        ('#gambit-arrow', 'z-index', 'var(--z-analysis-arrows)'),
        ('#study-arrow', 'overflow', None),
        ('.board-arrow-svg', 'overflow', 'visible')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))
# Mapa vencedor com o mesmo tamanho da Beta 182 (1914 entradas):
# a fatoracao nao criou nem perdeu propriedade vencedora.
chaves = set()
for _nome, texto in fontes:
    for c, sel, body in parse(texto):
        for s in split_sel(sel):
            for p, _v in decls(body):
                chaves.add((c, s, p))
check(len(chaves) == 2897,  # Ciclo 9: +2 entradas moldura Sakura; Ciclo 8: +2 Junina
        # Ciclo 4  # Beta 290
      'mapa vencedor com 2897 entradas (Beta 345: +563 redesign; antes 2334 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token; Ciclo 6: -13 c/ max-h-40; Ciclo 5) (Beta 297: rolagem rank) (Beta 295: ranks) (achou %d)' % len(chaves))
# O resto dos tabuleiros e gemeo da regra de botoes (declaracao
# unica touch-action): a dupla fica pinnada aqui e nas Betas
# 175 a 182, que seguem travando o conjunto completo de gemeas.
gemeas_beta = defaultdict(list)
grupos = defaultdict(list)
for ctx, sel, body in parse(css):
    if ctx == () and decls(body):
        grupos[tuple(decls(body))].append(sel)
for _corpo, sels in grupos.items():
    if len(sels) > 1:
        gemeas_beta[_corpo].extend(sels)
check('#study-board, #gambit-board' in
      gemeas_beta.get((('touch-action', 'manipulation'),), []),
      'resto dos tabuleiros gemeo na declaracao touch-action')

# --- 2. Auditoria nova: alvo de navegacao/rotulo/seletor ------------
markup = re.sub(r'<script.*?</script>', '', tpl, flags=re.S)
markup = re.sub(r'<style.*?</style>', '', markup, flags=re.S)
ids_markup = re.findall(r'\bid="([^"]+)"', markup)
check(len(ids_markup) == len(set(ids_markup)),
      'nenhum id duplicado no markup estatico (%d ids)'
      % len(ids_markup))
conjunto_markup = set(ids_markup)
ancoras = {a for a in re.findall(r'href="#([^"]+)"', markup) if a}
check(not ancoras - conjunto_markup,
      'toda ancora href="#..." do markup resolve (%s)'
      % sorted(ancoras - conjunto_markup))
rotulos = set(re.findall(r'<label[^>]*\bfor="([^"]+)"', markup))
check(not rotulos - conjunto_markup,
      'todo label for= do markup resolve (%s)'
      % sorted(rotulos - conjunto_markup))
# IDs que o JS cria na mao ou em string montada: atribuicao .id,
# setAttribute('id', ...) e id="..." em texto de JS (estatico ou
# dos blocos <script> do template). Modelo ${...} nao e id real.
scripts_tpl = re.findall(r'<script[^>]*>(.*?)</script>', tpl, re.S)
js_textos = list(scripts_tpl)
for caminho in sorted(glob.glob(os.path.join(ROOT, 'static', '*.js'))):
    with open(caminho, encoding='utf-8') as f:
        js_textos.append(f.read())
criados = set()
for texto in js_textos:
    criados |= set(re.findall(r"\.id\s*=\s*'([^']+)'", texto))
    criados |= set(re.findall(r'\.id\s*=\s*"([^"]+)"', texto))
    criados |= set(re.findall(
        r"setAttribute\(\s*['\"]id['\"]\s*,\s*['\"]([^'\"]+)['\"]",
        texto))
    criados |= set(re.findall(r'\bid="([^"]+)"', texto))
criados = {c for c in criados
           if re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]*', c)}
check('beta-bottom-nav' in criados,
      'id criado pelo JS coletado (#beta-bottom-nav da navegacao)')
todos_ids = conjunto_markup | criados
qs_ids = set()
for texto in js_textos:
    for m in re.findall(
            r"querySelector(?:All)?\(\s*['\"]([^'\"]+)['\"]", texto):
        mm = re.match(r'#([A-Za-z0-9_-]+)', m)
        if mm:
            qs_ids.add(mm.group(1))
    for m in re.findall(r"\$\(\s*['\"]([^'\"]+)['\"]", texto):
        mm = re.match(r'#([A-Za-z0-9_-]+)', m)
        if mm:
            qs_ids.add(mm.group(1))
check(bool(qs_ids), 'seletores de ID literais encontrados (%d)'
      % len(qs_ids))
check(not qs_ids - todos_ids,
      'todo seletor #id literal resolve no markup ou no JS (%s)'
      % sorted(qs_ids - todos_ids))
ancoras_js = set()
for texto in js_textos:
    ancoras_js |= {a for a in re.findall(r'href="#([^"]+)"', texto)
                   if a}
check(not ancoras_js - todos_ids,
      'toda ancora href="#..." do JS resolve (%s)'
      % sorted(ancoras_js - todos_ids))

print('FALHAS:', errors if errors else 'nenhuma')
raise SystemExit(1 if errors else 0)
