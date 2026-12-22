"""Beta 359 (frente B): trilha ao entrar + data de aniversario.

Prova: (1) trilha padrao ligada ao entrar, 'false' salvo (quem
desligou) respeitado, comeca no login/primeiro toque/volta ao
navegador sem duplicar timer, para no logout, playlist fora;
(2) aniversario mostra "Voce tem X anos" ao completar a data
(3 formularios), so 6..99 no front E no servidor (limites
5/6/99/100, aniversario hoje/amanha, 31/02), menor de 13 segue
com a protecao existente (responsavel), frases nos 10 idiomas.

Banco descartavel novo:
    DATABASE_PATH=/tmp/beta359.db \\
        python3 tests/test_beta359_trilha_aniversario.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
_tmp = tempfile.mkdtemp()
os.environ['DATABASE_PATH'] = f'{_tmp}/t359.db'
os.environ.pop('DATABASE_URL', None)
os.environ.setdefault('APP_ENV', 'test')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


tpl = read('templates', 'index.html', 'index.html')

# --- 1) Trilha ao entrar (front) ---
check("let musicEnabled = safeStorageGet('capybara-music') !== 'false';"
      in tpl, 'padrao ligada; so false salvo mantem desligada')
check("safeStorageSet('capybara-music', String(musicEnabled))"
      in tpl, 'desligar/ligar persiste a preferencia')
check('function ensureBackgroundMusicOnEnter()' in tpl
      and tpl.count('ensureBackgroundMusicOnEnter()') >= 5,
      'ponto unico de entrada (login/toque/volta/troca de faixa)')
login_block = tpl.split('function completeLogin(data) {')[1] \
    .split('function gameSnapshotKey()')[0]
check('ensureBackgroundMusicOnEnter();' in login_block,
      'completeLogin comeca a trilha ao entrar')
check('function resumeMusicOnReturn()' in tpl
      and 'ensureBackgroundMusicOnEnter();\n        }' in tpl
      and "window.addEventListener('pageshow', resumeMusicOnReturn)"
      in tpl
      and "window.addEventListener('pagehide', pauseMusicForBackground)"
      in tpl,
      'voltar ao navegador retoma; sair/minimizar pausa')
check('stopBackgroundMusic();\n            currentGameId = null;' in tpl,
      'logout para a trilha (so para ao sair do jogo)')
check('musicPlayingTrack === userData.bgm_choice' in tpl
      and 'capybara-music-volume' in tpl
      and 'postProfileSettings({ bgm_choice:' in tpl,
      'sem duplicar timer; volume no aparelho, faixa no perfil')
check('playlistAudio' not in tpl and 'renderPlaylist' not in tpl,
      'playlist continua fora')

# Logica do ensure executada de verdade (node, stubs minimos).
node = shutil.which('node')
if node:
    ensure_src = tpl.split('function musicAllowedNow() {')[1] \
        .split('function toggleMusic(enabled) {')[0]
    ensure_src = 'function musicAllowedNow() {' + ensure_src
    script = """
let musicEnabled = true, musicTimer = null;
let userData = { username: 'gab', bgm_choice: 3 };
let starts = 0, stops = 0;
global.document = { hidden: false };
function applyMusicVolume() {}
function startBackgroundMusic() { starts++; musicTimer = 1;
  musicPlayingTrack = userData.bgm_choice; }
function stopBackgroundMusic() { stops++; musicTimer = null;
  musicPlayingTrack = null; }
