"""Beta 100 (retomada da revisão contínua, a cada 15 min): auditoria profunda.

Correções provadas aqui (todas reproduzidas antes na Beta 99):
1. `turn` corrompido (texto inválido/BLOB) nas rotas de ESCRITA: /move
   aceitava lance do lado errado (200) ou 500 no json.dumps; /claim_timeout
   liquidava a bandeira do lado errado; /claim_draw deixava o jogador
   errado reivindicar. Agora _effective_turn cai para a vez do FEN.
2. `classic_mode` em BLOB perdia a liquidação Bermuda em silêncio
   (rotas + core/rating.py decodificam).
3. Tradutor PostgreSQL: ORDER BY ... COLLATE NOCASE vazava cru (500 no
   /friends com DATABASE_URL) e julianday(col) com texto corrompido
   explodia no cast ::timestamp (a cura IS NULL nunca rodava).
4. theme em BLOB derrubava o sync de Estudos (startswith em bytes).
5. Standings de torneio com username BLOB -> 500 no detalhe do clube.
6. Cargo em BLOB: líder não via pedidos de entrada e my_role cru -> 500.
7. Apagar mensagem de clube ignorava a hierarquia (colíder apagava do líder).
8. Cadastro: varredura casefold + INSERT sem serialização — gêmeas
   acentuadas simultâneas (José99/JOSÉ99) coexistiam.
9. Frontend: bloco espanhol duplicado dentro de featurePhrases.en
   sobrescrevia 55 traduções em inglês; as mesmas 55 faltavam em hindi;
   frases de copiar PGN/nota da fila sem tradução; clipboard sem guarda
   (TypeError síncrono); textos do resumo fixos em português no beta.js;
   POSTs sem trava de duplo envio (criar clube 600 moedas, presente,
   revanche, pedido de amigo, aceitar desafio de clube, convite).

Rode contra banco VAZIO/descartavel:
    DATABASE_PATH=/tmp/beta100.db python3 tests/test_beta100_audit.py
"""
import os, sys, time, sqlite3, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xadrez
from _csrf_client import install as _install
from core.db import get_db
from core.security import limiter
from core.db_postgres import translate_sql
from core.rating import settle_bermuda_rating

app = _install(xadrez.app); errors = []; PASSWORD = 'Capy!9876'
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
def check(c, l):
    print(('ok   ' if c else 'FALHA'), l)
    if not c: errors.append(l)
def root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def read(*p):
    return open(os.path.join(root(), *p), encoding='utf-8').read()
def reg(name):
    limiter._requests.clear(); c = app.test_client()
    r = c.post('/register', json={'username': name, 'password': PASSWORD})
    assert r.status_code == 200, (r.status_code, r.get_json())
    limiter._requests.clear(); return c
def ins(gid, **kw):
    cols = dict(id=gid, white_user='alice100', black_user='bob100', creator_user='alice100',
                creator_color='white', game_type='pvp', time_initial=0, time_increment=0,
                white_time=180.0, black_time=180.0, last_move_time=time.time(), fen=START,
                history='[]', turn='w', status='active', bot_number=0, bot_rating=500,
                bot_seal='', classic_mode='', classic_bot_number=0, rated=0)
    cols.update(kw)
    with get_db() as conn:
        conn.execute(f"INSERT INTO games ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})", tuple(cols.values()))

alice = reg('alice100'); bob = reg('bob100')

# --- 1) turn corrompido no /move: lado errado recusado, lado certo joga ---
ins('b100g1', turn='x')
limiter._requests.clear()
r = bob.post('/game/b100g1/move', json={'username': 'bob100', 'move': 'e2e4'})
check(r.status_code == 403, f"turn='x' FEN vez=w: pretas recusadas ({r.status_code})")
limiter._requests.clear()
r = alice.post('/game/b100g1/move', json={'username': 'alice100', 'move': 'e2e4'})
check(r.status_code == 200, f"turn='x' FEN vez=w: brancas jogam ({r.status_code})")

ins('b100g2', turn=sqlite3.Binary(b'w'))
limiter._requests.clear()
r = bob.post('/game/b100g2/move', json={'username': 'bob100', 'move': 'e2e4'})
check(r.status_code == 403, f'turn BLOB(w): pretas recusadas sem 500 ({r.status_code})')

