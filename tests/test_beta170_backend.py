"""Beta 170 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: numeros de regra do modo Classico/Bermuda
em blueprints/user.py (700 bots base, escada de rating 300..2850,
rating-semente/fallback 400, janela/K/piso/teto e cadencia da
simulacao bot x bot, limite de jogadores do ranking, offsets/tetos do
pareamento, probabilidade/tamanho da revanche e tetos de requisicao
das rotas classicas). Viraram constantes nomeadas comentadas numa fonte
so, com os MESMOS valores; as interpolacoes em SQL so usam constantes
inteiras do modulo, entao o SQL executado e identico ao literal antigo.
O item 100 segue aberto: restam numeros magicos de outras areas
(perfil/avatar, loja/promo, estudos/missoes e custos/tetos do social).

Este teste trava valores/usos, prova que os literais antigos do dominio
sumiram, compara a escada inteira com a formula antiga reimplementada
aqui, exercita fronteiras da simulacao (janela +-250, K em
1799/1800/2499/2500, piso 200/teto 3000) com RNG roteirizado e as
rotas reais com banco descartavel (semente 400, ranking com teto 100,
rating corrompido texto/BLOB caindo no 400, offsets padrao
-100/+200 nas bordas, parse em +-100000, cadencia/teto de rodadas da
simulacao e revanche estavel em 0,6 com game_id de 64/65).

DATABASE_PATH=/tmp/beta170_backend.db python3 tests/test_beta170_backend.py
"""
import hashlib
import hmac
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta170_backend.db')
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
user_src = read('blueprints', 'user.py')
ESPERADAS = {
    'CLASSIC_BASE_BOT_COUNT': '700',
    'CLASSIC_BOT_LADDER_MIN_RATING': '300',
    'CLASSIC_BOT_LADDER_SPAN': '2550',
    'CLASSIC_SEED_RATING': '400',
    'CLASSIC_SIM_INTERVAL_MINUTES': '10',
    'CLASSIC_SIM_MAX_ROUNDS': '10',
    'CLASSIC_SIM_MATCHES_PER_ROUND': '25',
    'CLASSIC_SIM_OPPONENT_WINDOW': '250',
    'CLASSIC_SIM_K_ELITE_THRESHOLD': '2500',
    'CLASSIC_SIM_K_ELITE': '8',
    'CLASSIC_SIM_K_MID_THRESHOLD': '1800',
    'CLASSIC_SIM_K_MID': '14',
    'CLASSIC_SIM_K_BASE': '28',
    'CLASSIC_SIM_RATING_MIN': '200',
    'CLASSIC_SIM_RATING_MAX': '3000',
    'CLASSIC_MINUTES_PER_DAY': '1440',
    'CLASSIC_RANKING_PLAYERS_LIMIT': '100',
    'CLASSIC_MATCH_DEFAULT_MIN_OFFSET': '-100',
    'CLASSIC_MATCH_DEFAULT_MAX_OFFSET': '200',
    'CLASSIC_MATCH_OFFSET_PARSE_LIMIT': '100000',
    'CLASSIC_MATCH_MIN_OFFSET_CEILING': '200',
    'CLASSIC_MATCH_MAX_OFFSET_FLOOR': '-300',
    'CLASSIC_MATCH_OPEN_OFFSET': '9999',
    'CLASSIC_MATCH_OPEN_MAX_RATING': '2147483647',
    'CLASSIC_REMATCH_ACCEPT_PROBABILITY': '0.6',
    'CLASSIC_REMATCH_GAME_ID_MAX_LENGTH': '64',
    'CLASSIC_RANKING_RATE_LIMIT': '60',
    'CLASSIC_MATCH_RATE_LIMIT': '15',
    'CLASSIC_RATE_WINDOW_SECONDS': '60',
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor} ' in user_src or f'{nome} = {valor}\n' in user_src,
          f'constante {nome} = {valor}')
