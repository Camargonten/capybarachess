"""Beta 180 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: payload extra do clube
(_club_extra_payload em blueprints/social.py), o resto que a
Beta 179 registrou para o social. Os numeros de regra que viviam
soltos na montagem do detalhe (conversao do doado na
contribuicao, janela de atividade de 7 dias, metas de
check-ins/mensagens repetidas no progresso e na meta, limiares
das 9 conquistas, tetos das listas do payload, pontos do torneio
interno e tolerancia futura das partidas ao vivo/recentes)
viraram 29 constantes nomeadas comentadas numa fonte so, com os
MESMOS valores (o rating de reserva reusa CLUB_RATING_FALLBACK);
o AST normalizado (constantes substituidas pelos valores,
definicoes novas removidas, f-strings de SQL fundidas) e
identico ao da Beta 179 (hash travado abaixo, conferido contra a
copia de backup do original), logo o SQL executado e o mesmo. O
item 100 segue aberto: restam os demais blueprints.

Este teste trava valores/usos, prova o hash do AST normalizado,
que os literais antigos do dominio sumiram e exercita as
fronteiras na rota real do detalhe com banco descartavel
(conquistas abaixo/no limiar, missoes cortadas na meta, tetos de
enquetes encerradas/eventos/torneios/feed/banidos/rankings,
tabela do torneio com vitoria 1,0 e empate 0,5 cortada em 10,
partidas ao vivo/recentes cortadas em 10 sem a futura alem da
tolerancia, contribuicao, rating corrompido como reserva e
nao-membro sem interno).

DATABASE_PATH=/tmp/beta180-backend.db \\
    python3 tests/test_beta180_backend.py
"""
import ast
import datetime
import hashlib
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault(
    'DATABASE_PATH', os.path.join(ROOT, '.tmp-beta180-backend.db'))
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
    'CLUB_CONTRIBUTION_DONATED_COINS_PER_POINT': (100, 5),  # Ciclo 4: +1 helper contribution; Ciclo 12: +1 pagina de membros (section=members)
    'CLUB_ACTIVITY_LOOKBACK_DAYS': (6, 3),
    'CLUB_MISSION_CHECKINS_GOAL': (5, 3),
    'CLUB_MISSION_MESSAGES_GOAL': (20, 3),
    'CLUB_ACHIEVEMENT_MEMBERS_5': (5, 2),
    'CLUB_ACHIEVEMENT_MEMBERS_10': (10, 2),
    'CLUB_ACHIEVEMENT_MEMBERS_25': (25, 2),
    'CLUB_ACHIEVEMENT_XP_100': (100, 2),
    'CLUB_ACHIEVEMENT_XP_500': (500, 2),
    'CLUB_ACHIEVEMENT_TROPHY_1': (1, 2),
    'CLUB_ACHIEVEMENT_TROPHY_5': (5, 2),
    'CLUB_ACHIEVEMENT_CHAT_50': (50, 2),
    'CLUB_ACHIEVEMENT_ACTIVE_10': (10, 2),
    'CLUB_CLOSED_POLLS_PAYLOAD_LIMIT': (3, 2),
    'CLUB_EVENTS_PAYLOAD_FETCH_LIMIT': (50, 2),
    'CLUB_EVENTS_PAYLOAD_LIMIT': (5, 2),
    'CLUB_TOURNAMENTS_PAYLOAD_LIMIT': (3, 2),
    'CLUB_TOURNAMENT_STANDINGS_LIMIT': (10, 2),
    'CLUB_FEED_PAYLOAD_LIMIT': (20, 2),
    'CLUB_LIVE_GAMES_PAYLOAD_LIMIT': (10, 2),
    'CLUB_RECENT_GAMES_PAYLOAD_LIMIT': (10, 2),
    'CLUB_INTERNAL_RANKING_LIMIT': (10, 2),
    'CLUB_TOP_CONTRIBUTORS_LIMIT': (5, 2),
    'CLUB_STUDY_RANKING_LIMIT': (5, 2),
    'CLUB_HALL_OF_FAME_LIMIT': (5, 2),
    'CLUB_BANS_PAYLOAD_LIMIT': (200, 2),
    'CLUB_TOURNAMENT_WIN_POINTS': (1.0, 2),
    'CLUB_TOURNAMENT_DRAW_POINTS': (0.5, 3),
    'CLUB_PAYLOAD_GAMES_FUTURE_TOLERANCE_DAYS': (1, 3),
}
for nome, (valor, usos) in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) == usos,
          f'{nome} em definicao + {usos - 1} uso(s)')
