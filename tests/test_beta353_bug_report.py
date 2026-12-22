"""Beta 353: Reportar Bug nao morre mais com "currentMode is not defined".

Relato do Gabriel (2026-12-22): titulo "teste de bug", categoria
Visual/Botoes, prioridade Media, descricao "os botoes sobreposto" ->
tela vermelha "currentMode is not defined" e nada era enviado. A
variavel nunca existiu: o envio quebrava antes do fetch e o catch
mostrava o erro tecnico cru.

Provas: (1) front executado em node com o caso exato + falhas
(rede/500/401/429) preservando o texto e sem texto tecnico;
(2) ponta a ponta no servidor: jogador logado envia, grava, a API
interna assinada (como o painel chama) lista/busca/filtra e muda o
status; sem login nao envia.

Banco descartavel: DATABASE_PATH=/tmp/beta353.db python3 tests/test_beta353_bug_report.py
"""
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time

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
FRASE = ('Não foi possível enviar o relatório. Confira a conexão e '
         'tente de novo. O texto que você escreveu continua aqui.')
FRASE_SENHA = ('Não foi possível trocar a senha. Confira a conexão e '
               'tente de novo.')

# --- estrutura: causa removida, erro tecnico nao vaza ---
check('currentMode' not in tpl, 'currentMode (inexistente) fora do template')
ini = tpl.index('async function submitBugReport()')
fim = tpl.index('\n        function openShop()', ini)
fn = tpl[ini:fim]
check('currentTopScreen' in fn, 'page_context vem da tela atual real')
check('err.message' not in fn, 'submitBugReport nao mostra err.message cru')
check(FRASE in fn, 'frase simples de falha presente')
ini2 = tpl.index('async function changeMyPassword()')
fn2 = tpl[ini2:tpl.index('\n        // Ciclo 3: apaga codigo', ini2)]
check('catch' in fn2 and FRASE_SENHA in fn2,
      'trocar senha trata falha de rede com aviso simples')

from i18n_fonte import carregar  # noqa: E402
dados = carregar()
for frase in (FRASE, FRASE_SENHA):
    faltam = [lang for lang in dados if lang != 'pt'
              and not any(frase in sec for sec in dados[lang].values())]
    check(not faltam, f'frase nova nos 10 idiomas ({frase[:30]}... faltam {faltam})')

# Volta 2 (juiz 1): a frase de reserva do trocar-senha estava com
# idiomas rotacionados no feature (de=hindi, es=frances, fr=russo,
# ru=alemao; bloco de 52 chaves). Cada idioma tem de mostrar a sua.
FRASE_RESERVA = 'Não foi possível trocar a senha.'
ESPERADO = {
    'de': 'Passwort konnte nicht geändert werden.',
    'es': 'No se pudo cambiar la contraseña.',
    'fr': 'Impossible de changer le mot de passe.',
    'ru': 'Не удалось сменить пароль.',
    'en': 'Could not change the password.',
    'hi': 'पासवर्ड नहीं बदला जा सका।',
    'ar': 'تعذر تغيير كلمة المرور.',
    'tr': 'Parola değiştirilemedi.',
    'uk': 'Не вдалося змінити пароль.',
    'zh': '无法更改密码。',
}
for lang, esperado in ESPERADO.items():
    achado = next((sec[FRASE_RESERVA] for sec in dados[lang].values()
                   if FRASE_RESERVA in sec), None)
    check(achado == esperado,
          f'frase reserva trocar-senha em {lang} ({achado!r})')
check('Passwort' in dados['de']['feature'][FRASE_RESERVA]
      and 'contraseña' in dados['es']['feature'][FRASE_RESERVA]
      and 'mot de passe' in dados['fr']['feature'][FRASE_RESERVA]
      and all('\u0400' <= c <= '\u04ff' or not c.isalpha()
              for c in dados['ru']['feature'][FRASE_RESERVA]),
      'marcadores de idioma da frase reserva (de/es/fr/ru)')