# Usos alem da definicao (contagem de ocorrencias do nome no modulo).
USOS = {
    'CLASSIC_BASE_BOT_COUNT': 11, 'CLASSIC_SEED_RATING': 18,  # Ciclo 6: meta magro sem 1 uso; Ciclo 5: Bermuda paginado no SQL
    'CLASSIC_SIM_OPPONENT_WINDOW': 3, 'CLASSIC_MINUTES_PER_DAY': 3,
    'CLASSIC_MATCH_OFFSET_PARSE_LIMIT': 4,
    'CLASSIC_RATE_WINDOW_SECONDS': 4, 'CLASSIC_MATCH_RATE_LIMIT': 3,
}
for nome, n in USOS.items():
    check(user_src.count(nome) == n, f'uso {nome} x{n} (={user_src.count(nome)})')
for literal in ("700 + len(CLASSIC_BONUS_BOTS)", "range(1, 701)",
                "bot_number - 701", "* 2550 / 699", "rounds * 25",
                "* 1440 AS INTEGER", "LIMIT 100\"", "min_offset <= -9999",
                "max_offset >= 9999", "2147483647 if", "len(game_id) > 64",
                "/ 2**64 < 0.6", "_safe_int(r['rating'], 400)",
                "seed_rating = 400", "min(3000, max(200,",
                "first_r - 250", "first_r + 250"):
    check(literal not in user_src, f'literal antigo fora do dominio: {literal}')

# --- equivalencia pura: escada inteira x formula antiga ----------------
from core.constants import (  # noqa: E402
    CLASSIC_BONUS_BOTS, CLASSIC_LEGENDS, CLASSIC_OFFICIAL_BOTS)
import blueprints.user as user_mod  # noqa: E402


def rating_antigo(bot_number):
    # Formula literal pre-Beta 170, reimplementada aqui como oraculo.
    bot_number = max(1, min(bot_number, 700 + len(CLASSIC_BONUS_BOTS)))
    if len(CLASSIC_LEGENDS) < bot_number <= len(CLASSIC_LEGENDS) + len(CLASSIC_OFFICIAL_BOTS):
        return CLASSIC_OFFICIAL_BOTS[bot_number - len(CLASSIC_LEGENDS) - 1][1]
    if 700 < bot_number <= 700 + len(CLASSIC_BONUS_BOTS):
        return CLASSIC_BONUS_BOTS[bot_number - 701][1]
    return round(300 + (700 - bot_number) * 2550 / 699)


total_bots = 700 + len(CLASSIC_BONUS_BOTS)
check(all(user_mod.classic_bot_rating(n) == rating_antigo(n)
          for n in range(1, total_bots + 1)),
      f'escada 1..{total_bots} identica a formula antiga')
check(user_mod.classic_bot_rating(1) == 2850
      and user_mod.classic_bot_rating(700) == 300,
      'bordas da escada: bot 1 = 2850, bot 700 = 300')
# Dados corrompidos/fora do dominio: clamp igual ao de antes.
check(user_mod.classic_bot_rating(0) == user_mod.classic_bot_rating(1)
      and user_mod.classic_bot_rating(-50) == user_mod.classic_bot_rating(1)
      and user_mod.classic_bot_rating(99999) == rating_antigo(total_bots)
      and user_mod.classic_bot_rating(None) == user_mod.classic_bot_rating(1)
      and user_mod.classic_bot_rating('lixo') == user_mod.classic_bot_rating(1)
      and user_mod.classic_bot_rating(b'700') == 300,
      'classic_bot_rating corrompido/fora do dominio mantem o clamp')


# --- simulacao: janela, K e piso/teto com RNG roteirizado -------------
class RngRoteiro:
    """randrange devolve o roteiro; random() fixo decide o vencedor."""

    def __init__(self, sorteios, resultado):
        self.sorteios = list(sorteios)
        self.resultado = resultado

    def randrange(self, _n):
        return self.sorteios.pop(0)

    def random(self):
        return self.resultado


def simula(ratings, resultado=0.0):
    # Primeiro sorteio escolhe o bot de indice 0; segundo, o adversario.
    copia = dict(ratings)
    user_mod._simulate_bot_matches(copia, 1, rng=RngRoteiro([0, 0], resultado))
    return copia


# Janela +-250: na borda pareia, 1 alem nao pareia (sem mudanca).
check(simula({1: 1000, 2: 1250}) != {1: 1000, 2: 1250},
      'simulacao pareia adversario a exatamente +250')
