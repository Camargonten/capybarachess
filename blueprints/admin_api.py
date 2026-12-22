"""API interna de administracao (/admin-api/...) e Caixa de Presentes oficial.

Arquitetura Capybara Admin:
- O painel separado (capybara-admin) NUNCA escreve direto no banco de dados.
- Todas as operacoes passam por /admin-api/... com chamada ASSINADA
  (HMAC-SHA256 com ADMIN_API_SECRET; o segredo nao viaja na requisicao),
  cargo conferido no banco (owner, admin, support, readonly), chave de
  idempotencia (X-Idempotency-Key) e registro em admin_audit_log.
- Beta 340: sem operador/cargo validos a chamada e recusada (nunca vira
  dono por padrao), assinatura vale ~60s com nonce anti-replay, limites
  diarios valem para camarcoins, pentacoins e itens, e cancelar presente
  nao devolve cota. Jogo e painel novos sobem JUNTOS (ver ARQUITETURA.txt).
- Os jogadores acessam apenas GET /player-gifts e POST /player-gifts/<id>/claim
  para resgatar presentes enviados pela administracao.
- Ciclo 3 (contrato com o painel): sucesso e sempre ok=true com o
  status da rota (201 so na criacao de presente, 200 nas demais);
  sessao de funcionario vai vinculada a cred_version do login no
  header assinado X-Admin-Cred-Version (canonico v2), entao reset de
  senha/2FA derruba a sessao antiga na chamada seguinte, sem esperar
  o poll de /auth/status. Ciclo 4: o header e OBRIGATORIO para
  funcionario (chamada v1 sem vinculo e recusada); so o dono do
  ambiente e o login de funcionario seguem no v1, sem header.
"""
from __future__ import annotations

import unicodedata
import base64
import datetime
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import struct
import threading
import time
import urllib.parse
from functools import wraps

from flask import Blueprint, g, jsonify, request, session

from core.auth_sessions import next_auth_version  # Integracao 1 (B9): auth_version saneada no ban
from core.config import ADMIN_USERS, APP_NAME, APP_VERSION, USING_POSTGRES
from core.constants import MISSION_ITEMS, SHOP_ITEMS
from core.db import begin_scoped_transaction, get_db
from core.pentacoin import PENTACOIN_ITEMS
from core.utilities import NON_INVENTORY_ITEMS, can_grant, grant_utility
from core.sanitize import as_text as _as_text  # BLOB legado nos scans de equipe
from core.security import (
    PasswordHashBusy, check_password_limited, confusable_skeleton,
    hash_password, is_reserved_name, limiter, rate_limit,
)

admin_api_bp = Blueprint('admin_api', __name__)

_ONLINE_WINDOW_SECONDS = 90
# Integracao 4 (frente C, C1a): cache curto dos agregados do overview.
# O painel repete o overview a cada 15 s por operador e a agregacao
# varre users+presenca validando data linha a linha (~1,8 s com 200 mil
# usuarios na simulacao): sem cache, N operadores abertos sao N
# varreduras/15 s no banco. TTL de 12 s (menor que o poll) corta quase
# tudo sem mudar regra: numero do overview pode ficar ate ~12 s velho
# (presente/banimento recem-feito demora <=12 s p/ refletir SO no
# overview; nenhuma outra rota usa o cache). Sem invalidacao nas
# escritas de proposito: expiracao curta basta e nao espalha trava por
# todas as rotas de escrita. Cache por processo (cada worker gunicorn
# tem o seu); autenticacao/nonce/rate-limit rodam ANTES, em toda
# chamada, e db_latency_ms e medido fresco fora do cache.
_OVERVIEW_TTL_SECONDS = 12
_overview_cache = {'expires': 0.0, 'data': None}
_overview_lock = threading.Lock()
_VALID_ROLES = {'owner', 'admin', 'support', 'readonly'}
# Mesmos status do legado (blueprints/admin.py): a fila de Reportar
# Bug e uma so, venha a triagem do /admin antigo ou do painel novo.
_VALID_BUG_STATUSES = {'open', 'investigating', 'resolved', 'wontfix'}
_SUPPORT_MAX_CAMARCOINS = 500
_ADMIN_MAX_CAMARCOINS = 5000
_ADMIN_MAX_PENTACOINS = 50
_DEFAULT_GIFT_DAYS = 30
# Tetos DIARIOS de quem esta na equipe (o dono de verdade, fora de
# admin_users, nao tem teto). Camarcoins usa daily_gift_limit do membro;
# pentacoins/itens tinham teto so por presente, entao repetir presentes
# pequenos furava qualquer limite. Cancelar NAO devolve cota: a soma do
# dia conta todos os status, senao enviar+cancelar viraria cota infinita.
_DAILY_PENTACOIN_CAP = {'admin': 100, 'owner': 1000, 'support': 0, 'readonly': 0}
_DAILY_ITEM_CAP = {'admin': 10, 'owner': 50, 'support': 0, 'readonly': 0}
# Teto do limite diario de camarcoins POR CARGO (Beta 342, funcao
# login/equipe L8): daily_gift_limit digitado alto nao pode transformar
# support em dono do dia. Vale na criacao da equipe E na soma diaria
# (linha antiga com limite acima do cargo tambem fica contida).
_DAILY_CAMAR_CAP = {'support': 2000, 'admin': 25000, 'owner': 1000000,
                    'readonly': 0}
# Senhas obvias de equipe recusadas alem do minimo (L6): a lista e
# curta de proposito; o 2FA obrigatorio e a trava principal.
_COMMON_TEAM_PASSWORDS = {
    '1234567890', '123456789a', 'senha12345', 'password123', 'qwerty1234',
    'capybara123', 'capivara123', 'xadrez1234', 'admin12345', 'mudar12345',
    'trocar1234', 'abcdefghij', '1111111111', '0000000000',
}
_BAN_DURATIONS_HOURS = {0, 24, 72, 168, 720}  # 0 = permanente (so dono)
_SIGNATURE_WINDOW_SECONDS = 60
_TEAM_PASSWORD_MIN = 10
_USERNAME_RE = re.compile(r'[A-Za-z0-9_.-]{3,50}')
_NONCE_RE = re.compile(r'[A-Za-z0-9_-]{16,64}')
# Hash dummy: login de usuario inexistente paga o mesmo custo de quem
# existe, para o tempo de resposta nao enumerar a equipe. Gerado pelo
# caminho do nucleo (metodo pinado + semaforo de scrypt): a API interna
# nao pode furar o teto de hashes simultaneos do resto do jogo.
_DUMMY_HASH = hash_password(secrets.token_hex(16))
# Corpo legitimo do painel e minusculo (maior campo: senha de 200).
# Teto folgado aqui corta fuzz de tamanho/profundidade antes do parser.
_MAX_ADMIN_BODY_BYTES = 64 * 1024
_MAX_JSON_DEPTH = 32
# Beta 341 ciclo 2 (P2): teto do INTEGER (int4) do PostgreSQL.
# users.coins/pentacoins sao INTEGER no db.py: no SQLite (int8) o saldo
# passava de 2,1 bilhoes, no Neon o credito estourava (22003) e o
# resgate do presente virava 500 para sempre naquela conta. A correcao
# completa e migrar as colunas para BIGINT JUNTO com todos os
# CAST(... AS INTEGER) de saldo do jogo (user.py, social.py,
# pentacoin.py) -- fora do escopo desta rodada, e fazer so metade
# (so o CAST daqui) nao resolve: a atribuicao a coluna int4 continua
# estourando. Ate a migracao coordenada, o resgate usa este teto como
# guarda atomica no UPDATE: saldo que cruzaria o teto recusa com 409 e
# o presente CONTINUA pendente (rollback desfaz a reivindicacao), nos
# dois bancos igual, em vez de 500 so em producao. Quando as colunas
# virarem BIGINT, remover/elevar este teto na mesma entrega.
_PG_INT4_MAX = 2_147_483_647


def _utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso_str(dt: datetime.datetime) -> str:
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def _parse_utc_ts(raw) -> datetime.datetime | None:
    if not raw:
        return None
    text = str(raw).strip().replace('T', ' ')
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
    # Beta 342 (frente C, saldos grandes): NUNCA passar inteiro por
    # float -- int(float(2**53 + 1)) perde o +1 em silencio, e o
    # SUM(...) do PostgreSQL volta Decimal, que tambem perdia
    # precisao nesse caminho. Inteiro/Decimal/texto numerico inteiro
    # convertem exatos; float/texto decimal truncam como antes.
    try:
        if val is None or isinstance(val, bool):
            return default
        if isinstance(val, int):
            return val
        if isinstance(val, float):
            return int(val) if val == val and abs(val) != float('inf') else default
        text = str(val).strip()
        try:
            return int(text)
        except ValueError:
            return int(float(text))
    except (TypeError, ValueError, OverflowError):
        return default


def _strict_int(val) -> int | None:
    """Inteiro de verdade: bool, texto e float sao recusados.

    Payload frouxo ja causou bug real aqui (is_active: "false" ativava o
    membro porque bool("false") e verdadeiro). Tipo errado = 400, nunca
    interpretacao criativa.
    """
    return val if isinstance(val, int) and not isinstance(val, bool) else None


def _clean_text(val) -> bool:
    """Texto gravavel nos dois bancos, sem surpresa.

    Surrogate solto (\\ud800 no JSON) derrubava a rota com 500 ao gravar
    no SQLite; NUL e controles C0 gravam no SQLite mas o PostgreSQL
    recusa (500 so em producao); controles bidi (U+202E etc.) invertem
    a exibicao de motivo/mensagem ao jogador. Acento, emoji (com ZWJ)
    e quebra de linha/tab continuam valendo.
    """
    if not isinstance(val, str):
        return False
    try:
        val.encode('utf-8')
    except UnicodeEncodeError:
        return False
    for ch in val:
        code = ord(ch)
        if code == 0x7F or (code < 0x20 and ch not in '\t\n'):
            return False
        if 0x202A <= code <= 0x202E or 0x2066 <= code <= 0x2069:
            return False
    return True


def _strict_str(val, limit: int) -> str | None:
    # Acima do limite RECUSA, nao trunca: truncar ja criou funcionario
    # com nome diferente do pedido (51 caracteres viravam 50) e aceitava
    # motivo/mensagem gigante cortado em silencio. O painel ja corta
    # nos mesmos limites antes de enviar, entao nada legitimo quebra.
    if not _clean_text(val):
        return None
    text = val.strip()
    return text if len(text) <= limit else None


# Motivo de ban e mensagem de presente sao exibidos ao jogador e
# gravados na auditoria: segredo colado ali vaza para os dois. Recusar
# (400, sem gravar) padrao OBVIO de segredo; nunca redigir em silencio,
# porque mudaria o motivo oficial sem o operador perceber (Beta 342,
# funcao banimento M5). Frase legitima ("token de login quebrou") passa:
# so casa com valor colado apos a chave ou formato conhecido de chave.
_SECRET_TEXT_RE = re.compile(
    r'(?i)(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://\S+'
    r'|\bsk-[A-Za-z0-9_-]{16,}|\bghp_[A-Za-z0-9]{16,}'
    r'|\bgithub_pat_[A-Za-z0-9_]{16,}|\bxox[baprs]-[A-Za-z0-9-]{10,}'
    r'|\bAKIA[A-Z0-9]{16}\b|\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}'
    r'|-----BEGIN [A-Z ]*PRIVATE KEY-----'
    r'|\bbearer\s+[A-Za-z0-9._~+/=-]{16,}'
    r'|\b(?:senha|password|passwd|token|secret|segredo|api[ _-]?key|authorization)'
    # Integracao 1 (B5): com ':'/'=' qualquer valor; so com espaco,
    # valor de 10+ ('password hunter2xyz' gravava e o jogador lia).
    # Frase legitima curta segue passando ('token de login quebrou',
    # 'senha incorreta': valor de 9 ou menos apos a chave).
    r'(?:\s*[:=]\s*\S{4,}|\s+(?=[^\s,;]{10,})[^\s,;]{10,})')
# Mesma ideia p/ REDIGIR texto antigo copiado p/ auditoria (B5): o
# valor apos a chave some, o resto do registro continua legivel.
_SECRET_VALUE_RE = re.compile(
    r'(?i)\b(senha|password|passwd|token|secret|segredo|api[ _-]?key|authorization)'
    r'(\s*[:=]\s*|\s+(?=[^\s,;]{10,}))([^\s,;]{4,})')
_BEARER_VALUE_RE = re.compile(r'(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}')
_HASH_VALUE_RE = re.compile(r'\b(?:scrypt|pbkdf2)(?::[^\s]+)+')


def _contains_secret(text: str) -> bool:
    return bool(text and _SECRET_TEXT_RE.search(text))


def _redact_secrets(text: str) -> str:
    """Apaga valor de segredo em texto que vai p/ auditoria (B5).

    Motivo novo ja e recusado por _contains_secret, mas o motivo
    ANTIGO (gravado antes do filtro ou direto no banco) era copiado
    cru no before_val/detail do re-ban/desban e reaparecia p/ todo
    admin/owner. Redigir aqui, na porta da auditoria, cobre qualquer
    chamador que copie texto velho.
    """
    text = _BEARER_VALUE_RE.sub('Bearer [removido]', text)
    text = _HASH_VALUE_RE.sub('[hash removido]', text)
    text = _SECRET_VALUE_RE.sub(r'\1\2[removido]', text)
    # Formatos conhecidos sem chave antes (sk-, ghp_, URL de banco):
    return _SECRET_TEXT_RE.sub('[removido]', text)


def _weak_secret(value: str) -> bool:
    """Segredo longo mas previsivel: poucos caracteres distintos ou
    bloco repetido ('a'*32, '0123456789' repetido). Hex/base64 gerado
    de verdade passa folgado (Beta 342, funcao API M2)."""
    if len(set(value)) < 10:
        return True
    for period in range(1, 33):
        if len(value) >= 2 * period and all(
                value[i] == value[i % period] for i in range(len(value))):
            return True
    return False


def _predictable_team_password(uname: str, password: str) -> bool:
    """Senha de equipe previsivel (Integracao 1, B8).

    A lista de comuns e exata/curta: 'capybara1234' e '<nome>123'
    passavam. Recusa senha cujo nucleo alfanumerico contem o proprio
    username ou e so a marca (capybara/capivara/xadrez) + digitos.
    Senha forte que apenas menciona a marca com outras palavras e
    simbolos continua valendo; o 2FA segue sendo a trava principal.
    """
    core = ''.join(ch for ch in password.casefold() if ch.isalnum())
    uname_core = ''.join(ch for ch in uname.casefold() if ch.isalnum())
    # Username curto (3) como substring bloquearia senha boa
    # ('ana' em 'banana-forte'); curto so barra no comeco + digitos.
    if len(uname_core) >= 4 and uname_core in core:
        return True
    if uname_core and core.startswith(uname_core) and \
            core[len(uname_core):].isdigit():
        return True
    for brand in ('capybara', 'capivara', 'xadrez'):
        if core.startswith(brand) and core[len(brand):].isdigit():
            return True
        if core == brand:
            return True
    return core in _COMMON_TEAM_PASSWORDS


def _payload_hash(data) -> str:
    """Hash do payload p/ idempotencia: mesma chave com corpo diferente
    e 409, nao sucesso silencioso do primeiro. HMAC com o segredo da
    API (a senha da equipe entra no payload e nao pode virar hash
    rapido sem sal parado no banco)."""
    raw = json.dumps(data or {}, sort_keys=True, ensure_ascii=False,
                     separators=(',', ':')).encode('utf-8', 'replace')
    secret = os.environ.get('ADMIN_API_SECRET', '').strip()
    if secret:
        return hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hashlib.sha256(raw).hexdigest()


def _unknown_fields(data: dict, allowed: set) -> bool:
    # Campo extra desconhecido e recusado (400), nao ignorado: payload
    # com {'is_admin': true} executava calado e mascarava bug/contrato
    # quebrado do cliente (Beta 342, funcao API B4).
    return bool(set(data) - allowed)


def _confirm_ok(data: dict, username: str) -> bool:
    # Confirmacao e o nick EXATO: sem strip, sem truncar, sem homoglifo.
    # O painel compara igual antes de enviar; aqui e a segunda trava.
    value = data.get('confirm_username')
    return isinstance(value, str) and value == username and _clean_text(value)


def _path_username_ok(username: str) -> bool:
    # Nick da rota vai como parametro ao banco: NUL/controle na URL
    # (%00) e erro no PostgreSQL. Jogador tem ate 25 caracteres; 80 e
    # folga para conta antiga, nao convite a fuzz.
    return 1 <= len(username) <= 80 and _clean_text(username)


def _query_text_ok(value: str, limit: int = 200) -> bool:
    return len(value) <= limit and _clean_text(value)


# ---------------------------------------------------------------------------
# Beta 342 (frente C): paginacao no servidor + agregacao no SQL.
# Medido com 50 mil jogadores/200 mil presentes e auditoria (SQLite):
# overview e players carregavam TODOS os usuarios para o Python
# (fetchall + loop + sort, ~40 MB de pico) so para devolver agregados
# ou os 200 primeiros. Agora filtro/ordenacao/agregacao rodam no SQL
# e so a pagina pedida atravessa para o Python.
# Compatibilidade com o painel 342: sem page/per_page, a resposta e a
# MESMA de antes (players: total + 200 primeiros; gifts: 150; audit:
# 200), so com campos extras (page/per_page/has_next/...) que o
# painel atual ignora. Quem quiser paginar manda ?page=N&per_page=M.
# ---------------------------------------------------------------------------
_MAX_PAGE = 1_000_000  # offset gigante estouraria o bigint do PG (500)


def _pagination(default_per_page: int, max_per_page: int):
    """(page, per_page, offset) ou None se o pedido e invalido (400).

    So digitos ASCII: '1.5', '-1', ' 2', '1e3' e texto gigante sao
    recusados com erro limpo, nunca interpretados. per_page acima do
    teto e cortado no teto (o painel nunca pede mais que o padrao).
    """
    raw_page = request.args.get('page')
    raw_per = request.args.get('per_page')
    page, per_page = 1, default_per_page
    for raw, is_page in ((raw_page, True), (raw_per, False)):
        if raw is None:
            continue
        if not (1 <= len(raw) <= 10 and raw.isascii() and raw.isdigit()):
            return None
        value = int(raw)
        if value < 1:
            return None
        if is_page:
            page = value
        else:
            per_page = value
    if page > _MAX_PAGE:
        return None
    per_page = min(per_page, max_per_page)
    return page, per_page, (page - 1) * per_page


