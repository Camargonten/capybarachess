"""Ciclo 2: fila/cabecalho leem o rating DA CLASSE (bullet/blitz/rapid).

Sonda: ana bullet 2000/blitz 400, bob bullet 1900/blitz 500, espelho
users.rating = bullet (ultima classe jogada). Cabecalho blitz tem de
mostrar 400/500 calibrando; sem perfil da classe, fallback = espelho.
"""
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
errors = []


def check(cond, label):
    print(('ok   ' if cond else 'FALHA'), label)
    if not cond:
        errors.append(label)


from core.rating import (describe_ratings, online_class_mode,
                         online_profile_rating)
from core.engine import categorize_time_control
from core.constants import TIME_CONTROLS

# Paridade classe fila/cabecalho x liquidacao p/ todo ritmo pronto
for tc, (initial, increment) in TIME_CONTROLS.items():
    settle = categorize_time_control(initial, increment)
    settle = settle if settle in ('bullet', 'blitz', 'rapid') else 'blitz'
    check(online_class_mode(initial, increment) == settle,
          f'classe {tc} = {settle} (fila = liquidacao)')

conn = sqlite3.connect(':memory:')
conn.row_factory = sqlite3.Row
conn.executescript("""
CREATE TABLE users (username TEXT, rating INTEGER, calib_base_rating INTEGER,
                    calib2_games INTEGER);
CREATE TABLE online_profiles (username TEXT, mode TEXT, rating INTEGER,
                              calib_base_rating INTEGER, calib2_games INTEGER);
INSERT INTO users VALUES ('ana', 2000, 0, 9), ('bob', 1900, 0, 9),
                         ('carol', 777, 0, 9);
INSERT INTO online_profiles VALUES
  ('ana','bullet',2000,0,9), ('ana','blitz',400,0,1),
  ('bob','bullet',1900,0,9), ('bob','blitz',500,0,2);
""")

check(online_profile_rating(conn, 'ana', 'blitz', 2000)[0] == 400,
      'perfil blitz da ana = 400 (nao o espelho 2000)')
check(online_profile_rating(conn, 'ana', 'bullet', 2000)[0] == 2000,
      'perfil bullet da ana = 2000')
check(online_profile_rating(conn, 'carol', 'blitz', 777)[0] == 777,
      'sem perfil da classe: fallback = espelho (seed da liquidacao)')

disp = describe_ratings(conn, 'pvp', '', 0, None, 'ana', 'bob', 'ana',
                        online_mode='blitz')
check(disp == {'kind': 'online', 'mode': 'blitz', 'my_rating': 400,
               'opp_rating': 500, 'calibrating': True, 'preview': None},  # Beta 351: sem rated, sem previsao
      f'cabecalho blitz 400/500 calibrando: {disp}')
disp = describe_ratings(conn, 'pvp', '', 0, None, 'ana', 'bob', 'ana',
                        online_mode='bullet')
check(disp['my_rating'] == 2000 and disp['opp_rating'] == 1900
      and disp['calibrating'] is False,
      'cabecalho bullet 2000/1900 nao calibrando')
disp = describe_ratings(conn, 'pvp', '', 0, None, 'carol', 'bob', 'carol',
                        online_mode='blitz')
check(disp['my_rating'] == 777 and disp['opp_rating'] == 500,
      'sem perfil: cabecalho cai no espelho, adversario na classe')
disp = describe_ratings(conn, 'bot', '', 1, 500, 'ana', '', 'ana')
check(disp['kind'] == 'bot' and disp['my_rating'] == 2000,
      'treino contra bot inalterado (espelho)')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OK')