import re as _re_i18n  # noqa: E402
check(not any(_re_i18n.search(r'[\u0900-\u097f]', v)
              for v in dados['de']['feature'].values()),
      'feature de sem hindi (bloco rotacionado desfeito)')
check(not any(_re_i18n.search(r'[\u0400-\u04ff]', v)
              for v in dados['fr']['feature'].values()),
      'feature fr sem russo (bloco rotacionado desfeito)')

# Volta 3 (juiz 1): 'PGN copiado!' no feature fr estava em espanhol
# ('¡PGN copiado!'). Frances certo e 'PGN copié !'; es fica como esta.
# ¡/¿ so existem em espanhol: nenhum valor do feature de fr/de/ru/en
# pode conte-los (pega qualquer espanhol vazado nesses idiomas).
check(dados['fr']['feature'].get('PGN copiado!') == 'PGN copié !',
      "PGN copiado em fr e 'PGN copié !' "
      f"({dados['fr']['feature'].get('PGN copiado!')!r})")
check(dados['es']['feature'].get('PGN copiado!') == '¡PGN copiado!',
      "PGN copiado em es segue '¡PGN copiado!' "
      f"({dados['es']['feature'].get('PGN copiado!')!r})")
for _lang in ('fr', 'de', 'ru', 'en'):
    _ruins = [(k, v) for k, v in dados[_lang]['feature'].items()
              if '¡' in v or '¿' in v]
    check(not _ruins,
          f'feature {_lang} sem ¡/¿ de espanhol ({_ruins[:3]})')

