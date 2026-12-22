"""Segurança transversal: CSRF, rate-limit/throttle em memória, headers,
política de senha/username e validação de formato (UCI/FEN/país).

Rate-limit é por processo (Render 1 instância); não é barreira
criptográfica, só anti-martelada.
"""
import gzip
import hmac
import re
import secrets
import sqlite3
import unicodedata
import time
import logging
from urllib.parse import urlsplit
from collections import OrderedDict, deque
from contextlib import contextmanager
from threading import BoundedSemaphore, Lock, local as _thread_local
from functools import wraps
from flask import request, jsonify, session
import chess

from core.config import APP_VERSION  # Beta 140: versao p/ cache immutable (config nao importa security, sem ciclo)
from core.metrics import record_counter  # Beta 226 (500#220): contadores por área

logger = logging.getLogger("capybara_security")

# Beta 99 (500#3): método de hash pinado numa constante única. Sem isto,
# uma troca de padrão do Werkzeug mudaria o custo/formato em silêncio e
# cada módulo poderia divergir. Quem gera hash importa daqui.
PASSWORD_HASH_METHOD = 'scrypt'

# Beta 135 (500#22): semaforo do hash de senha. O gunicorn roda 64
# threads e cada scrypt custa CPU+memoria de proposito: sem teto, uma
# rajada de login/cadastro/troca ocupava todas as threads so com hash
# (DoS barato) e estourava a memoria. No maximo 4 hashes ao mesmo
# tempo por processo; quem espera mais que o timeout curto recebe
# PasswordHashBusy e a rota responde 429 (tente de novo), em vez de
# enfileirar sem limite atras do scrypt. E por processo, como o
# rate-limit: mais workers multiplicam o teto (ver Dockerfile).
PASSWORD_HASH_MAX_CONCURRENT = 4
PASSWORD_HASH_WAIT_SECONDS = 1.0
_password_hash_semaphore = BoundedSemaphore(PASSWORD_HASH_MAX_CONCURRENT)
_password_hash_local = _thread_local()


class PasswordHashBusy(Exception):
    """Semaforo do scrypt saturado: a rota deve responder 429."""


@contextmanager
def _password_hash_slot(raise_on_busy=True):
    # Reentrancia: se esta thread ja segura um slot (ex.: um caminho
    # futuro que verifica e gera hash aninhado), nao adquire outro —
    # adquirir de novo com os 4 slots ocupados pela propria espera
    # seria deadlock/auto-starvation. O slot ja pago cobre o aninhado.
    depth = getattr(_password_hash_local, 'depth', 0)
    if depth:
        _password_hash_local.depth = depth + 1
        try:
            yield True
        finally:
            _password_hash_local.depth = depth
        return
    acquired = _password_hash_semaphore.acquire(
        timeout=PASSWORD_HASH_WAIT_SECONDS)
    if not acquired:
        if raise_on_busy:
            raise PasswordHashBusy()
        yield False
        return
    _password_hash_local.depth = 1
    try:
        yield True
    finally:
        _password_hash_local.depth = 0
        _password_hash_semaphore.release()


def hash_password(password):
    """Gera o hash da senha sob o semaforo (500#22).

    Levanta PasswordHashBusy se saturado; quem chama (cadastro,
    troca, rehash no login, conta Google nova) responde 429 sem
    gravar nada."""
    from werkzeug.security import generate_password_hash
    with _password_hash_slot():
        return generate_password_hash(password, method=PASSWORD_HASH_METHOD)


def check_password_limited(stored, supplied):
    """Confere hash sob o semaforo (hash dummy do login, 500#22/#74).

    Levanta PasswordHashBusy se saturado, para a rota responder 429
    em vez de pagar scrypt sem teto."""
    from werkzeug.security import check_password_hash
    with _password_hash_slot():
        return bool(check_password_hash(stored, supplied))

# Beta 129 (500#4/#5/#6): verificacao de senha com parser proprio.
# Hash corrompido com prefixo valido fazia check_password_hash levantar
# ValueError (500 no login) e parametros gigantes eram executados sem
# teto (DoS de CPU/memoria a partir de uma linha corrompida). Hash
# fraco valido (pbkdf2 qualquer, scrypt abaixo do padrao) nunca migrava
# e o caminho legado/malformado respondia em ~0 ms, vazando o formato
# pelo relogio. verify_password devolve (valida, precisa_rehash, cara):
# 'cara' diz se o custo ja foi pago (quem chama roda o hash dummy na
# falha barata para igualar o tempo). Malformado e fail-closed: nunca
# compara como texto puro (seria pass-the-hash).
def verify_password(stored, supplied, raise_on_busy=False):
    # Beta 135 (500#22): a conferencia cara roda sob o semaforo do
    # scrypt. Rotas de auth passam raise_on_busy=True e traduzem
    # PasswordHashBusy para 429; os demais chamadores (clube,
    # reset/delete) mantem o contrato de tupla: saturado e
    # fail-closed (False, sem rehash, 'cara' p/ nao pagar dummy
    # em seguida), nunca 500 nem hash sem teto.
    if not isinstance(stored, str) or not isinstance(supplied, str) or not stored:
        return (False, False, False)
    try:
        supplied.encode('utf-8'); stored.encode('utf-8')
    except UnicodeEncodeError:
        return (False, False, False)
    if stored.startswith(('pbkdf2:', 'scrypt:')):
        parts = stored.split('$')
        if len(parts) != 3:
            return (False, False, False)
        method, salt, digest = parts
        if not (1 <= len(salt) <= 128) or not re.fullmatch(r'[0-9a-fA-F]{32,256}', digest or ''):
            return (False, False, False)
        fields = method.split(':')
        needs_rehash = False
        try:
            if fields[0] == 'pbkdf2':
                if len(fields) != 3 or fields[1] not in ('sha1', 'sha256', 'sha512'):
                    return (False, False, False)
                iterations = int(fields[2])
                if not 1 <= iterations <= 2000000:
                    return (False, False, False)
                needs_rehash = True  # pbkdf2 sempre migra p/ scrypt
            else:
                if len(fields) != 4:
                    return (False, False, False)
                n, r, p = (int(fields[1]), int(fields[2]), int(fields[3]))
                if not (1024 <= n <= 131072 and n & (n - 1) == 0
                        and 1 <= r <= 32 and 1 <= p <= 16 and n * r * p <= 4194304):
                    return (False, False, False)
                needs_rehash = n < 32768 or r < 8
        except ValueError:
            return (False, False, False)
        from werkzeug.security import check_password_hash
        with _password_hash_slot(raise_on_busy=raise_on_busy) as acquired:
            if not acquired:
                return (False, False, True)
            try:
                return (bool(check_password_hash(stored, supplied)), needs_rehash, True)
            except Exception:
                return (False, False, True)
    # Legado em texto puro: compara em tempo constante e migra no login.
    return (hmac.compare_digest(stored.encode(), supplied.encode()), True, False)

# Beta 99 (500#2): senhas comuns/vazadas mais tentadas (pt/en), comparadas
# pelo núcleo alfanumérico minúsculo ("Senha123!" -> "senha123"). Lista
# curta e local: sem rede, sem custo por cadastro além de um set lookup.
_COMMON_PASSWORD_CORES = frozenset({
    '123456', '1234567', '12345678', '123456789', '1234567890', '111111',
    '123123', '654321', '12345', '1234', 'senha', 'senha123', 'senhas',
    'password', 'password1', 'passw0rd', 'qwerty', 'qwerty123', 'abc123',
    'admin', 'admin123', 'letmein', 'welcome', 'monkey', 'dragon',
    'football', 'baseball', 'iloveyou', 'trustno1', 'sunshine', 'master',
    'shadow', 'superman', 'batman', 'login', 'princess', 'solo', 'starwars',
    'freedom', 'whatever', 'qazwsx', 'charlie', 'aa123456', 'donald',
    'brasil', 'brasil123', 'flamengo', 'corinthians', 'palmeiras', 'saopaulo',
    'futebol', 'xadrez', 'capybara', 'capivara', 'mudar123', 'teste123',
    'usuario', 'deus', 'jesus', 'amor', 'feliz', 'gato', 'cachorro',
})