check(simula({1: 1000, 2: 1251}) == {1: 1000, 2: 1251},
      'simulacao nao pareia adversario a +251')
check(simula({1: 1000, 2: 750}) != {1: 1000, 2: 750},
      'simulacao pareia adversario a exatamente -250')
# K por faixa com ratings iguais (expectativa 0,5): vencedor ganha K/2.
for rating, ganho in ((1799, 14), (1800, 7), (2499, 7), (2500, 4)):
    depois = simula({1: rating, 2: rating})
    check(depois == {1: rating + ganho, 2: rating - ganho},
          f'K na faixa de {rating}: vencedor +{ganho}')
# Piso 200 e teto 3000 seguram a variacao.
check(simula({1: 3000, 2: 3000}) == {1: 3000, 2: 2996},
      'teto 3000 da simulacao')
check(simula({1: 200, 2: 200}, resultado=0.99) == {1: 200, 2: 214},
      'piso 200 da simulacao')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from core.config import SECRET_KEY  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
alice = app.test_client()
check(alice.post('/register', json={
    'username': 'alice170', 'password': 'senha-forte-170'}).status_code == 200,
    'registro alice170')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


r = alice.get('/classic/ranking?mode=blitz')
d = r.get_json()
check(r.status_code == 200 and d['player']['rating'] == 400,
      'ranking: rating-semente do jogador = 400')
check(len(d['bots']) == total_bots, f'ranking lista {total_bots} bots')
por_numero = {b['number']: b['rating'] for b in d['bots']}
check(por_numero[700] == 300
      and por_numero[701] == CLASSIC_BONUS_BOTS[0][1],
      'bots semeados: 700 = 300 e primeiro bonus com rating proprio')
perfis = db.execute(
    "SELECT COUNT(*) n FROM classic_profiles WHERE username='alice170'"
    " AND rating=400").fetchone()['n']
check(perfis == 3, 'perfil classico semeado 400 nos 3 modos')

# Teto de 100 jogadores reais no ranking.
for i in range(105):
    ex("INSERT OR IGNORE INTO users (username, password) VALUES (?, 'x')",
       (f'fake170_{i}',))
    ex("INSERT OR IGNORE INTO classic_profiles (username, mode, rating)"
       " VALUES (?, 'blitz', ?)", (f'fake170_{i}', 500 + i))
d = alice.get('/classic/ranking?mode=blitz').get_json()
check(len(d['players']) == 100 and d['players'][0]['rating'] == 604,
      'ranking limita jogadores reais a 100 (maior rating primeiro)')

# Rating corrompido (texto/BLOB; a coluna e NOT NULL) cai no 400.
for podre in ('lixo', sqlite3.Binary(b'lixo')):
    ex("UPDATE classic_profiles SET rating=? WHERE username='alice170'"
       " AND mode='blitz'", (podre,))
    d = alice.get('/classic/ranking?mode=blitz').get_json()
    check(d['player']['rating'] == 400,
          f'rating corrompido {type(podre).__name__} do jogador vira 400')
ex("UPDATE classic_profiles SET rating=1000 WHERE username='alice170'"
   " AND mode='blitz'")
ex("UPDATE classic_bots SET rating='lixo' WHERE username='alice170'"
   " AND mode='blitz' AND bot_number=700")
d = alice.get('/classic/ranking?mode=blitz').get_json()
check({b['number']: b['rating'] for b in d['bots']}[700] == 400,
      'rating corrompido de bot vira 400 no ranking')

# Pareamento: faixa padrao -100..+200 nas bordas (jogador em 1000).
# Todos os bots em 1201 e um em 800: padrao nao alcanca nenhum (404,
# sem fallback pois 1000 esta dentro do span); +201 alcanca os 1201.
ex("UPDATE classic_bots SET rating=1201 WHERE username='alice170' AND mode='blitz'")
ex("UPDATE classic_bots SET rating=800 WHERE username='alice170'"
   " AND mode='blitz' AND bot_number=1")
check(alice.post('/classic/matchmake', json={'mode': 'blitz'}).status_code == 404,
      'pareamento padrao nao alcanca +201 nem -200')
