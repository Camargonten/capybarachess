"""Beta 174 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: custos/tetos da economia do clube e da
moeda inicial travada em blueprints/social.py (moeda inicial 100 por
86400 s com tolerancia futura de 300 s, doacao 1..100000 com 1 XP a
cada 10 moedas, rate limits 20/10 por 60 s, upgrade do cofre 500 por
+10 vagas ate 5000 e 300 por +100 XP, vagas padrao/minimo/saneamento
50/2/100000, XP de check-in/meta/entrada/criacao diaria 2/30/5/5,
meta semanal 1..200 padrao 10, nivel a cada 100 XP e divisoes por
trofeus). Viraram 26 constantes nomeadas comentadas numa fonte so,
com os MESMOS valores; nenhum SQL mudou. O item 100 segue aberto:
restam presentes/amigos/mensagens, clubes nao-economicos, guerras e
demais blueprints.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram e exercita as fronteiras nas rotas reais com banco
descartavel (doacao nas bordas e conversao p/ XP, upgrade no preco
exato e no teto de vagas, check-in/meta unicos, settings de
vagas/meta nas bordas, linha corrompida saneada no payload, moeda
inicial travada/expirada/futura, nivel/divisao nas bordas, rate
limits 20/10 batendo na requisicao seguinte e anonimo recusado).

DATABASE_PATH=/tmp/beta174_backend.db python3 tests/test_beta174_backend.py
"""
import os
import sqlite3
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta174_backend.db')
DB_PATH = os.environ['DATABASE_PATH']
if DB_PATH.startswith('/tmp/'):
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
ESPERADAS = {
    'WELCOME_COINS_MAX_LOCKED': 100,
    'WELCOME_COINS_LOCK_SECONDS': 86400,
    'WELCOME_COINS_FUTURE_TOLERANCE_SECONDS': 300,
    'CLUB_DONATE_MIN_AMOUNT': 1,
    'CLUB_DONATE_MAX_AMOUNT': 100000,
    'CLUB_DONATE_COINS_PER_XP': 10,
    'CLUB_DONATE_RATE_LIMIT': 20,
    'CLUB_ECONOMY_WRITE_RATE_LIMIT': 10,
    'CLUB_ECONOMY_RATE_WINDOW_SECONDS': 60,
    'CLUB_TREASURY_SLOTS_COST': 500,
    'CLUB_TREASURY_XP_COST': 300,
    'CLUB_TREASURY_SLOTS_PER_UPGRADE': 10,
    'CLUB_TREASURY_XP_PER_UPGRADE': 100,
    'CLUB_DEFAULT_MAX_MEMBERS': 50,
    'CLUB_MIN_MAX_MEMBERS': 2,
    'CLUB_MAX_MEMBERS_UPGRADE_CAP': 5000,
    'CLUB_MAX_MEMBERS_SANE_CAP': 100000,
    'CLUB_CHECKIN_XP': 2,
    'CLUB_WEEKLY_GOAL_XP': 30,
    'CLUB_JOIN_XP': 5,
    'CLUB_DAILY_CREATION_XP': 5,
    'CLUB_WEEKLY_GOAL_MIN': 1,
    'CLUB_WEEKLY_GOAL_MAX': 200,
    'CLUB_WEEKLY_GOAL_DEFAULT': 10,
    'CLUB_XP_PER_LEVEL': 100,
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor}\n' in social_src,
          f'constante {nome} = {valor}')
    check(social_src.count(nome) >= 2, f'{nome} usada alem da definicao')
check(social_src.count('CLUB_ECONOMY_WRITE_RATE_LIMIT') == 4,
      'teto de escrita da economia em upgrade/check-in/meta + definicao')
check(social_src.count('CLUB_ECONOMY_RATE_WINDOW_SECONDS') == 5,
      'janela de 60s nas 4 rotas da economia + definicao')
# Ciclo 4 (b) exato: saneamentos novos de clubes.
check(social_src.count('CLUB_DEFAULT_MAX_MEMBERS') == 10,
      'vagas padrao nos 9 saneamentos do dominio + definicao')
check(social_src.count('CLUB_WEEKLY_GOAL_DEFAULT') == 5,
      'meta padrao nos 4 saneamentos + definicao')
