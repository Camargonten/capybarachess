"""Beta 297: rolagem do rank no celular + busca de nick.

Relatos do Gabriel (2026-12-13 23:57/23:59, aparelho real):
1. "Ainda nao consigo fazer a rolagem no rank pelo celular" e a
   linha #1 cortada. Causas no codigo: content-visibility nas
   linhas (ancoragem brigando com o toque), lista interna abaixo
   da dobra com overscroll contido e poll de 15s zerando o
   scrollTop ao trocar o innerHTML. Correcao: no celular a lista
   rola com a pagina (igual Amigos/Loja), sem content-visibility
   nas linhas de rank e poll preservando scrollTop.
2. "Pesquisando o nome nao apareceu, nem no rank, nem no amigos".
   Causas provadas: ranking_search apagava '_'/'%' do termo em
   vez de escapar (nick com underscore nunca casava, SQLite e
   PostgreSQL); busca Bermuda exigia perfil classico no modo;
   campo do rank sem Enter (teclado do celular nao buscava);
   erro da busca do rank sumia em silencio; busca de amigos
   escondia a propria conta. Sem acento na busca do rank tambem
   nao achava nome acentuado.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('APP_ENV', 'development')
os.environ.setdefault('SECRET_KEY', 'local-test-secret')

import xadrez  # noqa: E402
from _csrf_client import install as _install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.db_postgres import translate_sql  # noqa: E402
from core.security import limiter  # noqa: E402

app = _install(xadrez.app)
errors = []
PW = 'Capy!297xyz'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def client(name):
    limiter._requests.clear()
    c = app.test_client()
    assert c.post('/register', json={'username': name, 'password': PW}).status_code == 200
    return c


a = client('buscador297')
client('gui_conta297')
client('JoaoSilva297')
with get_db() as conn:
    conn.execute("UPDATE users SET display_name = 'Guiunico2027' WHERE username = 'gui_conta297'")
    conn.execute("UPDATE users SET display_name = 'João Costa' WHERE username = 'JoaoSilva297'")


def friends(q):
    limiter._requests.clear()
    r = a.get('/users/search', query_string={'username': 'buscador297', 'query': q})
    return [u['username'] for u in r.get_json().get('users', [])]


def rank(q, kind='online', mode='rapid'):
    limiter._requests.clear()
    r = a.get('/ranking/search', query_string={'q': q, 'kind': kind, 'mode': mode})
    assert r.status_code == 200, (q, kind, r.status_code)
    return [u['username'] for u in r.get_json().get('results', [])]


for q in ('Guiunico2027', 'guiunico2027', ' GUIUNICO2027 ', 'unico2027',
          'gui_conta297', 'GUI_CONTA297', 'conta297'):
    check('gui_conta297' in friends(q), f'amigos acha {q!r}')
    check('gui_conta297' in rank(q), f'rank online acha {q!r}')
    # Bermuda: sem perfil classico no modo tambem aparece (Beta 297).
    check('gui_conta297' in rank(q, 'bermuda', 'blitz'),
          f'rank Bermuda acha {q!r} sem perfil no modo')

for q in ('joao', 'João', 'costa', 'JOAO'):
    check('JoaoSilva297' in friends(q), f'amigos acha {q!r} (acento)')
    check('JoaoSilva297' in rank(q), f'rank acha {q!r} (acento)')

# Propria conta aparece na busca de amigos (cliente marca "Voce").
check('buscador297' in friends('buscador297'),
      'amigos: propria conta aparece buscando o proprio nick')
check('buscador297' in rank('buscador297'), 'rank: propria conta aparece')
check(friends('naoexiste297') == [] and rank('naoexiste297') == [],
      'inexistente: vazio nos dois')
# Curinga digitado nao vira busca geral.
check(rank('%') == [] and rank('gui%conta') == [],
      'rank: % digitado e literal, nao curinga')

# Caminho de producao (PostgreSQL): o SQL traduzido da busca do
# rank mantem ESCAPE e placeholders %s, sem COLLATE NOCASE cru.
for sql in (
    "SELECT u.username FROM users u WHERE "
    "(LOWER(CAST(u.username AS TEXT)) LIKE LOWER(?) ESCAPE '\\' "
    "OR LOWER(CAST(u.display_name AS TEXT)) LIKE LOWER(?) ESCAPE '\\')",
    "SELECT u.id FROM users u WHERE (u.username LIKE ? ESCAPE '\\' "
    "COLLATE NOCASE OR u.display_name LIKE ? ESCAPE '\\' COLLATE NOCASE)",
):
    translated = translate_sql(sql).sql
    check('NOCASE' not in translated and "ESCAPE '\\'" in translated
          and translated.count('%s') == 2,
          f'PG: LIKE traduzido com ESCAPE e %s: {translated[:70]}...')

# Frontend: rolagem + Enter + retorno de erro.
css = open(os.path.join(ROOT, 'static', 'capybara-beta.css'),
           encoding='utf-8').read()
tpl = open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
           encoding='utf-8').read()
check('@media (max-width: 767px)' in css
      and '#online-ranking-list, #classic-ranking-list,' in css
      and 'max-height: none; min-height: 0; overflow: visible;' in css,
      'celular: rank/clubes/missoes rolam com a pagina')
rank_rows = css.split('#online-ranking-list > *, #classic-ranking-list > *,')[1].split('}')[0]
check('content-visibility' not in rank_rows and 'flex: none;' in rank_rows,
      'linhas de rank sem content-visibility e sem encolher')
check('touch-action: pan-y;' in css, 'listas de rank com touch-action pan-y')
check('keepRankScroll' in tpl and 'keepClassicScroll' in tpl,
      'poll de 15s preserva scrollTop das duas listas')
check("onkeydown=\"if(event.key==='Enter') searchRanking()\"" in tpl,
      'Enter no campo de busca do rank pesquisa')
check('isSelfSearch' in tpl, 'busca de amigos marca a propria conta')

# --- Pentacoin da conta ADM (relato 00:07) ---------------------
# Quem resgatou o codigo ADM (unlock_all) nao recebia itens
# premium novos nem 100 pentacoins: grant so rodava p/ is_admin.
from core.constants import PROMO_CODES, scarce_promo_storage_keys  # noqa: E402
from core.pentacoin import PENTACOIN_ITEMS  # noqa: E402

# Redeemer antigo: linha de resgate pre-297 (hash desconhecido,
# como o do ADM_PROMO_CODE de producao) + saldo 0.
old = client('adm_antigo297')
with get_db() as conn:
    conn.execute(
        "INSERT INTO promo_redemptions (code, username) VALUES (?, ?)",
        ('sha256:' + 'a' * 64, 'adm_antigo297'))
limiter._requests.clear()
me = old.get('/auth/me').get_json()
check(set(PENTACOIN_ITEMS) <= set(me.get('inventory', [])),
      'retroativo: catalogo premium completo no /auth/me')
check(me.get('pentacoins') == 100, 'retroativo: +100 pentacoins')
limiter._requests.clear()
me2 = old.get('/auth/me').get_json()
check(me2.get('pentacoins') == 100, 'relogin nao duplica os 100P')
with get_db() as conn:
    conn.execute("UPDATE users SET pentacoins = 130 WHERE username = 'adm_antigo297'")
limiter._requests.clear()
check(old.get('/auth/me').get_json().get('pentacoins') == 130,
      'saldo existente nao reduz nem soma de novo')

# Conta comum e promo publico nao ganham nada.
plain = client('comum297')
limiter._requests.clear()
me_plain = plain.get('/auth/me').get_json()
check(me_plain.get('pentacoins') == 0
      and not (set(PENTACOIN_ITEMS) & set(me_plain.get('inventory', []))),
      'conta comum: sem premium, sem 100P')
pub = client('publico297')
with get_db() as conn:
    conn.execute(
        "INSERT INTO promo_redemptions (code, username) VALUES (?, ?)",
        (scarce_promo_storage_keys()[0], 'publico297'))
limiter._requests.clear()
me_pub = pub.get('/auth/me').get_json()
check(me_pub.get('pentacoins') == 0
      and not (set(PENTACOIN_ITEMS) & set(me_pub.get('inventory', []))),
      'promo publico: sem premium, sem 100P')

# Resgate novo do unlock_all entrega premium + 100P na hora.
PROMO_CODES['admteste297unlock'] = {
    'type': 'unlock_all', 'max_global_uses': 1, 'set_coins': 2000,
    'description': 'teste', '_storage_key': 'sha256:' + 'b' * 64}
new_adm = client('adm_novo297')
limiter._requests.clear()
r = new_adm.post('/redeem_promo', json={'code': 'admteste297unlock'})
data = r.get_json() or {}
check(r.status_code == 200 and data.get('pentacoins') == 100,
      f'resgate novo: 100P na resposta ({r.status_code} {data.get("pentacoins")})')
check(set(PENTACOIN_ITEMS) <= set(data.get('inventory', [])),
      'resgate novo: catalogo premium no inventario da resposta')
limiter._requests.clear()
check(new_adm.get('/auth/me').get_json().get('pentacoins') == 100,
      'resgate novo: /auth/me nao duplica')
del PROMO_CODES['admteste297unlock']

# --- Perfil clicavel (print 00:24) -----------------------------
tpl = open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
           encoding='utf-8').read()
perfil = tpl.split('function openPlayerProfile(encodedName) {')[1]
check(perfil.index("showTranslated('player-profile-modal')")
      < perfil.index('fetch(`/players/'),
      'modal do perfil abre antes do fetch (toque nao parece morto)')
# Ciclo 4 (a11y): perfil e botao flex-1 de 44px; Conversar e irmao,
# sem onclick duplicado na linha nem stopPropagation.
check('onclick="openPlayerProfile(\'${inlineArg(friend)}\')"' in tpl
      and 'class="flex min-h-[44px] min-w-0 flex-1 items-center gap-2 text-left"' in tpl,
      'botao do amigo abre o perfil (44px, flex-1)')
check('onclick="openChat(\'${inlineArg(friend)}\')"' in tpl
      and 'event.stopPropagation(); openChat(' not in tpl,
      'Conversar e botao irmao, nao abre o perfil junto')

# --- Tempo personalizado legivel (print 00:25) -----------------
for trecho in ('Tempo inicial:', 'Acréscimo por lance:',
               'dc-custom-minutes', 'dc-custom-seconds', 'dc-custom-preview',
               'custom-time-minutes', 'custom-time-seconds',
               'custom-time-preview', 'readCustomTimeFields',
               '{label} — {minutes} minutos + {increment} segundos por lance'):
    check(trecho in tpl, f'personalizado legivel: {trecho[:40]}')
check('dc-custom-initial' not in tpl and 'custom-time-initial' not in tpl,
      'campo unico em segundos removido dos dois lugares')

print(f'\n{len(errors)} FALHA(S)' if errors else '\nTODOS OK')
sys.exit(1 if errors else 0)
