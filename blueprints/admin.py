"""Blueprint administrativo e de telemetria em tempo real (Beta 334).

Fornece painel separado (/admin) e endpoints de leitura/operacao restritos
exclusivamente ao dono do ambiente ou membro ativo owner/admin da equipe,
alem do endpoint
autenticado POST /bug-reports para jogadores reportarem falhas diretamente.

Beta 341 (auditoria do painel legado): o legado nao pode ser porta dos
fundos do painel novo — membro da equipe (admin_users) desativado ou com
cargo support/readonly nao ganha acesso total aqui so por ter is_admin=1
na conta do jogo, e sessao restaurada pelo remember (sem login recente)
nao abre telemetria nem altera bugs. Escrita de bug grava auditoria em
admin_audit_log, como as acoes da API interna assinada.
Beta 342 (funcao login/equipe L2): is_admin solto NAO abre mais o
legado. So entra o dono do ambiente (ADMIN_OWNER_USER) ou membro ATIVO
da equipe com cargo owner/admin, com login recente. Quem tinha so
is_admin=1 perde o /admin ate ser cadastrado na equipe pelo painel.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import time

from flask import Blueprint, jsonify, render_template, request, session

from core.config import APP_NAME, APP_VERSION, USING_POSTGRES
from core.constants import MISSION_DEFINITIONS, SHOP_ITEMS  # Ciclo 8: recompensa das missoes
from core.db import get_db, presence_invisible_value
from core.metrics import burst_snapshot
from core.pentacoin import PENTACOIN_ITEMS
from core.sanitize import (
    as_text as _as_text,
    json_dict as _json_dict,  # Ciclo 8: tipo errado nao grava repr
    safe_int as _safe_int_base,
)
from core.security import get_csrf_token, message_has_unsafe_chars, rate_limit

admin_bp = Blueprint('admin', __name__)

_PROCESS_STARTED_AT = time.monotonic()
_ONLINE_WINDOW_SECONDS = 90
_VALID_BUG_CATEGORIES = {'bug', 'clock', 'ui', 'network', 'economy', 'other'}
_VALID_BUG_SEVERITIES = {'low', 'medium', 'high', 'critical'}
_VALID_BUG_STATUSES = {'open', 'investigating', 'resolved', 'wontfix'}
# Ciclo 4: limites do Reportar Bug nomeados; as mensagens usam
# f-string com os numeros (padrao traduzivel do servidor, como a
# vitrine 'Escolha ate {n} itens.').
BUG_REPORT_RATE_LIMIT = 10
BUG_REPORT_RATE_WINDOW_SECONDS = 60
BUG_REPORT_TITLE_MIN_CHARS = 3
BUG_REPORT_TITLE_MAX_CHARS = 120
BUG_REPORT_DESCRIPTION_MIN_CHARS = 5
BUG_REPORT_DESCRIPTION_MAX_CHARS = 2000
# Login recente (senha/Google/cadastro) de no maximo 12h: o remember-token
# restaura sessao por dias sem provar identidade; telemetria completa e
# escrita administrativa nao podem viver so dele (cookie roubado = painel
# para sempre). 12h cobre o dia de trabalho sem quebrar o polling.
_ADMIN_FRESH_AUTH_SECONDS = 12 * 3600
# Cargos da equipe que podem usar o legado; support/readonly ficam no
# painel novo, com os limites de la.
_LEGACY_ALLOWED_ROLES = {'owner', 'admin'}
# Controles/bidi em texto livre de bug: forjam leitura no painel e em log.
_CONTROL_OR_BIDI_RE = re.compile(
    r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u202a-\u202e\u2066-\u2069\ufeff]')
# Segredo colado sem querer no relato (senha/token/hash) nao fica gravado
# em claro para todo admin ler depois; so o valor apos a chave e apagado.
_SECRET_VALUE_RE = re.compile(
    r'(?i)\b(password|senha|token|secret|segredo|api[_-]?key|authorization)'
    # Com ':'/'=' qualquer valor; so com espaco, valor longo (relato
    # legitimo "password field broken" nao e mutilado).
    r'(\s*[:=]\s*|\s+(?=[^\s,;]{12,}))([^\s,;]{4,})')
_BEARER_RE = re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}')
_HASH_RE = re.compile(r'\b(?:scrypt|pbkdf2)(?::[^\s]+)+')


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso_cutoff(seconds: int) -> str:
    return (_utc_now() - datetime.timedelta(seconds=seconds)).strftime('%Y-%m-%d %H:%M:%S')


def _parse_utc_ts(raw) -> datetime.datetime | None:
    # BLOB de data decodifica; str(b'...') nunca parseava e a conta
    # aparecia como "nunca acessou" mesmo ativa.
    if isinstance(raw, (bytes, bytearray, memoryview)):
        raw = bytes(raw).decode('utf-8', 'replace')
    text = raw.strip() if isinstance(raw, str) else ''
    if not text:
        return None
    # Normaliza sufixos comuns de ISO/Postgres/SQLite
    text = text.replace('T', ' ')
    if text.endswith('Z'):
        text = text[:-1]
    if '+' in text:
        text = text.split('+', 1)[0].strip()
    if '.' in text:
        text = text.split('.', 1)[0].strip()
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
        try:
            return datetime.datetime.strptime(text[:19], fmt).replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
    return None


def _format_inactivity(seconds: int | None, is_online: bool) -> str:
    if is_online:
        return 'Online agora'
    if seconds is None:
        return 'Nunca acessou'
    if seconds < 60:
        return f'{max(1, seconds)}s'
    minutes = seconds // 60
    if minutes < 60:
        return f'{minutes}m'
    hours = minutes // 60
    rem_min = minutes % 60
    if hours < 24:
        return f'{hours}h {rem_min}m' if rem_min else f'{hours}h'
    days = hours // 24
    rem_hours = hours % 24
    if days < 30:
        return f'{days}d {rem_hours}h' if rem_hours else f'{days}d'
    months = days // 30
    rem_days = days % 30
    return f'{months}me {rem_days}d' if rem_days else f'{months}me'


def _safe_int(val, default=0) -> int:
    # Helper unico de core.sanitize: a copia local nao tratava
    # OverflowError (limit=inf derrubava a lista com 500) nem teto de
    # magnitude/BLOB numerico.
    return _safe_int_base(val, default)


def _is_admin_value(raw) -> bool:
    """Mesma leitura saneada de is_user_admin para exibir/contar admins.

    Antes a lista/contagem usava str(raw) == '1': admin gravado como
    BLOB b'1' ou float 1.0 tinha acesso de verdade mas aparecia como
    nao-admin (admin invisivel na propria telemetria).
    """
    if isinstance(raw, float):
        return raw == 1.0
    try:
        return int(_as_text(raw).strip()) == 1 if isinstance(
            raw, (bytes, bytearray, memoryview, str)) else int(raw) == 1
    except (TypeError, ValueError, OverflowError):
        return False


def _clean_free_text(value: str, *, keep_newlines: bool = False) -> str:
    """Remove controles/bidi e apaga valor de segredo colado no relato."""
    text = _CONTROL_OR_BIDI_RE.sub('', value)
    if not keep_newlines:
        text = text.replace('\r', ' ').replace('\n', ' ')
    text = _BEARER_RE.sub('Bearer [removido]', text)
    text = _HASH_RE.sub('[hash removido]', text)
    return _SECRET_VALUE_RE.sub(r'\1\2[removido]', text)


def _strict_text(data: dict, field: str) -> str | None:
    """Campo textual do cliente: ausente vira '', tipo errado vira None.

    str(['a']) gravava "['a']" como titulo/nota (confusao de tipo);
    quem chama traduz None para 400, sem interpretacao criativa.
    """
    value = data.get(field)
    if value is None:
        return ''
    if not isinstance(value, str):
        return None
    return value.encode('utf-8', 'replace').decode('utf-8')


def _owner_username() -> str:
    # Mesmo dono da API interna (admin_api._owner_username).
    return os.environ.get('ADMIN_OWNER_USER', '').strip() or 'Gabriel'


def _admin_access(conn):
    """(username, motivo_negacao). Motivo: '', 'anon', 'not_admin',
    'team_blocked' ou 'stale_auth'.

    Beta 342: so o dono do ambiente ou membro ativo owner/admin da
    equipe (admin_users) entra; is_admin=1 fora da equipe nao e mais
    porta paralela sem 2FA/cargo. Desativar/rebaixar no painel novo
    revoga tambem o legado. Login recente (auth_time) continua
    exigido: remember restaurado nao abre telemetria.
    """
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return None, 'anon'
    if username.casefold() == _owner_username().casefold():
        # Integracao 1 (B9): membro-sombra com o nome do dono barra
        # tambem o legado, igual a API interna (_authenticate):
        # identidade ambigua nao entra por nenhuma das portas ate o
        # dono remover/renomear a linha da equipe. Vale qualquer
        # cargo/estado da sombra, como na API.
        for row in conn.execute(
                'SELECT username FROM admin_users').fetchall():
            if _as_text(row['username']).casefold() == username.casefold():
                return None, 'team_blocked'
    else:
        # Equipe e pequena; casefold em Python porque LOWER() do SQLite
        # so dobra ASCII e o nick da equipe pode diferir na caixa.
        member = None
        for row in conn.execute(
                'SELECT username, role, is_active FROM admin_users').fetchall():
            if _as_text(row['username']).casefold() == username.casefold():
                member = row
                break
        if member is None:
            return None, 'not_admin'
        role = _as_text(member['role']).strip().lower()
        active_raw = member['is_active']
        active_text = _as_text(active_raw).strip() if isinstance(
            active_raw, (bytes, bytearray, memoryview, str)) \
            else str(active_raw).strip()
        if active_text != '1' or role not in _LEGACY_ALLOWED_ROLES:
            return None, 'team_blocked'
    auth_time = session.get('auth_time')
    if isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) \
            or not (0 <= time.time() - auth_time <= _ADMIN_FRESH_AUTH_SECONDS):
        return None, 'stale_auth'
    return username, ''


def _require_admin_session(conn):
    username, reason = _admin_access(conn)
    if reason == 'anon':
        return None, (jsonify({'error': 'Entre na sua conta para continuar.'}), 401)
    if reason == 'stale_auth':
        return None, (jsonify({
            'error': 'Por segurança, entre novamente na sua conta para '
                     'usar o painel administrativo.'}), 403)
    if reason:
        return None, (jsonify({'error': 'Acesso restrito a administradores.'}), 403)
    return username, None


# --- Ciclo 11 (latencia painel interno): limpo em SQL + sujo em Python ---
# Overview/users varriam TODOS os usuarios p/ Python a cada poll de
# 15 s (5,0 s / 4,4 s a 200 mil contas). SQL puro nao fecha: a
# semantica em base suja (_safe_int texto/float/BLOB/'inf',
# _parse_utc_ts tolerante, inventario JSON, lower Unicode, repr de
# BLOB no payload, presenca duplicada multiplicando o JOIN) nao e
# expressavel em SQL portatil SQLite x Postgres pelo tradutor.
# Desenho (auditoria ciclo 11): cada secao define em SQL o que e
# linha LIMPA — onde a expressao SQL e provadamente igual ao Python
# atual — agrega/filtra/ordena so as limpas no banco, busca as
# SUJAS e roda nelas o codigo Python atual, mesclando. Payload
# identico em base suja. Mescla 344: o ramo sujo roda o _safe_int
# da 343 (core.sanitize) — coins='inf'/gigante vira o padrao em
# vez do OverflowError/500 que os ciclos preservavam.
# Empate de ordenacao fixo por id ASC (a ordem da varredura atual
# no SQLite; deterministico no Postgres). now e parametro p/ o
# teste congelar o relogio; a rota passa o now que ja calcula.


def _admin_canon_ts_sql(col):
    """1 so se col e texto 'YYYY-MM-DD' ou 'YYYY-MM-DD HH:MM:SS'
    valido de calendario, ano >= 0001 — a forma em que datetime()
    (SQLite normaliza; tradutor PG anula impossivel) devolve a
    propria entrada e _parse_utc_ts le o mesmo instante. T/Z/
    offset/fracao/digito unico/impossivel/BLOB caem p/ sujo."""
    return (
        f"(CASE WHEN {col} = CAST({col} AS TEXT) "
        f"AND SUBSTR({col}, 1, 4) >= '0001' "
        f"AND (datetime({col}) = {col} "
        f"OR (LENGTH({col}) = 10 "
        f"AND datetime({col}) = ({col} || ' 00:00:00'))) "
        f"THEN 1 ELSE 0 END)")


def _admin_num_sql(col):
    """NULL ou inteiro de verdade dentro do int4: onde
    _safe_int/max(0,...) em Python e a expressao SQL coincidem.
    Texto '1_000'/'1.9', BLOB e gigante caem p/ sujo."""
    return (f"({col} IS NULL OR ({col} = CAST({col} AS INTEGER) "
            f"AND {col} BETWEEN -2147483647 AND 2147483647))")


def _admin_txt_sql(col):
    """NULL ou texto de verdade (BLOB falha a igualdade no SQLite;
    no Postgres a coluna TEXT sempre passa)."""
    return f"({col} IS NULL OR {col} = CAST({col} AS TEXT))"


def _admin_joined_sql(fields, clean_extra, date_clean=True):
    """Subquery users LEFT JOIN presenca (JOIN como esta: gemea de
    presenca multiplica a linha, como hoje) com eff (atividade
    efetiva canonica: presenca, senao login) e clean calculados
    UMA vez — repetir a expressao em cada agregado deixava o
    prototipo mais lento que o atual (auditoria ciclo 11)."""
    canon_seen = _admin_canon_ts_sql('p.last_seen_at')
    canon_login = _admin_canon_ts_sql('u.last_login')
    eff = (
        f"CASE WHEN {canon_seen} = 1 "
        f"THEN CASE WHEN LENGTH(p.last_seen_at) = 10 "
        f"THEN p.last_seen_at || ' 00:00:00' ELSE p.last_seen_at END "
        f"WHEN (p.last_seen_at IS NULL OR p.last_seen_at = '') "
        f"AND {canon_login} = 1 "
        f"THEN CASE WHEN LENGTH(u.last_login) = 10 "
        f"THEN u.last_login || ' 00:00:00' ELSE u.last_login END "
        f"ELSE NULL END")
    if date_clean:
        date_ok = (
            f"({canon_seen} = 1 "
            f"OR ((p.last_seen_at IS NULL OR p.last_seen_at = '') "
            f"AND ({canon_login} = 1 OR u.last_login IS NULL "
            f"OR u.last_login = '')))")
        clean = f"({clean_extra}) AND {date_ok}"
    else:
        clean = f"({clean_extra})"
    return (
        f"SELECT {fields}, {eff} AS eff, "
        f"CASE WHEN {clean} THEN 1 ELSE 0 END AS clean "
        f"FROM users u LEFT JOIN user_presence p "
        f"ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)")


def _admin_threshold(now, seconds):
    """Limiar de eff p/ diff_sec <= seconds: com now tendo
    microssegundos e timestamp de segundo inteiro, vale
    eff >= floor(now) - seconds (texto canonico compara
    lexicalmente; futuro entra em active_* e em nenhum
    inactive_*, como hoje)."""
    floor = now.replace(microsecond=0)
    return (floor - datetime.timedelta(seconds=seconds)).strftime(
        '%Y-%m-%d %H:%M:%S')


_ADMIN_USER_FIELDS = (
    "u.id AS _uid, u.username AS username, "
    "u.display_name AS display_name, u.coins AS coins, "
    "u.pentacoins AS pentacoins, u.rating AS rating, "
    "u.last_login AS last_login, u.google_sub AS google_sub, "
    "u.is_admin AS is_admin, "
    "u.presence_invisible AS presence_invisible, "
    "p.last_seen_at AS last_seen_at")
# Ciclo 14 (overview, variante A da auditoria de latencia):
# joined enxuto so p/ o agg agrupado por bucket — o agg nao le
# username/display/avatar/presenca, so estes campos (eff/clean
# seguem calculados dentro do joined, como sempre). O joined
# cheio continua p/ sujos/wallets/users, intocado.
_ADMIN_AGG_FIELDS = (
    "u.coins AS coins, u.pentacoins AS pentacoins, "
    "u.rating AS rating, u.google_sub AS google_sub, "
    "u.is_admin AS is_admin")
_ADMIN_COINS_CLAMP = ("CASE WHEN COALESCE(coins, 0) < 0 THEN 0 "
                      "ELSE COALESCE(coins, 0) END")
_ADMIN_PENTA_CLAMP = ("CASE WHEN COALESCE(pentacoins, 0) < 0 THEN 0 "
                      "ELSE COALESCE(pentacoins, 0) END")



def _admin_coins_from_missions(conn):
    """Emissao de missoes resgatadas, hibrido limpo/sujo (Ciclo 12).

    Antes: DISTINCT decodificado sobre TODAS as resgatadas (a gemea
    TEXT+BLOB conta 1x) ordenava a tabela inteira a cada poll.
    Limpo (username texto de verdade, mission_id inteiro de
    verdade, claimed NULL ou inteiro de verdade) agrupa direto —
    a PK (username, mission_id) garante par unico. Sujo roda a
    consulta antiga so nele; par sujo com mission_id canonico que
    ja tem linha limpa resgatada do mesmo par nao conta 2x
    (gemea BLOB da linha limpa). Mescla 344: mission_id='inf'
    sujo cai no _safe_int da 343 (padrao, sem OverflowError)."""
    rewards = {m.id: m.reward for m in MISSION_DEFINITIONS}
    clean = ("(CASE WHEN username IS NOT NULL "
             "AND username = CAST(username AS TEXT) "
             "AND mission_id = CAST(mission_id AS INTEGER) "
             f"AND {_admin_num_sql('claimed')} "
             "THEN 1 ELSE 0 END)")
    owners = {}
    for row in conn.execute(
            f"SELECT mission_id AS mid, COUNT(*) AS owners "
            f"FROM missions WHERE {clean} = 1 AND claimed >= 1 "
            f"GROUP BY mission_id").fetchall():
        mid = _safe_int(row['mid'])
        owners[mid] = owners.get(mid, 0) + _safe_int(row['owners'])
    for row in conn.execute(
            f"SELECT DISTINCT CAST(username AS TEXT) AS uname, "
            f"CAST(mission_id AS TEXT) AS mid FROM missions "
            f"WHERE {clean} = 0 "
            f"AND COALESCE(CAST(claimed AS INTEGER), 0) >= 1"
            ).fetchall():
        uname = row['uname']
        mid_text = row['mid']
        # Gemea suja de linha limpa resgatada: so com mission_id
        # canonico o par decodificado pode ser o mesmo da linha
        # limpa (' 4 '/'04'/'1.5' sao pares distintos no DISTINCT
        # antigo e contam a parte, como hoje).
        if uname is not None and isinstance(mid_text, str) \
                and mid_text == str(_safe_int(mid_text)) \
                and conn.execute(
                    f"SELECT 1 FROM missions "
                    f"WHERE username = ? AND mission_id = ? "
                    f"AND {clean} = 1 AND claimed >= 1",
                    (uname, _safe_int(mid_text))).fetchone():
            continue
        mid = _safe_int(mid_text)
        owners[mid] = owners.get(mid, 0) + 1
    return sum(rewards.get(mid, 0) * count
               for mid, count in owners.items())


def _admin_games_played_for(conn, names):
    """games_played so dos nomes dados (IN em lotes de 400), pelo
    _as_text(username) da 343: BLOB decodificado casa com o CAST
    AS TEXT do player, como na lista da 343."""
    counts = {}
    names = sorted(set(names))
    for start in range(0, len(names), 400):
        chunk = names[start:start + 400]
        marks = ', '.join('?' for _name in chunk)
        for row in conn.execute(
                f"SELECT player, COUNT(*) AS cnt FROM ("
                f"SELECT CAST(white_user AS TEXT) AS player "
                f"FROM games WHERE white_user IS NOT NULL "
                f"AND white_user != '' "
                f"AND CAST(white_user AS TEXT) IN ({marks}) "
                f"UNION ALL "
                f"SELECT CAST(black_user AS TEXT) AS player "
                f"FROM games WHERE black_user IS NOT NULL "
                f"AND black_user != '' "
                f"AND CAST(black_user AS TEXT) IN ({marks})"
                f") t GROUP BY player",
                (*chunk, *chunk)).fetchall():
            counts[_as_text(row['player'])] = _safe_int(row['cnt'])
    return counts

def _admin_overview_users(conn, now):
    """Secao usuarios/economia do overview sem varrer todos."""
    clean_extra = " AND ".join((
        _admin_num_sql('u.coins'), _admin_num_sql('u.pentacoins'),
        _admin_num_sql('u.rating'), _admin_txt_sql('u.google_sub'),
        "(u.is_admin IS NULL OR (u.is_admin IN (0, 1, '0', '1') "
         "AND CAST(u.is_admin AS TEXT) IN ('0', '1')))"))
    joined = _admin_joined_sql(_ADMIN_USER_FIELDS, clean_extra)
    thr = {s: _admin_threshold(now, s)
           for s in (90, 900, 86400, 7 * 86400, 30 * 86400)}
    # Ciclo 14 (overview variante A, sem decisao do Gabriel):
    # agg agrupado por bucket em vez de ~10 SUM(CASE WHEN
    # eff...) + 6 somas de rating. O SQLite achata o joined e
    # substituia a expressao de eff (com os dois canon de data)
    # em cada SUM; agrupando, eff e avaliado so no CASE do bk.
    # bk: 0=online (eff>=90s), 1=<=15m, 2=<=24h, 3=1-7d,
    # 4=7-30d, 5=>30d, 6=nunca (eff NULL); rb: faixa de rating
    # 0-5 (mesmos cortes 600/800/1000/1200/1500, NULL=400);
    # gf/af: google/admin como nos contadores antigos.
    # Contadores acumulados sao somas de prefixos de bk
    # (online=bk0, active_15m=bk0+bk1, ..., inactive_1_7d=bk3,
    # inactive_7_30d=bk4, inactive_30d_plus=bk5, never=bk6) —
    # payload identico ao agg antigo, provado na fixture suja
    # de test_ciclo14_back (empates, BLOB, erros). Teto de
    # retorno 7x6x2x2=168 grupos; base vazia = 0 grupos = tudo
    # zero/max_coins=0, como o COALESCE antigo. MATERIALIZED
    # (variante B, -42% no agg) segue decisao do Gabriel: nao
    # usado aqui nem no _admin_joined_sql (nas outras consultas
    # materializar regrede — auditoria ciclo 14).
    joined_slim = _admin_joined_sql(_ADMIN_AGG_FIELDS, clean_extra)
    _bk = ("CASE WHEN eff IS NULL THEN 6 "
           "WHEN eff >= ? THEN 0 WHEN eff >= ? THEN 1 "
           "WHEN eff >= ? THEN 2 WHEN eff >= ? THEN 3 "
           "WHEN eff >= ? THEN 4 ELSE 5 END")
    _rb = ("CASE WHEN COALESCE(rating, 400) < 600 THEN 0 "
           "WHEN COALESCE(rating, 400) < 800 THEN 1 "
           "WHEN COALESCE(rating, 400) < 1000 THEN 2 "
           "WHEN COALESCE(rating, 400) < 1200 THEN 3 "
           "WHEN COALESCE(rating, 400) < 1500 THEN 4 "
           "ELSE 5 END")
    _gf = ("CASE WHEN google_sub IS NOT NULL "
           "AND google_sub <> '' THEN 1 ELSE 0 END")
    _af = ("CASE WHEN TRIM(CAST(is_admin AS TEXT)) = '1' "
           "THEN 1 ELSE 0 END")
    _agg_rows = conn.execute(
        f"SELECT {_bk} AS bk, {_rb} AS rb, {_gf} AS gf, "
        f"{_af} AS af, COUNT(*) AS n, "
        f"SUM({_ADMIN_COINS_CLAMP}) AS coins, "
        f"MAX({_ADMIN_COINS_CLAMP}) AS maxc, "
        f"SUM({_ADMIN_PENTA_CLAMP}) AS penta, "
        f"SUM(CASE WHEN {_ADMIN_PENTA_CLAMP} > 0 "
        f"THEN 1 ELSE 0 END) AS up "
        f"FROM ({joined_slim}) AS joined_users "
        f"WHERE clean = 1 GROUP BY bk, rb, gf, af",
        (thr[90], thr[900], thr[86400], thr[7 * 86400],
         thr[30 * 86400]),
    ).fetchall()
    _bk_counts = [0] * 7
    _rb_counts = [0] * 6
    _agg_total = _agg_google = _agg_admins = 0
    _agg_coins = _agg_max_coins = _agg_penta = _agg_up = 0
    for _row in _agg_rows:
        _n = _safe_int(_row['n'])
        _bk_counts[_safe_int(_row['bk'])] += _n
        _rb_counts[_safe_int(_row['rb'])] += _n
        _agg_total += _n
        if _safe_int(_row['gf']):
            _agg_google += _n
        if _safe_int(_row['af']):
            _agg_admins += _n
        _agg_coins += _safe_int(_row['coins'])
        if _safe_int(_row['maxc']) > _agg_max_coins:
            _agg_max_coins = _safe_int(_row['maxc'])
        _agg_penta += _safe_int(_row['penta'])
        _agg_up += _safe_int(_row['up'])
    counters = {
        'online_now': _bk_counts[0],
        'active_15m': sum(_bk_counts[:2]),
        'active_24h': sum(_bk_counts[:3]),
        'active_7d': sum(_bk_counts[:4]),
        'active_30d': sum(_bk_counts[:5]),
        'inactive_1_7d': _bk_counts[3],
        'inactive_7_30d': _bk_counts[4],
        'inactive_30d_plus': _bk_counts[5],
        'never_seen': _bk_counts[6],
        'google_linked': _agg_google,
        'admins': _agg_admins,
        'total_coins': _agg_coins,
        'max_coins': _agg_max_coins,
        'total_pentacoins': _agg_penta,
        'users_with_pentacoins': _agg_up,
    }
    rating_buckets = {
        '400-599': _rb_counts[0],
        '600-799': _rb_counts[1],
        '800-999': _rb_counts[2],
        '1000-1199': _rb_counts[3],
        '1200-1499': _rb_counts[4],
        '1500+': _rb_counts[5],
    }
    total_users = _agg_total

    # Sujas: o loop Python atual, so nelas (inventario e wallets
    # tem ramo proprio abaixo — sujo de data nao tira a linha das
    # wallets, e inventario agrupa por valor distinto).
    dirty_rows = conn.execute(
        f"SELECT _uid, username, display_name, coins, pentacoins, "
        f"rating, last_login, google_sub, is_admin, "
        f"presence_invisible, last_seen_at "
        f"FROM ({joined}) AS joined_users WHERE clean = 0"
    ).fetchall()
    total_users += len(dirty_rows)
    for row in dirty_rows:
        coins = max(0, _safe_int(row['coins'], 0))
        penta = max(0, _safe_int(row['pentacoins'], 0))
        rating = _safe_int(row['rating'], 400)
        counters['total_coins'] += coins
        if coins > counters['max_coins']:
            counters['max_coins'] = coins
        counters['total_pentacoins'] += penta
        if penta > 0:
            counters['users_with_pentacoins'] += 1
        if _as_text(row['google_sub']):
            counters['google_linked'] += 1
        if _is_admin_value(row['is_admin']):
            counters['admins'] += 1
        if rating < 600:
            rating_buckets['400-599'] += 1
        elif rating < 800:
            rating_buckets['600-799'] += 1
        elif rating < 1000:
            rating_buckets['800-999'] += 1
        elif rating < 1200:
            rating_buckets['1000-1199'] += 1
        elif rating < 1500:
            rating_buckets['1200-1499'] += 1
        else:
            rating_buckets['1500+'] += 1
        last_dt = (_parse_utc_ts(row['last_seen_at'])
                   or _parse_utc_ts(row['last_login']))
        if last_dt is None:
            counters['never_seen'] += 1
        else:
            diff_sec = max(0, int((now - last_dt).total_seconds()))
            if diff_sec <= _ONLINE_WINDOW_SECONDS:
                counters['online_now'] += 1
            if diff_sec <= 15 * 60:
                counters['active_15m'] += 1
            if diff_sec <= 24 * 3600:
                counters['active_24h'] += 1
            if diff_sec <= 7 * 86400:
                counters['active_7d'] += 1
            if diff_sec <= 30 * 86400:
                counters['active_30d'] += 1
            if 24 * 3600 < diff_sec <= 7 * 86400:
                counters['inactive_1_7d'] += 1
            elif 7 * 86400 < diff_sec <= 30 * 86400:
                counters['inactive_7_30d'] += 1
            elif diff_sec > 30 * 86400:
                counters['inactive_30d_plus'] += 1

    # Wallets: limpo proprio (sem data). Limpos top-8 no banco;
    # sujos todos, mescla e reordena por (-score, id).
    wallet_clean = " AND ".join((
        "(u.username = CAST(u.username AS TEXT))",
        _admin_txt_sql('u.display_name'),
        _admin_num_sql('u.coins'), _admin_num_sql('u.pentacoins'),
        _admin_num_sql('u.rating')))
    wallet_joined = _admin_joined_sql(
        _ADMIN_USER_FIELDS, wallet_clean, date_clean=False)
    score_sql = f"({_ADMIN_PENTA_CLAMP} * 1000 + {_ADMIN_COINS_CLAMP})"
    wallet_rows = conn.execute(
        f"SELECT _uid, username, display_name, coins, pentacoins, "
        f"rating FROM ({wallet_joined}) AS joined_users "
        f"WHERE clean = 1 ORDER BY {score_sql} DESC, _uid ASC "
        f"LIMIT 8").fetchall()
    wallet_rows += conn.execute(
        f"SELECT _uid, username, display_name, coins, pentacoins, "
        f"rating FROM ({wallet_joined}) AS joined_users "
        f"WHERE clean = 0").fetchall()
    wallets = []
    for row in wallet_rows:
        coins = max(0, _safe_int(row['coins'], 0))
        penta = max(0, _safe_int(row['pentacoins'], 0))
        wallets.append((-(penta * 1000 + coins), _safe_int(row['_uid']), {
            'username': _as_text(row['username']),
            'display_name': _as_text(row['display_name']) or _as_text(row['username']),
            'coins': coins,
            'pentacoins': penta,
            'rating': _safe_int(row['rating'], 400),
        }))
    wallets.sort(key=lambda item: (item[0], item[1]))
    top_wallets = [wallet for _score, _uid, wallet in wallets[:8]]

    # Ciclo 13 (overview): inventario agrupado por valor distinto
    # SEM o JOIN de presenca. A gemea TEXT+BLOB multiplicava a
    # contagem no JOIN antigo; aqui a base conta usuarios e a
    # correcao soma (c-1) por inventario so quando ha gemea
    # casada. Gatilho sem consulta extra: total_users neste ponto
    # e agg.total + sujos = linhas do JOIN users x presenca
    # (SUM max(1,c(u))); igual a soma da base (nº de usuarios)
    # <=> nenhuma gemea casada. Diferente: 1 consulta agregada
    # (a chave da gemea nunca vem p/ Python — CAST de BLOB
    # invalido levantaria no fetch onde o JOIN nao levantava).
    # Payload identico: n(grupo) = SUM max(1,c) = base + extra,
    # first_id nao muda com a multiplicacao, ordem dos grupos e
    # erros de parse os mesmos. No PG a PK impede gemea e a
    # extra nunca roda. Corrida cadastro+gemea entre as secoes
    # pode pular a correcao num poll (telemetria; proximo corrige).
    total_unlocked_items = 0
    catalog_value_coins = 0
    catalog_value_penta = 0
    item_counts = {}
    item_first = {}
    _inv_rows = conn.execute(
        "SELECT inventory, COUNT(*) AS n, MIN(id) AS first_id "
        "FROM users GROUP BY inventory").fetchall()
    _inv_extra = {}
    if sum(_safe_int(r['n']) for r in _inv_rows) != total_users:
        for _er in conn.execute(
                "SELECT u.inventory AS inventory, "
                "SUM(d.c - 1) AS extra FROM users u "
                "JOIN (SELECT CAST(username AS TEXT) AS k, "
                "COUNT(*) AS c FROM user_presence "
                "GROUP BY CAST(username AS TEXT) "
                "HAVING COUNT(*) > 1) d "
                "ON CAST(u.username AS TEXT) = d.k "
                "GROUP BY u.inventory").fetchall():
            _inv_extra[_er['inventory']] = _safe_int(_er['extra'])
    for row in _inv_rows:
        n = _safe_int(row['n']) + _inv_extra.get(row['inventory'], 0)
        first_id = _safe_int(row['first_id'])
        try:
            inv = json.loads(_as_text(row['inventory']) or '[]')
        except (TypeError, ValueError):
            continue
        if not isinstance(inv, list):
            continue
        seen_inv = set()
        for pos, item_id in enumerate(inv):
            if isinstance(item_id, str) and item_id \
                    and item_id not in seen_inv:
                seen_inv.add(item_id)
                total_unlocked_items += n
                item_counts[item_id] = item_counts.get(item_id, 0) + n
                first = (first_id, pos)
                if item_id not in item_first or first < item_first[item_id]:
                    item_first[item_id] = first
                if item_id in SHOP_ITEMS:
                    catalog_value_coins += \
                        _safe_int(SHOP_ITEMS[item_id], 0) * n
                elif item_id in PENTACOIN_ITEMS:
                    catalog_value_penta += \
                        _safe_int(PENTACOIN_ITEMS[item_id], 0) * n
    top_items = sorted(
        [
            {
                'item_id': k,
                'owners': v,
                'currency': ('pentacoin' if k in PENTACOIN_ITEMS
                             else 'camarcoin'),
                'price': PENTACOIN_ITEMS.get(k, SHOP_ITEMS.get(k, 0)),
            }
            for k, v in item_counts.items()
        ],
        key=lambda x: (-x['owners'], item_first[x['item_id']]),
    )[:10]

    return {
        'total_users': total_users,
        'rating_buckets': rating_buckets,
        'top_wallets': top_wallets,
        'top_items': top_items,
        'total_unlocked_items': total_unlocked_items,
        'catalog_value_coins': catalog_value_coins,
        'catalog_value_penta': catalog_value_penta,
        **counters,
    }


def _admin_user_entry(row, now):
    """Linha do payload de users com as leituras da 343 (_as_text
    decodifica BLOB em vez da repr str(b'...'))."""
    uname = _as_text(row['username'])
    dname = _as_text(row['display_name']) or uname
    last_dt = (_parse_utc_ts(row['last_seen_at'])
               or _parse_utc_ts(row['last_login']))
    diff_sec = (max(0, int((now - last_dt).total_seconds()))
                if last_dt else None)
    is_online = diff_sec is not None and diff_sec <= _ONLINE_WINDOW_SECONDS
    return {
        'username': uname,
        'display_name': dname,
        'online': is_online,
        # Leitura unica de privacidade: 'False'/0.0/BLOB nao invertem.
        'invisible': presence_invisible_value(row['presence_invisible']),
        'last_seen_at': (last_dt.strftime('%Y-%m-%d %H:%M:%S UTC')
                         if last_dt else ''),
        'inactive_seconds': diff_sec,
        'inactive_label': _format_inactivity(diff_sec, is_online),
        'rating': _safe_int(row['rating'], 400),
        'coins': max(0, _safe_int(row['coins'], 0)),
        'pentacoins': max(0, _safe_int(row['pentacoins'], 0)),
        'games_played': 0,
        'google_linked': bool(_as_text(row['google_sub'])),
        'is_admin': _is_admin_value(row['is_admin']),
        'country_code': _as_text(row['country_code']),
        '_uid': _safe_int(row['_uid']),
    }


def _admin_user_matches(entry, filter_mode, query_text):
    """Filtro/busca atuais em Python (ramo sujo)."""
    if query_text and query_text not in entry['username'].lower() \
            and query_text not in entry['display_name'].lower():
        return False
    diff_sec = entry['inactive_seconds']
    is_online = entry['online']
    if filter_mode == 'online' and not is_online:
        return False
    if filter_mode == 'inactive' and is_online:
        return False
    if filter_mode == 'inactive_24h' and (
            is_online or diff_sec is None or diff_sec > 24 * 3600):
        return False
    if filter_mode == 'inactive_7d' and (
            diff_sec is None or diff_sec <= 24 * 3600
            or diff_sec > 7 * 86400):
        return False
    if filter_mode == 'inactive_30d' and (
            diff_sec is None or diff_sec <= 7 * 86400):
        return False
    if filter_mode == 'never' and diff_sec is not None:
        return False
    return True


_ADMIN_GAMES_COUNTS_SQL = (
    "SELECT player, COUNT(*) AS cnt FROM ("
    "SELECT CAST(white_user AS TEXT) AS player FROM games "
    "WHERE white_user IS NOT NULL AND white_user != '' "
    "UNION ALL "
    "SELECT CAST(black_user AS TEXT) AS player FROM games "
    "WHERE black_user IS NOT NULL AND black_user != ''"
    ") t GROUP BY player")


def _admin_users_page(conn, now, filter_mode, query_text, sort_by, limit):
    """Pagina de users: candidatos limpos ordenados no banco
    (<= limit bastam: sujo so desloca), sujos filtrados em Python,
    mescla com a chave atual + desempate id, corta limit."""
    clean_parts = [
        "(u.username = CAST(u.username AS TEXT))",
        _admin_txt_sql('u.display_name'),
        _admin_txt_sql('u.google_sub'),
        _admin_txt_sql('u.country_code'),
        _admin_num_sql('u.coins'), _admin_num_sql('u.pentacoins'),
        _admin_num_sql('u.rating'),
        "(u.is_admin IS NULL OR (u.is_admin IN (0, 1, '0', '1') "
        "AND CAST(u.is_admin AS TEXT) IN ('0', '1')))",
        "(u.presence_invisible IS NULL "
        "OR u.presence_invisible IN (0, 1, '0', '1') "
        "OR CAST(u.presence_invisible AS TEXT) IN ('', 'false'))",
    ]
    search_where = ''
    search_params = []
    if query_text:
        if query_text.isascii():
            # So İ/K tem lower() contendo ASCII sem ser ASCII —
            # linha com eles e suja; o resto casa com LOWER/LIKE
            # escapado nos dois bancos.
            clean_parts.append(
                "(u.username NOT LIKE '%İ%' "
                "AND u.username NOT LIKE '%K%' "
                "AND COALESCE(u.display_name, '') NOT LIKE '%İ%' "
                "AND COALESCE(u.display_name, '') NOT LIKE '%K%')")
            pattern = '%' + query_text.replace(
                '\\', '\\\\').replace('%', '\\%').replace(
                '_', '\\_') + '%'
            search_where = (
                "AND (LOWER(username) LIKE ? ESCAPE '\\' "
                "OR LOWER(COALESCE(NULLIF(display_name, ''), "
                "username)) LIKE ? ESCAPE '\\') ")
            search_params = [pattern, pattern]
        else:
            # Busca nao-ASCII: linha com username/display nao-ASCII
            # e suja (LENGTH chars x bytes via CAST AS BLOB, que o
            # tradutor vira convert_to); limpa ASCII nao casa.
            clean_parts.append(
                "(LENGTH(u.username) "
                "= LENGTH(CAST(u.username AS BLOB)) "
                "AND (u.display_name IS NULL "
                "OR LENGTH(u.display_name) "
                "= LENGTH(CAST(u.display_name AS BLOB))))")
            search_where = "AND 1 = 0 "
    fields = _ADMIN_USER_FIELDS + ", u.country_code AS country_code"
    joined = _admin_joined_sql(fields, " AND ".join(clean_parts))

    thr90 = _admin_threshold(now, 90)
    thr24h = _admin_threshold(now, 86400)
    thr7d = _admin_threshold(now, 7 * 86400)
    # inactive_30d hoje e diff > 7d (nao 30d) — manter.
    filter_sql = {
        'online': ("AND eff >= ? ", [thr90]),
        'inactive': ("AND (eff IS NULL OR eff < ?) ", [thr90]),
        'inactive_24h': ("AND eff >= ? AND eff < ? ",
                         [thr24h, thr90]),
        'inactive_7d': ("AND eff >= ? AND eff < ? ",
                        [thr7d, thr24h]),
        'inactive_30d': ("AND eff < ? ", [thr7d]),
        'never': ("AND eff IS NULL ", []),
    }.get(filter_mode, ('', []))
    floor_text = now.replace(microsecond=0).strftime('%Y-%m-%d %H:%M:%S')
    capped_eff = (f"CASE WHEN eff > '{floor_text}' "
                  f"THEN '{floor_text}' ELSE eff END")
    order_sql = {
        'inactivity': f"(eff IS NULL) DESC, {capped_eff} ASC, _uid ASC",
        'rating': "COALESCE(rating, 400) DESC, _uid ASC",
        'coins': f"{_ADMIN_COINS_CLAMP} DESC, _uid ASC",
        'pentacoins': f"{_ADMIN_PENTA_CLAMP} DESC, _uid ASC",
        'games': "games_played DESC, _uid ASC",
    }.get(sort_by,
          f"(eff IS NULL) ASC, {capped_eff} DESC, _uid ASC")
    games_join = ''
    games_field = ''
    if sort_by == 'games':
        # Agrupamento de partidas so nesta ordenacao (scan no
        # banco, retorno pequeno) — residuo assumido.
        games_join = (f"LEFT JOIN ({_ADMIN_GAMES_COUNTS_SQL}) "
                      f"AS game_counts "
                      f"ON game_counts.player = joined_users.username ")
        games_field = ", COALESCE(game_counts.cnt, 0) AS games_played"
    select_fields = ("_uid, username, display_name, coins, "
                     "pentacoins, rating, last_login, google_sub, "
                     "is_admin, country_code, presence_invisible, "
                     "last_seen_at")
    clean_rows = conn.execute(
        f"SELECT {select_fields}{games_field}, "
        f"COUNT(*) OVER () AS total_clean "
        f"FROM ({joined}) AS joined_users {games_join}"
        f"WHERE clean = 1 {search_where}{filter_sql[0]}"
        f"ORDER BY {order_sql} LIMIT ?",
        (*search_params, *filter_sql[1], limit)).fetchall()
    total_clean = (_safe_int(clean_rows[0]['total_clean'])
                   if clean_rows else 0)
    entries = []
    for row in clean_rows:
        entry = _admin_user_entry(row, now)
        if sort_by == 'games':
            entry['games_played'] = _safe_int(row['games_played'])
        entries.append(entry)
    # Ciclo 12: ramo sujo SEM o JOIN de partidas — com linha suja
    # presente ele agrupava todas as partidas de novo (~200 ms a
    # 100 mil partidas). games_played das sujas que casaram vem
    # depois, pela consulta IN em lotes; o agrupamento inteiro
    # roda 1x, so no ramo limpo que ordena por ele.
    dirty_rows = conn.execute(
        f"SELECT {select_fields} "
        f"FROM ({joined}) AS joined_users "
        f"WHERE clean = 0").fetchall()
    dirty_matched = 0
    dirty_entries = []
    for row in dirty_rows:
        entry = _admin_user_entry(row, now)
        if _admin_user_matches(entry, filter_mode, query_text):
            dirty_matched += 1
            dirty_entries.append(entry)
    if sort_by == 'games' and dirty_entries:
        counts = _admin_games_played_for(
            conn, [entry['username'] for entry in dirty_entries])
        for entry in dirty_entries:
            entry['games_played'] = counts.get(entry['username'], 0)
    entries.extend(dirty_entries)

    if sort_by == 'inactivity':
        entries.sort(key=lambda u: (
            0 if u['inactive_seconds'] is None else 1,
            -(u['inactive_seconds'] or 0), u['_uid']))
    elif sort_by == 'rating':
        entries.sort(key=lambda u: (-u['rating'], u['_uid']))
    elif sort_by == 'coins':
        entries.sort(key=lambda u: (-u['coins'], u['_uid']))
    elif sort_by == 'pentacoins':
        entries.sort(key=lambda u: (-u['pentacoins'], u['_uid']))
    elif sort_by == 'games':
        entries.sort(key=lambda u: (-u['games_played'], u['_uid']))
    else:
        entries.sort(key=lambda u: (
            u['inactive_seconds'] is None,
            u['inactive_seconds']
            if u['inactive_seconds'] is not None else 10 ** 12,
            u['_uid']))
    page = entries[:limit]

    if sort_by != 'games' and page:
        # games_played so p/ a pagina (<=200), pelos indices cast
        # existentes; busca pelo _as_text(username) da 343. Fora
        # de sort=games nao agrupa todas
        # as partidas.
        counts = _admin_games_played_for(
            conn, [entry['username'] for entry in page])
        for entry in page:
            entry['games_played'] = counts.get(entry['username'], 0)
    for entry in page:
        del entry['_uid']
    return total_clean + dirty_matched, page


@admin_bp.route('/admin', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_panel():
    """Pagina separada do painel administrativo/telemetria.
    Acesso: somente admin com login recente (ver _admin_access)."""
    # Mesma porta das APIs: pagina negada nao entrega token CSRF nem
    # confirma cargo; motivo so orienta o operador legitimo.
    denied = {
        'anon': (401, 'Entre com uma conta administrativa no jogo antes de abrir o painel.'),
        'not_admin': (403, 'Esta conta não possui permissão de administrador.'),
        'team_blocked': (403, 'Esta conta não possui permissão de administrador.'),
        'stale_auth': (403, 'Por segurança, entre novamente na sua conta para usar o painel administrativo.'),
    }
    with get_db() as conn:
        username, reason = _admin_access(conn)
    if reason:
        status, message = denied[reason]
        return render_template(
            'admin.html',
            app_name=APP_NAME,
            app_version=APP_VERSION,
            csrf_token='',
            admin_username='',
            access_denied=True,
            denied_reason=message,
        ), status
    return render_template(
        'admin.html',
        app_name=APP_NAME,
        app_version=APP_VERSION,
        csrf_token=get_csrf_token(),
        admin_username=username,
        access_denied=False,
        denied_reason='',
    )


@admin_bp.route('/admin/api/overview', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_overview():
    """Resumo consolidado em tempo real: usuarios, partidas, economia, bugs e saude.
    Acesso: somente admin com login recente (ver _admin_access)."""
    t0 = time.monotonic()
    now = _utc_now()
    cutoff_online = _iso_cutoff(_ONLINE_WINDOW_SECONDS)
    cutoff_15m = _iso_cutoff(15 * 60)
    cutoff_24h = _iso_cutoff(24 * 3600)
    cutoff_7d = _iso_cutoff(7 * 86400)
    cutoff_14d = _iso_cutoff(14 * 86400)
    cutoff_30d = _iso_cutoff(30 * 86400)

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err

        # Mede latencia pura do banco
        db_t0 = time.monotonic()
        conn.execute('SELECT 1').fetchone()
        db_latency_ms = round((time.monotonic() - db_t0) * 1000.0, 2)

        # 1) Usuarios: presenca, inatividade, ratings e saldos.
        # Ciclo 11 (latencia): limpo em SQL + sujo em Python
        # (_admin_overview_users) — payload identico em base suja,
        # sem transferir todos os usuarios a cada poll.
        _users = _admin_overview_users(conn, now)
        total_users = _users['total_users']
        online_now = _users['online_now']
        active_15m = _users['active_15m']
        active_24h = _users['active_24h']
        active_7d = _users['active_7d']
        active_30d = _users['active_30d']
        inactive_1_7d = _users['inactive_1_7d']
        inactive_7_30d = _users['inactive_7_30d']
        inactive_30d_plus = _users['inactive_30d_plus']
        never_seen = _users['never_seen']
        google_linked_users = _users['google_linked']
        admin_users = _users['admins']
        total_coins = _users['total_coins']
        max_coins = _users['max_coins']
        total_pentacoins = _users['total_pentacoins']
        users_with_pentacoins = _users['users_with_pentacoins']
        total_unlocked_items = _users['total_unlocked_items']
        catalog_value_coins = _users['catalog_value_coins']
        catalog_value_penta = _users['catalog_value_penta']
        rating_buckets = _users['rating_buckets']
        wallets = _users['top_wallets']
        top_items = _users['top_items']

        # 2) Partidas ao vivo, fila e historico
        live_rows = conn.execute(
            """
            SELECT id, game_type, classic_mode, white_user, black_user,
                   time_initial, time_increment, status, created_at
            FROM games
            WHERE CAST(status AS TEXT) IN ('active', 'waiting')
            ORDER BY (CAST(created_at AS TEXT) IS NULL) ASC, CAST(created_at AS TEXT) DESC
            LIMIT 40
            """
        ).fetchall()
        live_games = [
            {
                'id': _as_text(r['id']),
                'game_type': _as_text(r['game_type']) or 'bot',
                'classic_mode': _as_text(r['classic_mode']),
                'white_user': _as_text(r['white_user']) or '-',
                'black_user': _as_text(r['black_user']) or '-',
                'time_control': f"{max(1, _safe_int(r['time_initial'], 180) // 60)}+{_safe_int(r['time_increment'], 0)}",
                'status': _as_text(r['status']),
                'created_at': _as_text(r['created_at']),
            }
            for r in live_rows
        ]

        games_agg = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? THEN 1 ELSE 0 END) AS g24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? THEN 1 ELSE 0 END) AS g7d,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(status AS TEXT) = 'finished' THEN 1 ELSE 0 END) AS finished_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(game_type AS TEXT) = 'bot' THEN 1 ELSE 0 END) AS bot_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND CAST(game_type AS TEXT) != 'bot' THEN 1 ELSE 0 END) AS pvp_24h,
                SUM(CASE WHEN CAST(created_at AS TEXT) >= ? AND COALESCE(CAST(classic_mode AS TEXT), '') != '' THEN 1 ELSE 0 END) AS classic_24h
            FROM games
            """,
            (cutoff_24h, cutoff_7d, cutoff_24h, cutoff_24h, cutoff_24h, cutoff_24h),
        ).fetchone()

        # Ciclo 8 (P1): game_aborts nao tem created_at — a coluna
        # real e aborted_at (core/db.py); a rota era 500 sempre.
        aborts_24h = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM game_aborts WHERE CAST(aborted_at AS TEXT) >= ?",
                (cutoff_24h,),
            ).fetchone()['c']
        )
        ranked_queue_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM ranked_queue WHERE CAST(COALESCE(heartbeat_at, queued_at) AS TEXT) >= ?",
                (cutoff_15m,),
            ).fetchone()['c']
        )
        pending_challenges_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM direct_challenges WHERE CAST(status AS TEXT) = 'pending'"
            ).fetchone()['c']
        )

        # Serie diaria dos ultimos 14 dias
        daily_rows = conn.execute(
            """
            SELECT SUBSTR(CAST(created_at AS TEXT), 1, 10) AS day,
                   COUNT(*) AS games_count,
                   SUM(CASE WHEN CAST(game_type AS TEXT) != 'bot' THEN 1 ELSE 0 END) AS pvp_count
            FROM games
            WHERE CAST(created_at AS TEXT) >= ?
            GROUP BY SUBSTR(CAST(created_at AS TEXT), 1, 10)
            ORDER BY day ASC
            """,
            (cutoff_14d,),
        ).fetchall()
        daily_map = {_as_text(r['day']): (_safe_int(r['games_count']), _safe_int(r['pvp_count'])) for r in daily_rows if r['day']}
        daily_series_14d = []
        for delta in range(13, -1, -1):
            day_str = (now - datetime.timedelta(days=delta)).strftime('%Y-%m-%d')
            g_cnt, pvp_cnt = daily_map.get(day_str, (0, 0))
            daily_series_14d.append({
                'day': day_str,
                'label': day_str[5:],
                'games': g_cnt,
                'pvp': pvp_cnt,
            })

        mode_rows = conn.execute(
            """
            SELECT COALESCE(NULLIF(CAST(classic_mode AS TEXT), ''), CAST(game_type AS TEXT), 'bot') AS mode_name,
                   COUNT(*) AS cnt
            FROM games
            GROUP BY COALESCE(NULLIF(CAST(classic_mode AS TEXT), ''), CAST(game_type AS TEXT), 'bot')
            ORDER BY cnt DESC
            LIMIT 8
            """
        ).fetchall()
        mode_breakdown = [{'mode': _as_text(r['mode_name']), 'count': _safe_int(r['cnt'])} for r in mode_rows]

        # 3) Economia / Financeiro
        coins_from_games = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM game_coin_awards").fetchone()['s']
        )
        # Ciclo 8 (P1): mission_awards nao tem amount (so registra a
        # conclusao). Emissao de missoes = recompensa das missoes
        # RESGATADAS (missions.claimed >= 1, mesma regra do resgate;
        # gemea TEXT+BLOB conta 1x pelo DISTINCT decodificado),
        # derivada de MISSION_DEFINITIONS. Diarias/diplomas fora,
        # como no campo original (so missoes classicas).
        # Ciclo 12: hibrido limpo/sujo (helper acima), payload
        # identico sem DISTINCT sobre as limpas.
        coins_from_missions = _admin_coins_from_missions(conn)
        pentacoins_granted = _safe_int(
            conn.execute("SELECT COALESCE(SUM(amount), 0) AS s FROM pentacoin_grants").fetchone()['s']
        )
        promo_redemptions_count = _safe_int(
            conn.execute("SELECT COUNT(*) AS c FROM promo_redemptions").fetchone()['c']
        )
        gift_row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'accepted' THEN 1 ELSE 0 END) AS accepted,
                   COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'accepted' THEN item_price ELSE 0 END), 0) AS volume
            FROM gift_requests
            """
        ).fetchone()

        # 4) Engajamento extra
        clubs_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM clubs").fetchone()['c'])
        studies_solved_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM study_solved").fetchone()['c'])
        diplomas_claimed_total = _safe_int(conn.execute("SELECT COUNT(*) AS c FROM diploma_claims").fetchone()['c'])

        # 5) Relatorios de bugs & denuncias
        bug_row = conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'open' THEN 1 ELSE 0 END) AS open_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'investigating' THEN 1 ELSE 0 END) AS inv_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) = 'resolved' THEN 1 ELSE 0 END) AS res_cnt,
                   SUM(CASE WHEN CAST(status AS TEXT) IN ('open', 'investigating') AND CAST(severity AS TEXT) = 'critical' THEN 1 ELSE 0 END) AS crit_cnt
            FROM bug_reports
            """
        ).fetchone()
        # Ciclo 8 (P1): message_reports nao tem status (sem triagem
        # no schema) — toda denuncia gravada aguarda o admin, entao
        # pending = total. Campo mantido p/ o front do painel;
        # coluna de triagem seria migracao/decisao de schema.
        msg_rep_row = conn.execute(
            """
            SELECT COUNT(*) AS total, COUNT(*) AS pending_cnt
            FROM message_reports
            """
        ).fetchone()

        # 6) Seguranca & sessoes
        sec_rows = conn.execute(
            """
            SELECT CAST(event AS TEXT) AS ev, COUNT(*) AS cnt
            FROM security_events
            WHERE CAST(created_at AS TEXT) >= ?
            GROUP BY CAST(event AS TEXT)
            ORDER BY cnt DESC
            LIMIT 10
            """,
            (cutoff_24h,),
        ).fetchall()
        active_sessions_count = _safe_int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM auth_sessions WHERE CAST(expires_at AS TEXT) >= ?",
                (_iso_cutoff(0),),
            ).fetchone()['c']
        )

    return jsonify({
        'generated_at_utc': now.strftime('%Y-%m-%d %H:%M:%S UTC'),
        'generation_ms': round((time.monotonic() - t0) * 1000.0, 2),
        'users': {
            'total': total_users,
            'online_now': online_now,
            'active_15m': active_15m,
            'active_24h': active_24h,
            'active_7d': active_7d,
            'active_30d': active_30d,
            'inactive_total': max(0, total_users - online_now),
            'inactive_1_7d': inactive_1_7d,
            'inactive_7_30d': inactive_7_30d,
            'inactive_30d_plus': inactive_30d_plus,
            'never_seen': never_seen,
            'google_linked': google_linked_users,
            'admins': admin_users,
            'rating_buckets': rating_buckets,
        },
        'games': {
            'live_count': len(live_games),
            'live_games': live_games,
            'ranked_queue': ranked_queue_count,
            'pending_challenges': pending_challenges_count,
            'total': _safe_int(games_agg['total']),
            'last_24h': _safe_int(games_agg['g24h']),
            'last_7d': _safe_int(games_agg['g7d']),
            'finished_24h': _safe_int(games_agg['finished_24h']),
            'aborts_24h': aborts_24h,
            'bot_24h': _safe_int(games_agg['bot_24h']),
            'pvp_24h': _safe_int(games_agg['pvp_24h']),
            'classic_24h': _safe_int(games_agg['classic_24h']),
            'daily_series_14d': daily_series_14d,
            'mode_breakdown': mode_breakdown,
            'clubs_total': clubs_total,
            'studies_solved_total': studies_solved_total,
            'diplomas_claimed_total': diplomas_claimed_total,
        },
        'economy': {
            'total_coins': total_coins,
            'avg_coins': round(total_coins / total_users, 1) if total_users else 0.0,
            'max_coins': max_coins,
            'total_pentacoins': total_pentacoins,
            'avg_pentacoins': round(total_pentacoins / total_users, 2) if total_users else 0.0,
            'users_with_pentacoins': users_with_pentacoins,
            'coins_from_games': coins_from_games,
            'coins_from_missions': coins_from_missions,
            'pentacoins_granted': pentacoins_granted,
            'promo_redemptions': promo_redemptions_count,
            'gifts_total': _safe_int(gift_row['total']),
            'gifts_accepted': _safe_int(gift_row['accepted']),
            'gifts_volume_coins': _safe_int(gift_row['volume']),
            'total_unlocked_items': total_unlocked_items,
            'catalog_value_coins': catalog_value_coins,
            'catalog_value_pentacoins': catalog_value_penta,
            'top_wallets': wallets,
            'top_items': top_items,
        },
        'reports': {
            'bugs_total': _safe_int(bug_row['total']),
            'bugs_open': _safe_int(bug_row['open_cnt']),
            'bugs_investigating': _safe_int(bug_row['inv_cnt']),
            'bugs_resolved': _safe_int(bug_row['res_cnt']),
            'bugs_critical_open': _safe_int(bug_row['crit_cnt']),
            'message_reports_total': _safe_int(msg_rep_row['total']),
            'message_reports_pending': _safe_int(msg_rep_row['pending_cnt']),
        },
        'system': {
            'app_name': APP_NAME,
            'app_version': APP_VERSION,
            'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
            'db_latency_ms': db_latency_ms,
            'uptime_seconds': int(time.monotonic() - _PROCESS_STARTED_AT),
            'active_sessions': active_sessions_count,
            'online_cutoff_utc': cutoff_online,
            'burst': burst_snapshot(),
            'security_events_24h': [
                {'event': _as_text(r['ev']), 'count': _safe_int(r['cnt'])} for r in sec_rows
            ],
        },
    })