def _ts_valid_sql(col: str) -> str:
    """Expressao SQL: texto e data/hora no formato que _parse_utc_ts aceita.

    Espelha o parser em Python para os formatos gravados de verdade
    ('YYYY-MM-DD HH:MM:SS', com 'T'/fuso/fracao, ou so a data) e
    recusa lixo ('', NULL, 'ontem', mes 99) igual ao parser, para a
    agregacao no SQL nao mudar a semantica em linha legada/corrompida.
    So usa substr/length/BETWEEN: igual no SQLite e no PostgreSQL.
    (Sem conferir digito a digito: as faixas de mes/dia/hora ja
    recusam letra nessas posicoes; conferir tudo custava caro em
    50 mil linhas e nao mudava nenhum caso real.)
    """
    x = f"CAST({col} AS TEXT)"
    # Dia conferido por mes (31 de fev nao existe): sem isto o SQL via
    # prazo corrompido como vencido e o Python como permanente, e as
    # telas divergiam (Beta 342, funcao banimento B11). Bissexto:
    # ano divisivel por 4, exceto seculo nao divisivel por 400.
    ano = f"CAST(substr({x}, 1, 4) AS INTEGER)"
    bissexto = (f"(({ano} % 4 = 0 AND {ano} % 100 != 0)"
                f" OR {ano} % 400 = 0)")
    dia_max = (
        f"(CASE substr({x}, 6, 2)"
        f" WHEN '02' THEN CASE WHEN {bissexto} THEN '29' ELSE '28' END"
        " WHEN '04' THEN '30' WHEN '06' THEN '30'"
        " WHEN '09' THEN '30' WHEN '11' THEN '30' ELSE '31' END)")
    date_ok = (
        f"(substr({x}, 1, 1) BETWEEN '0' AND '9'"
        f" AND substr({x}, 5, 1) = '-' AND substr({x}, 8, 1) = '-'"
        f" AND substr({x}, 6, 2) BETWEEN '01' AND '12'"
        f" AND substr({x}, 9, 2) BETWEEN '01' AND {dia_max})")
    return (
        f"(CASE WHEN {x} IS NULL THEN 0"
        f" WHEN length({x}) = 10 AND {date_ok} THEN 1"
        f" WHEN length({x}) >= 19 AND {date_ok}"
        f" AND substr({x}, 11, 1) IN (' ', 'T')"
        f" AND substr({x}, 14, 1) = ':' AND substr({x}, 17, 1) = ':'"
        f" AND substr({x}, 12, 2) BETWEEN '00' AND '23'"
        f" AND substr({x}, 15, 2) BETWEEN '00' AND '59'"
        f" AND substr({x}, 18, 2) BETWEEN '00' AND '60' THEN 1"
        f" ELSE 0 END)")


def _ts_norm_sql(col: str) -> str:
    """Data/hora normalizada 'YYYY-MM-DD HH:MM:SS' (comparavel como texto)."""
    x = f"CAST({col} AS TEXT)"
    return (f"(substr({x}, 1, 10) || ' ' || CASE WHEN length({x}) >= 19"
            f" THEN substr({x}, 12, 8) ELSE '00:00:00' END)")


def _effective_seen_sql() -> str:
    """Ultimo acesso efetivo: last_seen_at valido, senao last_login.

    Mesma regra do Python (parse(last_seen) or parse(last_login)):
    presenca corrompida cai para o login, nao some da conta.
    """
    return (f"(CASE WHEN {_ts_valid_sql('p.last_seen_at')} = 1"
            f" THEN {_ts_norm_sql('p.last_seen_at')}"
            f" WHEN {_ts_valid_sql('u.last_login')} = 1"
            f" THEN {_ts_norm_sql('u.last_login')} ELSE NULL END)")


def _banned_sql() -> str:
    """Banido efetivo em SQL: flag '1' e prazo ausente/invalido ou futuro.

    Prazo invalido = permanente, igual a _effective_banned (parse
    None nao desbane). O instante 'agora' entra como parametro '?'
    logo depois desta expressao na lista de parametros.
    """
    return ("(CASE WHEN trim(CAST(u.is_banned AS TEXT)) = '1' AND ("
            f"{_ts_valid_sql('u.ban_expires_at')} = 0"
            f" OR {_ts_norm_sql('u.ban_expires_at')} > ?)"
            " THEN 1 ELSE 0 END)")


def _coins_sql(col: str) -> str:
    # Saldo cortado em zero por linha (regra antiga) e CAST BIGINT:
    # soma de muitos saldos int4 nao estoura no meio da conta no PG.
    return (f"(CASE WHEN CAST({col} AS BIGINT) > 0"
            f" THEN CAST({col} AS BIGINT) ELSE 0 END)")


def _json_object() -> dict | None:
    """Objeto JSON estrito: sem chave duplicada, sem NaN/Infinity.

    O parser padrao aceita os dois: chave duplicada fazia o ultimo
    valor vencer em silencio (amount 10 e depois 999999 no mesmo
    corpo) e NaN/Infinity nao sao JSON de verdade. O painel serializa
    um dict, entao nunca manda nenhum dos dois.
    """
    if not request.is_json:
        return None
    raw = request.get_data(cache=True) or b''
    if not raw:
        return None
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return None

    def _no_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('chave duplicada')
            obj[key] = value
        return obj

    def _no_constant(name):
        raise ValueError(f'constante invalida: {name}')

    try:
        data = json.loads(text, object_pairs_hook=_no_duplicates,
                          parse_constant=_no_constant)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


@admin_api_bp.before_app_request
def _admin_body_guard():
    """Corta corpo gigante/profundo ANTES do parser JSON global.

    JSON aninhado milhares de niveis estourava RecursionError no
    before_request do jogo (500 antes de chegar nesta API). Esta
    guarda roda antes dele para as rotas daqui: mede tamanho e
    profundidade nos bytes crus, ignorando chaves dentro de strings,
    sem parsear nada. Nao autentica nem vaza nada: so recusa o que
    nenhum painel legitimo enviaria.
    """
    if not (request.path.startswith('/admin-api/')
            or request.path.startswith('/player-gifts')):
        return None
    if request.content_length and request.content_length > _MAX_ADMIN_BODY_BYTES:
        return jsonify({'error': 'Dados inválidos.'}), 413
    raw = request.get_data(cache=True) or b''
    if len(raw) > _MAX_ADMIN_BODY_BYTES:
        return jsonify({'error': 'Dados inválidos.'}), 413
    depth = 0
    in_string = escaped = False
    for byte in raw:
        if in_string:
            if escaped:
                escaped = False
            elif byte == 0x5C:  # barra invertida
                escaped = True
            elif byte == 0x22:  # aspas
                in_string = False
        elif byte == 0x22:
            in_string = True
        elif byte in (0x7B, 0x5B):  # { [
            depth += 1
            if depth > _MAX_JSON_DEPTH:
                return jsonify({'error': 'Dados inválidos.'}), 400
        elif byte in (0x7D, 0x5D):  # } ]
            depth = max(0, depth - 1)
    return None


def _effective_banned(row, now: datetime.datetime) -> bool:
    """Banido de verdade agora: flag ligada e prazo ainda nao vencido.

    A flag so e limpa quando o jogador tenta logar; sem esta conferencia,
    ban temporario vencido aparecia "Banido" no painel para sempre.
    """
    try:
        flag = row['is_banned']
    except Exception:
        flag = 0
    if str(flag).strip() != '1':
        return False
    try:
        expires = _parse_utc_ts(row['ban_expires_at'])
    except Exception:
        expires = None
    return expires is None or expires > now


def _totp_counter(secret_b32: str, code) -> int | None:
    """TOTP de 6 digitos (RFC 6238), janela de +/- 1 passo.

    Devolve o passo que casou: quem chama guarda o ultimo passo aceito e
    recusa o mesmo codigo de novo (anti-replay dentro da janela de 90s).
    """
    if not isinstance(code, str):
        return None
    code = code.strip().replace(' ', '')
    if not secret_b32 or not re.fullmatch(r'[0-9]{6}', code):
        return None
    try:
        padded = secret_b32 + '=' * (-len(secret_b32) % 8)
        key = base64.b32decode(padded, casefold=True)
    except Exception:
        return None  # segredo corrompido no banco nao pode virar 500
    if len(key) < 10:
        return None
    step = int(time.time() // 30)
    for counter in (step - 1, step, step + 1):
        digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
        pos = digest[-1] & 0x0F
        num = struct.unpack('>I', digest[pos:pos + 4])[0] & 0x7FFFFFFF
        if secrets.compare_digest(f'{num % 1_000_000:06d}', code):
            return counter
    return None


_HASH_RE = re.compile(
    r'(?:scrypt:(?P<n>[0-9]{1,7}):(?P<r>[0-9]{1,3}):(?P<p>[0-9]{1,3})'
    r'|pbkdf2:(?:sha1|sha256|sha512):(?P<iter>[0-9]{1,8}))'
    r'\$[^$]{1,128}\$[0-9a-fA-F]{32,256}')


def _password_ok(stored, supplied: str) -> bool:
    """Confere a senha da equipe sob o semaforo de scrypt do nucleo.

    Antes era check_password_hash direto: rajada de login da equipe
    pagava scrypt sem teto de simultaneidade (CPU/memoria) e hash
    corrompido com parametros gigantes era executado como veio.
    Formato fora do esperado = falha generica pagando o dummy, para
    o tempo nao revelar o estado da linha. Levanta PasswordHashBusy
    se o semaforo saturar (quem chama responde 429).
    """
    match = _HASH_RE.fullmatch(stored) if isinstance(stored, str) else None
    if match:
        if match.group('n'):
            n, r, p = (int(match.group(k)) for k in ('n', 'r', 'p'))
            sane = (1024 <= n <= 131072 and n & (n - 1) == 0
                    and 1 <= r <= 32 and 1 <= p <= 16
                    and n * r * p <= 4194304)
        else:
            sane = 1 <= int(match.group('iter')) <= 2000000
    else:
        sane = False
    if not sane:
        check_password_limited(_DUMMY_HASH, supplied)
        return False
    try:
        return check_password_limited(stored, supplied)
    except PasswordHashBusy:
        raise
    except Exception:
        return False  # hash corrompido nao pode virar 500


def _owner_username() -> str:
    # Nome do dono configurado igual nos dois lados. O padrao mantem o
    # comportamento atual, mas producao deve definir explicitamente.
    return os.environ.get('ADMIN_OWNER_USER', '').strip() or 'Gabriel'


# Mesma lista e mesma rigidez do painel (Ciclo 3): configurar so o
# jogo com o exemplo do .env.example/README nao pode valer, nem com
# prefixo/sufixo colado nem disfarcado.
_PLACEHOLDER_SECRETS = {
    # Exemplos do README local tambem sao publicos: nunca valem.
    'mesmo-segredo-configurado-no-jogo', 'sua-senha-do-painel', 'sua-chave-base32',
    'troque-por-um-segredo-longo-e-aleatorio', 'troque-esta-senha',
    'BASE32_DO_AUTENTICADOR', 'troque-por-uma-chave-aleatoria-longa',
    'troque-por-outra-chave-aleatoria', 'changeme', 'secret', 'password',
    'defina-uma-senha-longa-so-sua', 'BASE32_DO_SEU_AUTENTICADOR',
    'troque-por-uma-senha-longa', 'troque-pela-chave-base32',
    'TROQUEPELACHAVEBASE32', 'BASE32DOSEUAUTENTICADOR', 'BASE32DOAUTENTICADOR',
}
# Letras de outros alfabetos identicas as latinas e "leet" basico nao
# personalizam o exemplo: sao a mesma palavra publica disfarcada.
_PLACEHOLDER_CONFUSABLES = str.maketrans({
    'А': 'A', 'В': 'B', 'Е': 'E', 'К': 'K', 'М': 'M', 'Н': 'H', 'О': 'O',
    'Р': 'P', 'С': 'C', 'Т': 'T', 'Х': 'X', 'Α': 'A', 'Β': 'B', 'Ε': 'E',
    'Η': 'H', 'Ι': 'I', 'Κ': 'K', 'Μ': 'M', 'Ν': 'N', 'Ο': 'O', 'Ρ': 'P',
    'Τ': 'T', 'Χ': 'X', 'Ζ': 'Z',
    '0': 'O', '1': 'I', '3': 'E', '4': 'A', '5': 'S', '7': 'T',
})


def _normalize_placeholder(value: str) -> str:
    # Remove acento, caixa e separador: 'aleatório' e 'aleatorio'
    # sao o mesmo exemplo publico.
    decomposed = unicodedata.normalize('NFKD', value)
    return ''.join(ch for ch in decomposed.upper()
                   if ch.isalnum() and not unicodedata.combining(ch)
                   ).translate(_PLACEHOLDER_CONFUSABLES)


_PLACEHOLDER_SECRETS_NORMALIZED = {
    _normalize_placeholder(item) for item in _PLACEHOLDER_SECRETS
}
# Exemplos longos tambem sao recusados com prefixo/sufixo colado
# ('...-aleatorio-123' continua previsivel). Os curtos ('secret',
# 'password') so valem exatos, para nao recusar segredo legitimo que
# apenas contenha a palavra.
_PLACEHOLDER_SECRETS_LONGOS = {
    item for item in _PLACEHOLDER_SECRETS_NORMALIZED if len(item) >= 12
}


def _valid_ip(raw: str) -> str:
    try:
        return str(ipaddress.ip_address((raw or '').strip()))
    except ValueError:
        return ''


def _verify_signature(consume_nonce: bool = True):
    """Confere a assinatura HMAC da chamada do painel.

    O segredo (ADMIN_API_SECRET) nunca viaja: o painel assina metodo,
    rota, operador, cargo, IP do operador, idempotencia, instante, nonce
    e o hash do corpo. Assinatura velha (>60s) ou nonce repetido =
    replay, recusado. Devolve (dados, erro).

    Com X-Admin-Cred-Version (sessao de funcionario), o canonico e o
    v2, com a versao da sessao dentro da assinatura: trocar ou
    remover o header quebra a assinatura. Sem o header vale o
    canonico v1, que so serve para o dono do ambiente e para o
    login: _authenticate recusa funcionario sem o header (Ciclo 4),
    entao painel antigo nao age sem vinculo de sessao.
    """
    secret = os.environ.get('ADMIN_API_SECRET', '').strip()
    # Colar o exemplo entre aspas (ate aspas dentro de aspas) no painel
    # de hospedagem nao pode escapar da lista -- igual ao painel.
    while len(secret) >= 2 and secret[0] == secret[-1] and secret[0] in '\'"':
        secret = secret[1:-1].strip()  # colagem entre aspas nao escapa da lista
    # Placeholder do .env.example tem 39 caracteres e passaria no tamanho:
    # com ele, qualquer um assinaria como dono. Mesma lista/rigidez do
    # painel: exato, contido com prefixo/sufixo (longos) e disfarcado
    # (acento, caixa, separador, confusivel, leet). Surrogate (byte
    # invalido no ambiente) tambem e nao-configurado, nao 500 no HMAC.
    normalized = _normalize_placeholder(secret)
    if (len(secret) < 32
            or any(0xD800 <= ord(ch) <= 0xDFFF for ch in secret)
            or _weak_secret(secret)
            or normalized in _PLACEHOLDER_SECRETS_NORMALIZED
            or any(item in normalized
                   for item in _PLACEHOLDER_SECRETS_LONGOS)):
        # Mesmo 401 generico de assinatura errada: 503 revelava a quem
        # nem assina que o servidor esta mal configurado (funcao API
        # B5). O painel traduz 401 interno p/ "confira o segredo".
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    operator = (request.headers.get('X-Admin-Operator') or '').strip()
    role = (request.headers.get('X-Admin-Role') or '').strip().lower()
    operator_ip_raw = (request.headers.get('X-Operator-IP') or '').strip()
    idem_key = (request.headers.get('X-Idempotency-Key') or '').strip()
    # Acima do limite recusa, nao trunca: chave de idempotencia cortada
    # em 120 fazia duas chaves diferentes colidirem na mesma operacao
    # (a segunda recebia a resposta da primeira). O painel ja envia
    # IP em 64 e chave em 120, entao nada legitimo quebra.
    if len(operator_ip_raw) > 64 or len(idem_key) > 120 \
            or not _clean_text(idem_key):
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    timestamp_raw = (request.headers.get('X-Admin-Timestamp') or '').strip()
    nonce = (request.headers.get('X-Admin-Nonce') or '').strip()
    sent_sig = (request.headers.get('X-Admin-Signature') or '').strip().lower()
    # Versao da credencial da sessao (funcionario): forma canonica de
    # inteiro positivo, sem zero a esquerda nem texto. Header presente
    # fora do formato recusa -- nunca ignora e cai no v1 sem vinculo.
    cred_raw = request.headers.get('X-Admin-Cred-Version')
    cred_version_header = None
    if cred_raw is not None:
        cred_raw = cred_raw.strip()
        if not re.fullmatch(r'[1-9][0-9]{0,18}', cred_raw) \
                or int(cred_raw) > 9223372036854775807:
            return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
        cred_version_header = int(cred_raw)
    if (not operator or len(operator) > 50 or '\n' in operator or '\r' in operator
            or role not in _VALID_ROLES or not _NONCE_RE.fullmatch(nonce)
            or not re.fullmatch(r'[0-9]{1,12}', timestamp_raw)
            or not re.fullmatch(r'[0-9a-f]{64}', sent_sig)):
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    timestamp = int(timestamp_raw)
    if abs(int(time.time()) - timestamp) > _SIGNATURE_WINDOW_SECONDS:
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    # Canoniza igual ao painel: nick com espaco/acento viaja percent-encoded
    # e o Flask entrega request.path ja decodificado.
    path = urllib.parse.quote(request.path, safe='/')
    if request.query_string:
        path += '?' + request.query_string.decode('utf-8', 'replace')
    body_hash = hashlib.sha256(request.get_data(cache=True) or b'').hexdigest()
    if cred_version_header is None:
        canonical = '\n'.join([
            'v1', request.method.upper(), path, operator, role,
            operator_ip_raw, idem_key, timestamp_raw, nonce, body_hash,
        ])
    else:
        # v2 igual ao painel: a versao da sessao dentro da assinatura.
        canonical = '\n'.join([
            'v2', request.method.upper(), path, operator, role, cred_raw,
            operator_ip_raw, idem_key, timestamp_raw, nonce, body_hash,
        ])
    expected = hmac.new(secret.encode(), canonical.encode(), hashlib.sha256).hexdigest()
    if not secrets.compare_digest(sent_sig, expected):
        return None, (jsonify({'error': 'Credencial da API administrativa inválida.'}), 401)
    signed = {
        'operator': operator,
        'role_header': role,
        # Auditoria grava o IP de quem operou (vem assinado do painel),
        # nao o IP do servidor do painel.
        'ip': _valid_ip(operator_ip_raw) or (request.remote_addr or '')[:64],
        'idem_key': idem_key,
        'nonce': nonce,
        # Versao da sessao que assinou (None = dono/login; funcionario
        # sem header e recusado em _authenticate).
        'cred_version_header': cred_version_header,
    }
    if consume_nonce:
        err = _consume_nonce(signed)
        if err:
            return None, err
    return signed, None


def _consume_nonce(signed: dict):
    # Nonce de uso unico: mesmo com assinatura valida, repetir a chamada
    # capturada nao executa de novo. A trava de escopo fecha a corrida
    # entre duas repeticoes simultaneas. So grava depois do rate limit:
    # flood nao pode forcar escrita no banco por tentativa.
    nonce = signed['nonce']
    expires_at = _iso_str(_utc_now() + datetime.timedelta(
        seconds=_SIGNATURE_WINDOW_SECONDS * 2))
    with get_db() as conn:
        begin_scoped_transaction(conn, f'admin_nonce:{nonce}')
        # Limpeza limitada e ordenada: apagar todos os vencidos a cada
        # chamada fazia requisicoes simultaneas disputarem as mesmas
        # linhas (espera/deadlock no PostgreSQL apos uma pausa longa).
        conn.execute(
            "DELETE FROM admin_api_nonces WHERE CAST(nonce AS TEXT) IN ("
            "SELECT CAST(nonce AS TEXT) FROM admin_api_nonces "
            "WHERE CAST(expires_at AS TEXT) < ? "
            "ORDER BY CAST(expires_at AS TEXT), CAST(nonce AS TEXT) LIMIT 200)",
            (_iso_str(_utc_now()),))
        # INSERT atomico decide o replay: quem perde a corrida (mesmo
        # nonce simultaneo) recebe rowcount 0, sem depender de SELECT
        # anterior nem estourar a chave primaria como 500.
        inserted = conn.execute(
            "INSERT INTO admin_api_nonces (nonce, expires_at) VALUES (?, ?) "
            "ON CONFLICT (nonce) DO NOTHING",
            (nonce, expires_at))
        if inserted.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Credencial da API administrativa inválida.'}), 401
        conn.commit()
    return None


def _authenticate(identity: bool = True, max_requests: int | None = None):
    """Assinatura + identidade. Resultado fica em g para a rota reusar.

    identity=False e so para o login de funcionario: a assinatura prova
    que quem chama e o painel, mas o operador ainda vai provar senha+2FA.
    Com identity=True, cargo de membro vale o BANCO (rebaixar/desativar
    vale na hora) e dono so e quem esta em ADMIN_OWNER_USER; operador
    desconhecido nunca ganha cargo pelo cabecalho. A cred_version da
    sessao (header assinado) tambem vale o banco: reset de senha/2FA
    sobe a versao e a sessao antiga e recusada aqui, na primeira
    chamada (leitura ou escrita), sem esperar o poll do painel.
    """
    cache_key = 'admin_ctx' if identity else 'admin_sig'
    if hasattr(g, cache_key):
        return getattr(g, cache_key)
    signed, err = _verify_signature(consume_nonce=False)
    if err:
        result = (None, err)
        setattr(g, cache_key, result)
        return result
    if not identity and signed.get('cred_version_header') is not None:
        # Login ainda nao tem sessao: header de versao aqui e contrato
        # quebrado (sessao anterior vazando para o login de outro).
        result = (None, (jsonify(
            {'error': 'Credencial da API administrativa inválida.'}), 401))
        setattr(g, cache_key, result)
        return result
    if max_requests is not None:
        # Baldes por operador (e por IP do operador no login) ANTES de
        # gravar o nonce: acima do limite, nada escreve no banco.
        buckets = [(f"admin-api:{signed['operator'].casefold()}:{request.endpoint}",
                    max_requests)]
        if not identity:
            buckets.append((f"admin-api-ip:{signed['ip']}:{request.endpoint}",
                            max_requests * 4))
        for bucket_key, bucket_limit in buckets:
            if not limiter.is_allowed(bucket_key, bucket_limit, 60):
                response = jsonify({'error': 'Muitas requisições em curto intervalo. Aguarde alguns instantes.'})
                response.headers['Retry-After'] = str(
                    limiter.retry_after(bucket_key, bucket_limit, 60) or 60)
                result = (None, (response, 429))
                setattr(g, cache_key, result)
                return result
    nonce_err = _consume_nonce(signed)
    if nonce_err:
        result = (None, nonce_err)
        setattr(g, cache_key, result)
        return result
    if not identity:
        result = (signed, None)
        setattr(g, cache_key, result)
        return result
    operator = signed['operator']
    owner = _owner_username()
    with get_db() as conn:
        member = conn.execute(
            "SELECT username, role, is_active, daily_gift_limit, cred_version "
            "FROM admin_users WHERE CAST(username AS TEXT) = ?", (operator,)).fetchone()
        shadow = None
        if operator.casefold() == owner.casefold() and not member:
            shadow = conn.execute(
                "SELECT username FROM admin_users WHERE LOWER(CAST(username AS TEXT)) = ?",
                (owner.casefold(),)).fetchone()
    if operator.casefold() == owner.casefold():
        if member or shadow:
            # Membro com nome do dono criaria ambiguidade de identidade:
            # recusar ate o dono remover/renomear esse membro.
            result = (None, (jsonify({'error': 'Operador sem permissão.'}), 403))
        elif signed['role_header'] != 'owner':
            result = (None, (jsonify({'error': 'Operador sem permissão.'}), 403))
        elif signed.get('cred_version_header') is not None:
            # Dono do ambiente nao tem cred_version; sessao vinculada
            # a funcionario nao age como dono.
            result = (None, (jsonify(
                {'error': 'Seu acesso mudou. Entre de novo.',
                 'code': 'session_expired'}), 403))
        else:
            result = ({**signed, 'operator': owner, 'role': 'owner',
                       'daily_gift_limit': None, 'cred_version': None}, None)
    elif not member:
        # session_expired: o painel revoga o cookie na hora, sem
        # esperar o poll de cargo (Beta 342, funcao login L4). 403 de
        # cargo legitimo (support na equipe) NAO leva o codigo.
        result = (None, (jsonify(
            {'error': 'Seu acesso mudou. Entre de novo.',
             'code': 'session_expired'}), 403))
    elif str(member['is_active']).strip() != '1':
        result = (None, (jsonify(
            {'error': 'Operador desativado. Entre de novo.',
             'code': 'session_expired'}), 403))
    else:
        role = str(member['role']).strip().lower()
        if role not in _VALID_ROLES:
            result = (None, (jsonify(
                {'error': 'Cargo administrativo inválido. Entre de novo.',
                 'code': 'session_expired'}), 403))
        elif signed.get('cred_version_header') is None or \
                signed['cred_version_header'] \
                != _safe_int(member['cred_version'], 1):
            # Funcionario SEM header (chamada v1 de painel antigo) ou
            # sessao anterior ao reset de senha/2FA: nao executa nem
            # leitura. code=session_expired faz o painel revogar o
            # cookie e voltar ao login, que ja vincula a versao nova.
            result = (None, (jsonify(
                {'error': 'Seu acesso mudou. Entre de novo.',
                 'code': 'session_expired'}), 403))
        else:
            result = ({**signed, 'operator': str(member['username']), 'role': role,
                       'daily_gift_limit': _safe_int(member['daily_gift_limit'], 0),
                       'cred_version': _safe_int(member['cred_version'], 1)}, None)
    setattr(g, cache_key, result)
    return result


def _require_internal_api(allowed_roles=None):
    ctx, err = _authenticate(identity=True)
    if err:
        return None, err
    # Escrita sem chave de idempotencia nao executa: repetir a chamada
    # (resposta perdida) duplicaria o efeito.
    if request.method == 'POST' and not ctx['idem_key']:
        return None, (jsonify({'error': 'Chave de idempotência obrigatória.'}), 400)
    if allowed_roles and ctx['role'] not in allowed_roles:
        return None, (jsonify({'error': f'Cargo "{ctx["role"]}" não tem permissão para esta ação.'}), 403)
    return ctx, None


def _admin_rate_limit(max_requests: int, identity: bool = True):
    """Limite por OPERADOR (antes era pelo IP do painel: todos os
    operadores dividiam o mesmo balde e um derrubava os outros).

    A assinatura e conferida antes de contar, para ninguem gastar o
    balde de outro operador com cabecalho forjado.
    """
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            ctx, err = _authenticate(identity=identity,
                                     max_requests=max_requests)
            if err:
                if err[1] != 429:
                    # Martelada sem assinatura valida tambem tem teto por IP.
                    fail_key = f"admin-api-fail:{request.remote_addr or ''}:{request.endpoint}"
                    if not limiter.is_allowed(fail_key, 120, 60):
                        response = jsonify({'error': 'Muitas requisições em curto intervalo. Aguarde alguns instantes.'})
                        response.headers['Retry-After'] = '60'
                        return response, 429
                return err
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def _begin(conn, *scopes: str) -> None:
    """Travas de escopo em ordem fixa (idempotencia primeiro).

    Conferir a idempotencia DENTRO da trava e o que fecha a corrida:
    duas requisicoes simultaneas com a mesma chave executam uma vez so.
    """
    for scope in scopes:
        begin_scoped_transaction(conn, scope)


def _idem_storage_key(key: str, endpoint: str) -> str:
    return hashlib.sha256(f'{endpoint}\0{key[:120]}'.encode()).hexdigest()


def _check_idempotency(conn, key: str, endpoint: str, payload_hash: str = ''):
    if not key:
        return None
    row = conn.execute(
        "SELECT response_json, status_code, payload_hash FROM admin_idempotency WHERE idempotency_key = ? AND endpoint = ?",
        (_idem_storage_key(key, endpoint), endpoint),
    ).fetchone()
    if row:
        # Mesma chave, payload diferente: 409 visivel, nunca o sucesso
        # antigo em silencio (Beta 342). Linha legada sem hash (antes
        # desta coluna) nao tem como conferir: aceita o replay.
        stored_hash = str(row['payload_hash'] or '')
        if stored_hash and payload_hash and not secrets.compare_digest(
                stored_hash, payload_hash):
            return jsonify({'error': 'Chave de idempotência já usada com '
                                     'dados diferentes. Recarregue e tente '
                                     'de novo.'}), 409
        try:
            payload = json.loads(row['response_json'])
        except (TypeError, ValueError):
            payload = {'ok': True}
        return jsonify(payload), _safe_int(row['status_code'], 200)
    return None


def _save_idempotency(conn, key: str, endpoint: str, payload: dict, status_code: int, payload_hash: str = '') -> None:
    if not key:
        return
    # Limpeza limitada/ordenada, igual a dos nonces: escrita simultanea
    # nao disputa a tabela inteira de registros vencidos.
    conn.execute(
        "DELETE FROM admin_idempotency WHERE CAST(idempotency_key AS TEXT) IN ("
        "SELECT CAST(idempotency_key AS TEXT) FROM admin_idempotency "
        "WHERE CAST(created_at AS TEXT) < ? "
        "ORDER BY CAST(created_at AS TEXT), CAST(idempotency_key AS TEXT) LIMIT 200)",
        (_iso_str(_utc_now() - datetime.timedelta(days=30)),))
    conn.execute(
        """
        INSERT INTO admin_idempotency (idempotency_key, endpoint, response_json, status_code, payload_hash)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (idempotency_key) DO NOTHING
        """,
        (_idem_storage_key(key, endpoint), endpoint, json.dumps(payload, ensure_ascii=False), status_code, payload_hash),
    )


def _daily_quota_error(conn, ctx, gift_type: str, amount: int,
                       exclude_gift_id: int | None = None):
    """Teto diario de quem esta na equipe, para os tres tipos de presente.

    Conta TODOS os status (cancelado tambem: cancelar nao devolve cota).
    Reenviar o mesmo presente expirado exclui ele mesmo da soma (e a
    mesma concessao reaberta, nao conta duas vezes), mas os outros
    presentes do dia continuam contando contra o teto.
    """
    if ctx.get('daily_gift_limit') is None:
        return None  # dono fora da equipe: sem teto diario
    if gift_type == 'camarcoins':
        # Teto por cargo tambem na soma: limite gravado acima do cargo
        # (linha antiga ou digitado errado) nao vale alem do teto.
        cap = min(max(0, _safe_int(ctx['daily_gift_limit'], 0)),
                  _DAILY_CAMAR_CAP.get(ctx['role'], 0))
        unit = 'Camarcoins'
    elif gift_type == 'pentacoins':
        cap = _DAILY_PENTACOIN_CAP.get(ctx['role'], 0)
        unit = 'Pentacoins'
    else:
        cap = _DAILY_ITEM_CAP.get(ctx['role'], 0)
        unit = 'itens'
    today = _utc_now().strftime('%Y-%m-%d')
    # Conta o que foi ENVIADO hoje e o que foi REENVIADO hoje por este
    # operador (presente antigo reenviado hoje e concessao de hoje; sem
    # isso, reenviar uma pilha de expirados furava o teto). A linha conta
    # uma vez so, mesmo se enviada e reenviada hoje pela mesma pessoa.
    mine_today = ("((CAST(sent_by AS TEXT) = ? AND CAST(created_at AS TEXT) >= ?) "
                  "OR (CAST(resent_by AS TEXT) = ? AND CAST(resent_at AS TEXT) >= ?))")
    if gift_type == 'item':
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM player_gifts WHERE " + mine_today +  # nosec B608
            " AND CAST(gift_type AS TEXT) = 'item' AND id != ?",
            (ctx['operator'], today, ctx['operator'], today,
             exclude_gift_id or -1)).fetchone()
    else:
        row = conn.execute(
            # MAX(amount,0) por linha: presente manual negativo nao
            # devolve cota (linha corrompida nao vira desconto).
            "SELECT COALESCE(SUM(CASE WHEN amount > 0 THEN amount ELSE 0 END), 0) AS total FROM player_gifts WHERE " +  # nosec B608
            mine_today + " AND CAST(gift_type AS TEXT) = ? AND id != ?",
            (ctx['operator'], today, ctx['operator'], today, gift_type,
             exclude_gift_id or -1)).fetchone()
    if _safe_int(row['total'], 0) + amount > cap:
        return jsonify({'error': f'Limite diário de {cap} {unit} atingido.'}), 403
    return None


