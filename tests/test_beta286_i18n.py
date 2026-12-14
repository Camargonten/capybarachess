"""Beta 286 (500#497 parcial): Intl de verdade nos pontos visiveis +
gate de cobertura nos 10 idiomas nao-PT + trava das mensagens do
servidor.

Auditoria da rodada (item 500#497): os helpers Intl existiam desde as
Betas 138/139 mas quase nao eram usados — formatNumberIntl tinha 1
uso, formatDateIntl 1 uso e pluralCategoryIntl nenhum. As datas do
historico de partidas e do replay eram os 10 primeiros caracteres do
ISO crus ('2026-12-13'), sem formato do idioma. Nesta rodada:
(a) formatServerDateIntl formata played_at (historico e replay) no
    idioma, tratando 'AAAA-MM-DD HH:MM:SS' como UTC como
    formatAccountSessionDate ja fazia; valor numerico/ilegivel vira
    vazio (a linha some) em vez de digitos crus;
(b) numeros visiveis via formatNumberIntl: stats do perfil, saldo
    de Camarcoins do cabecalho (lbl-coins) e da loja (shop-coins);
(c) o gate tests/i18n_coverage_test.js cobre os 10 idiomas nao-PT:
    zh/uk/tr/ar exigem traducao real (additional/feature), nunca o
    fallback em ingles do pagePhrases — 310 literais x 10 idiomas;
(d) trava anti-regressao das mensagens do servidor: 386 mensagens
    distintas extraidas de blueprints/core/xadrez.py; 276 sem
    traducao em ingles (336 nos +4) seguem caindo no PT com
    console.warn — este teste reprova se esse numero CRESCER ou se
    uma mensagem hoje traduzida perder a traducao. Fechar o 497
    exige traduzir as 276 (fatias futuras, chaves ja formatadas
    quando o servidor usa f-string). Beta 289 final (lote A):
    traduzido e fechado — bases em zero nos 10 idiomas.
Plural: pluralCategoryIntl segue disponivel (Beta 139); nenhuma
construcao singular/plural em PT foi encontrada nos pontos visiveis
(frases de contagem usam forma fixa com placeholder) — registrado
no item, sem inventar superficie nova.

DATABASE_PATH=<descartavel> python3 tests/test_beta286_i18n.py
"""


import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if cond:
        return
    errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


# Linhas de base da auditoria da Beta 286 (item 500#497): mensagens do
# servidor sem traducao. A trava reprova crescimento; ao traduzir uma
# fatia, baixe a base junto (nunca suba para passar no teste).
BASE_SEM_TRADUCAO_EN = 0
BASE_SEM_TRADUCAO_ZH = 0


# Beta 289 final (500#497 lote A): a extracao crua pega o literal do
# f-string/concatenacao, mas o texto que chega ao cliente ja vem
# formatado. Cada literal abaixo e normalizado para o modelo com
# placeholder que o cliente traduz via serverMessagePatterns (ou para
# a mensagem completa da concatenacao). 'TEXT DEFAULT ' e o tipo SQL
# da coluna welcome_message (core/db.py), nunca uma mensagem.
NORMALIZADAS = {
    'A mensagem deve ter no máximo {CHAT_MAX_LENGTH} caracteres.':
        'A mensagem deve ter no máximo {n} caracteres.',
    'Limite global de {max_global} utilizadores atingido para este código.':
        'Limite global de {n} utilizadores atingido para este código.',
    'Rating mínimo de {min_rating} necessário.':
        'Rating mínimo de {n} necessário.',
    'Rating mínimo de {min_r} necessário (seu rating: {user_rating}).':
        'Rating mínimo de {n} necessário (seu rating: {rating}).',
    'Você já tem {DIRECT_CHALLENGE_MAX_PENDING_PER_SENDER} convites '
    'pendentes. Aguarde a resposta.':
        'Você já tem {n} convites pendentes. Aguarde a resposta.',
    "Você entrou no clube {_as_text(c_row[":
        'Você entrou no clube {name}!',
    # {_label} so assume 'Apelido'/'Título' (blueprints/social.py);
    # 'Apelido inválido.' ja e extraido a parte.
    '{_label} inválido.': 'Título inválido.',
    'Por segurança, entre novamente com sua senha e ':
        'Por segurança, entre novamente com sua senha e vincule o '
        'Google em até 10 minutos.',
    'Progresso de Estudos grande demais para uma ':
        'Progresso de Estudos grande demais para uma sincronização '
        '(máximo de {n} problemas novos por vez).',
}
IGNORADAS = {'TEXT DEFAULT '}


def server_messages():
    pat = re.compile(r'''(?:error|message)["']?\s*[:=]\s*(?:f)?["']([^"']{4,})["']''')
    msgs = set()
    files = (glob.glob(os.path.join(ROOT, 'blueprints', '*.py'))
             + glob.glob(os.path.join(ROOT, 'core', '*.py'))
             + [os.path.join(ROOT, 'xadrez.py')])
    for path in files:
        with open(path, encoding='utf-8') as fh:
            for m in pat.finditer(fh.read()):
                s = m.group(1)
                if s in IGNORADAS:
                    continue
                s = NORMALIZADAS.get(s, s)
                if s[:1].isupper() or any(ord(c) > 127 for c in s):
                    msgs.add(s)
    return sorted(msgs)