@admin_bp.route('/admin/api/users', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_users_list():
    """Lista detalhada de usuarios ativos e inativos com tempo exato de inatividade.
    Acesso: somente admin com login recente (ver _admin_access)."""
    now = _utc_now()
    filter_mode = (request.args.get('filter') or 'all').strip().lower()
    # Busca limitada: q gigante so gastava CPU no lower()/comparacoes.
    query_text = (request.args.get('q') or '').strip().lower()[:100]
    sort_by = (request.args.get('sort') or 'last_seen').strip().lower()
    limit = min(200, max(10, _safe_int(request.args.get('limit'), 100)))

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err

        # Ciclo 11 (latencia): candidatos limpos no banco + sujos
        # em Python (_admin_users_page); games_played so p/ a
        # pagina fora de sort=games. Payload identico em base suja.
        total_matched, users_out = _admin_users_page(
            conn, now, filter_mode, query_text, sort_by, limit)

    return jsonify({
        'total_matched': total_matched,
        'users': users_out,
    })


@admin_bp.route('/admin/api/bugs', methods=['GET'])
@rate_limit(max_requests=120, window_seconds=60)
def admin_bugs_list():
    """Lista relatorios de bugs com filtros por status, severidade e busca.
    Acesso: somente admin com login recente (ver _admin_access)."""
    status_filter = (request.args.get('status') or 'all').strip().lower()[:20]
    severity_filter = (request.args.get('severity') or 'all').strip().lower()[:20]
    q_filter = (request.args.get('q') or '').strip().lower()[:100]

    # Filtro no SQL ANTES do LIMIT: antes buscava os 200 mais novos e
    # filtrava em Python — 200 relatos novos (spam de alts) escondiam
    # um critico antigo de qualquer busca/filtro do painel.
    clauses, params = [], []
    if status_filter != 'all':
        clauses.append(
            "LOWER(COALESCE(NULLIF(CAST(status AS TEXT), ''), 'open')) = ?")
        params.append(status_filter)
    if severity_filter != 'all':
        clauses.append(
            "LOWER(COALESCE(NULLIF(CAST(severity AS TEXT), ''), 'medium')) = ?")
        params.append(severity_filter)
    if q_filter:
        # LIKE com escape: %/_ da busca sao texto, nao curinga.
        like = '%' + q_filter.replace('\\', '\\\\').replace(
            '%', '\\%').replace('_', '\\_') + '%'
        clauses.append(
            "(LOWER(CAST(title AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(description AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(username AS TEXT)) LIKE ? ESCAPE '\\')")
        params.extend([like, like, like])
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''

    with get_db() as conn:
        _, err = _require_admin_session(conn)
        if err:
            return err
        # user_agent fora da resposta: o painel nao exibe e e dado do
        # aparelho do jogador sem necessidade operacional aqui.
        rows = conn.execute(
            "SELECT id, username, category, severity, title, description, "
            "page_context, app_version, status, admin_notes, resolved_by, "
            "created_at, updated_at FROM bug_reports" + where +
            " ORDER BY id DESC LIMIT 200",
            tuple(params),
        ).fetchall()

    bugs = [{
        'id': _safe_int(r['id']),
        'username': _as_text(r['username']),
        'category': _as_text(r['category']) or 'bug',
        'severity': (_as_text(r['severity']) or 'medium').lower(),
        'title': _as_text(r['title']),
        'description': _as_text(r['description']),
        'page_context': _as_text(r['page_context']),
        'app_version': _as_text(r['app_version']),
        'status': (_as_text(r['status']) or 'open').lower(),
        'admin_notes': _as_text(r['admin_notes']),
        'resolved_by': _as_text(r['resolved_by']),
        'created_at': _as_text(r['created_at']),
        'updated_at': _as_text(r['updated_at']),
    } for r in rows]
    return jsonify({'bugs': bugs, 'total': len(bugs)})


@admin_bp.route('/admin/api/bugs/<int:bug_id>/status', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def admin_bug_update_status(bug_id: int):
    """Atualiza status e notas administrativas de um relatorio de bug.
    Acesso: somente admin com login recente (ver _admin_access); CSRF e
    same-origin vem da guarda global (xadrez.py)."""
    # Id fora do int64 nao existe: ligar no SQLite/Postgres era 500.
    if bug_id > 9223372036854775807:
        return jsonify({'error': 'Relatório não encontrado.'}), 404
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    with get_db() as conn:
        # Autorizacao antes da validacao: nao-admin nao recebe oraculo
        # de payload valido/invalido (400 x 403) desta rota.
        admin_username, err = _require_admin_session(conn)
        if err:
            return err

        status_raw = _strict_text(data, 'status')
        new_status = (status_raw or '').strip().lower()
        if status_raw is None or new_status not in _VALID_BUG_STATUSES:
            return jsonify({'error': 'Status inválido.'}), 400
        # admin_notes ausente preserva a nota atual (antes, mudar so o
        # status apagava a nota); presente precisa ser texto ate 1000.
        notes_present = 'admin_notes' in data and data.get('admin_notes') is not None
        admin_notes = _strict_text(data, 'admin_notes') if notes_present else None
        if notes_present and (admin_notes is None or len(admin_notes.strip()) > 1000):
            return jsonify({'error': 'Notas devem ser texto de até 1000 caracteres.'}), 400
        if admin_notes is not None:
            admin_notes = _clean_free_text(admin_notes.strip(), keep_newlines=True)

        existing = conn.execute(
            'SELECT username, status, admin_notes FROM bug_reports WHERE id = ?',
            (bug_id,)).fetchone()
        if not existing:
            return jsonify({'error': 'Relatório não encontrado.'}), 404
        if admin_notes is None:
            admin_notes = _as_text(existing['admin_notes'])

        resolved_by = admin_username if new_status in ('resolved', 'wontfix') else ''
        conn.execute(
            """
            UPDATE bug_reports
            SET status = ?, admin_notes = ?, resolved_by = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, admin_notes, resolved_by, bug_id),
        )
        # Auditoria na mesma transacao, como na API interna: sem ela,
        # trocar status/nota nao deixava rastro de quem fez (e reabrir
        # apagava resolved_by sem historico).
        conn.execute(
            """
            INSERT INTO admin_audit_log (
                operator_name, action, target_user, detail,
                before_val, after_val, reason, ip_address, idempotency_key
            ) VALUES (?, 'bug_status', ?, ?, ?, ?, ?, ?, '')
            """,
            (
                admin_username[:50],
                _as_text(existing['username'])[:80],
                f"bug #{bug_id}: {_as_text(existing['status'])} -> {new_status}"[:500],
                _as_text(existing['status'])[:300],
                new_status[:300],
                admin_notes[:300],
                (request.remote_addr or '')[:64],
            ),
        )
        conn.commit()

    return jsonify({'ok': True, 'id': bug_id, 'status': new_status, 'resolved_by': resolved_by})


@admin_bp.route('/bug-reports', methods=['POST'])
# by_ip alem da conta: alts do mesmo endereco nao somam 10/min cada
# para inundar a fila e empurrar relato legitimo para fora da lista.
@rate_limit(max_requests=BUG_REPORT_RATE_LIMIT,
            window_seconds=BUG_REPORT_RATE_WINDOW_SECONDS, by_ip=True)
def submit_bug_report():
    """Reportar Bug: envia relatorio ao painel. Acesso: logado
    (conta existente; so o proprio relato); CSRF/same-origin da
    guarda global."""
    username = session.get('username')
    if not isinstance(username, str) or not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401

    data = _json_dict(request.get_json(silent=True))
    # Tipo errado e 400 (343 _strict_text), nao repr gravada nem
    # '' silencioso; texto livre passa pela redacao de segredo/
    # controles da 343 antes de gravar.
    fields = {name: _strict_text(data, name) for name in (
        'title', 'description', 'category', 'severity',
        'page_context', 'app_version')}
    if any(value is None for value in fields.values()):
        return jsonify({'error': 'Campos do relatório devem ser texto.'}), 400
    title = _clean_free_text(fields['title'].strip())
    description = _clean_free_text(fields['description'].strip(), keep_newlines=True)
    category = (fields['category'] or 'bug').strip().lower()
    severity = (fields['severity'] or 'medium').strip().lower()
    page_context = _clean_free_text(fields['page_context'].strip())[:120]
    app_version = _clean_free_text(fields['app_version'].strip() or APP_VERSION)[:40]
    user_agent = _CONTROL_OR_BIDI_RE.sub(
        '', request.headers.get('User-Agent') or '').strip()[:240]

    if len(title) < BUG_REPORT_TITLE_MIN_CHARS or len(title) > BUG_REPORT_TITLE_MAX_CHARS:
        return jsonify({'error': f'Título do relatório deve ter entre {BUG_REPORT_TITLE_MIN_CHARS} e {BUG_REPORT_TITLE_MAX_CHARS} caracteres.'}), 400
    if len(description) < BUG_REPORT_DESCRIPTION_MIN_CHARS or len(description) > BUG_REPORT_DESCRIPTION_MAX_CHARS:
        return jsonify({'error': f'Descrição deve ter entre {BUG_REPORT_DESCRIPTION_MIN_CHARS} e {BUG_REPORT_DESCRIPTION_MAX_CHARS} caracteres.'}), 400
    # Ciclo 11 (adversarial P3): Cf que a limpeza da 343 nao tirou
    # (ex.: zero-width) ainda recusa, como nos chats.
    if message_has_unsafe_chars(title) or message_has_unsafe_chars(description):
        return jsonify({'error': 'Mensagem inválida.'}), 400
    if category not in _VALID_BUG_CATEGORIES:
        category = 'other'
    if severity not in _VALID_BUG_SEVERITIES:
        severity = 'medium'

    with get_db() as conn:
        # Sessao de conta excluida nao grava relato orfao (corrida com
        # a guarda global de identidade).
        if not conn.execute(
                'SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?',
                (username,)).fetchone():
            return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
        cursor = conn.execute(
            """
            INSERT INTO bug_reports (
                username, category, severity, title, description,
                page_context, app_version, user_agent, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open')
            """,
            (username, category, severity, title, description, page_context, app_version, user_agent),
        )
        bug_id = cursor.lastrowid
        conn.commit()

    return jsonify({'ok': True, 'id': bug_id}), 201
