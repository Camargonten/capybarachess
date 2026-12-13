"""Metrica e alerta de rajada (Beta 152, MELHORIAS_500 #77).

Antes, 429, falha de OAuth e erro 500 so apareciam como linhas
soltas no log: uma rajada (ataque, cliente em loop, Google fora do
ar, bug novo em producao) nao se distinguia do ruido normal e
ninguem era avisado. Aqui cada tipo tem contador total e janela
deslizante em memoria do processo; ao cruzar o limiar na janela,
um alerta unico vai ao log (cooldown = a propria janela, para a
rajada nao virar inundacao de alertas).

Sem PII: so tipo, contagem na janela e total — nada de IP, nick,
caminho ou erro cru. Em memoria de proposito (1 worker, ver
Dockerfile): reinicio zera os contadores, mas o alerta ja emitido
fica no log do provedor; persistir metrica seria escrita no banco
a cada erro, justamente quando o servidor ja esta sofrendo.
Nunca derruba o fluxo: entrada invalida ou falha interna devolve
False em silencio (metrica nao pode virar o erro que ela mede).
"""
from __future__ import annotations

import logging
import math
import threading
import time
from collections import deque

logger = logging.getLogger("capybara_metrics")

# tipo -> (limiar na janela, janela em segundos, nivel do alerta)
# 429: cliente legitimo nao toma 30 recusas/min (o refresh mais
# rapido e 4/min); 5xx: 5 erros internos/min ja e incidente, nao
# ruido; OAuth: o callback tem teto de 30/min por IP, 10 falhas/min
# e martelada ou integracao quebrada (segredo/redirect errado).
_BURST_RULES = {
    "http_429": (30, 60.0, logging.WARNING),
    "http_5xx": (5, 60.0, logging.ERROR),
    "oauth_failure": (10, 60.0, logging.WARNING),
}

_lock = threading.Lock()
_totals = {kind: 0 for kind in _BURST_RULES}
# Teto da deque: acima do limiar a contagem exata na janela nao
# muda a decisao (ja alertou); sem teto, a propria rajada enchia a
# memoria. O total segue exato no contador separado.
_events = {kind: deque(maxlen=rule[0] * 10)
           for kind, rule in _BURST_RULES.items()}
_last_alert = {kind: None for kind in _BURST_RULES}


def _sane_now(now) -> float:
    # Relogio injetado (teste) so vale se for numero finito; bool e
    # texto caem no monotonic real em vez de quebrar a janela.
    if isinstance(now, bool) or not isinstance(now, (int, float)):
        return time.monotonic()
    value = float(now)
    return value if math.isfinite(value) else time.monotonic()


def _prune(kind: str, now: float) -> int:
    """Descarta eventos fora da janela e devolve quantos restam."""
    window = _BURST_RULES[kind][1]
    events = _events[kind]
    while events and events[0] <= now - window:
        events.popleft()
    return len(events)


def record_burst_event(kind, now=None) -> bool:
    """Conta um evento; True se esta chamada disparou o alerta.

    Tipo fora da lista fechada e recusado sem logar o texto
    recebido (poderia conter PII de quem chamou errado)."""
    try:
        if not isinstance(kind, str) or kind not in _BURST_RULES:
            return False
        moment = _sane_now(now)
        threshold, window, level = _BURST_RULES[kind]
        with _lock:
            _totals[kind] += 1
            _prune(kind, moment)
            _events[kind].append(moment)
            in_window = len(_events[kind])
            last = _last_alert[kind]
            alert = (in_window >= threshold
                     and (last is None or moment - last >= window))
            if alert:
                _last_alert[kind] = moment
            total = _totals[kind]
        # Log fora da trava: handler lento nao segura as outras
        # threads que so querem contar.
        if alert:
            logger.log(
                level,
                "ALERTA rajada %s: %d eventos em %.0fs "
                "(limiar %d, total do processo %d)",
                kind, in_window, window, threshold, total)
        return alert
    except Exception:
        return False


def burst_snapshot(now=None) -> dict:
    """Foto dos contadores p/ teste/diagnostico (sem PII)."""
    moment = _sane_now(now)
    with _lock:
        return {
            kind: {
                "total": _totals[kind],
                "in_window": _prune(kind, moment),
                "threshold": rule[0],
                "window_seconds": rule[1],
            }
            for kind, rule in _BURST_RULES.items()
        }


def reset_burst_metrics() -> None:
    """Zera contadores (so teste; producao nao chama)."""
    with _lock:
        for kind in _BURST_RULES:
            _totals[kind] = 0
            _events[kind].clear()
            _last_alert[kind] = None


# Beta 226 (500#220): contadores por area operacional. Os avisos
# em log dessas areas ja existiam (fallback do motor, liquidacao
# perdida, busy do pool, rate-limit, anti-farm do par), mas sem
# total no processo uma rajada ou um gotejamento lento nao se
# distinguia do ruido. Lista fechada de tipos, so totais em
# memoria (mesma filosofia do modulo: sem PII, nunca derruba o
# fluxo — metrica nao pode virar o erro que ela mede).
# Beta 227 (500#220 fechado): o busy/deadlock do banco ganha o
# seu ponto unico no funil get_db (core/db.py): o busy_timeout
# absorve a espera e o sinal so aparece quando ela estoura —
# erro com locked/busy/deadlock subindo pelo funil conta aqui.
_COUNTER_KINDS = (
    "engine_fallback",   # avaliacao/lance caiu p/ reserva sem motor
    "settlement_lost",   # liquidacao de rating perdida apos retries
    "engine_busy",       # pool do motor ocupado (deadlock/busy)
    "rate_limit",        # requisicao recusada pelo rate-limit
    "farm_guard",        # liquidacao encolhida pelo anti-farm do par
    "db_busy",           # Beta 227: espera do banco estourou (funil get_db)
)
_counters = {kind: 0 for kind in _COUNTER_KINDS}


def record_counter(kind) -> bool:
    """Conta 1 evento da area; False (sem contar) p/ tipo invalido.

    Tipo fora da lista fechada e recusado sem logar o texto
    recebido (o chamador pode ter montado o tipo com dado errado).
    """
    try:
        if not isinstance(kind, str) or kind not in _counters:
            return False
        with _lock:
            _counters[kind] += 1
        return True
    except Exception:
        return False


def counters_snapshot() -> dict:
    """Foto dos totais por area (sem PII; teste/diagnostico)."""
    with _lock:
        return dict(_counters)


def reset_counters() -> None:
    """Zera os contadores por area (so teste; producao nao chama)."""
    with _lock:
        for kind in _COUNTER_KINDS:
            _counters[kind] = 0
