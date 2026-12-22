"""Pentacoin (Beta 294, pedido do Gabriel 19:06): moeda rara.

Catálogo premium comprável SÓ com pentacoin: 10 capas, 10
conjuntos de peças e 10 molduras animados + utilidades sem
pay-to-win (efeito de nome, aura de perfil, slot extra da
Vitrine, adesivos de chat). Nada de vantagem em rating/força/
relógio.

Obtenção: pacotes com dinheiro real ficam PRONTOS mas
DESLIGADOS (monetização é última prioridade; ativa quando o
Gabriel pedir, com servidor/domínio). Tabela do Ciclo 2
(1 pentacoin = 100 camarcoins em R$, desconto até ~26%):
R$4,90=5, R$9,90=11, R$19,90=24, R$39,90=52, R$79,90=110.
Pacotes de camarcoins e a tela de preços são reconciliação
pendente; compra segue desligada, nenhum caminho credita moeda.
Fontes gratuitas raras, uma vez só, servidor autoridade:
diploma lendário +2, primeiro selo Stockfish +3, primeiro
selo Super Grande Mestre +2. Sem conversão de moeda comum
(senão perde a raridade).
"""

PENTACOIN_PACKS_ENABLED = False  # desligado até o Gabriel pedir
PENTACOIN_PACKS_BRL = {490: 5, 990: 11, 1990: 24, 3990: 52, 7990: 110}  # Ciclo 2: tabela em core/packs.py

# item -> preço em pentacoin
PENTACOIN_ITEMS = {
    # 10 capas animadas
    'banner_penta_aurora': 8, 'banner_penta_nebula': 10,
    'banner_penta_solar': 8, 'banner_penta_ocean': 6,
    'banner_penta_ember': 6, 'banner_penta_frost': 6,
    'banner_penta_prism': 12, 'banner_penta_void': 12,
    'banner_penta_bloom': 5, 'banner_penta_storm': 9,
    # 10 conjuntos de peças animados
    'skin_penta_aurora': 10, 'skin_penta_nebula': 12,
    'skin_penta_solar': 10, 'skin_penta_ocean': 8,
    'skin_penta_ember': 8, 'skin_penta_frost': 8,
    'skin_penta_prism': 15, 'skin_penta_void': 15,
    'skin_penta_bloom': 7, 'skin_penta_storm': 11,
    # 10 molduras animadas
    'frame_penta_aurora': 6, 'frame_penta_nebula': 8,
    'frame_penta_solar': 6, 'frame_penta_ocean': 5,
    'frame_penta_ember': 5, 'frame_penta_frost': 5,
    'frame_penta_prism': 10, 'frame_penta_void': 10,
    'frame_penta_bloom': 4, 'frame_penta_storm': 7,
    # utilidades (sem pay-to-win)
    'name_effect_penta': 5,     # nome com brilho correndo
    'aura_penta': 5,            # aura animada no perfil
    'showcase_slot_penta': 8,   # 4º slot da Vitrine
    'stickers_penta': 4,        # adesivos SVG no chat
    # Ciclo 2 (contrato Beta 341): colecao brasileira preco duplo
    # (tambem camarcoins em core/constants.py, razao 90:1). Estar
    # aqui faz o presente do painel ser so do dono/co-dono e o
    # catalogo premium (ADM) incluir a colecao.
    'frame_rio': 4, 'banner_rio': 5, 'skin_rio': 6,
    'frame_pantanal': 6, 'banner_pantanal': 7, 'skin_pantanal': 8,
    'frame_cafe': 8, 'banner_cafe': 9, 'skin_cafe': 10,
    'frame_carnaval': 11, 'banner_carnaval': 12, 'skin_carnaval': 13,
    # Ciclo 8 (arte): Festa Junina (450/540/630 camarcoins).
    # Estar aqui faz o presente do painel ser so do dono/co-dono.
    'frame_junina': 5, 'banner_junina': 6, 'skin_junina': 7,
    # Ciclo 9 (arte): Sakura (810/900/990 camarcoins, a confirmar)
    'frame_sakura': 9, 'banner_sakura': 10, 'skin_sakura': 11,
    # Rodada 350 (frente extra): utilidades premium
    # (core/utilities.py), sem pay-to-win.
    'util_title_custom': 5, 'util_showcase_slot2': 6,
    'util_country_change': 2, 'util_club_highlight_30d': 3,
    'util_profile_bg': 4,
}

