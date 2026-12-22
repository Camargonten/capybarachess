"""Pacotes de moedas em R$ (Ciclo 2, adendo do Gabriel).

Precos definidos e exibidos, compra DESLIGADA: Gabriel configura o
pagamento por ultimo. Sem provedor, nenhum caminho credita moeda;
o checkout responde 503. Servidor e autoridade de precos/pacotes
(preco em centavos inteiros, nunca float; front manda so pack_id
quando ligar).

Equilibrio: 1 pentacoin = 100 camarcoins em R$ em todas as faixas,
desconto por tamanho ate ~26%. Topo penta (15P) sai mais caro que o
topo camarcoin (1.350) em toda faixa; maior pacote camarcoin e 36%
do catalogo, grind segue caminho principal. Nada de pay-to-win:
pacote so compra cosmetico/utilidade, nunca rating/analise/relogio.
"""
# Ciclo 3 (P12): constante, nao env. Virar PAYMENTS_ENABLED no
# ambiente ligava o payload (enabled:true) sem checkout existir.
# Compra real segue DESLIGADA; so liga junto com provedor/checkout
# implementado e testado, por ultimo, a pedido do Gabriel.
PAYMENTS_ENABLED = False

# (id, moeda, quantidade, preco_centavos)
PACKS = (
    ('camar_500', 'camarcoins', 500, 490),
    ('camar_1100', 'camarcoins', 1100, 990),
    ('camar_2400', 'camarcoins', 2400, 1990),
    ('camar_5200', 'camarcoins', 5200, 3990),
    ('penta_5', 'pentacoins', 5, 490),
    ('penta_11', 'pentacoins', 11, 990),
    ('penta_24', 'pentacoins', 24, 1990),
    ('penta_52', 'pentacoins', 52, 3990),
    ('penta_110', 'pentacoins', 110, 7990),
)

PACKS_BY_ID = {pack[0]: pack for pack in PACKS}


def packs_payload():
    # (C) conformidade: enquanto a compra real esta desligada, nem
    # a tela nem o payload mostram pacote/preco em R$. Os pacotes
    # internos (PACKS) ficam definidos p/ quando o Gabriel ligar.
    return {
        'enabled': PAYMENTS_ENABLED,
        'currency': 'BRL',
        'items': [
            {'id': pack_id, 'currency': currency, 'amount': amount,
             'price_cents': price_cents}
            for pack_id, currency, amount, price_cents in PACKS
        ] if PAYMENTS_ENABLED else [],
    }
