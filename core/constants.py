"""Constantes de regra do jogo: ritmos, loja, missões, selos, bots e
promos. Mudou regra de produto? É aqui (e nos testes), não espalhado
pelos blueprints.
"""
import unicodedata
import hashlib
import logging
import re
import os
import time
from typing import NamedTuple

logger = logging.getLogger("capybara_constants")

# Beta 155 (MELHORIAS_300 #44): a calibracao 1 contra bots foi
# removida de vez (decisao do dono: rating inicial 400, calibra
# jogando). Nao ha flag para religar: sem codigo morto atras dela.

# Beta 137 (300#153): conta nova nasce igual no cadastro com senha e
# no Google — moedas/rating iniciais numa fonte só, sem literal
# repetido nos dois cadastros divergir com o tempo.
NEW_ACCOUNT_COINS = 100
NEW_ACCOUNT_RATING = 400

# Beta 158 (MELHORIAS_300 #41/#95): FEN da posicao inicial numa fonte
# so. Antes o literal estava copiado em 6 INSERTs de partida
# (game/social) e no DEFAULT da coluna games.fen; agora os INSERTs
# passam INITIAL_FEN como parametro e o DDL interpola a mesma
# constante -- valor gravado identico, sem mudar colunas nem semantica.
INITIAL_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'


def mark_new_account_welcome(conn, username, coins=NEW_ACCOUNT_COINS):
    """Grava a marca das moedas iniciais (anti-farm de 24 h).

    Beta 137 (300#153): mesma marca `welcome_coins:<nick>` =
    `<instante>:<moedas>` que blueprints/social.py lê para travar
    doar/presentear as moedas iniciais; antes cada cadastro montava
    a chave e o valor na mão. Roda na transação do chamador (conn
    já aberta), sem commit próprio."""
    conn.execute(
        "INSERT INTO server_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (f"welcome_coins:{username.casefold()}",
         f"{time.time():.3f}:{coins}"))

# Beta 138 (500#216/#217): fonte unica dos bots oficiais 1-12
# (numero, nome, rating, selo). Criacao, restore, selo e classico
# derivam daqui; antes cada caminho tinha tabela propria e o
# Rafachess (12) existia so em algumas, divergindo em silencio.
OFFICIAL_BOTS = (
    (1, 'Capivarão', 500, 'C'), (2, 'Pirata', 1000, 'P'),
    (3, 'Marinheiro', 1500, 'M'), (4, 'Governador', 2100, 'G'),
    (5, 'Imperador', 2150, 'I'), (6, 'Pedro', 2300, 'NM'),
    (7, 'Dill', 2400, 'FM'), (8, 'Erick', 2500, 'IM'),
    (9, 'Anonimus', 2700, 'GM'), (10, 'Camargo', 2850, 'SP'),
    (11, 'Fish', 3000, 'ST'),
    # Beta 346 (pedido do Gabriel): Rafachess (12) e Mendes (13)
    # seguem bots jogaveis, mas SEM selo/premiacao (RF/MD removidos
    # de vez; era resto pela metade). Selo vazio = partida sem
    # bot_seal, sem titulo, sem progresso de selo.
    # Rafachess 1900 -> 2300 (pedido do Gabriel): mesma faixa do
    # Pedro (6) e da Molina Veloz (bonus classico). A forca deriva
    # deste rating (core/engine.py: UCI_Elo = rating, tier/tempo de
    # pensamento pelo rating), entao sobe a forca de verdade, nao
    # so o numero exibido. Continua SEM selo/premiacao RF.
    (12, 'Rafachess', 2300, ''), (13, 'Mendes, rei deles', 1967, ''),
)
OFFICIAL_BOT_NAMES = {number: name for number, name, _r, _s in OFFICIAL_BOTS}
OFFICIAL_BOT_RATINGS = {number: rating for number, _n, rating, _s in OFFICIAL_BOTS}
BOT_SEAL_BY_NUMBER = {number: seal for number, _n, _r, seal in OFFICIAL_BOTS}
BOT_NUMBER_BY_SEAL = {seal: number for number, _n, _r, seal in OFFICIAL_BOTS if seal}
BOT_SEALS = {seal: name for _number, name, _r, seal in OFFICIAL_BOTS if seal}
# Selos retirados (Beta 346): linha antiga em achievements/vitrine
# e apagada na subida (core/db.py) e filtrada em toda leitura ate
# la; nao vira outra premiacao nem conta em diploma/ranking.
REMOVED_BOT_SEALS = frozenset({'MD', 'RF'})

# Beta 346 (pedido do Gabriel): a "Capivara Guia" E o Camargo.
# Identidade unica do guia = bot oficial 10 (2850, selo SP): o
# mascote do tutorial/falas/Kids/gambitos e o bot da grade sao a
# mesma pessoa, sem bot duplicado. Quem ja venceu o Camargo ja
# tem o titulo de quem venceu o guia (SP); progresso intacto.
GUIDE_BOT_NUMBER = 10
GUIDE_NAME = OFFICIAL_BOT_NAMES[GUIDE_BOT_NUMBER]
GUIDE_RATING = OFFICIAL_BOT_RATINGS[GUIDE_BOT_NUMBER]
GUIDE_SEAL = BOT_SEAL_BY_NUMBER[GUIDE_BOT_NUMBER]