def _jsonable_row(row) -> dict:
    out = {}
    for key, value in dict(row).items():
        out[key] = value.decode('utf-8', 'replace') if isinstance(value, bytes) else value
    return out


def _revalidate_ctx(conn, ctx):
    """Confere de novo, dentro da trava da escrita, se o funcionario
    continua ativo, com o mesmo cargo e a mesma versao de credencial
    da autenticacao e da sessao do painel (header assinado). Fecha a
    janela de revogacao em voo: rebaixado, desativado ou com
    senha/2FA trocados no meio da requisicao, a escrita nao executa.
    Sessao antiga que comeca depois da troca ja cai no _authenticate;
    aqui e a segunda trava, colada na escrita."""
    if ctx.get('daily_gift_limit') is None:
        return None  # dono verdadeiro, fora da equipe
    member = conn.execute(
        "SELECT role, is_active, daily_gift_limit, cred_version FROM admin_users "
        "WHERE CAST(username AS TEXT) = ?", (ctx['operator'],)).fetchone()
    if not member or str(member['is_active']).strip() != '1' \
            or str(member['role']).strip().lower() != ctx['role']:
        return jsonify({'error': 'Operador desativado ou cargo alterado. '
                                 'Entre de novo.',
                        'code': 'session_expired'}), 403
    atual = _safe_int(member['cred_version'], 1)
    # Header ausente tambem recusa: funcionario so escreve vinculado
    # a versao da sessao (defesa em profundidade alem do _authenticate).
    if atual != ctx.get('cred_version') \
            or ctx.get('cred_version_header') != atual:
        return jsonify({'error': 'Seu acesso mudou. Entre de novo.',
                        'code': 'session_expired'}), 403
    ctx['daily_gift_limit'] = _safe_int(member['daily_gift_limit'], 0)
    return None


def _audit_text(value, limit: int) -> str:
    # Ultima linha de defesa da auditoria: valor vindo de linha antiga
    # do banco (surrogate/NUL) nao pode derrubar a escrita com 500.
    # Integracao 1 (B5): segredo em texto copiado (motivo antigo) e
    # redigido aqui, antes de gravar -- auditoria nao vira cofre.
    text = _redact_secrets(str(value or ''))
    text = text.encode('utf-8', 'replace').decode('utf-8', 'replace')
    text = ''.join(ch for ch in text
                   if ord(ch) >= 0x20 or ch in '\t\n')
    return text[:limit]