class InMemoryRateLimiter:
    """
    Sliding window rate limiter thread-safe em memória.
    Sem dependências externas pesadas (Redis/memcached), ultra-leve e escalável.

    Beta 72: teto rígido de chaves (MAX_KEYS). Antes, acima de 10 mil
    chaves TODA chamada varria o dict inteiro na limpeza — um atacante
    girando IPs/usuários transformava o limitador em gargalo e a memória
    crescia sem teto entre limpezas. Agora as chaves vivem num
    OrderedDict (mais antiga = menos recente); ao estourar o teto,
    descartam-se as mais antigas em lote (amortizado, sem varredura) e a
    limpeza por idade roda só no relógio (1x/min), nunca por tamanho.
    """
    MAX_KEYS = 10000
    _EVICT_BATCH = 256

    def __init__(self):
        self._requests = OrderedDict()
        self._lock = Lock()
        # Beta 111 (#205): relógio monotônico — ajuste de relógio de
        # parede (NTP/manual) não estica nem zera a janela do limite.
        self._last_cleanup = time.monotonic()

    def _cleanup(self, now: float) -> None:
        # Chaves de visitantes que sumiram não podem ficar na memória para sempre.
        self._last_cleanup = now
        horizon = now - 3600
        self._requests = OrderedDict(
            (k, v) for k, v in self._requests.items() if v and v[-1] > horizon)

    def _evict_oldest(self, now: float) -> None:
        # Beta 72: descarte em lote das chaves menos recentes (O(lote)).
        # Beta 111 (#205): primeiro só as já expiradas (último registro
        # há mais de 1 h, além de qualquer janela usada) entre as mais
        # antigas; chave legítima recente não sai para dar lugar a
        # chave nova de atacante girando IPs.
        while len(self._requests) >= self.MAX_KEYS:
            expired = [k for k in list(self._requests)[:self._EVICT_BATCH]
                       if not self._requests[k] or self._requests[k][-1] <= now - 3600]
            if expired:
                for k in expired:
                    del self._requests[k]
                continue
            for _ in range(min(self._EVICT_BATCH, len(self._requests))):
                self._requests.popitem(last=False)

    def is_allowed(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.monotonic()  # Beta 111 (#205)
        with self._lock:
            # Limpeza periódica (a cada minuto) de quem não aparece há mais de uma hora
            if now - self._last_cleanup > 60:
                self._cleanup(now)
            if key not in self._requests:
                self._evict_oldest(now)
            # Beta 111 (#206): deque ordenada — expira pela esquerda em
            # O(expirados), sem filtrar a lista inteira a cada chamada.
            timestamps = self._requests.get(key)
            if not isinstance(timestamps, deque):
                timestamps = deque(timestamps or [])
            horizon = now - window_seconds
            while timestamps and timestamps[0] <= horizon:
                timestamps.popleft()
            allowed = len(timestamps) < max_requests
            if allowed:
                timestamps.append(now)
            self._requests[key] = timestamps
            self._requests.move_to_end(key)
            return allowed

    def retry_after(self, key: str, max_requests: int, window_seconds: int) -> int:
        """Beta 115 (MELHORIAS_500 #19): segundos até liberar uma vaga.

        Antes o Retry-After era a janela inteira: quem estourou no fim
        da janela esperava (ou era mandado esperar) muito além do
        necessário. Agora é o tempo até o registro que fecha a cota
        sair da janela, arredondado para cima, no mínimo 1.
        """
        now = time.monotonic()
        with self._lock:
            recent = [t for t in self._requests.get(key, [])
                      if t > now - window_seconds]
            if len(recent) < max_requests:
                return 0
            # O (len-max+1)-ésimo mais antigo precisa expirar.
            freeing = recent[len(recent) - max_requests]
            return max(1, int(freeing + window_seconds - now + 0.999))

    def peek_count(self, key: str, window_seconds: int) -> int:
        """Beta 72: quantos registros recentes a chave tem, sem registrar."""
        now = time.monotonic()  # Beta 111 (#205)
        with self._lock:
            return sum(1 for t in self._requests.get(key, []) if t > now - window_seconds)

    def record(self, key: str) -> None:
        """Beta 134 (500#223/#224): registra um evento (falha) sem
        decidir admissao — o lockout conta so falhas, nao tentativas
        boas. Mesmos tetos de chaves/limpeza do is_allowed."""
        now = time.monotonic()
        with self._lock:
            if now - self._last_cleanup > 60:
                self._cleanup(now)
            if key not in self._requests:
                self._evict_oldest(now)
            timestamps = self._requests.get(key)
            if not isinstance(timestamps, deque):
                timestamps = deque(timestamps or [])
            timestamps.append(now)
            self._requests[key] = timestamps
            self._requests.move_to_end(key)

    def clear(self, key: str) -> None:
        """Beta 134 (500#223/#224): acerto zera o contador de falhas
        da chave (quem acertou a senha/codigo nao fica travado pelas
        falhas anteriores)."""
        with self._lock:
            self._requests.pop(key, None)

limiter = InMemoryRateLimiter()

# Beta 134 (500#223/#224): falhas de entrada em clube (senha errada
# em /clubs/join, codigo invalido em /clubs/join-by-code) por
# IP+alvo. Instancia separada para nao misturar com o rate_limit
# generico. Limite por processo: em memoria, como o limiter e o
# login_throttle — com varios workers cada um conta o seu (o teto
# efetivo multiplica pelo numero de processos); trocar por Redis
# mantendo a interface se um dia houver mais de um servidor.
club_join_failures = InMemoryRateLimiter()
# Beta 136 (500#226): falhas de codigo promocional por IP+conta
# (mesmo padrao do clube): chute de promo/ADM para em 10/15min
# alem do rate generico; acerto zera.
promo_failures = InMemoryRateLimiter()


def consume_global_budget(group, cost, max_units, window_seconds):
    """Beta 289 (500#204): orcamento GLOBAL agregado por grupo.

    O rate_limit por conta/IP nao impedia N contas (alts) de somarem
    o teto de cada uma e saturarem um recurso caro compartilhado
    (motor). Aqui o balde e um so por grupo, no processo inteiro:
    quem chama paga ``cost`` unidades (trabalho caro paga mais) e a
    recusa NAO consome nada (conferencia e registro atomicos sob a
    trava do limiter, sem corrida entre threads). Devolve
    (permitido, retry_after_segundos). Entrada podre (custo/teto
    nao-positivo ou nao-numerico) recusa sem consumir: fail-closed
    sem derrubar a rota. Grupo e chave interna fixa do chamador,
    nunca texto do cliente.
    """
    try:
        cost = int(cost); max_units = int(max_units)
        window_seconds = int(window_seconds)
    except (TypeError, ValueError, OverflowError):
        return False, 60
    if cost <= 0 or max_units <= 0 or window_seconds <= 0 or cost > max_units:
        return False, max(1, window_seconds)
    key = f"global-budget:{group}"
    now = time.monotonic()
    with limiter._lock:
        if now - limiter._last_cleanup > 60:
            limiter._cleanup(now)
        if key not in limiter._requests:
            limiter._evict_oldest(now)
        timestamps = limiter._requests.get(key)
        if not isinstance(timestamps, deque):
            timestamps = deque(timestamps or [])
        horizon = now - window_seconds
        while timestamps and timestamps[0] <= horizon:
            timestamps.popleft()
        if len(timestamps) + cost > max_units:
            limiter._requests[key] = timestamps
            limiter._requests.move_to_end(key)
            # Tempo ate liberar unidades suficientes p/ este custo.
            freeing = timestamps[len(timestamps) + cost - max_units - 1]
            return False, max(1, int(freeing + window_seconds - now + 0.999))
        timestamps.extend([now] * cost)
        limiter._requests[key] = timestamps
        limiter._requests.move_to_end(key)
        return True, 0
# Beta 136: hash dummy compartilhado — rotas que conferem senha
# fora do login (troca/reset/delete) pagam o mesmo custo quando a
# verificacao e barata (legado/malformado), sem vazar o formato
# pelo relogio. Gerado 1x na importacao, como era no auth.py.
def _make_dummy_hash():
    import secrets as _secrets
    from werkzeug.security import generate_password_hash
    return generate_password_hash(_secrets.token_hex(16), method=PASSWORD_HASH_METHOD)
DUMMY_PASSWORD_HASH = _make_dummy_hash()


class LoginThrottle:
    """Bloqueio temporário após falhas de login (força bruta).

    Conta falhas por (IP, usuário), por usuário e por IP. Em memória; para
    vários servidores troque por Redis mantendo a mesma interface.

    Beta 137 (500#20): backoff por reincidência (strikes), sem sleep
    em requisição nenhuma — quem espera é o relógio, não a thread.
    Cada balde que já bloqueou e volta a falhar depois de liberado
    dobra a janela de contagem (15 min -> 30 -> 60 -> teto de 2 h):
    uma falha nova logo após a liberação rebloqueia na hora, porque
    as falhas antigas ainda estão dentro da janela dobrada. Strike
    sem falha nova por mais de 2 h após o fim do episódio expira
    (typo isolado meses depois não herda o castigo). Login com
    sucesso zera falhas E strikes dos baldes por usuário e por
    (IP, usuário); o balde por IP segue sem zerar (Beta 129: senão o
    sprayer reseta o próprio teto logando na conta dele).
    """

    PER_IP_USER_LIMIT = 5
    PER_USER_LIMIT = 20
    # Beta 129 (500#15): teto global de falhas por IP (password
    # spraying: 1 senha comum contra muitos nicks nunca batia nos
    # baldes por par/usuario). 60/15min fica acima de NAT/escola.
    PER_IP_LIMIT = 60
    WINDOW_SECONDS = 15 * 60
    # Beta 137 (500#20): teto do backoff — janela nunca passa de 2 h.
    MAX_WINDOW_SECONDS = 2 * 60 * 60
    # Beta 72: teto rígido de chaves, como no InMemoryRateLimiter.
    MAX_KEYS = 20000
    _EVICT_BATCH = 256

    def __init__(self):
        self._failures = OrderedDict()
        # Beta 137 (500#20): chave -> [strikes, fim_do_episodio].
        # fim_do_episodio é o instante em que o bloqueio atual (ou o
        # horizonte do strike, se ainda não rebloqueou) termina; falha
        # depois dele é reincidência e dobra a janela.
        self._strikes = OrderedDict()
        self._lock = Lock()
        self._last_cleanup = time.monotonic()  # Beta 111 (#205)

    @staticmethod
    def _keys(ip: str, username: str):
        # Beta 117 (500#17): NFC+casefold como o login (strasse = straße).
        import unicodedata as _ud
        name = _ud.normalize('NFC', username.strip()).casefold() if isinstance(username, str) else ''
        return (f"ipu:{ip}:{name}", f"u:{name}", f"ip:{ip}")

    def _limits(self):
        return (self.PER_IP_USER_LIMIT, self.PER_USER_LIMIT, self.PER_IP_LIMIT)

    def _window_for(self, strikes: int) -> int:
        # Beta 137 (500#20): 1o bloqueio 15 min, reincidencia dobra
        # ate o teto de 2 h (expoente limitado p/ nao explodir).
        if strikes <= 1:
            return self.WINDOW_SECONDS
        return min(self.WINDOW_SECONDS * (2 ** min(strikes - 1, 3)),
                   self.MAX_WINDOW_SECONDS)

    def _strike_state(self, key: str, now: float):
        """Strike vivo da chave ou None (expirado some aqui)."""
        state = self._strikes.get(key)
        if state is None:
            return None
        # Sem falha nova por 2 h apos o fim do episodio, o strike
        # expira: reincidencia e falhar de novo logo apos liberar,
        # nao um typo isolado muito depois.
        if now > state[1] + self.MAX_WINDOW_SECONDS:
            self._strikes.pop(key, None)
            return None
        return state

    def _window(self, key: str, now: float) -> int:
        state = self._strike_state(key, now)
        return self._window_for(state[0]) if state else self.WINDOW_SECONDS

    def _retained(self, key: str, now: float):
        """Falhas guardadas do balde, podadas so pelo teto de retencao.

        Beta 137 (500#20): quem ja tem strike guarda as falhas ate a
        janela da PROXIMA reincidencia (dobrada). Sem isso, o
        is_blocked logo apos a liberacao podava as falhas antigas na
        janela velha e a falha nova contava sozinha — o backoff nunca
        rebloqueava no fluxo real (is_blocked vem antes do
        record_failure no login). Contar continua sendo na janela
        atual (_recent); reter e so nao jogar fora cedo demais."""
        state = self._strike_state(key, now)
        retain = self._window_for(state[0] + 1) if state else self.WINDOW_SECONDS
        kept = [t for t in self._failures.get(key, []) if t > now - retain]
        if kept:
            self._failures[key] = kept
            self._failures.move_to_end(key)
        else:
            self._failures.pop(key, None)
        return kept

    def _recent(self, key: str, now: float, window: int = None):
        if window is None:
            window = self._window(key, now)
        return [t for t in self._retained(key, now) if t > now - window]

    def is_blocked(self, ip: str, username: str) -> bool:
        now = time.monotonic()  # Beta 111 (#205)
        with self._lock:
            return any(len(self._recent(key, now)) >= limit
                       for key, limit in zip(self._keys(ip, username), self._limits()))

    def retry_after(self, ip: str, username: str) -> int:
        # Beta 129 (500#15): segundos ate o balde que bloqueia liberar
        # vaga (p/ header Retry-After do 429 de login). Beta 137
        # (500#20): a vaga libera no fim da janela DO BALDE (dobrada
        # na reincidencia), nao mais sempre em 15 min.
        now = time.monotonic()
        wait = 0
        with self._lock:
            for key, limit in zip(self._keys(ip, username), self._limits()):
                window = self._window(key, now)
                recent = self._recent(key, now, window)
                if len(recent) >= limit:
                    freeing = recent[len(recent) - limit]
                    wait = max(wait, int(freeing + window - now + 0.999))
        return max(0, wait)

    def record_failure(self, ip: str, username: str) -> None:
        now = time.monotonic()  # Beta 111 (#205)
        with self._lock:
            # Beta 72: limpeza por idade só no relógio; acima do teto,
            # descarta as chaves menos recentes em lote (sem varrer tudo
            # a cada falha, como acontecia com len > 20000). Beta 137
            # (500#20): a idade de corte e a janela de cada balde
            # (ate 2 h no backoff) e strike expirado sai junto.
            if now - self._last_cleanup > 300:
                self._last_cleanup = now
                self._failures = OrderedDict(
                    (k, v) for k, v in self._failures.items()
                    if v and v[-1] > now - self.MAX_WINDOW_SECONDS)
                for key in list(self._strikes):
                    self._strike_state(key, now)  # expira os vencidos
            for key, limit in zip(self._keys(ip, username), self._limits()):
                if key not in self._failures:
                    while len(self._failures) >= self.MAX_KEYS:
                        for _ in range(min(self._EVICT_BATCH, len(self._failures))):
                            evicted, _ = self._failures.popitem(last=False)
                            self._strikes.pop(evicted, None)
                state = self._strike_state(key, now)
                if state is not None and now >= state[1]:
                    # Beta 137 (500#20): falhou de novo depois de o
                    # episodio anterior liberar = reincidencia: strike
                    # sobe e a janela dobra (teto 2 h) ANTES de podar,
                    # para as falhas antigas ainda contarem e o
                    # rebloqueio ser imediato. Falha durante o bloqueio
                    # nao sobe strike (senao martelar o 429 escalava
                    # sozinho sem nunca liberar).
                    state[0] += 1
                    state[1] = now + self._window_for(state[0])
                    self._strikes.move_to_end(key)
                window = self._window(key, now)
                kept = self._retained(key, now)
                kept.append(now)
                self._failures[key] = kept
                self._failures.move_to_end(key)
                recent = [t for t in kept if t > now - window]
                if len(recent) >= limit:
                    # Episodio de bloqueio: registra strike (1o) e o
                    # fim real (quando a vaga libera). Em rebloqueio o
                    # strike ja subiu acima; aqui so ajusta o fim.
                    freeing = recent[len(recent) - limit]
                    if state is None:
                        state = [1, freeing + window]
                        self._strikes[key] = state
                    else:
                        state[1] = freeing + window
                    self._strikes.move_to_end(key)

    def reset(self, ip: str, username: str) -> None:
        with self._lock:
            # Beta 80: o reset só roda após login BEM-SUCEDIDO — limpar
            # também a chave global por usuário. Antes ela nunca era
            # zerada: 19 falhas distribuídas de um atacante + 1 erro de
            # digitação da vítima travavam o login legítimo por 15 min,
            # repetível a cada janela (DoS de login barato).
            # Beta 137 (500#20): sucesso zera tambem os strikes desses
            # baldes — quem provou a senha nao carrega backoff.
            ip_user_key, user_key, _ip_key = self._keys(ip, username)
            for key in (ip_user_key, user_key):
                self._failures.pop(key, None)
                self._strikes.pop(key, None)
            # Beta 129 (500#15): o balde por IP NAO zera no sucesso —
            # senao o sprayer reseta o proprio teto logando na conta dele.

login_throttle = LoginThrottle()
recovery_throttle = LoginThrottle()  # Ciclo 2: separado do login

def same_origin_guard():
    if request.method in {'GET', 'HEAD', 'OPTIONS'}:
        return None
    if request.headers.get('Sec-Fetch-Site', '').lower() == 'cross-site':
        return jsonify({"error": "Requisição entre sites bloqueada."}), 403
    origin = request.headers.get('Origin')
    if not origin:
        return None
    try:
        parsed_origin = urlsplit(origin)
    except ValueError:
        return jsonify({"error": "Origem da requisição inválida."}), 403
    # Beta 129 (500#46): em requisicao segura, Origin http e downgrade
    # de origem — nao passa mesmo com o host certo. Dev local http segue.
    if parsed_origin.scheme not in {'http', 'https'} or parsed_origin.netloc.lower() != request.host.lower() or \
            (request.is_secure and parsed_origin.scheme != 'https'):
        return jsonify({"error": "Origem da requisição inválida."}), 403
    return None

# Beta 135 (500#18): rotas sensiveis autenticadas ganham balde por
# IP ALÉM do balde por conta, mesmo sem by_ip=True no decorador.
# Antes a chave era so "username": trocar de conta (login/logout ou
# alts) nascia com balde zerado e o teto de troca de senha, sair de
# todos, reset e exclusao nunca batia para quem martelava do mesmo
# IP. O teto do IP e folgado (4x o da conta) para nao punir NAT de
# familia/escola, onde varias contas legitimas dividem o endereco.
# A lista vive aqui porque reset/delete estao em blueprints/user.py:
# o decorador central cobre todas sem cada rota precisar lembrar.
_IP_BUCKET_SENSITIVE_ENDPOINTS = frozenset({
    'auth.change_password', 'auth.logout_all', 'auth.logout',
    'auth.generate_recovery_code', 'auth.revoke_recovery_code',
    'user.reset_account', 'user.delete_account',
    'google_login', 'google_callback',
})
_IP_BUCKET_FACTOR = 4


def rate_limit(max_requests: int, window_seconds: int = 60, by_ip: bool = False):
    # Beta 121 (anti-farm de alts): com by_ip, o IP tem balde PRÓPRIO,
    # além do balde do usuário. Antes a chave era "username ou IP":
    # cadastrar em cadeia trocava a sessão a cada conta e cada chave
    # nova nascia zerada — o limite de cadastro/login/promo nunca
    # batia e cada alt cunhava as 100 moedas iniciais. Juntar IP e
    # username numa chave só também não resolve (a chave muda junto);
    # os dois baldes precisam caber. Só nas rotas sensíveis a farm
    # (cadastro, login, promo): nas demais, IP compartilhado (NAT,
    # família, escola) puniria quem não tem nada a ver com o abuso.
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            ip = request.remote_addr or 'unknown'
            who = session.get('username') or ip
            # Baldes (chave, teto): conta sempre; IP quando by_ip
            # (mesmo teto, anti-farm) ou rota sensivel (teto 4x,
            # 500#18). Sem sessao, who ja e o IP e o balde extra so
            # duplicaria a contagem — nesse caso fica um balde so.
            buckets = [(f"{who}:{request.endpoint}", max_requests)]
            if by_ip:
                buckets.append((f"ip:{ip}:{request.endpoint}", max_requests))
            elif request.endpoint in _IP_BUCKET_SENSITIVE_ENDPOINTS \
                    and session.get('username'):
                buckets.append((f"ip:{ip}:{request.endpoint}",
                                max_requests * _IP_BUCKET_FACTOR))
            # Espia os baldes antes de registrar em qualquer um:
            # requisição recusada não consome vaga do outro balde.
            blocked = [key for key, limit in buckets
                       if limiter.peek_count(key, window_seconds) >= limit]
            if blocked or not all(
                    limiter.is_allowed(key, limit, window_seconds)
                    for key, limit in buckets):
                # Beta 129 (500#70): log sem username/IP da chave.
                record_counter('rate_limit')  # Beta 226 (500#220)
                logger.warning("Rate limit exceeded for %s", request.endpoint)
                response = jsonify({
                    "error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."
                })
                # Beta 115 (MELHORIAS_500 #19): tempo real até liberar vaga,
                # não a janela inteira.
                response.headers['Retry-After'] = str(max(
                    limiter.retry_after(key, limit, window_seconds)
                    for key, limit in buckets) or window_seconds)
                return response, 429
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def get_csrf_token() -> str:
    token = session.get('_csrf_token')
    if not isinstance(token, str) or len(token) < 32:
        token = secrets.token_urlsafe(32)
        session['_csrf_token'] = token
    return token


def csrf_guard():
    """Exige token CSRF em escrita autenticada; login/cadastro ficam fora."""
    if request.method in {'GET', 'HEAD', 'OPTIONS'}:
        return None
    # Beta 129 (500#31): logout isento — aba velha com token anterior a
    # restauracao remember nao conseguia sair (403). O same-origin
    # roda antes; logout_all/senha continuam exigindo token.
    if request.endpoint in {'auth.login', 'auth.register', 'auth.logout', 'auth.recovery_reset', 'google_login', 'google_callback', 'csp_report'}:  # Beta 141; Ciclo 2 reset publico
        return None
    if not session.get('username'):
        return None
    expected = session.get('_csrf_token')
    supplied = request.headers.get('X-CSRF-Token', '')
    # Beta 87 (D4): compare_digest(str, str) só aceita ASCII — token com
    # byte >=0x80 virava TypeError/500. Compara em bytes (403, sem stack).
    if not expected or not supplied or not hmac.compare_digest(
            str(expected).encode('utf-8', 'surrogatepass'),
            str(supplied).encode('utf-8', 'surrogatepass')):
        return jsonify({"error": "Sessão expirada ou token de segurança ausente. Recarregue a página."}), 403
    return None


# Beta 295 (item 3): cache do gzip de estaticos por arquivo. Sem ele,
# cada abertura recomprimia puzzles/studies/i18n inteiros. A chave
# inclui tamanho + ETag/Last-Modified: arquivo trocado nao serve
# gzip velho. Teto pequeno, processo unico (Render 1 instancia).
_STATIC_GZIP_CACHE = {}
_STATIC_GZIP_CACHE_LOCK = Lock()
_STATIC_GZIP_CACHE_MAX = 64
_STATIC_GZIP_EXTENSIONS = ('.js', '.css', '.svg')
# Ciclo 16: maior sufixo beta<versao>cN ja emitido por alguma
# classe de asset. Sobe junto do bump de cache de ciclo (ver
# apply_security_headers); sufixo acima dele e futuro/forjado.
# Beta 350: nenhum beta350cN emitido ainda -- teto segue 0
# (senao beta350c1..c15 ganhariam immutable antes de existir).
_STATIC_CACHE_MAX_CYCLE = 0


def _gzip_static_body(path, response, body):
    """Gzip de estatico com cache; None se nao vale comprimir."""
    key = (path, len(body), response.headers.get('ETag', ''),
           response.headers.get('Last-Modified', ''))
    with _STATIC_GZIP_CACHE_LOCK:
        cached = _STATIC_GZIP_CACHE.get(key)
    if cached is not None:
        return cached
    compressed = gzip.compress(body, compresslevel=6)
    if len(compressed) >= len(body):
        return None
    with _STATIC_GZIP_CACHE_LOCK:
        if len(_STATIC_GZIP_CACHE) >= _STATIC_GZIP_CACHE_MAX:
            _STATIC_GZIP_CACHE.clear()
        _STATIC_GZIP_CACHE[key] = compressed
    return compressed


def apply_security_headers(response):
    """
    Aplica os Security Headers recomendados pela OWASP e NIST.
    """
    csp = (
        "default-src 'self'; "
        # Beta 129 (500#47): caminhos exatos dos CDN conhecidos (antes
        # a origem inteira) e img-src sem https: aberto (avatar e
        # data:, preview e blob:, pecas sao locais). Beta 293: Tailwind
        # virou CSS estatico local, saiu da CSP. unsafe-inline segue.
        "script-src 'self' 'unsafe-inline' "
        "https://code.jquery.com/jquery-3.7.1.min.js "
        "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.js "
        "https://cdnjs.cloudflare.com/ajax/libs/chess.js/0.10.2/chess.js "
        # Beta 139 (300#221): fallback do chess.js se o cdnjs cair
        "https://cdn.jsdelivr.net/npm/chess.js@0.10.2/chess.js "
        "https://cdn.jsdelivr.net/npm/canvas-confetti@1.9.4/dist/confetti.browser.min.js; "
        "style-src 'self' 'unsafe-inline' "
        "https://unpkg.com/@chrisoakman/chessboardjs@1.0.0/dist/chessboard-1.0.0.min.css; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "worker-src 'self'; "  # Beta 136 (500#60): nenhum Worker no cliente; blob: so servia a XSS
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; "
        # Beta 99 (500#48): manifest/frame fechados; upgrade-insecure só
        # entra em resposta HTTPS (abaixo), para não quebrar dev local.
        "manifest-src 'self'; frame-src 'none'; "
        # Beta 141 (500#48): violacao de CSP vira relatorio p/ o
        # proprio servidor (report-to moderno + report-uri legado).
        "report-to csp-endpoint; report-uri /csp-report;"
    )
    if request.is_secure:  # Beta 129: ProxyFix ja reflete o proto; header cru era forjavel fora do proxy
        csp += " upgrade-insecure-requests;"
    response.headers['Content-Security-Policy'] = csp
    response.headers['Reporting-Endpoints'] = 'csp-endpoint="/csp-report"'  # Beta 141 (500#48)
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy'] = (
        'geolocation=(), camera=(), microphone=(), payment=(), usb=(), '
        'serial=(), bluetooth=(), midi=(), accelerometer=(), gyroscope=(), '
        'magnetometer=()')  # Beta 99 (500#49)
    response.headers['Cross-Origin-Opener-Policy'] = 'same-origin-allow-popups'
    # Beta 99 (500#50): recurso nosso não é embutível por outro site.
    response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    response.headers['X-Permitted-Cross-Domain-Policies'] = 'none'
    response.headers['Server'] = 'Capybara'
    if request.is_secure:  # Beta 129: ProxyFix ja reflete o proto; header cru era forjavel fora do proxy
        # Beta 130 (500#51): sem 'preload' de proposito — preload exige
        # submissao a lista dos navegadores e HTTPS em TODOS os
        # subdominios, e sair da lista demora meses. includeSubDomains
        # ja protege quem visita; preload e decisao de dominio do Gabriel.
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    if not request.path.startswith('/static/'):
        # Beta 99 (500#52): nao sobrescreve cache que a rota definiu
        # (assetlinks/legais publicos); sem header proprio, no-store.
        response.headers.setdefault('Cache-Control', 'no-store')
    if request.path.startswith('/static/'):
        # Assets versionados por query na beta; cache longo acelera muito
        # no celular. Beta 99 (500#52): immutable SÓ com ?v= — sem versão,
        # cache curto para uma troca de arquivo não ficar presa 7 dias.
        # Beta 140: immutable so com ?v=beta<versao atual> — ?v= qualquer
        # (beta velha/forjada) nao congela o arquivo por 7 dias.
        # Ciclo 15: o sufixo de ciclo beta339cN (assets tocados sem
        # subir a beta) e a mesma versao — o SW ja trata assim
        # (regex ^beta<versao>(c\d+)?$ em static/sw.js) e o servidor
        # discordava, caindo p/ max-age=3600 e rebaixando o boot de
        # hora em hora. Mesma regex aqui, nada alem dela: versao
        # velha/forjada/sem ?v= segue no cache curto.
        # Ciclo 16 (adversarial P3): immutable so em 200 de verdade
        # e so ate o ciclo atual — erro/redirect/206/304 com
        # ?v=beta339cN ganhava 7 dias sem revalidar (asset
        # inexistente redireciona p/ '/' com immutable; pre-pedido
        # envenenava a URL do cN futuro em cache compartilhado) e
        # c16+/c999/c0 (nunca emitidos; maior emitido hoje e c15)
        # tambem. Quem subir o sufixo de uma classe de asset p/
        # cN novo sobe _STATIC_CACHE_MAX_CYCLE junto na mesma
        # entrega, senao o asset novo fica no cache curto
        # (fail-safe, nunca o contrario). Na Beta 350 o teto e 0:
        # nenhum sufixo de ciclo emitido ainda.
        _beta = re.search(r'beta\.(\d+)', APP_VERSION or '')
        _versioned = re.fullmatch(
            rf'beta{_beta.group(1)}(?:c(\d+))?',
            request.args.get('v') or '') if _beta else None
        _cycle = _versioned.group(1) if _versioned else None
        if response.status_code == 200 and _versioned and (
                _cycle is None or (
                    len(_cycle) <= 2
                    and _cycle == str(int(_cycle))
                    and 1 <= int(_cycle) <= _STATIC_CACHE_MAX_CYCLE)):
            response.headers['Cache-Control'] = 'public, max-age=604800, immutable'
        else:
            response.headers['Cache-Control'] = 'public, max-age=3600'
    # Beta 293 (item 6): gzip no Flask. Nem o app nem o gunicorn
    # comprimiam; o HTML de ~1,2 MB e os i18n iam crus. So texto
    # grande, so com Accept-Encoding, nunca streaming/SSE
    # (direct_passthrough) nem resposta ja codificada.
    # Beta 295 (item 3): a condicao acima excluia TODO /static/
    # (send_file usa direct_passthrough), entao puzzles/studies/
    # tailwind/i18n iam crus mesmo com Accept-Encoding: gzip -- a
    # hospedagem tambem nao comprime (conferido no site no ar).
    # Estatico de texto (.js/.css/.svg) com status 200 sai do
    # passthrough e comprime com cache por arquivo. Nunca 206,
    # nunca Range, nunca ja codificado.
    # Beta 348 (latencia): /sw.js sai da raiz (escopo do service
    # worker) e escapava do gzip de estatico -- 13,5 KB crus a cada
    # checagem de atualizacao. Mesmo caminho/cache dos .js de
    # /static/; Cache-Control no-store e Service-Worker-Allowed da
    # rota nao mudam.
    _is_static_text = (
        (request.path.startswith('/static/')
         and request.path.lower().endswith(_STATIC_GZIP_EXTENSIONS))
        or request.path == '/sw.js')
    if (response.status_code == 200
            and 'gzip' in request.headers.get('Accept-Encoding', '')
            and 'Content-Encoding' not in response.headers
            and 'Content-Range' not in response.headers
            and 'Range' not in request.headers
            and response.mimetype != 'text/event-stream'
            and (_is_static_text
                 or (not response.direct_passthrough
                     and (response.mimetype.startswith('text/')
                          or response.mimetype in ('application/json',
                                                   'application/javascript'))))):
        if _is_static_text:
            response.direct_passthrough = False
        body = response.get_data()
        if len(body) > 1024:
            compressed = (_gzip_static_body(request.path, response, body)
                          if _is_static_text
                          else gzip.compress(body, compresslevel=6))
            if compressed is not None and len(compressed) < len(body):
                response.set_data(compressed)
                response.headers['Content-Encoding'] = 'gzip'
                response.headers['Content-Length'] = str(len(compressed))
                _vary = response.headers.get('Vary', '')
                if 'accept-encoding' not in _vary.lower():
                    response.headers['Vary'] = (
                        f'{_vary}, Accept-Encoding' if _vary
                        else 'Accept-Encoding')
                response.headers.pop('ETag', None)
    return response

