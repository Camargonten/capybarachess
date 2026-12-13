"""Beta 171 (frente backend) — MELHORIAS_300 #100, parcial honesto.

Dominio fechado nesta rodada: numeros de regra do perfil/avatar em
blueprints/user.py (tetos do avatar: data URL 1_400_000, imagem
decodificada 1_048_576, dimensao 4096, IDAT 1_400_000 e folga 1024
da descompressao; nome/bio ate 30 com controle < 32; custo 100 da
troca de nome apos a primeira gratis; musica de fundo 1..4; tetos de
requisicao das 5 rotas /profile/*). Viraram 17 constantes nomeadas
comentadas numa fonte so, com os MESMOS valores; nenhum SQL mudou
(so literais Python e argumentos do decorador de rate limit), entao
o SQL executado e identico ao de antes. Os numeros de formato de
arquivo (offsets/marcadores PNG/JPEG/WebP) ficam: sao especificacao
do formato, nao regra. O item 100 segue aberto: restam loja/promo,
estudos/missoes, custos do social e demais blueprints.

Este teste trava valores/usos, prova que os literais antigos do
dominio sumiram, exercita as fronteiras da validacao estrutural do
PNG (dimensao 4096/4097, IDAT em 1_400_000/1_400_001, saida
descomprimida no teto com folga 1024 e 1 alem) e as rotas reais com
banco descartavel (nome/bio 30/31, controle, custo 100 com saldo
99/100, bgm 0/1/4/5, avatar 4096/4097 e 1 MiB exato/+1, dados
corrompidos texto/BLOB/NULL fail-closed e anonimo recusado).

DATABASE_PATH=/tmp/beta171_backend.db python3 tests/test_beta171_backend.py
"""
import base64
import binascii
import os
import sqlite3
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tests'))
os.environ.setdefault('DATABASE_PATH', '/tmp/beta171_backend.db')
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
    'AVATAR_MAX_DATA_URL_LENGTH': '1_400_000',
    'AVATAR_MAX_RAW_BYTES': '1_048_576',
    'AVATAR_MAX_DIMENSION': '4096',
    'AVATAR_PNG_IDAT_MAX_BYTES': '1_400_000',
    'AVATAR_PNG_DECODED_SLACK_BYTES': '1024',
    'PROFILE_DISPLAY_NAME_MAX_LENGTH': '30',
    'PROFILE_BIO_MAX_LENGTH': '30',
    'PROFILE_TEXT_CONTROL_CHAR_LIMIT': '32',
    'PROFILE_NAME_CHANGE_COST_COINS': '100',
    'PROFILE_BGM_MIN': '1',
    'PROFILE_BGM_MAX': '4',
    'PROFILE_AVATAR_RATE_LIMIT': '10',
    'PROFILE_NAME_RATE_LIMIT': '10',
    'PROFILE_BIO_RATE_LIMIT': '10',
    'PROFILE_SETTINGS_RATE_LIMIT': '20',
    'PROFILE_EQUIP_RATE_LIMIT': '20',
    'PROFILE_RATE_WINDOW_SECONDS': '60',
}
for nome, valor in ESPERADAS.items():
    check(f'{nome} = {valor} ' in user_src or f'{nome} = {valor}\n' in user_src,
          f'constante {nome} = {valor}')
# Usos alem da definicao (contagem de ocorrencias do nome no modulo).
USOS = {
    'AVATAR_MAX_DIMENSION': 7, 'PROFILE_TEXT_CONTROL_CHAR_LIMIT': 3,  # Beta 228: +2 usos no teto do helper Pillow (largura/altura)
    'PROFILE_BGM_MIN': 5, 'PROFILE_BGM_MAX': 3,
    'PROFILE_RATE_WINDOW_SECONDS': 6,
}
for nome, n in USOS.items():
    check(user_src.count(nome) == n, f'uso {nome} x{n} (={user_src.count(nome)})')
for literal in ("len(idat) > 1_400_000", "width <= 4096", "height <= 4096",
                "+ 1024", "len(avatar) <= 1_400_000",
                "len(raw) <= 1_048_576", "dimensions[0] <= 4096",
                "dimensions[1] <= 4096", "len(display_name) > 30",
                "len(bio) > 30", "ord(char) < 32",
                "charged = 0 if changes == 0 else 100",
                "parse_bounded_integer(data.get('bgm_choice'), 1, 4)",
                "max(1, min(4,"):
    check(literal not in user_src, f'literal antigo fora do dominio: {literal}')

import blueprints.user as user_mod  # noqa: E402

for nome, valor in ESPERADAS.items():
    check(getattr(user_mod, nome) == int(valor.replace('_', '')),
          f'valor em runtime {nome}')

