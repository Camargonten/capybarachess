"""Beta 341: contrato de catalogo painel x jogo (Ciclo 2).

Colecao brasileira de preco duplo (Rio da Capivara, Pantanal,
Cafe & Madeira, Carnaval: moldura/capa/skin, 90 camarcoins =
1 pentacoin) entrou nos catalogos do jogo e do painel so com
IDs/precos -- arte e front sao reconciliacao pendente.

Prova: (1) contagem nova e moedas iguais nos dois lados
(171 entradas = 104 camarcoin + 57 pentacoin + 10 missao,
153 IDs unicos; rodada 350: +48 so camarcoin, +12 utilidades, -2 musica/
playlist removidos; os 10 de missao so o dono envia);
(2) presente de item novo aceito para o dono e recusado para
admin/suporte, no painel (mock do jogo) e na API interna real
do jogo (SQLite temporario). Segredos ficticios, sem rede.
"""
import base64
import hashlib
import hmac
import importlib.util
import json
import os
import sqlite3
import sys
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
def _painel_dir():
    # CAPYBARA_ADMIN_DIR manda; senao layout entregue (painel/ ao lado
    # de jogo/) ou pasta irma capybara-admin. Sem painel (checkout so
    # do jogo no CI), a suite pula com motivo claro em vez de quebrar
    # ou passar verde falso.
    env = os.environ.get('CAPYBARA_ADMIN_DIR')
    candidatos = [Path(env)] if env else [
        ROOT.parents[1] / 'painel' / 'capybara-admin',
        ROOT.parent / 'capybara-admin']
    for cand in candidatos:
        if (cand / 'app.py').is_file():
            return cand
    return None

_painel = _painel_dir()
PAINEL_APP = (_painel / 'app.py') if _painel else ROOT / 'sem-painel' / 'app.py'
sys.path.insert(0, str(ROOT))
SECRET = 'segredo-fake-de-teste-0123456789abcdef'

# Ambiente ficticio antes de importar jogo e painel.
_tmp = tempfile.mkdtemp()
os.environ.update(
    DATABASE_PATH=f'{_tmp}/t.db', ADMIN_API_SECRET=SECRET,
    ADMIN_OWNER_USER='Gabriel', APP_ENV='test',
    GAME_API_URL='http://127.0.0.1:5000',
    ADMIN_OWNER_PASSWORD='senha-fake-longa-do-dono-123',
    ADMIN_TOTP_SECRET=base64.b32encode(b'12345678901234567890').decode(),
    ADMIN_SECRET_KEY='chave-fake-painel-0123456789abcdef', ADMIN_COOKIE_SECURE='false')
os.environ.pop('DATABASE_URL', None)
os.environ.pop('ADMIN_ALLOW_NO_2FA', None)

from core.constants import MISSION_ITEMS, SHOP_ITEMS  # noqa: E402
from core.pentacoin import (  # noqa: E402
    PENTACOIN_ITEMS, PENTACOIN_PACKS_BRL, PENTACOIN_PACKS_ENABLED)

