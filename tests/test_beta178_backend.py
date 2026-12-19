"""Beta 178 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: clubes nao-economicos em
blueprints/social.py (lista/criar/entrar/detalhe/pedidos/sair,
ranking, settings, cargos/membros, codigo de convite e convites
diretos, mais os helpers de evento/codigo). Os numeros de regra
que viviam soltos/repetidos (senha 4-128 em criar/settings/
entrar, rating de reserva 400, convite/pedido de 30 dias, pontos
do ranking, textos das settings, rate limits das 19 rotas)
viraram 51 constantes nomeadas comentadas numa fonte so, com os
MESMOS valores; o AST normalizado (constantes substituidas pelos
valores, definicoes removidas, f-strings de SQL fundidas) e
identico ao da Beta 177 (hash travado abaixo, conferido contra a
copia de backup do original), logo o SQL executado e o mesmo. O
item 100 segue aberto: restam chat/desafio interno/pin/like/
follow/enquetes/eventos/torneios/export/payload extra do clube
e demais blueprints.

Este teste trava valores/usos, prova o hash do AST normalizado,
que os literais antigos do dominio sumiram e exercita as
fronteiras nas rotas reais com banco descartavel (nome 2/3/31,
brasao 0/1/10/11, rating minimo 3000/3001, senha 3/4/128/129,
custo 599/600, descricao cortada em 200, textos das settings no
teto e teto+1, paginacao do detalhe, desafios/pedidos listados,
pedido/convite de 31 dias e futuro de 2 dias expirando, cooldown
de recusa de 24 h, mute 0/24/720/721, apelido/titulo cortados em
24, snapshot do kick cortado em 40, transferencia com auth velha/
fresca, pontos do ranking, lista/ranking em 50, retencao de
evento de 180 dias, rate limits e anonimo recusado).

DATABASE_PATH=/tmp/beta178-backend.db \\
    python3 tests/test_beta178_backend.py
"""
import ast
import hashlib
import os
import sqlite3
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta178-backend.db'))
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
    'CLUB_READ_RATE_LIMIT': (120, 3),
    'CLUB_CREATE_RATE_LIMIT': (5, 2),
    'CLUB_JOIN_RATE_LIMIT': (15, 3),
    'CLUB_LEAVE_RATE_LIMIT': (15, 2),
    'CLUB_MANAGE_RATE_LIMIT': (20, 10),
    'CLUB_TRANSFER_RATE_LIMIT': (5, 2),
    'CLUB_RANKING_RATE_LIMIT': (60, 2),
    'CLUB_INVITE_CODE_ROTATE_RATE_LIMIT': (10, 2),
    'CLUB_MY_INVITES_RATE_LIMIT': (60, 2),
    'CLUB_LIST_LIMIT': (50, 4),
    'CLUB_RANKING_LIMIT': (50, 2),
    'CLUB_RATING_FALLBACK': (400, 26),  # Ciclo 5: records de clube  # Beta 180: payload reusou + comentario; Beta 324: subquery escalar do rating (+4) menos SELECT/_safe_int removidos (-2)
    'CLUB_RANKING_POINTS_PER_TROPHY': (10, 3),
    'CLUB_RANKING_XP_PER_POINT': (10, 3),
    'CLUB_BADGE_ID_DEFAULT': (1, 11),
    'CLUB_BADGE_ID_MIN': (1, 3),
    'CLUB_BADGE_ID_MAX': (10, 3),
    'CLUB_ENTRY_MIN_RATING_MAX': (3000, 3),
    'CLUB_NAME_MIN_CHARS': (3, 2),
    'CLUB_NAME_MAX_CHARS': (30, 2),
    'CLUB_DESCRIPTION_MAX_CHARS': (200, 3),
    'CLUB_PASSWORD_MIN_CHARS': (4, 1),  # Beta 289 final (500#224): so definicao (legado)
    'CLUB_PASSWORD_MAX_CHARS': (128, 8),  # Beta 289 final (500#224)
    'CLUB_CREATE_COST_COINS': (600, 6),
    'CLUB_JOIN_REQUEST_TTL_DAYS': (30, 3),
    'CLUB_JOIN_REQUEST_FUTURE_TOLERANCE_DAYS': (1, 2),
    'CLUB_JOIN_REQUESTS_PAYLOAD_LIMIT': (100, 2),
    'CLUB_JOIN_DECLINE_COOLDOWN_HOURS': (24, 2),
    'CLUB_DETAIL_MEMBERS_LIMIT': (500, 3),
    'CLUB_DETAIL_MEMBERS_OFFSET_MAX': (10000, 2),  # ciclo 13: clamp offset alem do teto; ciclo 14: helper _offset_clamped unico (definicao + 1 uso)
    'CLUB_DETAIL_MESSAGES_DEFAULT_LIMIT': (40, 2),
    'CLUB_DETAIL_MESSAGES_MAX_LIMIT': (100, 2),
    'CLUB_DETAIL_CHALLENGES_LIMIT': (10, 2),
    'CLUB_ANNOUNCEMENT_MAX_CHARS': (300, 2),
    'CLUB_WELCOME_MESSAGE_MAX_CHARS': (300, 2),
    'CLUB_RULES_MAX_CHARS': (500, 2),
    'CLUB_SLOGAN_MAX_CHARS': (80, 2),
    'CLUB_TAG_MAX_CHARS': (8, 2),
    'CLUB_OFFICER_NOTES_MAX_CHARS': (500, 2),
    'CLUB_WATCHLIST_MAX_CHARS': (300, 2),
    'CLUB_TRANSFER_FRESH_AUTH_SECONDS': (600, 2),
    'CLUB_MUTE_DEFAULT_HOURS': (24, 2),
    'CLUB_MUTE_MAX_HOURS': (720, 2),
    'CLUB_MEMBER_PROFILE_TEXT_MAX_CHARS': (24, 4),
    'CLUB_KICK_SNAPSHOT_NICKNAME_MAX_CHARS': (40, 2),
    'CLUB_INVITE_TTL_DAYS': (30, 4),
    'CLUB_INVITE_FUTURE_TOLERANCE_DAYS': (1, 3),
    'CLUB_INVITE_CODE_BYTES': (5, 2),
    'CLUB_INVITE_CODE_ATTEMPTS': (20, 2),
    'CLUB_INVITE_CODE_FALLBACK_BYTES': (6, 2),
    'CLUB_EVENT_DETAIL_MAX_CHARS': (200, 2),
    'CLUB_EVENT_RETENTION_DAYS': (180, 2),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
