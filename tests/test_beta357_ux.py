"""Beta 357: um botao so contra bot + Engine, termos uma vez so,
data dia/mes/ano clara, guia sem dourado de selecao e nome
completo Super GM Camargo.

Banco descartavel novo:
    DATABASE_PATH=/tmp/beta357.db python3 tests/test_beta357_ux.py
"""
import json
import os
import re
import sys
from datetime import date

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
css = read('static', 'capybara-beta.css')
bots = tpl.split('id="bots-area"', 1)[1].split('id="play-area"', 1)[0]

# --- 1) Um botao principal so + Engine separada ---
check(bots.count('id="btn-start-bot"') == 1
      and 'btn btn-primary">Jogar contra Capivarão (500 Elo)' in bots,
      'um botao principal, com nome do bot escolhido')
check('Stockfish (força personalizada)' not in bots
      and '>Jogar contra Stockfish</button>' not in bots,
      'card/botao antigo do Stockfish fora da tela de bots')
check('id="btn-engine-open"' in bots and '>Engine</span>' in bots
      and 'aria-controls="engine-panel"' in bots,
      'icone/botao Engine no topo da tela de bots')
panel = bots.split('id="engine-panel"', 1)[1]
check('class="hidden fixed' in bots.split('id="engine-panel"', 1)[0][-80:]
      or 'id="engine-panel" class="hidden' in bots,
      'folha Engine nasce fechada')
check('Não é o bot escolhido acima' in panel
      and 'id="btn-start-stockfish"' in panel
      and 'Jogar contra a Engine (Stockfish)' in panel
      and 'id="engine-strength"' in panel,
      'folha Engine: aviso, forca e acao rotulada como engine')
check("safeStorageSet('capybara-engine-strength'" in tpl
      and "safeStorageGet('capybara-engine-strength')" in tpl,
      'forca da Engine persiste no aparelho')
check("document.getElementById('engine-strength').value = select.value"
      not in tpl,
      'trocar de bot nao sobrescreve a forca da Engine')
check('id="selected-bot-summary"' in bots
      and "'Bot escolhido: {name} ({rating} Elo)'" in tpl
      and "'Jogar contra {name} ({rating} Elo)'" in tpl,
      'resumo + botao principal com bot escolhido')

# --- guia nao parece selecionado ---
check('.bot-card-guide { outline:' not in css
      and 'rgba(245,158,11,.85)' not in css,
      'guia sem contorno dourado fixo')
check('.bot-card-guide { box-shadow: inset 0 4px 0 #10b981; }' in css
      and '.bot-card-selected { border-color: #f59e0b;' in css
      and 'bot-card-check' in css and 'bot-card-check' in tpl,
      'guia = faixa verde; selecao = dourado + confere')
check(tpl.count('bot-card-selected') >= 1
      and "index === select.selectedIndex" in tpl,
      'selecao vem so do bot realmente escolhido')

# --- nome completo ---
from core.constants import OFFICIAL_BOTS, bot_name_replacement  # noqa: E402
check((10, 'Super GM Camargo', 2850, 'SP') in OFFICIAL_BOTS,
      'fonte unica: Super GM Camargo 2850 SP')
check(bot_name_replacement('Camargo') == 'Super GM Camargo',
      'migracao: registro antigo Camargo -> nome completo')
check('data-name="Super GM Camargo"' in tpl
      and 'Super GM Camargo · seu guia' in tpl
      and 'function displayBotName' in tpl,
      'grade/guia com nome completo; Super traduzido na tela')

# --- 2) Termos uma vez so (front) ---
check('let authIsLogin = true;' in tpl
      and 'authIsLogin = true;  // Beta 357: sair volta' in tpl,
      'tela abre e volta no login, sem termos de novo')
check('<label id="terms-label" class="hidden flex' in tpl
      and '<div id="auth-birthdate-box" class="hidden' in tpl,
      'termos/data escondidos no login; so ao criar conta')
check('needsAge' in tpl and "'/account/legal/accept'" in tpl
      and "'/account/legal/declare'" in tpl,
      'idade ja declarada: so reaceite, sem pedir data de novo')

# --- 3) Data dia/mes/ano ---
check('type="date"' not in tpl, 'sem seletor nativo de data')
for prefix in ('reg-birth', 'child-birth', 'legal-birth'):
    check(all(f'id="{prefix}-{part}"' in tpl
              for part in ('day', 'month', 'year')),
          f'campos dia/mes/ano: {prefix}')
check('function readBirthdateParts' in tpl
      and 'birthdate_parts: birth.parts' in tpl,
      'front valida e manda dia/mes/ano')
