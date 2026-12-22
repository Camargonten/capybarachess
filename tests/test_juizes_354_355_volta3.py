"""Volta 3 dos 3 juizes (354/355): residuos provados.

Banco descartavel novo:
    DATABASE_PATH=/tmp/volta3.db python3 tests/test_juizes_354_355_volta3.py
"""
import json
import os
import re
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('ADMIN_API_SECRET', 'segredo-teste-' + 'x9K2' * 12)

errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as fh:
        return fh.read()


import xadrez  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402
from core.db import get_db  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
SENHA = 'Teste#1234'
_ip = [200]


def client():
    _ip[0] += 1
    c = app.test_client()
    c.environ_base['REMOTE_ADDR'] = f'10.9.0.{_ip[0] % 250}'
    return c


def birth(years):
    today = date.today()
    try:
        return today.replace(year=today.year - years).isoformat()
    except ValueError:
        return today.replace(year=today.year - years, day=28).isoformat()


def register(name, years=30):
    c = client()
    r = c.post('/register', json={
        'username': name, 'password': SENHA,
        'birthdate': birth(years), 'terms_accepted': True,
        'terms_version': TERMS_VERSION, 'privacy_accepted': True,
        'privacy_version': PRIVACY_VERSION})
    assert r.status_code == 200, (name, r.status_code, r.get_json())
    return c


def db_exec(sql, params=()):
    with get_db() as conn:
        conn.execute(sql, params)
        conn.commit()


# ---------- J1: falas 12/13 + traco + varredura de scripts ----------
tpl = read('templates', 'index.html', 'index.html')
linha12 = [l for l in tpl.splitlines()
           if l.strip().startswith('12: { start:')][0]
linha13 = [l for l in tpl.splitlines()
           if l.strip().startswith('13: { start:')][0]
check('कापिवारा कारिन्योज़ा' in linha12
      and 'كابيفارا كارينيوزا' in linha12
      and 'Капивара Кариньоза' in linha12,
      'J1 bot12 hi/ar/ru/uk nome ficticio transliterado')
check('Рей да Лагоа' in linha13 and 'रेई दा लागोआ' in linha13
      and 'ري دا لاغوا' in linha13 and '1967' not in linha13,
      'J1 bot13 ru/hi/uk/ar ficticio, sem 1967 na fala')
check('data-trait="Guardião da lagoa"' in tpl
      and ('cavan' + 'haque') not in tpl.casefold(),
      'J1 traco de pessoa real fora do cartao/tutorial (case-insens.)')
linha_tutorial = [l for l in tpl.splitlines()
                  if 'const tutorialSteps' in l][0]
check('Rei da Lagoa, Guardião da lagoa' in linha_tutorial,
      'J1 tutorial: Rei da Lagoa = Guardiao da lagoa')
avatar13 = read('static', 'avatars', 'rei_da_lagoa.svg')
check('1967' not in avatar13 and 'bg_rei_da_lagoa' in avatar13,
      'J1 avatar13 capivara da lagoa sem 1967')
check(('bg_' + 'rafa') not in read('static', 'avatars',
                                   'capivara_carinhosa.svg'),
      'J1 avatar12 sem id do nome real')
# Varredura volta 4 (J1): nome/traco de pessoa real nao pode
# restar em NENHUM texto entregue -- case-insensitive (a volta 3
# era case-sensitive e o tutorial em minusculas passou), arvore
# inteira do jogo (raiz, docs/, playstore/, licenses/, scripts/,
# tests/ inclusive), painel irmao e ZIPs (recem-empacotados pelos
# package_beta.py dos dois lados + entregues 354/355 se existirem
# em ~/workspace/your_files). Termos fragmentados: o literal nao
# fica nem neste teste, senao a varredura do ZIP acusaria a si.
proibidos = ['Men' + 'des', 'Мен' + 'дес', 'में' + 'डेस',
             'مي' + 'نديس', 'Rafa' + 'Chess', 'राफ़ा' + 'चेस',
             'رافا' + 'تشيس', 'cavan' + 'haque', 'goa' + 'tee',
             'rei ' + 'deles', 'bg_' + 'rafa',
             # sobrenomes das lendas (parodias nao casam: acento/
             # sufixo diferentes; pools genericos de nome fora)
             'Carl' + 'sen', 'Caru' + 'ana', 'Eri' + 'gaisi',
             'Domma' + 'raju', 'Praggna' + 'nandhaa',
             'Abdusa' + 'ttorov', 'Firou' + 'zja',
             'Nepomni' + 'achtchi', 'Aro' + 'nian',
             'Vachier' + '-Lagrave', 'Kram' + 'nik',
             'Kaspa' + 'rov', 'Kar' + 'pov', 'Capa' + 'blanca',
             'Pol' + 'gar', 'Hou ' + 'Yifan', 'Kone' + 'ru',
             'Goryach' + 'kina', 'Dzag' + 'nidze', 'Cram' + 'ling']