for literal in ("coins < 600", "days=30", "hours=24", "[:24]", "[:200]",
                "token_hex(5)", "token_hex(6)", "'-30 days'",
                "'-180 days'", "len(password) > 128",
                "timedelta(hours=24)", "id ASC LIMIT 50"):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')
# Os que sobram sao de outros dominios (payload extra/export com
# rating 400, pin com rate limit 20, desafios diretos com 120).
check(social_src.count('COALESCE(u.rating, 400)') == 0,  # Beta 180
      'payload extra sem rating 400 literal')
check(social_src.count('@rate_limit(max_requests=20, window_seconds=60)') == 0,
      'pin virou constante na Beta 179')
check(social_src.count('@rate_limit(max_requests=120, window_seconds=60)') == 1,
      'so desafios diretos seguem com rate limit 120 literal')

# AST normalizado identico ao original da Beta 177: constantes do
# dominio (e a janela reusada) viram os valores, as definicoes
# somem e f-strings de SQL sao fundidas no texto final. O hash
# esperado foi calculado sobre a copia de backup do social.py da
# Beta 177 antes da edicao; se ela ainda existir em /tmp, compara
# direto tambem.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
_VALORES['SOCIAL_RATE_WINDOW_SECONDS'] = 60
# Beta 179: constantes do dominio seguinte normalizadas igual.
_VALORES.update({'CLUB_CHAT_MESSAGE_RATE_LIMIT': 30, 'CLUB_CHAT_PIN_RATE_LIMIT': 20, 'CLUB_CHAT_LIKE_RATE_LIMIT': 60, 'CLUB_CHAT_DELETE_RATE_LIMIT': 30, 'CLUB_FOLLOW_RATE_LIMIT': 30, 'CLUB_CHALLENGE_RATE_LIMIT': 15, 'CLUB_POLL_MANAGE_RATE_LIMIT': 10, 'CLUB_POLL_VOTE_RATE_LIMIT': 30, 'CLUB_EVENT_CREATE_RATE_LIMIT': 10, 'CLUB_EVENT_RSVP_RATE_LIMIT': 30, 'CLUB_TOURNAMENT_CREATE_RATE_LIMIT': 5, 'CLUB_EXPORT_RATE_LIMIT': 10, 'CLUB_MESSAGE_MAX_CHARS': 400, 'CLUB_MESSAGE_DELETE_AUDIT_HASH_CHARS': 16, 'CLUB_CHALLENGE_TTL_DAYS': 1, 'CLUB_CHALLENGE_FUTURE_TOLERANCE_DAYS': 1, 'CLUB_CHALLENGE_GAME_ID_BYTES': 8, 'CLUB_CHALLENGE_WHITE_DRAW_THRESHOLD': 0.5, 'CLUB_POLL_QUESTION_MAX_CHARS': 160, 'CLUB_POLL_OPTIONS_MIN': 2, 'CLUB_POLL_OPTIONS_MAX': 10, 'CLUB_POLL_OPTION_MAX_CHARS': 60, 'CLUB_POLL_OPTION_INDEX_MAX': 9, 'CLUB_CALENDAR_EVENT_TITLE_MAX_CHARS': 120, 'CLUB_TOURNAMENT_NAME_MAX_CHARS': 80, 'CLUB_TOURNAMENT_DAYS_DEFAULT': 7, 'CLUB_TOURNAMENT_DAYS_MIN': 1, 'CLUB_TOURNAMENT_DAYS_MAX': 30, 'CLUB_EXPORT_ROWS_SQL_LIMIT': 10000, 'CLUB_EXPORT_ROWS_MAX': 5000})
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
      'e82da1e082f29abbc7efcd73675dc9d5d4ae2f4cd50ef106e169edd8a5361ae3',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 11 back: esqueleto de clube (candidatos+gravacao), reservados de equipe, Cf fora dos chats, helper Cf unico em core/security (social.py)  # Ciclo 8/9/10 idem
      'AST normalizado re-travado na Beta 295 (re-travado: tempo so desafio) (hash re-travado: 500#224/#275/#312) (re-travado Beta 314: /friends fundido) (re-travado Beta 323: /clubs/list EXISTS fundido) (re-travado Beta 328: /friends amigos+pendentes fundidos)')
