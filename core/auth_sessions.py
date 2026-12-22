"""Sessões persistentes revogáveis (remember-me) do Capybara Chess Beta.

O cookie guarda apenas um token aleatório. No banco fica somente o SHA-256
dele, portanto um vazamento do banco não entrega cookies utilizáveis. A
sessão Flask continua existindo, mas este token permite restaurá-la depois
de reinício do servidor, troca da SECRET_KEY ou fechamento do navegador,
desde que o banco configurado seja persistente.
"""

from __future__ import annotations

import hashlib
import re
import secrets
import time
from datetime import datetime, timedelta, timezone

from core.config import COOKIE_SECURE, LEGACY_REMEMBER_COOKIE_NAME, PRIVACY_VERSION, REMEMBER_COOKIE_NAME, REMEMBER_LIFETIME_DAYS, SESSION_LIFETIME_DAYS, TERMS_VERSION  # Beta 144 (500#34)
from flask import g, jsonify, session

from core.db import begin_scoped_transaction, get_db, resolve_user_ban_status, sql_placeholders
from core.security import get_csrf_token
from core.sanitize import safe_int as _safe_int, as_text as _as_text  # Beta 95: helpers únicos

_MAX_SESSIONS_PER_USER = 12
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32,128}$")
_SESSION_FAMILY_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")  # Beta 150: usado ja na deteccao de reuso



def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _stamp(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def sane_auth_version(value) -> int:
    """Beta 121: auth_version saneada (>= 1) de qualquer dado gravado.

    'lixo', NULL, negativo ou gigante viram 1 — a MESMA leitura que a
    sessão faz ao nascer/conferir. Sem uma fonte única, quem revoga
    gravava COALESCE(auth_version, 1) + 1 cru: com 'lixo' o SQLite
    devolvia 1 ('lixo' + 1 = 1) e com gigante devolvia gigante + 1,
    ou seja, a versão saneada da sessão (1) continuava casando e a
    revogação (sair de todos, troca de senha, reset) não derrubava
    sessão Flask nenhuma."""
    return max(1, _safe_int(value, 1))


def next_auth_version(value) -> int:
    """Versão a gravar numa revogação: saneada + 1, calculada em Python.

    Difere de qualquer sessão viva (que guarda a saneada) mesmo com a
    coluna corrompida, e o valor gravado volta a ser um inteiro limpo."""
    return sane_auth_version(value) + 1


def _device_label(user_agent) -> str:
    """Beta 149 (500#29): rotulo grosseiro do aparelho a partir do
    User-Agent (sistema + navegador). O UA cru nunca e gravado: ele
    e fingerprint detalhado e nao ajuda o dono mais que o rotulo.
    UA ausente/lixo vira rotulo vazio (a lista mostra generico)."""
    ua = user_agent if isinstance(user_agent, str) else ""
    ua = ua[:512]
    if "iPhone" in ua or "iPad" in ua or "iPod" in ua:
        system = "iPhone/iPad"
    elif "Android" in ua:
        system = "Android"
    elif "Windows" in ua:
        system = "Windows"
    elif "Macintosh" in ua or "Mac OS" in ua:
        system = "macOS"
    elif "Linux" in ua:
        system = "Linux"
    else:
        system = ""
    # Ordem importa: Edge/Opera/Samsung se anunciam tambem como Chrome,
    # e Chrome se anuncia tambem como Safari.
    if "Edg/" in ua or "Edge/" in ua:
        browser = "Edge"
    elif "OPR/" in ua or "Opera" in ua:
        browser = "Opera"
    elif "SamsungBrowser" in ua:
        browser = "Samsung Internet"
    elif "Firefox/" in ua or "FxiOS" in ua:
        browser = "Firefox"
    elif "CriOS" in ua or "Chrome/" in ua or "Chromium" in ua:
        browser = "Chrome"
    elif "Safari/" in ua:
        browser = "Safari"
    else:
        browser = ""
    return " · ".join(part for part in (system, browser) if part)


def _ip_hint(remote_addr) -> str:
    """Beta 149 (500#29): IP mascarado p/ o dono reconhecer a rede
    sem gravar o endereco exato (IPv4 mantem os 3 primeiros octetos,
    IPv6 os 3 primeiros grupos). Valor fora do formato vira vazio:
    remote_addr e do servidor, mas nao se confia nem nele."""
    ip = remote_addr.strip() if isinstance(remote_addr, str) else ""
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip):
        parts = ip.split(".")
        if all(int(part) <= 255 for part in parts):
            return ".".join(parts[:3]) + ".x"
        return ""
    if ":" in ip and re.fullmatch(r"[0-9A-Fa-f:]+", ip) and len(ip) <= 45:
        groups = [g for g in ip.split(":") if g]
        if groups:
            return ":".join(groups[:3]) + ":x"
    return ""


def _request_device() -> tuple[str, str]:
    """(rotulo, IP mascarado) da requisicao atual, ou vazios fora de
    contexto de requisicao (testes/scripts chamam a emissao direto)."""
    try:
        from flask import has_request_context, request
        if not has_request_context():
            return "", ""
        return (_device_label(request.headers.get("User-Agent", "")),
                _ip_hint(request.remote_addr or ""))
    except Exception:
        return "", ""