# --- 1b) claim_timeout com turn inválido liquida o lado do FEN ---
ins('b100g4', turn='x', time_initial=180, white_time=180.0, black_time=1.0, last_move_time=time.time() - 1000)
limiter._requests.clear()
r = alice.post('/game/b100g4/claim_timeout', json={'username': 'alice100'})
j = r.get_json() or {}
# Vez do FEN é das brancas: quem flagra é o relógio DELAS (180-1000<0), não o das pretas.
check(j.get('status') == 'timeout' and j.get('winner') == 'black' and 'Brancas' in (j.get('reason') or ''),
      f"claim_timeout turn=x vez=w: bandeira do lado do FEN ({j.get('status')}/{j.get('winner')} {j.get('reason')})")

ins('b100g5', turn='x', time_initial=180, white_time=1.0, black_time=180.0, last_move_time=time.time() - 10)
limiter._requests.clear()
r = bob.post('/game/b100g5/claim_timeout', json={'username': 'bob100'})
j = r.get_json() or {}
check(j.get('status') == 'timeout' and j.get('winner') == 'black',
      f"claim_timeout turn=x brancas flagradas: liquida ({j.get('status')}/{j.get('winner')})")

# --- 1c) claim_draw com turn BLOB: só o lado da vez reivindica ---
ins('b100g6', turn=sqlite3.Binary(b'w'), fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 100 60')
limiter._requests.clear()
r = bob.post('/game/b100g6/claim_draw', json={'username': 'bob100'})
check(r.status_code == 403, f'claim_draw turn BLOB(w): pretas recusadas ({r.status_code})')
limiter._requests.clear()
r = alice.post('/game/b100g6/claim_draw', json={'username': 'alice100'})
check(r.status_code == 200, f'claim_draw turn BLOB(w): brancas reivindicam ({r.status_code})')

# --- 2) classic_mode BLOB liquida Bermuda (função direta + guarda estrutural) ---
with get_db() as conn:
    conn.execute("INSERT OR IGNORE INTO classic_profiles (username, mode, rating) VALUES ('alice100','bullet',1000)")
    conn.execute("INSERT OR IGNORE INTO games (id,white_user,black_user,creator_user) "
                 "VALUES (?,?,?,?)", ('b100g7blob','Bot:1','alice100','Bot:1'))  # Beta 123: settle exige partida real
    d_blob = settle_bermuda_rating(conn, 'b100g7blob', 'bot', sqlite3.Binary(b'bullet'), 1, 800, 'Bot:1', 'alice100', 'white', ('bullet', 'blitz', 'rapid'))
    rating_blob = conn.execute("SELECT rating FROM classic_profiles WHERE username='alice100' AND mode='bullet'").fetchone()['rating']
check(d_blob != 0 and rating_blob != 1000, f'classic_mode BLOB liquidou Bermuda (delta={d_blob}, rating={rating_blob})')
gsrc = read('blueprints', 'game.py')
check("turn = row['turn']" not in gsrc and "conn, game_type, row['classic_mode']" not in gsrc
      and "if game['classic_mode']" not in gsrc and 'def _effective_turn' in gsrc,
      'game.py sem turn/classic_mode crus nas rotas de escrita')

# --- 3) tradutor PostgreSQL ---
t = translate_sql("SELECT username FROM friends ORDER BY friend COLLATE NOCASE ASC").sql
check('LOWER(friend)' in t and 'COLLATE' not in t, 'ORDER BY COLLATE vira LOWER() no PG')
t = translate_sql("SELECT julianday(last_simulation) FROM classic_profiles").sql
check('CASE WHEN' in t and '::text ~' in t and '::timestamp' in t, 'julianday(col) com cast seguro no PG')
t = translate_sql("SELECT MAX(rating) FROM users").sql
check('MAX(rating)' in t, 'agregado MAX intacto no PG')

# --- 4) theme BLOB no sync de Estudos ---
with get_db() as conn:
    conn.execute("INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) VALUES ('alice100', 'mate1-001', X'67616d6269745f31')")
limiter._requests.clear()
r = alice.post('/studies/progress', json={'solved_ids': [], 'gambit_ids': [], 'fast_ids': []})
check(r.status_code == 200, f'theme BLOB nao derruba /studies/progress ({r.status_code})')

# --- 5/6/7) clubes: standings BLOB, cargo BLOB, hierarquia ao apagar ---
carol = reg('carol100')
with get_db() as conn:
    conn.execute("UPDATE users SET coins = 5000 WHERE username = 'carol100'")
limiter._requests.clear()
r = carol.post('/clubs/create', json={'name': 'Clube Beta100', 'description': '', 'badge_id': 1, 'privacy': 'public', 'password': '', 'min_rating': 0})
check(r.status_code == 200, f'clube criado ({r.status_code} {r.get_json()})')
club_id = (r.get_json() or {}).get('club_id')
with get_db() as conn:
    conn.execute("INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, status, created_by) VALUES (?, 'Torneio B100', '2020-01-01 00:00:00', '2030-01-01 00:00:00', 'finished', 'carol100')", (club_id,))
    # Membro/partida com username em BLOB dos dois lados do JOIN (mesma reprodução da auditoria):
    conn.execute("INSERT INTO users (username, password) VALUES (X'6572696e313030', 'x')")  # erin100 em BLOB
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, X'6572696e313030', 'member')", (club_id,))
    conn.execute(
        "INSERT INTO games (id, white_user, black_user, creator_user, creator_color, game_type, fen, history, turn, status, winner, updated_at) "
        "VALUES ('b100t1', X'6572696e313030', 'carol100', 'carol100', 'white', 'pvp', ?, '[\"e2e4\",\"e7e5\",\"g1f3\",\"b8c6\",\"f1b5\",\"a7a6\",\"b5a4\",\"g8f6\",\"e1g1\",\"f8e7\"]', 'w', 'finished', 'white', CURRENT_TIMESTAMP)", (START,))  # Beta 146: torneio exige >=10 meios-lances (500#301)
