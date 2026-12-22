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
from core.constants import NAME_EFFECT_ITEMS
from core.db import sql_placeholders
from core.sanitize import as_text as _as_text

# Teto de segurança do lote: payloads reais têm no máximo centenas
# de nomes (membros do clube). Acima disso, resolve só os primeiros
# e o resto cai no fallback — nunca monta um IN gigante.
IDENTITY_BATCH_MAX = 1000


def _fallback(username):
    return {'display_name': username, 'active_banner': '',
            'active_frame': '', 'active_name_effect': ''}


def player_identities(conn, usernames, cache=None):
    """Mapa username -> identidade atual, numa consulta em lote.

    Aceita qualquer iterável (com duplicatas/None/BLOB); devolve
    entrada para todo username de texto não-vazio pedido.

    Ciclo 4: cache opcional POR REQUEST (dict criado pelo chamador
    e repassado entre as secoes do detalhe do clube, que pedia os
    mesmos nomes 14x). So os misses vao ao banco; quem foi
    consultado e nao achado (bot/apagado) grava o fallback p/ nao
    rebuscar; quem ficou fora do lote (alem de IDENTITY_BATCH_MAX)
    NAO entra no cache — nome real alem do teto nao pode ficar
    "apagado" pelo resto do request. Sem cache, o de sempre.
    Cache entre requests nunca: nome/capa trocados nao ficam
    velhos alem da abertura atual. Devolve dict novo (copia rasa
    das entradas) p/ mutacao de uma secao nao vazar p/ outra.
    """
    wanted = []
    seen = set()
    for raw in usernames or []:
        name = _as_text(raw)
        if name and name not in seen:
            seen.add(name)
            wanted.append(name)
    if cache is None:
        result = {name: _fallback(name) for name in wanted}
        lookup = wanted[:IDENTITY_BATCH_MAX]
    else:
        result = {}
        lookup = [name for name in wanted
                  if name not in cache][:IDENTITY_BATCH_MAX]
    if lookup:
        marks = sql_placeholders(len(lookup))
        rows = conn.execute(
            'SELECT username, display_name, active_banner, active_frame, '
            'active_name_effect '
            f'FROM users WHERE CAST(username AS TEXT) IN ({marks})',
            lookup).fetchall()
        found = {}
        _lookup_set = set(lookup)
        for row in rows:
            name = _as_text(row['username'])
            if name in _lookup_set:
                found[name] = {
                    'display_name': _as_text(row['display_name']) or name,
                    'active_banner': _as_text(row['active_banner']),
                    'active_frame': _as_text(row['active_frame']),
                    # Beta 358: nome colorido equipado viaja junto
                    # (so id conhecido; corrompido = nome comum).
                    'active_name_effect': (
                        _as_text(row['active_name_effect'])
                        if _as_text(row['active_name_effect'])
                        in NAME_EFFECT_ITEMS else ''),
                }
        if cache is None:
            result.update(found)
        else:
            for name in lookup:
                cache[name] = found.get(name) or _fallback(name)
    if cache is not None:
        for name in wanted:
            entry = cache.get(name)
            result[name] = dict(entry) if entry else _fallback(name)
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


def name_effect_of(identities, username):
    """Nome colorido equipado ja resolvido ('' sem efeito/conta)."""
    name = _as_text(username)
    entry = (identities or {}).get(name) or {}
    effect = entry.get('active_name_effect') or ''
    return effect if effect in NAME_EFFECT_ITEMS else ''
