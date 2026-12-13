"""Beta 173 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: numeros de regra de Estudos/missoes em
blueprints/user.py (tetos de requisicao 30/60/15 por 60s, tetos de
IDs por sincronizacao 2500/500/2500 e 300 novos anti-farm, faixa do
mission_id 1..100000, 10 tentativas da escrita guardada do item de
missao, sufixo ':fast', prefixo 'gambit_', dia da conquista de 10
caracteres e as listas de temas/gambitos contados). Viraram 16
constantes nomeadas comentadas numa fonte so, com os MESMOS valores;
nenhum SQL mudou. O item 100 segue aberto: restam custos do social
e demais blueprints.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram e exercita as fronteiras nas rotas reais com banco
descartavel (listas no teto e 1 alem, 300/301 IDs novos, fast e
gambito gravados e relidos, linhas BLOB corrompidas, mission_id nas
bordas, resgate unico, rate limits 30/15/60 batendo na requisicao
seguinte e anonimo recusado), alem das 10 tentativas do item de
missao com conexao falsa que nunca casa a guarda.

DATABASE_PATH=/tmp/beta174_backend.db python3 tests/test_beta174_backend.py
"""
import os
import re
import sqlite3
import sys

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
user_src = read('blueprints', 'user.py')
ESPERADAS = {
    'STUDY_PROGRESS_RATE_LIMIT': 30,
    'STUDY_MAX_SOLVED_IDS_PER_SYNC': 2500,
    'STUDY_MAX_GAMBIT_IDS_PER_SYNC': 500,
    'STUDY_MAX_FAST_IDS_PER_SYNC': 2500,
    'STUDY_MAX_NEW_IDS_PER_SYNC': 300,
    'MISSION_LIST_RATE_LIMIT': 60,
    'MISSION_CLAIM_RATE_LIMIT': 15,
    'MISSION_ID_MIN': 1,
    'MISSION_ID_MAX': 100000,
    'MISSION_ITEM_GRANT_WRITE_ATTEMPTS': 10,
    'MISSION_EARNED_DAY_LENGTH': 10,
    'STUDY_MISSIONS_RATE_WINDOW_SECONDS': 60,
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor} ' in user_src, f'constante {nome} = {valor}')
    check(user_src.count(nome) >= 2, f'{nome} usada alem da definicao')
for nome, valor in (('STUDY_FAST_SUFFIX', "':fast'"),
                    ('GAMBIT_THEME_PREFIX', "'gambit_'")):
    check(f'{nome} = {valor} ' in user_src, f'constante {nome} = {valor}')
    check(user_src.count(nome) >= 4, f'{nome} usada nos pontos do dominio')
check(user_src.count('STUDY_MISSIONS_RATE_WINDOW_SECONDS') == 11,  # Beta 294: +diplomas/vitrine/diaria
      'janela de 60s nas 7 rotas de Estudos/missoes/Kids-ABC + definicao')  # Beta 289
check(user_src.count('MISSION_CLAIM_RATE_LIMIT') == 6,  # Beta 294
      'teto de resgate no claim e no claim_all + definicao')
check(user_src.count('STUDY_PROGRESS_RATE_LIMIT') == 5,
      'teto de Estudos/Kids-ABC nos GETs e POSTs + definicao')  # Beta 289
for literal in ("max_requests=30, window_seconds=60",
                "len(solved_ids) > 2500", "len(gambit_ids) > 500",
                "len(fast_ids) > 2500", "len(new_ids) > 300",
                "pid.endswith(':fast')", "pid[:-5]",
                "puzzle_id + ':fast'", "'gambit_' + gambit_themes_by_id",
                "_theme.startswith('gambit_')", "_theme[7:]",
                "study_themes = ['attack'", "gambit_ids_all = ['kings'",
                "max_requests=60, window_seconds=60)\ndef list_missions",
                "max_requests=15, window_seconds=60",
                "parse_bounded_integer(data.get('mission_id'), 1, 100000)",
                "for _attempt in range(GAME_MISSION_PROGRESS_RETRY_ATTEMPTS):",
                "award['awarded_at'])[:10]"):
    check(literal not in user_src, f'literal antigo fora do dominio: {literal}')

import blueprints.user as user_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(user_mod, nome) == valor, f'valor em runtime {nome}')
check(user_mod.STUDY_FAST_SUFFIX == ':fast'
      and len(user_mod.STUDY_FAST_SUFFIX) == 5, 'sufixo fast e seu tamanho')
check(user_mod.GAMBIT_THEME_PREFIX == 'gambit_'
      and len(user_mod.GAMBIT_THEME_PREFIX) == 7, 'prefixo gambit_ e seu tamanho')
check(user_mod.STUDY_THEMES == ('attack', 'defense', 'mate1', 'mate2',
                                'mate3', 'pawn', 'knight', 'bishop',
                                'queen', 'king'),
      'temas de Estudos na mesma ordem de antes')
