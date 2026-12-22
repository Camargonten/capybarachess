"""Rodada 354/355: Modo Kids protegido + LGPD/termos/direitos.

Provas: fronteiras de idade; cadastro com idade + aceite dos dois
textos (append-only, sem aceite silencioso no login); legado
unknown com carencia de 30 dias e bloqueio social/loja depois;
conta de crianca e trava Kids com allowlist no servidor (sem
chat/DM/clubes/presentes/loja/ranking/busca/presenca; bot sem
chat e Estudos ok; sync Kids so com consentimento vigente);
adolescente privado e menor invisivel; direitos (exportar JSON,
pais gratis 1x/12m, revogar, visibilidade, senha so-Google e
desvincular); exclusao sem residuo; retencao 24/12 meses;
textos legais coerentes; i18n das frases novas nos 10 idiomas.

Banco descartavel novo:
    DATABASE_PATH=/tmp/beta354.db python3 tests/test_beta354_kids_lgpd.py
"""
import json
import os
import sys
import time
from datetime import date, timedelta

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


# --- fronteiras de idade (unidade, data fixa) ---
from core.age_gate import band_for_age, parse_birthdate  # noqa: E402
from core.config import PRIVACY_VERSION, TERMS_VERSION  # noqa: E402

HOJE = date(2026, 12, 22)
check(parse_birthdate('2013-12-23', HOJE)[2] == 'under_13',
      '12 anos e 364 dias = under_13')
check(parse_birthdate('2013-12-22', HOJE)[2] == '13_17',
      'aniversario de 13 = 13_17')
check(parse_birthdate('2008-12-23', HOJE)[2] == '13_17',
      '17 anos e 364 dias = 13_17')
check(parse_birthdate('2008-12-22', HOJE)[2] == '18_plus',
      'aniversario de 18 = 18_plus')
check(parse_birthdate('2027-01-01', HOJE)[2] is None,
      'data futura recusada')
check(parse_birthdate('2024-06-01', HOJE)[2] is None,
      'idade menor que 3 recusada')
check(parse_birthdate('1900-01-01', HOJE)[2] is None,
      'idade maior que 120 recusada')
check(parse_birthdate('22/12/2013', HOJE)[2] is None,
      'formato errado recusado')
check(band_for_age(None) == 'unknown', 'sem idade = unknown')

import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from _csrf_client import install as _install_csrf  # noqa: E402

app = _install_csrf(xadrez.app)
SENHA = 'Teste#1234'
_ip = [0]


def client():
    # IP proprio por cliente: cadastro tem teto de 5/min por IP.
    _ip[0] += 1
    c = app.test_client()
    c.environ_base['REMOTE_ADDR'] = f'10.9.0.{_ip[0]}'
    return c


def birthdate_years_ago(years):
    today = date.today()
    try:
        born = today.replace(year=today.year - years)
    except ValueError:  # 29 de fevereiro
        born = today.replace(year=today.year - years, day=28)
    return born.isoformat()


def legal_payload(**extra):
    payload = {'terms_accepted': True, 'terms_version': TERMS_VERSION,
               'privacy_accepted': True,
               'privacy_version': PRIVACY_VERSION}
    payload.update(extra)
    return payload


def register(name, birthdate=None, legal=True):
    c = client()
    payload = {'username': name, 'password': SENHA}
    if legal:
        payload.update(legal_payload(birthdate=birthdate))
    # legal=False prova a recusa: envia cru, sem completar campos
    resp = c.post('/register', json=payload,
                  headers=None if legal
                  else {'X-Test-Register-Raw': '1'})
    return c, resp


def register_legado(name):
    """Conta anterior ao corte (juiz 2): nasce pelo cadastro atual
    e e rebaixada no banco p/ unknown sem aceites, criada antes
    de 2026-12-22, como conta antiga de verdade."""
    c, resp = register(name, birthdate_years_ago(30))
    assert resp.status_code == 200, resp.get_json()
    with get_db() as conn:
        uid = conn.execute(
            'SELECT id FROM users WHERE username=?',
            (name,)).fetchone()[0]
        conn.execute(
            "UPDATE users SET age_band='unknown', age_declared_at=0, "
            "legal_grace_until=0, account_created_at=? WHERE id=?",
            (1797908400 - 86400, uid))
        conn.execute(
            'DELETE FROM legal_acceptances WHERE user_id=?', (uid,))
    c.post('/logout', json={})
    resp = c.post('/login', json={'username': name, 'password': SENHA})
    assert resp.status_code == 200, resp.get_json()
    return c, resp