# Beta 294 (auditoria de economia, relato do Gabriel 18:56):
# impressao confirmada -- loja inteira custava 5.700 e so as
# missoes unicas pagam 6.019; jogador ativo (~50/dia: missoes do
# dia ~38 + vitorias) comprava o item mais caro (450) em ~9 dias.
# Reajuste proporcional por faixa: <100 x1,5; 100-199 x2;
# 200-299 x2,5; >=300 x3 (raros sobem mais). Novo total 14.410,
# mediana 430, teto 1.350. Saldo e itens ja comprados intactos.
SHOP_ITEMS = {
    'frame_oak': 90, 'frame_bronze': 120, 'frame_steel': 200, 'frame_marble': 260,
    'frame_royal': 320, 'frame_ruby': 500, 'frame_emerald': 600, 'frame_sapphire': 700,
    'frame_obsidian': 1020, 'frame_crown': 1200, 'banner_pawn': 30, 'banner_knight': 80,
    'banner_bishop': 120, 'banner_rook': 260, 'banner_queen': 360, 'banner_king': 550,
    'banner_check': 700, 'banner_mate': 960, 'banner_knights': 1140, 'banner_grandmaster': 1350,
    'skin_emerald': 240, 'skin_ice': 320, 'skin_sunset': 500,
    'skin_wood': 280, 'skin_candy': 360, 'skin_neon': 600, 'skin_pixel': 650, 'skin_gold': 900,
    # Ciclo 2 (adendo; contrato Beta 341): colecao brasileira preco
    # duplo (camarcoins OU pentacoins, razao 90:1; penta em
    # core/pentacoin.py). Presente do painel: como o ID consta como
    # pentacoin, so o dono/co-dono envia (admin/suporte recusados).
    'frame_rio': 360, 'banner_rio': 450, 'skin_rio': 540,
    'frame_pantanal': 540, 'banner_pantanal': 630, 'skin_pantanal': 720,
    'frame_cafe': 720, 'banner_cafe': 810, 'skin_cafe': 900,
    'frame_carnaval': 990, 'banner_carnaval': 1080, 'skin_carnaval': 1170,
    # Ciclo 8 (arte): conjunto Festa Junina, preco duplo no
    # degrau de entrada (90 camarcoins = 1 pentacoin).
    'frame_junina': 450, 'banner_junina': 540, 'skin_junina': 630,
    # Ciclo 9 (arte): conjunto Sakura, preco duplo proposto
    # 810/900/990 (9/10/11 pentacoins) -- decisao do Gabriel
    # a confirmar, como o degrau do Junina. Duplos contam como
    # pentacoin no presente do painel (so dono/co-dono).
    'frame_sakura': 810, 'banner_sakura': 900, 'skin_sakura': 990,
    # Ciclo 5 (arte): capas novas so em camarcoins (admin pode
    # enviar no presente do painel).
    'banner_caramelo': 720, 'banner_oceano': 540, 'banner_estacoes': 810,
    # Rodada 350: 15 conjuntos novos (moldura/capa/pecas) + 3 nomes
    # coloridos, SO camarcoins (nada em PENTACOIN_ITEMS: presente do
    # painel liberado p/ admin). Degrau de 60: moldura X, capa X+60,
    # pecas X+120; conjuntos de 120 a 960 na moldura.
    'frame_jardim': 120, 'banner_jardim': 180, 'skin_jardim': 240,
    'frame_biblioteca': 180, 'banner_biblioteca': 240, 'skin_biblioteca': 300,
    'frame_farol': 240, 'banner_farol': 300, 'skin_farol': 360,
    'frame_varzea': 300, 'banner_varzea': 360, 'skin_varzea': 420,
    'frame_cerrado': 360, 'banner_cerrado': 420, 'skin_cerrado': 480,
    'frame_serra': 420, 'banner_serra': 480, 'skin_serra': 540,
    'frame_sertao': 480, 'banner_sertao': 540, 'skin_sertao': 600,
    'frame_capoeira': 540, 'banner_capoeira': 600, 'skin_capoeira': 660,
    'frame_maria_fumaca': 600, 'banner_maria_fumaca': 660, 'skin_maria_fumaca': 720,
    'frame_lencois': 660, 'banner_lencois': 720, 'skin_lencois': 780,
    'frame_frevo': 720, 'banner_frevo': 780, 'skin_frevo': 840,
    'frame_boi_bumba': 780, 'banner_boi_bumba': 840, 'skin_boi_bumba': 900,
    'frame_egito': 840, 'banner_egito': 900, 'skin_egito': 960,
    'frame_estrelada': 900, 'banner_estrelada': 960, 'skin_estrelada': 1020,
    'frame_amazonia': 960, 'banner_amazonia': 1020, 'skin_amazonia': 1080,
    # Nome colorido (slot name, active_name_effect): cor solida.
    'name_color_mata': 300, 'name_color_atlantico': 450, 'name_color_ipe': 600,
    # Rodada 350 (frente extra): utilidades em camarcoins
    # (core/utilities.py). Consumivel/temporario nao entra no
    # inventario; permanente entra como o resto da loja.
    'util_name_voucher': 80, 'util_gift_fee_voucher': 40,
    'util_bio_long': 300, 'util_status_30d': 150,
    'util_notebook': 250, 'util_favorite_games': 200,
    'util_vault': 180,
}

# Rodada 350: slot de nome (active_name_effect). Cor solida nova
# (camarcoins) + brilho penta no mesmo slot: equipar um troca o
# outro; desequipar volta ao nome comum sem perder posse.
NAME_EFFECT_ITEMS = frozenset({
    'name_effect_penta', 'name_color_mata',
    'name_color_atlantico', 'name_color_ipe',
})

# Ritmos de jogo aceitos pelo servidor: "inicial,incremento" (segundos) -> (inicial, incremento).
# Fonte única: criação de partida, fila rankeada, desafios, clubes e restauração leem esta tabela.
# Para liberar um ritmo novo, acrescente aqui e o botão/opção correspondente em index.html.
TIME_CONTROLS = {
    '60,0': (60, 0), '60,1': (60, 1), '120,0': (120, 0), '120,1': (120, 1),
    '180,0': (180, 0), '180,2': (180, 2), '300,0': (300, 0),
    '600,0': (600, 0), '600,3': (600, 3), '600,5': (600, 5),
    '900,10': (900, 10), '1800,0': (1800, 0), '1800,30': (1800, 30),
}
DEFAULT_TIME_CONTROL = '180,2'


def parse_time_control(value):
    """Ritmo pronto ou personalizado: "segundos_iniciais,acréscimo".

    Personalizado aceita de 10 segundos a 2 horas iniciais e acréscimo
    de 0 a 60 segundos por lance, sem passar do tempo inicial (Beta 131,
    500#178: "10,60" recusado, "60,60" aceito; ritmos prontos intactos).
    Retorna (inicial, acréscimo) ou None.
    """
    if not isinstance(value, str):
        return None
    if value in TIME_CONTROLS:
        return TIME_CONTROLS[value]
    # Beta 95: formato canônico — int() aceitava '1_0', '+60' e espaços.
    match = re.fullmatch(r'(\d{1,4}),(\d{1,2})', value)
    if not match:
        return None
    initial, increment = int(match.group(1)), int(match.group(2))
    if 10 <= initial <= 7200 and 0 <= increment <= min(60, initial):  # Beta 131 (500#178)
        return initial, increment
    return None