# Ciclo 5: nome completo (PT, chave i18n do front) dos itens de
# preco duplo. O catalogo/presente mandam este nome p/ a tela nao
# derivar truncado do id ("Moldura Rio", "Pecas Cafe" sem acento);
# preco camarcoins segue em core/constants.SHOP_ITEMS.
DUAL_PRICE_ITEM_NAMES = {
    'frame_rio': 'Moldura Rio da Capivara',
    'banner_rio': 'Capa Rio da Capivara',
    'skin_rio': 'Peças Rio da Capivara',
    'frame_pantanal': 'Moldura Pantanal',
    'banner_pantanal': 'Capa Pantanal',
    'skin_pantanal': 'Peças Pantanal',
    'frame_cafe': 'Moldura Café & Madeira',
    'banner_cafe': 'Capa Café & Madeira',
    'skin_cafe': 'Peças Café & Madeira',
    'frame_carnaval': 'Moldura Carnaval',
    'banner_carnaval': 'Capa Carnaval',
    'skin_carnaval': 'Peças Carnaval',
    'frame_junina': 'Moldura Festa Junina',
    'banner_junina': 'Capa Festa Junina',
    'skin_junina': 'Peças Festa Junina',
    'frame_sakura': 'Moldura Sakura',
    'banner_sakura': 'Capa Sakura',
    'skin_sakura': 'Peças Sakura',
}

# Ciclo 2 (adendo Gabriel): stickers_penta ATIVO. Adesivo grava como
# token reservado na coluna de conteudo existente, montado SO pelo
# servidor apos validar allowlist + posse. Cliente manda campo
# separado {"sticker": id}; texto digitado no formato do token e
# recusado em todo envio (senao quem nao tem o item forja o adesivo).
import json as _json
import re as _re

# Beta 358: adesivo 'dama' (Xeque-mate!) saiu; entrou o
# 'premium_ouro' (Usuario Premium dourado). O pacote
# stickers_penta e o mesmo: quem tinha continua com tudo,
# sem pagar de novo. Token antigo no historico segue valido
# p/ leitura (front mostra o novo no lugar).
STICKER_IDS = frozenset({'capivara', 'camargo', 'cavalo',
                         'premium_ouro', 'rei', 'peao', 'torre',
                         'penta'})
STICKER_LEGACY_IDS = frozenset({'dama'})
_STICKER_TOKEN_RE = _re.compile(r'^\[sticker:([a-z0-9_]{1,32})\]$')
_STICKER_RESERVED_RE = _re.compile(r'^\[sticker:.*\]$', _re.S)


def parse_sticker_token(content):
    if not isinstance(content, str):
        return None
    match = _STICKER_TOKEN_RE.match(content.strip())
    return match.group(1) if match and match.group(1) in (
        STICKER_IDS | STICKER_LEGACY_IDS) else None


def is_reserved_sticker_text(content):
    return isinstance(content, str) and bool(
        _STICKER_RESERVED_RE.match(content.strip()))


def owns_stickers(conn, username):
    """Fail-closed: inventario corrompido/NULL/BLOB nao concede."""
    row = conn.execute(
        "SELECT inventory FROM users WHERE CAST(username AS TEXT) = CAST(? AS TEXT)",
        (username,)).fetchone()
    if not row:
        return False
    raw = row['inventory']
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', 'replace')
    try:
        items = _json.loads(raw or '[]')
    except (TypeError, ValueError):
        return False
    return isinstance(items, list) and 'stickers_penta' in items


def resolve_sticker(conn, username, data):
    """(token, None) | (None, (erro_pt, status)). Quem chama ja
    conferiu a permissao do chat (sem oraculo de posse)."""
    sticker = data.get('sticker')
    if not isinstance(sticker, str) or sticker not in STICKER_IDS:
        return None, ('Adesivo inválido.', 400)
    if not owns_stickers(conn, username):
        return None, ('Você não tem os adesivos de chat.', 403)
    return f'[sticker:{sticker}]', None


# concessões gratuitas raras (uma vez por conta)
PENTACOIN_GRANTS = {
    'diploma_lendario': 2,
    'seal_stockfish': 3,
    'seal_super_gm': 2,
    # Beta 297: conta que resgatou o codigo ADM (unlock_all)
    # recebe 100 pentacoins uma unica vez. Antes nao existia
    # concessao nenhuma e o saldo da conta ADM ficava 0.
    'adm_unlock_100': 100,
}


