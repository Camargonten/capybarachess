"""Beta 173 (frente frontend): 300#292/#297 + 300#300.

Lote de gemeas provado e fundido, cascata identica
(573 -> 569 regras nas 4 fontes):

- beta.css: .choice:active e .bot-card:active (scale .98)
  viraram uma regra. Nenhuma regra entre elas declara
  transform para o cartao de bot (so a transicao dele) e o
  cartao so combina com .bot-card-selected (border-color).
  As :active de Estudos seguem separadas de proposito: o
  texto da regra e pinado pelo teste da Beta 171.
- beta.css: .study-theme-icon e #guide-badge (1.45rem/1)
  viraram uma regra. #guide-badge e ID, vence classe e
  elemento em qualquer ordem, e nenhuma outra regra mira
  ele; .study-gambit-card .study-theme-icon (1.6rem,
  depois) segue vencendo o icone no cartao de gambito.
- beta.css: #game-replay-modal e o grupo #replay-board
  (touch-action pan-y) entraram na regra pan-y da Beta
  169. Entre elas so #replay-sheet declara touch-action,
  com o mesmo pan-y, e ID vence o manipulation de
  elemento em qualquer ordem.

Prova de cascata identica (feita na rodada, antes/depois):
mapa vencedor por (contexto, seletor, propriedade) nas 4
fontes na ordem de carga com 1911 entradas identicas,
zero removida/alterada; as 7 entradas novas sao so os
prefixos abaixo. Aqui os vencedores tocados ficam
pinnados e cada fusao e UMA regra so.

Correcao Safari/iPhone (300#300): backdrop-filter (6
regras: nav inferior, controles da partida e pos-jogo,
cabecalho/barra de saida do replay, painel do guia) e o
user-select das pecas nao tinham o gemeo -webkit-; o
Safari antigo ignora a forma sem prefixo, entao o
desfoque e a selecao nao existiam no iPhone. Agora cada
um tem o prefixo de mesmo valor na mesma regra (mesmo
padrao do mask-image e do #board; com valores iguais a
ordem entre prefixo e padrao nao muda a cascata).

Auditoria estrutural nova (300#300), trava classes de
regressao ainda sem trava:
- pareamento -webkit- de backdrop-filter/mask-image/
  user-select (mesmo valor, mesma regra);
- zero !important dentro de @keyframes (a especificacao
  ignora: seria declaracao morta silenciosa);
- zero classe/ID repetido no mesmo composto do seletor
  (.a.a e gambiarra de especificidade);
- valores validos: hex so 3/4/6/8 digitos, opacity
  numerica em 0..1, font-weight numerico em 1..1000;
- @media sem faixa impossivel (min-width > max-width) e
  sem feature repetida no mesmo preludio.

Sem texto novo visivel, sem emoji, sem JS alterado nesta
frente. A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta174_frontend.py
"""
import os
import re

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


def regras_com(texto, seletor_exato):
    return [r for r in parse(texto) if r[1] == seletor_exato]


# --- 1. Fusoes: uma regra so, gemeo avulso fora ---------------------
for sel in ('.choice:active, .bot-card:active, .study-theme-card:active, .study-gambit-card:active',  # Beta 186: fundida (300#292)
            '.study-theme-icon, #guide-badge'):
    check(len([r for r in regras_com(css, sel) if r[0] == ()]) == 1,
          'fusao numa regra so: %s' % sel)
for sel in ('.choice:active', '.bot-card:active',
            '.study-theme-icon', '#guide-badge',
            '#game-replay-modal'):
    check(not regras_com(css, sel), 'gemeo avulso fora: %s' % sel)
# A regra pan-y fundida contem os 9 seletores, uma vez cada.
pan = [r for r in parse(css) if decls(r[2]) == [('touch-action', 'pan-y')]
       and '#game-screen' in split_sel(r[1])]
check(len(pan) == 1 and split_sel(pan[0][1]) == [
        '#game-screen', 'body.beta-game-over #board',
        'body.beta-game-over #board-piece-layer',
        'body.beta-game-over .board-wrap',
        'body.beta-game-over #move-notation-wrap',
        '#game-replay-modal', '#replay-board',
        '#replay-board .square-55d63', '#replay-board img'],
      'regra pan-y fundida com os 9 seletores (%s)' % (
          split_sel(pan[0][1]) if pan else pan))

for sel, prop, valor in (
        ('.choice:active', 'transform', 'scale(.98)'),
        ('.bot-card:active', 'transform', 'scale(.98)'),
        # Estudos segue separado (pinado) e com o mesmo valor.
        ('.study-theme-card:active', 'transform', 'scale(.98)'),
        ('.study-gambits-card:active', 'transform', 'scale(.99)'),
        ('.study-theme-icon', 'font-size', '1.45rem'),
        ('.study-theme-icon', 'line-height', '1'),
        ('#guide-badge', 'font-size', '1.45rem'),
        ('#guide-badge', 'line-height', '1'),
        # Especificidade maior segue vencendo em qualquer ordem.
        ('.study-gambit-card .study-theme-icon', 'font-size',
         '1.6rem'),
        ('#game-screen', 'touch-action', 'pan-y'),
        ('body.beta-game-over #board', 'touch-action', 'pan-y'),
        ('#game-replay-modal', 'touch-action', 'pan-y'),
        ('#replay-board', 'touch-action', 'pan-y'),
        ('#replay-board .square-55d63', 'touch-action', 'pan-y'),
        ('#replay-board img', 'touch-action', 'pan-y'),
        ('#replay-sheet', 'touch-action', 'pan-y'),
        ('#replay-moves', 'touch-action', 'pan-y'),
        ('#board', 'touch-action', 'none'),
        ('button', 'touch-action', 'manipulation'),
        ('#study-board', 'touch-action', 'manipulation'),
        # Prefixos novos e formas padrao intactas.
        ('#beta-bottom-nav', '-webkit-backdrop-filter',
         'blur(10px)'),
        ('#beta-bottom-nav', 'backdrop-filter', 'blur(10px)'),
        ('#guide-panel', '-webkit-backdrop-filter', 'blur(12px)'),
        ('#guide-panel', 'backdrop-filter', 'blur(12px)'),
        ('.board-piece', '-webkit-user-select', 'none'),
        ('.board-piece', 'user-select', 'none')):
    check(vencedor(sel, prop) == valor,
          'vencedor %s %s = %s' % (sel, prop, valor))