check(user_mod.GAMBIT_IDS_ALL == ('kings', 'queens', 'evans', 'danish',
                                  'scotch', 'budapest', 'benko', 'latvian',
                                  'englund', 'smith-morra'),
      'gambitos contados na mesma ordem de antes')

# --- 10 tentativas da escrita guardada do item de missao --------------
from core.constants import MISSION_ITEM_BY_MISSION  # noqa: E402

_missao_com_item = next(iter(MISSION_ITEM_BY_MISSION))
_item_id = MISSION_ITEM_BY_MISSION[_missao_com_item]


class _CursorFalso:
    def __init__(self, row=None, rowcount=0):
        self._row = row
        self.rowcount = rowcount

    def fetchone(self):
        return self._row


class _ConnFalsa:
    """Inventario sempre '[]' e UPDATE que nunca casa a guarda."""

    def __init__(self, rowcount_update=0, inventario_final='[]'):
        self.updates = 0
        self.selects = 0
        self.rowcount_update = rowcount_update
        self.inventario_final = inventario_final

    def execute(self, sql, params=()):
        if sql.startswith('UPDATE'):
            self.updates += 1
            return _CursorFalso(rowcount=self.rowcount_update)
        self.selects += 1
        # A leitura apos UPDATE que casou devolve o inventario final.
        if self.updates and self.rowcount_update == 1:
            return _CursorFalso(row={'inventory': self.inventario_final})
        return _CursorFalso(row={'inventory': '[]'})


_falsa = _ConnFalsa()
_granted, _inv = user_mod._grant_mission_items(
    _falsa, 'alice173', [_missao_com_item])
check(_falsa.updates == 10,
      f'guarda que nunca casa tenta exatamente 10 vezes (={_falsa.updates})')
check(_granted == [] and _inv == [],
      'sem casar, nada e dado como entregue')
_falsa_ok = _ConnFalsa(rowcount_update=1,
                       inventario_final=f'["{_item_id}"]')
_granted, _inv = user_mod._grant_mission_items(
    _falsa_ok, 'alice173', [_missao_com_item])
check(_falsa_ok.updates == 1 and _inv == [_item_id]
      and [g['id'] for g in _granted] == [_item_id],
      'casando na primeira, entrega o item relido')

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
for metodo, rota, corpo in (
        ('get', '/studies/progress', None),
        ('post', '/studies/progress', {'solved_ids': []}),
        ('get', '/missions', None),
        ('post', '/missions/claim', {'mission_id': 41}),
        ('post', '/missions/claim_all', {})):
    r = getattr(anon, metodo)(rota, json=corpo) if corpo is not None \
        else getattr(anon, metodo)(rota)
    check(r.status_code == 401, f'anonimo em {rota} -> 401 (={r.status_code})')

alice = app.test_client()
limpa_limites()
check(alice.post('/register', json={
    'username': 'alice173', 'password': 'senha-forte-173'}).status_code == 200,
    'registro alice173')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row

# Tetos das listas enviadas: no teto passa (ids invalidos ignorados),
# 1 alem recusa; nao-lista recusa.
limpa_limites()
for campo, teto in (('solved_ids', 2500), ('gambit_ids', 500),
                    ('fast_ids', 2500)):
    r = alice.post('/studies/progress',
                   json={campo: [f'invalido-{i}' for i in range(teto)]})
    check(r.status_code == 200, f'{campo} com {teto} ids aceito')
    r = alice.post('/studies/progress',
                   json={campo: [f'invalido-{i}' for i in range(teto + 1)]})
    check(r.status_code == 400, f'{campo} com {teto + 1} ids recusado')
    r = alice.post('/studies/progress', json={campo: 'nao-lista'})
    check(r.status_code == 400, f'{campo} nao-lista recusado')

# Teto anti-farm de IDs novos: 301 recusa sem gravar nada, 300 grava.
# IDs reais do catalogo servido (o padding muda a partir de certo
# numero, entao nada de montar id na mao aqui).
_temas = user_mod._study_puzzle_themes()
ids301 = ([pid for pid, tema in _temas.items() if tema == 'attack']
          + [pid for pid, tema in _temas.items()
             if tema == 'defense'][:51])
limpa_limites()
r = alice.post('/studies/progress', json={'solved_ids': ids301})
check(r.status_code == 400
      and 'máximo de 300 problemas novos' in r.get_json()['error'],
      '301 problemas novos recusados com a mensagem de sempre')
r = alice.get('/studies/progress')
check(r.get_json()['solved_ids'] == [],
      'recusa dos 301 nao gravou progresso parcial')
