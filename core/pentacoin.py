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
PENTACOIN_PACKS_BRL = {490: 5, 990: 11, 1990: 24, 3990: 52, 7990: 110}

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
    # Beta 296: musica premium (precos na faixa 4-15P)
    'music_match_penta': 6,     # trilha do jogo durante a partida
    'playlist_penta': 10,       # playlist de arquivos do aparelho
    # Ciclo 2 (contrato Beta 341): colecao brasileira de preco DUPLO --
    # os mesmos 12 IDs tambem estao em SHOP_ITEMS
    # (core/constants.py) na razao 90 camarcoins = 1 pentacoin.
    # Estar aqui faz o presente do painel ser so do dono e o catalogo
    # premium (ADM) incluir a colecao; arte/front/escolha de moeda na
    # compra sao reconciliacao pendente com a outra frente.
    'frame_rio': 4, 'banner_rio': 5, 'skin_rio': 6,
    'frame_pantanal': 6, 'banner_pantanal': 7, 'skin_pantanal': 8,
    'frame_cafe': 8, 'banner_cafe': 9, 'skin_cafe': 10,
    'frame_carnaval': 11, 'banner_carnaval': 12, 'skin_carnaval': 13,
    # Integracao final 4a rodada (ciclo 16 da outra frente): Festa
    # Junina e Sakura de preco DUPLO -- mesmos IDs em SHOP_ITEMS
    # (core/constants.py), razao 90:1. Precos aguardando
    # confirmacao do Gabriel. Estar aqui faz o presente do painel
    # ser so do dono/co-dono; arte/front sao reconciliacao pendente.
    'frame_junina': 5, 'banner_junina': 6, 'skin_junina': 7,
    'frame_sakura': 9, 'banner_sakura': 10, 'skin_sakura': 11,
}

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
        "UPDATE users SET pentacoins = COALESCE(CAST(pentacoins AS INTEGER), 0) + ? "
        "WHERE CAST(username AS TEXT) = ?", (amount, username))
    return amount


def grant_admin_premium(conn, username, inventory):
    """Beta 294 (19:07): conta ADM recebe todo o catalogo premium
    automaticamente (idempotente, sem duplicar; itens futuros
    entram na proxima chamada). Retorna inventario atualizado."""
    import json as _json
    current = set(inventory or [])
    missing = set(PENTACOIN_ITEMS) - current
    if not missing:
        return sorted(current)
    current |= missing
    conn.execute(
        "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ?",
        (_json.dumps(sorted(current)), username))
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
