"""Trilha de auditoria persistente de eventos de seguranca (Beta 150,
500#76).

Antes os eventos viviam so no log do processo (capybara_audit): num
incidente, reinicio/deploy apagava o rastro. Agora cada evento da
lista conhecida tambem grava uma linha em security_events, sem PII:
so o tipo do evento, o instante (UTC) e um hash truncado do nick
(sujeito pseudonimo p/ correlacionar eventos da mesma conta sem
guardar o nick em claro; nick tentado que nao existe entra igual,
sem revelar existencia). Nada de e-mail, IP, senha ou token.

A trilha nunca derruba o fluxo auditado: falha ao gravar vira aviso
no log e False. Com conn do chamador, grava sob savepoint na MESMA
transacao (atomico com a operacao; falha nao aborta a transacao do
chamador no PostgreSQL). Sem conn, abre a propria transacao.
Retencao de 180 dias, podada a cada gravacao pelo indice de data.
"""
from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import datetime, timedelta, timezone

from core.db import get_db

logger = logging.getLogger("capybara_audit")

# Lista fechada: texto livre nao entra (seria vetor de PII/log
# injection). Evento novo precisa ser adicionado aqui de proposito.
SECURITY_EVENTS = frozenset({
    "register", "login_success", "login_failed", "login_blocked",
    "logout", "logout_all", "password_changed",
    "password_change_failed", "session_revoked", "account_reset",
    "account_delete", "google_unlinked", "google_unlink_failed",
    "token_reuse_suspected", "token_reuse_family_revoked",
    "recovery_code_generated", "recovery_code_revoked",
    "recovery_code_generate_failed", "recovery_reset_success",
    "recovery_reset_failed", "recovery_reset_blocked",
    "club_deleted",  # Beta 346: lider excluiu o clube (sem nome do clube)
    # Rodada 354/355 (Kids/LGPD): sem PII, so o tipo do evento.
    "legal_accept", "legal_declare", "child_account_create",
    "kids_lock_on", "kids_lock_off", "kids_lock_unlock",
    "kids_pin_change", "consent_revoke", "account_export",
    "country_correct", "password_set_google",
    "account_retention_delete",
})

RETENTION_DAYS = 180


def _subject_hash(username) -> str:
    """Hash pseudonimo do sujeito; nao-texto/ausente vira vazio."""
    if not isinstance(username, str) or not username:
        return ""
    try:
        normalized = username.strip().casefold()
    except Exception:
        return ""
    if not normalized:
        return ""
    return hashlib.sha256(
        ("capy-audit:" + normalized).encode("utf-8", "replace")
    ).hexdigest()[:32]


def _insert(conn, event: str, subject_hash: str, now: datetime) -> None:
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    cutoff = (now - timedelta(days=RETENTION_DAYS)).strftime(
        "%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO security_events (event, subject_hash, created_at) "
        "VALUES (?, ?, ?)", (event, subject_hash, stamp))
    # Poda pela retencao usando o indice de created_at (sem OR com
    # funcao na coluna, que forcaria varredura da tabela a cada
    # evento). Linha legada com data corrompida nao e gerada por
    # este modulo (created_at sempre nasce no formato padrao).
    conn.execute(
        "DELETE FROM security_events WHERE CAST(created_at AS TEXT) < ?",
        (cutoff,))


def record_security_event(event, username=None, conn=None) -> bool:
    """Registra o evento no log e na trilha persistente.

    Devolve True se persistiu. Evento fora da lista conhecida e
    recusado sem logar o texto recebido (pode conter PII)."""
    if not isinstance(event, str) or event not in SECURITY_EVENTS:
        return False
    # O log historico continua (tipo do evento, sem PII).
    logger.info("auth_event %s", event)
    subject_hash = _subject_hash(username)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    try:
        if conn is not None:
            # Savepoint proprio: se a tabela nao existir (base antiga
            # sem init_db) ou a escrita falhar, so a auditoria volta
            # atras, nunca a operacao do chamador.
            savepoint = f"capy_audit_{secrets.token_hex(6)}"
            conn.execute(f"SAVEPOINT {savepoint}")
            try:
                _insert(conn, event, subject_hash, now)
            except Exception:
                conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
                conn.execute(f"RELEASE SAVEPOINT {savepoint}")
                raise
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        else:
            with get_db() as own:
                own.execute("BEGIN IMMEDIATE")
                _insert(own, event, subject_hash, now)
    except Exception as error:  # auditoria nao derruba o fluxo
        logger.warning("auth_event %s nao persistiu (%s)",
                       event, type(error).__name__)
        return False
    return True