limiter._requests.clear()
r = carol.get(f'/clubs/{club_id}')
j = r.get_json() or {}
standings = (((j.get('extra') or {}).get('tournaments') or [{}])[0].get('standings') or [])
check(r.status_code == 200 and any(s.get('username') == 'erin100' for s in standings),
      f'standings com username BLOB decodifica ({r.status_code} {standings})')

with get_db() as conn:
    conn.execute("UPDATE club_members SET role = X'6c6561646572' WHERE club_id = ? AND username = 'carol100'", (club_id,))
limiter._requests.clear()
r = carol.get(f'/clubs/{club_id}')
j = r.get_json() or {}
check(r.status_code == 200 and (j.get('extra') or {}).get('my_role') == 'leader' and 'join_requests' in j,
      f"cargo BLOB saneado no detalhe (my_role={(j.get('extra') or {}).get('my_role')}, status={r.status_code})")

dave = reg('dave100')
with get_db() as conn:
    conn.execute("INSERT INTO club_members (club_id, username, role) VALUES (?, 'dave100', 'vice')", (club_id,))
limiter._requests.clear()
r = carol.post(f'/clubs/{club_id}/message', json={'content': 'Mensagem da líder'})
msg_id = (r.get_json() or {}).get('message_id')
check(r.status_code == 200 and msg_id, f'líder posta mensagem ({r.status_code})')
limiter._requests.clear()
r = dave.post(f'/clubs/{club_id}/messages/{msg_id}/delete', json={})
check(r.status_code == 403, f'vice nao apaga mensagem da líder ({r.status_code})')
limiter._requests.clear()
r = dave.post(f'/clubs/{club_id}/message', json={'content': 'Mensagem do vice'})
msg2 = (r.get_json() or {}).get('message_id')
limiter._requests.clear()
r = carol.post(f'/clubs/{club_id}/messages/{msg2}/delete', json={})
check(r.status_code == 200, f'líder apaga mensagem do vice ({r.status_code})')

# --- 8) cadastro serializado + gêmea acentuada sequencial segue 409 ---
asrc = read('blueprints', 'auth.py')
# Mescla Beta 344: a rejeicao rapida (staff/nick) abre um get_db antes;
# a trava que importa e a do bloco definitivo: BEGIN IMMEDIATE antes da
# re-varredura e do INSERT, nessa ordem.
reg_pos = asrc.index('conn.execute("BEGIN IMMEDIATE")', asrc.index("def register"))
check(reg_pos < asrc.index('if _nick_taken(conn):', reg_pos)
      < asrc.index('INSERT INTO users', reg_pos),
      'register serializa varredura+insert (BEGIN IMMEDIATE)')
