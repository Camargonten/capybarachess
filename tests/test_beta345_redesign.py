"""Beta 345: redesign de Missoes, Conquistas>Titulos e Vitrine.

Trava o desenho novo e a correcao do safeArray (selos/vitrine sao
strings; safeArray so mantem objetos e apagava os dois no cliente).
"""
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
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


html = read('templates', 'index.html', 'index.html')
css = read('static', 'capybara-beta.css')

# Missoes: grade nova, sem 3 colunas estreitas
check('rd-missions-grid' in html and 'lg:grid-cols-3' not in html,
      'missoes sem as 3 colunas estreitas')
check('rd-mission-list--scroll' not in html and 'rd-mission-list--scroll' not in css,
      'PC: sem scroll interno duplo, pagina rola uma vez')
check('#missions-daily-list, #missions-list, #missions-done-list' in css,
      'PC: cards em 2 colunas usando a largura')
check('.rd-missions-col--done:not(.is-open) .rd-done-list { display: none; }' in css,
      'concluidas recolhidas em qualquer largura (sem coluna vazia)')
check('toggleMissionsDone' in html and 'rd-done-list' in html,
      'concluidas recolhida no celular')
check("button.classList.toggle('hidden', count === 0)" in html,
      'coletar tudo some sem recompensa (nunca botao morto)')
check('rd-claim-all' in css and 'linear-gradient(180deg, #fbbf24' in css,
      'coletar tudo heroi ambar')
for icon in ('rating', 'trophy', 'board', 'book', 'knight'):
    check(f"{icon}:" in html.split('RD_ICON_PATHS')[1].split('};')[0],
          f'icone SVG de missao: {icon}')
check('rdCoinHtml' in html, 'recompensa com moeda SVG')
for diff in ('is-easy', 'is-medium', 'is-hard'):
    check(diff in html and f'.rd-difficulty.{diff}' in css,
          f'pilula de dificuldade {diff}')
check("translateFeaturePhrase('Faltam {n}'" in html,
      'faltam X a partir de 80%')
check('.rd-mission.is-ready' in css and '.rd-mission.is-done' in css,
      'coletavel dourado / resgatada discreta')
check('missions-daily-count' in html and 'setMissionSectionCount' in html,
      'cabecalhos de secao com contador')

# Titulos: medalha com avatar + anel por escalao, pips, proximo
for seal, avatar, tier in (
        ('C', 'capivara_king', 'bronze'), ('P', 'pirate', 'bronze'),
        ('M', 'sailor', 'bronze'), ('G', 'governor', 'prata'),
        ('I', 'emperor', 'prata'), ('NM', 'pedro', 'ouro'),
        ('FM', 'dill', 'ouro'), ('IM', 'erick', 'ouro'),
        ('GM', 'anonimus', 'epico'), ('SP', 'camargo', 'epico'),
        ('ST', 'fish', 'lendario'), ('RF', 'rafachess', 'lendario'),
        ('MD', 'mendes', 'lendario')):
    check(f"{seal}: ['{avatar}', '{tier}']" in html,
          f'medalha {seal} = {avatar}/{tier}')
    check(os.path.exists(os.path.join(
        ROOT, 'static', 'avatars', avatar + '.svg')),
        f'avatar existe: {avatar}')
for tier in ('bronze', 'prata', 'ouro', 'epico', 'lendario'):
    check(f'.rd-medal--{tier}' in css, f'anel {tier}')
check('rd-medal-lock' in html and 'rd-pips' in html,
      'bloqueado com cadeado + pips (sem selo Bloqueada solto)')
check('-webkit-line-clamp: 3' in css, 'descricao ate 3 linhas')
check('rd-next-title' in html and 'Próximo título' in html,
      'proximo titulo em destaque')
check('truncate' not in html.split('function achievementCardHtml')[1]
      .split('DIPLOMA_KEYS')[0], 'sem corte com reticencias no titulo')

# Vitrine: prateleira, contador, cartas
check('rd-shelf' in html and 'rd-niche is-empty' in html
      and 'Espaço livre' in html, 'prateleira com nicho vazio tracejado')
check("'{pinned} de {limit} fixados'" in html, 'contador x de N fixados')
check('rd-showcase-card' in html and 'rd-showcase-empty' in html,
      'fixaveis em cartas + vazio ilustrado')
check('shelfFull' in html and 'disabled title=' in html,
      'vitrine cheia desabilita com dica')

# Correcao safeArray -> safeStringArray (selos/vitrine sao strings)
check('safeStringArray(data && data.seals)' in html
      and 'safeStringArray(data && data.showcase)' in html,
      'selos/vitrine nao sao apagados no cliente')
check('safeArray(achievementsData.seals)' not in html
      and 'safeArray(achievementsData.showcase)' not in html,
      'sem safeArray em lista de strings das conquistas')

# Zero emoji pictografico no codigo novo (bloco rd- do CSS e helpers)
helpers = html.split('RD_ICON_PATHS')[1].split('function diplomaText')[0]
emoji = re.findall(r'[\U0001F000-\U0001FAFF☀-➿]', helpers)
check(not emoji, f'sem emoji nos helpers novos ({emoji[:3]})')
check('min-height: 44px' in css.split('\n.rd-pin-btn {')[1][:300]
      and 'min-height: 44px' in css.split('\n.rd-claim-btn {')[1][:300],
      'alvos de toque >= 44px')

# Juiz Beta 345: rodada de correcao (8 itens)
check('safeStringArray(data.showcase)' in html and 'safeArray(data.showcase)' not in html,
      'juiz1: toggle da vitrine nao apaga a lista de strings')
check('claimableHtml' not in html and 'rd-showcase-claim' in html,
      'juiz2: sem carta legada duplicada na vitrine; resgatar na carta rd-*')
check(html.count('texts.unpin') >= 3 and "unpin:'Desfixar'" in html
      and 'pinOff' in html,
      'juiz3: Desfixar visivel com icone nos fixados')
check('safeNum(data.claim_all_summary.count)' in html,
      'juiz3: badge do menu = numero do Coletar tudo')
check('rd-mission-progress' in html and 'rd-mission-main' in html,
      'juiz4/5: mesma anatomia nas 3 listas, fracao na linha da barra')
check('.rd-mission.is-daily.is-ready' not in css and '.rd-claim-btn.is-daily' not in css,
      'juiz5: pronta = ambar; azul so progresso/secao diaria')
check('entry !== nextSeal' in html, 'juiz6: proximo titulo sem duplicar na grade')
for rarity in ('comum', 'raro', 'epico', 'lendario'):
    check(f'.rd-rarity--{rarity}' in css and f'rd-rarity--${{rarity}}' in html
          or f'.rd-rarity--{rarity}' in css,
          f'juiz7: cor de raridade {rarity}')
check('showcaseRarityKey' in html and 'sealRarityKey' in html,
      'juiz7: raridade na prateleira, cartas e titulos')
check('missions-nothing' in html and 'rd-nothing' in css,
      'juiz8: estado nada a coletar visivel')
check('pluralizeCountTitle' in html and "'gambit'" in html,
      'bonus: plural correto + icone proprio de Gambitos')
check('contorno ambar' in css, 'bonus: Fixar secundario (contorno ambar)')
for lang in ('pt','en','es','fr','ru','de','hi','zh','uk','tr','ar'):
    check(re.search(rf"(?m)^\s*{lang}:\{{[^\n]*unpin:'", html) is not None,
          f'Desfixar traduzido: {lang}')

print()
if errors:
    print(f'test_beta345_redesign: {len(errors)} FALHA(S)')
    sys.exit(1)
print('test_beta345_redesign: OK')