M767 = ('@media (max-width: 767px)',)
for sel in ('#in-game-controls', '#post-game-controls'):
    check(vencedor(sel, '-webkit-backdrop-filter', M767)
          == 'blur(10px)'
          and vencedor(sel, 'backdrop-filter', M767) == 'blur(10px)',
          'vencedor %s backdrop pareado no mobile' % sel)

# --- 2. Auditoria nova ----------------------------------------------
# Pareamento Safari: prefixo de mesmo valor na mesma regra.
PAREADAS = ('backdrop-filter', 'mask-image', 'user-select')
for nome, texto in fontes:
    sem_par, total = [], 0
    for ctx, sel, body in parse(texto):
        if any(c.startswith('@keyframes') for c in ctx):
            continue
        ds = decls(body)
        for i, (p, v) in enumerate(ds):
            if p not in PAREADAS:
                continue
            total += 1
            pares = [j for j, (p2, v2) in enumerate(ds)
                     if p2 == '-webkit-' + p and v2 == v]
            if not pares:
                sem_par.append((sel, p))
    check(not sem_par,
          '%s: backdrop/mask/user-select com gemeo -webkit- %s'
          % (nome, sem_par))
    if nome == 'beta':
        # Beta 177: controles e barras do replay fundiram o
        # backdrop comum (6 -> 4 regras), total 7 -> 5.
        check(total == 5,
              'beta: 5 declaracoes pareadas (4 backdrop + 1 '
              'user-select), achou %d' % total)

for nome, texto in fontes:
    kf_imp, dup_token, hex_ruim, valor_ruim = [], [], [], []
    for ctx, sel, body in parse(texto):
        ds = decls(body)
        if any(c.startswith('@keyframes') for c in ctx):
            kf_imp += [(sel, p) for p, v in ds
                       if v.endswith('!important')]
            continue
        for s in split_sel(sel):
            # Token repetido no mesmo composto (.a.a, #x#x).
            for comp in re.split(r'\s*[>+~]\s*|\s+', s):
                toks = re.findall(r'[.#][\w-]+',
                                  re.sub(r'\[[^\]]*\]', '', comp))
                if len(toks) != len(set(toks)):
                    dup_token.append(s)
        for p, v in ds:
            for h in re.findall(r'#([0-9a-fA-F]+)\b', v):
                if len(h) not in (3, 4, 6, 8):
                    hex_ruim.append((sel, p, v))
            limpo = v.replace('!important', '').strip()
            if p == 'opacity':
                try:
                    if not 0 <= float(limpo) <= 1:
                        valor_ruim.append((sel, p, v))
                except ValueError:
                    valor_ruim.append((sel, p, v))
            if (p == 'font-weight' and re.fullmatch(r'\d+', limpo)
                    and not 1 <= int(limpo) <= 1000):
                valor_ruim.append((sel, p, v))
    check(not kf_imp,
          '%s: zero !important em @keyframes %s' % (nome, kf_imp))
    check(not dup_token,
          '%s: zero classe/ID repetido no composto %s'
          % (nome, dup_token))
    check(not hex_ruim,
          '%s: hex so 3/4/6/8 digitos %s' % (nome, hex_ruim))
    check(not valor_ruim,
          '%s: opacity 0..1 e font-weight 1..1000 %s'
          % (nome, valor_ruim))
    # @media: faixa possivel e feature sem repetir no preludio.
    impossivel, feature_dup = [], []
    sem_comentarios = re.sub(r'/\*.*?\*/', '', texto, flags=re.S)
    for m in re.findall(r'@media[^{]+', sem_comentarios):
        mn = re.search(r'min-width:\s*(\d+)px', m)
        mx = re.search(r'max-width:\s*(\d+)px', m)
        if mn and mx and int(mn.group(1)) > int(mx.group(1)):
            impossivel.append(m.strip())
        feats = re.findall(r'\(([\w-]+):', m)
        if len(feats) != len(set(feats)):
            feature_dup.append(m.strip())
    check(not impossivel,
          '%s: @media sem faixa impossivel %s' % (nome, impossivel))
    check(not feature_dup,
          '%s: @media sem feature repetida %s' % (nome, feature_dup))

# Seguranca intacta: nenhum JS alterado nesta frente.
check(tpl.count('escapeHtml(') > 200,
      'escapeHtml presente (%d usos)' % tpl.count('escapeHtml('))
ids_html = re.findall(r' id="([^"]+)"', tpl)
check(len(ids_html) == len(set(ids_html)),
      'sem IDs duplicados no index.html')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