for literal in ("_safe_int(amount_text, 100), 100",
                "stamp > now + 300", "now - stamp < 24 * 3600",
                "_club_xp(conn, club_id, 5)",
                "'join', '', 5", "kind, today, 5",
                "// 100  # Beta 72", "* 100,",
                "((20, 'Mestre'), (10, 'Diamante'), (5, 'Ouro'), "
                "(3, 'Prata'), (1, 'Bronze')):",
                "max(1, _safe_int(club['weekly_goal'], 10))",
                "data.get('weekly_goal'), 1, 200",
                "max(2, min(100000, _safe_int(club['max_members'], 50)",
                "data.get('max_members'), 2, 100000",
                "_safe_int(club['max_members'], 50)",
                "max_requests=20, window_seconds=60)\ndef clubs_donate",
                "data.get('amount'), 1, 100000",
                "100000) // 10", "amount // 10,",
                "costs = {'slots': 500, 'xp': 300}",
                "current_max = stored_int or 50",
                "current_max >= 5000", "min(5000, current_max + 10)",
                "_club_xp(conn, club_id, 100)",
                "_club_xp(conn, club_id, 2)", "'checkin', today, 2",
                "_club_xp(conn, club_id, 30)", '"xp_awarded": 30'):
    check(literal not in social_src,
          f'literal antigo fora do dominio: {literal}')

import blueprints.social as social_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(social_mod, nome) == valor, f'valor em runtime {nome}')
check(social_mod.CLUB_DIVISION_THRESHOLDS == (
    (20, 'Mestre'), (10, 'Diamante'), (5, 'Ouro'), (3, 'Prata'),
    (1, 'Bronze')), 'divisoes na mesma ordem de antes')

# Nivel/divisao nas bordas (incl. XP/trofeu corrompido).
for xp, nivel in ((0, 1), (99, 1), (100, 2), (250, 3), (-50, 1),
                  ('lixo', 1), (None, 1)):
    check(social_mod._club_level(xp) == nivel,
          f'nivel de {xp!r} XP = {nivel}')
for trofeus, divisao in ((0, 'Sem divisão'), (1, 'Bronze'),
                         (2, 'Bronze'), (3, 'Prata'), (5, 'Ouro'),
                         (10, 'Diamante'), (19, 'Diamante'),
                         (20, 'Mestre'), (999, 'Mestre'),
                         ('lixo', 'Sem divisão')):
    check(social_mod._club_division(trofeus) == divisao,
          f'divisao de {trofeus!r} trofeus = {divisao}')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.db import get_db  # noqa: E402
from core.security import limiter  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True


def limpa_limites():
    limiter._requests.clear()


anon = app.test_client()
limpa_limites()
for rota, corpo, esperado in (
        ('/clubs/1/donate', {'amount': 10}, 401),
        ('/clubs/1/treasury/upgrade', {'kind': 'xp'}, 401),
        ('/clubs/1/checkin', {}, 401),
        ('/clubs/1/goal/claim', {}, 401)):
    r = anon.post(rota, json=corpo)
    check(r.status_code == esperado,
          f'anonimo em {rota} -> {esperado} (={r.status_code})')

alice = app.test_client()
bob = app.test_client()
limpa_limites()
check(alice.post('/register', json={
    'username': 'alice174', 'password': 'senha-forte-174'}).status_code == 200,
    'registro alice174')
check(bob.post('/register', json={
    'username': 'bob174', 'password': 'senha-forte-174'}).status_code == 200,
    'registro bob174')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def um(sql, params=()):
    return db.execute(sql, params).fetchone()[0]


# Saldo folgado e sem marca de moeda inicial (doacao livre); clube 1
# com alice lider e bob membro.
ex("UPDATE users SET coins=1000000 WHERE username IN ('alice174','bob174')")
ex("DELETE FROM server_state WHERE key LIKE 'welcome_coins:%'")
ex("INSERT INTO clubs (id,name,leader,privacy,member_count,founder,"
   "invite_code,xp,treasury,max_members,weekly_goal) VALUES "
   "(1,'Clube174','alice174','public',2,'alice174','CODE174AAA',0,0,50,10)")
ex("INSERT INTO club_members (club_id,username,role) VALUES "
   "(1,'alice174','leader'),(1,'bob174','member')")

