"""Beta 185 (frente frontend): 300#292/#297 + 300#300.

Duas fatoracoes no beta.css, cascata identica (578 -> 576
regras nas 4 fontes, 1532 -> 1525 declaracoes textuais):

- modo foco: `body.beta-focus #game-screen > .surface` e
  `body.beta-focus #beta-immersion` tinham o mesmo corpo
  (display: none) em regras adjacentes; viraram uma regra so
  com os dois seletores;
- cabecalho limpo (mobile, max-767px): o botao de sair do
  lobby ganhou o corpo display: none identico ao dos itens
  escondidos do menu na mesma regra, sem repetir a
  declaracao.

Prova de cascata (feita na rodada, antes/depois): mapa
vencedor por (contexto, seletor, propriedade) nas 4 fontes
na ordem de carga, 1914 entradas identicas (hash
8ddbe33f... nas duas). Aqui os vencedores tocados ficam
pinnados e os totais 576/1530 travados.

Auditoria estrutural nova (300#300): interacao que falha em
silencio VI, diferente das Betas 175 (pseudo), 176
(@media/unidade), 177 (var/@keyframes), 178 (scrollbar/
foco/@supports), 179 (propriedade orfa), 180 (refs ARIA),
181 (HTML descartado II), 182 (referencia/valor III), 183
(alvo inexistente IV) e 184 (atributo que falha V):
- elemento focavel dentro de subarvore aria-hidden="true"
  (o teclado alcanca o que o leitor de tela nao ve);
- <a href="javascript:..."> ou href vazio (navegacao morta
  silenciosa);
- <button> dentro de <form> sem type (submit implicito
  recarrega a pagina);
- <input type="..."> fora do vocabulario HTML (o navegador
  cai para text em silencio).

Sem texto novo visivel, sem emoji, sem JS/HTML alterado
(so CSS). A regra do toast de conexao em modo foco segue
byte a byte.

python tests/test_beta186_frontend.py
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
check(len(winners) == 2897,  # Ciclo 9: +2 entradas moldura Sakura; Ciclo 8: +2 Junina
       'mapa de vencedores com 2897 entradas (Beta 345: +563 redesign Missoes/Titulos/Vitrine; antes 2334 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token; Ciclo 6: -13 c/ max-h-40; Ciclo 5) (Beta 321: regras pos-partida/timeout) (Beta 297: rolagem rank) (Beta 294: pos-jogo sticky)')
hash_map = hashlib.sha256(json.dumps(
    {str(k): v for k, v in sorted(winners.items())},
    sort_keys=True).encode()).hexdigest()
check(hash_map.startswith('2e17c89047536fd0b1906fab38e23bb200b415831a8fdf62c282b67ae1c132ad'),  # re-travado Beta 345 final (redesign juiz+cache beta345)  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); Ciclo 6: mapa molduras  # Ciclo 4: mapa atual  # re-travado ciclo 3: hash completo do mapa atual  # (antes Beta 297: rolagem rank  # Beta 321: regras pos-partida/timeout
      'mapa de vencedores re-travado no Ciclo 12 (URL c6/c9->c12 das 10 molduras classicas; contagens 861/2384/2897 (Beta 345 redesign))')

check(winners.get(((), 'body.beta-focus #game-screen > .surface',
                   'display')) == 'none',
      'vencedor display do painel no modo foco')
check(winners.get(((), 'body.beta-focus #beta-immersion',
                   'display')) == 'none',
      'vencedor display da imersao no modo foco')
mobile = ('@media (max-width: 767px)',)
check(winners.get((mobile,
                   '#lobby-header-card button[onclick="logout()"]',
                   'display')) == 'none',
      'vencedor display do sair no mobile')

check(css.count('body.beta-focus #game-screen > .surface, '
                'body.beta-focus #beta-immersion { display: none; }') == 1,
      'regra combinada do modo foco uma vez')
check(css.count('#lobby-header-card button[onclick="logout()"]') == 1,
      'seletor do sair uma vez so (fundido, sem regra separada)')

total_regras = 0
total_decls = 0
for _name, text in fontes:
    for _ctx, _sel, body in parse(text):
        total_regras += 1
        total_decls += sum(1 for d in body.split(';') if ':' in d)
check(total_regras == 861, '861 regras (Beta 345: +147 redesign; antes 714 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +4 object-right/faixa sessao; Ciclo 6: +28 c/ max-h-40; Ciclo 5: grade/selects/disabled) (Beta 321: folha/timeout) (Beta 298) (Beta 297: lista rola com a pagina no celular) nas 4 fontes (Beta 294)')
check(total_decls == 2384,  # Ciclo 9: +2 declaracoes moldura Sakura; Ciclo 8: +2 Junina
       '2384 declaracoes (Beta 345: +550 redesign; antes 1834 (Ciclo 9: +2 moldura Sakura; Ciclo 8: +2 moldura Junina; Ciclo 7: +5 c/ token faixa; Ciclo 6: -14 c/ max-h-40 borda/outline molduras fora +overlay; Ciclo 5: +z-ban/grade/botoes/selects/disabled -clip) (Beta 321) (Beta 298) nas 4 fontes')

# --- auditoria estrutural VI: interacao que falha em silencio ---------
VOID = {'meta', 'link', 'br', 'img', 'input', 'hr', 'source', 'col',
        'wbr', 'base', 'area', 'embed', 'track'}
INPUT_TYPES = {
    'hidden', 'text', 'search', 'tel', 'url', 'email', 'password',
    'date', 'month', 'week', 'time', 'datetime-local', 'number',
    'range', 'color', 'checkbox', 'radio', 'file', 'submit',
    'image', 'reset', 'button',
}


class Audit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # (tag, escondeu_aria_hidden)
        self.hidden_depth = 0
        self.skip = False        # dentro de script/style
        self.focavel_escondido = []
        self.href_morto = []
        self.botao_form = []
        self.input_type = []

    def _focavel(self, tag, attrs):
        if 'disabled' in attrs:
            return False
        if tag in ('button', 'select', 'textarea'):
            return True
        if tag == 'input':
            return attrs.get('type', 'text') != 'hidden'
        if tag == 'a':
            return 'href' in attrs
        tabindex = attrs.get('tabindex')
        if tabindex is not None:
            try:
                return int(tabindex) >= 0
            except ValueError:
                return False
        return False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ('script', 'style'):
            self.skip = True
            return
        if self.skip:
            return
        esconde = attrs.get('aria-hidden') == 'true'
        if self.hidden_depth > 0 and self._focavel(tag, attrs):
            self.focavel_escondido.append(
                (tag, attrs.get('id', ''), self.getpos()))
        if tag == 'a':
            href = (attrs.get('href') or '').strip()
            if href == '' or href.lower().startswith('javascript:'):
                self.href_morto.append((href[:30], self.getpos()))
        if tag == 'button' and any(t == 'form' for t, _h in self.stack):
            if 'type' not in attrs:
                self.botao_form.append(
                    (attrs.get('id', ''), self.getpos()))
        if tag == 'input':
            tipo = (attrs.get('type') or 'text').lower()
            if tipo not in INPUT_TYPES:
                self.input_type.append((tipo, self.getpos()))
        if tag not in VOID:
            self.stack.append((tag, esconde))
            if esconde:
                self.hidden_depth += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.skip = False
            return
        if self.skip:
            return
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                for _t, esconde in self.stack[i:]:
                    if esconde:
                        self.hidden_depth -= 1
                del self.stack[i:]
                break


audit = Audit()
audit.feed(tpl)
check(not audit.focavel_escondido,
      'nenhum focavel dentro de aria-hidden (markup estatico)')
check(not audit.href_morto,
      'nenhum href javascript:/vazio (markup estatico)')
check(not audit.botao_form,
      'nenhum botao em form sem type (markup estatico)')
check(not audit.input_type,
      'nenhum input type invalido (markup estatico)')

print()
if errors:
    print(f'{len(errors)} FALHA(s):', errors)
    sys.exit(1)
print('Beta 185 (frontend) verde.')