# Beta 120: esqueleto confusável único (anti-homóglifo). NFKC dobra
# largura cheia/matemático/circulado ('ａｄｍｉｎ' -> 'admin'); o mapa
# dobra os sósias cirílicos/gregos e afins mais comuns para a letra
# latina que imitam. NÃO bane alfabeto nenhum: nome cirílico/grego
# legítimo só é recusado quando o esqueleto colide com nome reservado
# ou já existente (quem chama compara esqueletos, não o texto cru).
# As chaves são minúsculas porque o esqueleto passa por casefold antes.
_CONFUSABLE_MAP = {
    # Cirílico (а е о р с у х são idênticos ao latino na maioria das fontes)
    'а': 'a', 'е': 'e', 'о': 'o', 'р': 'p', 'с': 'c', 'у': 'y', 'х': 'x',
    'к': 'k', 'м': 'm', 'н': 'h', 'т': 't', 'в': 'b', 'г': 'r', 'і': 'i',
    'ї': 'i', 'ј': 'j', 'ѕ': 's', 'һ': 'h', 'ԁ': 'd', 'ӏ': 'l', 'ғ': 'f',
    'қ': 'k', 'ң': 'h', 'ү': 'y', 'ұ': 'y', 'ҙ': 'z', 'җ': 'x', 'ҟ': 'k',
    'ҥ': 'h', 'ҧ': 'n', 'ҩ': 'o', 'ҭ': 't', 'ҵ': 'u', 'ҽ': 'e',
    'ҿ': 'e', 'ӑ': 'a', 'ӗ': 'e', 'ӛ': 'o', 'ӟ': 'z', 'ӡ': 'z',
    'ӥ': 'i', 'ӧ': 'o', 'ӫ': 'o', 'ӭ': 'e', 'ӱ': 'y', 'ӳ': 'y', 'ӵ': 'y',
    'ӹ': 'y', 'ԍ': 'o', 'ԑ': 'e', 'ԓ': 'l', 'ԕ': 'o', 'ԗ': 'o', 'ԙ': 'o',
    'ԛ': 'q', 'ԝ': 'w', 'ԟ': 'k', 'ԡ': 'l', 'ԣ': 'r', 'ԥ': 'p', 'ԧ': 'n',
    'ԩ': 'o', 'ԫ': 'o', 'ԭ': 'o', 'ԯ': 'o', 'Ա': 'a', 'Բ': 'b', 'Գ': 'r',
    'Դ': 'd', 'Ե': 'e', 'Զ': 'z', 'Է': 'e', 'Ը': 'e', 'Թ': 'o', 'Ժ': 'x',
    'Ի': 'i', 'Լ': 'l', 'Խ': 'x', 'Ծ': 'u', 'Կ': 'k', 'Հ': 'h', 'Ձ': 'q',
    'Ղ': 'n', 'Ճ': 'j', 'Մ': 'm', 'Յ': 'y', 'Ն': 'n', 'Շ': 'w', 'Ո': 'n',
    'Չ': 'u', 'Պ': 'a', 'Ջ': 'j', 'Ռ': 'r', 'Ս': 'u', 'Վ': 'v', 'Տ': 't',
    'Ր': 'r', 'Ց': 'g', 'Ւ': 'u', 'Փ': 'p', 'Ք': 'p', 'Օ': 'o', 'Ֆ': 'f',
    'ա': 'a', 'բ': 'b', 'գ': 'r', 'դ': 'd', 'ե': 'e', 'զ': 'z', 'է': 'e',
    'ը': 'e', 'թ': 'o', 'ժ': 'x', 'ի': 'i', 'լ': 'l', 'խ': 'x', 'ծ': 'u',
    'կ': 'k', 'հ': 'h', 'ձ': 'q', 'ղ': 'n', 'ճ': 'j', 'մ': 'm', 'յ': 'y',
    'ն': 'n', 'շ': 'w', 'ո': 'n', 'չ': 'u', 'պ': 'a', 'ջ': 'j', 'ռ': 'r',
    'ս': 'u', 'վ': 'v', 'տ': 't', 'ր': 'r', 'ց': 'g', 'ւ': 'u', 'փ': 'p',
    'ք': 'p', 'օ': 'o', 'ֆ': 'f',
    # Grego (ο ρ τ χ κ ν ι são sósias diretos)
    'α': 'a', 'β': 'b', 'γ': 'y', 'δ': 'd', 'ε': 'e', 'ζ': 'z', 'η': 'n',
    'θ': 'o', 'ι': 'i', 'κ': 'k', 'λ': 'l', 'μ': 'u', 'ν': 'v', 'ξ': 'x',
    'ο': 'o', 'π': 'n', 'ρ': 'p', 'σ': 'o', 'ς': 'c', 'τ': 't', 'υ': 'u',
    'φ': 'o', 'χ': 'x', 'ψ': 'y', 'ω': 'w', 'ϲ': 'c', 'ϳ': 'j', 'ϰ': 'k',
    'ϱ': 'p', 'ϵ': 'e', 'ϸ': 'w', 'Ϲ': 'c', 'Ͻ': 'c', 'Ͼ': 'c', 'Ͽ': 'c',
    'Ϳ': 'j', 'ἀ': 'a', 'ἁ': 'a', 'ἂ': 'a', 'ἃ': 'a', 'ἄ': 'a', 'ἅ': 'a',
    'ἆ': 'a', 'ἇ': 'a', 'ἐ': 'e', 'ἑ': 'e', 'ἒ': 'e', 'ἓ': 'e', 'ἔ': 'e',
    'ἕ': 'e', 'ἠ': 'n', 'ἡ': 'n', 'ἢ': 'n', 'ἣ': 'n', 'ἤ': 'n', 'ἥ': 'n',
    'ἦ': 'n', 'ἧ': 'n', 'ἰ': 'i', 'ἱ': 'i', 'ἲ': 'i', 'ἳ': 'i', 'ἴ': 'i',
    'ἵ': 'i', 'ἶ': 'i', 'ἷ': 'i', 'ὀ': 'o', 'ὁ': 'o', 'ὂ': 'o', 'ὃ': 'o',
    'ὄ': 'o', 'ὅ': 'o', 'ὐ': 'u', 'ὑ': 'u', 'ὒ': 'u', 'ὓ': 'u', 'ὔ': 'u',
    'ὕ': 'u', 'ὖ': 'u', 'ὗ': 'u', 'ὠ': 'w', 'ὡ': 'w', 'ὢ': 'w', 'ὣ': 'w',
    'ὤ': 'w', 'ὥ': 'w', 'ὦ': 'w', 'ὧ': 'w', 'ὰ': 'a', 'ά': 'a', 'ὲ': 'e',
    'έ': 'e', 'ὴ': 'n', 'ή': 'n', 'ὶ': 'i', 'ί': 'i', 'ὸ': 'o', 'ό': 'o',
    'ὺ': 'u', 'ύ': 'u', 'ὼ': 'w', 'ώ': 'w', 'ᾀ': 'a', 'ᾁ': 'a', 'ᾂ': 'a',
    'ᾃ': 'a', 'ᾄ': 'a', 'ᾅ': 'a', 'ᾆ': 'a', 'ᾇ': 'a', 'ᾐ': 'n', 'ᾑ': 'n',
    'ᾒ': 'n', 'ᾓ': 'n', 'ᾔ': 'n', 'ᾕ': 'n', 'ᾖ': 'n', 'ᾗ': 'n', 'ᾠ': 'w',
    'ᾡ': 'w', 'ᾢ': 'w', 'ᾣ': 'w', 'ᾤ': 'w', 'ᾥ': 'w', 'ᾦ': 'w', 'ᾧ': 'w',
    'ᾰ': 'a', 'ᾱ': 'a', 'ᾲ': 'a', 'ᾳ': 'a', 'ᾴ': 'a', 'ᾶ': 'a', 'ᾷ': 'a',
    'ῂ': 'n', 'ῃ': 'n', 'ῄ': 'n', 'ῆ': 'n', 'ῇ': 'n', 'ῐ': 'i', 'ῑ': 'i',
    'ῒ': 'i', 'ΐ': 'i', 'ῖ': 'i', 'ῗ': 'i', 'ῠ': 'u', 'ῡ': 'u', 'ῢ': 'u',
    'ΰ': 'u', 'ῦ': 'u', 'ῧ': 'u', 'ῲ': 'w', 'ῳ': 'w', 'ῴ': 'w', 'ῶ': 'w',
    'ῷ': 'w',
    # Afins latinos/cherokee que imitam letra comum
    'ı': 'i', 'ſ': 's', 'ƒ': 'f', 'ℓ': 'l', '℮': 'e', 'ℯ': 'e', 'ℴ': 'o',
    'Ꭺ': 'a', 'Ꭱ': 'r', 'Ꭲ': 'i', 'Ꮇ': 'w', 'Ꮐ': 'n', 'Ꮟ': 'i',
    'Ꮪ': 'd', 'Ꮲ': 'p', 'Ꮼ': 'w', 'Ᏸ': 'y', 'ᏸ': 'y', 'Ᏼ': 'y',
    # Beta 121: sósias latinos (IPA e small-caps) que o NFKC NÃO dobra
    # — 'ɑdmin', 'ɡabriel', 'admɪn' e 'ᴀᴅᴍɪɴ' passavam pelo esqueleto
    # como nomes diferentes do reservado/existente. Small-caps de
    # a–z inteiras (o alfabeto fonético não tem todas; ꜰ/ꜱ completam).
    'ɑ': 'a', 'ɐ': 'a', 'ɒ': 'a', 'ɓ': 'b', 'ʙ': 'b', 'ɔ': 'c',
    'ɕ': 'c', 'ɗ': 'd', 'ɖ': 'd', 'ə': 'e', 'ɚ': 'e', 'ɘ': 'e',
    'ɜ': 'e', 'ɞ': 'e', 'ɟ': 'j', 'ɡ': 'g', 'ɠ': 'g', 'ɢ': 'g',
    'ɣ': 'y', 'ɤ': 'o', 'ɥ': 'h', 'ɦ': 'h', 'ɧ': 'h', 'ɨ': 'i',
    'ɩ': 'i', 'ɪ': 'i', 'ɫ': 'l', 'ɬ': 'l', 'ɭ': 'l', 'ʟ': 'l',
    'ɱ': 'm', 'ɲ': 'n', 'ɳ': 'n', 'ŋ': 'n', 'ɴ': 'n', 'ɵ': 'o',
    'ɶ': 'o', 'ɸ': 'o', 'ɹ': 'r', 'ɻ': 'r', 'ɽ': 'r', 'ʀ': 'r',
    'ʁ': 'r', 'ʂ': 's', 'ʃ': 's', 'ʄ': 'j', 'ʅ': 'l', 'ʆ': 's',
    'ʇ': 't', 'ʈ': 't', 'ʊ': 'u', 'ʋ': 'v', 'ʌ': 'v', 'ʍ': 'w',
    'ʎ': 'y', 'ʏ': 'y', 'ʐ': 'z', 'ʑ': 'z', 'ʒ': 'z', 'ʓ': 'z',
    'ᴀ': 'a', 'ᴁ': 'a', 'ᴂ': 'a', 'ᴃ': 'b', 'ᴄ': 'c', 'ᴅ': 'd',
    'ᴆ': 'd', 'ᴇ': 'e', 'ꜰ': 'f', 'ʜ': 'h', 'ᴉ': 'i', 'ᴊ': 'j',
    'ᴋ': 'k', 'ᴌ': 'l', 'ᴍ': 'm', 'ᴎ': 'n', 'ᴏ': 'o', 'ᴐ': 'o',
    'ᴘ': 'p', 'ᴙ': 'r', 'ꜱ': 's', 'ᴛ': 't', 'ᴜ': 'u', 'ᴠ': 'v',
    'ᴡ': 'w', 'ᴢ': 'z', 'ᴣ': 'z', 'ᴤ': 's', 'ᴥ': 'o',
    'ᴦ': 'r', 'ᴧ': 'l', 'ᴨ': 'n', 'ᴩ': 'p', 'ᴪ': 'o', 'ᴫ': 'o',
    'ᴬ': 'a', 'ᴭ': 'a', 'ᴮ': 'b', 'ᴯ': 'b', 'ᴰ': 'd', 'ᴱ': 'e',
    'ᴲ': 'e', 'ᴳ': 'g', 'ᴴ': 'h', 'ᴵ': 'i', 'ᴶ': 'j', 'ᴷ': 'k',
    'ᴸ': 'l', 'ᴹ': 'm', 'ᴺ': 'n', 'ᴼ': 'o', 'ᴾ': 'p', 'ᴿ': 'r',
    'ᵀ': 't', 'ᵁ': 'u', 'ᵂ': 'w', 'ᵃ': 'a', 'ᵄ': 'a', 'ᵅ': 'a',
    'ᵆ': 'a', 'ᵇ': 'b', 'ᶜ': 'c', 'ᵈ': 'd', 'ᵉ': 'e', 'ᶠ': 'f',
    'ᵍ': 'g', 'ʰ': 'h', 'ⁱ': 'i', 'ʲ': 'j', 'ᵏ': 'k', 'ˡ': 'l',
    'ᵐ': 'm', 'ⁿ': 'n', 'ᵒ': 'o', 'ᵖ': 'p', 'ʳ': 'r', 'ˢ': 's',
    'ᵗ': 't', 'ᵘ': 'u', 'ᵛ': 'v', 'ʷ': 'w', 'ˣ': 'x', 'ʸ': 'y',
    'ᶻ': 'z', 'ᶏ': 'a', 'ᶐ': 'a', 'ᶑ': 'd', 'ᶒ': 'e', 'ᶓ': 'e',
    'ᶔ': 'e', 'ᶕ': 'e', 'ᶖ': 'i', 'ᶗ': 'o', 'ᶘ': 'o', 'ᶙ': 'u',
    'ᶚ': 'u', 'ᶛ': 'x', 'ᶝ': 'c', 'ᶞ': 'f', 'ᶟ': 'f', 'ᶡ': 'g', 'ᶢ': 'g', 'ᶣ': 'h', 'ᶤ': 'i', 'ᶥ': 'i',
    'ᶦ': 'i', 'ᶧ': 'j', 'ᶨ': 'k', 'ᶩ': 'l', 'ᶪ': 'l', 'ᶫ': 'l',
    'ᶬ': 'm', 'ᶭ': 'm', 'ᶮ': 'n', 'ᶯ': 'n', 'ᶰ': 'n', 'ᶱ': 'o',
    'ᶲ': 'o', 'ᶳ': 's', 'ᶴ': 's', 'ᶵ': 't', 'ᶶ': 'u', 'ᶷ': 'u',
    'ᶸ': 'u', 'ᶹ': 'v', 'ᶺ': 'v', 'ᶼ': 'z', 'ᶽ': 'z',
    'ᶾ': 'z', 'ᶿ': 'o', 'ꬰ': 'a', 'ꬱ': 'a', 'ꬲ': 'a', 'ꬳ': 'a',
    'ꬴ': 'a', 'ꬵ': 'a', 'ꬶ': 'a', 'ꬷ': 'a', 'ꬸ': 'a', 'ꬹ': 'a',
    'ꬺ': 'a', 'ꬻ': 'a', 'ꬼ': 'a', 'ꬽ': 'a', 'ꬾ': 'a', 'ꬿ': 'a',
    'ꭰ': 'a', 'ꭱ': 'a', 'ꭲ': 't', 'ꭳ': 's', 'ꭴ': 'o', 'ꭵ': 'u',
    'ꭶ': 'v', 'ꭷ': 'w', 'ꭸ': 'x', 'ꭹ': 'y', 'ꭺ': 'z', 'ꭻ': 's',
    'ꭼ': 'e', 'ꭽ': 'e', 'ꭾ': 'o', 'ꭿ': 'o',
}

