"""Beta 346: excluir clube/cla (pedido do Gabriel).

Prova (back + front estatico/i18n):
- so o lider registrado exclui: vice/colider/membro/estranho 403,
  sem login 401, nome de confirmacao errado/ausente 400;
- guerra pendente ou ativa bloqueia (409) sem apagar nada; apos
  cancelar/render, exclui;
- limpeza completa (membros, chat, desafios, pedidos, convites,
  enquetes/votos, eventos/RSVPs, torneios, feed, bans, follows,
  reacoes, ledger, guerra encerrada e filhos) sem tocar perfil
  (moedas/rating/inventario/conquista/missao intactos) nem o
  clube rival; membro entra em outro clube na hora;
- excluir de novo = 404 sem efeito; lider legado sem linha de
  membro exclui; auditoria security_events 'club_deleted';
- front: zona de perigo so p/ my_role leader, 2 passos
  (requireExact/focusCancel), frases novas nos 10 idiomas.

Banco descartavel, sem producao:
    DATABASE_PATH=/tmp/b346clube.db python3 tests/test_beta346_excluir_clube.py
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from _csrf_client import install  # noqa: E402
import xadrez  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402

app = install(xadrez.app)
app.config['TESTING'] = True
PW = 'SenhaB346!x'


def register(name):
    limiter._requests.clear()
    client = app.test_client()
    resp = client.post('/register', json={'username': name, 'password': PW})
    assert resp.status_code == 200, (name, resp.status_code, resp.get_json())
    return client


lider = register('liderb346')
vice = register('viceb346')
colider = register('coliderb346')
membro = register('membrob346')
estranho = register('estranhob346')
rival = register('rivalb346')
rival2 = register('rival2b346')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000, rating = 900")

limiter._requests.clear()
club = lider.post('/clubs/create', json={
    'name': 'Clube Apagar B346', 'badge_id': 2}).get_json()['club_id']
club_rival = rival.post('/clubs/create', json={
    'name': 'Clube Rival B346', 'badge_id': 3}).get_json()['club_id']
club_rival2 = rival2.post('/clubs/create', json={
    'name': 'Clube Rival2 B346', 'badge_id': 4}).get_json()['club_id']
for client in (vice, colider, membro):
    assert client.post('/clubs/join',
                       json={'club_id': club}).status_code == 200
limiter._requests.clear()
assert lider.post(f'/clubs/{club}/members/role', json={
    'username': 'viceb346', 'role': 'vice'}).status_code == 200
assert lider.post(f'/clubs/{club}/members/role', json={
    'username': 'coliderb346', 'role': 'coleader'}).status_code == 200
msg = membro.post(f'/clubs/{club}/message',
                  json={'content': 'oi clube'}).get_json()
message_id = msg['message_id']

# Popula todas as tabelas filhas + perfil do membro.
with get_db() as conn:
    conn.execute(
        "UPDATE users SET coins = 1234, rating = 777, "
        "inventory = '[\"frame_oak\"]' WHERE username = 'membrob346'")
    conn.execute("INSERT INTO achievements (username, seal) "
                 "VALUES ('membrob346', 'SP')")
    conn.execute("INSERT INTO missions (username, mission_id, progress, "
                 "completed, claimed) VALUES ('membrob346', 1, 3, 1, 1)")
    conn.execute("UPDATE clubs SET treasury = 999, xp = 500, "
                 "trophies = 7 WHERE id = ?", (club,))
    conn.execute("INSERT INTO club_message_reactions "
                 "(message_id, username) VALUES (?, 'viceb346')",
                 (message_id,))
    conn.execute("INSERT INTO club_challenges (club_id, creator) "
                 "VALUES (?, 'liderb346')", (club,))
    conn.execute("INSERT INTO club_join_requests (club_id, username) "
                 "VALUES (?, 'estranhob346')", (club,))
    conn.execute("INSERT INTO club_bans (club_id, username, banned_by) "
                 "VALUES (?, 'banidob346', 'liderb346')", (club,))
    conn.execute("INSERT INTO club_follows (club_id, username) "
                 "VALUES (?, 'estranhob346')", (club,))
    conn.execute("INSERT INTO club_invites (club_id, inviter, invitee) "
                 "VALUES (?, 'liderb346', 'estranhob346')", (club,))
    cur = conn.execute(
        "INSERT INTO club_polls (club_id, question, options, created_by) "
        "VALUES (?, 'q?', '[\"a\",\"b\"]', 'liderb346')", (club,))
    conn.execute("INSERT INTO club_poll_votes "
                 "(poll_id, username, option_index) "
                 "VALUES (?, 'membrob346', 0)", (cur.lastrowid,))
    cur = conn.execute(
        "INSERT INTO club_calendar_events "
        "(club_id, title, starts_at, created_by) "
        "VALUES (?, 'treino', '2027-01-01 10:00:00', 'liderb346')",
        (club,))
    conn.execute("INSERT INTO club_event_rsvps (event_id, username) "
                 "VALUES (?, 'membrob346')", (cur.lastrowid,))
    conn.execute("INSERT INTO club_tournaments "
                 "(club_id, name, starts_at, ends_at, created_by) "
                 "VALUES (?, 'interno', '2027-01-01 10:00:00', "
                 "'2027-01-02 10:00:00', 'liderb346')", (club,))
    conn.execute("INSERT INTO club_xp_ledger "
                 "(ledger_key, club_id, kind, day, xp) "
                 "VALUES ('b346-test', ?, 'join', '', 5)", (club,))
    cur = conn.execute(
        "INSERT INTO club_wars (club_a, club_b, status, created_by, "
        "finished_at) VALUES (?, 999999, 'finished', 'liderb346', "
        "CURRENT_TIMESTAMP)", (club,))  # rival ficticio: sem cooldown
    war_old = cur.lastrowid
    conn.execute("INSERT INTO club_war_members (war_id, club_id, username) "
                 "VALUES (?, ?, 'membrob346')", (war_old, club))
    conn.execute("INSERT INTO club_war_messages "
                 "(war_id, club_id, sender, content) "
                 "VALUES (?, ?, 'membrob346', 'gg')", (war_old, club))
    conn.execute("INSERT INTO club_war_games "
                 "(war_id, game_id, white_user, black_user, winner) "
                 "VALUES (?, 'game-b346', 'membrob346', 'rivalb346', "
                 "'membrob346')", (war_old,))


def club_exists():
    with get_db() as conn:
        return conn.execute("SELECT 1 FROM clubs WHERE id = ?",
                            (club,)).fetchone() is not None


# --- Quem nao pode ---------------------------------------------------
limiter._requests.clear()
anon = app.test_client()
check(anon.post(f'/clubs/{club}/delete', json={
    'confirmation': 'Clube Apagar B346'}).status_code == 401,
    'sem login: 401')
for client, label in ((estranho, 'estranho'), (membro, 'membro'),
                      (colider, 'colider'), (vice, 'vice')):
    resp = client.post(f'/clubs/{club}/delete',
                       json={'confirmation': 'Clube Apagar B346'})
    check(resp.status_code == 403
          and 'Somente o líder' in resp.get_json()['error'],
          f'{label} nao exclui: 403')
check(lider.post(f'/clubs/{club}/delete', json={
    'confirmation': 'nome errado'}).status_code == 400,
    'lider com nome errado: 400')
check(lider.post(f'/clubs/{club}/delete', json={}).status_code == 400,
    'lider sem confirmacao: 400')
check(lider.post(f'/clubs/{club}/delete', json={
    'confirmation': 123}).status_code == 400,
    'confirmacao nao-texto: 400')
check(club_exists(), 'clube intacto apos recusas')

# --- Guerra pendente/ativa bloqueia ----------------------------------
limiter._requests.clear()
war = lider.post(f'/clubs/{club}/wars', json={
    'opponent_club_id': club_rival, 'duration_hours': 24}).get_json()
check(war.get('success'), 'guerra pendente declarada')
resp = lider.post(f'/clubs/{club}/delete',
                  json={'confirmation': 'Clube Apagar B346'})
check(resp.status_code == 409 and 'guerra' in resp.get_json()['error']
      and club_exists(), 'guerra pendente bloqueia: 409, clube intacto')
assert lider.post(
    f"/clubs/{club}/wars/{war['war_id']}/cancel",
    json={}).status_code == 200
limiter._requests.clear()
war2 = lider.post(f'/clubs/{club}/wars', json={
    'opponent_club_id': club_rival2, 'duration_hours': 24}).get_json()
assert war2.get('success'), war2
assert rival2.post(
    f"/clubs/{club_rival2}/wars/{war2['war_id']}/respond",
    json={'accept': True}).status_code == 200
resp = lider.post(f'/clubs/{club}/delete',
                  json={'confirmation': 'Clube Apagar B346'})
check(resp.status_code == 409 and club_exists(),
      'guerra ativa bloqueia: 409, clube intacto')
assert lider.post(
    f"/clubs/{club}/wars/{war2['war_id']}/surrender",
    json={}).status_code == 200

# --- Exclusao de verdade ----------------------------------------------
limiter._requests.clear()
resp = lider.post(f'/clubs/{club}/delete',
                  json={'confirmation': '  Clube Apagar B346  '})
body = resp.get_json()
check(resp.status_code == 200 and body.get('success')
      and body.get('members_removed') == 4,
      f'lider exclui (trim na confirmacao): {resp.status_code} {body}')
check(not club_exists(), 'clube sumiu')
with get_db() as conn:
    leftovers = {}
    for table in ('club_members', 'club_messages', 'club_challenges',
                  'club_join_requests', 'club_bans', 'club_events',
                  'club_polls', 'club_calendar_events', 'club_follows',
                  'club_invites', 'club_tournaments', 'club_xp_ledger'):
        leftovers[table] = conn.execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE club_id = ?",
            (club,)).fetchone()['n']
    leftovers['club_wars'] = conn.execute(
        "SELECT COUNT(*) AS n FROM club_wars "
        "WHERE club_a = ? OR club_b = ?", (club, club)).fetchone()['n']
    leftovers['club_message_reactions'] = conn.execute(
        "SELECT COUNT(*) AS n FROM club_message_reactions "
        "WHERE message_id = ?", (message_id,)).fetchone()['n']
    leftovers['club_poll_votes'] = conn.execute(
        "SELECT COUNT(*) AS n FROM club_poll_votes "
        "WHERE username = 'membrob346'").fetchone()['n']
    leftovers['club_event_rsvps'] = conn.execute(
        "SELECT COUNT(*) AS n FROM club_event_rsvps "
        "WHERE username = 'membrob346'").fetchone()['n']
    for table in ('club_war_members', 'club_war_messages',
                  'club_war_games'):
        leftovers[table] = conn.execute(
            f"SELECT COUNT(*) AS n FROM {table}").fetchone()['n']
    check(all(n == 0 for n in leftovers.values()),
          f'todas as tabelas filhas limpas: {leftovers}')
    check(conn.execute("SELECT 1 FROM clubs WHERE id = ?",
                       (club_rival,)).fetchone() is not None,
          'clube rival intacto')
    user = conn.execute(
        "SELECT coins, rating, inventory FROM users "
        "WHERE username = 'membrob346'").fetchone()
    check(user['coins'] == 1234 and user['rating'] == 777
          and 'frame_oak' in user['inventory'],
          'perfil do membro intacto (moedas/rating/inventario)')
    check(conn.execute(
        "SELECT COUNT(*) AS n FROM achievements "
        "WHERE username = 'membrob346'").fetchone()['n'] == 1
        and conn.execute(
            "SELECT COUNT(*) AS n FROM missions "
            "WHERE username = 'membrob346'").fetchone()['n'] == 1,
        'conquista/missao do membro intactas')
    check(conn.execute(
        "SELECT COUNT(*) AS n FROM security_events "
        "WHERE event = 'club_deleted'").fetchone()['n'] == 1,
        'auditoria club_deleted gravada fora do clube')
check(membro.post('/clubs/join',
                  json={'club_id': club_rival}).status_code == 200,
      'ex-membro entra em outro clube na hora')

# --- Idempotencia / legado ---------------------------------------------
limiter._requests.clear()
check(lider.post(f'/clubs/{club}/delete', json={
    'confirmation': 'Clube Apagar B346'}).status_code == 404,
    'excluir de novo: 404 sem efeito')
check(estranho.post('/clubs/999999/delete', json={
    'confirmation': 'x'}).status_code == 404,
    'clube inexistente: 404')
club_legado = lider.post('/clubs/create', json={
    'name': 'Clube Legado B346', 'badge_id': 2}).get_json()['club_id']
with get_db() as conn:
    conn.execute("DELETE FROM club_members WHERE club_id = ?",
                 (club_legado,))
limiter._requests.clear()
check(lider.post(f'/clubs/{club_legado}/delete', json={
    'confirmation': 'Clube Legado B346'}).status_code == 200,
    'lider legado sem linha de membro exclui')

# --- Front + i18n --------------------------------------------------------
html = open(os.path.join(ROOT, 'templates', 'index.html', 'index.html'),
            encoding='utf-8').read()
check("extra.my_role === 'leader'" in html
      and 'Zona de perigo' in html
      and 'deleteActiveClub()' in html,
      'front: zona de perigo so p/ lider em Gerenciar clube')
check('requireExact: name' in html and 'focusCancel: true' in html
      and '/delete`' in html and 'Excluir clube para sempre' in html,
      'front: 2 passos, botao so com nome exato, foco no Cancelar')
phrases = ['Zona de perigo', 'Excluir clube', 'Excluir clube para sempre',
           'Clube excluído.', 'Somente o líder pode excluir o clube.',
           'Digite o nome exato do clube para confirmar a exclusão.',
           'Não dá para excluir o clube com guerra pendente ou ativa. '
           'Cancele ou encerre a guerra antes.']
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi', 'zh', 'uk', 'tr', 'ar'):
    raw = open(os.path.join(ROOT, 'static', 'i18n', f'{lang}.js'),
               encoding='utf-8').read()
    data = json.loads(raw.split(f'window.__capybaraI18n.{lang}=', 1)[1]
                      .rstrip().rstrip(';'))
    keys = set()
    for section in data.values():
        keys |= set(section)
    check(all(p in keys for p in phrases),
          f'i18n {lang}: frases novas presentes')
# Sintaxe do JS inline (node --check no maior bloco <script>).
scripts = re.findall(r'<script>(.*?)</script>', html, re.S)
biggest = max(scripts, key=len)
with open('/tmp/b346_inline.js', 'w', encoding='utf-8') as fh:
    fh.write(biggest)
proc = subprocess.run(['node', '--check', '/tmp/b346_inline.js'],
                      capture_output=True, text=True)
check(proc.returncode == 0,
      f'front: sintaxe JS inline valida {proc.stderr[:200]}')

print()
if errors:
    print(f'{len(errors)} FALHA(S):', errors)
    sys.exit(1)
print('TODOS OS CHECKS PASSARAM')