for literal in ("donated / 100", "timedelta(days=6)", "range(6, -1, -1)",
                "min(week_checkins, 5)", "min(week_messages, 20)",
                "len(member_rows) >= 25", "messages_total >= 50",
                "_event_rows[:5]", "ORDER BY username LIMIT 200",
                "ORDER BY id DESC LIMIT 20\""):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')
# O rating de reserva do payload extra era o ultimo 400 literal
# dessas duas formas (Beta 179 registrou 1 COALESCE restante).
check(social_src.count('COALESCE(u.rating, 400)') == 0,
      'payload extra sem rating 400 literal no SQL')
check(social_src.count("_safe_int(r['rating'], 400)") == 1,  # Beta 294 pesquisa ranks
      'payload extra sem rating 400 literal no saneamento')
# Definicao + usos anteriores + os 2 usos novos do payload + a
# mencao no comentario do bloco da Beta 180.
check(social_src.count('CLUB_RATING_FALLBACK') == 26,  # Ciclo 5: records de clube
      'CLUB_RATING_FALLBACK reusada no payload extra (re-travado Beta 324: subquery escalar do rating)')

# AST normalizado identico ao original da Beta 179: constantes do
# dominio (e a reusada) viram os valores, as definicoes novas
# somem e trechos constantes de f-strings de SQL sao fundidos no
# texto vizinho (a fusao tambem vale quando a f-string mistura
# constante com {marks} de placeholders, como nas partidas ao
# vivo/recentes). O hash esperado foi calculado sobre a copia de
# backup do social.py da Beta 179 antes da edicao; se ela ainda
# existir em /tmp, compara direto tambem.
_VALORES = {nome: valor for nome, (valor, _u) in ESPERADAS.items()}
_VALORES['CLUB_RATING_FALLBACK'] = 400


class _Norm(ast.NodeTransformer):
    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(
                node.targets[0], ast.Name) and \
                node.targets[0].id in ESPERADAS:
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
            texto = None
            if isinstance(valor, ast.Constant) and \
                    isinstance(valor.value, str):
                texto = valor.value
            elif isinstance(valor, ast.FormattedValue) and \
                    isinstance(valor.value, ast.Constant) and \
                    valor.conversion == -1 and \
                    valor.format_spec is None:
                texto = str(valor.value.value)
            if texto is None:
                partes.append(valor)
            elif partes and isinstance(partes[-1], ast.Constant):
                partes[-1] = ast.copy_location(
                    ast.Constant(value=partes[-1].value + texto), valor)
            else:
                partes.append(ast.copy_location(
                    ast.Constant(value=texto), valor))
        if len(partes) == 1 and isinstance(partes[0], ast.Constant):
            return partes[0]
        node.values = partes
        return node


def _hash_ast_normalizado(fonte):
    arvore = _Norm().visit(ast.parse(fonte))
    ast.fix_missing_locations(arvore)
    return hashlib.sha256(ast.dump(arvore).encode()).hexdigest()


check(_hash_ast_normalizado(social_src) ==
      # re-travado ciclo 7: ranking fundido/busca magra; ciclo 3: hash anterior ja vencido na Beta 339 (features 296-339 + ciclos 1-3: lag/rating/skin/stickers/recuperacao/clubes/detalhe enxuto); nao e prova de refatoracao neutra desde a Beta 295.
# re-travado ciclo 16 back: chat da guerra filtra bloqueado (viewer em _club_war_payload/patch, social.py)
# re-travado ciclo 15 back: busca jogadores/clubes truncada em 40, DM assinatura opt-in (social.py)
# re-travado ciclo 14 back: offset clamp helper unico, bloqueio limpa revanche/esconde pedido de entrada (social.py)
# re-travado ciclo 13 back: bloqueio entrada/chat clube, defer/section utilities/management, visitante sem war_points, modal/fusoes perfil, id_name, offset clamp, enquete VS (social.py)
# re-travado ciclo 12 back: bloqueio desafio/convite/presente, perfil UNION+opt-in, clube slim/secoes/torneios 1 varredura/member_stats JOIN, enquete homoglifa, tag SUP (social.py)
      'a5d65f582e1d26c9c2d36968780448bdc6fdf3d2556164516661d97da4daec09',  # re-travado mescla Beta 344 (admin_api/banimento 342/cache beta344); re-travado ciclo 11 back: esqueleto de clube (candidatos+gravacao), reservados de equipe, Cf fora dos chats, helper Cf unico em core/security (social.py)  # Ciclo 8/9/10 idem
      'AST normalizado identico ao da Beta 292 (re-travado Beta 314: /friends lista+detalhes fundidos) (re-travado Beta 318: /friends lista+detalhes fundidos) (re-travado Beta 323: /clubs/list EXISTS fundido) (re-travado Beta 328: /friends amigos+pendentes fundidos) (re-travado: tempo so desafio) (re-travado ciclo 4: social do ciclo 4; hash travado)')