""" + ensure_src + """
const assert = require('assert');
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 1, 'entrou: comeca');
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 1, 'de novo: nao duplica');
userData.bgm_choice = 5;  // troca de conta/faixa
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 2, 'faixa nova reinicia');
assert.strictEqual(stops, 1, 'timer antigo parado');
stopBackgroundMusic(); musicEnabled = false;  // quem desligou
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 2, 'desligada continua desligada');
musicEnabled = true; userData.username = '';  // tela de login
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 2, 'sem conta nao toca');
userData.username = 'gab'; document.hidden = true;  // aba oculta
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 2, 'aba oculta nao comeca');
document.hidden = false;  // voltou ao navegador
ensureBackgroundMusicOnEnter();
assert.strictEqual(starts, 3, 'voltou: retoma');
console.log('ensure ok');
"""
    proc = subprocess.run([node, '-e', script], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0 and 'ensure ok' in proc.stdout,
          f'ensureBackgroundMusicOnEnter executado '
          f'({proc.stderr.strip()[:200]})')
else:
    check(False, 'node ausente p/ executar logica da trilha')

# --- 2) Aniversario: servidor (limites, data fixa) ---
from core.age_gate import declared_band, parse_birthdate  # noqa: E402

HOJE = date(2026, 12, 22)


def band(day, month, year):
    return declared_band({'birthdate_parts': {
        'day': day, 'month': month, 'year': year}}, HOJE)


check(band(22, 12, 2021)[1] is not None
      and '6 e 99' in band(22, 12, 2021)[1],
      '5 anos (aniversario hoje) recusado 6..99')
check(band(22, 12, 2020) == ('under_13', None),
      '6 anos (aniversario hoje) aceito, faixa under_13')
check('6 e 99' in band(23, 12, 2020)[1],
      'faz 6 amanha = ainda 5, recusado')
check(band(22, 12, 1927) == ('18_plus', None),
      '99 anos (aniversario hoje) aceito')
check('6 e 99' in band(22, 12, 1926)[1],
      '100 anos (aniversario hoje) recusado')
check(band(23, 12, 1926) == ('18_plus', None),
      'faz 100 amanha = ainda 99, aceito')
check('não existe no calendário' in band(31, 2, 1990)[1],
      '31/02 mensagem simples')
check('futuro' in band(1, 1, 2027)[1], 'data futura recusada')
check(parse_birthdate('2020-12-22', HOJE)[1] == 6
      and parse_birthdate('2021-12-22', HOJE)[2] is None
      and parse_birthdate('1927-12-22', HOJE)[1] == 99
      and parse_birthdate('1926-12-22', HOJE)[2] is None,
      'parse_birthdate nos mesmos limites 6..99')

# --- 3) Aniversario: front (preview + regra executados) ---
for prefix in ('reg-birth', 'child-birth', 'legal-birth'):
    check(f'id="{prefix}-age"' in tpl, f'caixa de idade: {prefix}')
check("translateFeaturePhrase('Você tem {age} anos'" in tpl
      and 'function updateBirthdateAgePreview(prefix)' in tpl
      and "bindBirthdateAgePreview('reg-birth')" in tpl
      and "bindBirthdateAgePreview('child-birth')" in tpl
      and "updateBirthdateAgePreview('legal-birth')" in tpl,
      'preview ligado nos 3 formularios')
check("'A idade precisa ser entre 6 e 99 anos.'" in tpl
      and 'age < 6 || age > 99' in tpl,
      'front bloqueia fora de 6..99 com frase simples')

if node:
    front_src = tpl.split('function readBirthdateParts(prefix) {')[1] \
        .split('function bindBirthdateAgePreview(prefix) {')[0]
    front_src = 'function readBirthdateParts(prefix) {' + front_src
    script = """
const els = {};
function makeEl(id) { return els[id] = { id, value: '', textContent: '',
  style: {}, classList: { _s: new Set(['hidden']),
    add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
    toggle(c, force) { force ? this._s.add(c) : this._s.delete(c); },
    contains(c) { return this._s.has(c); } },
  setAttribute() {}, focus() { this.focused = true; } }; }
['day','month','year','age','error'].forEach(p => makeEl('reg-birth-' + p));
global.document = { getElementById: id => els[id] || null };
function localizeStaticPhrase(s) { return s; }
function translateFeaturePhrase(s, v) {
  return s.replace('{age}', String(v.age)); }