def db_one(sql, params=()):
    with get_db() as conn:
        row = conn.execute(sql, params).fetchone()
        return row[0] if row else None


def db_exec(sql, params=()):
    with get_db() as conn:
        conn.execute(sql, params)


# --- cadastro: adulto, adolescente, menor, parcial, legado ---
adulto, r = register('adulto354', birthdate_years_ago(30))
check(r.status_code == 200, f'adulto cadastra ({r.status_code})')
me = adulto.get('/auth/me').get_json()
check(me.get('age_band') == '18_plus', 'adulto nasce 18_plus')
check(me.get('needs_legal_action') is False,
      'adulto com dois aceites nao deve nada')
uid_adulto = db_one("SELECT id FROM users WHERE username='adulto354'")
check(db_one('SELECT COUNT(*) FROM legal_acceptances '
             'WHERE user_id=?', (uid_adulto,)) == 2,
      'dois aceites gravados append-only')

teen, r = register('teen354', birthdate_years_ago(15))
check(r.status_code == 200, 'adolescente cadastra')
check(db_one("SELECT profile_visibility FROM users "
             "WHERE username='teen354'") == 'private',
      'adolescente nasce com perfil privado')

c, r = register('menor354', birthdate_years_ago(9))
check(r.status_code == 403
      and r.get_json().get('error_code') == 'guardian_required',
      'menor de 13 nao cria conta comum')
check(db_one("SELECT COUNT(*) FROM users WHERE username='menor354'")
      == 0, 'conta comum de menor nao foi criada')

c = client()
r = c.post('/register', json={'username': 'parcial354',
                              'password': SENHA,
                              'birthdate': birthdate_years_ago(30),
                              'terms_accepted': True},
           headers={'X-Test-Register-Raw': '1'})
check(r.status_code == 400, 'campo legal pela metade recusado')

legado, r = register_legado('legado354')
check(r.status_code == 200, 'legado pre-corte loga')
c, r = register('semlegal354', legal=False)
check(r.status_code == 400, 'cadastro novo sem idade/aceites recusado')
me = legado.get('/auth/me').get_json()
check(me.get('age_band') == 'unknown'
      and me.get('needs_legal_action') is True,
      'legado nasce unknown devendo declaracao')
uid_legado = db_one("SELECT id FROM users WHERE username='legado354'")
check(db_one('SELECT legal_grace_until FROM users WHERE id=?',
             (uid_legado,)) > int(time.time()),
      'carencia de 30 dias registrada')
legado.post('/logout', json={})
r = legado.post('/login', json={'username': 'legado354',
                                'password': SENHA})
check(r.status_code == 200, 'legado loga')
check(db_one('SELECT COUNT(*) FROM legal_acceptances '
             'WHERE user_id=?', (uid_legado,)) == 0,
      'login nao grava aceite em silencio')

# dentro da carencia social nao fecha; depois fecha ate declarar
check(legado.get('/ranking/online').status_code == 200,
      'legado na carencia ve ranking')
db_exec('UPDATE users SET legal_grace_until=? WHERE id=?',
        (int(time.time()) - 10, uid_legado))
r = legado.get('/ranking/online')
check(r.status_code == 403
      and r.get_json().get('error_code') == 'legal_action_required',
      'legado apos carencia: ranking fechado')
r = legado.post('/purchase', json={'item': 'frame_oak'})
check(r.status_code == 403, 'legado apos carencia: loja fechada')
r = legado.post('/game/create', json={
    'mode': 'pvp', 'color': 'white', 'time_control': '180,2'})
check(r.status_code == 403, 'legado apos carencia: PvP fechado')
r = legado.post('/account/legal/declare', json=legal_payload(
    birthdate=birthdate_years_ago(40)))