from core.age_gate import declared_band  # noqa: E402
HOJE = date(2026, 12, 22)
check(declared_band({'birthdate_parts': {'day': 7, 'month': 5,
                    'year': 1990}}, HOJE) == ('18_plus', None),
      'partes validas -> faixa, sem guardar a data')
check(declared_band({'birthdate_parts': {'day': '', 'month': 5,
                    'year': 1990}}, HOJE)[1].startswith('Falta o dia'),
      'erro diz que falta o dia')
check('4 números' in declared_band(
    {'birthdate_parts': {'day': 7, 'month': 5, 'year': '90'}}, HOJE)[1],
    'ano com 2 numeros pede os 4, sem adivinhar seculo')
check('não existe no calendário' in declared_band(
    {'birthdate_parts': {'day': 31, 'month': 2, 'year': 1990}}, HOJE)[1],
    '31/02 explica que a data nao existe')
check('futuro' in declared_band(
    {'birthdate_parts': {'day': 1, 'month': 1, 'year': 2027}}, HOJE)[1]
    or 'Confira o ano' in declared_band(
    {'birthdate_parts': {'day': 1, 'month': 1, 'year': 2027}}, HOJE)[1],
    'ano futuro recusado com frase clara')
check(declared_band({'birthdate_parts': {'day': 23, 'month': 12,
                    'year': 2013}}, HOJE)[0] == 'under_13',
      'fronteira menor de 13 intacta nas partes')

# --- i18n das frases novas nos 10 idiomas ---
frases = ['Super GM Camargo', 'Engine',
          'Jogar contra {name} ({rating} Elo)',
          'Bot escolhido: {name} ({rating} Elo)',
          'Não é o bot escolhido acima. Aqui você joga contra a '
          'engine Stockfish, na força que ajustar.',
          'Jogar contra a Engine (Stockfish)', 'Dia', 'Mês', 'Ano',
          'Falta o dia de nascimento. Exemplo: 7.',
          'Essa data não existe no calendário. Confira o dia e o mês.',
          'Confirme os Termos de Uso']
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    txt = read('static', 'i18n', f'{lang}.js')
    data = json.loads(re.search(r'__capybaraI18n\.\w+=(\{.*\});?\s*$',
                                 txt, re.S).group(1))
    merged = {}
    for bucket in data.values():
        merged.update(bucket)
    missing = [f for f in frases if f not in merged]
    check(not missing, f'i18n {lang} frases 357 ({missing})')

# --- back: aceitar, sair, entrar de novo -> nao aparece ---
import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
SENHA = 'Teste#1234'
_ip = [0]


def client():
    _ip[0] += 1
    c = app.test_client()
    c.environ_base['REMOTE_ADDR'] = f'10.7.0.{_ip[0]}'
    return c


def legal(**extra):
    payload = {'terms_accepted': True, 'terms_version': TERMS_VERSION,
               'privacy_accepted': True,
               'privacy_version': PRIVACY_VERSION}
    payload.update(extra)
    return payload


c = client()
r = c.post('/register', json=legal(
    username='novo357', password=SENHA,
    birthdate_parts={'day': 7, 'month': 5, 'year': 1990}))
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      f'conta nova com partes aceita uma vez ({r.status_code})')
c.post('/logout', json={})
r = c.post('/login', json={'username': 'novo357', 'password': SENHA})
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      'sair e entrar de novo: termos nao aparecem')
r = c.get('/auth/me')
check(r.get_json().get('needs_legal_action') is False,
      '/auth/me confirma: nada pendente')

# data invalida no cadastro: erro especifico, conta nao nasce
c2 = client()
r = c2.post('/register', json=legal(
    username='data357', password=SENHA,
    birthdate_parts={'day': 31, 'month': 2, 'year': 1990}))
check(r.status_code == 400
      and 'não existe no calendário' in r.get_json().get('error', ''),
      'cadastro 31/02: erro especifico')
c3 = client()
r = c3.post('/register', json=legal(
    username='menor357', password=SENHA,
    birthdate_parts={'day': 1, 'month': 1, 'year': date.today().year - 9}))
check(r.status_code == 403
      and r.get_json().get('error_code') == 'guardian_required',
      'menor de 13 pelas partes: responsavel, como antes')

# legado: confirma uma vez, nunca mais
leg = client()
r = leg.post('/register', json=legal(
    username='legado357', password=SENHA,
    birthdate_parts={'day': 7, 'month': 5, 'year': 1986}))
assert r.status_code == 200, r.get_json()
with get_db() as conn:
    uid = conn.execute("SELECT id FROM users WHERE username='legado357'"
                       ).fetchone()[0]
    conn.execute("UPDATE users SET age_band='unknown', age_declared_at=0,"
                 " legal_grace_until=0, account_created_at=? WHERE id=?",
                 (1797908400 - 86400, uid))
    conn.execute('DELETE FROM legal_acceptances WHERE user_id=?', (uid,))