""" + front_src + """
const assert = require('assert');
const now = new Date();
function setBirth(yearsAgo, dayOffset = 0) {
  const d = new Date(now.getFullYear() - yearsAgo,
                     now.getMonth(), now.getDate() + dayOffset);
  els['reg-birth-day'].value = String(d.getDate());
  els['reg-birth-month'].value = String(d.getMonth() + 1);
  els['reg-birth-year'].value = String(d.getFullYear());
  updateBirthdateAgePreview('reg-birth');
}
setBirth(6);  // aniversario de 6 hoje
assert.strictEqual(els['reg-birth-age'].textContent, 'Você tem 6 anos');
assert.strictEqual(els['reg-birth-error'].textContent, '');
setBirth(6, 1);  // faz 6 amanha: ainda 5
assert.strictEqual(els['reg-birth-age'].textContent, 'Você tem 5 anos');
assert.ok(els['reg-birth-error'].textContent.includes('6 e 99'));
assert.ok(!els['reg-birth-day'].focused
          && !els['reg-birth-year'].focused, 'preview nao rouba foco');
setBirth(99);
assert.strictEqual(els['reg-birth-age'].textContent, 'Você tem 99 anos');
assert.strictEqual(els['reg-birth-error'].textContent, '');
setBirth(100);
assert.strictEqual(els['reg-birth-age'].textContent, 'Você tem 100 anos');
assert.ok(els['reg-birth-error'].textContent.includes('6 e 99'));
els['reg-birth-day'].value = '31'; els['reg-birth-month'].value = '2';
els['reg-birth-year'].value = '1990';
updateBirthdateAgePreview('reg-birth');
assert.strictEqual(els['reg-birth-age'].textContent, '',
                   '31/02 nao mostra idade');
assert.ok(els['reg-birth-error'].textContent
          .includes('não existe no calendário'));
els['reg-birth-year'].value = '199';  // incompleta
updateBirthdateAgePreview('reg-birth');
assert.strictEqual(els['reg-birth-age'].textContent, '');
assert.strictEqual(els['reg-birth-error'].textContent, '');
console.log('preview ok');
"""
    proc = subprocess.run([node, '-e', script], capture_output=True,
                          text=True, timeout=60)
    check(proc.returncode == 0 and 'preview ok' in proc.stdout,
          f'preview de idade executado ({proc.stderr.strip()[:200]})')

# --- 4) i18n das frases novas nos 10 idiomas ---
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    data = json.loads(re.search(
        r'__capybaraI18n\.\w+=(\{.*\});?\s*$',
        read('static', 'i18n', f'{lang}.js'), re.S).group(1))
    merged = {}
    for bucket in data.values():
        merged.update(bucket)
    check('Você tem {age} anos' in merged
          and '{age}' in merged['Você tem {age} anos']
          and 'A idade precisa ser entre 6 e 99 anos.' in merged
          and merged['A idade precisa ser entre 6 e 99 anos.']
          != 'A idade precisa ser entre 6 e 99 anos.',
          f'i18n {lang} idade 6..99')

# --- 5) Servidor de ponta a ponta: /register ---
import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402

app = _install(xadrez.app)
today = date.today()


def register(username, birth):
    client = app.test_client()
    client.environ_base['REMOTE_ADDR'] = '10.9.0.1'
    return client.post('/register', json={
        'username': username, 'password': 'Capy!359xyz',
        'birthdate_parts': {'day': birth.day, 'month': birth.month,
                            'year': birth.year},
        'terms_accepted': True, 'terms_version': TERMS_VERSION,
        'privacy_accepted': True, 'privacy_version': PRIVACY_VERSION})


r = register('idade5anos', date(today.year - 5, 1, 1))
check(r.status_code == 400
      and '6 e 99' in (r.get_json() or {}).get('error', ''),
      f'cadastro 5 anos recusado no servidor ({r.status_code})')
r = register('idade100anos', date(today.year - 100, 1, 1))
check(r.status_code == 400
      and '6 e 99' in (r.get_json() or {}).get('error', ''),
      f'cadastro 100 anos recusado no servidor ({r.status_code})')
r = register('idade10anos', date(today.year - 10, 1, 1))
check(r.status_code == 403
      and (r.get_json() or {}).get('error_code') == 'guardian_required',
      f'menor de 13 segue exigindo responsavel ({r.status_code})')
r = register('idade36anos', date(1990, 5, 7))
check(r.status_code == 200, f'adulto cadastra normal ({r.status_code})')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('Beta 359 frente B: tudo ok')