def is_preset_time_control(value):
    """True se o ritmo e um dos prontos (TIME_CONTROLS).

    Beta 292 (regra do Gabriel): tempo PERSONALIZADO so existe em
    convite de desafio direto (dentro do jogo) e em desafio por
    link. Bot, Bermuda, fila ranqueada, clube e restore so aceitam
    ritmo pronto -- o servidor recusa o personalizado fora dos
    dois fluxos de desafio, sem confiar no cliente.
    """
    return canonical_time_control(value) in TIME_CONTROLS


def canonical_time_control(value):
    """Forma unica do ritmo ('060,00' -> '60,0') ou None se invalido.

    Beta 127 (500#177): a fila comparava a string crua, entao o mesmo
    ritmo com zeros a esquerda nunca pareava com a forma normal.
    """
    parsed = parse_time_control(value)
    return f"{parsed[0]},{parsed[1]}" if parsed else None

# Itens EXCLUSIVOS de missão (não aparecem para compra): item -> (nome, id da missão, raridade).
# Mais rara = missão mais difícil. O item é entregue ao resgatar a missão.
MISSION_ITEMS = {
    'skin_capy': ('Capivaras Reais', 31, 'Comum'),
    'skin_meme': ('Memes', 32, 'Rara'),
    'skin_galaxy': ('Galáxia', 33, 'Épica'),
    'skin_magma': ('Magma', 34, 'Lendária'),
    'skin_prism': ('Prisma', 35, 'Mítica'),
    'banner_capyking': ('Capivara Rei', 36, 'Comum'),
    'banner_memes': ('Mural de Memes', 37, 'Rara'),
    'banner_galaxy': ('Galáxia', 38, 'Épica'),
    'banner_lava': ('Trono de Lava', 39, 'Lendária'),
    'banner_divine': ('Capivara Divina', 40, 'Mítica'),
    # ITENS_MISSAO_FIM
}
MISSION_ITEM_BY_MISSION = {_mid: _item for _item, (_n, _mid, _r) in MISSION_ITEMS.items()}

# Beta 151 (500#134): as promos escassas (uso global limitado) nao
# ficam mais em texto puro no fonte — quem le o repositorio nao
# resgata o codigo de 4 usos. No fonte vai so o SHA-256 do codigo
# legado; o resgate compara o hash do que foi digitado e grava em
# promo_redemptions a chave de armazenamento (o proprio hash), nunca
# o codigo. Resgate legitimo nao muda: quem tem o codigo continua
# resgatando, e linhas legadas em texto puro sao migradas no boot
# (core/db.py) e tambem casam na conferencia do resgate.
# Rotacao: PROMO_CODE_BONUS_CAPIVARA / PROMO_CODE_NATAL no ambiente
# (Render) trocam o codigo aceito por um novo de 12+ caracteres sem
# tocar no fonte; o codigo antigo para de valer na hora e os limites
# (global e por conta) seguem contando na mesma chave, entao rotacao
# nao rearma premio ja resgatado. Env curta/colidindo e recusada com
# erro no log e o codigo legado segue valendo (typo no painel nao
# derruba a promo). O valor nunca vai ao log.


def promo_storage_key(code):
    """Chave opaca de um codigo promo (hash, nunca o texto puro)."""
    return 'sha256:' + hashlib.sha256(
        str(code or '').strip().lower().encode('utf-8')).hexdigest()


# slug interno -> (hash do codigo legado, env de rotacao, regra)
_SCARCE_PROMOS = {
    'bonus_capivara': ('sha256:88ad1c3fa943eebf4d54454bf618e30a3ce362afe26dc50e89f6d56f6659fa55', 'PROMO_CODE_BONUS_CAPIVARA', {
        'type': 'coins',
        'amount': 100,
        'max_global_uses': 40,
        'admin_only': False,
        'description': '+100 Camarcoins de Bônus da Capivara'
    }),
    'natal': ('sha256:59882576f21121a1b17e5675eb5f87f60fa25dc75f84b475e9977c0e7c2fd774', 'PROMO_CODE_NATAL', {
        'type': 'coins',
        'amount': 1000,
        'max_global_uses': 4,
        'admin_only': False,
        # Beta 72: a descrição prometia um selo de Natal que nunca era
        # entregue (e seria revogado no boot por revoke_unearned_seals,
        # que só mantém selos de bot com vitórias). Promete só as moedas.
        'description': '+1000 Moedas de Natal'
    }),
}

# PROMO_CODES: chave de armazenamento -> regra. Promo escassa entra
# pela chave-hash; codigo injetado em tempo de execucao (testes) pode
# entrar em texto puro e continua aceito por find_promo_code.
PROMO_CODES = {}
# hash do codigo ACEITO -> (chave de armazenamento, regra). Na
# rotacao por env os dois diferem: aceita o novo, conta no antigo.
_PROMO_BY_ACCEPTED_HASH = {}
for _slug, (_legacy_hash, _env_name, _cfg) in _SCARCE_PROMOS.items():
    _accepted = _legacy_hash
    _env_code = os.environ.get(_env_name, '').strip().lower()
    if _env_code and len(_env_code) < 12:
        logger.error(
            "%s com menos de 12 caracteres; rotacao NAO ativada e o "
            "codigo atual segue valendo. Troque por um codigo de pelo "
            "menos 12 caracteres.", _env_name)
    elif _env_code:
        _env_hash = promo_storage_key(_env_code)
        if _env_hash in _PROMO_BY_ACCEPTED_HASH:
            logger.error(
                "%s colide com outra promo escassa; rotacao NAO "
                "ativada. Troque o codigo no ambiente.", _env_name)
        else:
            _accepted = _env_hash
    _cfg = dict(_cfg, _storage_key=_legacy_hash)
    PROMO_CODES[_legacy_hash] = _cfg
    _PROMO_BY_ACCEPTED_HASH[_accepted] = (_legacy_hash, _cfg)
del _slug, _legacy_hash, _env_name, _cfg, _accepted, _env_code


