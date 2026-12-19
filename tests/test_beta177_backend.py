"""Beta 177 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: guerras de clube em
blueprints/social.py (declarar/responder/cancelar/render/chat,
expiracao da pendente, cooldown do par, pontuacao/teto/meios-
lances, recompensa trofeu/XP e payload). Os numeros de regra que
viviam soltos/repetidos (duracao 24/168 h, pendente 48 h, empate
0,5, XP 50/30/20, rate limits das 5 rotas) e o teto de partidas/
meios-lances que vivia no meio do arquivo viraram 27 constantes
nomeadas comentadas numa fonte so, com os MESMOS valores; o AST
normalizado (constantes substituidas pelos valores, definicoes
removidas, f-strings de SQL fundidas) e identico ao baseline da
Beta 176, logo o SQL executado e o mesmo. O item 100 segue
aberto: restam clubes nao-economicos e demais blueprints.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram e exercita as fronteiras nas rotas reais com
banco descartavel (duracao 0/24/168/169, friendly/accept nao-bool,
cooldown do par dentro/fora/futuro, pendente 47/49 h e data
corrompida expirando, duracao corrompida saneada no aceite,
recompensa so com 2+ pontuadas e 1x na janela de 1 dia, XP
50/30/20/0, limites do payload 10/30/12/8, mensagem 400/401,
rate limits batendo na requisicao seguinte e anonimo recusado).

DATABASE_PATH=/tmp/beta177-backend.db \\
    python3 tests/test_beta177_backend.py
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta177-backend.db'))
DB_PATH = os.environ['DATABASE_PATH']
if 'beta271' in os.path.basename(DB_PATH):
    for _suffix in ('', '-wal', '-shm'):
        try:
            os.unlink(DB_PATH + _suffix)
        except OSError:
            pass
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding='utf-8') as f:
        return f.read()


# --- auditoria estatica: valores, usos, nenhum literal antigo ---------
social_src = read('blueprints', 'social.py')
# nome -> (valor, ocorrencias no fonte: definicao + usos)
ESPERADAS = {
    'CLUB_WAR_DECLARE_RATE_LIMIT': (5, 2),
    'CLUB_WAR_SURRENDER_RATE_LIMIT': (5, 2),
    'CLUB_WAR_RESPOND_RATE_LIMIT': (10, 2),
    'CLUB_WAR_CANCEL_RATE_LIMIT': (10, 2),
    'CLUB_WAR_MESSAGE_RATE_LIMIT': (30, 2),
    'CLUB_WAR_DURATION_DEFAULT_HOURS': (24, 5),
    'CLUB_WAR_DURATION_MAX_HOURS': (168, 3),
    'CLUB_WAR_PENDING_TTL_HOURS': (48, 2),
    'CLUB_WAR_PENDING_FUTURE_TOLERANCE_MINUTES': (5, 2),
    'CLUB_WAR_PAIR_COOLDOWN_HOURS': (1, 2),
    'CLUB_WAR_COOLDOWN_FUTURE_TOLERANCE_MINUTES': (5, 2),
    'CLUB_WAR_MIN_SCORED_GAMES': (2, 2),
    'CLUB_WAR_REWARD_WINDOW_DAYS': (1, 2),
    'CLUB_WAR_REWARD_FUTURE_TOLERANCE_MINUTES': (5, 2),
    'CLUB_WAR_WINNER_XP': (50, 2),
    'CLUB_WAR_DRAW_XP': (30, 2),
    'CLUB_WAR_LOSER_XP': (20, 2),
    'CLUB_WAR_WIN_POINTS': (1.0, 9),  # Ciclo 4: +2 contribution; Ciclo 12: +2 pagina de membros (section=members)
    'CLUB_WAR_DRAW_POINTS': (0.5, 11),  # Ciclo 4: +2 contribution; Ciclo 12: +2 pagina de membros (section=members)
    'CLUB_WAR_PLAYER_GAME_CAP': (10, 3),
    'CLUB_WAR_MIN_PLIES': (10, 2),
    'CLUB_WAR_RESIGN_MIN_PLIES': (20, 2),
    'CLUB_WAR_MEMBER_STATS_LIMIT': (10, 2),
    'CLUB_WAR_MESSAGES_LIMIT': (30, 2),
    'CLUB_WAR_HISTORY_LIMIT': (12, 2),
    'CLUB_WAR_HISTORY_PAYLOAD_LIMIT': (8, 3),
    'CLUB_WAR_MESSAGE_MAX_CHARS': (400, 2),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
# Literais antigos do dominio fora (os que sobram sao de outros
# dominios: chat do clube segue com 400, torneio com [:10]).
for literal in ("timedelta(hours=48)", "xp = 50", "xp = 30", "xp = 20",
                "'-1 hour'", "duration_hours', 24",
                "min(168", "scored >= 2", "LIMIT 12\"", "LIMIT 30\""):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')
check(social_src.count('len(content) > 400') == 0,
      'chat do clube virou constante na Beta 179')
check(social_src.count("[:10]") == 0,  # Beta 180: payload extra virou constante
      'torneio/ranking interno sem [:10] literal')
check(social_src.count("'-1 day'") == 3,  # Beta 179: desafio interno virou constante
      "so outros dominios seguem com '-1 day' literal")

import blueprints.social as social_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.SOCIAL_RATE_WINDOW_SECONDS == 60,
      'janela reusada da Beta 175 segue 60 s')

# Unidade da pontuacao: empate/vitoria/teto com os mesmos valores.
pts, counted = social_mod._club_war_countable_points(
    'a177', 'b177', 1, 2, 'draw', {})
check(pts == {1: 0.5, 2: 0.5} and counted == ['a177', 'b177'],
      'empate rende 0,5 aos dois clubes')
pts, counted = social_mod._club_war_countable_points(
    'a177', 'b177', 1, 2, 'white', {'b177': 10})
check(pts == {1: 1.0} and counted == ['a177'],
      'vitoria vale 1,0 e quem esta no teto nao consome teto')
check(social_mod._club_war_countable_points(
    'a177', 'b177', 1, 2, 'lixo', {}) is None
    and social_mod._club_war_countable_points(
        'a177', 'b177', 1, 1, 'draw', {}) is None,
    'winner lixo/mesmo clube nao pontua (fail-closed)')
check(social_mod._club_war_min_plies('resigned') == 20
      and social_mod._club_war_min_plies('checkmate') == 10
      and social_mod._club_war_min_plies(b'lixo') == 10,
      'meios-lances minimos: rendicao 20, resto 10')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


anon = app.test_client()
limpa_limites()
# Anonimo recusado sem oraculo nas 5 rotas do dominio.
for rota, corpo, esperado in (
        ('/clubs/17701/wars', {'opponent_club_id': 17702}, 401),
        ('/clubs/17702/wars/1/respond', {'accept': True}, 401),
        ('/clubs/17701/wars/1/cancel', {}, 401),
        ('/clubs/17701/wars/1/surrender', {}, 401),
        ('/clubs/17701/wars/1/message', {'content': 'oi'}, 401)):
    r = anon.post(rota, json=corpo)
    check(r.status_code == esperado,
          f'anonimo em POST {rota} -> {esperado} (={r.status_code})')

alice = app.test_client()
bob = app.test_client()
limpa_limites()
for cliente, nome in ((alice, 'alice177'), (bob, 'bob177')):
    check(cliente.post('/register', json={
        'username': nome, 'password': 'senha-forte-177'}).status_code == 200,
        f'registro {nome}')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


ex("INSERT INTO clubs (id, name, leader, xp, trophies) VALUES "
   "(17701, 'Clube A177', 'alice177', 0, 0), "
   "(17702, 'Clube B177', 'bob177', 0, 0)")
ex("INSERT INTO club_members (club_id, username, role) VALUES "
   "(17701, 'alice177', 'leader'), (17702, 'bob177', 'leader')")


def limpa_guerras():
    ex("DELETE FROM club_war_messages")
    ex("DELETE FROM club_war_games")
    ex("DELETE FROM club_war_members")
    ex("DELETE FROM club_wars")
    ex("UPDATE clubs SET xp = 0, trophies = 0 WHERE id IN (17701, 17702)")


def declara(corpo):
    limpa_limites()
    return alice.post('/clubs/17701/wars', json=corpo)


# Duracao: padrao 24, teto 168, fora da faixa e friendly nao-bool
# recusam sem gravar guerra.
limpa_guerras()
r = declara({'opponent_club_id': 17702})
check(r.status_code == 200
      and um("SELECT duration_hours FROM club_wars") == 24,
      'declarar sem duracao grava o padrao de 24 h')
limpa_guerras()
r = declara({'opponent_club_id': 17702, 'duration_hours': 168})
check(r.status_code == 200
      and um("SELECT duration_hours FROM club_wars") == 168,
      'declarar com 168 h (teto) funciona')
for corpo in ({'opponent_club_id': 17702, 'duration_hours': 169},
              {'opponent_club_id': 17702, 'duration_hours': 0},
              {'opponent_club_id': 17702, 'friendly': 'true'},
              {'opponent_club_id': 17701}):
    limpa_guerras()
    r = declara(corpo)
    check(r.status_code == 400
          and um("SELECT COUNT(*) FROM club_wars") == 0,
          f'declarar invalido recusado sem gravar: {corpo}')

# Cooldown do par: encerrada ha 30 min bloqueia; ha 2 h libera;
# finished_at futuro alem da tolerancia nao bloqueia p/ sempre,
# dentro dela ainda conta.
for quando, esperado in (("datetime('now', '-30 minutes')", 409),
                         ("datetime('now', '-2 hours')", 200),
                         ("datetime('now', '+10 minutes')", 200),
                         ("datetime('now', '+2 minutes')", 409)):
    limpa_guerras()
    ex("INSERT INTO club_wars (club_a, club_b, status, friendly, "
       "created_by, finished_at) VALUES (17701, 17702, 'finished', "
       f"0, 'alice177', {quando})")
    r = declara({'opponent_club_id': 17702})
    check(r.status_code == esperado,
          f'cooldown do par com finished_at {quando} -> {esperado}')

# Pendente: 47 h ainda aceita; 49 h e data corrompida expiram no
# responder (fail-closed, nao bloqueiam os clubes p/ sempre).
for criada, esperado, status in (
        ("datetime('now', '-47 hours')", 200, 'active'),
        ("datetime('now', '-49 hours')", 404, 'expired'),
        ("'lixo'", 404, 'expired'),
        ("datetime('now', '+10 minutes')", 404, 'expired')):
    limpa_guerras()
    ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
       "created_by, duration_hours, created_at) VALUES (17710, 17701, "
       f"17702, 'pending', 0, 'alice177', 24, {criada})")
    limpa_limites()
    r = bob.post('/clubs/17702/wars/17710/respond', json={'accept': True})
    check(r.status_code == esperado
          and um("SELECT status FROM club_wars WHERE id = 17710")
          == status,
          f'pendente criada {criada} -> {esperado}/{status}')

# Aceite saneia duracao corrompida: texto vira o padrao de 24 h,
# acima do teto clampa em 168 h (ends_at - starts_at).
for duracao, horas in (("'lixo'", 24), ('9999', 168), ('1', 1)):
    limpa_guerras()
    ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
       "created_by, duration_hours) VALUES (17711, 17701, 17702, "
       f"'pending', 0, 'alice177', {duracao})")
    limpa_limites()
    r = bob.post('/clubs/17702/wars/17711/respond', json={'accept': True})
    janela = um("SELECT (julianday(ends_at) - julianday(starts_at)) * 24 "
                "FROM club_wars WHERE id = 17711")
    check(r.status_code == 200 and abs(janela - horas) < 0.01,
          f'duracao corrompida {duracao} aceita com {horas} h')
limpa_guerras()
ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
   "created_by) VALUES (17712, 17701, 17702, 'pending', 0, 'alice177')")
limpa_limites()
r = bob.post('/clubs/17702/wars/17712/respond', json={'accept': 'true'})
check(r.status_code == 400
      and um("SELECT status FROM club_wars WHERE id = 17712") == 'pending',
      'accept nao-bool recusado sem responder a guerra')

# Recompensa: menos de 2 pontuadas cancela sem trofeu/XP; com 2+,
# vencedor 50, perdedor que pontuou 20, zerado 0, empate 30/30.
def encerra(pontos, vencedor):
    limpa_guerras()
    ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
       "created_by) VALUES (17720, 17701, 17702, 'active', 0, "
       "'alice177')")
    for i, (pa, pb) in enumerate(pontos):
        ex("INSERT INTO club_war_games (war_id, game_id, points_a, "
           "points_b, white_user, black_user, winner) VALUES "
           "(17720, ?, ?, ?, 'alice177', 'bob177', 'white')",
           (f'g177-{i}', pa, pb))
    with app.app_context():
        from core.db import get_db
        with get_db() as conn:
            war = conn.execute(
                "SELECT * FROM club_wars WHERE id = 17720").fetchone()
            social_mod._club_finish_war(conn, war, vencedor)
    return (um("SELECT status FROM club_wars WHERE id = 17720"),
            um("SELECT xp FROM clubs WHERE id = 17701"),
            um("SELECT xp FROM clubs WHERE id = 17702"),
            um("SELECT trophies FROM clubs WHERE id = 17701"))


check(encerra([(1, 0)], 17701) == ('cancelled', 0, 0, 0),
      'guerra com 1 pontuada cancela sem trofeu/XP')
check(encerra([(1, 0), (0.5, 0.5)], 17701) == ('finished', 50, 20, 1),
      'vencedor 50 XP + trofeu, perdedor que pontuou 20 XP')
check(encerra([(1, 0), (1, 0)], 17701) == ('finished', 50, 0, 1),
      'perdedor zerado sem XP de participacao')
check(encerra([(1, 0), (0, 1)], None) == ('finished', 30, 30, 0),
      'empate paga 30 XP aos dois, sem trofeu')

# Janela de recompensa: vitoria recompensada no ultimo dia barra
# trofeu/XP de novo; ha 2 dias nao barra.
for quando, esperado in (("datetime('now', '-12 hours')", ('finished', 0, 0, 0)),
                         ("datetime('now', '-2 days')", ('finished', 50, 0, 1))):
    limpa_guerras()
    ex("INSERT INTO club_wars (club_a, club_b, status, friendly, "
       "created_by, winner_club_id, finished_at) VALUES (17701, 17702, "
       f"'finished', 0, 'alice177', 17701, {quando})")
    ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
       "created_by) VALUES (17720, 17701, 17702, 'active', 0, "
       "'alice177')")
    for i in range(2):
        ex("INSERT INTO club_war_games (war_id, game_id, points_a, "
           "points_b, white_user, black_user, winner) VALUES "
           "(17720, ?, 1, 0, 'alice177', 'bob177', 'white')",
           (f'j177-{i}',))
    with app.app_context():
        from core.db import get_db
        with get_db() as conn:
            war = conn.execute(
                "SELECT * FROM club_wars WHERE id = 17720").fetchone()
            social_mod._club_finish_war(conn, war, 17701)
    obtido = (um("SELECT status FROM club_wars WHERE id = 17720"),
              um("SELECT xp FROM clubs WHERE id = 17701"),
              um("SELECT xp FROM clubs WHERE id = 17702"),
              um("SELECT trophies FROM clubs WHERE id = 17701"))
    check(obtido == esperado,
          f'janela de recompensa com vitoria {quando} -> {esperado}')

# Payload: historico 12 lidas/8 exibidas, chat 30, tabela 10.
limpa_guerras()
for i in range(15):
    ex("INSERT INTO club_wars (club_a, club_b, status, friendly, "
       "created_by, finished_at) VALUES (17701, 17702, 'finished', "
       "0, 'alice177', datetime('now', '-2 days'))")
limpa_limites()
d = alice.get('/clubs/17701').get_json().get('extra', {})
check(len(d.get('war_history', [])) == 8,
      f"historico de guerras exibido limitado a 8 (={len(d.get('war_history', []))})")
limpa_guerras()
ex("INSERT INTO club_wars (id, club_a, club_b, status, friendly, "
   "created_by, duration_hours, starts_at, ends_at) VALUES (17730, "
   "17701, 17702, 'active', 0, 'alice177', 'lixo', "
   "datetime('now', '-1 hour'), datetime('now', '+1 day'))")
ex("INSERT INTO club_war_members (war_id, club_id, username) VALUES "
   "(17730, 17701, 'alice177'), (17730, 17702, 'bob177')")
for i in range(35):
    ex("INSERT INTO club_war_messages (war_id, club_id, sender, "
       "content) VALUES (17730, 17701, 'alice177', ?)", (f'msg177-{i}',))
for i in range(12):
    ex("INSERT OR IGNORE INTO users (username, password) VALUES "
       "(?, 'x')", (f'jog177_{i}',))
    ex("INSERT INTO club_war_members (war_id, club_id, username) "
       "VALUES (17730, 17701, ?)", (f'jog177_{i}',))
    ex("INSERT INTO club_war_games (war_id, game_id, points_a, "
       "points_b, white_user, black_user, winner) VALUES "
       "(17730, ?, 1, 0, ?, 'bob177', 'white')",
       (f'p177-{i}', f'jog177_{i}'))
limpa_limites()
d = alice.get('/clubs/17701').get_json().get('extra', {})
guerra = d.get('current_war') or {}
check(len(guerra.get('messages', [])) == 30,
      'chat da guerra no payload limitado a 30 mensagens')
check(len(guerra.get('member_stats', [])) == 10,
      'tabela de jogadores da guerra limitada a 10')
check(guerra.get('duration_hours') == 24,
      'duration_hours corrompida le o padrao de 24 no payload')

# Chat da guerra: 400 caracteres passa, 401 recusa sem gravar.
limpa_limites()
r = alice.post('/clubs/17701/wars/17730/message',
               json={'content': 'a' * 400})
check(r.status_code == 200, 'mensagem de guerra com 400 caracteres passa')
r = alice.post('/clubs/17701/wars/17730/message',
               json={'content': 'a' * 401})
check(r.status_code == 400
      and um("SELECT COUNT(*) FROM club_war_messages WHERE "
             "length(content) = 401") == 0,
      'mensagem de guerra com 401 caracteres recusada sem gravar')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post('/clubs/17701/wars', json={
    'opponent_club_id': 17701}).status_code for _ in range(6)]
check(codigos[:5] == [400] * 5 and codigos[5] == 429,
      'declarar guerra: 5 passam, a 6a e 429')
limpa_limites()
codigos = [bob.post('/clubs/17702/wars/17730/respond', json={
    'accept': 'true'}).status_code for _ in range(11)]
check(codigos[:10] == [400] * 10 and codigos[10] == 429,
      'responder guerra: 10 passam, a 11a e 429')
limpa_limites()
codigos = [alice.post('/clubs/17701/wars/999999/cancel',
                      json={}).status_code for _ in range(11)]
check(codigos[:10] == [404] * 10 and codigos[10] == 429,
      'cancelar guerra: 10 passam, a 11a e 429')
limpa_limites()
codigos = [alice.post('/clubs/17701/wars/999999/surrender',
                      json={}).status_code for _ in range(6)]
check(codigos[:5] == [404] * 5 and codigos[5] == 429,
      'render guerra: 5 passam, a 6a e 429')
limpa_limites()
codigos = [alice.post('/clubs/17701/wars/17730/message', json={
    'content': 'a' * 401}).status_code for _ in range(31)]
check(codigos[:30] == [400] * 30 and codigos[30] == 429,
      'chat da guerra: 30 passam, a 31a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
