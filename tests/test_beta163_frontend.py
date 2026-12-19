"""Beta 163 (frente frontend): 300#292/#297 seletores mortos/duplicados.

Removido so o provadamente morto ou duplicado com cascata identica:

1. Mascote CSS antigo .capy-body/.capy-head/.capy-ear/.capy-eye/
   .capy-nose/.capy-hat(+::before/::after)/.capy-paw e o
   @keyframes capy-bob, do <style> inline do template: nenhuma
   classe capy-* aparece no HTML/JS/Python fora do CSS (nem
   prefixo dinamico 'capy-' em JS; os unicos 'capy-' do backend
   sao strings de hash capy-session:/capy-audit:) e nenhum
   animation: referenciava capy-bob. A guia atual e SVG/img.
2. Duplicacoes exatas em static/capybara-beta.css das regras que
   ja vivem no <style> inline do template (mesma especificidade e
   declaracao; a copia inline, anterior na ordem de carga,
   permanece e a cascata nao muda):
   - #lobby-screen { gap: .75rem } no @media max-767px (o id vence
     o gap-6 do Tailwind nas duas copias);
   - #board { touch-action/user-select } (id vence o CSS do
     chessboardjs carregado entre o inline e o beta.css);
   - .hidden { display: none !important } (inline ja garante sem
     depender do CDN; [hidden] continua no beta.css);
   - .board-wrap { position: relative } (inline + classe Tailwind
     relative no proprio elemento).
3. #game-screen { flex-direction: column; align-items: center }
   repetido identico em dois blocos @media tablet do proprio
   beta.css: saiu a segunda copia, a primeira fica.

Falsos positivos provados vivos e mantidos: .effect-* (gerado por
`effect-${type}`), .frame-frame_* e .piece-skin-* (prefixo
dinamico), .capybara-guide-party/-support (mood dinamico da
guia), .white-1e1d7/.black-3c85d/.notation-322f9 (DOM do
chessboardjs). Sem texto novo visivel, sem emoji, sem JS alterado.

python tests/test_beta163_frontend.py
"""
import glob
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
# CSS sem comentarios: os comentarios Beta 163 citam os seletores
# removidos e nao podem contar como regra viva.
css_sem_comentario = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
inline = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', tpl, re.S))
inline_sem_comentario = re.sub(r'/\*.*?\*/', '', inline, flags=re.S)

check(re.search(r"APP_VERSION = '0\.9\.0-beta\.\d+'",
                read('core', 'config.py')) is not None,
      'APP_VERSION presente (integracao sobe a beta)')

# Regra do ZIP corrigido do Gabriel: intacta e uma unica vez.
regra_toast = ('body.beta-focus #connection-toast { bottom: '
               'calc(150px + env(safe-area-inset-bottom, 0px)); }')
check(tpl.count(regra_toast) == 1,
      'regra CSS do toast em modo foco preservada (1x)')

# --- 1. Mascote .capy-* morto ---------------------------------------
mortas = ['capy-body', 'capy-head', 'capy-ear', 'capy-eye',
          'capy-nose', 'capy-hat', 'capy-paw']
for nome in mortas:
    check('.' + nome not in inline_sem_comentario
          and '.' + nome not in css_sem_comentario,
          'seletor morto .' + nome + ' fora do CSS')
check('@keyframes capy-bob' not in inline_sem_comentario
      and not re.search(r'(?<![\w-])capy-bob', css_sem_comentario),
      '@keyframes capy-bob (sem animation) fora')
# Prova de morto: fora dos blocos <style>, nenhuma fonte gera as
# classes (nem por prefixo dinamico 'capy-' em JS).
sem_style = re.sub(r'<style.*?</style>', '', tpl, flags=re.S)
fontes = sem_style + ''.join(
    read('static', os.path.basename(p))
    for p in glob.glob(os.path.join(ROOT, 'static', '*.js')))
for nome in mortas:
    check(nome not in fontes, 'sem uso de ' + nome + ' em HTML/JS')
# Ciclo 4 (c): ids capy-ban-* do modal de banimento nao sao classe do
# mascote morto; fora eles, nenhum prefixo dinamico 'capy-'.
_fontes_sem_ban = re.sub(r'capy-ban-[a-z-]+', '', fontes)
check("'capy-" not in _fontes_sem_ban and '"capy-' not in _fontes_sem_ban
      and '`capy-' not in _fontes_sem_ban,
      "sem prefixo dinamico 'capy-' em HTML/JS (ids capy-ban-* fora)")

# --- 2/3. Duplicadas fora, copia viva fica --------------------------
# Cada regra removida do beta.css segue existindo 1x no inline.
check(inline_sem_comentario.count('#lobby-screen { gap: .75rem; }') == 1
      and '#lobby-screen { gap: .75rem; }' not in css_sem_comentario,
      '#lobby-screen gap: 1x no inline, duplicada fora do beta.css')
regra_board = ('#board { touch-action: none; user-select: none; '
               '-webkit-user-select: none; }')
check(inline_sem_comentario.count(regra_board) == 1
      and regra_board not in css_sem_comentario,
      '#board touch/user-select: 1x no inline, duplicada fora')
check(inline_sem_comentario.count(
          '.hidden { display: none !important; }') == 1
      and not re.search(r'(?m)^\.hidden[ ,{]', css_sem_comentario)
      and '[hidden] { display: none !important; }' in css_sem_comentario,
      '.hidden 1x no inline; [hidden] segue no beta.css')
check(inline_sem_comentario.count('.board-wrap { position: relative; }') == 1
      and '.board-wrap { position: relative; }' not in css_sem_comentario
      and 'board-wrap w-full aspect-square relative' in tpl,
      '.board-wrap position: inline + relative do elemento, duplicada fora')
# Tablet: a regra do #game-screen existe 1x (era 2x identica).
check(css_sem_comentario.count(
          '#game-screen { flex-direction: column; align-items: center; }') == 1,
      '#game-screen tablet 1x (duplicada identica fora)')
check('#game-screen > div:first-child, #game-screen > .surface '
      '{ width: min(92vw, 640px);' in css_sem_comentario,
      'filhos do bloco tablet seguem no beta.css')
check(css.count('Beta 163 (300#29') >= 5 and 'Beta 163 (300#292)' in tpl,
      'comentarios Beta 163 registram as remocoes')

# --- Falsos positivos vivos, mantidos -------------------------------
for sel in ('.effect-purchase', '.effect-achievement', '.effect-menu',
            '.frame-frame_oak', '.white-1e1d7', '.black-3c85d'):
    check(sel in inline_sem_comentario, 'regra viva mantida: ' + sel)
check('`effect-${type}`' in tpl and '`frame-wrap frame-${frameId}`' in tpl,
      'prefixos dinamicos effect-/frame- provam as regras vivas')
for sel in ('.capybara-guide-party', '.capybara-guide-support',
            '.piece-skin-capy', '.notation-322f9',
            '#capybara-guide.capybara-guide-show'):
    check(sel in css_sem_comentario, 'regra viva mantida: ' + sel)
beta_js = read('static', 'capybara-beta.js')
check("capybara-guide-' + (mood || 'happy')" in beta_js
      and "show('first_win', 'party')" in beta_js
      and "show('loss', 'support')" in beta_js,
      'mood dinamico party/support prova as regras da guia vivas')

print()
if errors:
    print('%d FALHA(S)' % len(errors))
    raise SystemExit(1)
print('tudo ok')