def find_promo_code(code):
    """(chave de armazenamento, regra) do codigo digitado, ou None.

    Aceita promo escassa/ADM pelo hash (sem texto puro no fonte) e
    codigo injetado em PROMO_CODES em texto puro (testes/legado). A
    chave devolvida e o que vai para promo_redemptions: hash nas
    promos reais, para vazamento do banco nao revelar codigo vivo.
    """
    normalized = str(code or '').strip().lower()
    if not normalized:
        return None
    found = _PROMO_BY_ACCEPTED_HASH.get(promo_storage_key(normalized))
    if found:
        return found
    cfg = PROMO_CODES.get(normalized)
    if cfg is not None:
        return cfg.get('_storage_key', normalized), cfg
    return None


def limited_promo_storage_keys():
    """Chaves de armazenamento das promos de uso global limitado.

    Reset de conta preserva essas linhas (limite global vale apos o
    reset); a lista sai daqui para nao divergir do resgate.
    """
    return [cfg.get('_storage_key', key)
            for key, cfg in PROMO_CODES.items()
            if cfg.get('max_global_uses') is not None]


def promo_storage_hashes():
    """Hashes conhecidos p/ migrar resgate legado em texto puro."""
    return {key for key in limited_promo_storage_keys()
            if key.startswith('sha256:')}


def scarce_promo_storage_keys():
    """Beta 297: chaves das promos PUBLICAS escassas (sem o ADM).

    limited_promo_storage_keys inclui o unlock_all (uso global 1);
    para detectar quem resgatou o codigo ADM pela linha em
    promo_redemptions e preciso excluir so as publicas."""
    return [cfg['_storage_key'] for cfg in PROMO_CODES.values()
            if cfg.get('type') == 'coins' and cfg.get('_storage_key')]


# Código de liberação total (catálogo + 2000 moedas), de uso único. Vem só da variável de ambiente
# ADM_PROMO_CODE (Render), nunca do código-fonte. Não concede privilégio de administrador.
_ADM_PROMO_CODE = os.environ.get('ADM_PROMO_CODE', '').strip().lower()
if len(_ADM_PROMO_CODE) >= 2 and _ADM_PROMO_CODE[0] == _ADM_PROMO_CODE[-1] \
        and _ADM_PROMO_CODE[0] in '\'"':
    _ADM_PROMO_CODE = _ADM_PROMO_CODE[1:-1].strip()  # colagem entre aspas
if _ADM_PROMO_CODE and find_promo_code(_ADM_PROMO_CODE):
    # Beta 111 (#177): colisão com código público NÃO descarta o
    # unlock_all em silêncio nem o entrega a quem digitar o código
    # público primeiro — mantém o público e grita no log para o dono
    # trocar o ADM_PROMO_CODE no Render. Beta 151: a colisao e
    # conferida pelo hash (find_promo_code), sem texto puro no fonte.
    logger.error("ADM_PROMO_CODE colide com código promocional público; "
                 "unlock_all NÃO ativado. Troque o ADM_PROMO_CODE.")
elif ''.join(
        ch for ch in unicodedata.normalize('NFKD', _ADM_PROMO_CODE)
        if ch.isalnum() and not unicodedata.combining(ch)) in (
        'escolhaumcodigosecreto', 'troqueporumcodigosecreto'):
    # Exemplo publico do .env.example descomentado sem trocar: o
    # primeiro a resgatar levaria o unlock_all. Recusa com grito.
    logger.error("ADM_PROMO_CODE esta com o valor de exemplo publico; "
                 "unlock_all NAO ativado. Troque o ADM_PROMO_CODE.")
elif _ADM_PROMO_CODE and len(_ADM_PROMO_CODE) < 16:
    # Beta 134 (500#82): codigo curto e adivinhavel (unlock_all de
    # uso unico nao pode depender de segredo de poucos caracteres).
    # Recusado com o mesmo grito no log da colisao acima; o dono
    # troca por um codigo de 16+ caracteres no Render. O valor em
    # si nunca vai ao log.
    logger.error("ADM_PROMO_CODE com menos de 16 caracteres; "
                 "unlock_all NAO ativado. Troque o ADM_PROMO_CODE "
                 "por um codigo de pelo menos 16 caracteres.")
elif _ADM_PROMO_CODE:
    # Beta 151 (500#134): a chave em PROMO_CODES segue o codigo do
    # ambiente (compatibilidade), mas o resgate grava so o hash
    # (_storage_key) — banco vazado nao entrega o unlock_all vivo.
    _adm_cfg = {
        'type': 'unlock_all',
        'max_global_uses': 1,
        'set_coins': 2000,
        'description': 'Desbloqueia todo o catálogo da loja para uma única conta',
        '_storage_key': promo_storage_key(_ADM_PROMO_CODE),
    }
    PROMO_CODES[_ADM_PROMO_CODE] = _adm_cfg
    _PROMO_BY_ACCEPTED_HASH[_adm_cfg['_storage_key']] = (
        _adm_cfg['_storage_key'], _adm_cfg)
    del _adm_cfg

CLAN_BADGES = {
    1: {"name": "Capivara Dourada"},
    2: {"name": "Lâminas Cruzadas"},
    3: {"name": "Coroa Real"},
    4: {"name": "Fortaleza de Pedra"},
    5: {"name": "Águia Estrategista"},
    6: {"name": "Lobo das Sombras"},
    7: {"name": "Dragão Lendário"},
    8: {"name": "Relâmpago Tático"},  # Beta 44: brasão desenhado em SVG pela tela; sem glifo de emoji
    9: {"name": "Diamante Mestre"},
    10: {"name": "Leão Imperial"}
}

