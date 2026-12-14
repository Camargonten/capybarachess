"""Beta 184 (frente frontend): 300#292/#297 + 300#300.

Uma fatoracao no beta.css, cascata identica (579 -> 578
regras nas 4 fontes, 1534 -> 1532 declaracoes textuais):

- bloco tablet (@media 768..1023px): os dois filhos do
  #game-screen tinham corpo identico (width min(92vw,640px),
  max-width 640px) em duas regras adjacentes; viraram uma
  regra so com os dois seletores. Adjacentes, mesmo corpo,
  mesma midia: nenhum vencedor muda.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1914 entradas identicas (hash
8ddbe33f... nas duas). Aqui os vencedores tocados ficam
pinnados e os totais 578/1532 travados.

Auditoria estrutural nova (300#300): atributo que falha em
silencio V, diferente das Betas 175 (pseudo), 176
(@media/unidade), 177 (var/@keyframes), 178 (scrollbar/
foco/@supports), 179 (propriedade orfa), 180 (refs ARIA),
181 (HTML descartado II), 182 (referencia/valor III) e 183
(alvo inexistente IV):
- <img> sem alt no markup estatico (leitor de tela ignora a
  imagem em silencio; o <img> de comentario JS nao conta,
  o parser trata conteudo de <script> como dado);
- role="..." com valor fora do vocabulario ARIA (o papel
  e ignorado em silencio);
- <a target="_blank"> sem rel="noopener" (a pagina aberta
  controla a origem pelo window.opener);
- atributo aria-* fora do vocabulario ARIA (a anotacao e
  ignorada em silencio);
- tabindex positivo ou nao inteiro (quebra a ordem natural
  de foco / e ignorado em silencio).

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta184_frontend.py
"""
import hashlib
import json
import os
import re
import sys
from html.parser import HTMLParser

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
check(len(winners) == 2119, 'mapa de vencedores com 2119 entradas (Beta 321: regras pos-partida/timeout) (Beta 297: rolagem rank) (Beta 294: pos-jogo sticky)')
hash_map = hashlib.sha256(json.dumps(
    {str(k): v for k, v in sorted(winners.items())},
    sort_keys=True).encode()).hexdigest()
check(hash_map.startswith('fe5844fb'),  # Beta 297: rolagem rank  # Beta 321: regras pos-partida/timeout
      'mapa de vencedores re-travado na Beta 298 (pos-jogo/game-screen)')

tablet = ('@media (min-width: 768px) and (max-width: 1023px)',)
for sel in ('#game-screen > div:first-child', '#game-screen > .surface'):
    check(winners.get((tablet, sel, 'width')) == 'min(92vw, 640px)',
          f'vencedor width do tablet em {sel}')
    check(winners.get((tablet, sel, 'max-width')) == '640px',
          f'vencedor max-width do tablet em {sel}')

combinada = ('#game-screen > div:first-child, #game-screen > .surface '
             '{ width: min(92vw, 640px); max-width: 640px; }')
check(css.count(combinada) == 1, 'regra combinada do tablet uma vez')
check(css.count('width: min(92vw, 640px)') == 1,
      'corpo gemeo uma vez so no beta.css')

total_regras = 0
total_decls = 0
for _name, text in fontes:
    for _ctx, _sel, body in parse(text):
        total_regras += 1
        total_decls += sum(1 for d in body.split(';') if ':' in d)
check(total_regras == 620, '620 regras (Beta 321: folha/timeout) (Beta 298) (Beta 297: lista rola com a pagina no celular) nas 4 fontes (Beta 294)')  # Beta 185: -2 regras (fusoes modo foco/cabecalho)
check(total_decls == 1669, '1669 declaracoes (Beta 321) (Beta 298) nas 4 fontes')

# --- auditoria estrutural V: atributo que falha em silencio ------------
VALID_ROLES = {
    'alert', 'alertdialog', 'application', 'article', 'banner',
    'button', 'cell', 'checkbox', 'columnheader', 'combobox',
    'complementary', 'contentinfo', 'definition', 'dialog',
    'directory', 'document', 'feed', 'figure', 'form', 'grid',
    'gridcell', 'group', 'heading', 'img', 'link', 'list',
    'listbox', 'listitem', 'log', 'main', 'marquee', 'math', 'menu',
    'menubar', 'menuitem', 'menuitemcheckbox', 'menuitemradio',
    'navigation', 'none', 'note', 'option', 'presentation',
    'progressbar', 'radio', 'radiogroup', 'region', 'row',
    'rowgroup', 'rowheader', 'scrollbar', 'search', 'searchbox',
    'separator', 'slider', 'spinbutton', 'status', 'switch', 'tab',
    'table', 'tablist', 'tabpanel', 'term', 'textbox', 'timer',
    'toolbar', 'tooltip', 'tree', 'treegrid', 'treeitem',
}
VALID_ARIA = {
    'aria-activedescendant', 'aria-atomic', 'aria-busy',
    'aria-colcount', 'aria-colindex', 'aria-colspan', 'aria-controls',
    'aria-current', 'aria-describedby', 'aria-details',
    'aria-disabled', 'aria-dropeffect', 'aria-expanded',
    'aria-flowto', 'aria-grabbed', 'aria-haspopup', 'aria-hidden',
    'aria-invalid', 'aria-keyshortcuts', 'aria-label',
    'aria-labelledby', 'aria-live', 'aria-modal', 'aria-orientation',
    'aria-owns', 'aria-posinset', 'aria-pressed', 'aria-readonly',
    'aria-relevant', 'aria-required', 'aria-roledescription',
    'aria-rowcount', 'aria-rowindex', 'aria-rowspan', 'aria-selected',
    'aria-setsize', 'aria-sort', 'aria-valuemax', 'aria-valuemin',
    'aria-valuenow', 'aria-valuetext',
}


class _Coletor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imgs = []
        self.roles = []
        self.arias = set()
        self.tabindex = []
        self.blank_rels = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == 'img':
            self.imgs.append(d)
        if 'role' in d:
            self.roles.append(d['role'])
        for nome in d:
            if nome.startswith('aria-'):
                self.arias.add(nome)
        if 'tabindex' in d:
            self.tabindex.append(d['tabindex'])
        if tag == 'a' and d.get('target') == '_blank':
            self.blank_rels.append(d.get('rel') or '')


coletor = _Coletor()
coletor.feed(tpl)

check(len(coletor.imgs) == 27, '27 <img> no markup estatico (Beta 294: capa DM)')
check(all('alt' in img for img in coletor.imgs),
      'toda <img> com alt (zero violacao)')
check(len(coletor.roles) == 109, '109 role= no markup estatico (Beta 295: coordenadas/stockfish/replay)')  # Beta 240: +8 role=option dos +4 idiomas
check(all(r in VALID_ROLES for r in coletor.roles),
      'todo role= no vocabulario ARIA')
check(len(coletor.blank_rels) == 5, '5 links target=_blank')
check(all('noopener' in rel.split() for rel in coletor.blank_rels),
      'todo target=_blank com rel=noopener')
check(coletor.arias <= VALID_ARIA,
      f'atributos aria-* no vocabulario ({len(coletor.arias)} nomes)')
check(len(coletor.tabindex) == 13, '13 tabindex no markup estatico (Beta 295)')
check(all(re.fullmatch(r'-?\d+', t) and int(t) <= 0
          for t in coletor.tabindex),
      'tabindex inteiro e nao positivo')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 184 (frontend) verde.')