_proibidos_cf = [termo.casefold() for termo in proibidos]
_BINARIOS = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico',
             '.gz', '.zip', '.db', '.sqlite', '.pyc', '.woff',
             '.woff2', '.ttf', '.mp3', '.wav', '.pdf'}
achados = []


def _varre_texto(origem, texto):
    dobrado = texto.casefold()
    for termo in _proibidos_cf:
        if termo in dobrado:
            achados.append((origem, termo))


def _varre_arvore(base, rotulo):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames
                       if d not in ('__pycache__', '.git', '.venv',
                                    'venv', 'node_modules')]
        for nome in filenames:
            if os.path.splitext(nome)[1].lower() in _BINARIOS:
                continue
            caminho = os.path.join(dirpath, nome)
            try:
                with open(caminho, encoding='utf-8') as fh:
                    texto = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            _varre_texto(
                f'{rotulo}:{os.path.relpath(caminho, base)}', texto)


def _varre_zip(caminho, rotulo):
    import zipfile
    with zipfile.ZipFile(caminho) as zf:
        for nome in zf.namelist():
            if os.path.splitext(nome)[1].lower() in _BINARIOS:
                continue
            try:
                texto = zf.read(nome).decode('utf-8')
            except (UnicodeDecodeError, KeyError):
                continue
            _varre_texto(f'{rotulo}:{nome}', texto)


_varre_arvore(ROOT, 'jogo')
painel = os.path.normpath(os.path.join(
    ROOT, '..', '..', 'admin', 'capybara-admin'))
tem_painel = os.path.isdir(painel)
if tem_painel:
    _varre_arvore(painel, 'painel')
    with open(os.path.join(painel, 'ARQUITETURA.txt'),
              encoding='utf-8') as fh:
        check(fh.read() == read('ARQUITETURA.txt'),
              'J1 ARQUITETURA identico jogo/painel')
else:
    print('skip painel irmao ausente (so jogo/ZIP do jogo)')
import importlib.util  # noqa: E402
import tempfile  # noqa: E402
with tempfile.TemporaryDirectory() as _tmp:
    _lados = [('zip-jogo', ROOT)]
    if tem_painel:
        _lados.append(('zip-painel', painel))
    for _rotulo, _base in _lados:
        _spec = importlib.util.spec_from_file_location(
            'pkg_' + _rotulo.replace('-', '_'),
            os.path.join(_base, 'scripts', 'package_beta.py'))
        _pkg = importlib.util.module_from_spec(_spec)
        _spec.loader.exec_module(_pkg)
        _saida = os.path.join(_tmp, _rotulo + '.zip')
        _pkg.build_package(_base, _saida)
        _varre_zip(_saida, _rotulo)
    for _nome in ('Capybara_Chess_Beta_354.zip',
                  'Capybara_Admin_Beta_355.zip'):
        _entregue = os.path.expanduser(
            os.path.join('~/workspace/your_files', _nome))
        if os.path.isfile(_entregue):
            _varre_zip(_entregue, 'entregue:' + _nome)
check(not achados,
      'J1 varredura case-insensitive raiz/docs/painel/ZIPs '
      f'sem nome real {achados[:5]}')

# ---------- J1: selos internos / Elo Capybara Chess ----------
for termo in ('Selo Oficial', 'Elo FIDE', 'rating FIDE',
              'rating oficial'):
    check(termo not in tpl, f'J1 template sem "{termo}"')
