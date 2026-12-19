"""Saneamento de dados legados/corrompidos vindos do banco ou do cliente.

Beta 95: estes helpers viviam copiados em seis módulos (auth, social,
user, game, rating, auth_sessions) com semânticas levemente diferentes —
cada correção precisava ser replicada à mão e já divergiu. Agora há uma
implementação única; os módulos importam com os nomes antigos
(``_safe_int``/``_as_text``/``_safe_float``) para não tocar nos chamadores.

Regras (união do comportamento anterior, conferida nos chamadores):
- texto em BLOB decodifica com 'replace'; não-texto vira '';
- inteiro: bool não é número (flag corrompida não vira 1), texto numérico
  com casas decimais é aceito ('1.9' -> 1, como o rating já fazia) e
  magnitude absurda (>10**15) volta ao padrão, pois estouraria float()
  nas liquidações;
- float: NaN/infinito/bool voltam ao padrão.
"""

# Teto de magnitude: acima disso o valor é corrupção, não dado real.
_MAX_SAFE_MAGNITUDE = 10 ** 15


def as_text(value) -> str:
    """Texto do banco/cliente como str; BLOB decodifica, resto vira ''."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        # Beta 96: BYTEA do Postgres pode vir memoryview; sumia em silencio.
        return bytes(value).decode('utf-8', 'replace')
    if not isinstance(value, str):
        return ''
    # Beta 96: surrogate solitario explodia depois no encode/jsonify.
    return value.encode('utf-8', 'replace').decode('utf-8')


def _default_int(default) -> int:
    # Beta 128 (500#397): o próprio padrão pode vir corrompido de um
    # chamador (None/'lixo'/bool/gigante) — helper defensivo nunca
    # levanta por causa do fallback; sem padrão legível, zero.
    if isinstance(default, bool):
        return 0
    try:
        number = int(default)
    except (TypeError, ValueError, OverflowError):
        try:
            number = int(float(default))
        except (TypeError, ValueError, OverflowError):
            return 0
    return number if abs(number) <= _MAX_SAFE_MAGNITUDE else 0


def _default_float(default) -> float:
    # Beta 128 (500#397): idem para float — padrão NaN/infinito/texto
    # podre vira 0.0 em vez de vazar infinito para relógio/rating.
    if isinstance(default, bool):
        return 0.0
    try:
        number = float(default)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return number if number == number and abs(number) != float('inf') else 0.0


def safe_int(value, default: int = 0) -> int:
    """Inteiro defensivo: NULL/texto podre/bool/gigante viram o padrão."""
    if isinstance(value, bool):
        return _default_int(default)
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = as_text(value)  # Beta 96: BLOB numerico legado ('1') vale
    if isinstance(value, str) and ('_' in value or value.strip() != value):
        return _default_int(default)  # Beta 96: '1_000' nao e formato do cliente
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        try:
            number = int(float(value))
        except (TypeError, ValueError, OverflowError):
            return _default_int(default)
    return number if abs(number) <= _MAX_SAFE_MAGNITUDE else _default_int(default)


def safe_float(value, default: float = 0.0) -> float:
    """Float defensivo: NULL/texto podre/NaN/infinito/bool viram o padrão."""
    if isinstance(value, bool):
        return _default_float(default)
    if isinstance(value, (bytes, bytearray, memoryview)):
        value = as_text(value)
    # Beta 139: float('1_0') == 10.0 em Python, mas nao e formato
    # gravado legitimo — mesma recusa do safe_int.
    if isinstance(value, str) and ('_' in value or value.strip() != value):
        return _default_float(default)
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return _default_float(default)
    return number if number == number and abs(number) != float('inf') else _default_float(default)


def json_dict(value) -> dict:
    """Corpo JSON esperado como objeto; lista/string/número viram {}.

    Beta 95: várias rotas faziam ``get_json(...) or {}`` e depois
    ``data.get`` — corpo JSON não-objeto derrubava com AttributeError 500.
    """
    # Beta 128 (500#398): cópia rasa — mutar o resultado não altera o
    # dict original do chamador (compartilhado entre rotas/testes).
    return dict(value) if isinstance(value, dict) else {}


def text_field(value) -> str:
    """Campo textual do cliente: só str passa; dict/list/número viram ''.

    Beta 95: ``str(data.get(...))`` gravava "{...}"/"[...]" como nome ou
    mensagem. Quem chama decide se '' é erro 400 ou campo opcional.
    """
    if not isinstance(value, str):
        return ''
    # Beta 96: surrogate solitario explodia depois no encode/jsonify.
    # Ciclo 10 (P0 PG): NUL sai junto — o PostgreSQL/psycopg2 recusa
    # string com \x00 (ValueError, 500) e o SQLite gravava normal;
    # tirar aqui (como o surrogate) iguala os dois bancos em toda
    # rota que le texto do cliente por este helper.
    return value.replace('\x00', '').encode(
        'utf-8', 'replace').decode('utf-8')


def gift_refund_amount(item_id, item_price, fee, catalog, fee_cap=50) -> int:
    """Beta 115: estorno de presente clampado ao preço real do item.

    item_price/fee gravados corrompidos (1.000.000 ou negativo) eram
    creditados crus ao remetente: cunhava ou drenava moedas. O teto é
    o preço de catálogo do item (item legado fora do catálogo: o maior
    preço atual) + taxa de emissão de 50; piso zero nos dois.
    """
    cap = catalog.get(as_text(item_id))
    if cap is None:
        cap = max(catalog.values(), default=0)
    price = max(0, min(safe_int(item_price, 0), cap))
    return price + max(0, min(safe_int(fee, 0), max(0, safe_int(fee_cap, 50))))


def gift_paid_with_pentacoins(item_id, item_price, fee,
                              shop_items, pentacoin_items) -> bool:
    """Ciclo 3 (P11): moeda em que o presente foi PAGO.

    Item preco-duplo (colecao brasileira) esta nas duas tabelas e
    gift_requests nao tem coluna de moeda: a moeda sai do preco+taxa
    gravados no envio (precos das tabelas nunca coincidem — camar e
    90x o penta — e a taxa e 1 penta x 50 camar). Sem isto, presente
    pago em camarcoins estornava em pentacoin (farm) e vice-versa.
    Item de uma tabela so: a moeda e a da tabela, como antes.
    Preco que nao casa com nenhuma tabela (catalogo mudou/corrompido):
    decide a taxa gravada."""
    item = as_text(item_id)
    in_penta = item in pentacoin_items
    if not in_penta or item not in shop_items:
        return in_penta
    price = safe_int(item_price, -1)
    if price == pentacoin_items[item]:
        return True
    if price == shop_items[item]:
        return False
    return safe_int(fee, 0) <= 1
