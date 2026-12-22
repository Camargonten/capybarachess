"""Beta 359 frente A: adesivo premium em toda superficie + nome
colorido no design original (357), aparecendo no ranking.

Sem banco: prova estatica sobre template/CSS/SVG/core.
    python3 tests/test_beta359_adesivo_nome.py
"""
import os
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


tpl = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')
svg = read('static', 'stickers', 'premium_ouro.svg')
sw = read('static', 'sw.js')

# --- Adesivo: nenhuma superficie com o antigo ---
check('bg-violet-700 px-3 py-2 text-sm font-black text-white">'
      'Xeque-mate!' not in tpl,
      'previa da loja/presente sem pilula roxa Xeque-mate!')
check("if (id === 'stickers_penta')" in tpl
      and 'STICKERS.premium_ouro[0]' in tpl,
      'card da loja/presente mostra premium_ouro (mesmo do chat)')
check('id="shop-preview-sticker"' in tpl
      and "const showSticker = id === 'stickers_penta';" in tpl,
      'previa grande da loja mostra premium dourado')
check("premium_ouro: ['/static/stickers/premium_ouro.svg" in tpl
      and "'Usuário Premium']" in tpl,
      'painel do chat com premium_ouro')
check("if (match[1] === 'dama') return 'premium_ouro';" in tpl,
      'mensagem antiga [sticker:dama] renderiza premium novo')
check("stickerHtml(extra.pinned_message.content, 'sm')" in tpl,
      'mensagem fixada do clube renderiza adesivo (nao token cru)')
check(tpl.count('stickerHtml(') >= 6,
      'DM/clube/partida/guerra renderizam via stickerHtml')
check(not os.path.exists(os.path.join(
    ROOT, 'static', 'stickers', 'dama.svg')),
    'arquivo do adesivo antigo fora')
check('premium_ouro' in sw, 'offline: premium no precache do SW')
check('PREMIUM' in svg and 'shineSweep' in svg
      and 'sparkPulse' in svg
      and 'prefers-reduced-motion' in svg,
      'dourado brilhante animado, respeita reducao de movimento')

from core.pentacoin import (  # noqa: E402
    PENTACOIN_ITEMS, STICKER_IDS, STICKER_LEGACY_IDS,
    parse_sticker_token)
check('premium_ouro' in STICKER_IDS and 'dama' not in STICKER_IDS
      and STICKER_LEGACY_IDS == frozenset({'dama'})
      and parse_sticker_token('[sticker:dama]') == 'dama',
      'core: premium entra, antigo so leitura do historico')
check(PENTACOIN_ITEMS.get('stickers_penta') == 4,
      'id/preco do pacote inalterados (quem tinha nao paga de novo)')

# --- Nome colorido: design 357, ranking mantido ---
check('text-underline-offset' not in css
      and 'nome colorido legivel em toda superficie' not in css,
      'sem sublinhado/sombra da 358 (design original 357)')
for cls, cor in (('.name-color-mata', '#2dd4bf'),
                 ('.name-color-atlantico', '#38bdf8'),
                 ('.name-color-ipe', '#c084fc')):
    check(f'{cls} {{ color: {cor}; }}' in css,
          f'{cls} cor original {cor}')
check('.penta-name-effect { background: linear-gradient(90deg,'
      '#22d3ee,#a78bfa,#ec4899,#facc15,#22d3ee)' in css,
      'nome brilhante penta original')
check('nameEffectClassOf(r.active_name_effect)' in tpl,
      'ranking/busca segue mostrando nome colorido equipado')
check(tpl.count('nameEffectClassOf(') >= 5,
      'demais telas seguem com nome colorido')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
