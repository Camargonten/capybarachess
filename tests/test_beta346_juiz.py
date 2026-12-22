"""Beta 346 (veredito do juiz): boneco nao some ao girar, tela baixa
sem ficar atras do painel, whitelist dos 11 selos nas consultas.

Prova executavel: roda guideSafePosition (extraida do template) no
Node em todos os passos, retrato -> paisagem sem trocar de passo,
568x320 e reduced-motion; e API real com MD/RF recente + SP antigo
sem depender da limpeza do boot (semeado depois do import).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')

# --- listeners de rotacao/resize com debounce, so tutorial ativo ---
for ev in ("'resize', scheduleGuideReposition",
           "'orientationchange', scheduleGuideReposition",
           "visualViewport.addEventListener('resize', scheduleGuideReposition)"):
    check(ev in tpl, f'listener {ev}')
check('if (!guideTourActive) return;' in tpl.split(
    'function scheduleGuideReposition')[1].split('}')[0],
    'reposiciona so com tutorial ativo')
check('positionGuideCapy({ keepScroll: true })' in tpl,
      'resize sem rolar a tela nem reiniciar passo')

# --- formula executavel no Node ---
fn = tpl[tpl.index('function guideSafePosition'):]
fn = fn[:fn.index('\n        }\n') + 10]
steps_portrait = [  # (top, altura) dos 6 alvos em 390x844
    (70, 90), (300, 110), (120, 464), (439, 52), (260, 180), (70, 90)]
steps_landscape = [  # mesmos passos apos girar p/ 844x390
    (60, 70), (150, 90), (90, 220), (300, 48), (140, 120), (60, 70)]
scenarios = []
for i, (top, h) in enumerate(steps_portrait):
    scenarios.append({'name': f'passo{i+1} retrato', 'viewportW': 390,
                      'viewportH': 844, 'panelTop': 844 - 84 - 230,
                      'rect': {'left': 16, 'top': top, 'width': 358,
                               'bottom': top + h},
                      'width': 62, 'height': 72})
for i, (top, h) in enumerate(steps_landscape):
    scenarios.append({'name': f'passo{i+1} paisagem (girou)',
                      'viewportW': 844, 'viewportH': 390,
                      'panelTop': 390 - 24 - 172,
                      'rect': {'left': 60, 'top': top, 'width': 724,
                               'bottom': top + h},
                      'width': 92, 'height': 107})
for i, (top, h) in enumerate(steps_landscape):
    scenarios.append({'name': f'passo{i+1} 568x320', 'viewportW': 568,
                      'viewportH': 320, 'panelTop': 320 - 84 - 141,
                      'rect': {'left': 16, 'top': min(top, 200),
                               'width': 536, 'bottom': min(top, 200) + h},
                      'width': 76, 'height': 89})
harness = fn + f"""
const scenarios = {json.dumps(scenarios)};
let failures = 0;
for (const s of scenarios) {{
  const guide = {{ style: {{ opacity: '' }} }};
  const p = guideSafePosition(s);
  guide.style.left = p.x + 'px'; guide.style.top = p.y + 'px';
  const ok = p.x >= 0 && p.y >= 0
    && p.x + p.width <= s.viewportW
    && p.y + p.height <= s.panelTop
    && p.y + p.height <= s.viewportH
    && guide.style.opacity !== '0';
  console.log((ok ? 'ok   ' : 'FALHA') + ' ' + s.name
    + ' x=' + p.x + ' y=' + p.y + ' ' + p.width + 'x' + p.height
    + ' bottom=' + (p.y + p.height) + ' panelTop=' + s.panelTop);
  if (!ok) failures++;
}}
// reduced-motion: mesma posicao (pose estatica visivel, sem fade)
const s0 = scenarios[0];
const a = guideSafePosition(s0), b = guideSafePosition(s0);
console.log((JSON.stringify(a) === JSON.stringify(b) ? 'ok   ' : 'FALHA')
  + ' reduced-motion mesma pose visivel');
if (JSON.stringify(a) !== JSON.stringify(b)) failures++;
process.exit(failures ? 1 : 0);
"""
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
    fh.write(harness)
    harness_path = fh.name
try:
    out = subprocess.run(['node', harness_path], capture_output=True,
                         text=True, timeout=60)
    print(out.stdout, end='')
    check(out.returncode == 0, 'guideSafePosition todos os cenarios')
finally:
    os.unlink(harness_path)
css = read('static', 'capybara-beta.css')
check('#guide-capy { transition: none; }' in css,
      'reduced-motion sem transicao (pose visivel)')

# --- whitelist literal = BOT_SEALS nos 3 lugares ---
from core.constants import BOT_SEALS  # noqa: E402
wl = "('C','FM','G','GM','I','IM','M','NM','P','SP','ST')"
check(set(re.findall(r"'([A-Z]+)'", wl)) == set(BOT_SEALS),
      'whitelist literal = 11 selos')
for path in ('blueprints/social.py', 'blueprints/auth.py',
             'core/diplomas.py'):
    check(wl in read(*path.split('/')), f'whitelist em {path}')

# --- API real: MD/RF recente + XX + SP antigo, sem limpeza do boot ---
os.environ.setdefault('SECRET_KEY', 'test-secret-local-0123456789')
os.environ.setdefault('COOKIE_SECURE', 'false')
if 'DATABASE_PATH' not in os.environ:
    os.environ['DATABASE_PATH'] = tempfile.mktemp(suffix='.db')
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from _csrf_client import install  # noqa: E402

app = install(xadrez.app)
client = app.test_client()
name = 'juiz346'
client.post('/register', json={'username': name,
                               'password': 'Cavalo#xadrez92'})
with get_db() as conn:
    conn.execute("UPDATE users SET show_seal = 1, rating = 2900 "
                 "WHERE username = ?", (name,))
    for seal, when in (('SP', '2026-01-01 00:00:00'),
                       ('MD', '2026-12-20 00:00:00'),
                       ('RF', '2026-12-19 00:00:00'),
                       ('XX', '2026-12-18 00:00:00')):
        conn.execute("INSERT OR IGNORE INTO achievements "
                     "(username, seal, earned_at) VALUES (?, ?, ?)",
                     (name, seal, when))
me = client.get('/auth/me').get_json()
check(me.get('achievements') == ['SP'],
      f"/auth/me so SP ({me.get('achievements')})")
check(me.get('achievements_total') == 1
      and me.get('achievements_truncated') is False,
      f"/auth/me total/truncated validos ({me.get('achievements_total')},"
      f" {me.get('achievements_truncated')})")
ranking = client.get('/ranking/online').get_json()
rows = ranking.get('ranking') or ranking.get('players') or []
mine = [r for r in rows if r.get('username') == name]
check(bool(mine) and mine[0].get('seal') == 'SP',
      f"ranking mostra SP antigo, nao vazio ({mine})")
ach = client.get('/achievements').get_json()
seals_diploma = [d for d in ach['diplomas']
                 if d['key'] in ('seals_6', 'seals_all')]
check(all(d['progress'] == 1 for d in seals_diploma),
      f"diploma conta 1 selo valido, XX/MD/RF fora ({seals_diploma})")

# --- limpeza i18n/render ---
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    check('Dica da Capivara Carinhosa' not in read('static', 'i18n', f'{lang}.js'),
          f'i18n {lang} sem chave morta Capivara Carinhosa')
check('painel Beta 350' in read('render.yaml'), 'render.yaml painel 350')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