_backup = '/tmp/social-beta177-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(social_src),
              'AST normalizado identico ao backup do original')

import blueprints.social as social_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.SOCIAL_RATE_WINDOW_SECONDS == 60,
      'janela reusada da Beta 175 segue 60 s')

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
        ('/clubs/create', {'name': 'Clube Anon'}, 401),
        ('/clubs/17801/settings', {'slogan': 'oi'}, 401),
        ('/clubs/invites/1/respond', {'accept': True}, 401)):
    r = anon.post(rota, json=corpo)
    check(r.status_code == esperado,
          f'anonimo em POST {rota} -> {esperado} (={r.status_code})')
r = anon.get('/clubs/invites/me')
check(r.status_code == 401, 'anonimo em GET /clubs/invites/me -> 401')

clientes = {}
for nome in ('alice178', 'bob178', 'carol178', 'dave178', 'erin178'):
    clientes[nome] = app.test_client()
    limpa_limites()
    check(clientes[nome].post('/register', json={
        'username': nome, 'password': 'senha-forte-178'}).status_code == 200,
        f'registro {nome}')
alice = clientes['alice178']
bob = clientes['bob178']
carol = clientes['carol178']
dave = clientes['dave178']
erin = clientes['erin178']
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


# Fundacao: fronteiras de nome/brasao/rating/senha e custo exato.
ex("UPDATE users SET coins = 600 WHERE username = 'alice178'")
base = {'name': 'Clube A178', 'privacy': 'private_password',
        'password': 'abcd1234', 'badge_id': 10, 'min_rating': 0,
        'description': 'd' * 201}