check(r.status_code == 200
      and r.get_json().get('needs_legal_action') is False,
      'declarar idade + aceitar limpa a pendencia')
check(legado.get('/ranking/online').status_code == 200,
      'depois de declarar, ranking volta')

# reaceite cria linhas novas sem apagar as antigas
r = adulto.post('/account/legal/accept', json=legal_payload())
check(r.status_code == 200, 'reaceite aceito')
check(db_one('SELECT COUNT(*) FROM legal_acceptances '
             'WHERE user_id=?', (uid_adulto,)) == 4,
      'reaceite append-only (4 linhas, nada sobrescrito)')

# legado que declara <13 vira conta de crianca restrita
legado_kid, r = register_legado('legadokid354')
r = legado_kid.post('/account/legal/declare', json=legal_payload(
    birthdate=birthdate_years_ago(8)))
check(r.status_code == 200
      and r.get_json().get('account_kind') == 'child',
      'declarar <13 converte em conta de crianca')
check(legado_kid.get('/messages').status_code == 403,
      'conta convertida ja nasce restrita')
r = legado_kid.post('/studies/learning-progress', json={
    'kids': {'done': ['pawn'], 'stars': {'pawn': 1}}, 'abc': {}})
check(r.get_json().get('local_only') is True,
      'sem consentimento, sync Kids fica local')

# --- conta de crianca pelo responsavel ---
r = teen.post('/account/child/create', json=legal_payload(
    username='filho354', password=SENHA,
    birthdate=birthdate_years_ago(8), guardian_consent=True,
    pin='1234'))
check(r.status_code == 403, 'adolescente nao cria conta de crianca')
r = adulto.post('/account/child/create', json=legal_payload(
    username='filho354', password=SENHA,
    birthdate=birthdate_years_ago(8), pin='1234'))
check(r.status_code == 400, 'sem consentimento destacado nao cria')
r = adulto.post('/account/child/create', json=legal_payload(
    username='filho354', password=SENHA,
    birthdate=birthdate_years_ago(8), guardian_consent=True))
check(r.status_code == 400, 'sem PIN nao cria')
r = adulto.post('/account/child/create', json=legal_payload(
    username='filho354', password=SENHA,
    birthdate=birthdate_years_ago(15), guardian_consent=True,
    pin='1234'))
check(r.status_code == 400, 'conta de crianca exige menor de 13')
r = adulto.post('/account/child/create', json=legal_payload(
    username='crianca354', password=SENHA,
    birthdate=birthdate_years_ago(8), guardian_consent=True,
    pin='1234'))
check(r.status_code == 201, f'responsavel cria crianca ({r.status_code})')

crianca = client()
r = crianca.post('/login', json={'username': 'crianca354',
                                 'password': SENHA})
check(r.status_code == 200
      and r.get_json().get('is_child_account') is True,
      'crianca loga como conta de crianca')

BLOQUEADOS = [
    ('get', '/messages', None), ('get', '/clubs/list', None),
    ('post', '/purchase', {'item': 'frame_oak'}),
    ('get', '/ranking/online', None),
    ('get', '/users/search?query=adulto', None),
    ('post', '/presence/ping', {}), ('get', '/shop/catalog', None),
    ('get', '/players/adulto354', None), ('get', '/friends', None),
    ('post', '/gifts', {}), ('get', '/challenges/direct', None),
    ('get', '/notifications', None),
    ('post', '/game/create', {'mode': 'pvp', 'color': 'white',
                              'time_control': '180,2'}),
]
for method, path, payload in BLOQUEADOS:
    resp = getattr(crianca, method)(path, json=payload) \
        if payload is not None else getattr(crianca, method)(path)
    check(resp.status_code == 403
          and (resp.get_json() or {}).get('error_code')
          == 'kids_restricted',
          f'crianca bloqueada em {method.upper()} {path} '
          f'({resp.status_code})')

r = crianca.post('/game/create', json={
    'mode': 'bot', 'color': 'white', 'time_control': '180,2',
    'bot_number': 1, 'rated': False})