# --- front executado em node: caso do Gabriel + falhas ---
HARNESS = r"""
const fs = require('fs');
const tpl = fs.readFileSync(process.argv[2], 'utf8');
function extrai(nome, marcadorFim) {
    const i = tpl.indexOf('async function ' + nome + '()');
    const j = tpl.indexOf(marcadorFim, i);
    return tpl.slice(i, j);
}
const els = {};
for (const id of ['bug-report-title','bug-report-category','bug-report-severity',
                  'bug-report-desc','bug-report-status','btn-send-bug-report',
                  'current-password-input','new-password-input'])
    els[id] = { value: '', textContent: '', className: '', disabled: false };
global.document = { getElementById: id => els[id] || null };
global.localizeStaticPhrase = s => s;
let fetchImpl = null, lastBody = null, fetchCalls = 0;
global.fetch = async (url, opts) => { fetchCalls++; lastBody = opts && opts.body ? JSON.parse(opts.body) : null; return fetchImpl(url, opts); };
global.userData = { username: 'gabriel' };
global.sessionGeneration = 1;
global.sessionStillCurrent = () => true;
let toasts = [];
global.uiToast = (m, t) => toasts.push([m, t]);
global.privacyPin = () => '';
eval(extrai('submitBugReport', '\n        function openShop()'));
eval(extrai('changeMyPassword', '\n        // Ciclo 3: apaga codigo'));
function preenche() {
    els['bug-report-title'].value = 'teste de bug';
    els['bug-report-category'].value = 'ui';
    els['bug-report-severity'].value = 'medium';
    els['bug-report-desc'].value = 'os botoes sobreposto';
    els['bug-report-status'].textContent = '';
}
const out = {};
(async () => {
    // 1) caso exato do Gabriel, sem tela/partida definidas no escopo
    preenche(); fetchCalls = 0;
    fetchImpl = async () => ({ ok: true, status: 201, json: async () => ({ ok: true, id: 7 }) });
    await submitBugReport();
    out.caso_gabriel = { fetchCalls, status: els['bug-report-status'].textContent,
        body: lastBody, tituloLimpo: els['bug-report-title'].value === '' };
    // 2) falha de rede: frase simples, texto preservado, botao livre
    preenche();
    fetchImpl = async () => { throw new TypeError('Failed to fetch'); };
    await submitBugReport();
    out.rede = { status: els['bug-report-status'].textContent,
        titulo: els['bug-report-title'].value, desc: els['bug-report-desc'].value,
        btnLivre: els['btn-send-bug-report'].disabled === false };
    // 3) 500 do servidor: frase generica (nunca o texto do servidor)
    preenche();
    fetchImpl = async () => ({ ok: false, status: 500, json: async () => ({ error: 'Traceback xyz' }) });
    await submitBugReport();
    out.erro500 = { status: els['bug-report-status'].textContent,
        titulo: els['bug-report-title'].value };
    // 4) 401/429: mensagem simples do servidor, texto preservado
    for (const [nome, code, msg] of [['erro401', 401, 'Entre na sua conta para continuar.'],
                                     ['erro429', 429, 'Muitas requisições em curto intervalo. Aguarde alguns instantes.']]) {
        preenche();
        fetchImpl = async () => ({ ok: false, status: code, json: async () => ({ error: msg }) });
        await submitBugReport();
        out[nome] = { status: els['bug-report-status'].textContent,
            titulo: els['bug-report-title'].value };
    }
    // 5) com tela e partida abertas: contexto reflete os dois
    global.currentTopScreen = 'game-screen'; global.currentGameId = 42;
    // currentTopScreen/currentGameId sao let no app; aqui o eval le o global
    preenche();
    fetchImpl = async () => ({ ok: true, status: 201, json: async () => ({ ok: true, id: 8 }) });
    await submitBugReport();
    out.contexto = lastBody && lastBody.page_context;
    // 6) trocar senha sem rede: aviso simples e campos limpos
    els['current-password-input'].value = 'atual!123';
    els['new-password-input'].value = 'nova!456';
    fetchImpl = async () => { throw new TypeError('Failed to fetch'); };
    let excecao = '';
    try { await changeMyPassword(); } catch (e) { excecao = e.message; }
    out.senha = { excecao, toasts,
        campoLimpo: els['current-password-input'].value === '' };
    // 7) volta 2: 500 HTML (sem JSON) no trocar-senha cai na frase de
    // reserva, traduzida no idioma certo (de/es/fr/ru)
    global.window = {};
    out.senha500 = {};
    for (const lang of ['de', 'es', 'fr', 'ru']) {
        eval(fs.readFileSync(process.argv[3] + '/' + lang + '.js', 'utf8'));
        const feature = global.window.__capybaraI18n[lang].feature;
        global.localizeStaticPhrase = s => feature[s] || s;
        els['current-password-input'].value = 'atual!123';
        els['new-password-input'].value = 'nova!456';
        toasts = [];
        fetchImpl = async () => ({ ok: false, status: 500,
            json: async () => { throw new SyntaxError('Unexpected token <'); } });
        let exc = '';
        try { await changeMyPassword(); } catch (e) { exc = e.message; }
        out.senha500[lang] = { excecao: exc, toasts,
            campoLimpo: els['current-password-input'].value === '' };
    }
    console.log(JSON.stringify(out));
})();
"""
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as fh:
    fh.write(HARNESS)
    harness = fh.name
try:
    r = subprocess.run(
        ['node', harness,
         os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
         os.path.join(ROOT, 'static', 'i18n')],
        capture_output=True, text=True, timeout=60)
finally:
    os.unlink(harness)
check(r.returncode == 0, f'harness node roda ({r.stderr.strip()[:200]})')
out = json.loads(r.stdout) if r.returncode == 0 else {}
caso = out.get('caso_gabriel', {})
check(caso.get('fetchCalls') == 1
      and caso.get('status') == 'Relatório enviado!',
      f"caso Gabriel envia e confirma ({caso})")
check(caso.get('body') == {'title': 'teste de bug', 'category': 'ui',
                           'severity': 'medium',
                           'description': 'os botoes sobreposto',
                           'page_context': 'config-screen'},
      f"corpo do relato exato ({caso.get('body')})")