# Moeda inicial travada: recente trava no teto, vencida libera,
# futura alem da tolerancia regrava p/ agora e trava, lixo = teto.
agora = time.time()
with get_db() as conn:
    for rotulo, marca, esperado in (
            ('recente acima do teto', f'{agora:.3f}:999', 100),
            ('recente parcial', f'{agora:.3f}:40', 40),
            ('vencida (24h+)', f'{agora - 86401:.3f}:100', 0),
            ('futura dentro da tolerancia', f'{agora + 299:.3f}:100', 100),
            ('futura alem da tolerancia', f'{agora + 100000:.3f}:100', 100),
            ('valor ilegivel', f'{agora:.3f}:lixo', 100),
            ('marca ilegivel', 'lixo', 100)):
        conn.execute("INSERT OR REPLACE INTO server_state (key,value) "
                     "VALUES ('welcome_coins:alice174',?)", (marca,))
        travado = social_mod._welcome_coins_locked(conn, 'alice174')
        check(travado == esperado,
              f'moeda inicial {rotulo}: trava {esperado} (={travado})')
    conn.execute(
        "DELETE FROM server_state WHERE key='welcome_coins:alice174'")
    check(social_mod._welcome_coins_locked(conn, 'alice174') == 0,
          'sem marca, nada trava')

# XP de entrada/criacao diaria: +5 uma vez cada, repetir nao paga.
with get_db() as conn:
    social_mod._club_join_xp(conn, 1, 'bob174')
    social_mod._club_daily_xp(conn, 1, 'poll')
check(um("SELECT xp FROM clubs WHERE id=1") == 10,
      'entrada+criacao diaria pagam 5+5')
with get_db() as conn:
    social_mod._club_join_xp(conn, 1, 'bob174')
    social_mod._club_daily_xp(conn, 1, 'poll')
check(um("SELECT xp FROM clubs WHERE id=1") == 10,
      'entrada+criacao repetidas no dia nao repagam')
ex("UPDATE clubs SET xp=0 WHERE id=1")

# Doacao: bordas da faixa e conversao 10 moedas = 1 XP.
limpa_limites()
for valor in (0, -1, 100001, True, 'lixo', 1.5, None):
    r = alice.post('/clubs/1/donate', json={'amount': valor})
    check(r.status_code == 400,
          f'doacao {valor!r} recusada (={r.status_code})')
r = alice.post('/clubs/1/donate', json={'amount': 100})
d = r.get_json()
check(r.status_code == 200 and d['treasury'] == 100
      and d['xp_awarded'] == 10,
      f'doacao de 100: cofre 100 e 10 XP ({d})')
r = alice.post('/clubs/1/donate', json={'amount': 1})
d = r.get_json()
check(r.status_code == 200 and d['treasury'] == 101
      and d['xp_awarded'] == 0,
      f'doacao minima de 1: cofre 101 e 0 XP ({d})')
r = bob.post('/clubs/1/donate', json={'amount': 100000})
check(r.status_code == 200 and r.get_json()['treasury'] == 100101,
      'doacao maxima de 100000 aceita')
check(um("SELECT xp FROM clubs WHERE id=1") == 500,
      'XP da doacao maxima bate no teto diario de 500 (10+490)')

# Upgrade do cofre: preco exato, teto de vagas e rollback sem saldo.
ex("UPDATE clubs SET treasury=500, max_members=4995, xp=0 WHERE id=1")
limpa_limites()
r = alice.post('/clubs/1/treasury/upgrade', json={'kind': 'slots'})
check(r.status_code == 200
      and um("SELECT max_members FROM clubs WHERE id=1") == 5000
      and um("SELECT treasury FROM clubs WHERE id=1") == 0,
      'upgrade de vagas: 4995+10 trava em 5000 e cobra 500 exatos')
r = alice.post('/clubs/1/treasury/upgrade', json={'kind': 'slots'})
check(r.status_code == 400
      and um("SELECT treasury FROM clubs WHERE id=1") == 0,
      'vagas no teto de 5000: recusa sem cobrar')
r = alice.post('/clubs/1/treasury/upgrade', json={'kind': 'xp'})
check(r.status_code == 400 and um("SELECT xp FROM clubs WHERE id=1") == 0,
      'upgrade de XP sem cofre: recusa sem pagar XP')