check(r.status_code == 200, 'crianca joga contra bot')
gid = (r.get_json() or {}).get('game_id')
if gid:
    check(crianca.get(f'/game/{gid}/chat').status_code == 403,
          'crianca sem chat nem na partida contra bot')
    check(crianca.post(f'/game/{gid}/chat',
                       json={'message': 'oi'}).status_code == 403,
          'crianca nao envia chat')

r = crianca.post('/studies/learning-progress', json={
    'kids': {'done': ['pawn'], 'stars': {'pawn': 2}}, 'abc': {}})
check(r.status_code == 200
      and 'pawn' in (r.get_json().get('kids') or {}).get('done', []),
      'sync Kids com consentimento salva')

# direitos da crianca exigem PIN do responsavel
check(crianca.post('/account/export', json={}).status_code == 403,
      'exportar crianca sem PIN barra')
r = crianca.post('/account/export', json={'pin': '1234'})
check(r.status_code == 200, 'exportar crianca com PIN funciona')
exportado = json.loads(r.get_data(as_text=True))
check(exportado['account']['username'] == 'crianca354'
      and exportado['guardian_consents']
      and 'password' not in exportado['account']
      and 'google_sub' not in exportado['account'],
      'exportacao sem hash de senha nem google_sub')
r = crianca.post('/account/profile-visibility', json={
    'profile_visibility': 'public', 'pin': '1234'})
check(r.status_code == 403, 'perfil de crianca nunca fica publico')

# revogar consentimento para o sync na hora
check(crianca.post('/account/consent/revoke',
                   json={}).status_code == 403,
      'revogar sem PIN barra')
r = crianca.post('/account/consent/revoke', json={'pin': '1234'})
check(r.status_code == 200
      and r.get_json().get('consent_active') is False,
      'revogar com PIN funciona')
r = crianca.post('/studies/learning-progress', json={
    'kids': {'done': ['rook'], 'stars': {'rook': 3}}, 'abc': {}})
check(r.get_json().get('local_only') is True,
      'apos revogar, sync vira local')
r = crianca.get('/studies/learning-progress')
check(r.get_json().get('local_only') is True
      and not (r.get_json().get('kids') or {}).get('done'),
      'apos revogar, nem le o progresso do servidor')

# --- menor invisivel p/ adulto ---
r = adulto.get('/users/search?query=crianca354')
check('crianca354' not in r.get_data(as_text=True),
      'crianca fora da busca')
r = adulto.get('/users/search?query=teen354')
check('teen354' not in r.get_data(as_text=True),
      'adolescente privado fora da busca')
r = adulto.get('/ranking/online')
texto = r.get_data(as_text=True)
check('crianca354' not in texto and 'teen354' not in texto,
      'menor fora do ranking online')
r = adulto.get('/classic/ranking?username=adulto354'
               '&language=pt&mode=blitz')
texto = r.get_data(as_text=True)
check('crianca354' not in texto and 'teen354' not in texto,
      'menor fora do ranking Bermuda')
check(adulto.get('/players/crianca354').status_code == 404,
      'perfil de crianca responde 404 p/ terceiro')
r = adulto.get('/players/teen354')
perfil = r.get_json() or {}
check(r.status_code == 200 and perfil.get('private') is True
      and not perfil.get('history'),
      'perfil de adolescente privado e minimo')
r = teen.post('/account/profile-visibility',
              json={'profile_visibility': 'public'})
check(r.status_code == 200, 'adolescente pode ficar publico')
r = adulto.get('/users/search?query=teen354')
check('teen354' in r.get_data(as_text=True),
      'adolescente publico aparece na busca')
teen.post('/account/profile-visibility',
          json={'profile_visibility': 'private'})

# --- trava Kids de adulto ---
travado, r = register('travado354', birthdate_years_ago(35))
check(r.status_code == 200, 'adulto da trava cadastra')
r = travado.post('/account/kids/lock',
                 json={'pin': '4321', 'consent_sync': False})
check(r.status_code == 200
      and r.get_json().get('kids_lock_active') is True,
      'trava Kids liga e trava a sessao na hora')
check(travado.get('/messages').status_code == 403,
      'travado sem mensagens')
check(travado.get('/ranking/online').status_code == 403,
      'travado sem ranking')
check(travado.post('/account/export', json={}).status_code == 403,
      'travado sem exportar (direitos so apos PIN)')