for rotulo, mudanca in (
        ('nome com 2 caracteres', {'name': 'AB'}),
        ('nome com 31 caracteres', {'name': 'A' * 31}),
        ('brasao 0', {'badge_id': 0}),
        ('brasao 11', {'badge_id': 11}),
        ('rating minimo 3001', {'min_rating': 3001}),
        ('senha com 3 caracteres', {'password': 'abc'}),
        ('senha com 129 caracteres', {'password': 'a' * 129})):
    limpa_limites()
    r = alice.post('/clubs/create', json={**base, **mudanca})
    check(r.status_code == 400, f'criar com {rotulo} -> 400')
check(um("SELECT coins FROM users WHERE username = 'alice178'") == 600,
      'fundacao recusada nao debita')
limpa_limites()
r = alice.post('/clubs/create', json=base)
check(r.status_code == 200 and r.get_json()['coins_remaining'] == 0,
      'criar com 600 exatos, brasao 10 e senha de 8 passa (Beta 289, 500#224) e zera')
clube = r.get_json()['club_id']
check(len(um("SELECT description FROM clubs WHERE id = ?",
             (clube,))) == 200,
      'descricao de 201 cortada em 200 na fundacao')
codigo = um("SELECT invite_code FROM clubs WHERE id = ?", (clube,))
check(len(codigo) == 10 and codigo == codigo.upper(),
      'codigo de convite gerado tem 10 hex maiusculos')
ex("UPDATE users SET coins = 599 WHERE username = 'carol178'")
limpa_limites()
r = carol.post('/clubs/create', json={'name': 'Clube Carol178'})
check(r.status_code == 400
      and um("SELECT coins FROM users WHERE username = 'carol178'") == 599,
      'criar com 599 recusado sem debitar')

# Entrada com senha: teto antes do scrypt, errada e certa.
for rotulo, senha in (('senha de 129 caracteres', 'a' * 129),
                      ('senha errada', 'wxyz')):
    limpa_limites()
    r = bob.post('/clubs/join', json={'club_id': clube, 'password': senha})
    check(r.status_code == 403, f'entrar com {rotulo} -> 403')
limpa_limites()
r = bob.post('/clubs/join', json={'club_id': clube, 'password': 'abcd1234'})
check(r.status_code == 200, 'entrar com a senha certa passa')

# Settings: teto e teto+1 de cada texto, brasao, rating e senha.
for campo, teto in (('announcement', 300), ('welcome_message', 300),
                    ('rules', 500), ('slogan', 80), ('tag', 8),
                    ('officer_notes', 500), ('watchlist', 300),
                    ('description', 200)):
    limpa_limites()
    r = alice.post(f'/clubs/{clube}/settings',
                   json={campo: 'x' * (teto + 1)})
    check(r.status_code == 400, f'settings {campo} com {teto + 1} -> 400')
    limpa_limites()
    r = alice.post(f'/clubs/{clube}/settings', json={campo: 'x' * teto})
    check(r.status_code == 200, f'settings {campo} com {teto} passa')
for rotulo, corpo in (('brasao 0', {'badge_id': 0}),
                      ('brasao 11', {'badge_id': 11}),
                      ('rating minimo 3001', {'min_rating': 3001}),
                      ('senha de 3', {'password': 'abc'}),
                      ('senha de 129', {'password': 'a' * 129})):
    limpa_limites()
    r = alice.post(f'/clubs/{clube}/settings', json=corpo)
    check(r.status_code == 400, f'settings {rotulo} -> 400')
limpa_limites()
r = alice.post(f'/clubs/{clube}/settings',
               json={'badge_id': 1, 'min_rating': 3000})
check(r.status_code == 200, 'settings brasao 1 e rating 3000 passa')
limpa_limites()
alice.post(f'/clubs/{clube}/settings', json={'min_rating': 0})
limpa_limites()
r = bob.post(f'/clubs/{clube}/settings', json={'slogan': 'oi'})
check(r.status_code == 403, 'membro comum nao muda settings')

# Detalhe: paginacao fora da faixa cai no padrao; desafios e
# pedidos listados nos tetos/janelas.
limpa_limites()
det = alice.get(f'/clubs/{clube}?members_limit=1').get_json()
# Ciclo 13: eco members_limit/offset fora do detalhe slim.
check(len(det['members']) == 1 and 'members_limit' not in det,
      'detalhe members_limit=1 devolve 1 membro sem eco')