leg.post('/logout', json={})
r = leg.post('/login', json={'username': 'legado357', 'password': SENHA})
check(r.get_json().get('needs_legal_action') is True
      and r.get_json().get('needs_age_declaration') is True,
      'legado sem confirmar: aparece uma vez apos entrar')
r = leg.post('/account/legal/declare', json=legal(
    birthdate_parts={'day': 7, 'month': 5, 'year': 1986}))
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      'confirmou idade+termos pelas partes')
leg.post('/logout', json={})
r = leg.post('/login', json={'username': 'legado357', 'password': SENHA})
check(r.get_json().get('needs_legal_action') is False,
      'legado confirmado: sair/entrar nao mostra de novo')

# versao nova (aceite velho): reaparece uma vez, so reaceite
with get_db() as conn:
    conn.execute("UPDATE legal_acceptances SET version='2000-01-01.1'"
                 " WHERE user_id=?", (uid,))
leg.post('/logout', json={})
r = leg.post('/login', json={'username': 'legado357', 'password': SENHA})
body = r.get_json()
check(body.get('needs_legal_action') is True
      and body.get('needs_age_declaration') is False
      and body.get('needs_legal_acceptance') is True,
      'versao nova: reaceite sem pedir idade de novo')
r = leg.post('/account/legal/accept', json=legal())
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      'reaceite grava a versao atual')
leg.post('/logout', json={})
r = leg.post('/login', json={'username': 'legado357', 'password': SENHA})
check(r.get_json().get('needs_legal_action') is False,
      'apos reaceite: nunca mais ate mudar a versao')

# --- Volta dos juizes 357 ---
# Juiz 1.1/1.2: varredura — "Camargo" visivel sempre com Super GM
# antes (Super traduzido), fora comentarios e nome legal do dono.
import glob as _glob
_super = ('Super GM Camargo', 'Súper GM Camargo', 'Süper GM Camargo',
          'Супер GM Camargo', 'सुपर GM Camargo', '超级 GM Camargo',
          'سوبر GM Camargo')
_sujos = []
for _f in (['templates/index.html/index.html']
           + sorted(_glob.glob(os.path.join(ROOT, 'static', '**', '*.js'),
                               recursive=True))):
    _path = _f if os.path.isabs(_f) else os.path.join(ROOT, _f)
    if 'static/i18n/' in _path:
        continue  # chaves PT antigas ficam; valores conferidos abaixo
    _em_comentario = False
    for _ln, _line in enumerate(open(_path, encoding='utf-8'), 1):
        _txt = _line.strip()
        if _em_comentario:
            if '*/' in _line:
                _em_comentario = False
            continue
        if _txt.startswith('/*') and '*/' not in _txt[2:]:
            _em_comentario = True
            continue
        if _txt.startswith(('//', '/*', '*', '<!--')):
            continue
        _resto = _line.split('// Beta')[0].split('// Ciclo')[0]
        _resto = _resto.replace("name === 'Camargo'", '')
        _resto = _resto.replace('(?:Super GM )?Camargo', '')  # regex legado
        for _ok in _super:
            _resto = _resto.replace(_ok, '')
        if 'Camargo' in _resto and 'camargo-' not in _resto \
                and 'camargo_' not in _resto \
                and 'data-guide' not in _resto:
            _sujos.append(f'{os.path.relpath(_path, ROOT)}:{_ln}')
check(not _sujos, f'varredura nome completo sem resto ({_sujos[:5]})')
for _lang in ('ru', 'uk'):
    _txt = read('static', 'i18n', f'{_lang}.js')
    check('Камарго' not in _txt and 'Супер GM Camargo' in _txt,
          f'{_lang}: Super traduzido, Camargo latino')
check('Resumo do Super GM Camargo' in read('static', 'js', 'immersao.js')
      and 'lição com o Super GM Camargo' in read(
          'static', 'capybara-studies.js'),
      'imersao/estudos com nome completo')
# Juiz 1.3: tutorial/help manda para o botao Engine
check(tpl.count('botão Engine no topo da tela de Bots') >= 2
      and 'barrinha de força é só do Stockfish' not in tpl
      and 'strength slider is only for Stockfish' not in tpl,
      'tutorial passo 2 + ajuda citam o botao Engine')
# Juiz 1.4: folha Engine mostra cor/ritmo atuais
check('id="engine-color-time"' in tpl
      and "getElementById('select-color')" in tpl
      and "getElementById('select-time')" in tpl
      and 'Cor: {color} · Ritmo: {time}' in tpl,
      'folha Engine le cor/ritmo ao abrir')