limiter._requests.clear()
r = app.test_client().post('/register', json={'username': 'José100', 'password': PASSWORD})
check(r.status_code == 200, f'José100 cadastra ({r.status_code})')
limiter._requests.clear()
r = app.test_client().post('/register', json={'username': 'JOSÉ100', 'password': PASSWORD})
check(r.status_code == 409, f'JOSÉ100 gêmea recusada ({r.status_code})')

# --- 9) frontend: dicionários sem duplicar, frases novas, travas, clipboard ---
html = read('templates', 'index.html', 'index.html')
html = __import__('i18n_fonte').com_dicionarios(html)  # Beta 293 (item 6): dicionarios em static/i18n/
lines = html.split('\n')
fstart = next(i for i, l in enumerate(lines) if 'const featurePhrases' in l)
heads = {}
_busca = next(i for i, l in enumerate(lines) if 'const featurePhrases = {' in l)  # Beta 293: blocos em ordem no texto reconstruido
for lang in ('en', 'es', 'fr', 'ru', 'de', 'hi'):
    # Beta 289 final (500#497): featurePhrases cresceu, janela maior
    heads[lang] = next(i for i in range(_busca, _busca + 14000) if re.match(rf'\s*{lang}: \{{', lines[i])); _busca = heads[lang] + 1  # Ciclo 4: janela a partir da busca (additional cresceu)
order = ['en', 'es', 'fr', 'ru', 'de', 'hi']
def block_keys(a, b):
    seen = {}
    dups = 0
    kre = re.compile(r"""^\s*(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")\s*:""")
    for i in range(a, b):
        m = kre.match(lines[i])
        if not m: continue
        k = m.group(1) if m.group(1) is not None else m.group(2)
        if k in seen: dups += 1
        seen[k] = i
    return seen, dups
en_keys = None
for idx, lang in enumerate(order):
    a = heads[lang]
    b = heads[order[idx + 1]] if idx + 1 < len(order) else next(i for i in range(a + 1000, a + 4000) if lines[i] in ('            },', '        };'))
    ks, dups = block_keys(a, b)
    check(dups == 0, f'featurePhrases.{lang} sem chaves duplicadas ({dups})')
    if lang == 'en': en_keys = ks
    else: check(all(k in ks for k in en_keys), f'featurePhrases.{lang} tem todas as chaves do en ({len(ks)} vs {len(en_keys)})')
    for phrase in ('Ainda não há lances nesta partida para copiar.', 'Copie o PGN abaixo:', 'Copie o resumo:'):
        check(any(lines[i].startswith(f'                "{phrase}"') or lines[i].startswith(f"                '{phrase}'") for i in range(a, b)),
              f'frase nova no {lang}: {phrase[:40]}')
check("'Conversa com {friend}': 'Chat with {friend}'" in html, 'en sem bloco espanhol duplicado (inglês preservado)')
check(html.count("Promise.reject(new Error('clipboard unavailable'))") == 3, 'clipboard guardado nos 3 pontos')
for flag in ('friendRequestBusy', 'giftRespondBusy', 'rematchRespondBusy', 'friendRespondBusy',
             'createClubBusy', 'joinClubBusy', 'clubJoinReqBusy', 'clubChallengeBusy', 'clubInviteBusy'):
    check(flag in html, f'trava de duplo envio: {flag}')
check("${localizeStaticPhrase('Adicionar')}" in html and "${escapeHtml(localizeStaticPhrase('Desafiar'))}" in html  # Beta 298: Desafiar na lista de Amigos
      and "emptyStateHtml('/static/empty/empty_procurando.svg?v=beta346', 'Nenhum usuário encontrado.'" in html
      and 'escapeHtml(label)' in html, 'busca de usuários traduzida (emptyStateHtml localiza)')
bjs = read('static', 'capybara-beta.js')
check("L('Copie o resumo:')" in bjs and "L('Resumo copiado para compartilhar.')" in bjs, 'resumo do beta.js no idioma escolhido')

print()
if errors:
    print(f'{len(errors)} FALHA(s):')
    for e in errors: print(' -', e)
    sys.exit(1)
print('BETA100 AUDIT OK')