r = travado.post('/studies/learning-progress', json={
    'kids': {'done': ['pawn'], 'stars': {'pawn': 1}}, 'abc': {}})
check(r.get_json().get('local_only') is True,
      'trava sem consentimento: sync local')
check(travado.post('/account/kids/unlock',
                   json={'pin': '0000'}).status_code == 403,
      'PIN errado nao libera')
r = travado.post('/account/kids/unlock', json={'pin': '4321'})
check(r.status_code == 200, 'PIN certo libera a sessao')
check(travado.get('/ranking/online').status_code == 200,
      'liberado volta ao ranking')
travado.post('/logout', json={})
r = travado.post('/login', json={'username': 'travado354',
                                 'password': SENHA})
check(r.status_code == 200
      and r.get_json().get('kids_lock_active') is True,
      'novo login nasce travado')
check(travado.get('/messages').status_code == 403,
      'sessao nova travada sem mensagens')
travado.post('/account/kids/unlock', json={'pin': '4321'})
r = travado.post('/account/kids/disable', json={'pin': '4321'})
check(r.status_code == 200, 'desligar trava com PIN')
travado.post('/login', json={'username': 'travado354',
                             'password': SENHA})
r = travado.post('/account/kids/lock',
                 json={'pin': '4321', 'consent_sync': True})
check(r.status_code == 200, 'religa trava com consentimento')
r = travado.post('/studies/learning-progress', json={
    'kids': {'done': ['knight'], 'stars': {'knight': 2}}, 'abc': {}})
check('knight' in (r.get_json().get('kids') or {}).get('done', []),
      'trava com consentimento sincroniza')
travado.post('/account/kids/unlock', json={'pin': '4321'})
travado.post('/account/kids/disable', json={'pin': '4321'})

# trava de tentativas de PIN
bruto, r = register('bruto354', birthdate_years_ago(28))
bruto.post('/account/kids/lock', json={'pin': '9876'})
for _ in range(5):
    bruto.post('/account/kids/unlock', json={'pin': '0000'})
r = bruto.post('/account/kids/unlock', json={'pin': '9876'})
check(r.status_code == 403, '5 PINs errados travam ate o PIN certo')

# --- direitos do adulto: pais, exportacao ---
r = adulto.post('/account/country/correct',
                json={'country_code': 'XX'})
check(r.status_code == 400, 'pais invalido recusado')
r = adulto.post('/account/country/correct',
                json={'country_code': 'BR'})
check(r.status_code == 200, 'corrigir pais de graca funciona')
r = adulto.post('/account/country/correct',
                json={'country_code': 'US'})
check(r.status_code == 409, 'segunda correcao em 12 meses barra')
r = adulto.post('/account/export', json={})
check(r.status_code == 200
      and 'attachment' in r.headers.get('Content-Disposition', ''),
      'exportacao baixa JSON')
exportado = json.loads(r.get_data(as_text=True))
check(len(exportado['legal_acceptances']) == 4
      and exportado['account']['country_code'] == 'BR',
      'exportacao traz aceites e conta')

# --- so-Google define senha e desvincula ---
google, r = register('google354', birthdate_years_ago(33))
db_exec("UPDATE users SET google_sub='sub354', "
        "google_email='g354@example.com', password_set_by_user=0 "
        "WHERE username='google354'")
google.post('/login', json={'username': 'google354',
                            'password': SENHA})
with google.session_transaction() as sess:
    sess['auth_method'] = 'google'
    sess['auth_time'] = time.time() - 3600
r = google.post('/account/password/set-google',
                json={'new_password': 'Trilha#Verde9'})
check(r.status_code == 403, 'sem Google fresco nao define senha')
with google.session_transaction() as sess:
    sess['auth_method'] = 'google'
    sess['auth_time'] = time.time()
r = google.post('/account/password/set-google',
                json={'new_password': 'Trilha#Verde9'})
check(r.status_code == 200, 'com Google fresco define senha')
check(db_one("SELECT password_set_by_user FROM users "
             "WHERE username='google354'") == 1,
      'flag de senha definida gravada')
r = google.post('/login', json={'username': 'google354',
                                'password': 'Trilha#Verde9'})