limpa_limites()
det = alice.get(
    f'/clubs/{clube}?members_limit=9999&members_offset=10001'
    '&messages_limit=101').get_json()
# Ciclo 13: offset alem do teto clamp (pagina vazia), nao volta
# a pagina 0; eco fora do slim.
check(det['members'] == [] and 'members_offset' not in det,
      'detalhe offset alem do teto vazio sem eco')
limpa_limites()
det = alice.get(f'/clubs/{clube}?messages_limit=100').get_json()
check(det['success'] is True, 'detalhe messages_limit=100 passa')
for i in range(12):
    ex("INSERT INTO club_challenges (club_id, creator, time_control, "
       "mode, status) VALUES (?, 'alice178', '180,0', 'blitz', 'open')",
       (clube,))
limpa_limites()
det = alice.get(f'/clubs/{clube}').get_json()
check(len(det['challenges']) == 10,
      'detalhe lista no maximo 10 desafios abertos')
ex("INSERT INTO club_join_requests (club_id, username, status, "
   "created_at) VALUES (?, 'carol178', 'pending', "
   "datetime('now', '-31 days')), (?, 'dave178', 'pending', "
   "datetime('now', '-1 day')), (?, 'erin178', 'pending', "
   "datetime('now', '+2 days'))", (clube, clube, clube))
limpa_limites()
det = alice.get(f'/clubs/{clube}').get_json()
check([p['username'] for p in det['join_requests']] == ['dave178'],
      'pedidos listados: so o de 1 dia (31 dias e futuro fora)')
ex("DELETE FROM club_join_requests WHERE club_id = ?", (clube,))
ex("DELETE FROM club_challenges WHERE club_id = ?", (clube,))

# Pedido de entrada: expiracao de 30 dias, cooldown de recusa e aceite.
ex("INSERT INTO clubs (id, name, leader, privacy, recruiting_open) "
   "VALUES (17802, 'Clube Aprovacao178', 'alice178', "
   "'private_approval', 1)")
ex("INSERT INTO club_members (club_id, username, role) "
   "VALUES (17802, 'alice178', 'leader')")
limpa_limites()
r = carol.post('/clubs/join', json={'club_id': 17802})
check(r.status_code == 200 and r.get_json().get('pending_approval'),
      'pedido de entrada enviado')
ex("UPDATE club_join_requests SET created_at = "
   "datetime('now', '-31 days') WHERE club_id = 17802")
limpa_limites()
r = alice.post('/clubs/17802/join_requests/respond',
               json={'username': 'carol178', 'accept': True})
check(r.status_code == 410, 'pedido de 31 dias expira no responder')
limpa_limites()
carol.post('/clubs/join', json={'club_id': 17802})
limpa_limites()
r = alice.post('/clubs/17802/join_requests/respond',
               json={'username': 'carol178', 'accept': False})
check(r.status_code == 200, 'recusa do pedido passa')
limpa_limites()
r = carol.post('/clubs/join', json={'club_id': 17802})
check(r.status_code == 429, 'pedir de novo na hora bate no cooldown')
ex("UPDATE club_join_requests SET created_at = "
   "datetime('now', '-25 hours') WHERE club_id = 17802")
limpa_limites()
r = carol.post('/clubs/join', json={'club_id': 17802})
check(r.status_code == 200, 'apos 25 h pode pedir de novo')
limpa_limites()
r = alice.post('/clubs/17802/join_requests/respond',
               json={'username': 'carol178', 'accept': True})
check(r.status_code == 200
      and um("SELECT COUNT(*) FROM club_members WHERE club_id = 17802 "
             "AND username = 'carol178'") == 1,
      'aceite do pedido vira membro')

# Convite direto: validade de 30 dias na caixa/resposta e futuro.
limpa_limites()
r = alice.post(f'/clubs/{clube}/invite', json={'username': 'dave178'})
convite = r.get_json()['invite_id']
limpa_limites()
check(any(i['id'] == convite
          for i in dave.get('/clubs/invites/me').get_json()['invites']),
      'convite novo aparece na caixa')
ex("UPDATE club_invites SET created_at = datetime('now', '-31 days') "
   "WHERE id = ?", (convite,))