# Juiz 2.4 front: crianca com PIN, trava suprime, desbloqueio cobra
check('id="legal-pin-box"' in tpl and 'legal-guardian-pin-confirm' in tpl
      and 'data.kids_lock_active) return' in tpl
      and 'maybeShowLegalModal({ ...userData' in tpl,
      'modal crianca com PIN; trava suprime; desbloqueio cobra')
check('ensureLegalVersions' in tpl
      and 'terms_version: currentTermsVersion,' in tpl.replace(' ', ' ').replace(
          'terms_version: currentTermsVersion }', 'terms_version: currentTermsVersion,')
      or 'terms_version: currentTermsVersion' in tpl,
      'front sempre envia versoes declaradas')

# Juiz 2.2: age_band sozinho nao declara em nenhum endpoint
check(declared_band({'age_band': '18_plus'}, HOJE) == (None, None),
      'declared_band ignora age_band sem data')
c4 = client()
r = c4.post('/register', json=legal(username='band357', password=SENHA,
                                    age_band='18_plus'),
            headers={'X-Test-Register-Raw': '1'})
check(r.status_code == 400, 'register so age_band recusado')
r = leg.post('/account/legal/declare', json=legal(age_band='18_plus'))
check(r.status_code == 400, 'declare so age_band recusado')

# Juiz 2.3: sem versao declarada nao grava
_sem = {'terms_accepted': True, 'privacy_accepted': True}
c5 = client()
r = c5.post('/register', json=dict(
    _sem, username='semver357', password=SENHA,
    birthdate_parts={'day': 7, 'month': 5, 'year': 1990}),
    headers={'X-Test-Register-Raw': '1'})
check(r.status_code == 400
      and 'Recarregue a página' in r.get_json().get('error', ''),
      'register sem versao: erro claro pedindo recarregar')
r = leg.post('/account/legal/accept', json=dict(_sem))
check(r.status_code == 400
      and 'Recarregue a página' in r.get_json().get('error', ''),
      'accept sem versao recusado')
r = leg.post('/account/legal/declare', json=dict(
    _sem, birthdate_parts={'day': 7, 'month': 5, 'year': 1986}))
check(r.status_code == 400, 'declare sem versao recusado')

# Juiz 2.1 + 2.4 back: crianca nao se promove; reaceite com PIN
pai = client()
r = pai.post('/register', json=legal(
    username='pai357', password=SENHA,
    birthdate_parts={'day': 7, 'month': 5, 'year': 1990}))
assert r.status_code == 200, r.get_json()
r = pai.post('/account/child/create', json=dict(
    _sem, username='filho357', password=SENHA,
    birthdate_parts={'day': 1, 'month': 1,
                     'year': date.today().year - 8},
    guardian_consent=True, pin='1234'))
check(r.status_code == 400, 'child-create sem versao recusado')
r = pai.post('/account/child/create', json=legal(
    username='filho357', password=SENHA, age_band='under_13',
    guardian_consent=True, pin='1234'))
check(r.status_code == 400, 'child-create so age_band recusado')
r = pai.post('/account/child/create', json=legal(
    username='filho357', password=SENHA,
    birthdate_parts={'day': 1, 'month': 1,
                     'year': date.today().year - 8},
    guardian_consent=True, pin='1234'))
check(r.status_code == 201, f'responsavel cria crianca ({r.status_code})')
filho = client()
r = filho.post('/login', json={'username': 'filho357',
                               'password': SENHA})
check(r.status_code == 200
      and r.get_json().get('is_child_account') is True,
      'crianca loga')
r = filho.post('/account/legal/declare', json=legal(
    birthdate_parts={}, age_band='18_plus', pin='1234'))
check(r.status_code == 400,
      'sonda juiz 2.1: {} + age_band 18_plus nao promove')
r = filho.post('/account/legal/declare', json=legal(
    age_band='18_plus', pin='1234'))
check(r.status_code == 400, 'crianca sem data nao se promove')
with get_db() as conn:
    _uid = conn.execute("SELECT id, age_band FROM users"
                        " WHERE username='filho357'").fetchone()
    check(_uid[1] == 'under_13', 'crianca segue under_13')
    conn.execute("UPDATE legal_acceptances SET version='2000-01-01.1'"
                 " WHERE user_id=?", (_uid[0],))
filho.post('/logout', json={})
r = filho.post('/login', json={'username': 'filho357',
                               'password': SENHA})
check(r.get_json().get('needs_legal_action') is True
      and r.get_json().get('is_child_account') is True,
      'crianca com versao nova: modal aparece (com PIN)')
r = filho.post('/account/legal/accept', json=legal())
check(r.status_code == 403, 'reaceite da crianca sem PIN recusado')
r = filho.post('/account/legal/accept', json=legal(pin='1234'))
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      'responsavel reaceita com PIN')

print('\n%d falhas' % len(errors) if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