DUAL = {
    'frame_rio': (360, 4), 'banner_rio': (450, 5), 'skin_rio': (540, 6),
    'frame_pantanal': (540, 6), 'banner_pantanal': (630, 7),
    'skin_pantanal': (720, 8),
    'frame_cafe': (720, 8), 'banner_cafe': (810, 9), 'skin_cafe': (900, 10),
    'frame_carnaval': (990, 11), 'banner_carnaval': (1080, 12),
    'skin_carnaval': (1170, 13),
    'frame_junina': (450, 5), 'banner_junina': (540, 6),
    'skin_junina': (630, 7),
    'frame_sakura': (810, 9), 'banner_sakura': (900, 10),
    'skin_sakura': (990, 11),
}
# Rodada 350: 48 novos SO camarcoin (admin pode enviar).
NOVOS_350 = {'frame_jardim': 120,
               'banner_jardim': 180,
               'skin_jardim': 240,
               'frame_biblioteca': 180,
               'banner_biblioteca': 240,
               'skin_biblioteca': 300,
               'frame_farol': 240,
               'banner_farol': 300,
               'skin_farol': 360,
               'frame_varzea': 300,
               'banner_varzea': 360,
               'skin_varzea': 420,
               'frame_cerrado': 360,
               'banner_cerrado': 420,
               'skin_cerrado': 480,
               'frame_serra': 420,
               'banner_serra': 480,
               'skin_serra': 540,
               'frame_sertao': 480,
               'banner_sertao': 540,
               'skin_sertao': 600,
               'frame_capoeira': 540,
               'banner_capoeira': 600,
               'skin_capoeira': 660,
               'frame_maria_fumaca': 600,
               'banner_maria_fumaca': 660,
               'skin_maria_fumaca': 720,
               'frame_lencois': 660,
               'banner_lencois': 720,
               'skin_lencois': 780,
               'frame_frevo': 720,
               'banner_frevo': 780,
               'skin_frevo': 840,
               'frame_boi_bumba': 780,
               'banner_boi_bumba': 840,
               'skin_boi_bumba': 900,
               'frame_egito': 840,
               'banner_egito': 900,
               'skin_egito': 960,
               'frame_estrelada': 900,
               'banner_estrelada': 960,
               'skin_estrelada': 1020,
               'frame_amazonia': 960,
               'banner_amazonia': 1020,
               'skin_amazonia': 1080,
               'name_color_mata': 300,
               'name_color_atlantico': 450,
               'name_color_ipe': 600}
REMOVIDOS_350 = ('music_match_penta', 'playlist_penta')
# Capas so-camarcoin do ciclo 16 (admin pode enviar).
CAPAS_PURAS = {'banner_caramelo': 720, 'banner_oceano': 540,
               'banner_estacoes': 810}


def check(name, ok):
    print('ok   ' if ok else 'FALHA', name)
    assert ok, name


# Versao de credencial rastreada por funcionario (Ciclo 4): o jogo
# exige X-Admin-Cred-Version de funcionario; o helper acompanha a
# versao como o painel faria apos login/criacao/reset/status.
_CRED_VERSIONS = {}


def _registrar_cred(method, path, body, resp):
    rota = path.split('?', 1)[0]
    try:
        dados = resp.get_json(silent=True) or {}
    except Exception:
        dados = {}
    if resp.status_code != 200 or not isinstance(dados, dict):
        return
    if method == 'POST' and rota == '/admin-api/team' \
            and dados.get('totp_secret') and isinstance(body, dict):
        nome = body.get('username')
        if nome:
            _CRED_VERSIONS[nome] = _CRED_VERSIONS.get(nome, 0) + 1
    elif method == 'POST' and rota.startswith('/admin-api/team/') \
            and rota.endswith('/status'):
        nome = rota[len('/admin-api/team/'):-len('/status')]
        _CRED_VERSIONS[nome] = _CRED_VERSIONS.get(nome, 1) + 1
    elif rota.endswith('/auth/verify') and isinstance(
            dados.get('cred_version'), int) and isinstance(body, dict):
        if body.get('username'):
            _CRED_VERSIONS[body['username']] = dados['cred_version']


