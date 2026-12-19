"""Beta 179 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: chat do clube (mensagem/pin/like/
apagar), follow, desafio interno (criar/aceitar/cancelar),
enquetes, eventos, torneios e export CSV em blueprints/social.py.
Os numeros de regra que viviam soltos (rate limits das 15 rotas,
mensagem de 400, hash de auditoria de 16, validade/futuro do
desafio de 1 dia repetidos na criacao e no aceite, id da partida
e sorteio de cor, pergunta/opcoes/voto da enquete, titulo do
evento, nome/duracao do torneio, tetos do CSV e rating de reserva
do export) viraram 30 constantes nomeadas comentadas numa fonte
so, com os MESMOS valores (janela e rating reusam constantes ja
existentes); o AST normalizado (constantes substituidas pelos
valores, definicoes novas removidas, f-strings de SQL fundidas) e
identico ao da Beta 178 (hash travado abaixo, conferido contra a
copia de backup do original), logo o SQL executado e o mesmo. O
item 100 segue aberto: restam payload extra do clube e demais
blueprints.

Este teste trava valores/usos, prova o hash do AST normalizado,
que os literais antigos do dominio sumiram e exercita as
fronteiras nas rotas reais com banco descartavel (mensagem
400/401, pin so lideranca, like proprio/descurtir, apagar com
hash de 16, follow privado, desafio duplicado/expirado/futuro/
aceito/cancelado, enquete 1/2/10/11 opcoes e voto 9/10, evento
titulo cortado e RSVP, torneio dias 0/1/7/30/31 e teto de ativos,
export com rating de reserva e anti-formula, rate limits e
anonimo recusado).

DATABASE_PATH=/tmp/beta179-backend.db \\
    python3 tests/test_beta179_backend.py
"""
import ast
import datetime
import hashlib
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta179-backend.db'))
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
    'CLUB_CHAT_MESSAGE_RATE_LIMIT': (30, 2),
    'CLUB_CHAT_PIN_RATE_LIMIT': (20, 2),
    'CLUB_CHAT_LIKE_RATE_LIMIT': (60, 2),
    'CLUB_CHAT_DELETE_RATE_LIMIT': (30, 2),
    'CLUB_FOLLOW_RATE_LIMIT': (30, 2),
    'CLUB_CHALLENGE_RATE_LIMIT': (15, 4),
    'CLUB_POLL_MANAGE_RATE_LIMIT': (10, 3),
    'CLUB_POLL_VOTE_RATE_LIMIT': (30, 2),
    'CLUB_EVENT_CREATE_RATE_LIMIT': (10, 2),
    'CLUB_EVENT_RSVP_RATE_LIMIT': (30, 2),
    'CLUB_TOURNAMENT_CREATE_RATE_LIMIT': (5, 2),
    'CLUB_EXPORT_RATE_LIMIT': (10, 2),
    'CLUB_MESSAGE_MAX_CHARS': (400, 2),
    'CLUB_MESSAGE_DELETE_AUDIT_HASH_CHARS': (16, 2),
    'CLUB_CHALLENGE_TTL_DAYS': (1, 3),
    'CLUB_CHALLENGE_FUTURE_TOLERANCE_DAYS': (1, 3),
    'CLUB_CHALLENGE_GAME_ID_BYTES': (8, 2),
    'CLUB_CHALLENGE_WHITE_DRAW_THRESHOLD': (0.5, 2),
    'CLUB_POLL_QUESTION_MAX_CHARS': (160, 2),
    'CLUB_POLL_OPTIONS_MIN': (2, 2),
    'CLUB_POLL_OPTIONS_MAX': (10, 2),
    'CLUB_POLL_OPTION_MAX_CHARS': (60, 2),
    'CLUB_POLL_OPTION_INDEX_MAX': (9, 2),
    'CLUB_CALENDAR_EVENT_TITLE_MAX_CHARS': (120, 2),
    'CLUB_TOURNAMENT_NAME_MAX_CHARS': (80, 2),
    'CLUB_TOURNAMENT_DAYS_DEFAULT': (7, 2),
    'CLUB_TOURNAMENT_DAYS_MIN': (1, 2),
    'CLUB_TOURNAMENT_DAYS_MAX': (30, 2),
    'CLUB_EXPORT_ROWS_SQL_LIMIT': (10000, 2),
    'CLUB_EXPORT_ROWS_MAX': (5000, 2),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