r = alice.post('/classic/matchmake', json={'mode': 'blitz', 'max_offset': 201})
check(r.status_code == 200 and r.get_json()['bot']['rating'] == 1201,
      'max_offset 201 alcanca bot a +201')
# Todos em 899 e um em 1201: padrao (min 900) nao alcanca; -101 alcanca.
ex("UPDATE classic_bots SET rating=899 WHERE username='alice170' AND mode='blitz'")
ex("UPDATE classic_bots SET rating=1201 WHERE username='alice170'"
   " AND mode='blitz' AND bot_number=1")
check(alice.post('/classic/matchmake', json={'mode': 'blitz'}).status_code == 404,
      'pareamento padrao nao alcanca -101')
r = alice.post('/classic/matchmake', json={'mode': 'blitz', 'min_offset': -101})
check(r.status_code == 200 and r.get_json()['bot']['rating'] == 899,
      'min_offset -101 alcanca bot a -101')
# Parse dos offsets: +-100000 aceito (faixa aberta), alem disso 400.
check(alice.post('/classic/matchmake', json={
    'mode': 'blitz', 'min_offset': -100000, 'max_offset': 100000}
).status_code == 200, 'offsets em +-100000 aceitos')
check(alice.post('/classic/matchmake', json={
    'mode': 'blitz', 'min_offset': -100001}).status_code == 400,
    'min_offset -100001 recusado no parse')
check(alice.post('/classic/matchmake', json={
    'mode': 'blitz', 'max_offset': 100001}).status_code == 400,
    'max_offset 100001 recusado no parse')
check(alice.post('/classic/matchmake', json={
    'mode': 'blitz', 'min_offset': 'lixo'}).status_code == 400,
    'min_offset texto recusado')

# Cadencia da simulacao: <10 min nao roda; 25 min = 2 rodadas (50
# partidas); ausencia longa trava no teto de 10 rodadas (250).
capturadas = []
original = user_mod._simulate_bot_matches
user_mod._simulate_bot_matches = (
    lambda ratings, matches, rng=None: capturadas.append(matches))
try:
    for minutos, esperado in ((9, None), (25, 50), (10000, 250)):
        capturadas.clear()
        ex("UPDATE classic_profiles SET last_simulation="
           "datetime('now', ?) WHERE username='alice170' AND mode='blitz'",
           (f'-{minutos} minutes',))
        # Ciclo 4 (c): cache peek de 30 s (Beta 331) nao pode esconder a
        # rodada que o teste acabou de vencer no banco.
        user_mod._CLASSIC_SIM_PEEK_CACHE.clear()
        user_mod.simulate_classic_bots('alice170', 'blitz')
        check(capturadas == ([] if esperado is None else [esperado]),
              f'simulacao apos {minutos} min: {capturadas} (esperado {esperado})')
finally:
    user_mod._simulate_bot_matches = original

# Revanche: game_id de 64 vai ao banco (404 se nao existe), 65 nem vai
# (400); decisao estavel identica a formula antiga com 0,6.
check(alice.post('/classic/rematch', json={
    'game_id': 'x' * 64}).status_code == 404,
    'revanche game_id de 64 caracteres chega ao banco')
check(alice.post('/classic/rematch', json={
    'game_id': 'x' * 65}).status_code == 400,
    'revanche game_id de 65 caracteres recusado')
ex("INSERT INTO games (id, creator_user, white_user, black_user, status,"
   " classic_mode) VALUES ('partida170', 'alice170', 'alice170', 'bot',"
   " 'checkmate', 'blitz')")
digest = hmac.new(SECRET_KEY.encode('utf-8'),
                  b'classic-rematch:alice170:partida170',
                  hashlib.sha256).digest()
esperado = int.from_bytes(digest[:8], 'big') / 2**64 < 0.6
r = alice.post('/classic/rematch', json={'game_id': 'partida170'})
check(r.status_code == 200 and r.get_json()['accepted'] is esperado,
      'revanche decide igual a formula antiga (probabilidade 0,6)')
anon = app.test_client()
check(anon.post('/classic/rematch', json={
    'game_id': 'partida170'}).status_code == 401,
    'revanche sem login continua 401')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