ex("UPDATE clubs SET treasury=300 WHERE id=1")
r = alice.post('/clubs/1/treasury/upgrade', json={'kind': 'xp'})
check(r.status_code == 200 and um("SELECT xp FROM clubs WHERE id=1") == 100
      and um("SELECT treasury FROM clubs WHERE id=1") == 0,
      'upgrade de XP: cobra 300 exatos e paga 100 XP')
r = alice.post('/clubs/1/treasury/upgrade', json={'kind': 'lixo'})
check(r.status_code == 400, 'upgrade de tipo invalido recusado')
r = bob.post('/clubs/1/treasury/upgrade', json={'kind': 'xp'})
check(r.status_code == 403, 'membro comum nao gasta o cofre')

# Settings: vagas so mantem/reduz (50 atual), meta na faixa 1..200.
ex("UPDATE clubs SET max_members=50, weekly_goal=10 WHERE id=1")
limpa_limites()
for corpo, esperado in (({'max_members': 51}, 400),
                        ({'max_members': 1}, 400),
                        ({'max_members': 100001}, 400),
                        ({'max_members': 50}, 200),
                        ({'weekly_goal': 0}, 400),
                        ({'weekly_goal': 201}, 400),
                        ({'weekly_goal': 200}, 200),
                        ({'weekly_goal': 10}, 200)):
    r = alice.post('/clubs/1/settings', json=corpo)
    check(r.status_code == esperado,
          f'settings {corpo} -> {esperado} (={r.status_code})')

# Linha corrompida saneada no payload: vagas/meta voltam ao padrao.
ex("UPDATE clubs SET max_members='lixo', weekly_goal='lixo', xp=250,"
   "trophies=10 WHERE id=1")
limpa_limites()
extra = alice.get('/clubs/1').get_json()['extra']
check(extra['max_members'] == 50 and extra['weekly_goal'] == 10,
      f"payload saneia vagas/meta corrompidas ({extra['max_members']}/"
      f"{extra['weekly_goal']})")
check(extra['level'] == 3 and extra['xp_next_level'] == 300
      and extra['division'] == 'Diamante',
      f"payload nivel/proximo/divisao ({extra['level']}/"
      f"{extra['xp_next_level']}/{extra['division']})")
ex("UPDATE clubs SET max_members=50, weekly_goal=1, xp=0 WHERE id=1")

# Check-in: +2 uma vez por dia.
limpa_limites()
r = bob.post('/clubs/1/checkin', json={})
check(r.status_code == 200 and um("SELECT xp FROM clubs WHERE id=1") == 2,
      'check-in paga +2 XP')
r = bob.post('/clubs/1/checkin', json={})
check(r.status_code == 409 and um("SELECT xp FROM clubs WHERE id=1") == 2,
      'check-in repetido no dia e 409 sem XP')

# Meta semanal: sem partida da semana recusa; com 1 partida (meta 1)
# paga 30 uma vez so.
limpa_limites()
r = alice.post('/clubs/1/goal/claim', json={})
check(r.status_code == 400 and um("SELECT xp FROM clubs WHERE id=1") == 2,
      'meta sem partidas da semana nao paga')
ex("INSERT INTO games (id,white_user,black_user,creator_user,game_type,"
   "status,winner,fen,history,updated_at) VALUES ('g174','alice174',"
   "'bob174','alice174','pvp','finished','white','x','[]',"
   "CURRENT_TIMESTAMP)")
r = alice.post('/clubs/1/goal/claim', json={})
d = r.get_json()
check(r.status_code == 200 and d['xp_awarded'] == 30
      and um("SELECT xp FROM clubs WHERE id=1") == 32,
      f'meta atingida paga 30 XP uma vez ({d})')
r = alice.post('/clubs/1/goal/claim', json={})
check(r.status_code == 409 and um("SELECT xp FROM clubs WHERE id=1") == 32,
      'meta repetida na semana e 409 sem XP')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.post('/clubs/1/donate',
                      json={'amount': 0}).status_code for _ in range(21)]
check(codigos[:20] == [400] * 20 and codigos[20] == 429,
      'doacao: 20 passam, a 21a e 429')
limpa_limites()
codigos = [bob.post('/clubs/1/checkin',
                    json={}).status_code for _ in range(11)]
check(codigos[:10] == [409] * 10 and codigos[10] == 429,
      'check-in: 10 passam, a 11a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