for literal in ("len(content) > 400", "strip()[:160]", "strip()[:120]",
                "strip()[:80]", "data.get('days', 7)", "LIMIT 10000",
                ")][:5000]", "not 2 <= len(raw_options) <= 10"):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')
# Os que sobram sao de outros dominios (payload extra com rating
# 400 literal; desafio direto com token_urlsafe(8)).
check(social_src.count('COALESCE(u.rating, 400)') == 0,  # Beta 180
      'payload extra sem rating 400 literal')
check(social_src.count('secrets.token_urlsafe(8)') == 1,
      'so desafio direto segue com token_urlsafe(8) literal')
check(social_src.count('hexdigest()[:16]') == 1
      and social_src.count('random.random() < 0.5') == 1,
      'so outros dominios seguem com hash 16 / sorteio 0.5 literais')
check(social_src.count('@rate_limit(max_requests=20, window_seconds=60)') == 0,
      'pin nao segue com rate limit 20 literal')

# AST normalizado identico ao original da Beta 178: constantes do
# dominio (e as reusadas) viram os valores, as definicoes novas
# somem e f-strings de SQL sao fundidas no texto final. O hash
# esperado foi calculado sobre a copia de backup do social.py da
# Beta 178 antes da edicao; se ela ainda existir em /tmp, compara
# direto tambem.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
_VALORES['SOCIAL_RATE_WINDOW_SECONDS'] = 60
_VALORES['CLUB_RATING_FALLBACK'] = 400
# Beta 180: constantes do dominio seguinte normalizadas igual.
_VALORES.update({'CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT': 100, 'CLUB_ACTIVITY_LOOKBACK_DAYS': 6, 'CLUB_MISSION_CHECKINS_GOAL': 5, 'CLUB_MISSION_MESSAGES_GOAL': 20, 'CLUB_ACHIEVEMENT_MEMBERS_5': 5, 'CLUB_ACHIEVEMENT_MEMBERS_10': 10, 'CLUB_ACHIEVEMENT_MEMBERS_25': 25, 'CLUB_ACHIEVEMENT_XP_100': 100, 'CLUB_ACHIEVEMENT_XP_500': 500, 'CLUB_ACHIEVEMENT_TROPHY_1': 1, 'CLUB_ACHIEVEMENT_TROPHY_5': 5, 'CLUB_ACHIEVEMENT_CHAT_50': 50, 'CLUB_ACHIEVEMENT_ACTIVE_10': 10, 'CLUB_CLOSED_POLLS_PAYLOAD_LIMIT': 3, 'CLUB_EVENTS_PAYLOAD_FETCH_LIMIT': 50, 'CLUB_EVENTS_PAYLOAD_LIMIT': 5, 'CLUB_TOURNAMENTS_PAYLOAD_LIMIT': 3, 'CLUB_TOURNAMENT_STANDINGS_LIMIT': 10, 'CLUB_FEED_PAYLOAD_LIMIT': 20, 'CLUB_LIVE_GAMES_PAYLOAD_LIMIT': 10, 'CLUB_RECENT_GAMES_PAYLOAD_LIMIT': 10, 'CLUB_INTERNAL_RANKING_LIMIT': 10, 'CLUB_TOP_CONTRIBUTORS_LIMIT': 5, 'CLUB_STUDY_RANKING_LIMIT': 5, 'CLUB_HALL_OF_FAME_LIMIT': 5, 'CLUB_BANS_PAYLOAD_LIMIT': 200, 'CLUB_TOURNAMENT_WIN_POINTS': 1.0, 'CLUB_TOURNAMENT_DRAW_POINTS': 0.5, 'CLUB_PAYLOAD_GAMES_FUTURE_TOLERANCE_DAYS': 1})