# --- fronteiras da validacao estrutural do PNG -------------------------
def chunk(tipo, dados):
    corpo = tipo + dados
    return (struct.pack('>I', len(dados)) + corpo
            + struct.pack('>I', binascii.crc32(corpo) & 0xffffffff))


def png(width, height, idat):
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
            + chunk(b'IDAT', idat) + chunk(b'IEND', b''))


pequeno = zlib.compress(b'\x00' * 10)
check(user_mod._avatar_structure_ok('png', png(4096, 1, pequeno)),
      'PNG largura 4096 aceito na estrutura')
check(not user_mod._avatar_structure_ok('png', png(4097, 1, pequeno)),
      'PNG largura 4097 recusado na estrutura')
check(user_mod._avatar_structure_ok('png', png(1, 4096, pequeno)),
      'PNG altura 4096 aceito na estrutura')
check(not user_mod._avatar_structure_ok('png', png(1, 4097, pequeno)),
      'PNG altura 4097 recusado na estrutura')
check(not user_mod._avatar_structure_ok('png', png(0, 1, pequeno)),
      'PNG largura 0 recusado na estrutura')
# IDAT exatamente no teto (fluxo zlib valido + enchimento ignorado na
# descompressao) passa; 1 byte alem cai no teto antes de descomprimir.
idat_no_teto = pequeno + b'\x00' * (1_400_000 - len(pequeno))
check(user_mod._avatar_structure_ok('png', png(1, 1, idat_no_teto)),
      'IDAT de 1_400_000 bytes aceito')
check(not user_mod._avatar_structure_ok('png', png(1, 1, idat_no_teto + b'\x00')),
      'IDAT de 1_400_001 bytes recusado')
# Folga de 1024: 1x1 tem teto 1*(1+4)+1024 = 1029 de saida.
check(user_mod._avatar_structure_ok(
    'png', png(1, 1, zlib.compress(b'\x00' * 1029))),
    'saida descomprimida em 1029 (teto com folga 1024) aceita')
check(not user_mod._avatar_structure_ok(
    'png', png(1, 1, zlib.compress(b'\x00' * 1030))),
    'saida descomprimida em 1030 recusada')

# --- rotas reais com banco descartavel ---------------------------------
from _csrf_client import install  # noqa: E402
from xadrez import create_app  # noqa: E402

app = install(create_app())
app.config['TESTING'] = True
alice = app.test_client()
check(alice.post('/register', json={
    'username': 'alice171', 'password': 'senha-forte-171'}).status_code == 200,
    'registro alice171')
db = sqlite3.connect(DB_PATH)
db.row_factory = sqlite3.Row


def ex(sql, params=()):
    db.execute(sql, params)
    db.commit()


def campo(coluna):
    return db.execute(
        f"SELECT {coluna} v FROM users WHERE username='alice171'"
    ).fetchone()['v']


# Nome: 30 aceito (primeira troca gratis), 31 e controle recusados.
r = alice.post('/profile/name', json={'display_name': 'A' * 30})
check(r.status_code == 200 and r.get_json()['charged'] == 0,
      'nome de 30 caracteres aceito, primeira troca gratis')
check(alice.post('/profile/name', json={
    'display_name': 'B' * 31}).status_code == 400,
    'nome de 31 caracteres recusado')
check(alice.post('/profile/name', json={
    'display_name': 'Nome\x1fRuim'}).status_code == 400,
    'nome com caractere de controle (ord 31) recusado')
# Segunda troca custa 100: saldo 99 nao paga, 100 paga e zera.
ex("UPDATE users SET coins=99 WHERE username='alice171'")
check(alice.post('/profile/name', json={
    'display_name': 'Novo Nome'}).status_code == 400,
    'segunda troca com 99 moedas recusada')
ex("UPDATE users SET coins=100 WHERE username='alice171'")
r = alice.post('/profile/name', json={'display_name': 'Novo Nome'})
d = r.get_json()
check(r.status_code == 200 and d['charged'] == 100 and d['coins'] == 0,
      'segunda troca com 100 moedas cobra exatamente 100')
# Corrompido fail-closed: coins texto/BLOB nao paga a troca seguinte.
for podre in ('lixo', sqlite3.Binary(b'lixo'), None):
    ex("UPDATE users SET coins=? WHERE username='alice171'", (podre,))
    check(alice.post('/profile/name', json={
        'display_name': 'Outro Nome'}).status_code == 400,
        f'coins corrompido {type(podre).__name__} nao paga troca de nome')
check(alice.post('/profile/name', json={
    'display_name': ['x']}).status_code == 400,
    'nome nao-texto recusado')