CLASSIC_LEGENDS = [
    "Mágnus Carlão", "Hikaru Nakamurão", "Fabão Caruano", "Arjun Erigaizinho", "Gukesito Domaraju", "Pragga Nandinha",
    "Nodirbeque Abdusatão", "Aliresa Firuzinha", "Ian Nepomnicho", "Uei Ií", "Anish Girão", "Wesley Sozinho",
    "Levão Aronião", "Maxime Vaquê-Lagrava", "Dingue Lirão", "Vladimir Crâmnico", "Garry Casparrão", "Anatoli Carpão",
    "Capivarablanca", "Mikhail Talvez", "Bobby Pescador", "Judite Pólgara", "Ou Ifã", "Konerú Humpinha",
    "Ju Uenjun", "Alexandra Gorriachinha", "Katerina Lagoa", "Tan Chongüi", "Nana Zagnidinha", "Pia Cramlinha",
]
OLD_CLASSIC_LEGENDS = [
    "Magnus Carlsen", "Hikaru Nakamura", "Fabiano Caruana", "Arjun Erigaisi", "Gukesh Dommaraju", "R Praggnanandhaa",
    "Nodirbek Abdusattorov", "Alireza Firouzja", "Ian Nepomniachtchi", "Wei Yi", "Anish Giri", "Wesley So",
    "Levon Aronian", "Maxime Vachier-Lagrave", "Ding Liren", "Vladimir Kramnik", "Garry Kasparov", "Anatoly Karpov",
    "José Raúl Capablanca", "Mikhail Tal", "Bobby Fischer", "Judit Polgar", "Hou Yifan", "Koneru Humpy",
    "Ju Wenjun", "Aleksandra Goryachkina", "Kateryna Lagno", "Tan Zhongyi", "Nana Dzagnidze", "Pia Cramling",
]

# Classico usa os oficiais 1-11 (sem Rafachess), derivados da
# fonte unica acima (Beta 138, 500#216).
CLASSIC_OFFICIAL_BOTS = [(name, rating) for _number, name, rating, _seal
                         in OFFICIAL_BOTS[:11]]
# Beta 349 (pedido do Gabriel): oficial pelo catalogo Bermuda
# (classico 31-41, depois das 30 lendas) e o MESMO bot oficial e
# conta para o titulo. Mapa unico classico -> selo (e volta), usado
# na criacao da partida, na contagem de vitoria limpa e no backfill.
# Lenda (1-30), bonus (701+) e Rafachess/Mendes seguem sem selo.
CLASSIC_SEAL_BY_NUMBER = {
    len(CLASSIC_LEGENDS) + _number: _seal
    for _number, _name, _rating, _seal in OFFICIAL_BOTS[:11]
}
CLASSIC_NUMBER_BY_SEAL = {seal: number
                          for number, seal in CLASSIC_SEAL_BY_NUMBER.items()}

# Original parodies inspired by public chess personalities; these are not real-player
# accounts and are intentionally excluded from the five calibration opponents.
CLASSIC_BONUS_BOTS = [
    ("Guilhermão do Grau", 1750),
    ("Kri-Kri do Tabuleiro", 2500),
    ("Supi Supimpa", 2600),
    ("Leitão de Ataque", 2500),
    ("Fier Relâmpago", 2450),
    ("Molina Veloz", 2300),
    ("Lucas Mitológico", 2400),
    ("Alien de Gotham", 2500),
    ("Júlia Alvoredo", 2350),
    ("Dama Safira", 2200),
    ("Rainha do Brasil", 2250),
]
CLASSIC_BOT_NUMBER_MAX = 700 + len(CLASSIC_BONUS_BOTS)

CLASSIC_FIRST_NAMES = {
    "pt": ["Ana", "Beatriz", "Camila", "Diego", "Eduardo", "Fernanda", "Gabriel", "Helena", "Igor", "Julia"],
    "en": ["Ava", "Emily", "Grace", "Henry", "Jack", "Liam", "Mia", "Noah", "Olivia", "William"],
    "es": ["Ana", "Carlos", "Carmen", "Diego", "Elena", "Javier", "Lucía", "Mateo", "Sofía", "Valentina"],
    "fr": ["Amélie", "Antoine", "Camille", "Chloé", "Émile", "Hugo", "Juliette", "Léa", "Louis", "Manon"],
    "ru": ["Aleksandr", "Mikhail", "Ivan", "Dmitry", "Daniil", "Anna", "Maria", "Elena", "Daria", "Sofia"],
    "de": ["Lukas", "Leon", "Finn", "Jonas", "Elias", "Mia", "Emma", "Hannah", "Sophia", "Anna"],
    "hi": ["Aarav", "Vihaan", "Vivaan", "Reyansh", "Aditya", "Ananya", "Diya", "Saanvi", "Pari", "Kiara"],
}

CLASSIC_LAST_NAMES = {
    "pt": ["Silva", "Santos", "Oliveira", "Souza", "Costa", "Pereira", "Lima", "Almeida", "Ferreira", "Gomes"],
    "en": ["Smith", "Johnson", "Brown", "Taylor", "Wilson", "Davis", "Clark", "Evans", "Harris", "Martin"],
    "es": ["García", "Rodríguez", "López", "Martínez", "Sánchez", "Pérez", "Gómez", "Díaz", "Torres", "Ruiz"],
    "fr": ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand", "Leroy", "Moreau"],
    "ru": ["Ivanov", "Smirnov", "Kuznetsov", "Popov", "Sokolov", "Lebedev", "Kozlov", "Novikov", "Morozov", "Petrov"],
    "de": ["Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann"],
    "hi": ["Sharma", "Verma", "Gupta", "Patel", "Singh", "Kumar", "Rao", "Joshi", "Mishra", "Nair"],
}

CLASSIC_STYLES = ["Tático", "Posicional", "Agressivo", "Defensivo", "Técnico", "Criativo", "Sólido"]
CLASSIC_MODES = {'bullet': 'Bullet', 'blitz': 'Blitz', 'rapid': 'Rapid'}

class MissionDefinition(NamedTuple):
    # Beta 138 (300#179): campos nomeados em vez de tupla posicional
    # (m[3] nao dizia se era alvo ou recompensa). Continua tupla:
    # indice/desempacotamento antigos seguem valendo.
    id: int
    title: str
    target: int
    reward: int
    difficulty: str
    event_key: str