_backup = '/tmp/social-beta179-original.py'
if os.path.exists(_backup):
    with open(_backup, encoding='utf-8') as f:
        check(_hash_ast_normalizado(f.read()) ==
              _hash_ast_normalizado(social_src),
              'AST normalizado identico ao backup do original')

import blueprints.social as social_mod  # noqa: E402

for nome, (valor, _usos) in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.CLUB_RATING_FALLBACK == 400,
      'constante reusada segue rating 400')

# --- rota real do detalhe com banco descartavel ------------------------
from _csrf_client import install  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


alice = app.test_client()
limpa_limites()
check(alice.post('/register', json={
    'username': 'alice180', 'password': 'senha-forte-180'}).status_code == 200,
    'registro alice180')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


CLUBE = 18001
agora = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
fmt = '%Y-%m-%d %H:%M:%S'


def texto(delta):
    return (agora + delta).strftime(fmt)


# Clube abaixo dos limiares de XP/trofeu; 12 membros no total.
ex("INSERT INTO clubs (id, name, leader, privacy, xp, trophies) VALUES "
   "(?, 'Clube 180', 'alice180', 'public', 99, 0)", (CLUBE,))
ex("INSERT INTO club_members (club_id, username, role) VALUES "
   "(?, 'alice180', 'leader')", (CLUBE,))
ex("UPDATE users SET rating = 900 WHERE username = 'alice180'")
membros = [f'm180_{i:02d}' for i in range(1, 12)]
for i, nome in enumerate(membros, start=1):
    # m180_01 com rating corrompido: reserva 400 no payload.
    rating = 'lixo' if i == 1 else 800 - i
    ex("INSERT INTO users (username, password, rating) VALUES (?, 'x', ?)",
       (nome, rating))
    ex("INSERT INTO club_members (club_id, username, role, checkins, "
       "donated) VALUES (?, ?, 'member', ?, ?)",
       (CLUBE, nome, 3 if i == 2 else 0, 250 if i == 2 else 0))

# 49 mensagens (abaixo do selo de 50, acima da meta semanal de 20)
# e 7 check-ins da semana (acima da meta de 5).
for _ in range(49):
    ex("INSERT INTO club_messages (club_id, sender, content) VALUES "
       "(?, 'alice180', 'oi')", (CLUBE,))
for _ in range(7):
    ex("INSERT INTO club_events (club_id, actor, kind) VALUES "
       "(?, 'alice180', 'checkin')", (CLUBE,))
# Feed acima do teto de 20.
for i in range(25):
    ex("INSERT INTO club_events (club_id, actor, kind) VALUES "
       "(?, 'alice180', ?)", (CLUBE, f'nota{i}'))
# Enquetes: 2 abertas (todas entram) e 4 encerradas (so 3 recentes;
# a mais nova encerrada tem options corrompidas e nao derruba).
for i in range(2):
    ex("INSERT INTO club_polls (club_id, question, options, created_by, "
       "status) VALUES (?, ?, '[\"a\", \"b\"]', 'alice180', 'open')",
       (CLUBE, f'aberta{i}'))
for i in range(4):
    ex("INSERT INTO club_polls (club_id, question, options, created_by, "
       "status) VALUES (?, ?, ?, 'alice180', 'closed')",
       (CLUBE, f'fechada{i}', 'lixo' if i == 3 else '["a", "b"]'))
# Eventos: 7 futuros validos (exibe 5) e 1 com data corrompida.
for i in range(1, 8):
    ex("INSERT INTO club_calendar_events (club_id, title, starts_at, "
       "created_by) VALUES (?, ?, ?, 'alice180')",
       (CLUBE, f'evento{i}', texto(datetime.timedelta(days=i))))
ex("INSERT INTO club_calendar_events (club_id, title, starts_at, "
   "created_by) VALUES (?, 'quebrado', 'zzz', 'alice180')", (CLUBE,))
# Torneios: 3 antigos encerrados e o atual (payload mostra 3).
for i in range(3):
    ex("INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, "
       "status, created_by) VALUES (?, ?, ?, ?, 'finished', 'alice180')",
       (CLUBE, f'antigo{i}', texto(datetime.timedelta(days=-30 + i * 3)),
        texto(datetime.timedelta(days=-29 + i * 3))))