check(r.status_code == 200, 'entra com a senha definida')
r = google.post('/account/google/unlink',
                json={'password': 'Trilha#Verde9'})
check(r.status_code == 200, 'desvincula Google com a senha nova')
check(not db_one("SELECT google_sub FROM users "
                 "WHERE username='google354'"),
      'google_sub limpo apos desvincular')

# --- exclusao sem residuo ---
apaga, r = register('apaga354', birthdate_years_ago(44))
uid_apaga = db_one("SELECT id FROM users WHERE username='apaga354'")
with get_db() as conn:
    conn.execute("INSERT INTO bug_reports (username, title, "
                 "description) VALUES ('apaga354', 't', 'd')")
    conn.execute("INSERT INTO message_reports (message_id, "
                 "reporter, reported_user, content_snapshot) "
                 "VALUES (9001, 'adulto354', 'apaga354', 'x')")
    conn.execute("INSERT INTO message_reports (message_id, "
                 "reporter, reported_user, content_snapshot) "
                 "VALUES (9002, 'apaga354', 'adulto354', 'y')")
    conn.execute("INSERT INTO player_gifts (recipient, amount, "
                 "sent_by, status) VALUES ('apaga354', 10, "
                 "'admin', 'claimed')")
    conn.execute("INSERT INTO player_bans (username, reason, "
                 "banned_by) VALUES ('apaga354', 'spam', 'admin')")
    conn.execute("INSERT INTO admin_audit_log (action, "
                 "target_user, detail) VALUES ('ban', 'apaga354', "
                 "'banimento de apaga354 por spam; apaga3542 fica')")
    conn.execute("INSERT INTO server_state (key, value) VALUES "
                 "('terms_accepted:apaga354', '1')")
r = apaga.post('/account/delete', json={
    'confirmation': 'apaga354', 'password': SENHA})
check(r.status_code == 200, f'excluir conta ({r.status_code})')
for tabela, cond in (
        ('users', "username='apaga354'"),
        ('bug_reports', "username='apaga354'"),
        ('message_reports', "reported_user='apaga354'"),
        ('message_reports', "reporter='apaga354'"),
        ('player_gifts', "recipient='apaga354'"),
        ('player_bans', "username='apaga354'"),
        ('legal_acceptances', f'user_id={uid_apaga}'),
        ('server_state', "key='terms_accepted:apaga354'")):
    check(db_one(f'SELECT COUNT(*) FROM {tabela} WHERE {cond}') == 0,
          f'sem residuo em {tabela} ({cond})')
with get_db() as conn:
    row = conn.execute(
        "SELECT target_user, detail FROM admin_audit_log "
        "WHERE action='ban'").fetchone()
check(row['target_user'] == '' and 'apaga3542' in row['detail']
      and 'apaga354 por' not in row['detail'],
      'auditoria fica sem o nick, sem mutilar nome parecido')

# excluir crianca exige PIN do responsavel
r = crianca.post('/account/delete', json={
    'confirmation': 'crianca354', 'password': SENHA})
check(r.status_code == 403, 'excluir crianca sem PIN barra')
r = crianca.post('/account/delete', json={
    'confirmation': 'crianca354', 'password': SENHA, 'pin': '1234'})
check(r.status_code == 200, 'excluir crianca com PIN funciona')
check(db_one("SELECT COUNT(*) FROM guardian_consents "
             "WHERE guardian_user_id=?", (uid_adulto,)) == 0,
      'consentimentos somem com a conta da crianca')

# --- retencao 24/12 meses ---
from core.retention import run_retention  # noqa: E402

velho, _ = register('velho354', birthdate_years_ago(50))
novo, _ = register('novo354', birthdate_years_ago(50))
admin_velho, _ = register('adminvelho354', birthdate_years_ago(50))
r = adulto.post('/account/child/create', json=legal_payload(
    username='criancavelha354', password=SENHA,
    birthdate=birthdate_years_ago(7), guardian_consent=True,
    pin='1234'))
check(r.status_code == 201, 'segunda crianca p/ retencao')
# adulto354 e responsavel de crianca existente: nao some mesmo velho
db_exec("UPDATE users SET last_login=datetime('now', '-25 months') "
        "WHERE username IN ('velho354', 'adulto354')")