r = alice.post('/studies/progress', json={'solved_ids': ids301[:300]})
d = r.get_json()
check(r.status_code == 200 and d['solved'] == 300
      and d['by_theme']['attack'] == 250
      and d['by_theme']['defense'] == 50
      and set(d['by_theme']) == set(user_mod.STUDY_THEMES),
      f'300 problemas novos gravados com todos os temas: {d}')
check(41 in d['newly_completed'], 'missao de Estudos completou no sync')
r = alice.post('/studies/progress', json={'solved_ids': ids301[:300]})
check(r.status_code == 200 and r.get_json()['newly_completed'] == [],
      'ressincronizar os mesmos 300 nao conta como novo nem duplica')

# Fast (sufixo ':fast') e gambito (prefixo 'gambit_') gravam e releem.
limpa_limites()
r = alice.post('/studies/progress', json={
    'solved_ids': ['attack-01'], 'fast_ids': ['attack-01'],
    'gambit_ids': ['gambit:kings:01']})
d = r.get_json()
check(r.status_code == 200 and d['gambit_solved'] == 1
      and d['by_gambit']['kings'] == 1
      and set(d['by_gambit']) == set(user_mod.GAMBIT_IDS_ALL),
      f'gambito gravado e contado pelo prefixo gambit_: {d}')
r = alice.get('/studies/progress')
d = r.get_json()
check('attack-01' in d['fast_ids'] and 'attack-01' in d['solved_ids']
      and 'gambit:kings:01' in d['gambit_ids'],
      'GET devolve fast sem o sufixo, resolvidos e gambitos')

# Linhas corrompidas em BLOB: tema gambit_ em BLOB conta, puzzle
# ':fast' em BLOB volta no GET, nada derruba o sync.
db.execute("INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) "
           "VALUES ('alice173', ?, ?)",
           (sqlite3.Binary(b'queen-01:fast'), sqlite3.Binary(b'study_fast')))
db.execute("INSERT OR IGNORE INTO study_solved (username, puzzle_id, theme) "
           "VALUES ('alice173', 'blob-gambito', ?)",
           (sqlite3.Binary(b'gambit_queens'),))
db.commit()
limpa_limites()
r = alice.post('/studies/progress', json={})
check(r.status_code == 200 and r.get_json()['by_gambit']['queens'] == 1,
      'tema gambit_ em BLOB conta no sync sem 500')
r = alice.get('/studies/progress')
check('queen-01' in r.get_json()['fast_ids'],
      'puzzle :fast em BLOB volta como fast no GET')

# Missoes: nota de conquista com dia de 10 caracteres.
limpa_limites()
missoes = {m['id']: m for m in alice.get('/missions').get_json()['missions']}
check(missoes[41]['completed'] == 1
      and re.search(r'Estudos · \d{4}-\d{2}-\d{2}$',
                    missoes[41]['earned_note']),
      f"nota de conquista com data AAAA-MM-DD: {missoes[41]['earned_note']!r}")

# Faixa do mission_id: bordas e lixo.
limpa_limites()
for valor, esperado in ((0, 400), (-1, 400), (100001, 400),
                        (100000, 404), ('lixo', 400), (True, 400),
                        (None, 400), (1.5, 400)):
    r = alice.post('/missions/claim', json={'mission_id': valor})
    check(r.status_code == esperado,
          f'mission_id {valor!r} -> {esperado} (={r.status_code})')

# Resgate unico + claim_all idempotente.
limpa_limites()
r = alice.post('/missions/claim', json={'mission_id': 41})
check(r.status_code == 200 and r.get_json()['reward'] > 0,
      'resgate da missao 41 paga a recompensa')
r = alice.post('/missions/claim', json={'mission_id': 41})
check(r.status_code == 400, 'segundo resgate da mesma missao recusado')
r = alice.post('/missions/claim_all', json={})
d = r.get_json()
check(r.status_code == 200 and d['count'] >= 1 and d['reward'] > 0,
      'claim_all resgata as demais concluidas')
r = alice.post('/missions/claim_all', json={})
d = r.get_json()
check(r.status_code == 200 and d['count'] == 0 and d['reward'] == 0,
      'claim_all repetido nao paga de novo')

# Rate limits do dominio batem exatamente apos o teto.
limpa_limites()
codigos = [alice.get('/studies/progress').status_code for _ in range(31)]
check(codigos[:30] == [200] * 30 and codigos[30] == 429,
      'Estudos GET: 30 passam, a 31a e 429')
limpa_limites()
codigos = [alice.post('/missions/claim',
                      json={'mission_id': 100000}).status_code
           for _ in range(16)]
check(codigos[:15] == [404] * 15 and codigos[15] == 429,
      'resgate: 15 passam, a 16a e 429')
limpa_limites()
codigos = [alice.get('/missions').status_code for _ in range(61)]
check(codigos[:60] == [200] * 60 and codigos[60] == 429,
      'lista de missoes: 60 passam, a 61a e 429')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