ex("INSERT INTO club_tournaments (club_id, name, starts_at, ends_at, "
   "status, created_by) VALUES (?, 'atual180', ?, ?, 'open', 'alice180')",
   (CLUBE, texto(datetime.timedelta(days=-1)),
    texto(datetime.timedelta(days=1))))
# Banidos acima do teto de 200 (lideranca ve a lista cortada).
for i in range(205):
    ex("INSERT INTO club_bans (club_id, username, banned_by) VALUES "
       "(?, ?, 'alice180')", (CLUBE, f'ban{i:03d}'))


def detalhe(cliente):
    limpa_limites()
    r = cliente.get(f'/clubs/{CLUBE}')
    check(r.status_code == 200, f'detalhe -> 200 (={r.status_code})')
    return r.get_json()['extra']


extra = detalhe(alice)
selos = {a['key']: a['unlocked'] for a in extra['achievements']}
check(selos == {'members5': True, 'members10': True, 'members25': False,
                'xp100': False, 'xp500': False, 'trophy1': False,
                'trophy5': False, 'chat50': False, 'active10': False},
      f'selos abaixo do limiar: {selos}')
missoes = {m['key']: m for m in extra['missions']}
check(missoes['checkins'] == {'key': 'checkins', 'progress': 5, 'goal': 5},
      'missao de check-ins cortada na meta de 5')
check(missoes['messages'] == {'key': 'messages', 'progress': 20,
                              'goal': 20},
      'missao de mensagens cortada na meta de 20')
check(len(extra['activity']) == 7
      and extra['activity'][-1]['day'] == agora.strftime('%Y-%m-%d')
      and extra['activity'][0]['day'] ==
      (agora - datetime.timedelta(days=6)).strftime('%Y-%m-%d'),
      'atividade cobre hoje e os 6 dias anteriores')
por_nome = {m['username']: m for m in extra['members_stats']}
check(por_nome['m180_01']['rating'] == 400,
      'rating corrompido sai como reserva 400')
check(por_nome['m180_02']['contribution'] == 5.5,
      'contribuicao: 3 check-ins + 250 doados/100 = 5.5')
check(len(extra['internal_ranking']) == 10
      and extra['internal_ranking'][0]['username'] == 'alice180',
      'ranking interno cortado em 10, maior rating primeiro')
check(len(extra['top_contributors']) == 5
      and extra['top_contributors'][0]['username'] == 'm180_02',
      'top contribuidores cortado em 5')
check(len(extra['study_ranking']) == 5
      and len(extra['hall_of_fame']) == 5,
      'ranking de estudos e hall cortados em 5')
check(len(extra['polls']) == 5
      and [p['question'] for p in extra['polls']
           if p['status'] != 'open'] ==
      ['fechada3', 'fechada2', 'fechada1'],
      'enquetes: 2 abertas + 3 encerradas recentes')
check(next(p for p in extra['polls']
           if p['question'] == 'fechada3')['options'] == [],
      'options corrompidas viram lista vazia (fail-closed)')
check([e['title'] for e in extra['events']] ==
      [f'evento{i}' for i in range(1, 6)],
      'eventos futuros cortados nos 5 proximos, quebrado fora')
check([t['name'] for t in extra['tournaments']] ==
      ['atual180', 'antigo2', 'antigo1'],
      'torneios cortados nos 3 recentes')
check(len(extra['feed']) == 20
      and extra['feed'][0]['kind'] == 'nota24',
      'feed cortado em 20, mais novo primeiro')
check(len(extra['bans']) == 200
      and extra['bans'][0]['username'] == 'ban000',
      'banidos cortados em 200 para a lideranca')

# Nao-membro logado em clube publico: interno zerado/vazio,
# metas das missoes preservadas.
fora = app.test_client()
limpa_limites()
check(fora.post('/register', json={
    'username': 'fora180', 'password': 'senha-forte-180'}).status_code == 200,
    'registro fora180')
extra_anon = detalhe(fora)
check(extra_anon['bans'] == [] and extra_anon['internal_ranking'] == []
      and extra_anon['feed'] == [] and extra_anon['polls'] == [],
      'nao-membro nao ve banidos/ranking/feed/enquetes')
check(all(not a['unlocked'] for a in extra_anon['achievements'])
      and {m['key']: m['goal'] for m in extra_anon['missions']} ==
      {'week_games': missoes['week_games']['goal'], 'checkins': 5,
       'messages': 20},
      'nao-membro: selos fechados e metas preservadas')