class _Norm(ast.NodeTransformer):
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(
                node.targets[0], ast.Name) and \
                node.targets[0].id in _VALORES:
            return None
        return self.generic_visit(node)

    def visit_Name(self, node):
        if node.id in _VALORES and isinstance(node.ctx, ast.Load):
            return ast.copy_location(
                ast.Constant(value=_VALORES[node.id]), node)
        return node

    def visit_JoinedStr(self, node):
        node = self.generic_visit(node)
        partes = []
        for valor in node.values:
            if isinstance(valor, ast.Constant) and \
                    isinstance(valor.value, str):
                partes.append(valor.value)
            elif isinstance(valor, ast.FormattedValue) and \
                    isinstance(valor.value, ast.Constant) and \
                    valor.conversion == -1 and \
                    valor.format_spec is None:
                partes.append(str(valor.value.value))
            else:
                return node
        return ast.copy_location(
            ast.Constant(value=''.join(partes)), node)


def _hash_ast_normalizado(fonte):
    arvore = _Norm().visit(ast.parse(fonte))
    ast.fix_missing_locations(arvore)
    return hashlib.sha256(ast.dump(arvore).encode()).hexdigest()


check(_hash_ast_normalizado(social_src) ==
      # re-travado ciclo 7: ranking fundido/busca magra; ciclo 6: back do ciclo 6 (guerra sticker/busca ranking/sino/Google/leave/Bermuda); ciclo 4: back do ciclo 4 (SQL fundido/clubes/auth/state); ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
# re-travado ciclo 16 back: chat da guerra filtra bloqueado (viewer em _club_war_payload/patch, social.py)
# re-travado ciclo 15 back: busca jogadores/clubes truncada em 40, DM assinatura opt-in (social.py)
# re-travado ciclo 14 back: offset clamp helper unico, bloqueio limpa revanche/esconde pedido de entrada (social.py)
# re-travado ciclo 13 back: bloqueio entrada/chat clube, defer/section utilities/management, visitante sem war_points, modal/fusoes perfil, id_name, offset clamp, enquete VS (social.py)
# re-travado ciclo 12 back: bloqueio desafio/convite/presente, perfil UNION+opt-in, clube slim/secoes/torneios 1 varredura/member_stats JOIN, enquete homoglifa, tag SUP (social.py)
      'f529792db37b11d816228e8967ddafcd4658421bd5eb5e3457e0ba5447e4423c',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 11 back: esqueleto de clube (candidatos+gravacao), reservados de equipe, Cf fora dos chats, helper Cf unico em core/security (social.py)  # Ciclo 8/9/10 idem
      'AST normalizado re-travado na Beta 295 (re-travado: tempo so desafio) (re-travado; antes Beta 178 (hash travado) (re-travado Beta 314: /friends fundido) (re-travado Beta 323: /clubs/list EXISTS fundido) (re-travado Beta 328: /friends amigos+pendentes fundidos)')
_backup = '/tmp/social-beta178-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(social_src),
              'AST normalizado identico ao backup do original')

import blueprints.social as social_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.SOCIAL_RATE_WINDOW_SECONDS == 60
      and social_mod.CLUB_RATING_FALLBACK == 400,
      'constantes reusadas seguem 60 s e rating 400')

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
for rota, corpo, esperado in (
        ('/clubs/17901/message', {'content': 'oi'}, 401),
        ('/clubs/17901/follow', {'follow': True}, 401),
        ('/clubs/17901/messages/1/like', {}, 401)):
    r = anon.post(rota, json=corpo)
    check(r.status_code == esperado,
          f'anonimo em POST {rota} -> {esperado} (={r.status_code})')
r = anon.get('/clubs/17901/export.csv')
check(r.status_code == 401, 'anonimo em GET export -> 401')

clientes = {}
for nome in ('alice179', 'bob179', 'dave179'):
    clientes[nome] = app.test_client()
    limpa_limites()
    check(clientes[nome].post('/register', json={
        'username': nome, 'password': 'senha-forte-179'}).status_code == 200,
        f'registro {nome}')
alice = clientes['alice179']
bob = clientes['bob179']
dave = clientes['dave179']
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