check('Elo Capybara Chess' in tpl
      and 'rating Capybara Chess' in tpl
      and 'Exibir selo interno de mestre no nick' in tpl
      and 'Selo interno do jogo ativo' in tpl
      and 'Seu selo interno ativo: {seal}' in tpl,
      'J1 ranking/fila/config/partida internos')
check(tpl.count('(selo interno do jogo)') >= 6
      and tpl.count('(badge interne du jeu)') >= 6,
      'J1 sealDescriptions title/aria internos (pt+fr)')
check('aria-label="${escapeHtml(sealDescriptions[player.seal]' in tpl
      and "oppSealEl.setAttribute('aria-label'" in tpl
      and "pSealEl.setAttribute('aria-label'" in tpl
      and "sealEl.setAttribute('aria-label', sealEl.title)" in tpl,
      'J1 badge ranking/partida/lobby com aria-label')
novas = ('Selo interno do jogo {seal}',
         'Seu selo interno ativo: {seal}',
         'Selo interno do jogo ativo',
         'Exibir selo interno de mestre no nick',
         'Elo Capybara Chess', 'Guardião da lagoa',
         'A fila pareia jogadores online com ratings próximos. '
         'A partida atualiza o rating Capybara Chess.',
         'Partida por link que vale no rating Capybara Chess dos '
         'dois jogadores. Os dois precisam ter concluído a '
         'calibração.')
velhas = ('Selo Oficial {seal}', 'Exibir Selo Oficial de Mestre '
          'no Nick', 'Elo FIDE', 'Cavan' + 'haque e óculos')
unioes = set()
for lang in ('en', 'es', 'fr', 'de', 'ru', 'hi', 'zh', 'uk',
             'tr', 'ar'):
    data = json.loads(re.search(
        r'=(\{.*\});?\s*$', read('static', 'i18n', f'{lang}.js'),
        re.S).group(1))
    uniao = set().union(*[set(s) for s in data.values()])
    unioes.add(len(uniao))
    check(all(k in uniao for k in novas)
          and not any(k in uniao for k in velhas),
          f'J1 i18n {lang} chaves novas, velhas fora')
check(len(unioes) == 1, f'J1 i18n uniao igual nos 10 {unioes}')

# ---------- J2: export schema x tabelas + segredos fora ----------
adulto = register('adultovolta3')
db_exec("INSERT INTO payment_orders (username, pack_id, "
        "amount_cents, currency, status, provider) VALUES "
        "('adultovolta3', 'pack1', 500, 'BRL', 'pending', 'x')")
db_exec("INSERT INTO mission_awards (username, mission_id, "
        "game_id) VALUES ('adultovolta3', 1, 1)")
db_exec("INSERT INTO club_follows (club_id, username) VALUES "
        "(999, 'adultovolta3')")
db_exec("INSERT INTO shop_quotes (token_hash, username, kind, "
        "item_id, currency, price, total, expires_at) VALUES "
        "('hash-segredo', 'adultovolta3', 'buy', 'x', 'coins', "
        "1, 1, 9999999999)")
db_exec("INSERT INTO game_aborts (game_id, username) VALUES "
        "(1, 'adultovolta3')")
db_exec("INSERT INTO club_message_reactions (message_id, "
        "username) VALUES (1, 'adultovolta3')")
db_exec("INSERT INTO club_war_members (war_id, club_id, "
        "username) VALUES (1, 1, 'adultovolta3')")
db_exec("INSERT INTO user_presence (username, last_seen_at) "
        "VALUES ('adultovolta3', CURRENT_TIMESTAMP) "
        "ON CONFLICT(username) DO NOTHING")
r = adulto.post('/account/export', json={})
check(r.status_code == 200, 'J2 export 200')
payload = json.loads(r.get_data(as_text=True))
tabelas = payload['tables']
for nome in ('payment_orders', 'mission_awards', 'club_follows',
             'shop_quotes', 'game_aborts',
             'club_message_reactions', 'club_war_members',
             'user_presence'):
    check(tabelas.get(nome, {}).get('rows'),
          f'J2 export inclui {nome} com linha')
