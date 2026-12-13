"""Identidade pública atual do jogador (Beta 294).

O nome que o jogador escolhe mora em ``users.display_name``; o
``username`` é a chave imutável da conta e continua gravado nas
tabelas sociais/partidas (clube, chat, desafios, histórico). O bug
que o Gabriel relatou ("mudei o nome e não mudou de verdade") era
exatamente esse: várias telas exibiam o ``username`` cru, então o
nome velho sobrevivia no clube, no Bermuda, no chat etc.

Regra da Beta 294: exibição lê SEMPRE o nome atual da conta. Este
módulo resolve, em lote e numa consulta só, ``username ->
{display_name, active_banner, active_frame}`` para os payloads que
só tinham o username gravado. A capa (``active_banner``) é o id do
item da loja (texto curto, ex.: ``banner_divine``), nunca base64 —
o cliente monta a URL do SVG estático.

Bot (``Bot: ...``), convidado e conta apagada não têm linha em
``users``: caem no próprio username, sem capa.
"""
from core.db import sql_placeholders
from core.sanitize import as_text as _as_text

# Teto de segurança do lote: payloads reais têm no máximo centenas
# de nomes (membros do clube). Acima disso, resolve só os primeiros
# e o resto cai no fallback — nunca monta um IN gigante.
IDENTITY_BATCH_MAX = 1000


def _fallback(username):
    return {'display_name': username, 'active_banner': '',
            'active_frame': ''}


def player_identities(conn, usernames):
    """Mapa username -> identidade atual, numa consulta em lote.

    Aceita qualquer iterável (com duplicatas/None/BLOB); devolve
    entrada para todo username de texto não-vazio pedido.
    """
    wanted = []
    seen = set()
    for raw in usernames or []:
        name = _as_text(raw)
        if name and name not in seen:
            seen.add(name)
            wanted.append(name)
    result = {name: _fallback(name) for name in wanted}
    lookup = wanted[:IDENTITY_BATCH_MAX]
    if not lookup:
        return result
    marks = sql_placeholders(len(lookup))
    rows = conn.execute(
        'SELECT username, display_name, active_banner, active_frame '
        f'FROM users WHERE CAST(username AS TEXT) IN ({marks})',
        lookup).fetchall()
    for row in rows:
        name = _as_text(row['username'])
        if name in result:
            result[name] = {
                'display_name': _as_text(row['display_name']) or name,
                'active_banner': _as_text(row['active_banner']),
                'active_frame': _as_text(row['active_frame']),
            }
    return result


def display_name_of(identities, username):
    """Nome atual de um username já resolvido (fallback: ele mesmo)."""
    name = _as_text(username)
    entry = (identities or {}).get(name) or {}
    return entry.get('display_name') or name


def frame_of(identities, username):
    """Moldura atual de um username ja resolvido ('' sem moldura)."""
    name = _as_text(username)
    entry = (identities or {}).get(name) or {}
    return entry.get('active_frame') or ''


def banner_of(identities, username):
    """Capa atual de um username já resolvido ('' sem capa/conta)."""
    name = _as_text(username)
    entry = (identities or {}).get(name) or {}
    return entry.get('active_banner') or ''