# Nomes reservados na forma de esqueleto (mesma lista do cadastro/perfil).
# Ciclo 11 (adversarial P2): nomes de equipe — num app em portugues
# com criancas, "suporte"/"moderador" e o nome que o golpista quer.
# Contas ja criadas com esses nomes nao sao tocadas (a regra so vale
# p/ cadastro/troca/clube novo; reenviar o nome atual segue passando
# onde a rota ja isenta reenvio).
RESERVED_NAME_SKELETONS = frozenset({
    'admin', 'administrador', 'sistema', 'system', 'capybara',
    'conta excluída',
    # Esqueletos de equipe (ciclos 11-16; integracao final 4a
    # rodada): funcionario novo nao nasce 'suporte'/'moderador'/
    # etc. (admin_api usa is_reserved_name) e jogador nao se
    # cadastra com esses nicks. Conta antiga intacta.
    'suporte', 'moderador', 'moderacao', 'moderação', 'mod',
    'staff', 'equipe', 'oficial', 'ajuda', 'capivara',
    'capivarao', 'capivarão',
})
# Ciclo 11: em nome composto (display/clube), token forte de equipe
# em qualquer posicao tambem e imitacao ("Suporte Oficial",
# "Capivara Oficial", "Moderacao Capybara"); token fraco so vale
# sozinho ou colado na marca ("Equipe Capybara"), p/ nao barrar
# "Equipe do Bairro"/"Ajuda no Xadrez".
RESERVED_NAME_TOKENS = frozenset({
    'admin', 'administrador', 'suporte', 'moderador', 'moderacao',
    'moderação', 'staff', 'oficial',
})
RESERVED_BRAND_TOKENS = frozenset({'capybara', 'capivara'})
RESERVED_BRAND_COMPANIONS = frozenset({'equipe', 'ajuda', 'mod'})
# Prefixos reservados (bot do sistema e convidado gerado pelo servidor).
RESERVED_NAME_PREFIXES = ('bot:', 'convidado_')