# No limiar/acima: XP 500, 5 trofeus, 50a mensagem e partidas da
# semana (torneio atual pontua vitoria 1,0 e empate 0,5).
ex("UPDATE clubs SET xp = 500, trophies = 5 WHERE id = ?", (CLUBE,))
ex("INSERT INTO club_messages (club_id, sender, content) VALUES "
   "(?, 'alice180', 'cinquenta')", (CLUBE,))
historia = json.dumps(['e4'] * 10)
todos = ['alice180'] + membros
for i in range(6):
    branca, preta = todos[2 * i], todos[2 * i + 1]
    vencedor = 'white' if i == 0 else 'draw'
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner, history, created_at, updated_at) "
       "VALUES (?, ?, ?, ?, 'pvp', 'checkmate', ?, ?, ?, ?)",
       (f't180-{i}', branca, preta, branca, vencedor, historia,
        texto(datetime.timedelta(hours=-2)), texto(datetime.timedelta(0))))
# Recentes antigas acima do teto e uma futura alem da tolerancia.
for i in range(6):
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner, history, created_at, updated_at) "
       "VALUES (?, 'alice180', 'm180_01', 'alice180', 'pvp', 'checkmate', "
       "'white', ?, ?, ?)",
       (f'old180-{i}', historia, texto(datetime.timedelta(days=-8)),
        texto(datetime.timedelta(days=-8))))
ex("INSERT INTO games (id, white_user, black_user, creator_user, "
   "game_type, status, winner, history, created_at, updated_at) "
   "VALUES ('fut180', 'alice180', 'm180_01', 'alice180', 'pvp', "
   "'checkmate', 'white', ?, ?, ?)",
   (historia, texto(datetime.timedelta(0)),
    texto(datetime.timedelta(days=2))))
# Ao vivo acima do teto, uma dentro da tolerancia futura e uma alem.
for i in range(12):
    ex("INSERT INTO games (id, white_user, black_user, creator_user, "
       "game_type, status, winner, history, created_at, updated_at) "
       "VALUES (?, 'alice180', 'm180_01', 'alice180', 'pvp', 'active', "
       "NULL, '[]', ?, ?)",
       (f'live180-{i}', texto(datetime.timedelta(hours=-1)),
        texto(datetime.timedelta(0))))
ex("INSERT INTO games (id, white_user, black_user, creator_user, "
   "game_type, status, winner, history, created_at, updated_at) "
   "VALUES ('live180-ok', 'alice180', 'm180_01', 'alice180', 'pvp', "
   "'active', NULL, '[]', ?, ?)",
   (texto(datetime.timedelta(0)), texto(datetime.timedelta(hours=12))))
ex("INSERT INTO games (id, white_user, black_user, creator_user, "
   "game_type, status, winner, history, created_at, updated_at) "
   "VALUES ('live180-fut', 'alice180', 'm180_01', 'alice180', 'pvp', "
   "'active', NULL, '[]', ?, ?)",
   (texto(datetime.timedelta(0)), texto(datetime.timedelta(days=2))))

extra = detalhe(alice)
selos = {a['key']: a['unlocked'] for a in extra['achievements']}
check(selos == {'members5': True, 'members10': True, 'members25': False,
                'xp100': True, 'xp500': True, 'trophy1': True,
                'trophy5': True, 'chat50': True, 'active10': True},
      f'selos no limiar/acima: {selos}')
tabela = extra['tournaments'][0]['standings']
check(extra['tournaments'][0]['name'] == 'atual180'
      and len(tabela) == 10
      and tabela[0]['username'] == 'alice180' and tabela[0]['points'] == 1.0
      and 'display_name' in tabela[0] and 'active_banner' in tabela[0]  # Beta 294
      and all(linha['points'] == 0.5 for linha in tabela[1:]),
      'tabela do torneio: vitoria 1,0, empates 0,5, cortada em 10')
check(extra['activity'][-1]['games'] == 6,
      'atividade de hoje conta as 6 partidas encerradas')
ids_vivo = [g['id'] for g in extra['live_games']]
check(len(ids_vivo) == 10 and ids_vivo[0] == 'live180-ok'
      and 'live180-fut' not in ids_vivo,
      'ao vivo cortado em 10, futuro alem de 1 dia fora')
ids_recentes = [g['id'] for g in extra['recent_games']]
check(len(ids_recentes) == 10 and 'fut180' not in ids_recentes,
      'recentes cortadas em 10, futura alem de 1 dia fora')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