def issue_remember_token(username: str, family_id: str | None = None) -> str:
    """Cria um token novo para o usuário e limita sessões antigas acumuladas."""
    token = secrets.token_urlsafe(32)
    now = _now()
    expires = now + timedelta(days=REMEMBER_LIFETIME_DAYS)  # Beta 144 (500#34)
    with get_db() as conn:
        # Beta 120: emissões concorrentes do mesmo usuário serializam na
        # trava de escopo — sem ela, no PostgreSQL duas emissões liam a
        # mesma lista e a poda de uma apagava o token recém-emitido da
        # outra (deslogando quem acabou de entrar).
        begin_scoped_transaction(conn, f"remember:{username}")
        # Beta 112 (#213): expirados só DESTE usuário (índice username+
        # expires_at). Antes todo login apagava os expirados de todo
        # mundo — escrita global serializando logins simultâneos. Token
        # expirado de quem não volta fica até o próximo login dele
        # (teto de 12 por usuário limita o acúmulo) e nunca autentica,
        # pois a leitura exige expires_at > agora.
        # Beta 116 (S1): CAST casa username/expires_at em BLOB e data
        # ilegível ('zzz') também é podada — sem CAST ela vencia a
        # comparação de texto e nunca saía nem expirava.
        conn.execute(
            "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
            "AND (datetime(CAST(expires_at AS TEXT)) IS NULL "
            "OR CAST(expires_at AS TEXT) <= ?)",
            (username, _stamp(now)))
        conn.execute(
            """
            INSERT INTO auth_sessions (token_hash, username, created_at, expires_at, last_used_at, family_id, device_label, ip_hint)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            # Beta 139 (500#35): login novo = familia nova; rotacao
            # herda a familia do token apresentado.
            # Beta 149 (500#29): rotulo/IP mascarado da emissao atual;
            # na rotacao a linha nova atualiza o rotulo do aparelho.
            (_hash(token), username, _stamp(now), _stamp(expires), _stamp(now),
             family_id if isinstance(family_id, str) and family_id else secrets.token_hex(16),
             *_request_device()),
        )
        rows = conn.execute(
            """
            SELECT token_hash, created_at FROM auth_sessions
            WHERE CAST(username AS TEXT) = ?
            ORDER BY CAST(created_at AS TEXT) DESC, CAST(token_hash AS TEXT) DESC
            """,
            (username,),
        ).fetchall()
        # Beta 80: created_at tem resolução de 1 segundo — com 12+ sessões
        # no mesmo segundo, o token recém-emitido podia cair no corte da
        # poda e morrer na hora, deslogando quem acabou de entrar. O token
        # novo nunca é podado pela própria emissão.
        new_hash = _hash(token)
        # Beta 111 (#212): o teto é 12 DE VERDADE — antes, pular o
        # token novo no corte mantinha 13 sessões. Mantém o novo +
        # as 11 mais recentes das outras; apaga o resto.
        # Beta 120: graça de 60 s — token criado há menos de 60 s nunca
        # é podado (login/restauração concorrente em outra aba/aparelho
        # não morre na poda alheia). Numa rajada de logins o total pode
        # passar de 12 por até 60 s; a próxima emissão depois da graça
        # volta ao teto. created_at ilegível não ganha graça (podável).
        def _is_young(row) -> bool:
            try:
                created = datetime.strptime(
                    _as_text(row["created_at"]).strip(), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                return False
            age = (now - created).total_seconds()
            return -60 <= age < 60  # relógio levemente adiantado também protege
        keep = {new_hash}
        keep.update(_as_text(row["token_hash"]) for row in rows if _is_young(row))
        for row in rows:
            if len(keep) >= _MAX_SESSIONS_PER_USER:
                break
            keep.add(_as_text(row["token_hash"]))  # Beta 116 (S1): hash em BLOB decodifica
        # Beta 112 (#213): poda num DELETE só (antes era um por linha).
        excess = [_as_text(row["token_hash"]) for row in rows
                  if _as_text(row["token_hash"]) not in keep]
        # Em lotes: excedente legado gigante não estoura o limite de
        # variáveis ligadas do SQLite/PostgreSQL num IN só.
        for start in range(0, len(excess), 500):
            chunk = excess[start:start + 500]
            placeholders = sql_placeholders(len(chunk))
            conn.execute(
                f"DELETE FROM auth_sessions WHERE CAST(token_hash AS TEXT) IN ({placeholders})",
                tuple(chunk))
    return token


# Beta 150 (500#28): predecessor apresentado mais de 24 h depois da
# rotacao nao e aba suspensa/rede lenta — e reuso de token antigo
# (possivel roubo): a familia inteira do aparelho e revogada e o
# evento fica na trilha persistente. Dentro de 24 h, so alerta
# (token_reuse_suspected), sem deslogar o dono legitimo.
TOKEN_REUSE_FAMILY_REVOKE_SECONDS = 24 * 60 * 60


def authenticate_remember_token_with_version(token: str | None):
    """Beta 87 (C1): autentica e devolve (username, auth_version) lidos na
    MESMA query — a restauração usa essa versão como esperada, então uma
    revogação commitada entre autenticar e emitir o token novo é
    detectada na revalidação do establish (antes, a versão era relida
    DEPOIS da revogação e o token novo nascia válido)."""
    if not token or not _TOKEN_RE.fullmatch(token):
        return None
    now_dt = _now()
    now = _stamp(now_dt)
    with get_db() as conn:
        # Beta 110: CAST casa username gravado em BLOB dos dois lados.
        # Beta 116 (S1): expires_at NÃO é comparado em SQL — BLOB ou
        # texto lixo ('zzz') vencia a comparação lexicográfica e o
        # token autenticava para sempre. O prazo é parseado em Python
        # (fail-closed): ilegível, vencido ou além da vida útil máxima
        # de um token legítimo apaga a sessão e não autentica.
        row = conn.execute(
            """
            SELECT s.username, s.expires_at, s.rotated_at, s.family_id, u.auth_version
            FROM auth_sessions s
            JOIN users u ON CAST(u.username AS TEXT) = CAST(s.username AS TEXT)
            WHERE CAST(s.token_hash AS TEXT) = ?
            """,
            (_hash(token),),
        ).fetchone()
        expires = None
        if row:
            try:
                expires = datetime.strptime(
                    _as_text(row["expires_at"]).strip(), "%Y-%m-%d %H:%M:%S")
            except ValueError:
                expires = None
        if not row or expires is None or expires <= now_dt or \
                expires > now_dt + timedelta(days=REMEMBER_LIFETIME_DAYS + 1):  # Beta 144 (500#34)
            # Beta 150 (500#28): predecessor rotacionado apresentado
            # depois da graca = possivel reuso de token antigo.
            # Reuso recente (<=24 h da rotacao) pode ser aba suspensa:
            # so alerta persistente. Reuso antigo, rotated_at
            # corrompido/ilegivel ou no futuro alem da tolerancia de
            # relogio: fail-closed, revoga a familia inteira do
            # aparelho (o token atual roubado junto morre tambem).
            # Token vencido sem marca de rotacao nao revoga nada.
            _reuse_event = None
            _reuse_username = _as_text(row["username"]) if row else ""
            # Qualquer predecessor nesta ramificacao ja passou da
            # graca ou tem validade corrompida (na graca ele
            # autenticaria acima): a idade da rotacao decide.
            if row and row["rotated_at"]:
                try:
                    _rotated = datetime.strptime(
                        _as_text(row["rotated_at"]).strip(),
                        "%Y-%m-%d %H:%M:%S")
                    _age = (now_dt - _rotated).total_seconds()
                except ValueError:
                    _age = None  # ilegivel: nao prova reuso recente
                _family = _as_text(row["family_id"])
                if (_age is None or _age > TOKEN_REUSE_FAMILY_REVOKE_SECONDS
                        or _age < -300) and _reuse_username \
                        and _SESSION_FAMILY_RE.fullmatch(_family):
                    # Mesma trava de escopo da emissao: token novo da
                    # familia nao nasce no meio da revogacao (PG).
                    begin_scoped_transaction(
                        conn, f"remember:{_reuse_username}")
                    conn.execute(
                        "DELETE FROM auth_sessions "
                        "WHERE CAST(username AS TEXT) = ? "
                        "AND CAST(family_id AS TEXT) = ?",
                        (_reuse_username, _family))
                    _reuse_event = "token_reuse_family_revoked"
                else:
                    _reuse_event = "token_reuse_suspected"
                import logging
                logging.getLogger("capybara_auth").warning(
                    "Remember token predecessor reusado apos a graca "
                    "de rotacao (%s).", _reuse_event)
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(token_hash AS TEXT) = ?",
                (_hash(token),))
            if _reuse_event:
                # Na mesma transacao da revogacao (savepoint interno):
                # alerta e revogacao commitam juntos ou nenhum.
                from core.audit import record_security_event
                record_security_event(
                    _reuse_event, username=_reuse_username, conn=conn)
            return None
        conn.execute(
            "UPDATE auth_sessions SET last_used_at = ? WHERE CAST(token_hash AS TEXT) = ?",
            (now, _hash(token)),
        )
        return (_as_text(row["username"]), sane_auth_version(row["auth_version"]),
                _as_text(row["family_id"]) or None)  # Beta 139 (500#35)


def authenticate_remember_token(token: str | None) -> str | None:
    authenticated = authenticate_remember_token_with_version(token)
    return authenticated[0] if authenticated else None


def revoke_remember_token(token: str | None, expected_username: str | None = None) -> None:
    """Revoga o token apresentado. Beta 136: com expected_username,
    so apaga se o token for daquela conta — logout/sessao invalida
    com cookie remember de OUTRA conta (aparelho compartilhado,
    cookie plantado) nao derruba a sessao persistente da vitima.
    Sem expected_username (logout so-remember), revoga o token
    apresentado, que e a prova de posse de quem pede."""
    if not token or not _TOKEN_RE.fullmatch(token):
        return
    with get_db() as conn:
        if expected_username:
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(token_hash AS TEXT) = ? "
                "AND CAST(username AS TEXT) = ?",
                (_hash(token), expected_username))
        else:
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(token_hash AS TEXT) = ?",
                (_hash(token),))  # Beta 116 (S1): hash em BLOB também revoga


# Beta 67 (bug profundo): a rotação a cada restauração apagava o token antigo
# na hora. Duas requisições simultâneas com o mesmo cookie (página + poll ao
# reabrir o app, duas abas) faziam a segunda falhar na autenticação e ainda
# receber o clear do cookie — o jogador era deslogado sem clicar em sair.
# A rotação agora encurta a validade do token antigo para uma graça de 60 s:
# requisições concorrentes com ele ainda restauram (e recebem um token novo),
# mas ele morre sozinho logo. Logout e sessão inválida seguem revogando na
# hora (revoke_remember_token acima).
ROTATION_GRACE_SECONDS = 60


def rotate_remember_token(token: str | None) -> None:
    """Encurta a validade do token substituído para a graça da rotação."""
    if not token or not _TOKEN_RE.fullmatch(token):
        return
    now = _now()
    grace_until = _stamp(now + timedelta(seconds=ROTATION_GRACE_SECONDS))
    with get_db() as conn:
        # Beta 112 (#215): predecessor é MARCADO (rotated_at), não
        # inferido pela expiração — token normal vencendo em <=60 s
        # não é predecessor. Só encurta a validade (MIN escalar, que o
        # tradutor PostgreSQL vira LEAST); a marca entra sempre.
        conn.execute(
            """
            UPDATE auth_sessions
            SET expires_at = MIN(CAST(expires_at AS TEXT), ?), rotated_at = ?
            WHERE CAST(token_hash AS TEXT) = ?
            """,
            (grace_until, _stamp(now), _hash(token)),
        )


def revoke_rotated_predecessors(username: str, token: str | None = None) -> None:
    """Beta 87 (C2): no logout, apaga também os tokens predecessor em
    graça de rotação (60 s) do usuário — antes, o token antigo seguia
    restaurando a sessão por até 60 s DEPOIS do logout explícito.
    Beta 112 (#215): predecessor é quem tem rotated_at marcado na
    rotação; token normal prestes a vencer não cai mais neste DELETE.
    (Predecessor girado antes da Beta 112 não tem marca e morre sozinho
    em <=60 s — janela única de transição.)"""
    if not username:
        return
    with get_db() as conn:
        # Beta 139 (500#35): com token apresentado de familia conhecida,
        # so os predecessores DAQUELA familia (aparelho) caem — o
        # predecessor em graca de outro aparelho segue vivo. Sem
        # familia (legado pre-139, janela de 60 s), mantem o DELETE
        # por usuario restrito as linhas legadas sem familia.
        family = None
        if token and _TOKEN_RE.fullmatch(token):
            row = conn.execute(
                "SELECT family_id FROM auth_sessions "
                "WHERE CAST(token_hash AS TEXT) = ? AND CAST(username AS TEXT) = ?",
                (_hash(token), username)).fetchone()
            family = _as_text(row["family_id"]) if row else None
        if family:
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
                "AND rotated_at IS NOT NULL AND CAST(family_id AS TEXT) = ?",
                (username, family))
        else:
            # Sem token/familia identificavel (chamada legada): mantem
            # o contrato antigo por usuario. O logout real sempre
            # apresenta o token e cai no ramo escopado acima.
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
                "AND rotated_at IS NOT NULL",
                (username,))


def revoke_remember_token_and_predecessors(token: str | None) -> str | None:
    """Beta 120: logout só com o cookie remember (sem sessão Flask).

    Busca o dono pelo hash SEM estabelecer sessão, revoga o token
    apresentado e os predecessores em graça de rotação dele. Devolve o
    username dono (ou None se o token não existe/é inválido)."""
    if not token or not _TOKEN_RE.fullmatch(token):
        return None
    with get_db() as conn:
        row = conn.execute(
            "SELECT username, family_id FROM auth_sessions WHERE CAST(token_hash AS TEXT) = ?",
            (_hash(token),)).fetchone()
        if not row:
            return None
        username = _as_text(row["username"])
        family = _as_text(row["family_id"])  # Beta 139 (500#35)
        conn.execute(
            "DELETE FROM auth_sessions WHERE CAST(token_hash AS TEXT) = ?",
            (_hash(token),))
        if username and family:
            # Beta 142 (500#23): logout derruba a FAMILIA inteira do
            # aparelho (token atual, predecessores e o marcador da
            # sessao Flask) — token irmao de restauracao concorrente
            # nao sobrevive para restaurar depois do logout.
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
                "AND CAST(family_id AS TEXT) = ?",
                (username, family))
        elif username:
            # Token legado sem familia: janela de transicao de 60 s.
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
                "AND rotated_at IS NOT NULL",
                (username,))
        return username or None


def revoke_user_sessions(username: str) -> None:
    with get_db() as conn:
        # Beta 116 (S1): CAST alcança username gravado em BLOB.
        conn.execute(
            "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ?",
            (username,))


# Beta 149 (500#29): listar e revogar a sessao de UM aparelho.
# A unidade e a familia (um login e suas rotacoes); linha legada sem
# familia e uma sessao so. O cliente recebe um identificador opaco
# derivado (nunca token_hash nem family_id crus): revogar confere o
# identificador contra as linhas DA PROPRIA conta, entao identificador
# de outra conta e indistinguivel de inexistente (404 na rota).
def _session_handle(group_key: str) -> str:
    return hashlib.sha256(
        ("capy-session:" + group_key).encode("utf-8")).hexdigest()[:24]


def _session_groups(conn, username: str):
    """Grupos (aparelhos) vivos da conta, mais recente primeiro.

    Predecessor em graca de rotacao (rotated_at) nao vira item
    proprio: e o mesmo aparelho do token atual. Linha vencida ou com
    expires_at ilegivel nao lista (fail-closed, como a autenticacao).
    """
    now = _now()
    rows = conn.execute(
        """
        SELECT token_hash, family_id, created_at, expires_at,
               last_used_at, rotated_at, device_label, ip_hint
        FROM auth_sessions
        WHERE CAST(username AS TEXT) = ?
        ORDER BY CAST(last_used_at AS TEXT) DESC,
                 CAST(created_at AS TEXT) DESC,
                 CAST(token_hash AS TEXT) DESC
        """,
        (username,),
    ).fetchall()
    groups = {}
    for row in rows:
        try:
            expires = datetime.strptime(
                _as_text(row["expires_at"]).strip(), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if expires <= now or row["rotated_at"]:
            continue
        family = _as_text(row["family_id"])
        key = ("family:" + family) if family else (
            "legacy:" + _as_text(row["token_hash"]))
        group = groups.get(key)
        if group is None:
            # Primeira linha do grupo = a mais recente (ordem da
            # consulta): rotulo/IP dela sao os atuais do aparelho.
            group = groups[key] = {
                "key": key,
                "family": family,
                "token_hashes": set(),
                "created_at": _as_text(row["created_at"]),
                "last_used_at": _as_text(row["last_used_at"]),
                "expires_at": _as_text(row["expires_at"]),
                "device_label": _as_text(row["device_label"])[:64],
                "ip_hint": _as_text(row["ip_hint"])[:64],
            }
        group["token_hashes"].add(_as_text(row["token_hash"]))
        created = _as_text(row["created_at"])
        if created and (not group["created_at"]
                        or created < group["created_at"]):
            group["created_at"] = created
        expires_text = _as_text(row["expires_at"])
        if expires_text > group["expires_at"]:
            group["expires_at"] = expires_text
    return list(groups.values())


def _sane_stamp_text(value) -> str:
    """Timestamp gravado so sai se for data legivel; lixo vira vazio
    (payload nao carrega texto cru do banco)."""
    text = _as_text(value).strip()
    try:
        datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return ""
    return text


def _sane_device_label(value) -> str:
    """Rotulo gravado so sai se for texto imprimivel curto; BLOB/lixo
    de base corrompida vira vazio em vez de vazar caractere cru."""
    text = _as_text(value).strip()
    # Alfabeto dos rotulos que o servidor gera (sistema · navegador);
    # fora dele e lixo/corrupcao, nao rotulo.
    if not re.fullmatch(r"[A-Za-z0-9 /\u00b7.-]{0,64}", text):
        return ""
    return text


def _sane_ip_hint(value) -> str:
    """IP mascarado gravado so sai no formato mascarado conhecido."""
    text = _as_text(value).strip()
    if re.fullmatch(r"\d{1,3}(\.\d{1,3}){2}\.x", text) or \
            re.fullmatch(r"[0-9A-Fa-f]{1,4}(:[0-9A-Fa-f]{1,4}){0,2}:x",
                         text):
        return text
    return ""


def list_user_sessions(username: str, current_family=None,
                       current_token=None) -> list:
    """Sessoes (aparelhos) da conta p/ o dono reconhecer/revogar.

    `current` marca o aparelho desta requisicao (familia da sessao
    Flask ou token remember apresentado). Sem hash, sem family_id,
    sem UA cru e sem IP exato no payload.
    """
    current_hash = (_hash(current_token)
                    if current_token and _TOKEN_RE.fullmatch(current_token)
                    else None)
    with get_db() as conn:
        groups = _session_groups(conn, username)
    return [{
        "id": _session_handle(group["key"]),
        "device": _sane_device_label(group["device_label"]),
        "ip_hint": _sane_ip_hint(group["ip_hint"]),
        "created_at": _sane_stamp_text(group["created_at"]),
        "last_used_at": _sane_stamp_text(group["last_used_at"]),
        "expires_at": _sane_stamp_text(group["expires_at"]),
        "current": bool(
            (current_family and group["family"] == current_family)
            or (current_hash and current_hash in group["token_hashes"])),
    } for group in groups]


def revoke_user_session(username: str, handle, current_family=None,
                        current_token=None):
    """Revoga UM aparelho da conta pelo identificador opaco.

    Devolve True se o aparelho revogado e o desta requisicao, False
    se e outro, None se o identificador nao casa com sessao viva da
    conta (inexistente ou de outra conta: indistinguivel). Apaga a
    familia inteira (token atual + predecessores em graca), senao o
    predecessor restaurava a sessao revogada por ate 60 s.
    """
    if not isinstance(handle, str) or not re.fullmatch(
            r"[0-9a-f]{24}", handle):
        return None
    current_hash = (_hash(current_token)
                    if current_token and _TOKEN_RE.fullmatch(current_token)
                    else None)
    with get_db() as conn:
        # Trava de escopo da emissao: revogar nao corre com rotacao
        # do mesmo usuario criando linha nova da familia no meio.
        begin_scoped_transaction(conn, f"remember:{username}")
        target = None
        for group in _session_groups(conn, username):
            if _session_handle(group["key"]) == handle:
                target = group
                break
        if target is None:
            return None
        if target["family"]:
            conn.execute(
                "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
                "AND CAST(family_id AS TEXT) = ?",
                (username, target["family"]))
        else:
            for token_hash in target["token_hashes"]:
                conn.execute(
                    "DELETE FROM auth_sessions "
                    "WHERE CAST(username AS TEXT) = ? "
                    "AND CAST(token_hash AS TEXT) = ?",
                    (username, token_hash))
    return bool(
        (current_family and target["family"] == current_family)
        or (current_hash and current_hash in target["token_hashes"]))


# Beta 142 (500#23/#24): a sessao Flask e ligada a familia do aparelho
# (session_family) e so vale enquanto existir linha da familia no
# banco. Logout apaga a familia: copia antiga do cookie de sessao
# (assinado, sem revogacao propria) morre junto, sem derrubar os
# outros aparelhos. Teto absoluto da FAMILIA = REMEMBER_LIFETIME_DAYS
# desde o nascimento dela (Beta 144, 500#34); o teto da sessao Flask
# em si e SESSION_LIFETIME_DAYS desde o inicio dela. Teto ocioso =
# 30 dias sem uso (depois disso
# so restaura pelo remember, sem autenticacao fresca). Antes a
# sessao deslizava para sempre a cada requisicao.
SESSION_IDLE_TIMEOUT_SECONDS = 30 * 24 * 60 * 60


def revoke_session_family(username: str, family_id) -> None:
    """Beta 142 (500#23): apaga todas as linhas da familia do aparelho."""
    if not username or not isinstance(family_id, str) \
            or not _SESSION_FAMILY_RE.fullmatch(family_id):
        return
    with get_db() as conn:
        conn.execute(
            "DELETE FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
            "AND CAST(family_id AS TEXT) = ?",
            (username, family_id))


def _family_born_epoch(conn, username: str, family_id: str):
    """Instante (epoch) da linha mais antiga da familia, ou None."""
    row = conn.execute(
        "SELECT MIN(CAST(created_at AS TEXT)) AS born, COUNT(*) AS n "
        "FROM auth_sessions WHERE CAST(username AS TEXT) = ? "
        "AND CAST(family_id AS TEXT) = ?",
        (username, family_id)).fetchone()
    if not row or not _safe_int(row["n"]):
        return None
    try:
        born = datetime.strptime(
            _as_text(row["born"]).strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return born.replace(tzinfo=timezone.utc).timestamp()


def _sane_epoch(value):
    """Epoch saneado de dado da sessao: numero finito e nao-futuro."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    if not 0 < value <= time.time() + 300:
        return None
    return float(value)


def remember_cookie_from_request():
    """Token remember apresentado: nome atual ou, na migracao para
    __Host- (Beta 143, 500#25), o nome antigo. O atual tem
    precedencia; token plantado nos dois nao ganha nada (o servidor
    so aceita hash conhecido da propria conta)."""
    from flask import request
    return (request.cookies.get(REMEMBER_COOKIE_NAME)
            or request.cookies.get(LEGACY_REMEMBER_COOKIE_NAME))


def set_remember_cookie(response, token: str):
    response.set_cookie(
        REMEMBER_COOKIE_NAME,
        token,
        max_age=REMEMBER_LIFETIME_DAYS * 24 * 60 * 60,  # Beta 144 (500#34)
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="Lax",
        path="/",
    )
    # Beta 143 (500#25): apos gravar o nome novo, o antigo morre no
    # navegador (senao os dois viveriam e o antigo voltaria a valer
    # se o novo sumisse).
    if REMEMBER_COOKIE_NAME != LEGACY_REMEMBER_COOKIE_NAME:
        response.delete_cookie(
            LEGACY_REMEMBER_COOKIE_NAME,
            httponly=True, secure=COOKIE_SECURE, samesite="Lax", path="/")
    return response


def clear_remember_cookie(response):
    # Beta 143 (500#25): apaga os dois nomes (atual e pre-migracao).
    for name in {REMEMBER_COOKIE_NAME, LEGACY_REMEMBER_COOKIE_NAME}:
        response.delete_cookie(
            name,
            httponly=True,
            secure=COOKIE_SECURE,
            samesite="Lax",
            path="/",
        )
    return response


def end_session_response(payload, clear_site_data=False):
    """Beta 134 (residuo 500#36): resposta unica de encerramento de
    sessao (logout, troca de senha, sair de todos, reset e exclusao
    de conta). Antes vivia em blueprints/auth.py e reset/delete
    montavam a resposta na mao: sem Clear-Site-Data (cache/storage
    do aparelho guardavam snapshot da conta anterior) e sem limpar
    o token remember pendente, que o after_request regravava por
    cima do cookie apagado. Aqui: limpa a sessao, anula qualquer
    token pendente desta requisicao, marca o clear do cookie
    persistente e, quando pedido, manda limpar cache e storage
    (Safari ignora o cabecalho)."""
    g.pending_remember_token = None
    g.clear_remember_cookie = True
    session.clear()
    response = clear_remember_cookie(jsonify(payload))
    if clear_site_data:
        response.headers['Clear-Site-Data'] = '"cache", "storage"'
    return response


# Beta 137 (500#71): como a sessao provou a identidade. So estes
# tres valores entram na sessao; qualquer outro vira ausencia
# (fail-closed p/ acao sensivel que exige metodo especifico).
AUTH_METHODS = frozenset({"register", "password", "google"})


def establish_authenticated_session(username: str, response=None, fresh_authentication: bool = False, expected_auth_version=None, auth_method=None, family_id=None):
    """Grava identidade revogável na sessão e emite cookie persistente.

    Beta 72: `fresh_authentication` marca o instante em que a pessoa
    provou a identidade (senha ou Google) em `session["auth_time"]`.
    A restauração pelo remember-token NÃO é autenticação fresca: sem
    auth_time, vincular o Google exige entrar de novo (ver xadrez.py).

    Beta 137 (500#71): `auth_method` ("register", "password" ou
    "google") grava COMO a identidade foi provada, ao lado do
    auth_time. Cadastro recem-criado ("register") e fresco, mas nao
    prova posse de senha de conta existente: vincular um Google novo
    exige "password"/"google" (ver xadrez.py). Sem metodo valido nao
    grava nada — sessao antiga/restaurada segue sem auth_method e
    cai no fail-closed de quem exige metodo.
    """
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, auth_version, kids_lock_enabled FROM users WHERE CAST(username AS TEXT) = ?", (username,)  # Beta 110: BLOB
        ).fetchone()
    if not user:
        raise LookupError("Conta não encontrada ao criar sessão.")
    # Beta 87 (C1): na restauração, a versão da sessão é a lida na query
    # da autenticação do token; a revalidação abaixo compara com o banco
    # e revoga o token novo se houve revogação no meio do caminho.
    auth_version = sane_auth_version(expected_auth_version) if expected_auth_version is not None else sane_auth_version(user["auth_version"])
    # Beta 135 (500#154, parte auth): o convidado deste aparelho
    # sobrevive ao login — session.clear() apagava o guest_username e
    # a partida de convidado em andamento perdia o dono. So o formato
    # legitimo (Convidado_<aleatorio>, como game.py gera) e
    # preservado; ele nao concede acesso de conta: quem autoriza e
    # session["username"], e o convidado segue sendo so o ator das
    # partidas de convidado quando nao ha conta logada.
    guest = session.get("guest_username")
    if not isinstance(guest, str) or \
            not re.fullmatch(r"Convidado_[A-Za-z0-9_-]{12,32}", guest):
        guest = None

    def _condemned():
        # Beta 135 (500#30): revalidacao falhou (revogacao no meio do
        # caminho) — nada de entregar cookie remember condenado nem
        # sessao montada com a versao velha. Antes o token era
        # revogado no banco mas o cookie ia na resposta mesmo assim e
        # a sessao Flask nascia logada ate a proxima checagem. Agora:
        # sessao limpa (convidado preservado), pendente anulado,
        # cookie persistente apagado e 401 (ou redirect p/ a home sem
        # sessao, no retorno do Google, que ja e um redirect).
        session.clear()
        if guest:
            session["guest_username"] = guest
            session.permanent = True
        g.pending_remember_token = None
        g.clear_remember_cookie = True
        if response is None:
            return None
        if response.status_code in (301, 302, 303, 307, 308):
            response.headers["Location"] = "/"
            response.headers["X-CSRF-Token"] = ""
            return clear_remember_cookie(response)
        condemned = jsonify(
            {"error": "Sessão revogada. Entre novamente."})
        condemned.status_code = 401
        condemned.headers["X-CSRF-Token"] = ""
        return clear_remember_cookie(condemned)

    # Beta 135 (500#30): versao esperada ja divergente da leitura
    # inicial nem emite token.
    if sane_auth_version(user["auth_version"]) != auth_version:
        return _condemned()
    # Beta 142 (500#23/#24): familia do aparelho resolvida AQUI (login
    # novo = familia nova; restauracao herda a do token). Familia
    # mais velha que o teto absoluto nao restaura: login de novo.
    family = family_id if isinstance(family_id, str) \
        and _SESSION_FAMILY_RE.fullmatch(family_id) else secrets.token_hex(16)
    family_born = None
    if isinstance(family_id, str) and _SESSION_FAMILY_RE.fullmatch(family_id):
        with get_db() as conn:
            family_born = _family_born_epoch(conn, username, family)
        if family_born is None:
            # Familia sumiu entre autenticar e estabelecer (logout
            # concorrente): nao ressuscita a familia revogada.
            return _condemned()
        if time.time() - family_born \
                > REMEMBER_LIFETIME_DAYS * 24 * 60 * 60:  # Beta 144 (500#34)
            revoke_session_family(username, family)
            return _condemned()
    # Beta 112 (#214): emite o token ANTES de mutar a sessão. Se a
    # emissão falhar (banco fora, por exemplo), a exceção sobe com a
    # sessão anterior intacta — antes a sessão já ia logada no cookie
    # da resposta de erro, sem remember-token correspondente.
    token = issue_remember_token(username, family_id=family)  # Beta 139 (500#35); Beta 142: familia sempre conhecida
    # Beta 80 (corrida): a restauração por remember-token validava o token
    # e emitia o novo em transações separadas. Uma troca de senha (ou
    # "sair de todos") commitada entre as duas apagava os tokens antigos,
    # mas o token NOVO — inserido depois do DELETE — nascia já válido com
    # a auth_version nova, sobrevivendo à revogação. Revalida a versão
    # ANTES de montar a sessão e entregar o cookie (Beta 135, 500#30):
    # se mudou desde a leitura, o token emitido morre e nada logado sai.
    with get_db() as conn:
        current = conn.execute(
            "SELECT auth_version FROM users WHERE CAST(username AS TEXT) = ?", (username,)  # Beta 110: BLOB
        ).fetchone()
    if not current or sane_auth_version(current["auth_version"]) != auth_version:
        revoke_remember_token(token)
        return _condemned()
    # Beta 130 (500#26): a sessao Flask e ASSINADA, nao cifrada — quem
    # tem o cookie le o conteudo. Por isso aqui so entram identificadores
    # opacos (username/user_id/auth_version/auth_time/auth_method + CSRF); nada de
    # e-mail, senha, token ou dado pessoal na sessao.
    session.clear()
    session.permanent = True
    if guest:  # Beta 135 (500#154): convidado preservado, sem virar conta
        session["guest_username"] = guest
    session["username"] = username
    # Rodada 354/355: conta com trava Kids ligada nasce travada
    # em todo login/restauracao; o PIN libera a sessao.
    try:
        session["kids_lock_active"] = int(
            user["kids_lock_enabled"] or 0) == 1
    except (TypeError, ValueError, OverflowError, KeyError):
        session["kids_lock_active"] = False
    session["user_id"] = _safe_int(user["id"])
    session["auth_version"] = auth_version
    # Beta 142 (500#23/#24): vinculo com a familia + relogios do teto
    # absoluto (nascimento da familia) e ocioso (ultimo uso).
    session["session_family"] = family
    session["session_started_at"] = family_born or time.time()
    session["session_last_seen_at"] = time.time()
    if fresh_authentication:
        session["auth_time"] = time.time()
        if auth_method in AUTH_METHODS:  # Beta 137 (500#71)
            session["auth_method"] = auth_method
    get_csrf_token()
    if response is not None:
        response.headers["X-CSRF-Token"] = session.get("_csrf_token", "")
        set_remember_cookie(response, token)
    else:
        g.pending_remember_token = token
        g.clear_remember_cookie = False
    return response


# Juiz 3 (latencia): colunas legais + aceites/consentimento na
# MESMA query de identidade/banimento (subconsultas escalares
# indexadas por user_id), p/ a guarda de idade nao fazer 2 SELECT
# extras por requisicao/poll. O CAST(username AS TEXT) casa o
# indice de expressao users_username_cast_idx (sem scan) e mantem
# username legado em BLOB legivel.
_LEGAL_COLS = (
    "age_band, account_kind, guardian_user_id, profile_visibility, "
    "kids_lock_enabled, kids_sync_consent, legal_grace_until, "
    "age_declared_at, country_code, country_free_change_at, "
    "password_set_by_user, account_created_at, kids_pin_hash, "
    "EXISTS(SELECT 1 FROM legal_acceptances WHERE user_id = users.id "
    "AND CAST(document AS TEXT) = 'terms' AND CAST(version AS TEXT) = ?) "
    "AS terms_current, "
    "EXISTS(SELECT 1 FROM legal_acceptances WHERE user_id = users.id "
    "AND CAST(document AS TEXT) = 'privacy' AND CAST(version AS TEXT) = ?) "
    "AS privacy_current, "
    "COALESCE((SELECT CASE WHEN CAST(status AS TEXT) = 'active' "
    "THEN 1 ELSE 0 END FROM guardian_consents "
    "WHERE child_user_id = users.id ORDER BY id DESC LIMIT 1), 0) "
    "AS consent_active")


def _identity_query(conn, username, family, family_ok):
    if family_ok:
        return conn.execute(
            "SELECT id, auth_version, username, is_banned, ban_reason, ban_expires_at, "
            + _LEGAL_COLS + ", "
            "(SELECT MIN(CAST(created_at AS TEXT)) FROM auth_sessions "
            " WHERE CAST(username AS TEXT) = ? AND CAST(family_id AS TEXT) = ?) AS family_born, "
            "(SELECT COUNT(*) FROM auth_sessions "
            " WHERE CAST(username AS TEXT) = ? AND CAST(family_id AS TEXT) = ?) AS family_rows "
            "FROM users WHERE CAST(username AS TEXT) = ?",
            (TERMS_VERSION, PRIVACY_VERSION,
             username, family, username, family, username)).fetchone()
    return conn.execute(
        "SELECT id, auth_version, username, is_banned, ban_reason, ban_expires_at, "
        + _LEGAL_COLS +
        " FROM users WHERE CAST(username AS TEXT) = ?",
        (TERMS_VERSION, PRIVACY_VERSION, username),
    ).fetchone()


def _identity_from_row(conn, username, user_id, auth_version, family, family_ok, user):
    """Validacao de identidade sobre a linha ja lida (Ciclo 2: a mesma
    leitura serve banimento+identidade). Semantica identica a antiga."""
    if not user or _safe_int(user["id"]) != user_id \
            or sane_auth_version(user["auth_version"]) != auth_version:
        return False
    now = time.time()
    if not family_ok:
        family = secrets.token_hex(16)
        stamp = _stamp(_now())
        expires = _stamp(_now() + timedelta(days=REMEMBER_LIFETIME_DAYS))
        conn.execute(
            "INSERT INTO auth_sessions (token_hash, username, created_at, "
            "expires_at, last_used_at, family_id) VALUES (?, ?, ?, ?, ?, ?)",
            (_hash(secrets.token_urlsafe(32)), username, stamp, expires,
             stamp, family))
        new_version = next_auth_version(user["auth_version"])
        if conn.execute(
                "UPDATE users SET auth_version = ? "
                "WHERE CAST(username AS TEXT) = ?",
                (new_version, username)).rowcount != 1:
            return False
        session["auth_version"] = new_version
        session["session_family"] = family
        session["session_started_at"] = now
        session["session_last_seen_at"] = now
        return True
    born = None
    if _safe_int(user["family_rows"]):
        try:
            born = datetime.strptime(
                _as_text(user["family_born"]).strip(),
                "%Y-%m-%d %H:%M:%S").replace(
                    tzinfo=timezone.utc).timestamp()
        except ValueError:
            born = None
    if born is None:
        return False
    started = _sane_epoch(session.get("session_started_at")) or born
    last_seen = _sane_epoch(session.get("session_last_seen_at"))
    if last_seen is None:
        last_seen = now
        session["session_last_seen_at"] = now
    if now - started > SESSION_LIFETIME_DAYS * 24 * 60 * 60 \
            or now - born > REMEMBER_LIFETIME_DAYS * 24 * 60 * 60 \
            or now - last_seen > SESSION_IDLE_TIMEOUT_SECONDS:
        return False
    if now - last_seen > 3600:
        session["session_last_seen_at"] = now
    return True


def _session_identity_parts():
    username = session.get("username")
    if not isinstance(username, str):
        return None
    user_id = session.get("user_id")
    auth_version = session.get("auth_version")
    if not username or not isinstance(user_id, int) or isinstance(user_id, bool) \
            or not isinstance(auth_version, int) or isinstance(auth_version, bool):
        return None
    family = session.get("session_family")
    family_ok = isinstance(family, str) and bool(_SESSION_FAMILY_RE.fullmatch(family))
    return username, user_id, auth_version, family, family_ok


def session_identity_is_valid() -> bool:
    parts = _session_identity_parts()
    if not parts:
        return False
    username, user_id, auth_version, family, family_ok = parts
    with get_db() as conn:
        user = _identity_query(conn, username, family, family_ok)
        return _identity_from_row(
            conn, username, user_id, auth_version, family, family_ok, user)


def check_ban_and_identity(check_ban):
    """Ciclo 2: banimento+identidade numa leitura so (antes 2 contextos
    e 2 SELECTs por requisicao logada). Devolve (ban_tuple, identity_ok);
    ban_tuple None quando check_ban e falso. Ordem preservada: banimento
    primeiro (com desban expirado), identidade depois, mesma transacao."""
    parts = _session_identity_parts()
    username = session.get("username")
    with get_db() as conn:
        if parts:
            user = _identity_query(conn, parts[0], parts[3], parts[4])
        else:
            user = conn.execute(
                "SELECT id, auth_version, username, is_banned, ban_reason, "
                "ban_expires_at, " + _LEGAL_COLS +
                " FROM users WHERE CAST(username AS TEXT) = ?",
                (TERMS_VERSION, PRIVACY_VERSION,
                 username)).fetchone() if isinstance(username, str) else None
        # Juiz 3: linha unica p/ a guarda de idade (xadrez.py).
        try:
            g.legal_gate_row = dict(user) if user else None
        except Exception:
            pass
        ban = resolve_user_ban_status(conn, user) if check_ban else None
        if ban and ban[0]:
            return ban, False
        if not parts:
            return ban, False
        return ban, _identity_from_row(conn, *parts, user)
def restore_session_from_remember(username, user_id, token) -> bool:
    """Beta 142 (500#23/#24): sessao Flask invalida (legada migrada em
    outro aparelho, teto ocioso/absoluto vencido) restaura pelo
    remember do MESMO usuario/id, sem autenticacao fresca. Familia
    revogada no logout nao restaura: o token dela foi apagado junto.
    Conta excluida e recriada com o mesmo nick nao restaura (id difere)."""
    if not isinstance(username, str) or not username \
            or not isinstance(user_id, int) or isinstance(user_id, bool):
        return False
    remembered = authenticate_remember_token_with_version(token)
    if not remembered or remembered[0] != username:
        return False
    with get_db() as conn:
        user = conn.execute(
            "SELECT id FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
    if not user or _safe_int(user["id"]) != user_id:
        return False
    rotate_remember_token(token)
    establish_authenticated_session(
        username, expected_auth_version=remembered[1],
        family_id=remembered[2] if len(remembered) > 2 else None)
    return session.get("username") == username