def confusable_skeleton(text) -> str:
    """Esqueleto visual de um nome para comparar colisão de homóglifo.

    NFKC (largura cheia, matemático, circulado) + casefold + mapa de
    sósias cirílicos/gregos. Acentos latinos são PRESERVADOS ('mariaé'
    e 'mariae' seguem nomes diferentes, como antes); acento sobre
    sósia dobra junto ('ά' -> 'á', colide com o 'á' latino)."""
    if not isinstance(text, str):
        return ''
    folded = unicodedata.normalize('NFKC', text).casefold()
    # NFKD separa o acento da base para o mapa pegar a base; o NFC
    # final recompõe ('а' + acento combinante vira 'á').
    decomposed = unicodedata.normalize('NFKD', folded)
    mapped = ''.join(_CONFUSABLE_MAP.get(ch, ch) for ch in decomposed)
    # Beta 136 (500#267): espaco duplo nao cria nome 'diferente' —
    # 'Clube  X' e 'Clube X' colidiam visualmente sem colidir no
    # esqueleto. Colapsa qualquer sequencia de espacos em um so.
    return ' '.join(unicodedata.normalize('NFC', mapped).split())


def username_fold(text) -> str:
    """Ciclo 9 (latencia): NFC+casefold do username, definicao unica.

    E a forma gravada em users.username_fold (indice) e a sonda do
    canonical/login: acento preservado, caixa dobrada com casefold
    de verdade ('ß'->'ss', 'İ'->'i̇'), forma decomposta igual a
    composta. Nao-texto vira '' (quem grava passa _as_text antes,
    entao BLOB decodifica igual a varredura antiga)."""
    if not isinstance(text, str):
        return ''
    return unicodedata.normalize('NFC', text).casefold()


