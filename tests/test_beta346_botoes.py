"""Beta 346: sistema unico de botoes + modernizacao BR enxadrista.

Prova estatica + executavel (Node) do estado de carregamento.
python tests/test_beta346_botoes.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')

# sistema no CSS
for frag, label in [
        ('.btn.btn-primary', 'primario existe'),
        ('linear-gradient(180deg, #f2c14e, #d98a1f)', 'primario dourado ipe'),
        ('color: #241a05', 'primario texto escuro'),
        ('border-bottom: 3px solid', 'primario borda inferior 3px'),
        ('.btn.btn-primary:active:not(:disabled)', 'toque afunda'),
        ('transform: translateY(1px)', 'afunda 1px'),
        ('min-height: 52px', 'primario 52px'),
        ('min-height: 44px; min-width: 44px', 'piso 44x44'),
        ('gap: 8px', 'gap 8 icone/texto'),
        ('width: 20px; height: 20px', 'icone SVG 20px'),
        ('border-radius: 15px', 'raio 14-16px'),
        ('font-size: 15px; font-weight: 700', 'fonte 15px 700'),
        ('rgba(246, 240, 223, .18)', 'secundario borda creme 18%'),
        ('.btn.btn-danger', 'perigo translucido'),
        ('.btn.btn-ghost', 'fantasma'),
        ('background: rgba(232, 174, 62, .16)', 'chip linguagem da nav'),
        ('border-color: rgba(232, 174, 62, .55)', 'chip borda 55%'),
        ('color: #f8d682', 'chip texto dourado claro'),
        ('outline: 3px solid #f2c14e', 'foco anel dourado 3px'),
        ('opacity: .45', 'desabilitado 45%'),
        ('.btn .btn-spinner', 'spinner SVG/CSS de carregamento'),
        ('repeating-conic-gradient', 'textura casas/azulejo sutil')]:
    check(frag in css, label)
check('#b91c1c' in tpl and 'ui-btn-danger' in tpl,
      'vermelho solido so no dialogo destrutivo final')

# variantes nos botoes principais
def variant_of(btn_id):
    m = re.search(r'<button[^>]*\bid="%s"[^>]*>' % re.escape(btn_id), tpl)
    if not m:
        return ''
    cm = re.search(r'class="([^"]*)"', m.group(0))
    return cm.group(1) if cm else ''


for btn_id, want in [
        ('auth-submit', 'btn-primary'), ('btn-start-game-flow', 'btn-primary'),
        ('btn-start-bot', 'btn-primary'), ('btn-claim-all', 'btn-primary'),
        ('btn-next-match', 'btn-primary'), ('send-message', 'btn-primary'),
        ('dc-send-button', 'btn-primary'), ('btn-menu-pos', 'btn-secondary'),
        ('btn-return-menu', 'btn-secondary'), ('btn-review-game', 'btn-secondary'),
        ('btn-rematch', 'btn-secondary'), ('btn-back-menu', 'btn-secondary'),
        ('btn-cancel-match', 'btn-danger'), ('btn-abort-match', 'btn-danger'),
        ('delete-account-button', 'btn-danger'),
        ('auth-switch', 'btn-ghost'), ('auth-forgot', 'btn-ghost'),
        ('play-type-ranked', 'btn-chip'), ('rank-mode-blitz', 'btn-chip'),
        ('menu-ranks', 'btn-chip'), ('gift-tab-banners', 'btn-chip')]:
    check(want in variant_of(btn_id), f'#{btn_id} = {want} ({variant_of(btn_id)})')

# sem botao azul/violeta/fuchsia/sky (painel/raridade premium nao e botao)
bad = [m.group(0)[:90] for m in re.finditer(r'<button[^>]*>', tpl)
       if re.search(r'bg-(?:blue|violet|fuchsia|sky)-\d+', m.group(0))]
check(not bad, f'nenhum botao azul/violeta ({bad[:3]})')
check('deleteActiveClub()" class="btn btn-danger' in tpl,
      'excluir clube no .btn-danger')

# carregamento executavel: spinner + aria-busy + trava + restaura
fn_start = tpl.index('function setButtonLoading(')
fn = tpl[fn_start:tpl.index('\n        }', fn_start) + 10]
harness = (
    "function escapeHtml(s){return String(s);}"
    "function localizeStaticPhrase(s){return s;}"
    "const btn={dataset:{},disabled:false,innerHTML:'Resgatar',"
    "attrs:{},setAttribute(k,v){this.attrs[k]=v;},"
    "removeAttribute(k){delete this.attrs[k];}};"
    + fn +
    "const first=setButtonLoading(btn,true,'Resgatando...');"
    "const second=setButtonLoading(btn,true,'Resgatando...');"
    "const busy=btn.attrs['aria-busy'];const spin=btn.innerHTML.includes('btn-spinner');"
    "setButtonLoading(btn,false);"
    "console.log(JSON.stringify([first,second,busy,spin,btn.disabled,btn.innerHTML]));")
out = subprocess.run(['node', '-e', harness], capture_output=True,
                     text=True, timeout=30)
vals = json.loads(out.stdout.strip() or '[]')
check(vals == [True, False, 'true', True, False, 'Resgatar'],
      f'loading: spinner/aria-busy/trava duplo/restaura ({vals})')

# correcao final 346: clubes/perfil e varredura viavel em .btn,
# piso 44 (custom.css ja garante button{min-height:44px})
custom = read('static', 'capybara-custom.css')
check('button, .choice, select {' in custom and 'min-height: 44px' in custom,
      'piso global 44px no custom.css')
def onclick_class(fn):
    m = re.search(r'<button[^>]*onclick="%s[^>]*>' % re.escape(fn), tpl)
    if not m:
        return ''
    cm = re.search(r'class="([^"]*)"', m.group(0))
    return cm.group(1) if cm else ''
for fn, want in [('searchClubs()', 'btn-secondary'),
                 ('joinClubByCode()', 'btn-secondary'),
                 ('submitCreateClub()', 'btn-primary'),
                 ('sendClubMessage()', 'btn-secondary'),
                 ('saveProfileName()', 'btn-secondary'),
                 ('saveProfileBio()', 'btn-secondary'),
                 ('searchRanking()', 'btn-secondary'),
                 ('redeemCode()', 'btn-secondary'),
                 ('changeMyPassword()', 'btn-secondary'),
                 ('sendGameChat()', 'btn-secondary')]:
    cls = onclick_class(fn)
    check(want in cls and 'min-h-[44px]' in cls or want == 'btn-primary' and want in cls,
          f'{fn} = {want} 44px ({cls})')
    check('bg-amber' not in cls and 'bg-emerald' not in cls,
          f'{fn} sem Tailwind ambar/verde avulso')
check(tpl.count('class="') and 'Compartilhar resumo' in tpl
      and '#post-game-controls .grid button' in css
      and 'white-space: normal' in css,
      'Compartilhar resumo inteiro na grade pos-partida')

# termos modernizados (fonte pt)
for gone in ['PvP Rankeado', 'Check-in', 'Hall da fama', 'Camacoins',
             'Brasão do Clã', 'Coletar tudo', 'Pré-lance', '>Ranks</span>',
             'Ranking de clubes', 'Ranking Online', 'Ranking Bermuda',
             'Sua posição no Ranking Geral', 'Pesquisar nick no rank',
             'Rating Mín', 'ranking público', 'Ranking interno',
             'Ranking de Estudos']:
    check(gone not in tpl, f'termo antigo fora: {gone}')
for present in ['Classificação', 'Partida online valendo pontos',
                'Presença do dia', 'Galeria dos destaques',
                'Destaque da guerra', 'Resgatar tudo', 'Camarcoins',
                'brasão do clube', 'Lance antecipado',
                'Bullet: até 2 min', 'Blitz: 3 a 5 min',
                'Bermuda: contra bots']:
    check(present in tpl, f'termo novo presente: {present}')

# ultima correcao 346 (juiz): nenhuma classe btn-* invalida (a
# btn-secondary/80 do Painel ADM nao casava regra nenhuma)
invalid = re.findall(r'btn-(?:primary|secondary|danger|ghost|chip)/\S*', tpl)
check(not invalid, f'nenhuma classe btn-* invalida ({invalid})')
adm = re.search(r'id="btn-open-admin-panel"[^>]*class="([^"]*)"', tpl)
check(adm and 'btn btn-secondary' in adm.group(1),
      f'Painel ADM = btn-secondary ({adm.group(1) if adm else None})')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