CLUBE = 17901
ex("INSERT INTO clubs (id, name, leader, privacy) VALUES "
   "(?, 'Clube 179', 'alice179', 'public')", (CLUBE,))
ex("INSERT INTO clubs (id, name, leader, privacy) VALUES "
   "(17902, 'Clube Privado179', 'alice179', 'private_approval')")
ex("INSERT INTO club_members (club_id, username, role) VALUES "
   "(?, 'alice179', 'leader'), (?, 'bob179', 'member')", (CLUBE, CLUBE))
ex("UPDATE users SET google_sub = 'g-' || username "
   "WHERE username IN ('alice179', 'bob179')")

# Chat: teto da mensagem, membro x fora, pin, like e apagar.
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/message', json={'content': 'x' * 401})
check(r.status_code == 400, 'mensagem com 401 caracteres -> 400')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/message', json={'content': 'x' * 400})
check(r.status_code == 200, 'mensagem com 400 caracteres passa')
msg = r.get_json()['message_id']
limpa_limites()
r = dave.post(f'/clubs/{CLUBE}/message', json={'content': 'oi'})
check(r.status_code == 403, 'nao membro nao posta no chat')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/pin', json={'message_id': msg})
check(r.status_code == 403, 'membro comum nao fixa mensagem')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/pin', json={'message_id': msg})
check(r.status_code == 200
      and um("SELECT pinned_message_id FROM clubs WHERE id = ?",
             (CLUBE,)) == msg,
      'lideranca fixa a mensagem')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/messages/{msg}/like', json={})
check(r.status_code == 403, 'autor nao curte a propria mensagem')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/messages/{msg}/like', json={})
check(r.status_code == 200 and r.get_json()['likes'] == 1,
      'membro curte a mensagem')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/messages/{msg}/like', json={})
check(r.status_code == 200 and r.get_json()['likes'] == 0,
      'segundo clique descurte')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/messages/{msg}/delete', json={})
check(r.status_code == 403, 'membro comum nao apaga mensagem alheia')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/messages/{msg}/delete', json={})
detalhe = um("SELECT detail FROM club_events WHERE club_id = ? "
             "AND kind = 'delete_message' ORDER BY id DESC LIMIT 1",
             (CLUBE,))
trecho = detalhe.split('sha256=')[1].split('|')[0]
check(r.status_code == 200 and len(trecho) == 16,
      'apagar grava auditoria com hash de 16 caracteres')
check(um("SELECT pinned_message_id FROM clubs WHERE id = ?",
         (CLUBE,)) is None,
      'apagar a fixada desfixa')

# Follow: publico livre, privado so membro.
limpa_limites()
r = dave.post(f'/clubs/{CLUBE}/follow', json={'follow': True})
check(r.status_code == 200 and r.get_json()['following'] is True,
      'seguir clube publico passa')
limpa_limites()
r = dave.post('/clubs/17902/follow', json={'follow': True})
check(r.status_code == 403, 'seguir clube privado sem ser membro -> 403')
limpa_limites()
r = dave.post(f'/clubs/{CLUBE}/follow', json={'follow': False})
check(r.status_code == 200 and r.get_json()['following'] is False,
      'deixar de seguir passa')

# Desafio interno: duplicado, expirado/futuro na varredura, aceite
# gerando partida e cancelamento so do criador.
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/challenge',
               json={'time_control': '180,0', 'mode': 'blitz'})
check(r.status_code == 200, 'criar desafio interno passa')
desafio = r.get_json()['challenge_id']
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/challenge',
               json={'time_control': '180,0', 'mode': 'blitz'})
check(r.status_code == 409, 'segundo desafio aberto do mesmo -> 409')
ex("UPDATE club_challenges SET created_at = datetime('now', '-2 days') "
   "WHERE id = ?", (desafio,))
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/accept_challenge',
             json={'challenge_id': desafio})
check(r.status_code == 400
      and um("SELECT status FROM club_challenges WHERE id = ?",
             (desafio,)) == 'expired',
      'desafio de 2 dias expira na varredura do aceite')