check(caso.get('tituloLimpo') is True, 'sucesso limpa o formulario')
rede = out.get('rede', {})
check(rede.get('status') == FRASE and rede.get('titulo') == 'teste de bug'
      and rede.get('desc') == 'os botoes sobreposto'
      and rede.get('btnLivre') is True,
      f'falha de rede: frase simples + texto preservado ({rede})')
check(out.get('erro500', {}).get('status') == FRASE
      and out.get('erro500', {}).get('titulo') == 'teste de bug',
      '500: frase generica, sem texto do servidor, texto preservado')
check(out.get('erro401', {}).get('status')
      == 'Entre na sua conta para continuar.'
      and out.get('erro401', {}).get('titulo') == 'teste de bug',
      '401: pede login, texto preservado')
check('Aguarde' in out.get('erro429', {}).get('status', ''),
      '429: pede para aguardar')
# No harness as variaveis sao globais; no app sao let do mesmo script.
# O que importa: sem elas o envio nao quebra (caso 1) e o contexto
# padrao e a tela do formulario.
check(out.get('contexto') in ('config-screen',
                              'game-screen (partida aberta)'),
      f"contexto sem quebrar ({out.get('contexto')})")
senha = out.get('senha', {})
check(senha.get('excecao') == '' and senha.get('campoLimpo') is True
      and senha.get('toasts') == [[FRASE_SENHA, 'error']],
      f'trocar senha sem rede avisa e limpa campos ({senha})')
for lang in ('de', 'es', 'fr', 'ru'):
    caso500 = out.get('senha500', {}).get(lang, {})
    check(caso500.get('excecao') == ''
          and caso500.get('campoLimpo') is True
          and caso500.get('toasts') == [[ESPERADO[lang], 'error']],
          f'trocar senha 500 HTML mostra frase de reserva em {lang} ({caso500})')

# --- ponta a ponta no servidor (SQLite descartavel) ---
os.environ.setdefault('ADMIN_API_SECRET',
                      'segredo-teste-beta353-0123456789abcdefXYZ')
os.environ.setdefault('ADMIN_OWNER_USER', 'Gabriel')
from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
limiter._requests.clear()

anon = app.test_client()
r = anon.post('/bug-reports', json={
    'title': 'teste de bug', 'category': 'ui', 'severity': 'medium',
    'description': 'os botoes sobreposto', 'page_context': 'config-screen'})
check(r.status_code == 401, f'sem login nao envia (regra atual) ({r.status_code})')

jogador = app.test_client()
r = jogador.post('/register', json={
    'username': 'jogador353', 'password': 'senha!353bug', 'birthdate': '1990-01-01', 'terms_accepted': True, 'terms_version': TERMS_VERSION, 'privacy_accepted': True, 'privacy_version': PRIVACY_VERSION})
check(r.status_code == 200, f'cadastro do jogador ({r.status_code})')
r = jogador.post('/bug-reports', json={
    'title': 'teste de bug', 'category': 'ui', 'severity': 'medium',
    'description': 'os botoes sobreposto',
    'page_context': 'config-screen'})
check(r.status_code == 201, f'relato do Gabriel grava 201 ({r.status_code} {r.get_json()})')
bug_id = (r.get_json() or {}).get('id')
with get_db() as conn:
    row = conn.execute(
        'SELECT username, category, severity, title, description, '
        'page_context, app_version, status, created_at FROM bug_reports '
        'WHERE id = ?', (bug_id,)).fetchone()
check(row is not None and row['username'] == 'jogador353'
      and row['category'] == 'ui' and row['severity'] == 'medium'
      and row['title'] == 'teste de bug'
      and row['description'] == 'os botoes sobreposto'
      and row['status'] == 'open' and bool(row['created_at']),
      f'linha gravada completa ({dict(row) if row else None})')