# Ciclo 12 (adversarial P3): variantes de imitacao do reservado —
# leet (sup0rte/m0derador), digito no fim (suporte1/capybara1/MOD1),
# colado camelCase ou minusculo (EquipeOficial/equipeoficial) e
# pontilhado (s.u.p.o.r.t.e). So na comparacao de reservado: o
# esqueleto de colisao NAO muda (ana1 e ana seguem contas distintas)
# e "suportefan"/"suportefan11"/"Equipe do Bairro"/"moderno11"
# seguem livres (fan nao e palavra do vocabulario reservado e
# token fraco sozinho em composto continua livre).
_RESERVED_LEET = str.maketrans({
    '0': 'o', '1': 'i', '3': 'e', '4': 'a', '5': 's', '7': 't'})
_RESERVED_GLUED_VOCAB = frozenset(
    RESERVED_NAME_TOKENS | RESERVED_BRAND_TOKENS
    | RESERVED_BRAND_COMPANIONS | {'capivarao'})
# Ciclo 16 (adversarial P3): plural portugues do reservado passava
# ('Moderadores'/'Suportes'/'Oficiais'/'Equipe Capybaras' -> 200 no
# display e no cadastro) — a mesma imitacao do singular ja barrado.
# Mapa explicito p/ a segmentacao colada (equipesoficial,
# moderadoresoficiais); as variantes de token singularizam pela
# regra geral abaixo. So na comparacao de reservado: conta antiga
# nao e tocada e reenvio do nome atual segue isento onde a rota ja
# isenta (display/tag/apelido); 'Equipes do Bairro'/'suportefan'/
# 'moderno' seguem livres (token fraco sozinho nao barra).
_RESERVED_PLURAL_TO_SINGULAR = {
    'admins': 'admin', 'administradores': 'administrador',
    'suportes': 'suporte', 'moderadores': 'moderador',
    'moderacoes': 'moderacao', 'staffs': 'staff',
    'oficiais': 'oficial', 'equipes': 'equipe', 'ajudas': 'ajuda',
    'mods': 'mod', 'capybaras': 'capybara',
    'capivaras': 'capivara', 'capivaroes': 'capivarao',
    'sistemas': 'sistema', 'systems': 'system',
}