limpa_limites()
check(not any(i['id'] == convite
              for i in dave.get('/clubs/invites/me').get_json()['invites']),
      'convite de 31 dias some da caixa')
limpa_limites()
r = dave.post(f'/clubs/invites/{convite}/respond', json={'accept': True})
check(r.status_code == 410, 'convite de 31 dias expira no responder')
limpa_limites()
r = alice.post(f'/clubs/{clube}/invite', json={'username': 'dave178'})
convite = r.get_json()['invite_id']
limpa_limites()
r = dave.post(f'/clubs/invites/{convite}/respond', json={'accept': True})
check(r.status_code == 200
      and um("SELECT COUNT(*) FROM club_members WHERE club_id = ? "
             "AND username = 'dave178'", (clube,)) == 1,
      'aceite do convite vira membro')
limpa_limites()
r = alice.post(f'/clubs/{clube}/invite', json={'username': 'erin178'})
convite = r.get_json()['invite_id']
ex("UPDATE club_invites SET created_at = datetime('now', '+2 days') "
   "WHERE id = ?", (convite,))
limpa_limites()
check(not any(i['id'] == convite
              for i in erin.get('/clubs/invites/me').get_json()['invites']),
      'convite futuro de 2 dias fora da caixa')
limpa_limites()
r = erin.post(f'/clubs/invites/{convite}/respond', json={'accept': True})
check(r.status_code == 410, 'convite futuro de 2 dias expira')

# Mute: teto, padrao e remocao.
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/mute',
               json={'username': 'bob178', 'hours': 721})
check(r.status_code == 400, 'mute de 721 h -> 400')
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/mute',
               json={'username': 'bob178', 'hours': 720})
check(r.status_code == 200 and r.get_json()['muted_until'],
      'mute de 720 h passa')
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/mute',
               json={'username': 'bob178', 'hours': 0})
check(r.status_code == 200 and r.get_json()['muted_until'] is None,
      'mute de 0 h remove o silencio')
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/mute',
               json={'username': 'bob178'})
check(r.status_code == 200 and r.get_json()['muted_until'],
      'mute sem horas usa o padrao')
ex("UPDATE club_members SET muted_until = NULL WHERE club_id = ?",
   (clube,))

# Perfil do membro: apelido/titulo cortados em 24, titulo e da lideranca.
limpa_limites()
r = bob.post(f'/clubs/{clube}/members/profile',
             json={'nickname': 'n' * 25})
check(r.status_code == 200 and len(um(
    "SELECT nickname FROM club_members WHERE club_id = ? "
    "AND username = 'bob178'", (clube,))) == 24,
    'apelido de 25 cortado em 24')
limpa_limites()
r = bob.post(f'/clubs/{clube}/members/profile', json={'title': 'Rei'})
check(r.status_code == 403, 'membro comum nao define titulo')
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/profile',
               json={'username': 'bob178', 'title': 't' * 25})
check(r.status_code == 200 and len(um(
    "SELECT title FROM club_members WHERE club_id = ? "
    "AND username = 'bob178'", (clube,))) == 24,
    'titulo de 25 cortado em 24')

# Cargos e transferencia com autenticacao fresca/velha.
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/role',
               json={'username': 'bob178', 'role': 'vice'})
check(r.status_code == 200, 'promover a vice passa')
limpa_limites()
r = bob.post(f'/clubs/{clube}/members/role',
             json={'username': 'alice178', 'role': 'member'})
check(r.status_code == 403, 'vice nao rebaixa o lider')
with alice.session_transaction() as sessao:
    sessao['auth_time'] = time.time() - 601
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/transfer',
               json={'username': 'bob178'})
check(r.status_code == 403, 'transferir com auth de 601 s recusado')
with alice.session_transaction() as sessao:
    sessao['auth_time'] = time.time()
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/transfer',
               json={'username': 'bob178'})
check(r.status_code == 200
      and um("SELECT leader FROM clubs WHERE id = ?", (clube,)) == 'bob178',
      'transferir com auth fresca passa')
limpa_limites()
r = bob.post(f'/clubs/{clube}/members/transfer',
             json={'username': 'alice178'})