bruto = r.get_data(as_text=True)
check('hash-segredo' not in bruto and 'token_hash' not in bruto
      and 'password' not in json.dumps(payload['account']),
      'J2 export sem segredo (token/senha)')
with get_db() as conn:
    schema = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%'")}
cobertas = (set(tabelas) | set(payload['tables_excluded'])
            | {'users', 'legal_acceptances', 'guardian_consents'})
check(schema == cobertas,
      f'J2 schema x export sem buraco '
      f'(faltam {sorted(schema - cobertas)}, '
      f'sobram {sorted(cobertas - schema)})')
check(all(payload['tables_excluded'].values()),
      'J2 excluidas justificadas uma a uma')

# ---------- J2: retencao decisao formal, sem cron pago ----------
decisao = read('docs', 'RETENCAO_DECISAO.md')
check('Não' in decisao and 'cron' in decisao
      and 'Gabriel' in decisao and 'não trava' in decisao
      and 'oportunista' in decisao
      and 'scripts/retention.py' in decisao,
      'J2 decisao retencao documentada')
render = read('render.yaml')
check('type: cron' not in render,
      'J2 nenhum cron pago criado no render.yaml')
for pagina in ('privacy.html', 'terms.html',
               'delete_account.html'):
    texto = read('templates', 'index.html', 'legal', pagina)
    check('24 meses' in texto and '12 meses' in texto,
          f'J2 {pagina} prazos publicados')
check('não garantimos' in read('templates', 'index.html',
                               'legal', 'privacy.html'),
      'J2 politica sem garantia de data')

# ---------- J3: _game_is_bot_game PK + EXPLAIN ----------
from core.age_gate import _game_is_bot_game  # noqa: E402
db_exec("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status) VALUES ('volta3bot', "
        "'adultovolta3', 'Bot: Rei da Lagoa', 'adultovolta3', "
        "'bot', 'active')")
db_exec("INSERT INTO games (id, white_user, black_user, "
        "creator_user, game_type, status) VALUES ('volta3pvp', "
        "'adultovolta3', 'outro', 'adultovolta3', 'pvp', "
        "'active')")
with get_db() as conn:
    ids = [row[0] for row in conn.execute(
        "SELECT id FROM games WHERE creator_user = "
        "'adultovolta3' ORDER BY id")]
    check(_game_is_bot_game(conn, ids[0]) is True
          and _game_is_bot_game(conn, str(ids[0])) is True
          and _game_is_bot_game(conn, ids[1]) is False
          and _game_is_bot_game(conn, 'lixo') is False
          and _game_is_bot_game(conn, None) is False,
          'J3 bot game token/lixo (id TEXT)')
    plano = ' '.join(str(row[-1]) for row in conn.execute(
        'EXPLAIN QUERY PLAN SELECT white_user, black_user, '
        'game_type FROM games WHERE id = ?', (ids[0],)))
check('SCAN' not in plano.upper() or 'USING' in plano.upper(),
      f'J3 EXPLAIN sem scan ({plano})')
fonte_gate = read('core', 'age_gate.py')
check('CAST(id AS TEXT)' not in fonte_gate
      and 'WHERE id = ?' in fonte_gate,
      'J3 gate sem CAST(id)')
fonte_xadrez = read('xadrez.py')
check('"credits_page", "report_page"}' in fonte_xadrez,
      'J3 /creditos e /denunciar fora da guarda (sem SELECT)')
check(adulto.get('/creditos').status_code == 200
      and adulto.get('/denunciar').status_code == 200,
      'J3 /creditos e /denunciar 200 logado')
fonte_auth = read('blueprints', 'auth.py')
check('prefetched_row=_prefetched' in fonte_auth
      and 'legal_gate_row' in fonte_auth,
      'J3 /auth/me usa prefetched_row')
r = adulto.get('/auth/me')
dados = r.get_json() or {}
check(r.status_code == 200 and dados.get('age_band') == '18_plus'
      and dados.get('terms_version') == TERMS_VERSION,
      'J3 /auth/me payload legal intacto')

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for erro in errors:
        print(' -', erro)
    sys.exit(1)
print('volta3: tudo verde')