def _reserved_unaccent(text):
    # Ciclo 13 (adversarial P3): acento latino nao descaracteriza
    # o reservado ('suporte' com acento le-se Suporte). So nesta
    # comparacao: o esqueleto de colisao segue preservando acento
    # ('mariae' x 'mariae' com acento distintos).
    return ''.join(ch for ch in unicodedata.normalize('NFKD', text)
                   if unicodedata.category(ch) != 'Mn')


def _reserved_singular_variants(token):
    """Ciclo 16: singulares plausiveis de um token no plural
    portugues (moderadores->moderador, suportes->suporte,
    oficiais->oficial, moderacoes->moderacao, equipes->equipe).
    Candidatos a mais nao barram nada sozinhos: so casam se o
    singular for palavra reservada/marca/acompanhante."""
    out = {token}
    if len(token) > 4 and token.endswith('oes'):
        out.add(token[:-3] + 'ao')
    if len(token) > 4 and token.endswith('ais'):
        out.add(token[:-3] + 'al')
    if len(token) > 4 and token.endswith('es'):
        out.add(token[:-2])
    if len(token) > 3 and token.endswith('s'):
        out.add(token[:-1])
    return out


def _reserved_token_variants(token):
    """Formas comparaveis de um token: ele mesmo, sem digitos do
    fim, com leet dobrado, singular do plural (ciclo 16) e sem
    acento (combinacoes)."""
    stripped = token.rstrip('0123456789')
    base = {token, stripped, token.translate(_RESERVED_LEET),
            stripped.translate(_RESERVED_LEET)}
    # Singular tambem da forma sem acento: o plural com til
    # vira 'moderacoes' -> 'moderacao' pela regra oes->ao.
    base |= {singular for form in list(base)
             + [_reserved_unaccent(form) for form in list(base)]
             for singular in _reserved_singular_variants(form)}
    return (base | {_reserved_unaccent(v) for v in base}) - {''}


def _reserved_glued(token):
    """Token colado que segmenta INTEIRO em palavras reservadas
    (equipeoficial = equipe+oficial), com a mesma regra do
    composto com separador: palavra forte em qualquer parte, ou
    marca + acompanhante. Segmentacao parcial nao vale —
    suportefan nao segmenta (fan fora do vocabulario)."""
    # Programacao dinamica curta: token de nome tem teto pequeno.
    # Ciclo 16: plural dentro do colado segmenta e normaliza p/ o
    # singular (equipesoficial = equipes+oficial).
    reachable = {0: [()]}
    for start in range(len(token)):
        for words in reachable.get(start, []):
            for word in _RESERVED_GLUED_VOCAB | frozenset(
                    _RESERVED_PLURAL_TO_SINGULAR):
                if token.startswith(word, start):
                    reachable.setdefault(
                        start + len(word), []).append(
                        words + (_RESERVED_PLURAL_TO_SINGULAR.get(
                            word, word),))
    for words in reachable.get(len(token), []):
        if len(words) < 2:
            continue
        word_set = set(words)
        if word_set & RESERVED_NAME_TOKENS:
            return True
        if word_set & RESERVED_BRAND_TOKENS and \
                word_set & RESERVED_BRAND_COMPANIONS:
            return True
    return False


def is_reserved_name(name, extra_names=()) -> bool:
    """Beta 137 (300#152): nome reservado numa regra só.

    Antes a lista/prefixos eram copiados no cadastro, na validação
    de username e na geração de nick do Google (com grafias
    diferentes: texto cru num lugar, esqueleto noutro). Aqui vale o
    esqueleto confusável para tudo: reservados fixos, prefixos
    bot:/convidado_ e `extra_names` crus (ex.: ADMIN_USERS, que só
    o chamador conhece). Nome não-texto/vazio não é reservado —
    formato é problema de validate_username, não desta regra."""
    skeleton = confusable_skeleton(name)
    if not skeleton:
        return False
    if skeleton in RESERVED_NAME_SKELETONS or \
            skeleton.startswith(RESERVED_NAME_PREFIXES):
        return True
    extra_skeletons = {confusable_skeleton(extra)
                       for extra in extra_names}
    if skeleton in extra_skeletons:
        return True
    # Ciclo 13: nome inteiro com acento ('mod'/'equipe' acentuados,
    # 'capivarao' com til) casa o reservado sem acento.
    if _reserved_unaccent(skeleton) in {
            _reserved_unaccent(s)
            for s in RESERVED_NAME_SKELETONS | extra_skeletons}:
        return True
    # Ciclo 12: quebra camelCase no texto cru ANTES do casefold do
    # esqueleto ("EquipeOficial" -> equipe + oficial); o resto da
    # tokenizacao segue sobre o esqueleto de cada pedaco.
    raw = unicodedata.normalize('NFKC', name) if isinstance(
        name, str) else ''
    camel = ''.join(
        (' ' + ch) if ch.isupper() and prev.islower() else ch
        for prev, ch in zip(' ' + raw, raw))
    pieces = [confusable_skeleton(piece) for piece in camel.split()]
    # Ciclo 11: composto com token de equipe/marca (ver constantes).
    # Token = trecho alfanumerico do esqueleto ("suporte_oficial" e
    # "suporte-oficial" tambem); "suportefan" segue livre.
    tokens = []
    for piece in pieces or [skeleton]:
        tokens.extend(
            ''.join(ch if ch.isalnum() else ' '
                    for ch in piece).split())
    # Ciclo 16: nome inteiro composto no plural ('Contas
    # Excluidas') casa o esqueleto reservado de varias palavras
    # ('conta excluida') singularizando token a token.
    if 1 < len(tokens) <= 4:
        _joined = {()}
        for token in tokens:
            _cands = {_reserved_unaccent(singular)
                      for form in (token, _reserved_unaccent(token))
                      for singular in _reserved_singular_variants(form)}
            _joined = {combo + (cand,) for combo in _joined
                       for cand in _cands}
        if {' '.join(combo) for combo in _joined} & {
                _reserved_unaccent(s)
                for s in RESERVED_NAME_SKELETONS | extra_skeletons}:
            return True
    # Ciclo 12: letras soltas seguidas soletram a palavra
    # ("s.u.p.o.r.t.e", "m o d") — junta a sequencia como token
    # extra, sem tirar os tokens originais da comparacao.
    compact = ''.join(tokens)
    run = []
    for token in tokens + ['']:
        if len(token) == 1:
            run.append(token)
        else:
            if len(run) > 1:
                tokens.append(''.join(run))
            run = []
    variants = set()
    for token in tokens:
        variants |= _reserved_token_variants(token)
    # Compacto sem separadores: soletrado/pontilhado inteiro
    # ("m o d", "s.u.p.o.r.t.e1") e colado de composto.
    compact_variants = _reserved_token_variants(compact)
    # Nome inteiro numa variante (suporte1, capybara1, sup0rte e
    # extra do chamador com digito/leet, ex.: tag SUP1).
    if compact_variants & (RESERVED_NAME_SKELETONS | extra_skeletons):
        return True
    if variants & RESERVED_NAME_TOKENS:
        return True
    if variants & RESERVED_BRAND_TOKENS and \
            variants & RESERVED_BRAND_COMPANIONS:
        return True
    # Colado minusculo/camel ja quebrado acima: segmentacao
    # inteira de qualquer token (e das variantes leet/digito).
    return any(_reserved_glued(variant)
               for variant in variants | compact_variants)


# Ciclo 14 (adversarial P3): invisiveis FORA de Cf clonavam
# display/apelido e duplicavam opcao de enquete (o esqueleto
# confusavel mantem o caractere, entao o clone nao colidia com o
# original): U+034F combining grapheme joiner (Mn), fillers
# Hangul U+115F/U+1160/U+3164/U+FFA0 (Lo), U+2800 braille em
# branco (So) e U+17B4/U+17B5 vogais inerentes Khmer (Mn).
# Lista unica p/ nome e mensagem; U+180E ja e Cf, segue na
# categoria. Reenvio de valor atual legado segue isento onde a
# rota ja isenta (apelido/titulo/tag/settings).
# Ciclo 16 (adversarial P3): seletores de variacao mongóis
# U+180B/180C/180D/180F (Mn, invisiveis) faltavam na lista —
# 'Beto Rei' + U+180B clonava o display sem colidir no
# esqueleto. Mesma lista unica: nome e mensagem.
_INVISIBLE_NON_CF = frozenset((
    0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180C,
    0x180D, 0x180F, 0x2800, 0x3164, 0xFFA0))