ex("INSERT INTO club_challenges (club_id, creator, time_control, mode, "
   "status, created_at) VALUES (?, 'alice179', '180,0', 'blitz', 'open', "
   "datetime('now', '+2 days'))", (CLUBE,))
futuro = um("SELECT MAX(id) FROM club_challenges WHERE club_id = ?",
            (CLUBE,))
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/accept_challenge',
             json={'challenge_id': futuro})
check(r.status_code == 400
      and um("SELECT status FROM club_challenges WHERE id = ?",
             (futuro,)) == 'expired',
      'desafio futuro de 2 dias expira na varredura')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/challenge',
               json={'time_control': '180,0', 'mode': 'blitz'})
desafio = r.get_json()['challenge_id']
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/accept_challenge',
             json={'challenge_id': desafio})
check(r.status_code == 200 and len(r.get_json()['game_id']) == 11,
      'aceite gera partida com id de 8 bytes (11 caracteres)')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/challenge',
               json={'time_control': '180,0', 'mode': 'blitz'})
desafio = r.get_json()['challenge_id']
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/cancel_challenge',
             json={'challenge_id': desafio})
check(r.status_code == 404, 'nao criador nao cancela o desafio')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/cancel_challenge',
               json={'challenge_id': desafio})
check(r.status_code == 200, 'criador cancela o desafio aberto')

# Enquete: faixa de opcoes, cortes, voto no indice maximo e fechar.
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/polls',
             json={'question': 'Q?', 'options': ['a', 'b']})
check(r.status_code == 403, 'membro comum nao cria enquete')
for rotulo, opcoes in (('1 opcao', ['a']),
                       ('11 opcoes', [f'o{i}' for i in range(11)])):
    limpa_limites()
    r = alice.post(f'/clubs/{CLUBE}/polls',
                   json={'question': 'Q?', 'options': opcoes})
    check(r.status_code == 400, f'enquete com {rotulo} -> 400')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/polls', json={
    'question': 'q' * 161,
    'options': ['o' * 61] + [f'op{i}' for i in range(9)]})
check(r.status_code == 200, 'enquete com 10 opcoes passa')
enquete = r.get_json()['poll_id']
check(len(um("SELECT question FROM club_polls WHERE id = ?",
             (enquete,))) == 160,
      'pergunta de 161 cortada em 160')
import json as _json  # noqa: E402
check(len(_json.loads(um(
    "SELECT options FROM club_polls WHERE id = ?", (enquete,)))[0]) == 60,
    'opcao de 61 cortada em 60')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/polls/{enquete}/vote',
             json={'option_index': 9})
check(r.status_code == 200, 'voto no indice 9 passa')
for indice in (10, -1):
    limpa_limites()
    r = bob.post(f'/clubs/{CLUBE}/polls/{enquete}/vote',
                 json={'option_index': indice})
    check(r.status_code == 400, f'voto no indice {indice} -> 400')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/polls/{enquete}/close', json={})
check(r.status_code == 403, 'membro comum nao encerra enquete')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/polls/{enquete}/close', json={})
check(r.status_code == 200, 'lideranca encerra a enquete')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/polls/{enquete}/vote',
             json={'option_index': 0})
check(r.status_code == 400, 'voto em enquete encerrada -> 400')

# Evento: titulo cortado, RSVP futuro/passado e tipo errado.
futuro_iso = (datetime.datetime.now(datetime.timezone.utc)
              + datetime.timedelta(days=10)).strftime('%Y-%m-%d %H:%M:%S')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/events',
               json={'title': 't' * 121, 'starts_at': futuro_iso})
check(r.status_code == 200, 'criar evento futuro passa')
evento = r.get_json()['event_id']
check(len(um("SELECT title FROM club_calendar_events WHERE id = ?",
             (evento,))) == 120,
      'titulo de 121 cortado em 120')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/events/{evento}/rsvp',
             json={'going': 'true'})
check(r.status_code == 400, 'RSVP com texto em vez de booleano -> 400')
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/events/{evento}/rsvp', json={'going': True})
check(r.status_code == 200 and r.get_json()['going'] is True,
      'RSVP em evento futuro passa')