def missing_by_lang(messages):
    """Carrega os dicionarios do template via Node (mesmo vm do gate)
    e conta, por idioma, quantas mensagens nao tem traducao pelo
    criterio do cliente."""
    script = r'''
const fs = require('fs'); const vm = require('vm');
const html = fs.readFileSync('templates/index.html/index.html', 'utf8');
const pagePhrases = {}; const additionalPagePhrases = {}; const featurePhrases = {};
for (const lang of ['pt','en','es','fr','ru','de','hi','zh','uk','tr','ar']) {
  const sandbox = { window: {} };
  vm.runInNewContext(fs.readFileSync('static/i18n/' + lang + '.js', 'utf8'), sandbox);
  const dict = sandbox.window.__capybaraI18n[lang];
  const idx = { en: 0, es: 1, fr: 2 }[lang];
  if (idx !== undefined) for (const [src, tr] of Object.entries(dict.page || {})) {
    if (!pagePhrases[src]) pagePhrases[src] = [];
    pagePhrases[src][idx] = tr;
  }
  if (dict.additional && Object.keys(dict.additional).length) additionalPagePhrases[lang] = dict.additional;
  if (dict.feature && Object.keys(dict.feature).length) featurePhrases[lang] = dict.feature;
}
function has(source, lang) {
  if ((additionalPagePhrases[lang] || {})[source]) return true;
  if ((featurePhrases[lang] || {})[source]) return true;
  const idx = { en: 0, es: 1, fr: 2, ru: 0, de: 0, hi: 0 }[lang];
  const entry = pagePhrases[source];
  return !!(entry && entry[idx]);
}
const msgs = JSON.parse(fs.readFileSync(0, 'utf8'));
const langs = ['en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'];
const out = {};
for (const l of langs) out[l] = msgs.filter(m => !has(m, l)).length;
console.log(JSON.stringify(out));
'''
    proc = subprocess.run(
        ['node', '-e', script], cwd=ROOT,
        input=json.dumps(messages), capture_output=True, text=True,
        timeout=120)
    if proc.returncode != 0:
        raise RuntimeError('node de auditoria falhou: ' + proc.stderr[:500])
    return json.loads(proc.stdout.strip())


def main():
    tpl = read('templates', 'index.html', 'index.html')
    tpl = __import__('i18n_fonte').com_dicionarios(tpl)  # Beta 293 (item 6): dicionarios em static/i18n/

    check("'0.9.0-beta.330'" in read('core', 'config.py'),
          'APP_VERSION beta.296')
    check('capybara-beta-shell-v330' in read('static', 'sw.js'),
          'SW shell-v296')
    check('?v=beta330' in tpl, 'assets ?v=beta330 no template')
    check('beta285' not in tpl, 'sem resto de beta285 no template')

    # (a) Datas do servidor via Intl nos dois pontos visiveis.
    check('function formatServerDateIntl(value)' in tpl,
          'helper formatServerDateIntl existe')
    check('formatServerDateIntl(gameRecord.played_at)' in tpl,
          'historico de partidas usa formatServerDateIntl')
    check('formatServerDateIntl(game.played_at)' in tpl,
          'replay usa formatServerDateIntl')
    check("played_at || '').slice(0, 10)" not in tpl
          and 'played_at || "").slice(0, 10)' not in tpl,
          'nenhum played_at cru com slice(0,10) restou')

    # (b) Numeros visiveis via Intl.
    check('formatNumberIntl(safeNum(stats.played))' in tpl,
          'stats do perfil via formatNumberIntl')
    check("document.getElementById('lbl-coins').innerText = formatNumberIntl(userData.coins)" in tpl,
          'saldo do cabecalho via formatNumberIntl')
    check("document.getElementById('shop-coins').innerText = formatNumberIntl(Math.max(0, Math.floor(safeNum(userData.coins))))" in tpl,
          'saldo da loja via formatNumberIntl')

    # (c) Gate Node cobre os 10 idiomas nao-PT.
    gate = read('tests', 'i18n_coverage_test.js')
    check("'zh', 'uk', 'tr', 'ar'" in gate or '"zh"' in gate,
          'gate lista zh/uk/tr/ar')
    proc = subprocess.run(['node', 'tests/i18n_coverage_test.js'],
                          cwd=ROOT, capture_output=True, text=True,
                          timeout=180)
    check(proc.returncode == 0,
          'i18n_coverage_test verde nos 10 idiomas: '
          + (proc.stdout.strip().splitlines() or [''])[-1])
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])

    # (d) Trava anti-regressao das mensagens do servidor.
    messages = server_messages()
    check(len(messages) >= 300,
          'extracao de mensagens do servidor achou %d distintas' % len(messages))
    missing = missing_by_lang(messages)
    check(missing['en'] <= BASE_SEM_TRADUCAO_EN,
          'mensagens sem traducao em en: %d (base %d, nao pode crescer)'
          % (missing['en'], BASE_SEM_TRADUCAO_EN))
    check(missing['zh'] <= BASE_SEM_TRADUCAO_ZH,
          'mensagens sem traducao em zh: %d (base %d, nao pode crescer)'
          % (missing['zh'], BASE_SEM_TRADUCAO_ZH))
    check(missing['en'] == missing['es'] == missing['fr'],
          'faltas iguais em en/es/fr hoje (mesmo conjunto)')

    check('function pluralCategoryIntl(value)' in tpl,
          'pluralCategoryIntl segue disponivel')
    check('\ufffd' not in tpl, 'sem U+FFFD no template')
    regra_toast = ('body.beta-focus #connection-toast { bottom: '
                   'calc(150px + env(safe-area-inset-bottom, 0px)); }')
    check(tpl.count(regra_toast) == 1,
          'regra CSS do toast em modo foco preservada (1x)')

    if errors:
        print('\nBeta 286 (500#497 parcial Intl/gate): %d FALHA(s)' % len(errors))
        return 1
    print('\nBeta 286 (500#497 parcial Intl/gate): tudo verde.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