MISSION_DEFINITIONS = [
    MissionDefinition(1, 'Vença sua primeira partida', 1, 10, 'Fácil', 'wins'),
    MissionDefinition(2, 'Vença uma partida Blitz', 1, 10, 'Fácil', 'wins_blitz'),
    MissionDefinition(3, 'Vença uma partida Bullet', 1, 10, 'Fácil', 'wins_bullet'),
    MissionDefinition(4, 'Vença uma partida Rápida', 1, 12, 'Fácil', 'wins_rapid'),
    MissionDefinition(5, 'Vença duas partidas', 2, 14, 'Fácil', 'wins'),
    MissionDefinition(6, 'Jogue três partidas', 3, 12, 'Fácil', 'games'),
    MissionDefinition(7, 'Vença duas partidas com pretas', 2, 18, 'Fácil', 'wins_black'),
    MissionDefinition(8, 'Supere seu rating: vença um bot 200+ acima', 1, 35, 'Difícil', 'upset_wins'),
    MissionDefinition(9, 'Vença com as brancas', 1, 8, 'Fácil', 'wins_white'),
    MissionDefinition(10, 'Vença com as pretas', 1, 8, 'Fácil', 'wins_black'),
    MissionDefinition(11, 'Jogue cinco partidas Blitz', 5, 15, 'Média', 'games_blitz'),
    MissionDefinition(12, 'Jogue cinco partidas Rápidas', 5, 18, 'Média', 'games_rapid'),
    MissionDefinition(13, 'Vença três partidas', 3, 20, 'Média', 'wins'),
    MissionDefinition(14, 'Vença cinco partidas', 5, 25, 'Média', 'wins'),
    MissionDefinition(15, 'Empate uma partida', 1, 8, 'Fácil', 'draws'),
    MissionDefinition(16, 'Vença um bot com rating 1000+', 1, 18, 'Média', 'wins_1000'),
    MissionDefinition(17, 'Vença um bot com rating 1500+', 1, 25, 'Média', 'wins_1500'),
    MissionDefinition(18, 'Vença três partidas com pretas', 3, 25, 'Média', 'wins_black'),
    MissionDefinition(19, 'Vença três partidas com brancas', 3, 25, 'Média', 'wins_white'),
    MissionDefinition(20, 'Vença por xeque-mate', 1, 20, 'Média', 'checkmate_wins'),
    MissionDefinition(21, 'Vença em até 20 lances seus', 1, 20, 'Média', 'quick_wins'),
    MissionDefinition(22, 'Promova um peão em uma partida', 1, 18, 'Média', 'promotion_games'),
    MissionDefinition(23, 'Capture cinco ou mais peças em uma partida', 1, 20, 'Média', 'capture_rich_games'),
    MissionDefinition(24, 'Faça roque em uma partida', 1, 12, 'Fácil', 'castling_games'),
    MissionDefinition(25, 'Dê xeque pelo menos três vezes em uma partida', 1, 18, 'Média', 'check_games'),
    MissionDefinition(26, 'Vença um bot com rating 2000+', 1, 35, 'Difícil', 'wins_2000'),
    MissionDefinition(27, 'Jogue 25 partidas', 25, 40, 'Difícil', 'games'),
    MissionDefinition(28, 'Vença dez partidas', 10, 45, 'Difícil', 'wins'),
    MissionDefinition(29, 'Vença uma partida sem capturar peças', 1, 30, 'Difícil', 'no_capture_wins'),
    MissionDefinition(30, 'Vença de pretas um bot com rating 2000+', 1, 50, 'Difícil', 'black_wins_2000'),
    # --- missões que liberam cosméticos exclusivos (ver MISSION_ITEMS) ---
    MissionDefinition(31, 'Jogue 30 partidas', 30, 25, 'Média', 'games'),
    MissionDefinition(32, 'Vença 5 vezes um bot com rating 1500+', 5, 40, 'Difícil', 'wins_1500'),
    MissionDefinition(33, 'Dê xeque-mate em 10 partidas', 10, 60, 'Difícil', 'checkmate_wins'),
    MissionDefinition(34, 'Vença 5 vezes um bot com rating 2000+', 5, 90, 'Difícil', 'wins_2000'),
    MissionDefinition(35, 'Vença de pretas 3 vezes um bot com rating 2000+', 3, 150, 'Difícil', 'black_wins_2000'),
    MissionDefinition(36, 'Vença 10 partidas', 10, 30, 'Média', 'wins'),
    MissionDefinition(37, 'Vença 15 partidas com as pretas', 15, 45, 'Difícil', 'wins_black'),
    MissionDefinition(38, 'Vença 3 partidas sem capturar peças', 3, 70, 'Difícil', 'no_capture_wins'),
    MissionDefinition(39, 'Vença 10 vezes um bot com rating 2000+', 10, 120, 'Difícil', 'wins_2000'),
    MissionDefinition(40, 'Vença de pretas 8 vezes um bot com rating 2000+', 8, 200, 'Difícil', 'black_wins_2000'),
    # --- missões de Estudos (problemas resolvidos, sincronizados por conta) ---
    MissionDefinition(41, 'Estudos: resolva 1 problema', 1, 10, 'Fácil', 'study_solved'),
    MissionDefinition(42, 'Estudos: resolva 10 problemas', 10, 15, 'Fácil', 'study_solved'),
    MissionDefinition(43, 'Estudos: resolva 25 problemas', 25, 20, 'Fácil', 'study_solved'),
    MissionDefinition(44, 'Estudos: resolva 50 problemas', 50, 30, 'Média', 'study_solved'),
    MissionDefinition(45, 'Estudos: resolva 100 problemas', 100, 45, 'Média', 'study_solved'),
    MissionDefinition(46, 'Estudos: resolva 250 problemas', 250, 70, 'Média', 'study_solved'),
    MissionDefinition(47, 'Estudos: resolva 500 problemas', 500, 110, 'Difícil', 'study_solved'),
    MissionDefinition(48, 'Estudos: resolva 1.000 problemas', 1000, 180, 'Difícil', 'study_solved'),
    MissionDefinition(49, 'Estudos: resolva os 2.500 problemas', 2500, 400, 'Difícil', 'study_solved'),
    MissionDefinition(50, 'Estudos: resolva 25 problemas de mate', 25, 35, 'Média', 'study_mate'),
    MissionDefinition(51, 'Estudos: resolva 100 problemas de mate', 100, 80, 'Difícil', 'study_mate'),
    MissionDefinition(52, 'Estudos: resolva 25 de Ataque', 25, 30, 'Média', 'study_attack'),
    MissionDefinition(53, 'Estudos: resolva 25 de Defesa', 25, 30, 'Média', 'study_defense'),
    MissionDefinition(54, 'Estudos: resolva 25 de Avanços de peão', 25, 30, 'Média', 'study_pawn'),
    MissionDefinition(55, 'Estudos: resolva 25 de Cavalos', 25, 30, 'Média', 'study_knight'),
    MissionDefinition(56, 'Estudos: resolva 25 de Bispos', 25, 30, 'Média', 'study_bishop'),
    MissionDefinition(57, 'Estudos: resolva 25 de Dama', 25, 30, 'Média', 'study_queen'),
    MissionDefinition(58, 'Estudos: resolva 25 de Rei', 25, 30, 'Média', 'study_king'),
    MissionDefinition(59, 'Estudos: resolva 10 em cada tema', 10, 60, 'Média', 'study_each_theme'),
    MissionDefinition(60, 'Estudos: resolva 100 em cada tema', 100, 220, 'Difícil', 'study_each_theme'),
    # --- missões de gambitos (exercícios resolvidos, sincronizados por conta) ---
    MissionDefinition(61, 'Gambitos: resolva 1 exercício', 1, 10, 'Fácil', 'gambit_solved'),
    MissionDefinition(62, 'Gambitos: resolva 10 exercícios', 10, 15, 'Fácil', 'gambit_solved'),
    MissionDefinition(63, 'Gambitos: resolva 25 exercícios', 25, 20, 'Fácil', 'gambit_solved'),
    MissionDefinition(64, 'Gambitos: resolva 50 exercícios', 50, 35, 'Média', 'gambit_solved'),
    MissionDefinition(65, 'Gambitos: resolva 100 exercícios', 100, 55, 'Média', 'gambit_solved'),
    MissionDefinition(66, 'Gambitos: resolva 250 exercícios', 250, 110, 'Difícil', 'gambit_solved'),
    MissionDefinition(67, 'Gambitos: resolva os 500 exercícios', 500, 250, 'Difícil', 'gambit_solved'),
    MissionDefinition(68, 'Gambitos: resolva 10 em cada gambito', 10, 70, 'Média', 'gambit_each'),
    MissionDefinition(69, 'Gambitos: resolva 25 em cada gambito', 25, 140, 'Difícil', 'gambit_each'),
    MissionDefinition(70, 'Gambitos: complete os 10 gambitos', 50, 300, 'Difícil', 'gambit_each'),
    MissionDefinition(71, 'Gambitos: complete o Gambito do Rei', 50, 60, 'Média', 'gambit_kings'),
    MissionDefinition(72, 'Gambitos: complete o Gambito da Dama', 50, 60, 'Média', 'gambit_queens'),
    MissionDefinition(73, 'Gambitos: complete o Gambito Evans', 50, 60, 'Média', 'gambit_evans'),
    MissionDefinition(74, 'Gambitos: complete o Gambito Dinamarquês', 50, 60, 'Média', 'gambit_danish'),
    MissionDefinition(75, 'Gambitos: complete o Gambito Escocês', 50, 60, 'Média', 'gambit_scotch'),
    MissionDefinition(76, 'Gambitos: complete o Gambito Budapeste', 50, 60, 'Média', 'gambit_budapest'),
    MissionDefinition(77, 'Gambitos: complete o Gambito Benko', 50, 60, 'Média', 'gambit_benko'),
    MissionDefinition(78, 'Gambitos: complete o Gambito Letão', 50, 60, 'Média', 'gambit_latvian'),
    MissionDefinition(79, 'Gambitos: complete o Gambito Englund', 50, 60, 'Média', 'gambit_englund'),
    MissionDefinition(80, 'Gambitos: complete o Gambito Smith-Morra', 50, 60, 'Média', 'gambit_smith-morra'),
    # --- recompensa a cada 100 de rating recorde (sugestão do Erick) ---
    MissionDefinition(81, 'Rating recorde: alcance 500', 500, 50, 'Fácil', 'rating_peak'),
    MissionDefinition(82, 'Rating recorde: alcance 600', 600, 50, 'Fácil', 'rating_peak'),
    MissionDefinition(83, 'Rating recorde: alcance 700', 700, 50, 'Fácil', 'rating_peak'),
    MissionDefinition(84, 'Rating recorde: alcance 800', 800, 50, 'Média', 'rating_peak'),
    MissionDefinition(85, 'Rating recorde: alcance 900', 900, 50, 'Média', 'rating_peak'),
    MissionDefinition(86, 'Rating recorde: alcance 1000', 1000, 60, 'Média', 'rating_peak'),
    MissionDefinition(87, 'Rating recorde: alcance 1100', 1100, 60, 'Média', 'rating_peak'),
    MissionDefinition(88, 'Rating recorde: alcance 1200', 1200, 60, 'Média', 'rating_peak'),
    MissionDefinition(89, 'Rating recorde: alcance 1300', 1300, 70, 'Difícil', 'rating_peak'),
    MissionDefinition(90, 'Rating recorde: alcance 1400', 1400, 70, 'Difícil', 'rating_peak'),
    MissionDefinition(91, 'Rating recorde: alcance 1500', 1500, 80, 'Difícil', 'rating_peak'),
    MissionDefinition(92, 'Rating recorde: alcance 1600', 1600, 80, 'Difícil', 'rating_peak'),
    MissionDefinition(93, 'Rating recorde: alcance 1700', 1700, 90, 'Difícil', 'rating_peak'),
    MissionDefinition(94, 'Rating recorde: alcance 1800', 1800, 90, 'Difícil', 'rating_peak'),
    MissionDefinition(95, 'Rating recorde: alcance 1900', 1900, 100, 'Difícil', 'rating_peak'),
    MissionDefinition(96, 'Rating recorde: alcance 2000', 2000, 120, 'Difícil', 'rating_peak'),
    # --- problemas contra o tempo: resolver em até 15 segundos ---
    MissionDefinition(97, 'Contra o tempo: resolva 1 problema em até 15s', 1, 15, 'Fácil', 'study_fast'),
    MissionDefinition(98, 'Contra o tempo: resolva 5 problemas em até 15s', 5, 30, 'Média', 'study_fast'),
    MissionDefinition(99, 'Contra o tempo: resolva 10 problemas em até 15s', 10, 50, 'Média', 'study_fast'),
    MissionDefinition(100, 'Contra o tempo: resolva 25 problemas em até 15s', 25, 90, 'Difícil', 'study_fast'),
    MissionDefinition(101, 'Contra o tempo: resolva 50 problemas em até 15s', 50, 160, 'Difícil', 'study_fast'),
    # --- Beta 352: torneios e Meu xadrez (progresso das tabelas
    # reais em core/feature_missions.py; quem já fez, já conta) ---
    MissionDefinition(102, 'Torneio contra bots: termine um campeonato', 1, 20, 'Fácil', 'bot_tournament_finished'),
    MissionDefinition(103, 'Torneio contra bots: termine 3 campeonatos', 3, 45, 'Média', 'bot_tournament_finished'),
    MissionDefinition(104, 'Torneio contra bots: termine 10 campeonatos', 10, 110, 'Difícil', 'bot_tournament_finished'),
    MissionDefinition(105, 'Torneio contra bots: seja campeão', 1, 60, 'Média', 'bot_tournament_title'),
    MissionDefinition(106, 'Torneio contra bots: seja campeão 3 vezes', 3, 150, 'Difícil', 'bot_tournament_title'),
    MissionDefinition(107, 'Torneio contra bots: termine um ida e volta', 1, 35, 'Média', 'bot_tournament_legs_finished'),
    MissionDefinition(108, 'Torneio online: termine um campeonato', 1, 30, 'Média', 'online_tournament_finished'),
    MissionDefinition(109, 'Torneio online: termine 3 campeonatos', 3, 70, 'Média', 'online_tournament_finished'),
    MissionDefinition(110, 'Torneio online: crie e comece um campeonato', 1, 25, 'Fácil', 'online_tournament_hosted'),
    MissionDefinition(111, 'Torneio online: termine um valendo rating', 1, 40, 'Média', 'online_tournament_rated_finished'),
    MissionDefinition(112, 'Torneio online: termine um ida e volta', 1, 45, 'Média', 'online_tournament_legs_finished'),
    MissionDefinition(113, 'Torneio online: seja campeão', 1, 120, 'Difícil', 'online_tournament_title'),
    MissionDefinition(114, 'Meu xadrez: resolva o problema do dia', 1, 15, 'Fácil', 'daily_puzzle_solved'),
    MissionDefinition(115, 'Meu xadrez: resolva o problema do dia 7 vezes', 7, 50, 'Média', 'daily_puzzle_solved'),
    MissionDefinition(116, 'Meu xadrez: resolva o problema do dia 30 vezes', 30, 150, 'Difícil', 'daily_puzzle_solved'),
    MissionDefinition(117, 'Meu xadrez: faça 5 na corrida de problemas', 5, 25, 'Fácil', 'race_record'),
    MissionDefinition(118, 'Meu xadrez: faça 10 na corrida de problemas', 10, 60, 'Média', 'race_record'),
    MissionDefinition(119, 'Meu xadrez: cumpra um cenário de final', 1, 20, 'Fácil', 'finals_done'),
    MissionDefinition(120, 'Meu xadrez: cumpra 4 cenários de finais', 4, 60, 'Média', 'finals_done'),
    MissionDefinition(121, 'Meu xadrez: vença uma série melhor de 3 ou 5', 1, 35, 'Média', 'series_won'),
    # MISSOES_EXTRA_FIM
]