def signed(client, method, path, operator='Gabriel', role='owner', body=None,
           cred='auto'):
    """Chamada assinada (HMAC) para a API interna, como o painel faz."""
    raw = json.dumps(body).encode() if body is not None else b''
    idem = str(uuid.uuid4()) if body is not None else ''
    ts, nonce = str(int(time.time())), uuid.uuid4().hex
    # Ciclo 4: funcionario assina v2 com a cred_version da sessao
    # (header obrigatorio no jogo); dono e login seguem v1 sem
    # header. cred='auto' usa a versao rastreada, cred=None forca
    # v1 (teste de recusa) e inteiro explicito assina essa versao.
    rota = path.split('?', 1)[0]
    if cred == 'auto':
        dono = os.environ.get('ADMIN_OWNER_USER', 'Gabriel')
        cred = None if (operator.casefold() == dono.casefold()
                        or rota.endswith('/auth/verify')) \
            else _CRED_VERSIONS.get(operator, 1)
    if cred is None:
        canonical = '\n'.join(['v1', method, path, operator, role,
                               '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    else:
        canonical = '\n'.join(['v2', method, path, operator, role, str(cred),
                               '203.0.113.9', idem, ts, nonce,
                               hashlib.sha256(raw).hexdigest()])
    sig = hmac.new(SECRET.encode(), canonical.encode(),
                   hashlib.sha256).hexdigest()
    headers = {'X-Admin-Operator': operator, 'X-Admin-Role': role,
               'X-Operator-IP': '203.0.113.9', 'X-Admin-Timestamp': ts,
               'X-Admin-Nonce': nonce, 'X-Admin-Signature': sig,
               'Content-Type': 'application/json'}
    if idem:
        headers['X-Idempotency-Key'] = idem
    if cred is not None:
        headers['X-Admin-Cred-Version'] = str(cred)
    resp = client.open(path, method=method, data=raw, headers=headers)
    _registrar_cred(method, path, body, resp)
    return resp


def test_catalogo_jogo():
    check('jogo: 104 camarcoin + 57 pentacoin',
          (len(SHOP_ITEMS), len(PENTACOIN_ITEMS)) == (104, 57))
    check('jogo: 143 IDs unicos loja+premium (18 duplos)',
          len(set(SHOP_ITEMS) | set(PENTACOIN_ITEMS)) == 143
          and set(SHOP_ITEMS) & set(PENTACOIN_ITEMS) == set(DUAL))
    check('jogo: precos duplos exatos, razao 90:1',
          all(SHOP_ITEMS[i] == camar and PENTACOIN_ITEMS[i] == penta
              and camar == 90 * penta
              for i, (camar, penta) in DUAL.items()))
    check('jogo: nada removido/renomeado (spot-check do catalogo antigo)',
          SHOP_ITEMS['frame_crown'] == 1200
          and SHOP_ITEMS['banner_grandmaster'] == 1350
          and PENTACOIN_ITEMS['stickers_penta'] == 4
          and PENTACOIN_ITEMS['skin_penta_prism'] == 15
          and all(SHOP_ITEMS[i] == p and i not in PENTACOIN_ITEMS
                  for i, p in CAPAS_PURAS.items()))
    check('jogo: 48 novos puros, precos exatos, fora do penta',
          all(SHOP_ITEMS[i] == pr and i not in PENTACOIN_ITEMS
              and i not in MISSION_ITEMS
              for i, pr in NOVOS_350.items()))
    check('jogo: musica/playlist fora dos tres catalogos',
          all(i not in SHOP_ITEMS and i not in PENTACOIN_ITEMS
              and i not in MISSION_ITEMS for i in REMOVIDOS_350))
    check('jogo: pacotes R$ novos e compra desligada',
          PENTACOIN_PACKS_ENABLED is False
          and PENTACOIN_PACKS_BRL == {490: 5, 990: 11, 1990: 24,
                                      3990: 52, 7990: 110})


def load_painel():
    spec = importlib.util.spec_from_file_location('painel_app', PAINEL_APP)
    panel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(panel)
    return panel


def test_catalogo_painel(panel):
    esperado = ([(i, 'camarcoin') for i in SHOP_ITEMS]
                + [(i, 'pentacoin') for i in PENTACOIN_ITEMS]
                + [(i, 'missao') for i in MISSION_ITEMS])
    obtido = [(i, moeda) for i, _nome, moeda in panel.CATALOG_ITEMS]
    check('painel == jogo: 171 entradas, mesmos IDs e moedas',
          sorted(obtido) == sorted(esperado) and len(obtido) == 171)
    check('painel: 104 camarcoin + 57 pentacoin + 10 missao, 153 IDs',
          sum(1 for _i, m in obtido if m == 'camarcoin') == 104
          and sum(1 for _i, m in obtido if m == 'pentacoin') == 57
          and sum(1 for _i, m in obtido if m == 'missao') == 10
          and len({i for i, _m in obtido}) == 153)
    nomes = {(i, m): nome for i, nome, m in panel.CATALOG_ITEMS}
    check('painel: nomes da colecao nas duas moedas',
          nomes[('skin_carnaval', 'camarcoin')]
          == 'Peças Carnaval (camarcoins)'
          and nomes[('skin_carnaval', 'pentacoin')]
          == 'Peças Carnaval (pentacoins)'
          and nomes[('frame_cafe', 'camarcoin')]
          == 'Moldura Café & Madeira (camarcoins)'
          and nomes[('skin_junina', 'pentacoin')]
          == 'Peças Festa Junina (pentacoins)'
          and nomes[('banner_sakura', 'camarcoin')]
          == 'Capa Sakura (camarcoins)'
          and nomes[('banner_caramelo', 'camarcoin')]
          == 'Capa Cachorro Caramelo'
          and nomes[('banner_estacoes', 'camarcoin')]
          == 'Capa Quatro Estações'
          and nomes[('frame_jardim', 'camarcoin')]
          == 'Moldura Jardim das Abelhas'
          and nomes[('banner_amazonia', 'camarcoin')]
          == 'Capa Amazônia Viva'
          and nomes[('skin_boi_bumba', 'camarcoin')]
          == 'Peças Boi Bumbá'
          and nomes[('name_color_mata', 'camarcoin')]
          == 'Nome Verde-Mata'
          and nomes[('name_color_ipe', 'camarcoin')]
          == 'Nome Roxo Ipê'
          and all(i not in panel.CATALOG_BY_ID
                  for i in REMOVIDOS_350))
    # Moeda do limite de cargo: duplo conta como pentacoin (so dono),
    # igual a API interna; puro segue a moeda dele.
    check('painel: CATALOG_BY_ID fail-closed no item duplo',
          all(panel.CATALOG_BY_ID[i] == 'pentacoin' for i in DUAL)
          and panel.CATALOG_BY_ID['frame_oak'] == 'camarcoin'
          and panel.CATALOG_BY_ID['banner_caramelo'] == 'camarcoin'
          and panel.CATALOG_BY_ID['stickers_penta'] == 'pentacoin'
          and len(panel.CATALOG_BY_ID) == 153)


def test_presente_painel(panel):
    calls = []
    orig = panel._call_game_api

    def fake_call(method, path, body=None, idem_key='', **kw):
        calls.append((method, path, body))
        # 201: criacao de presente e o unico 201 do contrato (Ciclo 3
        # alinhou o _proxy do painel; antes virava erro 502 visual).
        return ({'ok': True, 'gift_id': 7, 'recipient': 'alvo',
                 'gift_type': 'item', 'item_id': body.get('item_id'),
                 'amount': 1, 'expires_at': '2027-01-01'}, 201)

    panel._call_game_api = fake_call
    try:
        def enviar(role, operator, item_id):
            c = panel.app.test_client()
            now = time.time()
            with c.session_transaction() as s:
                s.update(operator=operator, role=role, login_at=now,
                         last_seen=now, is_owner_account=(role == 'owner'),
                         sid=f'sid-{operator}-{time.time_ns()}',
                         role_checked_at=now, cred_version=1,
                         daily_limit=None, cred_fp=panel._owner_cred_fp() if role == 'owner' else None,
                         csrf_token='csrf-ficticio')
            return c.post('/api/players/alvo/gifts',
                          json={'gift_type': 'item', 'amount': 1,
                                'item_id': item_id,
                                'confirm_username': 'alvo',
                                'message': 'oi'},
                          headers={'X-CSRF-Token': 'csrf-ficticio',
                                   'X-Idempotency-Key': 'idem-ficticia'})

        r = enviar('owner', 'Gabriel', 'skin_carnaval')
        check('painel: dono envia item novo (aceito, 201)',
              r.status_code == 201 and len(calls) == 1
              and calls[0][2]['item_id'] == 'skin_carnaval')
        r = enviar('admin', 'chefe1', 'skin_carnaval')
        check('painel: admin recusado no item duplo, sem chamar o jogo',
              r.status_code == 403 and len(calls) == 1)
        r = enviar('support', 'sup1', 'skin_carnaval')
        check('painel: suporte recusado no item novo',
              r.status_code == 403 and len(calls) == 1)
        r = enviar('admin', 'chefe1', 'frame_oak')
        check('painel: admin segue enviando camarcoin puro (regressao)',
              r.status_code == 201 and len(calls) == 2)
        for item_id in ('frame_jardim', 'banner_amazonia',
                        'skin_frevo', 'name_color_mata'):
            r = enviar('admin', 'chefe1', item_id)
            check(f'painel: admin envia novo puro {item_id}',
                  r.status_code == 201)
        r = enviar('support', 'sup1', 'name_color_ipe')
        check('painel: suporte recusado no nome colorido',
              r.status_code == 403)
        antes = len(calls)
        r = enviar('owner', 'Gabriel', 'playlist_penta')
        check('painel: item removido recusado sem chamar o jogo',
              r.status_code == 400 and len(calls) == antes)
    finally:
        panel._call_game_api = orig


def test_presente_jogo():
    from xadrez import app
    c = app.test_client()
    conn = sqlite3.connect(f'{_tmp}/t.db')
    conn.execute("INSERT INTO users (username,password,coins) "
                 "VALUES ('alvo','x',100)")
    conn.commit()
    for nome, cargo in (('chefe1', 'admin'), ('sup1', 'support')):
        r = signed(c, 'POST', '/admin-api/team', body={
            'username': nome, 'role': cargo,
            'password': 'senha-forte-123',
            'daily_gift_limit': 2000 if cargo == 'support' else 25000})
        check(f'jogo: equipe {cargo} criada', r.status_code == 200)

    def presente(operator, role, item_id):
        return signed(c, 'POST', '/admin-api/players/alvo/gifts',
                      operator=operator, role=role, body={
                          'gift_type': 'item', 'amount': 1,
                          'item_id': item_id, 'confirm_username': 'alvo',
                          'message': 'oi', 'valid_days': 30})

    r = presente('Gabriel', 'owner', 'skin_carnaval')
    check('jogo: dono envia item novo (201)', r.status_code == 201)
    r = presente('chefe1', 'admin', 'skin_carnaval')
    check('jogo: admin recusado no item duplo (403)',
          r.status_code == 403)
    r = presente('sup1', 'support', 'skin_carnaval')
    check('jogo: suporte recusado no item novo (403)',
          r.status_code == 403)
    r = presente('chefe1', 'admin', 'frame_oak')
    check('jogo: admin segue enviando camarcoin puro (regressao)',
          r.status_code == 201)
    r = presente('chefe1', 'admin', 'frame_jardim')
    check('jogo: admin envia moldura nova pura (201)',
          r.status_code == 201)
    r = presente('chefe1', 'admin', 'name_color_mata')
    check('jogo: admin envia nome colorido (201)',
          r.status_code == 201)
    r = presente('Gabriel', 'owner', 'music_match_penta')
    check('jogo: dono recusado no item removido', r.status_code == 400)
    gravados = conn.execute(
        "SELECT item_id, sent_by FROM player_gifts ORDER BY id").fetchall()
    check('jogo: so os presentes aceitos foram gravados',
          gravados == [('skin_carnaval', 'Gabriel'),
                       ('frame_oak', 'chefe1'),
                       ('frame_jardim', 'chefe1'),
                       ('name_color_mata', 'chefe1')])


def run():
    test_catalogo_jogo()
    if PAINEL_APP.exists():
        panel = load_painel()
        test_catalogo_painel(panel)
        test_presente_painel(panel)
    else:
        print('SKIP painel: capybara-admin ausente neste checkout '
              '(defina CAPYBARA_ADMIN_DIR); catalogo do painel nao conferido')
    test_presente_jogo()
    print('OK test_beta341_catalogo_contrato')


if __name__ == '__main__':
    run()