def name_has_unsafe_chars(text) -> bool:
    """Caracteres invisíveis/enganosos num nome exibido (Beta 120).

    Recusa categoria Cf inteira (U+2060 word joiner, U+061C marca
    árabe, controles bidi, zero-width, soft hyphen), variation
    selectors (U+FE00–FE0F e U+E0100–E01EF, que mudam o glifo sem
    mudar o texto) e excesso de marcas combinantes (zalgo: mais de
    3 seguidas ou mais de 6 no nome inteiro; acento legítimo usa
    no máximo 2 por letra). Ciclo 14: tambem os invisiveis nao-Cf
    de _INVISIBLE_NON_CF e controle Cc inteiro (quebra de linha/
    controle em apelido, titulo e tag — display/bio/nome de clube
    ja barravam ord < 32 na rota; aqui a regra fica unica p/ todo
    nome de uma linha)."""
    if not isinstance(text, str):
        return True
    combining_run = 0
    combining_total = 0
    for ch in text:
        code = ord(ch)
        if unicodedata.category(ch) in ('Cf', 'Cc'):
            return True
        if code in _INVISIBLE_NON_CF:
            return True
        if 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF:
            return True
        if unicodedata.category(ch).startswith('M'):
            combining_run += 1
            combining_total += 1
            if combining_run > 3 or combining_total > 6:
                return True
        else:
            combining_run = 0
    return False


def message_has_unsafe_chars(text) -> bool:
    """Bidi/invisivel (Cf) em texto exibido a terceiros (Beta 131).

    Equivalente ao name_has_unsafe_chars, mas p/ texto longo:
    variation selector de emoji (U+FE0F) e acento combinante
    legitimo passam, e o ZWJ (U+200D) de emoji composto
    (familia/profissao) tambem, so entre caracteres visiveis.
    O resto da categoria Cf (bidi, zero-width, soft hyphen,
    word joiner, marca arabe) e recusado. Ciclo 11: definicao
    unica aqui (antes so no social.py) p/ presente, textos de
    clube e bug-report usarem a mesma regra dos chats."""
    if not isinstance(text, str):
        return True
    # Ciclo 10 (P0 PG): NUL (Cc, nao Cf) passava e o PostgreSQL
    # recusava a string no INSERT (500).
    if '\x00' in text:
        return True
    for i, ch in enumerate(text):
        if ch == '\u200d':
            if 0 < i < len(text) - 1 and not text[i - 1].isspace() \
                    and not text[i + 1].isspace():
                continue
            return True
        if unicodedata.category(ch) == 'Cf':
            return True
        # Ciclo 14: mesma lista de invisiveis nao-Cf do nome
        # (antes so U+034F/U+180E aqui; U+180E e Cf, acima).
        # Cc segue fora: quebra de linha/tab em texto longo e
        # legitima (chat multilinha), so NUL e recusado acima.
        if ord(ch) in _INVISIBLE_NON_CF:
            return True
    return False


def validate_username(username: str) -> bool:
    if not isinstance(username, str) or len(username) < 3 or len(username) > 25:
        return False
    if username != username.strip() or '  ' in username:
        return False
    if re.fullmatch(r'[\w .-]+', username) is None:
        return False
    # Beta 111 (#209): '...', '---', '-ana-' e 'a..b' passavam — nome
    # precisa de letra/dígito, não começar/terminar com pontuação e
    # não empilhar pontuação. Homóglifo de outro alfabeto misturado
    # (ex.: 'а' cirílico + 'na' latino) também é recusado: letras de
    # um único sistema de escrita por nome (acentos latinos ok).
    if not any(ch.isalnum() for ch in username):
        return False
    if username[0] in '._-' or username[-1] in '._-':
        return False
    if re.search(r'[._-]{2}', username):
        return False
    scripts = set()
    for ch in username:
        # Acento combinante (forma decomposta/NFD, comum no macOS/iOS)
        # não é outro sistema de escrita.
        if unicodedata.category(ch).startswith('M'):
            continue
        if ch.isalpha():
            try:
                scripts.add(unicodedata.name(ch).split(' ')[0])
            except ValueError:
                return False
    if len(scripts) > 1:
        return False
    # Beta 120: invisível/variation selector/zalgo não entra no nick, e
    # homóglifo de reservado também não ('ａｄｍｉｎ' largura cheia e
    # 'аdmin' cirílico passavam: o cadastro comparava o texto cru).
    # Colisão com conta existente é conferida no cadastro (esqueleto).
    if name_has_unsafe_chars(username):
        return False
    if is_reserved_name(username):  # Beta 137 (300#152): regra única
        return False
    return True

def password_meets_policy(password) -> bool:
    """Regra única: 7 a 128 caracteres, ao menos uma letra/dígito e um símbolo."""
    if not isinstance(password, str) or not 7 <= len(password) <= 128:
        return False
    # Beta 93: surrogate solitário (JSON \ud800) é "símbolo" para a regra,
    # mas generate_password_hash/check_password_hash estouram
    # UnicodeEncodeError (500 no /register, /login e troca de senha).
    try:
        password.encode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return False
    # Beta 97: só símbolos ("!!!!!!!") passava; exige também letra/dígito.
    if not (any(character.isalnum() for character in password)
            and any(not character.isalnum() and not character.isspace() for character in password)):
        return False
    # Beta 99 (500#2): núcleo comum/vazado recusado no cadastro e na troca
    # (a política não roda no login, então conta antiga não é trancada).
    core = ''.join(ch for ch in password.lower() if ch.isalnum())
    # "Flamengo1!"/"senha1234" caem pelo nucleo sem os digitos finais.
    return core not in _COMMON_PASSWORD_CORES and core.rstrip('0123456789') not in _COMMON_PASSWORD_CORES

def google_sub_sane(value) -> bool:
    # Beta 133 (500#327): google_sub corrompido ('0', 'false', 'null',
    # curtinho) contava como vinculo Google — bandeira sem Google e
    # reset/delete trocando senha por frescor. Sub real do Google tem
    # ~21 digitos; o piso de 3 + literais recusados mantem qualquer
    # vinculo legitimo e subs curtos legados ('g87'), sem apagar o gravado.
    if isinstance(value, bytes):
        value = value.decode('utf-8', 'replace')
    if not isinstance(value, str):
        return False
    text = value.strip()
    return len(text) >= 3 and text.casefold() not in ('false', 'true', 'null', 'none', 'undefined', 'nan', 'yes', 'no')


def google_account_is_linked(conn: sqlite3.Connection, username: str) -> bool:
    row = conn.execute(
        # Beta 116 (#86/S13): CAST casa username gravado em BLOB.
        "SELECT google_sub FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)
    ).fetchone()
    return bool(row) and google_sub_sane(row[0])  # Beta 133 (500#327)

def parse_bounded_integer(value, minimum: int, maximum: int) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        parsed = value
    elif isinstance(value, str) and re.fullmatch(r'-?[0-9]+', value):
        # Beta 83: int() de string com mais de 4300 dígitos estoura
        # ValueError (limite do Python) em vez de cair no "inválido -> None".
        try:
            parsed = int(value)
        except ValueError:
            return None
    else:
        return None
    return parsed if minimum <= parsed <= maximum else None

def has_uci_format(move_str: str) -> bool:
    # Beta 112 (#210): SÓ formato (casa+casa+promoção opcional). NÃO diz
    # se o lance é legal na posição — 'e2e2' passa aqui; quem chama
    # confere a legalidade no tabuleiro (chess.Move in legal_moves).
    if not isinstance(move_str, str) or len(move_str) not in (4, 5):
        return False
    return re.fullmatch(r'[a-h][1-8][a-h][1-8][qrbn]?', move_str.lower()) is not None

# Compatibilidade: nome antigo mantido como apelido do novo.
validate_uci_move = has_uci_format

def has_valid_fen(fen_str: str) -> bool:
    # Beta 112 (#210): diferente do UCI acima, este confere formato E
    # validade da posição (chess.Board.is_valid: reis, xeques etc.).
    if not isinstance(fen_str, str) or not fen_str or len(fen_str) > 120:
        return False
    if re.fullmatch(r'[A-Za-z0-9/ -]+', fen_str) is None or len(fen_str.split(' ')) != 6:
        return False
    try:
        return chess.Board(fen_str).is_valid()
    except Exception:
        return False

validate_fen = has_valid_fen  # Beta 112 (#210): apelido de compatibilidade


# Beta 117: regioes ISO 3166-1 alpha-2 validas (XX/AA nao travam a bandeira).
_ISO_REGIONS = frozenset('AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'.split())


def country_from_accept_language(header: str) -> str:
    """Região do idioma do aparelho (cabeçalho Accept-Language, ex.: "pt-BR,pt;q=0.9,en;q=0.8" -> "BR").

    Serve de plano B para a bandeira quando o Google não informa o país. Escolhe o idioma de maior prioridade
    que traga uma região de duas letras.
    """
    if not isinstance(header, str):
        return ''
    candidates = []
    for position, part in enumerate(header.split(',')[:12]):
        tag, _, params = part.strip().partition(';')
        quality = 1.0
        # Beta 119: q pode vir depois de outros parametros
        # (en-US;level=1;q=0.1) — antes so q= na frente era lido e a
        # bandeira saia do idioma errado.
        for param in params.split(';'):
            param = param.strip().lower()
            if param.startswith('q='):
                try:
                    quality = float(param[2:])
                except ValueError:
                    quality = 0.0
                break
        match = re.fullmatch(r'[A-Za-z]{2,3}(?:[-_][A-Za-z]{4})?[-_]([A-Za-z]{2})', tag.strip())  # Beta 95: zh-Hans-CN
        if match and quality > 0:
            region = match.group(1).upper()
            # Beta 117: q finito em (0,1] e regiao ISO real.
            if quality == quality and 0 < quality <= 1 and (region in _ISO_REGIONS or region == 'UK'):
                candidates.append((-quality, position, 'GB' if region == 'UK' else region))  # Beta 95: bandeira é gb.svg
    return min(candidates)[2] if candidates else ''