# Beta 135 (500#218): validacao estrutural das missoes na importacao.
# Definicao podre (id duplicado, alvo zerado, recompensa negativa,
# dificuldade fora da lista, item apontando p/ missao inexistente)
# derruba o boot com mensagem clara em vez de quebrar resgate/lista
# em producao. event_key novo NAO derruba: so precisa ser texto
# nao-vazio (quem consome ja ignora evento desconhecido).
_MISSION_DIFFICULTIES = frozenset({'Fácil', 'Média', 'Difícil'})


def _validate_mission_definitions(definitions=None, items=None):
    definitions = MISSION_DEFINITIONS if definitions is None else definitions
    items = MISSION_ITEMS if items is None else items
    def _fail(motivo):
        raise ValueError(f"MISSION_DEFINITIONS inválida: {motivo}")
    if not isinstance(definitions, (list, tuple)) or not definitions:
        _fail("lista vazia ou nao e lista")
    seen_ids = set()
    for entry in definitions:
        if not isinstance(entry, (list, tuple)) or len(entry) != 6:
            _fail(f"entrada sem 6 campos: {entry!r}")
        mission_id, title, target, reward, difficulty, event_key = entry
        if isinstance(mission_id, bool) or not isinstance(mission_id, int) or mission_id <= 0:
            _fail(f"id de missao invalido: {mission_id!r}")
        if mission_id in seen_ids:
            _fail(f"id de missao duplicado: {mission_id}")
        seen_ids.add(mission_id)
        if not isinstance(title, str) or not title.strip():
            _fail(f"missao {mission_id} sem titulo")
        if isinstance(target, bool) or not isinstance(target, int) or target <= 0:
            _fail(f"missao {mission_id} com alvo invalido: {target!r}")
        if isinstance(reward, bool) or not isinstance(reward, int) or reward < 0:
            _fail(f"missao {mission_id} com recompensa invalida: {reward!r}")
        if difficulty not in _MISSION_DIFFICULTIES:
            _fail(f"missao {mission_id} com dificuldade fora da lista: {difficulty!r}")
        if not isinstance(event_key, str) or not event_key.strip():
            _fail(f"missao {mission_id} com event_key vazio")
    # Item exclusivo <-> missao: todo item aponta p/ missao existente
    # e nenhuma missao entrega dois itens (o resgate entrega um so).
    item_mission_ids = []
    for item_id, item_info in items.items():
        if not isinstance(item_id, str) or not item_id.strip():
            _fail(f"item de missao com id invalido: {item_id!r}")
        if not isinstance(item_info, (list, tuple)) or len(item_info) != 3:
            _fail(f"item {item_id} sem (nome, missao, raridade)")
        if item_info[1] not in seen_ids:
            _fail(f"item {item_id} aponta p/ missao inexistente: {item_info[1]!r}")
        item_mission_ids.append(item_info[1])
    if len(item_mission_ids) != len(set(item_mission_ids)):
        _fail("duas recompensas de item para a mesma missao")
    return True


_validate_mission_definitions()

# Selo de um bot oficial: exige vencer esse bot esta quantidade de vezes (partidas reais, não restauradas).
SEAL_WINS_REQUIRED = 3