def _record_audit(conn, operator: str, action: str, target_user: str, before_val: str, after_val: str, reason: str, ip: str, idem_key: str) -> None:
    conn.execute(
        """
        INSERT INTO admin_audit_log (
            operator_name, action, target_user, detail,
            before_val, after_val, reason, ip_address, idempotency_key
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            _audit_text(operator, 50),
            _audit_text(action, 60),
            _audit_text(target_user, 80),
            _audit_text(f"{before_val} -> {after_val}", 500),
            _audit_text(before_val, 300),
            _audit_text(after_val, 300),
            _audit_text(reason, 300),
            _audit_text(ip, 64),
            _audit_text(idem_key, 120),
        ),
    )


# ---------------------------------------------------------------------------
# Endpoints internos (/admin-api/...) chamados apenas pelo capybara-admin
# ---------------------------------------------------------------------------

@admin_api_bp.route('/admin-api/health', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_health():
    """Saude da API interna: devolve 200 com ok, versao e latencia do banco.
    Acesso: painel assinado (HMAC), qualquer cargo valido da equipe ou dono."""
    ctx, err = _require_internal_api()
    if err:
        return err
    t0 = time.monotonic()
    with get_db() as conn:
        conn.execute('SELECT 1').fetchone()
    return jsonify({
        'ok': True,
        'service': 'capybarachess-admin-api',
        'app_name': APP_NAME,
        'version': APP_VERSION,
        'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
        'db_latency_ms': round((time.monotonic() - t0) * 1000.0, 2),
        'operator': ctx['operator'],
    })


def _overview_compute() -> dict:
    """Agregados do overview (as 6 consultas), sem latencia nem envelope.

    Devolve dict plano de inteiros: e isso que o cache guarda (nunca a
    resposta pronta nem db_latency_ms velho). Falha de banco propaga e
    nada e cacheado: a proxima chamada tenta recalcular de novo.
    """
    now = _utc_now()
    cutoff_24h = _iso_str(now - datetime.timedelta(hours=24))
    cutoff_15m = _iso_str(now - datetime.timedelta(minutes=15))
    with get_db() as conn:
        # Beta 342 (frente C): agregacao NO SQL, nao mais fetchall de
        # todos os usuarios para somar em Python (50 mil linhas so
        # para 7 numeros). As regras antigas vao nas expressoes
        # _banned_sql/_effective_seen_sql/_coins_sql: banimento por
        # prazo, fallback last_seen->last_login, saldo negativo
        # cortado por linha, data corrompida fora das janelas.
        # Data futura conta online/ativo (diff era cortado em 0).
        seen = _effective_seen_sql()
        # Subquery calcula seen/banido UMA vez por linha; sem ela a
        # expressao repetia em cada SUM e o ganho sumia.
        agg = conn.execute(
            f"""
            SELECT COUNT(*) AS total,
                   COALESCE(SUM({_coins_sql('coins')}), 0) AS total_coins,
                   COALESCE(SUM({_coins_sql('pentacoins')}), 0) AS total_penta,
                   COALESCE(SUM(banned), 0) AS banned,
                   COALESCE(SUM(CASE WHEN seen >= ? THEN 1 ELSE 0 END), 0) AS online_now,
                   COALESCE(SUM(CASE WHEN seen >= ? THEN 1 ELSE 0 END), 0) AS active_24h,
                   COALESCE(SUM(CASE WHEN seen < ? THEN 1 ELSE 0 END), 0) AS inactive_7d
            FROM (
                SELECT u.coins AS coins, u.pentacoins AS pentacoins,
                       {_banned_sql()} AS banned, {seen} AS seen
                FROM users u
                LEFT JOIN user_presence p
                  ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            ) AS base
            """,  # nosec B608 - expressoes fixas, valores por parametro
            (_iso_str(now - datetime.timedelta(
                seconds=_ONLINE_WINDOW_SECONDS)), cutoff_24h,
             _iso_str(now - datetime.timedelta(days=7)), _iso_str(now)),
        ).fetchone()
        return {
            'total_users': _safe_int(agg['total']),
            'online_now': _safe_int(agg['online_now']),
            'active_24h': _safe_int(agg['active_24h']),
            'inactive_7d_plus': _safe_int(agg['inactive_7d']),
            'banned_count': _safe_int(agg['banned']),
            'total_coins': _safe_int(agg['total_coins']),
            'total_penta': _safe_int(agg['total_penta']),
            'games_24h': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM games WHERE CAST(created_at AS TEXT) >= ?", (cutoff_24h,)).fetchone()['c']),
            'live_games': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM games WHERE CAST(status AS TEXT) IN ('active', 'waiting')").fetchone()['c']),
            'ranked_q': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM ranked_queue WHERE CAST(COALESCE(heartbeat_at, queued_at) AS TEXT) >= ?", (cutoff_15m,)).fetchone()['c']),
            'pending_gifts': _safe_int(conn.execute(
                "SELECT COUNT(*) AS c FROM player_gifts WHERE CAST(status AS TEXT) = 'pending' "
                "AND (CAST(expires_at AS TEXT) = '' OR CAST(expires_at AS TEXT) >= ?)",
                (_iso_str(now),)).fetchone()['c']),
            # Beta 348 (QA-B2): mesma expressao do filtro da lista,
            # TRIM dentro do NULLIF -- status so de espacos conta
            # como 'open' dos dois lados.
            'open_bugs': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM bug_reports WHERE LOWER(TRIM(COALESCE(NULLIF(TRIM(CAST(status AS TEXT)), ''), 'open'))) IN ('open', 'investigating')").fetchone()['c']),
            'open_moderation': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM moderation_reports WHERE CAST(status AS TEXT) IN ('pending', 'triaged')").fetchone()['c']),
            'pending_appeals': _safe_int(conn.execute("SELECT COUNT(*) AS c FROM moderation_appeals WHERE CAST(status AS TEXT) = 'pending'").fetchone()['c']),
        }


def _overview_data() -> dict:
    """Agregados do overview com cache de ~12 s (Integracao 4, C1a).

    Caminho rapido sem trava quando a janela esta viva; expirada, um
    so recalcula: trava + reconferencia dentro dela (double-check),
    para 8 polls simultaneos nao virarem 8 varreduras. Quem chama ja
    autenticou (assinatura/nonce/rate-limit nunca sao pulados pelo
    cache) e mede db_latency_ms fresco por fora. Devolve copia: quem
    monta a resposta nao mexe no dict guardado.
    """
    data = _overview_cache['data']
    if data is not None and time.monotonic() < _overview_cache['expires']:
        return dict(data)
    with _overview_lock:
        data = _overview_cache['data']
        if data is not None and time.monotonic() < _overview_cache['expires']:
            return dict(data)
        data = _overview_compute()
        _overview_cache['data'] = data
        _overview_cache['expires'] = time.monotonic() + _OVERVIEW_TTL_SECONDS
        return dict(data)


@admin_api_bp.route('/admin-api/overview', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_overview():
    """Resumo do jogo para a home do painel: usuarios, partidas, economia e relatos, 200 com ok.
    Acesso: painel assinado (HMAC), qualquer cargo valido da equipe ou dono.
    Agregados vem do cache de ~12 s (ver _overview_data); autenticacao
    e db_latency_ms sao sempre frescos, em toda chamada."""
    _, err = _require_internal_api()
    if err:
        return err
    data = _overview_data()
    # Latencia sempre fresca, acerto ou nao: SELECT 1 fora do cache.
    # Se o banco caiu, a chamada falha aqui em vez de servir numero
    # velho com cara de saudavel.
    t0 = time.monotonic()
    with get_db() as conn:
        conn.execute('SELECT 1').fetchone()
    db_ms = round((time.monotonic() - t0) * 1000.0, 2)

    # Ciclo 4: daily_14d/generated_at_utc/burst sairam daqui -- o
    # painel filtrava e descartava os tres (nenhum consumidor), e o
    # daily_14d ainda pagava uma query extra em toda abertura da home.
    # O jsonify e montado fresco a cada chamada; so os agregados
    # (dict plano) moram no cache.
    return jsonify({
        'ok': True,
        'db_engine': 'PostgreSQL (Neon)' if USING_POSTGRES else 'SQLite',
        'db_latency_ms': db_ms,
        'app_version': APP_VERSION,
        'users': {
            'total': data['total_users'],
            'online_now': data['online_now'],
            'active_24h': data['active_24h'],
            'inactive_7d_plus': data['inactive_7d_plus'],
            'banned': data['banned_count'],
        },
        'games': {
            'live_count': data['live_games'],
            'ranked_queue': data['ranked_q'],
            'games_24h': data['games_24h'],
        },
        'economy': {
            'total_coins': data['total_coins'],
            'total_pentacoins': data['total_penta'],
            # Gemeos em texto: acima de 2**53 o numero JSON perde
            # precisao no JavaScript do painel; o texto e exato.
            # Campo extra: painel 342 ignora, adaptacao e opcional.
            'total_coins_str': str(data['total_coins']),
            'total_pentacoins_str': str(data['total_penta']),
            'pending_gifts': data['pending_gifts'],
        },
        'reports': {
            'open_bugs': data['open_bugs'],
            'open_moderation': data.get('open_moderation', 0),
            'pending_appeals': data.get('pending_appeals', 0),
        },
    })


@admin_api_bp.route('/admin-api/players', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_players():
    """Lista jogadores com busca/filtro/ordenacao e paginacao no servidor, 200 com ok.
    Sem page/per_page devolve o contrato antigo (total + 200 primeiros).
    Acesso: painel assinado (HMAC), qualquer cargo valido da equipe ou dono."""
    ctx, err = _require_internal_api()
    if err:
        return err
    now = _utc_now()
    busca = (request.args.get('busca') or '').strip().lower()
    filter_mode = (request.args.get('filter') or 'all').strip().lower()
    sort_by = (request.args.get('sort') or 'last_seen').strip().lower()
    if not (_query_text_ok(busca) and _query_text_ok(filter_mode, 40)
            and _query_text_ok(sort_by, 40)):
        return jsonify({'error': 'Dados inválidos.'}), 400
    pag = _pagination(200, 200)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag

    # Beta 342 (frente C): busca/filtro/ordenacao/LIMIT no SQL. Antes
    # vinha a tabela inteira para o Python filtrar e ordenar (50 mil
    # dicts para devolver 200). 'total' continua sendo TODOS que
    # casam (COUNT com o mesmo WHERE), e a pagina e fatia da MESMA
    # ordenacao. Desempate por id: ordem estavel entre paginas (antes
    # o empate dependia da ordem que o banco devolvesse).
    seen = _effective_seen_sql()
    # Subquery calcula seen/banido UMA vez por linha; WHERE/ORDER BY
    # de fora usam as colunas prontas (repetir a expressao em cada
    # clausula custava mais que o resto da consulta junto).
    base_sql = (
        " FROM (SELECT u.id AS id, u.username AS username,"
        " u.display_name AS display_name, u.coins AS coins,"
        " u.pentacoins AS pentacoins, u.rating AS rating,"
        " u.last_login AS last_login, u.is_admin AS is_admin,"
        " u.is_banned AS is_banned, u.ban_reason AS ban_reason,"
        " u.ban_expires_at AS ban_expires_at,"
        f" p.last_seen_at AS last_seen_at, {seen} AS seen,"
        f" {_banned_sql()} AS banned"
        " FROM users u LEFT JOIN user_presence p"
        " ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)) AS base")
    base_params = [_iso_str(now)]
    clauses, params = [], []
    pattern = ''
    if busca:
        # Substring com LIKE escapado: '%'/'_' da busca sao texto, nao
        # curinga. LOWER do SQLite so dobra ASCII (o do PG dobra
        # unicode): busca acentuada em caixa alta pode diferir no
        # SQLite local; em producao (PG) casa igual ao Python antigo.
        pattern = ('%' + busca.replace('\\', '\\\\')
                   .replace('%', '\\%').replace('_', '\\_') + '%')
        clauses.append(
            "(LOWER(CAST(username AS TEXT)) LIKE ? ESCAPE '\\'"
            " OR LOWER(CAST(CASE WHEN display_name IS NULL"
            " OR CAST(display_name AS TEXT) = '' THEN username"
            " ELSE display_name END AS TEXT)) LIKE ? ESCAPE '\\')")
        params += [pattern, pattern]
    if filter_mode in ('online', 'inactive'):
        cutoff = _iso_str(now - datetime.timedelta(
            seconds=_ONLINE_WINDOW_SECONDS))
        if filter_mode == 'online':
            clauses.append("seen >= ?")
        else:
            # Inativo = nao online, inclusive quem nunca acessou.
            clauses.append("(seen IS NULL OR seen < ?)")
        params.append(cutoff)
    elif filter_mode == 'banned':
        clauses.append("banned = 1")
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''
    if sort_by == 'rating':
        order = ("ORDER BY (CASE WHEN rating IS NULL THEN 400"
                 " ELSE CAST(rating AS BIGINT) END) DESC, id ASC")
    elif sort_by == 'coins':
        order = f"ORDER BY {_coins_sql('coins')} DESC, id ASC"
    elif sort_by == 'inactivity':
        # Nunca acessou primeiro, depois o mais inativo (regra antiga).
        order = ("ORDER BY (CASE WHEN seen IS NULL THEN 0 ELSE 1 END) ASC,"
                 " seen ASC, id ASC")
    else:
        order = ("ORDER BY (CASE WHEN seen IS NULL THEN 1 ELSE 0 END) ASC,"
                 " seen DESC, id ASC")

    # Integracao 4 (frente C, C3): COUNT sem o JOIN de presenca quando
    # o filtro nao depende de seen. Sem filtro e so com busca (busca le
    # username/display_name de users), e no banned (banido efetivo le
    # is_banned/ban_expires_at de users), o LEFT JOIN so fazia a
    # subquery calcular seen/banido p/ 200 mil linhas a toa (~99 ms na
    # simulacao). online/inactive dependem de seen: COUNT com base_sql
    # como antes. A pagina nao muda em nenhum caso. Ressalva provada:
    # presenca gemea legada duplicada por CAST (linha BLOB) inflava o
    # COUNT com JOIN; sem JOIN o total vira o de usuarios de verdade --
    # mudanca so nesse dado corrompido, e p/ o valor certo (a pagina e
    # o COUNT online/inactive seguem como estavam nesse legado).
    if filter_mode in ('online', 'inactive'):
        count_sql = "SELECT COUNT(*) AS c" + base_sql + where
        count_params = base_params + params
    else:
        count_clauses, count_params = [], []
        if filter_mode == 'banned':
            count_clauses.append(f"{_banned_sql()} = 1")
            count_params.append(_iso_str(now))
        if busca:
            count_clauses.append(
                "(LOWER(CAST(u.username AS TEXT)) LIKE ? ESCAPE '\\'"
                " OR LOWER(CAST(CASE WHEN u.display_name IS NULL"
                " OR CAST(u.display_name AS TEXT) = '' THEN u.username"
                " ELSE u.display_name END AS TEXT)) LIKE ? ESCAPE '\\')")
            count_params += [pattern, pattern]
        count_sql = ("SELECT COUNT(*) AS c FROM users u"
                     + ((' WHERE ' + ' AND '.join(count_clauses))
                        if count_clauses else ''))

    with get_db() as conn:
        total = _safe_int(conn.execute(
            count_sql, count_params).fetchone()['c'])  # nosec B608
        rows = conn.execute(
            "SELECT id, username, display_name, coins, pentacoins, rating,"
            " last_login, is_admin, is_banned, ban_reason, ban_expires_at,"
            " last_seen_at" + base_sql + where + " " + order
            + " LIMIT ? OFFSET ?",  # nosec B608
            base_params + params + [per_page, offset],
        ).fetchall()

    players = []
    for r in rows:
        uname = str(r['username'])
        dname = str(r['display_name'] or uname)
        dt = _parse_utc_ts(r['last_seen_at']) or _parse_utc_ts(r['last_login'])
        diff = max(0, int((now - dt).total_seconds())) if dt else None
        is_online = diff is not None and diff <= _ONLINE_WINDOW_SECONDS
        coins = max(0, _safe_int(r['coins'], 0))
        penta = max(0, _safe_int(r['pentacoins'], 0))
        players.append({
            'id': _safe_int(r['id']),
            'username': uname,
            'display_name': dname,
            'online': is_online,
            'inactive_seconds': diff,
            'inactive_label': _format_inactivity(diff, is_online),
            'last_seen_at': (_iso_str(dt) + ' UTC') if dt else '',
            'rating': _safe_int(r['rating'], 400),
            'coins': coins,
            'pentacoins': penta,
            'coins_str': str(coins),
            'pentacoins_str': str(penta),
            'is_admin': str(r['is_admin']).strip() == '1',
            'is_banned': _effective_banned(r, now),
            # Motivo/prazo do ban nao vao para somente-leitura: o
            # detalhe ja era bloqueado p/ readonly, a lista entregava
            # (Beta 342, funcao jogadores M2). Ban vencido tambem nao
            # exibe motivo velho.
            'ban_reason': (str(r['ban_reason'] or '')
                           if ctx['role'] in ('owner', 'admin', 'support')
                           and _effective_banned(r, now) else ''),
            'ban_expires_at': (str(r['ban_expires_at'] or '')
                               if ctx['role'] in ('owner', 'admin', 'support')
                               and _effective_banned(r, now) else ''),
        })

    return jsonify({'ok': True, 'total': total, 'players': players,
                    'page': page, 'per_page': per_page,
                    'total_pages': (total + per_page - 1) // per_page if total else 0,
                    'has_next': offset + len(players) < total})


@admin_api_bp.route('/admin-api/players/<username>', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_player_detail(username: str):
    """Detalhe de um jogador (campos que o painel exibe), 200 com ok ou 404.
    Acesso: painel assinado (HMAC), cargos owner, admin ou support."""
    # Detalhe do jogador nao e para somente leitura (mesma trava do painel).
    _, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    if not _path_username_ok(username):
        return jsonify({'error': 'Jogador não encontrado.'}), 404
    with get_db() as conn:
        user = conn.execute(
            """
            SELECT u.username, u.display_name, u.coins, u.pentacoins, u.rating,
                   u.is_admin, u.is_banned,
                   u.ban_reason, u.ban_expires_at, p.last_seen_at,
                   u.age_band, u.account_kind, u.profile_visibility,
                   u.kids_lock_enabled
            FROM users u
            LEFT JOIN user_presence p ON CAST(p.username AS TEXT) = CAST(u.username AS TEXT)
            WHERE CAST(u.username AS TEXT) = ?
            """,
            (username,),
        ).fetchone()
        if not user:
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        # Ciclo 4: bans/gifts recentes e bio/inventory/country_code/id/last_login
        # sairam -- o painel descartava tudo (so exibe os 10 campos
        # abaixo) e eram 2 queries + payload a toa por abertura.
    banned_now = _effective_banned(user, _utc_now())
    coins = max(0, _safe_int(user['coins'], 0))
    penta = max(0, _safe_int(user['pentacoins'], 0))
    return jsonify({
        'ok': True,
        'player': {
            'username': str(user['username']),
            'display_name': str(user['display_name'] or user['username']),
            'coins': coins,
            'pentacoins': penta,
            # Gemeos exatos em texto, igual lista/overview (frente C).
            'coins_str': str(coins),
            'pentacoins_str': str(penta),
            'rating': _safe_int(user['rating'], 400),
            'is_admin': str(user['is_admin']).strip() == '1',
            'is_banned': banned_now,
            # Ban vencido nao exibe motivo/prazo velhos no detalhe.
            'ban_reason': str(user['ban_reason'] or '') if banned_now else '',
            'ban_expires_at': (str(user['ban_expires_at'] or '')
                               if banned_now else ''),
            'last_seen_at': str(user['last_seen_at'] or ''),
            # (C) selo de menor: so estes campos, nunca PIN/hash/
            # google_sub.
            'age_band': _as_text(user['age_band']) or 'unknown',
            'account_kind': _as_text(user['account_kind']) or 'standard',
            'profile_visibility': _as_text(user['profile_visibility']) or 'public',
            'kids_lock_enabled': str(user['kids_lock_enabled']).strip() == '1',
            'is_child_account': (
                _as_text(user['account_kind']) == 'child'
                or _as_text(user['age_band']) == 'under_13'),
        },
    })


@admin_api_bp.route('/admin-api/players/<username>/ban', methods=['POST'])
@_admin_rate_limit(40)
def admin_api_ban_player(username: str):
    """Bane jogador com motivo e confirmacao exata do nick, 200 com ok; permanente so do dono.
    Acesso: painel assinado (HMAC), cargos owner ou admin."""
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(
            data, {'reason', 'duration_hours', 'confirm_username'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    reason = _strict_str(data.get('reason'), 240)
    duration_hours = _strict_int(data.get('duration_hours'))
    idem_key = ctx['idem_key']

    if duration_hours not in _BAN_DURATIONS_HOURS:
        return jsonify({'error': 'Duração de banimento inválida.'}), 400
    if not reason:
        return jsonify({'error': 'Motivo do banimento é obrigatório.'}), 400
    if _contains_secret(reason):
        # O jogador le o motivo: segredo colado nao grava (M5).
        return jsonify({'error': 'O motivo parece conter senha/token. '
                                 'Remova o segredo: o jogador lê este texto.'}), 400
    if not _path_username_ok(username) or not _confirm_ok(data, username):
        return jsonify({'error': 'Confirmação inválida: digite o nick exato do jogador.'}), 400
    if username.casefold() == _owner_username().casefold():
        return jsonify({'error': 'Conta do Dono não pode ser banida.'}), 400
    if duration_hours == 0 and ctx.get('daily_gift_limit') is not None:
        return jsonify({'error': 'Banimento permanente é só do Dono.'}), 403

    expires_at = _iso_str(_utc_now() + datetime.timedelta(hours=duration_hours)) if duration_hours > 0 else ''

    endpoint = f"{ctx['operator']}:ban:{username}"
    payload_hash = _payload_hash(data)
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}', f'admin_ban:{username}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint, payload_hash)
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        user = conn.execute(
            "SELECT username, is_admin, is_banned, ban_reason, ban_expires_at, auth_version FROM users WHERE CAST(username AS TEXT) = ?",
            (username,),
        ).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        if (ctx.get('daily_gift_limit') is not None
                and _effective_banned(user, _utc_now())
                and _parse_utc_ts(user['ban_expires_at']) is None):
            conn.rollback()
            return jsonify({'error': 'Banimento permanente só o Dono altera.'}), 403
        if str(user['is_admin']).strip() == '1':
            conn.rollback()
            return jsonify({'error': 'Conta administrativa não pode ser banida.'}), 400
        # Integracao 1 (B4): admin nao bane a conta de jogador de
        # colega ativo da equipe (inclusive co-dono), mesmo sem
        # is_admin=1 -- derrubava sessao/partidas do colega. So o
        # dono verdadeiro decide banir funcionario; desativar antes
        # no painel libera o ban pelo admin.
        if ctx.get('daily_gift_limit') is not None and any(
                _as_text(m['username']).casefold() == username.casefold()
                and str(m['is_active']).strip() == '1'
                for m in conn.execute(
                    "SELECT username, is_active FROM admin_users")):
            conn.rollback()
            return jsonify({'error': 'Conta de funcionário da equipe só o Dono pode banir.'}), 403

        # Re-ban NAO encurta ban efetivo vigente (Beta 342, funcao
        # banimento M2): admin nao desfaz na pratica o ban mais longo
        # de outro re-banindo por menos. O prazo final e o maior dos
        # dois; permanente (so dono) vence tudo. Linhas ativas
        # anteriores fecham: nunca duas linhas is_active=1.
        now_dt = _utc_now()
        was_banned = _effective_banned(user, now_dt)
        old_expires = _parse_utc_ts(user['ban_expires_at'])
        before_val = (
            f"is_banned=1 prazo={user['ban_expires_at'] or 'permanente'} "
            f"motivo={str(user['ban_reason'] or '')[:80]}"
            if was_banned else 'is_banned=0')
        if was_banned and duration_hours > 0 and old_expires is not None:
            new_expires = now_dt + datetime.timedelta(hours=duration_hours)
            if old_expires > new_expires:
                expires_at = _iso_str(old_expires)
        conn.execute(
            "UPDATE player_bans SET is_active = 0, unbanned_by = ?, "
            "unbanned_at = CURRENT_TIMESTAMP "
            "WHERE CAST(username AS TEXT) = ? AND is_active = 1",
            (f"reban:{ctx['operator']}", username))
        # Integracao 1 (B9): next_auth_version saneia gigante/lixo
        # (auth_version no teto do int8 estourava o UPDATE com 500);
        # mesma leitura que a sessao faz ao conferir a versao.
        next_ver = next_auth_version(user['auth_version'])
        conn.execute(
            "UPDATE users SET is_banned = 1, ban_reason = ?, ban_expires_at = ?, auth_version = ? WHERE CAST(username AS TEXT) = ?",
            (reason, expires_at, next_ver, username),
        )
        conn.execute("DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ?", (username,))
        # Fila ranqueada: banido nao fica esperando pareamento.
        conn.execute(
            "DELETE FROM ranked_queue WHERE CAST(username AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'waiting'", (username,))
        conn.execute(
            """
            INSERT INTO player_bans (username, reason, banned_by, duration_hours, expires_at, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (username, reason, ctx['operator'], duration_hours, expires_at),
        )

        # Decisao do Gabriel: banimento durante partida da ponto ao adversario.
        # Beta 341 ciclo 2 (P7): ORDER BY id ASC = ordem deterministica
        # de trava das partidas. Banir os dois jogadores de varias
        # partidas ao mesmo tempo atualizava as linhas na ordem que o
        # SELECT devolvesse (sem ordem prometida): cada transacao
        # podia travar em ordem oposta e o PostgreSQL matava uma com
        # deadlock (500; no SQLite a escrita serializa e nunca
        # aparece). Com os ids sempre crescentes, as duas transacoes
        # disputam as mesmas linhas na mesma ordem e uma espera a
        # outra, sem ciclo.
        # Desafio 'waiting' nasce com white/black NULL e so
        # creator_user: sem incluir o criador, o ban deixava o link
        # vivo e terceiro ativava partida contra banido (M1).
        active_games = conn.execute(
            """
            SELECT id, white_user, black_user, creator_user, status
            FROM games
            WHERE CAST(status AS TEXT) IN ('active', 'waiting')
              AND (CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ?
                   OR (CAST(status AS TEXT) = 'waiting'
                       AND CAST(creator_user AS TEXT) = ?))
            ORDER BY id ASC
            """,
            (username, username, username),
        ).fetchall()
        forfeit_count = 0
        for g in active_games:
            w = str(g['white_user'] or '')
            b = str(g['black_user'] or '')
            if str(g['status']) == 'waiting' and username not in (w, b):
                # Ninguem entrou ainda: aborta sem ponto p/ ninguem.
                ended = conn.execute(
                    "UPDATE games SET status = 'aborted', "
                    "winner = 'aborted', termination_reason = 'ban', "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE id = ? AND CAST(status AS TEXT) = 'waiting'",
                    (g['id'],))
                if ended.rowcount == 1:
                    forfeit_count += 1
                continue
            winner = b if w == username else (w if b == username else '')
            ended = conn.execute(
                """
                UPDATE games
                SET status = 'finished', winner = ?, termination_reason = 'ban', updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND CAST(status AS TEXT) IN ('active', 'waiting')
                """,
                (winner, g['id']),
            )
            if ended.rowcount == 1:
                forfeit_count += 1

        payload = {
            'ok': True,
            'username': username,
            'is_banned': True,
            'expires_at': expires_at,
            'forfeited_games': forfeit_count,
        }
        _record_audit(
            conn, ctx['operator'], 'ban_player', username,
            before_val,
            f"is_banned=1 (dur={duration_hours}h, prazo={expires_at or 'permanente'}, jogos={forfeit_count})",
            reason, ctx['ip'], idem_key,
        )
        _save_idempotency(conn, idem_key, endpoint, payload, 200, payload_hash)
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/players/<username>/unban', methods=['POST'])
@_admin_rate_limit(40)
def admin_api_unban_player(username: str):
    """Desbane jogador com confirmacao exata do nick, 200 com ok; ban permanente so o dono altera.
    Acesso: painel assinado (HMAC), cargos owner ou admin."""
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, {'reason', 'confirm_username'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    # Motivo ausente usa o padrao; motivo PRESENTE mas invalido
    # (tipo errado, gigante, surrogate) recusa, nao executa calado.
    if 'reason' in data and _strict_str(data.get('reason'), 240) is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    reason = _strict_str(data.get('reason'), 240) or 'Desbanido pela administração.'
    if _contains_secret(reason):
        return jsonify({'error': 'O motivo parece conter senha/token. '
                                 'Remova o segredo.'}), 400
    idem_key = ctx['idem_key']
    if not _path_username_ok(username) or not _confirm_ok(data, username):
        return jsonify({'error': 'Confirmação inválida: digite o nick exato do jogador.'}), 400

    endpoint = f"{ctx['operator']}:unban:{username}"
    payload_hash = _payload_hash(data)
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}', f'admin_ban:{username}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint, payload_hash)
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        user = conn.execute("SELECT username, is_banned, ban_reason, ban_expires_at FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        if (ctx.get('daily_gift_limit') is not None
                and _effective_banned(user, _utc_now())
                and _parse_utc_ts(user['ban_expires_at']) is None):
            conn.rollback()
            return jsonify({'error': 'Banimento permanente só o Dono altera.'}), 403
        payload = {'ok': True, 'username': username, 'is_banned': False}
        if not _effective_banned(user, _utc_now()):
            # Desbanir quem nao esta banido: 200 idempotente SEM
            # poluir a auditoria com desbanimento que nao houve (B7).
            # Limpa residuo vencido e fecha linha ativa orfa.
            conn.execute(
                "UPDATE users SET is_banned = 0, ban_reason = '', ban_expires_at = '' WHERE CAST(username AS TEXT) = ?",
                (username,))
            conn.execute(
                "UPDATE player_bans SET is_active = 0, unbanned_by = 'sistema:expirado', unbanned_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND is_active = 1",
                (username,))
            _save_idempotency(conn, idem_key, endpoint, payload, 200, payload_hash)
            conn.commit()
            return jsonify(payload)
        before_val = (f"is_banned=1 prazo={user['ban_expires_at'] or 'permanente'} "
                      f"motivo={str(user['ban_reason'] or '')[:80]}")
        conn.execute(
            "UPDATE users SET is_banned = 0, ban_reason = '', ban_expires_at = '' WHERE CAST(username AS TEXT) = ?",
            (username,),
        )
        conn.execute(
            "UPDATE player_bans SET is_active = 0, unbanned_by = ?, unbanned_at = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ? AND is_active = 1",
            (ctx['operator'], username),
        )
        _record_audit(conn, ctx['operator'], 'unban_player', username, before_val, 'is_banned=0', reason, ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint, payload, 200, payload_hash)
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/players/<username>/gifts', methods=['POST'])
@_admin_rate_limit(60)
def admin_api_send_gift(username: str):
    """Cria presente oficial (moeda ou item, validade de 30 dias), 201 com ok e gift_id.
    Acesso: painel assinado (HMAC), cargos owner, admin ou support, com tetos por cargo."""
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(
            data, {'gift_type', 'amount', 'item_id', 'message',
                   'valid_days', 'confirm_username'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    gift_type = (_strict_str(data.get('gift_type'), 20) or '').lower()
    amount = _strict_int(data.get('amount'))
    item_id = _strict_str(data.get('item_id', ''), 80)
    message = _strict_str(data.get('message', ''), 240)
    valid_days = _strict_int(data.get('valid_days', _DEFAULT_GIFT_DAYS))
    idem_key = ctx['idem_key']
    if amount is None or item_id is None or message is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    message = message or 'Presente da Administração do Capybara Chess!'
    if _contains_secret(message):
        # Mensagem vai p/ jogador e auditoria: segredo nao grava.
        return jsonify({'error': 'A mensagem parece conter senha/token. '
                                 'Remova o segredo: o jogador lê este texto.'}), 400
    # Validade fixa de 30 dias (regra do Gabriel): outro valor e recusado,
    # nao ajustado em silencio.
    if valid_days != _DEFAULT_GIFT_DAYS:
        return jsonify({'error': 'Validade do presente deve ser de 30 dias.'}), 400

    if not _path_username_ok(username) or not _confirm_ok(data, username):
        return jsonify({'error': 'Confirmação inválida: digite o nick exato do jogador.'}), 400
    if gift_type not in ('camarcoins', 'pentacoins', 'item'):
        return jsonify({'error': 'Tipo de presente inválido.'}), 400

    # Regras de menor privilegio por cargo
    role = ctx['role']
    # Coerencia tipo/campo: moeda nao carrega item_id (antes gravava
    # lixo na linha) e item e sempre 1 unidade (antes amount=-999
    # era aceito e normalizado em silencio). Painel ja manda assim.
    if gift_type in ('camarcoins', 'pentacoins') and item_id:
        return jsonify({'error': 'Dados inválidos.'}), 400
    if gift_type == 'item' and amount != 1:
        return jsonify({'error': 'Quantidade inválida para item (1).'}), 400
    if gift_type == 'camarcoins':
        if amount < 1 or amount > 1_000_000:
            return jsonify({'error': 'Quantidade inválida (1 a 1.000.000).'}), 400
        if role == 'support' and amount > _SUPPORT_MAX_CAMARCOINS:
            return jsonify({'error': f'Suporte só pode enviar até {_SUPPORT_MAX_CAMARCOINS} Camarcoins.'}), 403
        if role == 'admin' and amount > _ADMIN_MAX_CAMARCOINS:
            return jsonify({'error': f'Presente acima de {_ADMIN_MAX_CAMARCOINS} Camarcoins exige aprovação do Dono.'}), 403
    elif gift_type == 'pentacoins':
        if amount < 1 or amount > 100_000:
            return jsonify({'error': 'Quantidade inválida (1 a 100.000).'}), 400
        if role == 'support':
            return jsonify({'error': 'Suporte não pode enviar Pentacoins.'}), 403
        if role == 'admin' and amount > _ADMIN_MAX_PENTACOINS:
            return jsonify({'error': f'Acima de {_ADMIN_MAX_PENTACOINS} Pentacoins exige aprovação do Dono.'}), 403
    else:
        if item_id not in SHOP_ITEMS and item_id not in PENTACOIN_ITEMS and item_id not in MISSION_ITEMS:
            return jsonify({'error': 'Item não encontrado no catálogo.'}), 400
        if role == 'support':
            return jsonify({'error': 'Suporte não pode enviar itens de catálogo.'}), 403
        if role == 'admin' and (item_id in PENTACOIN_ITEMS or item_id in MISSION_ITEMS):
            return jsonify({'error': 'Item raro (Pentacoin) exige aprovação do Dono.'}), 403
        amount = 1

    expires_at = _iso_str(_utc_now() + datetime.timedelta(days=valid_days))

    endpoint = f"{ctx['operator']}:gift:{username}"
    payload_hash = _payload_hash(data)
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f"admin_gift_op:{ctx['operator']}",
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint, payload_hash)
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        user = conn.execute("SELECT username, inventory, age_band, account_kind FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            conn.rollback()
            return jsonify({'error': 'Jogador não encontrado.'}), 404
        if (_as_text(user['account_kind']) == 'child'
                or _as_text(user['age_band']) == 'under_13'):
            conn.rollback()
            return jsonify({'error': 'Conta de criança não recebe presente oficial.'}), 403
        # Aviso (sem bloquear): item que o jogador ja tem fica
        # irresgatavel ate expirar; operador decide sabendo (B3).
        ja_tem_item = False
        if gift_type == 'item':
            try:
                inv = json.loads(user['inventory'] or '[]')
            except (TypeError, ValueError):
                inv = []
            ja_tem_item = isinstance(inv, list) and item_id in inv

        quota_error = _daily_quota_error(conn, ctx, gift_type, amount)
        if quota_error:
            conn.rollback()
            return quota_error

        cur = conn.execute(
            """
            INSERT INTO player_gifts (recipient, gift_type, item_id, amount, message, sent_by, status, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """,
            (username, gift_type, item_id, amount, message, ctx['operator'], expires_at,
             _iso_str(_utc_now())),
        )
        gift_id = getattr(cur, 'lastrowid', None)
        payload = {
            'ok': True,
            'gift_id': gift_id,
            'recipient': username,
            'gift_type': gift_type,
            'item_id': item_id,
            'amount': amount,
            'expires_at': expires_at,
            'recipient_already_has_item': ja_tem_item,
        }
        _record_audit(
            conn, ctx['operator'], f'send_gift_{gift_type}', username,
            'pending', f'{gift_type}:{item_id or amount} (exp {expires_at})',
            message, ctx['ip'], idem_key,
        )
        _save_idempotency(conn, idem_key, endpoint, payload, 201, payload_hash)
        conn.commit()
    return jsonify(payload), 201


@admin_api_bp.route('/admin-api/gifts', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_gifts_list():
    """Lista presentes oficiais com paginacao no servidor, 200 com ok.
    Sem page/per_page devolve os 150 recentes (contrato antigo) + has_next.
    Acesso: painel assinado (HMAC), qualquer cargo valido da equipe ou dono."""
    _, err = _require_internal_api()
    if err:
        return err
    pag = _pagination(150, 150)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag
    now_str = _iso_str(_utc_now())
    with get_db() as conn:
        # Integracao 1 (B3): GET de lista NAO escreve mais. Antes a
        # varredura expirava em massa sem auditoria e qualquer cargo
        # (ate readonly) disparava a escrita so abrindo a tela. O
        # status vencido e derivado na resposta; quem grava 'expired'
        # e a caixa/claim do proprio jogador e o reenvio auditado.
        # per_page+1 linhas: has_next sem COUNT(*) na tabela inteira.
        rows = [_jsonable_row(r) for r in conn.execute(
            "SELECT id, recipient, gift_type, item_id, amount, sent_by, status, expires_at, created_at "
            "FROM player_gifts ORDER BY id DESC LIMIT ? OFFSET ?",
            (per_page + 1, offset)).fetchall()]
    for row in rows:
        if str(row.get('status') or '').strip() == 'pending' \
                and row.get('expires_at') \
                and str(row['expires_at']) < now_str:
            row['status'] = 'expired'
    has_next = len(rows) > per_page
    return jsonify({'ok': True, 'gifts': rows[:per_page], 'page': page,
                    'per_page': per_page, 'has_next': has_next})


@admin_api_bp.route('/admin-api/gifts/<int:gift_id>/resend', methods=['POST'])
@_admin_rate_limit(60)
def admin_api_resend_gift(gift_id: int):
    """Reenvia presente expirado reabrindo a validade, 200 com ok.
    Acesso: painel assinado (HMAC), cargos owner, admin ou support, com tetos por cargo."""
    if gift_id > 9223372036854775807:
        return jsonify({'error': 'Presente não encontrado.'}), 404
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, set()):
        return jsonify({'error': 'Dados inválidos.'}), 400
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:resend:{gift_id}"
    new_expires_at = _iso_str(_utc_now() + datetime.timedelta(days=_DEFAULT_GIFT_DAYS))
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'admin_resend_gift:{gift_id}', f"admin_gift_op:{ctx['operator']}",
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        gift = conn.execute("SELECT id, recipient, gift_type, item_id, amount, status, expires_at FROM player_gifts WHERE id = ?", (gift_id,)).fetchone()
        if not gift:
            conn.rollback()
            return jsonify({'error': 'Presente não encontrado.'}), 404
        # Pendente vencido mas nao varrido conta como expirado (B1):
        # a varredura so roda no GET da lista/caixa.
        if (str(gift['status'] or '').strip() == 'pending'
                and gift['expires_at']
                and str(gift['expires_at']) < _iso_str(_utc_now())):
            conn.execute(
                "UPDATE player_gifts SET status = 'expired' WHERE id = ? "
                "AND CAST(status AS TEXT) = 'pending'", (gift_id,))
            gift = conn.execute(
                "SELECT id, recipient, gift_type, item_id, amount, status, expires_at FROM player_gifts WHERE id = ?",
                (gift_id,)).fetchone()
        if str(gift['status'] or '').strip() != 'expired':
            conn.rollback()
            return jsonify({'error': 'Apenas presentes expirados podem ser reenviados.'}), 409
        # Juiz 2 (8): reenvio p/ quem virou crianca e barrado igual
        # ao envio novo.
        _recipient = conn.execute(
            "SELECT age_band, account_kind FROM users WHERE "
            "CAST(username AS TEXT) = ?",
            (_as_text(gift['recipient']),)).fetchone()
        if _recipient and (
                _as_text(_recipient['account_kind']) == 'child'
                or _as_text(_recipient['age_band']) == 'under_13'):
            conn.rollback()
            return jsonify({'error': 'Conta de criança não recebe presente oficial.'}), 403
        role = ctx['role']
        gtype = str(gift['gift_type'] or 'camarcoins')
        amt = _safe_int(gift['amount'], 0)
        iid = str(gift['item_id'] or '')
        # Linha antiga/corrompida nao reabre fora dos tetos de envio:
        # amount gigante gravado direto no banco nao vira presente.
        if (gtype not in ('camarcoins', 'pentacoins', 'item') or amt < 1
                or (gtype == 'camarcoins' and amt > 1_000_000)
                or (gtype == 'pentacoins' and amt > 100_000)
                or (gtype == 'item' and (amt != 1
                    or (iid not in SHOP_ITEMS and iid not in PENTACOIN_ITEMS and iid not in MISSION_ITEMS)))):
            conn.rollback()
            return jsonify({'error': 'Presente inválido.'}), 409
        if role == 'support' and (gtype != 'camarcoins' or amt > _SUPPORT_MAX_CAMARCOINS):
            conn.rollback()
            return jsonify({'error': 'Cargo Suporte não tem permissão para reenviar este presente.'}), 403
        if role == 'admin':
            if (gtype == 'camarcoins' and amt > _ADMIN_MAX_CAMARCOINS) or (gtype == 'pentacoins' and amt > _ADMIN_MAX_PENTACOINS) or (gtype == 'item' and (iid in PENTACOIN_ITEMS or iid in MISSION_ITEMS)):
                conn.rollback()
                return jsonify({'error': 'Reenvio deste presente exige aprovação do Dono.'}), 403
        # Reenvio conta contra o teto de HOJE junto com os outros presentes
        # do dia (ele mesmo excluido: mesma concessao nao conta duas vezes).
        # Antes o reenvio ignorava o teto diario por completo.
        quota_error = _daily_quota_error(
            conn, ctx, gtype, 1 if gtype == 'item' else amt,
            exclude_gift_id=gift_id)
        if quota_error:
            conn.rollback()
            return quota_error
        resent = conn.execute(
            "UPDATE player_gifts SET status = 'pending', expires_at = ?, "
            "resent_by = ?, resent_at = ? "
            "WHERE id = ? AND CAST(status AS TEXT) = 'expired'",
            (new_expires_at, ctx['operator'], _iso_str(_utc_now()), gift_id),
        )
        if resent.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Apenas presentes expirados podem ser reenviados.'}), 409
        payload = {'ok': True, 'gift_id': gift_id, 'status': 'pending',
                   'expires_at': new_expires_at}
        _record_audit(
            conn, ctx['operator'], 'resend_gift', str(gift['recipient']),
            'expired', f'pending (exp {new_expires_at})', f'Reenvio do presente #{gift_id}', ctx['ip'], idem_key,
        )
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/gifts/<int:gift_id>/cancel', methods=['POST'])
@_admin_rate_limit(60)
def admin_api_cancel_gift(gift_id: int):
    """Cancela presente ainda pendente sem devolver cota diaria, 200 com ok.
    Acesso: painel assinado (HMAC), cargos owner ou admin."""
    if gift_id > 9223372036854775807:
        return jsonify({'error': 'Presente não encontrado.'}), 404
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, set()):
        return jsonify({'error': 'Dados inválidos.'}), 400
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:cancel:{gift_id}"
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'admin_resend_gift:{gift_id}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        gift = conn.execute("SELECT id, recipient, gift_type, item_id, amount, status, expires_at FROM player_gifts WHERE id = ?", (gift_id,)).fetchone()
        if not gift or str(gift['status'] or '').strip() != 'pending':
            conn.rollback()
            return jsonify({'error': 'Presente não está mais pendente.'}), 409
        # Admin so cancela presente dentro do limite dele: cancelar
        # presente grande do dono exigia o dono (antes qualquer admin
        # cancelava qualquer valor).
        if ctx['role'] == 'admin':
            gtype = str(gift['gift_type'] or '')
            amt = _safe_int(gift['amount'], 0)
            iid = str(gift['item_id'] or '')
            if ((gtype == 'camarcoins' and amt > _ADMIN_MAX_CAMARCOINS)
                    or (gtype == 'pentacoins' and amt > _ADMIN_MAX_PENTACOINS)
                    or (gtype == 'item' and (iid in PENTACOIN_ITEMS or iid in MISSION_ITEMS))):
                conn.rollback()
                return jsonify({'error': 'Cancelar este presente exige aprovação do Dono.'}), 403
        res = conn.execute(
            "UPDATE player_gifts SET status = 'cancelled' WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (gift_id,),
        )
        if res.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Presente não está mais pendente.'}), 409
        payload = {'ok': True, 'gift_id': gift_id, 'status': 'cancelled'}
        _record_audit(conn, ctx['operator'], 'cancel_gift', str(gift['recipient']),
                      'pending', 'cancelled', f'Cancelamento do presente #{gift_id}',
                      ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/audit', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_audit():
    """Consulta a auditoria com filtro e paginacao no servidor, 200 com ok.
    Sem page/per_page devolve os 200 recentes (contrato antigo) + has_next.
    Acesso: painel assinado (HMAC), cargos owner, admin ou support (support ve so os proprios)."""
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    target = (request.args.get('target') or '').strip()
    operator_q = (request.args.get('operator') or '').strip()
    # Filtro vai como parametro LIKE: NUL/controle e erro no
    # PostgreSQL e padrao gigante e trabalho a toa no banco.
    if not (_query_text_ok(target, 80) and _query_text_ok(operator_q, 80)):
        return jsonify({'error': 'Dados inválidos.'}), 400
    pag = _pagination(200, 200)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag
    # Filtro no SQL, antes do LIMIT: buscar registro antigo nao pode
    # voltar vazio so porque ele saiu dos ultimos 200. Pagina profunda
    # com filtro substring ainda varre (LIKE '%x%' nao usa indice
    # comum); has_next via per_page+1 evita um segundo COUNT varrendo
    # a tabela de novo. Indice (operator, id DESC) cobre o support.
    clauses, params = [], []
    if ctx['role'] == 'support':
        clauses.append("CAST(operator_name AS TEXT) = ?")
        params.append(ctx['operator'])
    for column, value in (('target_user', target), ('operator_name', operator_q)):
        if value:
            clauses.append(f"LOWER(CAST({column} AS TEXT)) LIKE ? ESCAPE '\\'")
            params.append('%' + value.lower().replace('\\', '\\\\')
                          .replace('%', '\\%').replace('_', '\\_') + '%')
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''
    with get_db() as conn:
        rows = [_jsonable_row(r) for r in conn.execute(
            "SELECT id, operator_name, action, target_user, detail, before_val, "  # nosec B608
            "after_val, reason, ip_address, created_at FROM admin_audit_log"
            + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [per_page + 1, offset]).fetchall()]
    has_next = len(rows) > per_page
    return jsonify({'ok': True, 'logs': rows[:per_page], 'page': page,
                    'per_page': per_page, 'has_next': has_next})


@admin_api_bp.route('/admin-api/bugs', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_bugs():
    """Lista relatos de Reportar Bug com filtro e paginacao, 200 com ok.

    Acesso: painel assinado (HMAC), cargos owner, admin ou support
    (readonly fora: relato traz texto livre do jogador). Filtros:
    status (all/open/investigating/resolved/wontfix) e q/busca
    (jogador, titulo ou descricao), no SQL antes do LIMIT, como no
    legado. user_agent nao sai: dado do aparelho sem uso operacional.
    """
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    status_filter = (request.args.get('status') or 'all').strip().lower()
    busca = (request.args.get('q') or request.args.get('busca') or '').strip()
    if not (_query_text_ok(status_filter, 20) and _query_text_ok(busca, 100)):
        return jsonify({'error': 'Dados inválidos.'}), 400
    if status_filter != 'all' and status_filter not in _VALID_BUG_STATUSES:
        return jsonify({'error': 'Status inválido.'}), 400
    pag = _pagination(200, 200)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag
    clauses, params = [], []
    if status_filter != 'all':
        # Linha legada com status vazio/NULL conta como 'open', igual
        # ao contador open_bugs do overview e a lista do legado.
        # Beta 348 (QA-B2): TRIM dos dois lados, espelhando o
        # overview -- status legado ' open ' contava no contador mas
        # sumia do filtro "Abertos" (a serializacao ja fazia strip).
        clauses.append(
            "LOWER(TRIM(COALESCE(NULLIF(TRIM(CAST(status AS TEXT)), ''), "
            "'open'))) = ?")
        params.append(status_filter)
    if busca:
        # LIKE com escape: %/_ da busca sao texto, nao curinga.
        like = '%' + busca.lower().replace('\\', '\\\\').replace(
            '%', '\\%').replace('_', '\\_') + '%'
        clauses.append(
            "(LOWER(CAST(title AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(description AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(username AS TEXT)) LIKE ? ESCAPE '\\')")
        params.extend([like, like, like])
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, username, category, severity, title, description, "  # nosec B608
            "page_context, app_version, status, admin_notes, resolved_by, "
            "created_at, updated_at FROM bug_reports" + where +
            " ORDER BY id DESC LIMIT ? OFFSET ?",
            params + [per_page + 1, offset]).fetchall()
        total = _safe_int(conn.execute(
            "SELECT COUNT(*) AS c FROM bug_reports" + where,  # nosec B608
            params).fetchone()['c'])
    has_next = len(rows) > per_page
    bugs = [{
        'id': _safe_int(r['id']),
        'username': _as_text(r['username']),
        'category': (_as_text(r['category']) or 'bug').lower(),
        'severity': (_as_text(r['severity']) or 'medium').lower(),
        'title': _as_text(r['title']),
        'description': _as_text(r['description']),
        'page_context': _as_text(r['page_context']),
        'app_version': _as_text(r['app_version']),
        'status': (_as_text(r['status']).strip() or 'open').lower(),
        'admin_notes': _as_text(r['admin_notes']),
        'resolved_by': _as_text(r['resolved_by']),
        'created_at': _as_text(r['created_at']),
        'updated_at': _as_text(r['updated_at']),
    } for r in rows[:per_page]]
    return jsonify({'ok': True, 'bugs': bugs, 'total': total,
                    'page': page, 'per_page': per_page,
                    'has_next': has_next})


@admin_api_bp.route('/admin-api/bugs/<int:bug_id>/status', methods=['POST'])
@_admin_rate_limit(60)
def admin_api_bug_status(bug_id: int):
    """Atualiza status e notas de um relato, 200 com ok.

    Acesso: painel assinado (HMAC), cargos owner, admin ou support.
    Mesma validacao/auditoria do legado (admin.py), com o operador
    do ctx assinado e idempotencia: repetir a chamada nao duplica
    a auditoria nem reaplica nota velha por cima de triagem nova.
    """
    # Id fora do int64 nao existe: ligar no SQLite/Postgres era 500.
    if bug_id > 9223372036854775807:
        return jsonify({'error': 'Relatório não encontrado.'}), 404
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, {'status', 'admin_notes'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    new_status = (_strict_str(data.get('status'), 20) or '').lower()
    if new_status not in _VALID_BUG_STATUSES:
        return jsonify({'error': 'Status inválido.'}), 400
    # admin_notes ausente (ou null) preserva a nota atual; presente
    # precisa ser texto ate 1000, sem controle/bidi, com segredo
    # colado redigido antes de gravar (regra do legado).
    notes_present = 'admin_notes' in data and data.get('admin_notes') is not None
    admin_notes = None
    if notes_present:
        raw_notes = data.get('admin_notes')
        if not isinstance(raw_notes, str) or len(raw_notes.strip()) > 1000:
            return jsonify({'error': 'Notas devem ser texto de até 1000 caracteres.'}), 400
        admin_notes = raw_notes.replace('\r\n', '\n').replace('\r', '\n').strip()
        if not _clean_text(admin_notes):
            return jsonify({'error': 'Notas devem ser texto de até 1000 caracteres.'}), 400
        admin_notes = _redact_secrets(admin_notes)
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:bug_status:{bug_id}"
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'admin_bug:{bug_id}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        existing = conn.execute(
            'SELECT username, status, admin_notes FROM bug_reports WHERE id = ?',
            (bug_id,)).fetchone()
        if not existing:
            conn.rollback()
            return jsonify({'error': 'Relatório não encontrado.'}), 404
        if admin_notes is None:
            admin_notes = _as_text(existing['admin_notes'])
        resolved_by = ctx['operator'] if new_status in ('resolved', 'wontfix') else ''
        conn.execute(
            """
            UPDATE bug_reports
            SET status = ?, admin_notes = ?, resolved_by = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (new_status, admin_notes, resolved_by, bug_id),
        )
        # Auditoria na mesma transacao, no formato do legado (detail
        # com o numero do relato), com a chave de idempotencia.
        conn.execute(
            """
            INSERT INTO admin_audit_log (
                operator_name, action, target_user, detail,
                before_val, after_val, reason, ip_address, idempotency_key
            ) VALUES (?, 'bug_status', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _audit_text(ctx['operator'], 50),
                _audit_text(_as_text(existing['username']), 80),
                _audit_text(
                    f"bug #{bug_id}: {_as_text(existing['status'])} -> {new_status}",
                    500),
                _audit_text(_as_text(existing['status']), 300),
                _audit_text(new_status, 300),
                _audit_text(admin_notes, 300),
                _audit_text(ctx['ip'], 64),
                _audit_text(idem_key, 120),
            ),
        )
        payload = {'ok': True, 'id': bug_id, 'status': new_status,
                   'resolved_by': resolved_by, 'admin_notes': admin_notes}
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/online-tournaments', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_online_tournaments():
    """Torneios online recentes p/ o painel (Beta 352), 200 com ok.

    Acesso: painel assinado, owner/admin/support (readonly fora:
    nome do torneio e texto livre). Sem hash de convite nem dado
    privado: so o necessario p/ achar torneio abusivo.
    """
    _ctx, err = _require_internal_api(
        allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    status_filter = (request.args.get('status') or 'all').strip().lower()
    if status_filter not in ('all', 'aguardando', 'ativo', 'encerrado',
                             'cancelado', 'expirado'):
        return jsonify({'error': 'Status inválido.'}), 400
    where = ''
    params = []
    if status_filter != 'all':
        where = " WHERE CAST(t.status AS TEXT) = ?"
        params.append(status_filter)
    with get_db() as conn:
        rows = conn.execute(
            "SELECT t.id, t.owner, t.name, t.format, t.size, t.legs, "
            "t.time_control, t.rated, t.draw_mode, t.status, "
            "t.champion_username, t.created_at, t.finished_at, "
            "(SELECT COUNT(*) FROM online_tournament_players p "
            " WHERE p.tournament_id = t.id) AS player_count "
            "FROM online_tournaments t" + where +
            " ORDER BY t.id DESC LIMIT 100", params).fetchall()
    return jsonify({'ok': True, 'tournaments': [{
        'id': _safe_int(r['id']), 'owner': _as_text(r['owner']),
        'name': _as_text(r['name']), 'format': _as_text(r['format']),
        'size': _safe_int(r['size']), 'legs': _safe_int(r['legs'], 1),
        'time_control': _as_text(r['time_control']),
        'rated': bool(_safe_int(r['rated'], 0)),
        'draw_mode': _as_text(r['draw_mode']),
        'status': _as_text(r['status']),
        'champion_username': _as_text(r['champion_username']),
        'player_count': _safe_int(r['player_count'], 0),
        'created_at': _as_text(r['created_at']),
        'finished_at': _as_text(r['finished_at']),
    } for r in rows]})


@admin_api_bp.route(
    '/admin-api/online-tournaments/<int:tournament_id>/close',
    methods=['POST'])
@_admin_rate_limit(60)
def admin_api_online_tournament_close(tournament_id: int):
    """Encerra torneio online abusivo, 200 com ok (Beta 352).

    Acesso: painel assinado, owner/admin. Confrontos abertos fecham
    sem resultado e o convite morre; partida em andamento segue
    como partida comum (rating dela e o de sempre) e nao avanca
    mais o torneio. Auditoria + idempotencia como o resto.
    """
    if tournament_id > 9223372036854775807:
        return jsonify({'error': 'Torneio não encontrado.'}), 404
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, {'reason'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    reason = _strict_str(data.get('reason') or '', 300) or ''
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:online_tournament_close:{tournament_id}"
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'online-tournament:{tournament_id}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(
            conn, idem_key, endpoint, _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        existing = conn.execute(
            'SELECT owner, name, status FROM online_tournaments '
            'WHERE id = ?', (tournament_id,)).fetchone()
        if not existing:
            conn.rollback()
            return jsonify({'error': 'Torneio não encontrado.'}), 404
        from core.online_tournament import cancel_tournament
        closed = cancel_tournament(conn, tournament_id)
        conn.execute(
            """
            INSERT INTO admin_audit_log (
                operator_name, action, target_user, detail,
                before_val, after_val, reason, ip_address,
                idempotency_key
            ) VALUES (?, 'online_tournament_close', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                _audit_text(ctx['operator'], 50),
                _audit_text(_as_text(existing['owner']), 80),
                _audit_text(
                    f"torneio online #{tournament_id} "
                    f"({_as_text(existing['name'])})", 500),
                _audit_text(_as_text(existing['status']), 300),
                _audit_text('cancelado' if closed else
                            _as_text(existing['status']), 300),
                _audit_text(_redact_secrets(reason), 300),
                _audit_text(ctx['ip'], 64),
                _audit_text(idem_key, 120),
            ),
        )
        payload = {'ok': True, 'id': tournament_id, 'closed': closed,
                   'status': 'cancelado' if closed else
                   _as_text(existing['status'])}
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/auth/verify', methods=['POST'])
@_admin_rate_limit(30, identity=False)
def admin_api_auth_verify():
    """Login de funcionario: confere senha e 2FA e devolve cargo, limite e cred_version, 200 com ok.
    Acesso: painel assinado (HMAC) sem sessao; o funcionario prova senha e codigo 2FA."""
    # Login de funcionario: a assinatura prova que quem chama e o painel;
    # senha + 2FA provam quem e o funcionario. Erro sempre generico para
    # nao revelar se o usuario existe, esta desativado ou sem 2FA.
    signed, err = _authenticate(identity=False)
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, {'username', 'password', 'totp'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    uname = _strict_str(data.get('username'), 50)
    password = data.get('password')
    totp = data.get('totp')
    generic = (jsonify({'error': 'Operador, senha ou código 2FA inválidos.'}), 401)
    if (not uname or data.get('username') != uname
            or not isinstance(password, str) or not password
            or len(password) > 200 or not _clean_text(password)):
        return generic
    def _login_failed():
        # Integracao 1 (B6): falha de login da equipe tambem audita
        # (operador tentado + IP, NUNCA senha/codigo): antes so o
        # sucesso gravava, e martelada de senha/2FA nao deixava
        # rastro. Resposta segue o 401 generico; auditoria que falha
        # nao vira 500 nem muda a resposta (nao enumera a equipe).
        try:
            with get_db() as audit_conn:
                _record_audit(audit_conn, uname, 'team_login_failed',
                              uname, '', 'login recusado',
                              'Falha de login da equipe', signed['ip'], '')
                audit_conn.commit()
        except Exception:
            pass
        return generic

    if signed['operator'].casefold() != uname.casefold():
        # A chamada assinada tem que ser em nome de quem esta logando
        # (caixa nao importa: criacao ja barra gemeo de caixa, L7).
        return _login_failed()
    # Fase 1 (sem trava e sem segurar conexao): le a linha, fecha a
    # conexao e paga o scrypt. Antes o hash rodava DENTRO da transacao:
    # no SQLite isso segurava a trava de escrita do banco inteiro por
    # ~0,25s por tentativa e rajada simultanea estourava o busy_timeout
    # como 500; no PostgreSQL segurava trava+conexao do pool a toa.
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role, totp_secret, totp_enabled, "
            "is_active, daily_gift_limit, totp_last_counter, cred_version FROM admin_users "
            "WHERE LOWER(CAST(username AS TEXT)) = ?", (uname.casefold(),)).fetchone()
        snapshot = dict(row) if row else None
    try:
        if not snapshot or str(snapshot['is_active']).strip() != '1':
            _password_ok(None, password)  # dummy: mesmo custo, sem enumerar
            return _login_failed()
        password_ok = _password_ok(str(snapshot['password_hash'] or ''), password)
    except PasswordHashBusy:
        # Semaforo de scrypt saturado: 429, nunca hash sem teto nem 500.
        response = jsonify({'error': 'Muitas requisições em curto intervalo. Aguarde alguns instantes.'})
        response.headers['Retry-After'] = '2'
        return response, 429
    # Integracao 1 (B6): cargo fora da lista no banco nao "loga" --
    # antes devolvia 200 com role='superuser' e so o painel/_authenticate
    # barravam depois (quebra de contrato). Mesmo 401 generico.
    role = str(snapshot['role'] or '').strip().lower()
    if not password_ok or str(snapshot['totp_enabled']).strip() != '1' \
            or role not in _VALID_ROLES:
        return _login_failed()
    counter = _totp_counter(str(snapshot['totp_secret'] or ''), totp)
    if counter is None:
        return _login_failed()
    # Fase 2 (sob trava): rele e exige a MESMA credencial conferida na
    # fase 1. Troca de senha/2FA, desativacao ou mudanca de cargo entre
    # as fases invalida a tentativa; o contador TOTP e consumido por
    # CAS, entao o mesmo codigo simultaneo passa uma vez so.
    canonico = str(snapshot['username'])
    with get_db() as conn:
        _begin(conn, f'admin_team:{uname.casefold()}', f'admin_totp:{canonico}')
        row = conn.execute(
            "SELECT id, username, password_hash, role, totp_secret, totp_enabled, "
            "is_active, daily_gift_limit, totp_last_counter, cred_version FROM admin_users "
            "WHERE LOWER(CAST(username AS TEXT)) = ?", (uname.casefold(),)).fetchone()
        if (not row or str(row['is_active']).strip() != '1'
                or str(row['password_hash'] or '') != str(snapshot['password_hash'] or '')
                or str(row['totp_secret'] or '') != str(snapshot['totp_secret'] or '')
                or str(row['totp_enabled']).strip() != '1'
                or str(row['role']) != str(snapshot['role'])
                or _safe_int(row['cred_version'], 1) != _safe_int(snapshot['cred_version'], 1)
                or counter <= _safe_int(row['totp_last_counter'], -1)):
            conn.rollback()
            return _login_failed()  # credencial mudou no meio, ou codigo reusado
        updated = conn.execute(
            "UPDATE admin_users SET totp_last_counter = ?, "
            "last_login_at = CURRENT_TIMESTAMP WHERE id = ? AND totp_last_counter < ?",
            (counter, row['id'], counter))
        if updated.rowcount != 1:
            conn.rollback()
            return _login_failed()
        _record_audit(conn, str(row['username']), 'team_login', str(row['username']),
                      '', f"role={role}", 'Login no Capybara Admin',
                      signed['ip'], '')
        payload = {
            'ok': True,
            'username': str(row['username']),
            'role': role,
            'daily_gift_limit': _safe_int(row['daily_gift_limit'], 0),
            'cred_version': _safe_int(row['cred_version'], 1),
        }
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/auth/status', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_auth_status():
    """Reconferencia de cargo/acesso da sessao do painel, 200 com ok, cargo e cred_version atuais.
    Acesso: painel assinado (HMAC), qualquer cargo valido da equipe ou dono."""
    # O painel reconfere cargo/acesso de tempos em tempos: funcionario
    # rebaixado ou desativado perde a sessao, nao fica com a tela antiga.
    ctx, err = _require_internal_api()
    if err:
        return err
    cred_version = None
    if ctx.get('daily_gift_limit') is not None:
        with get_db() as conn:
            row = conn.execute(
                "SELECT cred_version FROM admin_users WHERE CAST(username AS TEXT) = ?",
                (ctx['operator'],)).fetchone()
            cred_version = _safe_int(row['cred_version'], 1) if row else None
    return jsonify({'ok': True, 'username': ctx['operator'], 'role': ctx['role'],
                    'daily_gift_limit': ctx['daily_gift_limit'],
                    'cred_version': cred_version})


@admin_api_bp.route('/admin-api/team/<username>/status', methods=['POST'])
@_admin_rate_limit(40)
def admin_api_team_status(username: str):
    """Ativa ou desativa funcionario e sobe a cred_version dele, 200 com ok.
    Acesso: painel assinado (HMAC), somente o dono verdadeiro (fora de admin_users)."""
    ctx, err = _require_internal_api(allowed_roles={'owner'})
    if err:
        return err
    if ctx.get('daily_gift_limit') is not None:
        return jsonify({'error': 'Gestão de equipe é só do Dono.'}), 403
    data = _json_object()
    # Tipo estrito: "false" (texto) ja ativou membro por engano.
    if data is None or _unknown_fields(data, {'is_active'}) \
            or not isinstance(data.get('is_active'), bool):
        return jsonify({'error': 'Dados inválidos.'}), 400
    if not _path_username_ok(username):
        return jsonify({'error': 'Membro não encontrado.'}), 404
    if username.casefold() == _owner_username().casefold():
        return jsonify({'error': 'Esse nome é o do Dono.'}), 400
    active = 1 if data['is_active'] else 0
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:team_status:{username}"
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}', f'admin_team:{username.casefold()}')
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        # Antes p/ auditoria (L10): sem ler a linha atual, nao da p/
        # reconstruir quem foi desativado/rebaixado de que estado.
        antes = conn.execute(
            "SELECT role, daily_gift_limit, is_active FROM admin_users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        res = conn.execute(
            "UPDATE admin_users SET is_active = ?, cred_version = cred_version + 1 "
            "WHERE CAST(username AS TEXT) = ?",
            (active, username),
        )
        if res.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Membro não encontrado.'}), 404
        payload = {'ok': True, 'username': username, 'is_active': bool(active)}
        before_val = (f"role={antes['role']}, limit={antes['daily_gift_limit']}, "
                      f"is_active={antes['is_active']}" if antes else '')
        _record_audit(conn, ctx['operator'], 'team_status', username, before_val, f'is_active={active}', 'Alteração de status da equipe', ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/team', methods=['GET', 'POST'])
@_admin_rate_limit(60)
def admin_api_team():
    """GET lista a equipe; POST cria ou reseta funcionario (senha/2FA novos), 200 com ok.
    Acesso: painel assinado (HMAC), somente o dono verdadeiro (fora de admin_users)."""
    ctx, err = _require_internal_api(allowed_roles={'owner'})
    if err:
        return err
    if ctx.get('daily_gift_limit') is not None:
        return jsonify({'error': 'Gestão de equipe é só do Dono.'}), 403
    if request.method == 'GET':
        with get_db() as conn:
            rows = [_jsonable_row(r) for r in conn.execute("SELECT id, username, role, totp_enabled, is_active, daily_gift_limit, created_at, last_login_at FROM admin_users ORDER BY id ASC").fetchall()]
        return jsonify({'ok': True, 'team': rows})

    data = _json_object()
    if data is None or _unknown_fields(
            data, {'username', 'role', 'password', 'daily_gift_limit'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    uname = _strict_str(data.get('username'), 50) or ''
    role = (_strict_str(data.get('role'), 20) or '').lower()
    password = data.get('password')
    daily_limit = _strict_int(data.get('daily_gift_limit'))
    if uname.casefold() == _owner_username().casefold():
        return jsonify({'error': 'Esse nome é o do Dono. Escolha outro.'}), 400
    # Nome exato (sem strip/truncar) e senha gravavel: surrogate na
    # senha derrubava a rota com 500 dentro do hash.
    if (data.get('username') != uname or not _USERNAME_RE.fullmatch(uname)
            or role not in _VALID_ROLES
            or not isinstance(password, str) or not _clean_text(password)
            or not _TEAM_PASSWORD_MIN <= len(password) <= 200
            or password.casefold() == uname.casefold()
            or password.casefold() in _COMMON_TEAM_PASSWORDS
            # Integracao 1 (B8): '<nome>123' e 'capybara1234' tambem
            # sao obvias, nao so a lista exata de comuns.
            or _predictable_team_password(uname, password)
            or daily_limit is None
            or not 0 <= daily_limit <= _DAILY_CAMAR_CAP.get(role, 0)):
        # Senha = proprio usuario ou obvia recusa; limite diario tem
        # teto por cargo (support 2.000, admin 25.000, co-dono 1M).
        return jsonify({'error': 'Informe usuário válido, cargo válido, senha '
                                 f'(>={_TEAM_PASSWORD_MIN} caracteres, diferente do '
                                 'usuário e não óbvia) e limite diário dentro '
                                 'do teto do cargo.'}), 400
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:team_upsert:{uname}"
    # Replay ja conhecido responde sem pagar scrypt; a conferencia que
    # vale e a de dentro da trava, logo abaixo.
    with get_db() as conn:
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            return cached
    # Hash FORA da trava/conexao (mesmo motivo do login): salvar equipe
    # nao pode segurar a trava de escrita durante o scrypt.
    try:
        pwd_hash = hash_password(password)
    except PasswordHashBusy:
        response = jsonify({'error': 'Muitas requisições em curto intervalo. Aguarde alguns instantes.'})
        response.headers['Retry-After'] = '2'
        return response, 429
    totp_secret = base64.b32encode(secrets.token_bytes(20)).decode('ascii')
    with get_db() as conn:
        # Idempotencia com trava: repetir o salvamento (resposta perdida,
        # duplo clique) NAO troca senha+2FA de novo nem reativa o membro.
        # A resposta guardada nao leva o segredo 2FA (nada de segredo
        # parado na tabela de idempotencia); se a primeira resposta se
        # perdeu, o dono salva de novo de proposito para gerar outra chave.
        # Integracao 1 (B1): trava global (BEGIN IMMEDIATE) igual a do
        # cadastro/display/Google: criar funcionario e registrar
        # jogador com o mesmo nick ao mesmo tempo nao nasce dos dois
        # lados (no PostgreSQL vira a mesma trava consultiva global).
        conn.execute("BEGIN IMMEDIATE")
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}', f'admin_team:{uname.casefold()}')
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        antes = conn.execute(
            "SELECT role, daily_gift_limit, is_active FROM admin_users "
            "WHERE CAST(username AS TEXT) = ?", (uname,)).fetchone()
        twin = conn.execute(
            "SELECT username FROM admin_users WHERE LOWER(CAST(username AS TEXT)) = ?",
            (uname.casefold(),)).fetchone()
        if twin and str(twin['username']) != uname:
            conn.rollback()
            return jsonify({'error': 'Já existe funcionário com esse nome '
                                     '(diferença só de maiúsculas).'}), 400
        if not antes:
            # Integracao 1 (B8): funcionario novo nao nasce com nome
            # reservado ('admin', 'capybara', ADMIN_USERS): confunde
            # auditoria/suporte e impersona o sistema. Reset de quem
            # ja existe com esse nome segue possivel (nao tranca o
            # dono fora da propria equipe antiga).
            if is_reserved_name(uname, ADMIN_USERS):
                conn.rollback()
                return jsonify({'error': 'Esse nome é reservado. Escolha outro.'}), 400
            # Integracao 1 (B1): funcionario novo nao nasce com nick
            # (ou display) de jogador existente -- senao aquele
            # jogador abriria o legado sem senha/2FA do painel.
            # Esqueleto confusavel: homoglifo tambem barra. Reset de
            # funcionario ja existente (par antigo) segue possivel.
            skeleton = confusable_skeleton(uname)
            for row in conn.execute(
                    "SELECT username, display_name FROM users"):
                if confusable_skeleton(_as_text(row['username'])) == skeleton \
                        or (_as_text(row['display_name']) and confusable_skeleton(
                            _as_text(row['display_name'])) == skeleton):
                    conn.rollback()
                    return jsonify({'error': 'Já existe jogador com esse nick. '
                                             'Escolha outro nome para o funcionário.'}), 400
        conn.execute(
            """
            INSERT INTO admin_users (username, password_hash, role, daily_gift_limit, is_active, totp_secret, totp_enabled, totp_last_counter, cred_version)
            VALUES (?, ?, ?, ?, 1, ?, 1, -1, 1)
            ON CONFLICT (username) DO UPDATE SET password_hash = excluded.password_hash, role = excluded.role, daily_gift_limit = excluded.daily_gift_limit, is_active = 1, totp_secret = excluded.totp_secret, totp_enabled = 1, totp_last_counter = -1, cred_version = admin_users.cred_version + 1
            """,
            (uname, pwd_hash, role, daily_limit, totp_secret),
        )
        before_val = (f"role={antes['role']}, limit={antes['daily_gift_limit']}, "
                      f"is_active={antes['is_active']}" if antes else 'novo')
        _record_audit(conn, ctx['operator'], 'team_upsert', uname, before_val, f'role={role}, limit={daily_limit}', 'Gestão de equipe', ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint,
                          {'ok': True, 'username': uname, 'role': role,
                           'idempotent_replay': True}, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify({'ok': True, 'username': uname, 'role': role, 'totp_secret': totp_secret})


# ---------------------------------------------------------------------------
# Moderacao (C): fila de denuncias, decisao e recursos p/ o painel.
# support tria p2 (sem snapshot child_safety/sexual, sem banir);
# admin decide/restringe/bane temporario; owner permanente e
# child_safety. Assinada/idempotente/auditada como o resto.
# ---------------------------------------------------------------------------

_MOD_TABLES = {'dm': 'messages', 'game_chat': 'game_chat',
               'club_chat': 'club_messages',
               'war_chat': 'club_war_messages', 'gift': 'gift_requests'}
_MOD_SENSITIVE = ('child_safety', 'sexual')


def _mod_report_payload(row, role, detail=False):
    sensitive = _as_text(row['category']) in _MOD_SENSITIVE
    # Juiz 2 (6): snapshot sensivel so do owner (admin/support nao).
    hide_snapshot = sensitive and role != 'owner'
    payload = {
        'id': _safe_int(row['id']),
        'protocol': _as_text(row['protocol']),
        'reporter': _as_text(row['reporter']),
        'reported_user': _as_text(row['reported_user']),
        'target_type': _as_text(row['target_type']),
        'target_id': _as_text(row['target_id']),
        'field': _as_text(row['field']),
        'category': _as_text(row['category']),
        'priority': _as_text(row['priority']),
        'status': _as_text(row['status']),
        'decision': _as_text(row['decision']),
        'decision_reason': ('' if hide_snapshot
                            else _as_text(row['decision_reason'])),
        'decided_by': _as_text(row['decided_by']),
        'due_at': _safe_int(row['due_at']),
        'created_at': _safe_int(row['created_at']),
        'decided_at': _safe_int(row['decided_at']),
        'overdue': _as_text(row['status']) in ('pending', 'triaged')
        and 0 < _safe_int(row['due_at']) < int(time.time()),
        'snapshot_hidden': hide_snapshot,
        # Juiz 2 (7): contrato unico jogo->painel.
        'reported_minor': bool(
            row['reported_minor']) if 'reported_minor' in row.keys()
        else False,
    }
    if detail:
        payload['detail'] = '' if hide_snapshot else _as_text(row['detail'])
        payload['snapshot'] = '' if hide_snapshot else _as_text(row['snapshot'])
        payload['context_snapshot'] = (
            '' if hide_snapshot else _as_text(row['context_snapshot']))
    return payload


@admin_api_bp.route('/admin-api/moderation/reports', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_moderation_reports():
    ctx, err = _require_internal_api(
        allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    status_filter = (request.args.get('status') or 'open').strip().lower()
    priority = (request.args.get('priority') or 'all').strip().lower()
    category = (request.args.get('category') or 'all').strip().lower()
    busca = (request.args.get('q') or '').strip()
    if status_filter not in ('open', 'pending', 'triaged', 'decided',
                             'dismissed', 'all'):
        return jsonify({'error': 'Status inválido.'}), 400
    if priority not in ('all', 'p0', 'p1', 'p2'):
        return jsonify({'error': 'Prioridade inválida.'}), 400
    if not _query_text_ok(category, 30) or not _query_text_ok(busca, 100):
        return jsonify({'error': 'Dados inválidos.'}), 400
    pag = _pagination(100, 200)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag
    clauses, params = [], []
    if status_filter == 'open':
        clauses.append("CAST(status AS TEXT) IN ('pending', 'triaged')")
    elif status_filter != 'all':
        clauses.append("CAST(status AS TEXT) = ?")
        params.append(status_filter)
    if priority != 'all':
        clauses.append("CAST(priority AS TEXT) = ?")
        params.append(priority)
    if category != 'all':
        clauses.append("CAST(category AS TEXT) = ?")
        params.append(category)
    if busca:
        like = '%' + busca.lower().replace('\\', '\\\\').replace(
            '%', '\\%').replace('_', '\\_') + '%'
        clauses.append(
            "(LOWER(CAST(protocol AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(reported_user AS TEXT)) LIKE ? ESCAPE '\\' "
            "OR LOWER(CAST(reporter AS TEXT)) LIKE ? ESCAPE '\\')")
        params.extend([like, like, like])
    where = (' WHERE ' + ' AND '.join(clauses)) if clauses else ''
    with get_db() as conn:
        rows = conn.execute(
            "SELECT *, EXISTS(SELECT 1 FROM users u WHERE "
            "CAST(u.username AS TEXT) = "
            "CAST(moderation_reports.reported_user AS TEXT) AND "
            "(CAST(u.age_band AS TEXT) IN ('under_13', '13_17') OR "
            "CAST(u.account_kind AS TEXT) = 'child')) "
            "AS reported_minor FROM moderation_reports" + where +
            " ORDER BY CASE CAST(priority AS TEXT) WHEN 'p0' THEN 0 "
            "WHEN 'p1' THEN 1 ELSE 2 END, due_at ASC, id ASC "
            "LIMIT ? OFFSET ?",
            params + [per_page + 1, offset]).fetchall()
        total = _safe_int(conn.execute(
            "SELECT COUNT(*) AS c FROM moderation_reports" + where,
            params).fetchone()['c'])
    return jsonify({
        'ok': True,
        'reports': [_mod_report_payload(r, ctx['role'])
                    for r in rows[:per_page]],
        'total': total, 'page': page, 'per_page': per_page,
        'has_next': len(rows) > per_page})


@admin_api_bp.route('/admin-api/moderation/reports/<int:report_id>',
                    methods=['GET'])
@_admin_rate_limit(240)
def admin_api_moderation_report_detail(report_id: int):
    ctx, err = _require_internal_api(
        allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM moderation_reports WHERE id = ?",
            (report_id,)).fetchone()
        if not row:
            return jsonify({'error': 'Denúncia não encontrada.'}), 404
        payload = _mod_report_payload(row, ctx['role'], detail=True)
        target = conn.execute(
            "SELECT username, age_band, account_kind, "
            "profile_visibility, kids_lock_enabled, is_banned FROM "
            "users WHERE CAST(username AS TEXT) = ?",
            (_as_text(row['reported_user']),)).fetchone()
        sanctions = conn.execute(
            "SELECT id, kind, reason, status, expires_at, created_at "
            "FROM moderation_sanctions WHERE "
            "CAST(username AS TEXT) = ? ORDER BY id DESC LIMIT 20",
            (_as_text(row['reported_user']),)).fetchall()
    payload['reported_minor'] = bool(target and (
        _as_text(target['age_band']) in ('under_13', '13_17')
        or _as_text(target['account_kind']) == 'child'))
    payload['reported'] = {
        'username': _as_text(row['reported_user']),
        'age_band': _as_text(target['age_band']) if target else '',
        'account_kind': _as_text(target['account_kind']) if target else '',
        'profile_visibility': (
            _as_text(target['profile_visibility']) if target else ''),
        'kids_lock_enabled': bool(
            target and str(target['kids_lock_enabled']).strip() == '1'),
        'is_banned': bool(
            target and str(target['is_banned']).strip() == '1'),
    }
    payload['sanctions'] = [{
        'id': _safe_int(s['id']), 'kind': _as_text(s['kind']),
        'reason': _as_text(s['reason']), 'status': _as_text(s['status']),
        'expires_at': _safe_int(s['expires_at']),
        'created_at': _safe_int(s['created_at'])} for s in sanctions]
    return jsonify({'ok': True, 'report': payload})


def _mod_clear_field(conn, report):
    target_type = _as_text(report['target_type'])
    field = _as_text(report['field'])
    if target_type == 'profile':
        columns = {'display_name': None, 'bio': 'bio',
                   'avatar': None, 'status': 'util_status_text',
                   'title': 'util_title_text', 'showcase': None}
        username = _as_text(report['target_id'])
        if field == 'display_name':
            conn.execute(
                "UPDATE users SET display_name = username, "
                "display_skeleton = NULL WHERE "
                "CAST(username AS TEXT) = ?", (username,))
        elif field == 'avatar':
            conn.execute(
                "UPDATE users SET avatar = '', avatar_hash = '0' "
                "WHERE CAST(username AS TEXT) = ?", (username,))
        elif field == 'showcase':
            conn.execute(
                "DELETE FROM user_showcase WHERE "
                "CAST(username AS TEXT) = ?", (username,))
        elif columns.get(field):
            conn.execute(
                f"UPDATE users SET {columns[field]} = '' WHERE "
                "CAST(username AS TEXT) = ?", (username,))
    elif target_type == 'club':
        allowed = {'description', 'announcement', 'slogan', 'rules',
                   'welcome_message', 'tag'}
        club_id = _safe_int(report['target_id'])
        if field == 'name':
            conn.execute(
                "UPDATE clubs SET name = ?, name_skeleton = NULL "
                "WHERE id = ?",
                (f'Clube {club_id}', club_id))
        elif field in allowed:
            conn.execute(
                f"UPDATE clubs SET {field} = '' WHERE id = ?",
                (club_id,))


@admin_api_bp.route(
    '/admin-api/moderation/reports/<int:report_id>/decide',
    methods=['POST'])
@_admin_rate_limit(60)
def admin_api_moderation_decide(report_id: int):
    ctx, err = _require_internal_api(
        allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(
            data, {'action', 'reason', 'restriction_kind',
                   'duration_hours'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    action = (_strict_str(data.get('action'), 20) or '').lower()
    reason = _strict_str(data.get('reason', ''), 500)
    restriction_kind = (
        _strict_str(data.get('restriction_kind', ''), 20) or '').lower()
    duration_hours = _strict_int(data.get('duration_hours', 0))
    if action not in ('triage', 'hide', 'remove', 'restore',
                      'clear_field', 'warn', 'restrict', 'ban',
                      'dismiss') or reason is None \
            or duration_hours is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    if reason and _contains_secret(reason):
        return jsonify({'error': 'O motivo parece conter senha/token.'}), 400
    if action == 'restrict' and (
            restriction_kind not in ('chat', 'dm', 'social')
            or duration_hours not in (24, 72, 168, 720, 2160)):
        return jsonify({'error': 'Restrição inválida.'}), 400
    if action == 'ban' and duration_hours not in _BAN_DURATIONS_HOURS:
        return jsonify({'error': 'Duração de banimento inválida.'}), 400
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:moderation_decide:{report_id}"
    now = int(time.time())
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'admin_moderation:{report_id}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        report = conn.execute(
            "SELECT * FROM moderation_reports WHERE id = ?",
            (report_id,)).fetchone()
        if not report:
            conn.rollback()
            return jsonify({'error': 'Denúncia não encontrada.'}), 404
        role = ctx['role']
        category = _as_text(report['category'])
        priority = _as_text(report['priority'])
        if category == 'child_safety' and role != 'owner':
            conn.rollback()
            return jsonify({'error': 'Segurança de criança é só do Dono.'}), 403
        if role == 'support' and not (
                priority == 'p2' and action in ('triage', 'dismiss')):
            conn.rollback()
            return jsonify({'error': 'Suporte só tria denúncias p2.'}), 403
        if action == 'ban' and duration_hours == 0 and role != 'owner':
            conn.rollback()
            return jsonify({'error': 'Banimento permanente é só do Dono.'}), 403
        # Juiz 2 (6): decidir so de pending/triaged (triage so de
        # pending); decidido/descartado responde 409 sem efeito.
        _status_now = _as_text(report['status'])
        if action == 'triage':
            if _status_now != 'pending':
                conn.rollback()
                return jsonify({'error': 'Denúncia já saiu da fila inicial.'}), 409
        elif _status_now not in ('pending', 'triaged'):
            conn.rollback()
            return jsonify({'error': 'Denúncia já decidida.'}), 409
        reported = _as_text(report['reported_user'])
        sanction_id = None
        if action == 'triage':
            conn.execute(
                "UPDATE moderation_reports SET status = 'triaged' "
                "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
                (report_id,))
            new_status = 'triaged'
        else:
            table = _MOD_TABLES.get(_as_text(report['target_type']))
            if action in ('hide', 'remove', 'restore') and table:
                state = {'hide': 'hidden', 'remove': 'removed',
                         'restore': ''}[action]
                conn.execute(
                    f"UPDATE {table} SET moderation_state = ? "
                    "WHERE id = ?",
                    (state, _safe_int(report['target_id'])))
            if action in ('hide', 'remove', 'clear_field') and \
                    _as_text(report['target_type']) in ('profile', 'club'):
                _mod_clear_field(conn, report)
            if action in ('warn', 'restrict', 'ban'):
                kind = {'warn': 'warning', 'restrict': restriction_kind,
                        'ban': 'ban'}[action]
                expires = (now + duration_hours * 3600
                           if duration_hours else 0)
                sanction_id = conn.execute(
                    "INSERT INTO moderation_sanctions (username, kind, "
                    "reason, report_id, created_by, status, expires_at, "
                    "created_at) VALUES (?, ?, ?, ?, ?, 'active', ?, ?)",
                    (reported, kind, reason, report_id, ctx['operator'],
                     expires, now)).lastrowid
            if action == 'ban':
                user = conn.execute(
                    "SELECT auth_version FROM users WHERE "
                    "CAST(username AS TEXT) = ?", (reported,)).fetchone()
                if user:
                    expires_text = (
                        _iso_str(_utc_now() + datetime.timedelta(
                            hours=duration_hours))
                        if duration_hours else '')
                    conn.execute(
                        "UPDATE player_bans SET is_active = 0, "
                        "unbanned_by = ?, unbanned_at = CURRENT_TIMESTAMP "
                        "WHERE CAST(username AS TEXT) = ? AND is_active = 1",
                        (f"reban:{ctx['operator']}", reported))
                    conn.execute(
                        "UPDATE users SET is_banned = 1, ban_reason = ?, "
                        "ban_expires_at = ?, auth_version = ? WHERE "
                        "CAST(username AS TEXT) = ?",
                        (reason, expires_text,
                         next_auth_version(user['auth_version']), reported))
                    conn.execute(
                        "DELETE FROM auth_sessions WHERE "
                        "CAST(username AS TEXT) = ?", (reported,))
                    conn.execute(
                        "DELETE FROM ranked_queue WHERE "
                        "CAST(username AS TEXT) = ? AND "
                        "CAST(status AS TEXT) = 'waiting'", (reported,))
                    conn.execute(
                        "INSERT INTO player_bans (username, reason, "
                        "banned_by, duration_hours, expires_at, is_active) "
                        "VALUES (?, ?, ?, ?, ?, 1)",
                        (reported, reason, ctx['operator'],
                         duration_hours, expires_text))
            new_status = 'dismissed' if action == 'dismiss' else 'decided'
            _decided = conn.execute(
                "UPDATE moderation_reports SET status = ?, decision = ?, "
                "decision_reason = ?, decided_by = ?, decided_at = ? "
                "WHERE id = ? AND CAST(status AS TEXT) IN "
                "('pending', 'triaged')",
                (new_status, action, reason, ctx['operator'], now,
                 report_id))
            if _decided.rowcount != 1:
                conn.rollback()
                return jsonify({'error': 'Denúncia já decidida.'}), 409
        payload = {'ok': True, 'id': report_id, 'status': new_status,
                   'action': action, 'sanction_id': sanction_id}
        _record_audit(
            conn, ctx['operator'], f'moderation_{action}', reported,
            _as_text(report['status']), new_status, reason,
            ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


@admin_api_bp.route('/admin-api/moderation/appeals', methods=['GET'])
@_admin_rate_limit(240)
def admin_api_moderation_appeals():
    ctx, err = _require_internal_api(
        allowed_roles={'owner', 'admin', 'support'})
    if err:
        return err
    status_filter = (request.args.get('status') or 'pending').strip().lower()
    if status_filter not in ('pending', 'upheld', 'revoked', 'all'):
        return jsonify({'error': 'Status inválido.'}), 400
    where = '' if status_filter == 'all' else \
        " WHERE CAST(a.status AS TEXT) = ?"
    params = [] if status_filter == 'all' else [status_filter]
    with get_db() as conn:
        rows = conn.execute(
            "SELECT a.*, s.kind AS sanction_kind, "
            "s.reason AS sanction_reason, s.expires_at AS sanction_expires "
            "FROM moderation_appeals a LEFT JOIN moderation_sanctions s "
            "ON s.id = a.sanction_id" + where +
            " ORDER BY a.id ASC LIMIT 200", params).fetchall()
    # Juiz 2 (6): support ve a fila sem o texto do recurso/motivos.
    _hide_reason = ctx['role'] == 'support'
    return jsonify({'ok': True, 'appeals': [{
        'id': _safe_int(r['id']),
        'sanction_id': r['sanction_id'],
        'report_id': r['report_id'],
        'username': _as_text(r['username']),
        'reason': '' if _hide_reason else _as_text(r['reason']),
        'status': _as_text(r['status']),
        'decision_reason': ('' if _hide_reason
                            else _as_text(r['decision_reason'])),
        'decided_by': _as_text(r['decided_by']),
        'created_at': _safe_int(r['created_at']),
        'sanction_kind': _as_text(r['sanction_kind']),
        'sanction_reason': ('' if _hide_reason
                            else _as_text(r['sanction_reason'])),
        'sanction_expires_at': _safe_int(r['sanction_expires']),
    } for r in rows]})


@admin_api_bp.route(
    '/admin-api/moderation/appeals/<int:appeal_id>/decide',
    methods=['POST'])
@_admin_rate_limit(60)
def admin_api_moderation_appeal_decide(appeal_id: int):
    ctx, err = _require_internal_api(allowed_roles={'owner', 'admin'})
    if err:
        return err
    data = _json_object()
    if data is None or _unknown_fields(data, {'decision', 'reason'}):
        return jsonify({'error': 'Dados inválidos.'}), 400
    decision = (_strict_str(data.get('decision'), 20) or '').lower()
    reason = _strict_str(data.get('reason', ''), 500)
    if decision not in ('uphold', 'revoke') or reason is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    idem_key = ctx['idem_key']
    endpoint = f"{ctx['operator']}:moderation_appeal:{appeal_id}"
    now = int(time.time())
    with get_db() as conn:
        _begin(conn, f'admin_idem:{endpoint}:{idem_key}',
               f'admin_moderation_appeal:{appeal_id}',
               f"admin_team:{ctx['operator'].casefold()}")
        cached = _check_idempotency(conn, idem_key, endpoint,
                                    _payload_hash(data))
        if cached:
            conn.rollback()
            return cached
        revoked = _revalidate_ctx(conn, ctx)
        if revoked:
            conn.rollback()
            return revoked
        appeal = conn.execute(
            "SELECT * FROM moderation_appeals WHERE id = ?",
            (appeal_id,)).fetchone()
        if not appeal:
            conn.rollback()
            return jsonify({'error': 'Recurso não encontrado.'}), 404
        if _as_text(appeal['status']) != 'pending':
            conn.rollback()
            return jsonify({'error': 'Recurso já decidido.'}), 409
        new_status = 'upheld' if decision == 'uphold' else 'revoked'
        conn.execute(
            "UPDATE moderation_appeals SET status = ?, decision = ?, "
            "decision_reason = ?, decided_by = ?, decided_at = ? "
            "WHERE id = ? AND CAST(status AS TEXT) = 'pending'",
            (new_status, decision, reason, ctx['operator'], now,
             appeal_id))
        if decision == 'revoke' and appeal['sanction_id']:
            sanction = conn.execute(
                "SELECT username, kind FROM moderation_sanctions "
                "WHERE id = ?", (appeal['sanction_id'],)).fetchone()
            conn.execute(
                "UPDATE moderation_sanctions SET status = 'revoked' "
                "WHERE id = ?", (appeal['sanction_id'],))
            if sanction and _as_text(sanction['kind']) == 'ban':
                username = _as_text(sanction['username'])
                other = conn.execute(
                    "SELECT 1 FROM moderation_sanctions WHERE "
                    "CAST(username AS TEXT) = ? AND "
                    "CAST(kind AS TEXT) = 'ban' AND "
                    "CAST(status AS TEXT) = 'active' AND id != ?",
                    (username, appeal['sanction_id'])).fetchone()
                if not other:
                    conn.execute(
                        "UPDATE users SET is_banned = 0, ban_reason = '', "
                        "ban_expires_at = '' WHERE "
                        "CAST(username AS TEXT) = ?", (username,))
                    conn.execute(
                        "UPDATE player_bans SET is_active = 0, "
                        "unbanned_by = ?, unbanned_at = CURRENT_TIMESTAMP "
                        "WHERE CAST(username AS TEXT) = ? AND is_active = 1",
                        (ctx['operator'], username))
        payload = {'ok': True, 'id': appeal_id, 'status': new_status}
        _record_audit(
            conn, ctx['operator'], f'moderation_appeal_{decision}',
            _as_text(appeal['username']), 'pending', new_status,
            reason, ctx['ip'], idem_key)
        _save_idempotency(conn, idem_key, endpoint, payload, 200,
                          _payload_hash(data))
        conn.commit()
    return jsonify(payload)


# ---------------------------------------------------------------------------
# Endpoints dos jogadores no jogo: Caixa de Presentes oficial (player_gifts)
# ---------------------------------------------------------------------------

@admin_api_bp.route('/player-gifts', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def player_gifts_list():
    """Caixa de Presentes do jogador: pendentes dele, paginados, 200 com ok.
    Sem page/per_page devolve os 200 mais recentes + has_next (antes
    vinha a caixa inteira: presente acumulado virava resposta gigante).
    Acesso: jogador logado na sessao do jogo (somente os proprios presentes)."""
    username = session.get('username')
    if not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
    pag = _pagination(200, 200)
    if pag is None:
        return jsonify({'error': 'Dados inválidos.'}), 400
    page, per_page, offset = pag
    now_str = _iso_str(_utc_now())
    with get_db() as conn:
        conn.execute(
            "UPDATE player_gifts SET status = 'expired' WHERE CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending' AND CAST(expires_at AS TEXT) != '' AND CAST(expires_at AS TEXT) < ?",
            (username, now_str),
        )
        conn.commit()
        rows = [
            dict(r) for r in conn.execute(
                "SELECT id, gift_type, item_id, amount, message, sent_by, expires_at, created_at FROM player_gifts WHERE CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending' ORDER BY id DESC LIMIT ? OFFSET ?",
                (username, per_page + 1, offset),
            ).fetchall()
        ]
    has_next = len(rows) > per_page
    return jsonify({'ok': True, 'gifts': rows[:per_page], 'page': page,
                    'per_page': per_page, 'has_next': has_next})


@admin_api_bp.route('/player-gifts/<int:gift_id>/claim', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def player_gifts_claim(gift_id: int):
    """Resgata um presente pendente creditando moeda ou item uma unica vez, 200 com ok.
    Acesso: jogador logado na sessao do jogo (somente presente dele)."""
    if gift_id > 9223372036854775807:
        return jsonify({'error': 'Presente não encontrado.'}), 404
    username = session.get('username')
    if not username:
        return jsonify({'error': 'Entre na sua conta para continuar.'}), 401
    now_str = _iso_str(_utc_now())

    with get_db() as conn:
        begin_scoped_transaction(conn, f'claim_player_gift:{username}')
        gift = conn.execute(
            "SELECT id, recipient, gift_type, item_id, amount, expires_at, status FROM player_gifts WHERE id = ? AND CAST(recipient AS TEXT) = ?",
            (gift_id, username),
        ).fetchone()
        if not gift:
            conn.rollback()
            return jsonify({'error': 'Presente não encontrado.'}), 404
        if str(gift['status']) == 'expired':
            # 410 igual ao claim direto, mesmo se a varredura da lista
            # expirou antes (funcao API B7: ordem nao muda o status).
            conn.rollback()
            return jsonify({'error': 'Este presente expirou.'}), 410
        if str(gift['status']) != 'pending':
            conn.rollback()
            return jsonify({'error': 'Este presente já foi resgatado ou encerrado.'}), 409
        if gift['expires_at'] and str(gift['expires_at']) < now_str:
            conn.execute("UPDATE player_gifts SET status = 'expired' WHERE id = ? AND CAST(status AS TEXT) = 'pending'", (gift_id,))
            conn.commit()
            return jsonify({'error': 'Este presente expirou.'}), 410

        # Linha fora dos tetos de envio (corrompida/manual) nao credita:
        # amount gigante estourava o saldo inteiro como 500 no resgate.
        gtype = str(gift['gift_type'])
        amount = _safe_int(gift['amount'], 0)
        item_id = str(gift['item_id'] or '')
        if (gtype not in ('camarcoins', 'pentacoins', 'item')
                or (gtype == 'camarcoins' and not 1 <= amount <= 1_000_000)
                or (gtype == 'pentacoins' and not 1 <= amount <= 100_000)
                # Item fora do catalogo nao entra no inventario: o
                # claim e a ultima trava (funcao jogadores M1).
                or (gtype == 'item' and (amount != 1 or not item_id
                    or len(item_id) > 80 or not _clean_text(item_id)
                    or (item_id not in SHOP_ITEMS
                        and item_id not in PENTACOIN_ITEMS
                        and item_id not in MISSION_ITEMS)))):
            conn.rollback()
            return jsonify({'error': 'Presente inválido. Fale com a administração.'}), 409

        if gtype == 'item':
            u0 = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?",
                              (username,)).fetchone()
            try:
                inv0 = json.loads(u0['inventory'] or '[]') if u0 else []
            except (TypeError, ValueError):
                inv0 = []
            if (item_id not in NON_INVENTORY_ITEMS
                    and isinstance(inv0, list)
                    and str(gift['item_id']) in inv0):
                conn.rollback()
                return jsonify({'error': 'Você já tem este item.'}), 409
            # Rodada 350: consumivel/temporario no teto nao resgata
            # (presente fica pendente, sem perder nem duplicar).
            if (item_id in NON_INVENTORY_ITEMS
                    and not can_grant(conn, username, item_id)):
                conn.rollback()
                return jsonify({'error': 'Você já tem o máximo deste item. Use o que tem e resgate depois.'}), 409
        # Reivindica atomicamente ANTES de creditar (clique duplo nunca duplica)
        claimed = conn.execute(
            "UPDATE player_gifts SET status = 'claimed', claimed_at = CURRENT_TIMESTAMP WHERE id = ? AND CAST(recipient AS TEXT) = ? AND CAST(status AS TEXT) = 'pending'",
            (gift_id, username),
        )
        if claimed.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Presente já resgatado.'}), 409

        # Beta 341 ciclo 2 (P2): CAST AS BIGINT (nao INTEGER) para a
        # soma nao estourar no meio da conta quando a coluna migrar, e
        # guarda atomica de teto int4 (ver _PG_INT4_MAX): o predicado
        # roda no mesmo UPDATE que credita, entao credito concorrente
        # nao fura a conferencia entre SELECT e UPDATE. rowcount 0 =
        # saldo cruzaria o teto (ou conta sumiu): rollback desfaz a
        # reivindicacao acima e o presente continua pendente, em vez
        # do 500 de overflow que so acontecia no PostgreSQL.
        creditado = None
        if gtype == 'camarcoins':
            creditado = conn.execute(
                "UPDATE users SET coins = COALESCE(CAST(coins AS BIGINT), 0) + ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(coins AS BIGINT), 0) <= ?",
                (amount, username, _PG_INT4_MAX - amount),
            )
        elif gtype == 'pentacoins':
            creditado = conn.execute(
                "UPDATE users SET pentacoins = COALESCE(CAST(pentacoins AS BIGINT), 0) + ? WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(pentacoins AS BIGINT), 0) <= ?",
                (amount, username, _PG_INT4_MAX - amount),
            )
        if creditado is not None and creditado.rowcount != 1:
            conn.rollback()
            return jsonify({'error': 'Saldo no limite máximo permitido. O presente continua pendente; fale com a administração.'}), 409
        if gtype == 'item' and item_id in NON_INVENTORY_ITEMS:
            # Rodada 350: concede carga/validade, nao inventario.
            if not grant_utility(conn, username, item_id):
                conn.rollback()
                return jsonify({'error': 'Você já tem o máximo deste item. Use o que tem e resgate depois.'}), 409
        elif gtype == 'item' and item_id:
            u = conn.execute("SELECT inventory FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
            try:
                parsed_inv = json.loads(u['inventory'] or '[]') if u else []
                if not isinstance(parsed_inv, list) or not all(
                        isinstance(x, str) for x in parsed_inv):
                    raise ValueError('inventario invalido')
                inv = set(parsed_inv)
            except (TypeError, ValueError):
                # Inventario corrompido nao pode ser apagado pelo resgate.
                conn.rollback()
                return jsonify({'error': 'Inventário inválido. Fale com a administração.'}), 409
            inv.add(item_id)
            conn.execute(
                "UPDATE users SET inventory = ? WHERE CAST(username AS TEXT) = ?",
                (json.dumps(sorted(inv)), username),
            )
        conn.commit()

    return jsonify({'ok': True, 'gift_id': gift_id, 'gift_type': gtype, 'amount': amount, 'item_id': item_id})