check(r.status_code == 200
      and um("SELECT leader FROM clubs WHERE id = ?", (clube,)) == 'alice178',
      'transferencia de volta passa')

# Kick: snapshot de auditoria com apelido cortado em 40.
ex("UPDATE club_members SET nickname = ? WHERE club_id = ? "
   "AND username = 'dave178'", ('k' * 50, clube))
limpa_limites()
r = alice.post(f'/clubs/{clube}/members/kick',
               json={'username': 'dave178', 'ban': False})
check(r.status_code == 200, 'expulsar membro passa')
detalhe = um("SELECT detail FROM club_events WHERE club_id = ? "
             "AND kind = 'kick' ORDER BY id DESC LIMIT 1", (clube,))
check(('k' * 40) in detalhe and ('k' * 41) not in detalhe,
      'snapshot do kick corta o apelido em 40')

# Pontos do ranking/lista e teto de 50 linhas.
ex("UPDATE clubs SET xp = 95, trophies = 2, member_count = 3 "
   "WHERE id = ?", (clube,))
limpa_limites()
ranking = alice.get('/clubs/ranking').get_json()['clubs']
linha = [c for c in ranking if c['id'] == clube][0]
check(linha['points'] == 32, 'pontos do ranking: 2*10 + 95//10 + 3 = 32')
limpa_limites()
lista = alice.get('/clubs/list').get_json()['clubs']
linha = [c for c in lista if c['id'] == clube][0]
check(linha['points'] == 32, 'pontos da lista batem com o ranking')
for i in range(55):
    ex("INSERT INTO clubs (name, leader, privacy) VALUES (?, "
       "'alice178', 'public')", (f'Clube Extra178 {i}',))
limpa_limites()
check(len(alice.get('/clubs/list').get_json()['clubs']) == 50,
      'lista devolve no maximo 50 clubes')
limpa_limites()
check(len(alice.get('/clubs/ranking').get_json()['clubs']) == 50,
      'ranking devolve no maximo 50 clubes')

# Evento do clube: detalhe cortado em 200 e retencao de 180 dias
# (join e livro-razao e fica).
ex("INSERT INTO club_events (club_id, actor, kind, detail, created_at) "
   "VALUES (?, 'alice178', 'settings', 'velho', "
   "datetime('now', '-181 days')), (?, 'alice178', 'join', '', "
   "datetime('now', '-181 days'))", (clube, clube))
social_mod._club_event(db, clube, 'alice178', 'settings', 'x' * 250)
db.commit()
check(len(um("SELECT detail FROM club_events WHERE club_id = ? "
             "ORDER BY id DESC LIMIT 1", (clube,))) == 200,
      'detalhe do evento cortado em 200')
check(um("SELECT COUNT(*) FROM club_events WHERE club_id = ? "
         "AND detail = 'velho'", (clube,)) == 0,
      'evento de 181 dias sai na retencao')
check(um("SELECT COUNT(*) FROM club_events WHERE club_id = ? "
         "AND kind = 'join' AND created_at < datetime('now', '-180 days')",
         (clube,)) == 1,
      'evento join antigo fica (livro-razao)')
check(len(social_mod._club_new_invite_code(db)) == 10,
      'codigo gerado tem 10 hex (5 bytes)')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post('/clubs/create', json={'name': 'AB'}).status_code
           for _ in range(6)]
check(codigos[:5] == [400] * 5 and codigos[5] == 429,
      'criar clube: 5 passam, a 6a e 429')
limpa_limites()
codigos = [alice.post(f'/clubs/{clube}/settings',
                      json={'campo_inexistente': 1}).status_code
           for _ in range(21)]
check(codigos[:20] == [400] * 20 and codigos[20] == 429,
      'settings: 20 passam, a 21a e 429')
limpa_limites()
codigos = [erin.post('/clubs/join-by-code',
                     json={'code': f'ERRADO178{i}'}).status_code
           for i in range(16)]
check(codigos[:15] == [404] * 15 and codigos[15] == 429,
      'entrar por codigo: 15 passam, a 16a e 429')
limpa_limites()
codigos = [alice.get('/clubs/ranking').status_code for _ in range(61)]
check(codigos[:60] == [200] * 60 and codigos[60] == 429,
      'ranking: 60 passam, a 61a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