# Bio: 30 aceita, 31 e controle recusados, nao-texto recusado.
check(alice.post('/profile/bio', json={'bio': 'b' * 30}).status_code == 200,
      'bio de 30 caracteres aceita')
check(alice.post('/profile/bio', json={'bio': 'b' * 31}).status_code == 400,
      'bio de 31 caracteres recusada')
check(alice.post('/profile/bio', json={
    'bio': 'bio\x1fruim'}).status_code == 400,
    'bio com caractere de controle recusada')
check(alice.post('/profile/bio', json={'bio': 42}).status_code == 400,
    'bio nao-texto recusada')

# Musica de fundo: faixa 1..4 nas bordas, fora e lixo recusados.
for valor, esperado in ((1, 200), (4, 200), (0, 400), (5, 400),
                        ('lixo', 400), (True, 400), (None, 400)):
    check(alice.post('/profile/settings', json={
        'bgm_choice': valor}).status_code == esperado,
        f'bgm_choice {valor!r} -> {esperado}')
# Gravado corrompido/fora da faixa volta saneado na resposta (1..4).
for podre, esperado in (('lixo', 1), (sqlite3.Binary(b'lixo'), 1),
                        (None, 1), (0, 1), (-5, 1), (99, 4)):
    ex("UPDATE users SET bgm_choice=? WHERE username='alice171'", (podre,))
    r = alice.post('/profile/settings', json={'show_seal': True})
    check(r.status_code == 200 and r.get_json()['bgm_choice'] == esperado,
          f'bgm gravado {podre!r} volta como {esperado}')

# Avatar: dimensao 4096 aceita, 4097 recusada; 1 MiB exato aceito,
# 1 byte alem recusado; data URL gigante e nao-texto recusados.
def data_url(raw):
    return 'data:image/png;base64,' + base64.b64encode(raw).decode('ascii')


# Beta 228: pela rota o PNG precisa decodificar de verdade — o
# sintetico png(4096,1) so passava na estrutura (IDAT de 10 bytes
# nao sustenta 4096 pixels). Gera um 4096x1 real com Pillow; a
# miniatura gravada sai 512x1, o aceite e o que esta em prova.
from PIL import Image as _PILImage171
import io as _io171
_buf171 = _io171.BytesIO()
_PILImage171.new('RGB', (4096, 1), (10, 20, 30)).save(_buf171, 'PNG')
check(alice.post('/profile/avatar', json={
    'avatar': data_url(_buf171.getvalue())}).status_code == 200,
    'avatar 4096x1 aceito')
check(alice.post('/profile/avatar', json={
    'avatar': data_url(png(4097, 1, pequeno))}).status_code == 400,
    'avatar 4097x1 recusado')
base = png(1, 1, pequeno)
enchimento = 1_048_576 - len(base)
# Enche dentro do IDAT (fluxo valido + zeros) ate o total exato.
idat_cheio = pequeno + b'\x00' * enchimento
raw_no_teto = png(1, 1, idat_cheio)
check(len(raw_no_teto) == 1_048_576, 'montagem do avatar de 1 MiB exato')
check(alice.post('/profile/avatar', json={
    'avatar': data_url(raw_no_teto)}).status_code == 200,
    'avatar de 1_048_576 bytes aceito')
check(alice.post('/profile/avatar', json={
    'avatar': data_url(png(1, 1, idat_cheio + b'\x00'))}).status_code == 400,
    'avatar de 1_048_577 bytes recusado')
check(alice.post('/profile/avatar', json={
    'avatar': 'data:image/png;base64,' + 'A' * 1_400_000}).status_code == 400,
    'data URL acima de 1_400_000 recusado')
for podre in (['x'], 42, None, {'a': 1}):
    check(alice.post('/profile/avatar', json={
        'avatar': podre}).status_code == 400,
        f'avatar nao-texto {type(podre).__name__} recusado')
check(campo('avatar') != '', 'avatar valido segue gravado apos recusas')

# Anonimo: perfil inteiro continua fechado.
anon = app.test_client()
for rota, corpo, esperado in (
        ('/profile/avatar', {'avatar': ''}, 401),
        ('/profile/name', {'display_name': 'X'}, 401),
        ('/profile/bio', {'bio': 'x'}, 401),
        ('/profile/settings', {'bgm_choice': 2}, 401),
        ('/profile/equip', {'item': 'frame_x'}, 401)):  # guarda global de auth
    check(anon.post(rota, json=corpo).status_code == esperado,
          f'anonimo em {rota} -> {esperado}')

print()
if errors:
    print(f'{len(errors)} FALHA(S)')
    sys.exit(1)
print('TODOS OS TESTES PASSARAM')