def grant_pentacoins(conn, username, grant_key):
    """Concede pentacoin uma única vez (anti-farm por PK)."""
    amount = PENTACOIN_GRANTS.get(grant_key)
    if not amount or not username:
        return 0
    cursor = conn.execute(
        "INSERT INTO pentacoin_grants (username, grant_key, amount) "
        "SELECT ?, ?, ? WHERE NOT EXISTS (SELECT 1 FROM pentacoin_grants "
        "WHERE CAST(username AS TEXT) = ? AND CAST(grant_key AS TEXT) = ?)",
        (username, grant_key, amount, username, grant_key))
    if cursor.rowcount < 1:
        return 0
    conn.execute(
        # Ciclo 10: clamp int4 (idem moedas).
        "UPDATE users SET pentacoins = CASE WHEN COALESCE(CAST(pentacoins AS INTEGER), 0) > 2147483647 - ? THEN 2147483647 ELSE COALESCE(CAST(pentacoins AS INTEGER), 0) + ? END "
        "WHERE CAST(username AS TEXT) = ?", (amount, amount, username))
    return amount


def grant_admin_premium(conn, username, inventory):
    """Beta 294 (19:07): conta ADM recebe todo o catalogo premium
    automaticamente (idempotente, sem duplicar; itens futuros
    entram na proxima chamada). Retorna inventario atualizado."""
    import json as _json
    # Ciclo 2: guarda+releitura (antes gravava absoluto sem trava e
    # apagava item de compra concorrente). So paga SELECT quando falta
    # item; esgotou, devolve o gravado e o proximo /auth/me tenta de novo.
    current = set(inventory or [])
    for _attempt in range(10):
        row = conn.execute(
            "SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        if not row:
            return sorted(current)
        raw = row['inventory']
        try:
            stored = {i for i in _json.loads(raw or '[]')
                      if isinstance(i, str)}
        except (TypeError, ValueError):
            stored = set()
        from core.utilities import NON_INVENTORY_ITEMS
        missing = (set(PENTACOIN_ITEMS) - NON_INVENTORY_ITEMS) - stored
        if not missing:
            return sorted(stored)
        raw_text = raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw
        updated = conn.execute(
            "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ? "
            "AND COALESCE(CAST(inventory AS TEXT), '') = COALESCE(?, '')",
            (_json.dumps(sorted(stored | missing)), username, raw_text))
        if updated.rowcount == 1:
            return sorted(stored | missing)
        current = stored
    return sorted(current)


def has_adm_unlock(conn, username):
    """Beta 297: a conta resgatou o codigo ADM (unlock_all)?

    Detecta pela linha em promo_redemptions: as promos publicas
    escassas tem chaves de armazenamento conhecidas; qualquer
    outra linha e o unlock_all (hash atual, hash de codigo
    rotacionado ou linha legada em texto puro). Sem isso, quem
    resgatou o codigo ADM antes desta beta nunca recebia o
    catalogo premium nem os 100P — grant_admin_premium so rodava
    para is_admin='1' e o promo nao concede privilegio admin
    (nem deve). Conta comum e promo publico nao casam.
    """
    if not username:
        return False
    from core.constants import scarce_promo_storage_keys
    public_keys = set(scarce_promo_storage_keys())
    rows = conn.execute(
        "SELECT CAST(code AS TEXT) AS code FROM promo_redemptions "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchall()
    return any(str(row['code']) not in public_keys for row in rows)


def grant_adm_unlock_benefits(conn, username, inventory):
    """Beta 297: beneficios do unlock_all, idempotentes.

    Todo o catalogo PENTACOIN_ITEMS (itens futuros entram na
    proxima chamada, como grant_admin_premium) + 100 pentacoins
    uma unica vez via pentacoin_grants (grant_key propria, PK
    anti-duplicacao; relogin/redeploy nao duplica e saldo
    existente nunca reduz). Devolve (inventario, pentacoins
    concedidos agora)."""
    updated = grant_admin_premium(conn, username, inventory)
    granted = grant_pentacoins(conn, username, 'adm_unlock_100')
    return updated, granted