db_exec("UPDATE users SET last_login=datetime('now', '-23 months') "
        "WHERE username='novo354'")
db_exec("UPDATE users SET last_login=datetime('now', '-30 months'), "
        "is_admin=1 WHERE username='adminvelho354'")
db_exec("UPDATE users SET last_login=datetime('now', '-13 months') "
        "WHERE username='criancavelha354'")
candidatos = {c['username'] for c in run_retention(apply=False)}
check('velho354' in candidatos, 'comum 25 meses e candidato')
check('criancavelha354' in candidatos,
      'crianca 13 meses e candidata')
check('novo354' not in candidatos, 'comum 23 meses fica')
check('adminvelho354' not in candidatos, 'admin nao e candidato')
check('adulto354' not in candidatos,
      'responsavel de crianca nao e candidato')
check(db_one("SELECT COUNT(*) FROM users WHERE username='velho354'")
      == 1, 'dry-run nao apaga')
excluidos = {c['username'] for c in run_retention(apply=True)}
check({'velho354', 'criancavelha354'} <= excluidos,
      'apply exclui os vencidos')
check(db_one("SELECT COUNT(*) FROM users WHERE username='velho354'")
      == 0, 'velho excluido de verdade')
check(db_one("SELECT COUNT(*) FROM users WHERE username='novo354'")
      == 1, 'quem nao venceu fica')

# --- textos legais coerentes ---
priv = read('templates', 'index.html', 'legal', 'privacy.html')
termos = read('templates', 'index.html', 'legal', 'terms.html')
excluir = read('templates', 'index.html', 'legal',
               'delete_account.html')
for nome, texto in (('privacidade', priv), ('termos', termos)):
    check(TERMS_VERSION in texto and PRIVACY_VERSION in texto
          or TERMS_VERSION in texto,
          f'{nome} cita a versao vigente')
    check('24 meses' in texto and '12 meses' in texto,
          f'{nome} cita retencao 24/12 meses')
    check('1 mês' not in texto, f'{nome} sem promessa de 1 mes')
for trecho in ('Oregon', 'Render', 'Neon', 'Google', 'jsDelivr',
               'localStorage', 'cookies', 'encarregado',
               'camaleocamargo@gmail.com'):
    check(trecho.lower() in priv.lower(),
          f'privacidade cita {trecho}')
check('IMPLEMENTADOR-C' not in termos
      and 'Como denunciar' in termos and 'Sanções e recurso' in termos,
      'termos conduta/moderacao completos (C preencheu o marcador)')
check('PIN' in excluir, 'pagina de exclusao cita PIN da crianca')
tpl = read('templates', 'index.html', 'index.html')
# Beta 358 (Gabriel): retencao so nos Termos, tela limpa.
check('24 meses' in termos and '24 meses' not in tpl,
      'retencao 24 meses nos termos, fora da tela (358)')
check('Privacidade e seus dados' in tpl,
      'secao de direitos presente no app')
check('Modo Kids protegido' in tpl, 'trava Kids presente no app')

# --- i18n das frases novas nos 10 idiomas ---
from i18n_fonte import carregar  # noqa: E402

dados = carregar()
FRASES = [
    'Li e aceito os Termos de Uso.',
    'Li e aceito a Política de Privacidade.',
    'Privacidade e seus dados',
    'Exportar meus dados',
    'Modo Kids protegido',
    'Criar conta de criança',
    'Confirme sua idade',
    'Esta área fica fechada no Modo Kids protegido.',
    'PIN incorreto.',
    'Consentimento revogado: o progresso Kids fica só neste '
    'aparelho.',
]
for lang in ('ar', 'de', 'en', 'es', 'fr', 'hi', 'ru', 'tr', 'uk',
             'zh'):
    add = dados[lang].get('additional', {})
    faltando = [f for f in FRASES if not add.get(f)]
    check(not faltando, f'i18n {lang} cobre frases novas'
          + (f' (faltam {faltando})' if faltando else ''))

print()
if errors:
    print(f'{len(errors)} FALHA(S):')
    for label in errors:
        print(' -', label)
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