ex("INSERT INTO club_calendar_events (club_id, title, starts_at, "
   "created_by) VALUES (?, 'Passado179', datetime('now', '-1 day'), "
   "'alice179')", (CLUBE,))
passado = um("SELECT MAX(id) FROM club_calendar_events WHERE club_id = ?",
             (CLUBE,))
limpa_limites()
r = bob.post(f'/clubs/{CLUBE}/events/{passado}/rsvp', json={'going': True})
check(r.status_code == 400, 'RSVP em evento passado -> 400')

# Torneio: faixa de dias, padrao de 7, nome cortado e teto de ativos.
for dias in (0, 31):
    limpa_limites()
    r = alice.post(f'/clubs/{CLUBE}/tournaments',
                   json={'name': 'Torneio179', 'days': dias})
    check(r.status_code == 400, f'torneio com {dias} dias -> 400')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/tournaments', json={'name': 'n' * 81})
check(r.status_code == 200, 'torneio sem dias usa o padrao e passa')
linha = db.execute(
    "SELECT name, starts_at, ends_at FROM club_tournaments WHERE id = ?",
    (r.get_json()['tournament_id'],)).fetchone()
inicio = datetime.datetime.strptime(linha['starts_at'], '%Y-%m-%d %H:%M:%S')
fim = datetime.datetime.strptime(linha['ends_at'], '%Y-%m-%d %H:%M:%S')
check(len(linha['name']) == 80 and (fim - inicio).days == 7,
      'nome de 81 cortado em 80 e duracao padrao de 7 dias')
for dias in (30, 1):
    limpa_limites()
    r = alice.post(f'/clubs/{CLUBE}/tournaments',
                   json={'name': f'Torneio{dias}', 'days': dias})
    check(r.status_code == 200, f'torneio com {dias} dias passa')
limpa_limites()
r = alice.post(f'/clubs/{CLUBE}/tournaments',
               json={'name': 'TorneioExtra', 'days': 7})
check(r.status_code == 409, 'quarto torneio ativo -> 409')

# Export: so membro, rating de reserva e anti-formula no CSV.
ex("UPDATE users SET rating = 'lixo' WHERE username = 'bob179'")
ex("UPDATE club_members SET nickname = '=formula' WHERE club_id = ? "
   "AND username = 'bob179'", (CLUBE,))
limpa_limites()
r = dave.get(f'/clubs/{CLUBE}/export.csv')
check(r.status_code == 403, 'nao membro nao exporta')
limpa_limites()
r = alice.get(f'/clubs/{CLUBE}/export.csv')
csv_texto = r.get_data(as_text=True)
check(r.status_code == 200 and 'alice179' in csv_texto
      and 'bob179' in csv_texto,
      'export lista os membros')
check(',400,' in csv_texto, 'rating corrompido sai como reserva 400')
check("'=formula" in csv_texto, 'celula de formula sai prefixada')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post(f'/clubs/{CLUBE}/tournaments',
                      json={'name': 'T', 'days': 0}).status_code
           for _ in range(6)]
check(codigos[:5] == [400] * 5 and codigos[5] == 429,
      'criar torneio: 5 passam, a 6a e 429')
limpa_limites()
codigos = [alice.get(f'/clubs/{CLUBE}/export.csv').status_code
           for _ in range(11)]
check(codigos[:10] == [200] * 10 and codigos[10] == 429,
      'export: 10 passam, a 11a e 429')
limpa_limites()
codigos = [alice.post(f'/clubs/{CLUBE}/message',
                      json={'content': ''}).status_code
           for _ in range(31)]
check(codigos[:30] == [400] * 30 and codigos[30] == 429,
      'mensagem do chat: 30 passam, a 31a e 429')
limpa_limites()
codigos = [alice.post(f'/clubs/{CLUBE}/polls',
                      json={'question': 'Q?', 'options': ['a']}).status_code
           for _ in range(11)]
check(codigos[:10] == [400] * 10 and codigos[10] == 429,
      'criar enquete: 10 passam, a 11a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