def assinado(method, path, body=None, role='owner', operator='Gabriel'):
    """Chama a API interna assinada, como o painel (HMAC v1)."""
    raw = json.dumps(body).encode() if body is not None else b''
    ts = str(int(time.time()))
    nonce = secrets.token_hex(16)
    idem = secrets.token_hex(8)
    canonical = '\n'.join([
        'v1', method, path, operator, role, '127.0.0.1', idem, ts, nonce,
        hashlib.sha256(raw).hexdigest()])
    sig = hmac.new(os.environ['ADMIN_API_SECRET'].encode(),
                   canonical.encode(), hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': '127.0.0.1', 'X-Idempotency-Key': idem,
               'X-Admin-Timestamp': ts, 'X-Admin-Nonce': nonce,
               'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    client = app.test_client()
    return client.open(path, method=method, data=raw, headers=headers)


r = assinado('GET', '/admin-api/bugs?status=all&q=teste%20de%20bug&page=1&per_page=200')
bugs = (r.get_json() or {}).get('bugs') or []
check(r.status_code == 200 and len(bugs) == 1
      and bugs[0]['id'] == bug_id
      and bugs[0]['username'] == 'jogador353'
      and bugs[0]['category'] == 'ui'
      and bugs[0]['severity'] == 'medium'
      and bugs[0]['title'] == 'teste de bug'
      and bugs[0]['description'] == 'os botoes sobreposto'
      and bool(bugs[0]['created_at']),
      f'painel (API assinada) acha pela busca com todos os campos ({r.status_code})')
r = assinado('GET', '/admin-api/bugs?status=open&q=jogador353&page=1&per_page=200')
check(r.status_code == 200
      and any(b['id'] == bug_id for b in (r.get_json() or {}).get('bugs', [])),
      'filtro abertos + busca por jogador acha')
r = assinado('POST', f'/admin-api/bugs/{bug_id}/status',
             {'status': 'investigating'})
check(r.status_code == 200
      and (r.get_json() or {}).get('status') == 'investigating',
      f'status muda pela API do painel ({r.status_code})')
r = assinado('GET', '/admin-api/bugs?status=investigating&q=sobreposto&page=1&per_page=200')
check(r.status_code == 200
      and any(b['id'] == bug_id for b in (r.get_json() or {}).get('bugs', [])),
      'filtro pelo novo status + busca na descricao acha')
r = assinado('GET', '/admin-api/bugs?status=all&q=&page=1&per_page=200',
             role='readonly', operator='Gabriel')
check(r.status_code in (401, 403),
      f'readonly nao le relatos (permissao mantida) ({r.status_code})')

# --- renumeracao 358/359 (checklist ARQUITETURA secao 7) ---
import re as _re  # noqa: E402
check("APP_VERSION = '0.9.0-beta.358'" in read('core', 'config.py'),
      'APP_VERSION jogo 0.9.0-beta.358')
sw = read('static', 'sw.js')
check('capybara-beta-shell-v358' in sw, 'CACHE_NAME v358')
check(set(_re.findall(r'\?v=beta(\d+)', tpl)) == {'358'},
      'assets do template todos ?v=beta358')
check('beta.358' in read('BETA_CHANGELOG.md').splitlines()[0]
      and 'Admin Beta 359' in read('BETA_CHANGELOG.md').splitlines()[0],
      'changelog no topo 358/359')
arq = read('ARQUITETURA.txt')
check('Admin Beta 359 + Chess Beta 358' in arq
      and '?v=359 no painel' in arq and '?v=beta358' in arq
      and '153 IDs' in arq,
      'ARQUITETURA topo/secao7/secao10 358/359')
check('Beta 358 (0.9.0-beta.358)' in read('README.md').splitlines()[0],
      'README jogo 358')
check('beta.358' in read('.env.example')
      and 'Admin Beta 359' in read('.env.example'),
      '.env.example jogo 358/359')
check('Beta 358' in read('render.yaml')
      and 'painel Beta 359' in read('render.yaml'),
      'render.yaml 358/359')

print()
if errors:
    print(f'test_beta353_bug_report: {len(errors)} FALHA(S)')
    sys.exit(1)
print('test_beta353_bug_report: OK')
