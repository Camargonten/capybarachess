"""Autenticação: cadastro, login (senha e Google via xadrez.py), sessão,
perfil público do próprio usuário e troca de senha.

Convenções: senha sempre com hash (legado em texto puro só é aceito para
migrar no login); conta Google exige autenticação fresca (<10 min) nas
operações sensíveis; respostas de erro são JSON {"error": ...} em pt,
traduzidas no cliente.
"""
import hashlib
import hmac
import json
import re
import secrets
import os
import time
import unicodedata
from flask import Blueprint, g, jsonify, request, session
from core.db import IntegrityError, get_db, resolve_user_ban_status  # Beta 337: import que faltava na 336 (login quebrava)
from core.audit import record_security_event  # Beta 150 (500#76): trilha persistente sem PII
from core.config import APP_NAME, APP_VERSION, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, ADMIN_USERS, LEGAL_GRACE_DAYS, PRIVACY_VERSION, TERMS_VERSION  # Beta 143 (500#67); rodada 354/355 privacidade/carencia
from core.age_gate import account_state as _legal_account_state, declared_band as _declared_band, ensure_legal_grace as _ensure_legal_grace, record_legal_acceptance as _record_legal_acceptance  # Rodada 354/355
from core.auth_sessions import end_session_response as _end_session_response, establish_authenticated_session, list_user_sessions, next_auth_version, remember_cookie_from_request, revoke_remember_token, revoke_remember_token_and_predecessors, revoke_rotated_predecessors, revoke_session_family, revoke_user_session, revoke_user_sessions  # Beta 121: next_auth_version saneado; Beta 142 (500#23): familia
from core.security import DUMMY_PASSWORD_HASH, PasswordHashBusy, check_password_limited, confusable_skeleton, username_fold, country_from_accept_language, google_sub_sane, hash_password, is_reserved_name, login_throttle, password_meets_policy, recovery_throttle, rate_limit, validate_username, verify_password  # Beta 99: método de hash pinado; Beta 120: esqueleto confusável; Beta 135: semáforo do scrypt (500#22); Beta 137: is_reserved_name único (300#152)
from core.sanitize import as_text as _as_text, json_dict as _json_dict, text_field as _text_field  # Beta 95/97: helpers únicos; Beta 98: text_field
from core.constants import BOT_SEALS, NAME_EFFECT_ITEMS, NEW_ACCOUNT_COINS, NEW_ACCOUNT_RATING, mark_new_account_welcome  # Beta 137 (300#153): conta nova numa fonte só

# Beta 181 (300#100, parcial): numeros de regra da autenticacao numa
# fonte so — antes viviam soltos nos decoradores e nas rotas deste
# arquivo. MESMOS valores: so o nome mudou, o comportamento e
# identico (o rating de reserva do payload reusa NEW_ACCOUNT_RATING,
# de core/constants.py). Codigos HTTP, flags 0/1 do SQL, rowcount
# == 1 e indices ficam onde estao: sao protocolo/forma, nao regra.
# Restam numeros magicos de outros blueprints/core.
AUTH_RATE_WINDOW_SECONDS = 60  # janela (s) de todos os tetos abaixo
AUTH_REGISTER_RATE_LIMIT = 5  # cadastros por janela e IP (anti farm de alts)
AUTH_LOGIN_RATE_LIMIT = 10  # logins por janela e IP
AUTH_ME_RATE_LIMIT = 120  # /auth/me por janela (abertura/volta p/ a aba)
AUTH_COUNTRY_DETECT_RATE_LIMIT = 10  # deteccao de pais por janela
AUTH_LOGOUT_RATE_LIMIT = 60  # logouts por janela (so anti-martelada)
AUTH_CONFIG_RATE_LIMIT = 120  # /auth/config por janela
AUTH_PASSWORD_CHANGE_RATE_LIMIT = 5  # trocas de senha por janela
AUTH_LOGOUT_ALL_RATE_LIMIT = 30  # "sair de todos" por janela
AUTH_SESSIONS_LIST_RATE_LIMIT = 60  # lista de aparelhos por janela
AUTH_SESSION_REVOKE_RATE_LIMIT = 20  # revogacoes de aparelho por janela
AUTH_HASH_BUSY_RETRY_AFTER_SECONDS = 1  # Retry-After do 429 do semaforo do scrypt
AUTH_LOGIN_BLOCKED_RETRY_AFTER_FALLBACK_SECONDS = 60  # Retry-After se o throttle nao souber
AUTH_STATE_FLAG_FUTURE_TOLERANCE_SECONDS = 300  # marca/aceite ate 5 min no futuro ainda vale (relogio)
AUTH_ACHIEVEMENTS_PAYLOAD_LIMIT = 100  # selos recentes no payload do /auth/me
AUTH_PAYLOAD_NUMBER_SANE_CAP = 1000000000000000  # |numero| acima disso e corrompido: volta ao padrao
AUTH_AVATAR_HASH_LENGTH = 16  # caracteres do hash curto do avatar (so igualdade)
AUTH_RECOVERY_RETRY_FALLBACK_SECONDS = 60  # Ciclo 4: Retry-After se o throttle da recuperacao nao souber
RECOVERY_FRESH_WINDOW_SECONDS = 600  # Ciclo 6: janela do Google fresco p/ gerar/revogar codigo (mesmo 600 de sempre, agora nomeado e exposto no contrato)


def _google_session_fresh() -> bool:
    """Sessao Google dentro da janela de frescor (prova de recuperacao)."""
    auth_time = session.get('auth_time')
    return (session.get('auth_method') == 'google'
            and not isinstance(auth_time, bool)
            and isinstance(auth_time, (int, float))
            and 0 <= time.time() - auth_time
            <= RECOVERY_FRESH_WINDOW_SECONDS)

def _utf8_ok(value) -> bool:
    # Beta 95: surrogate solitário no JSON estourava UnicodeEncodeError
    # no check_password_hash (500); senha não-encodável é só inválida.
    try:
        value.encode('utf-8')
        return True
    except (UnicodeEncodeError, AttributeError):
        return False

auth_bp = Blueprint('auth', __name__)
# Beta 136 (500#76, parcial): eventos de seguranca no log, sem PII
# (sem nick/e-mail/IP): tipo+resultado p/ auditoria pos-incidente.
# Metrica/alerta de rajada (500#77) fechado na Beta 152:
# core/metrics.py, contado no after_request de xadrez.py.
# Beta 150 (500#76): eventos vao p/ core/audit.py (log + trilha persistente).

# Beta 134 (residuo 500#36): _end_session_response mudou para
# core/auth_sessions.py (end_session_response), para reset/delete em
# blueprints/user.py responderem como logout sem copiar o helper.
# /auth/me invalido segue sem Clear-Site-Data, para nao apagar
# preferencias por sessao velha.

def _inventory_list(raw):
    # Beta 110 (300#155): o inventário ia como string JSON no payload e o
    # cliente fazia JSON.parse (outras rotas já devolvem lista). Agora vai
    # lista de textos; dado corrompido vira lista vazia, sem quebrar a tela.
    try:
        parsed = json.loads(_as_text(raw) or '[]')
    except (ValueError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, str)]
def _hash_busy_response():
    # Beta 135 (500#22): semaforo do scrypt saturado — 429 com a
    # mesma mensagem do rate-limit (ja traduzida no cliente), sem
    # gravar nada nem contar falha de login: e fila, nao erro de
    # credencial.
    response = jsonify({
        "error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."
    })
    response.headers['Retry-After'] = str(AUTH_HASH_BUSY_RETRY_AFTER_SECONDS)
    return response, 429


def _masked_email(raw) -> str:
    email = _as_text(raw).strip()
    local, sep, domain = email.partition('@')
    if not sep or not local or not domain or ' ' in email:
        return ''
    return f"{local[0]}***@{domain}"


def _state_flag_value(raw):
    # Beta 135 (500#10/#68): instante (epoch) de uma marca em
    # server_state, saneado — marca corrompida/futura vira None em
    # vez de vazar numero absurdo p/ o cliente avisar errado.
    try:
        stamp = float(_as_text(raw))
    except (TypeError, ValueError, OverflowError):
        return None
    if stamp != stamp or stamp in (float('inf'), float('-inf')) \
            or not 0 < stamp <= time.time() + AUTH_STATE_FLAG_FUTURE_TOLERANCE_SECONDS:
        return None
    return stamp


def _state_flag_at(conn, key):
    row = conn.execute(
        "SELECT value FROM server_state WHERE key = ?", (key,)).fetchone()
    return _state_flag_value(row['value']) if row else None


def _state_flags_at(conn, keys):
    """Ciclo 4: varias marcas de server_state numa consulta so
    (o /auth/me lia password_changed e google_email_changed em 2
    SELECTs por boot). Mesmo saneamento de _state_flag_at; chave
    ausente/corrompida vira None no mapa."""
    keys = list(keys)
    if not keys:
        return {}
    marks = ', '.join('?' for _ in keys)
    found = {}
    for row in conn.execute(
            f"SELECT key, value FROM server_state WHERE key IN ({marks})",
            keys):
        found.setdefault(_as_text(row['key']),
                         _state_flag_value(row['value']))
    return {key: found.get(key) for key in keys}



def record_terms_acceptance(conn, username, via, refresh_outdated=False,
                            documents=('terms',)):
    """Aceite explicito append-only em legal_acceptances.

    Rodada 354/355: substitui o registro sobrescrito em
    server_state. So clique real grava (cadastro com checkbox,
    declaracao/reaceite em blueprints/privacy.py); login, Google
    e recuperacao NAO chamam mais isto — versao nova pede
    reaceite, sem regravar em silencio. refresh_outdated fica
    por compatibilidade de assinatura e nao grava nada: quem
    esta desatualizado aparece em needs_legal_action.
    """
    if refresh_outdated:
        return False
    if not isinstance(username, str) or not username:
        return False
    row = conn.execute(
        "SELECT id FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    if not row:
        return False
    versions = {'terms': TERMS_VERSION, 'privacy': PRIVACY_VERSION}
    for document in documents:
        if document in versions:
            _record_legal_acceptance(conn, row['id'], username,
                                     document, versions[document],
                                     via)
    return True


def staff_reserved_names(conn) -> list:
    """Nomes que jogador nenhum pode pegar (cadastro/Google/display).

    Integracao 1 (frente B, B1/B2): o legado confia no nick da sessao
    casando com o dono (ADMIN_OWNER_USER) ou com membro owner/admin de
    admin_users, e support/readonly sao impersonaveis no chat/clube.
    Reservar so ADMIN_USERS deixava estranho registrar o nick do dono
    ou de funcionario recem-criado (que nao ganha conta de jogador) e
    abrir o legado sem senha/2FA do painel. A lista sai do banco na
    hora (todos os cargos, ativo ou nao: desativado pode voltar) e a
    comparacao segue pelo esqueleto confusavel de is_reserved_name.
    Roda na conexao/transacao do chamador, sem commit proprio.
    """
    owner = os.environ.get('ADMIN_OWNER_USER', '').strip() or 'Gabriel'
    names = list(ADMIN_USERS) + [owner]
    for row in conn.execute("SELECT username FROM admin_users"):
        name = _as_text(row['username']).strip()
        if name:
            names.append(name)
    return names


def _is_admin_value(value) -> bool:
    """Ciclo 4: saneamento unico do is_admin (valor ja lido ou da
    linha) — payload do /auth/me usa a linha que ja leu, sem reler
    users; a porta is_user_admin usa a mesma regra."""
    if isinstance(value, float):
        return value == 1.0 and value.is_integer() and value == 1  # Beta 99: 1.9 não trunca para admin
    try:
        return int(value) == 1
    except (TypeError, ValueError, OverflowError):
        return False



def _recovery_blocked_for_staff_name(conn, username) -> bool:
    """Mescla Beta 344: staff_reserved_names tambem na recuperacao
    por codigo (caminho novo dos ciclos). Conta de jogador com nick
    do dono/equipe ou reservado generico nao gera nem usa codigo de
    recuperacao -- funcionario nao tem conta de jogador, e o codigo
    nao pode virar persistencia/atalho p/ conta legada com nick da
    equipe (que abriria o legado). Excecao: a conta do proprio dono
    (ADMIN_OWNER_USER), que e legitima. Revogar segue permitido.
    """
    owner = os.environ.get('ADMIN_OWNER_USER', '').strip() or 'Gabriel'
    if confusable_skeleton(_as_text(username)) == \
            confusable_skeleton(owner):
        return False
    return is_reserved_name(username, staff_reserved_names(conn))


def is_user_admin(username: str, conn=None) -> bool:
    # Beta 117 (300#160): fonte unica — payload e porta usam esta
    # funcao, sem segunda fonte divergente.
    # Beta 151 (500#81): ADMIN_USERS nao concede mais admin sozinha.
    # Antes, conta existente com nick da lista herdava admin ao
    # entrar nela (registro anterior de outra pessoa, excluir e
    # recadastrar o nick, revogacao is_admin=0 ignorada). A migracao
    # de boot (core/db._migrate_admin_users_env) gravou is_admin=1
    # em quem ja era admin pela lista, uma unica vez; daqui em
    # diante manda so a coluna is_admin == 1 (saneada). A lista do
    # ambiente segue como nome reservado no cadastro/rename/Google.
    if not username:
        return False
    # Beta 91: saneia como o _safe_number do /auth/me — com is_admin em
    # texto/BLOB '1' o payload dizia admin e a porta negava (divergência).
    def _is_admin_row(r):
        return _is_admin_value(r['is_admin']) if r else False
    if conn is not None:
        return _is_admin_row(conn.execute("SELECT is_admin FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone())  # Beta 110: username em BLOB
    with get_db() as own_conn:
        return _is_admin_row(own_conn.execute("SELECT is_admin FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone())  # Beta 110: idem

def _legal_payload_fields(conn, username, prefetched_row=None):
    state = _legal_account_state(
        conn, username,
        session_locked=bool(session.get('kids_lock_active')),
        prefetched_row=prefetched_row)
    if not state:
        return {}
    state = _ensure_legal_grace(conn, state)
    return {
        "age_band": state['age_band'],
        "account_kind": state['account_kind'],
        "is_child_account": state['is_child'],
        "profile_visibility": state['profile_visibility'],
        "kids_lock_enabled": state['kids_lock_enabled'],
        "kids_lock_active": state['kids_lock_active'],
        "kids_sync_consent": state['kids_sync_consent'],
        "needs_age_declaration": state['needs_age_declaration'],
        "needs_legal_acceptance": state['needs_legal_acceptance'],
        "needs_legal_action": state['needs_legal_action'],
        "legal_grace_until": state['legal_grace_until'],
        "past_legal_grace": state['past_legal_grace'],
        "password_set_by_user": state['password_set_by_user'],
        "terms_version": TERMS_VERSION,
        "privacy_version": PRIVACY_VERSION,
    }


def build_auth_payload(username: str, known_avatar_hash: str = '',
                       prefetched_row=None):
    # Beta 156 (300#149, parcial): o avatar base64 (ate ~1 MB) voltava
    # inteiro em todo /auth/me. Mesmo contrato ja usado no estado da
    # partida (Beta 138): o payload traz avatar_hash; cliente que ja
    # tem essa versao devolve ?avatar_hash=<hash> e recebe avatar=''
    # com avatar_unchanged=True, mantendo a copia local. Sem o
    # parametro (cliente atual e login) o avatar integral
    # segue vindo, sem mudanca visual. Hash curto so p/ igualdade,
    # nao e segredo nem prova de posse.
    with get_db() as conn:
        user = conn.execute("""
                 SELECT id, username, display_name, display_name_changes, bio, coins, rating, inventory, avatar_hash, google_sub, google_email, country_code, country_locked, is_admin,  -- Beta 144 (300#36): calibrated nao era lido (payload devolve True fixo)
                     active_frame, active_banner, active_piece_skin, active_name_effect, calibration_games, colorblind_mode, skip_animation, bgm_choice, confirm_moves, show_seal, show_opponent_piece_skin, recovery_code_created_at, pentacoins
            FROM users WHERE CAST(username AS TEXT) = ?
        """, (username,)).fetchone()  # Beta 110: username em BLOB não derruba o /auth/me
        # Beta 307: a consulta principal le so o avatar_hash gravado
        # (16 chars, Beta 305) em vez do blob da foto — mesmo padrao
        # das listas sociais (Betas 305/306). O blob so e lido na
        # fase 2 abaixo, quando o cliente nao tem a foto igual a
        # gravada (login, troca de foto, hash vazio/lixo legado).
        if not user:
            return None
        
        # Beta 72: LIMIT defensivo (selos são poucos; dado corrompido com
        # milhares de linhas não pode inflar toda resposta de /auth/me).
        # Beta 110 (300#155): o corte em 100 era silencioso e em ordem
        # crescente — o selo mais recente (o que a tela mostra) sumia.
        # Agora vêm os 100 mais recentes (reordenados p/ exibição), com o
        # total e a marca de truncamento explícitos no payload.
        # Beta 312 (latencia): o total vinha de um COUNT separado em
        # toda chamada do /auth/me. Agora ele e uma subconsulta
        # escalar na mesma SELECT dos selos (1 statement a menos na
        # chamada quente; o total e o mesmo em todas as linhas e,
        # sem nenhuma linha, o total e 0 por definicao). Ordem,
        # LIMIT e saneamento seguem identicos.
        # Beta 346 (juiz): whitelist dos 11 no SQL — total/truncated
        # contam so selo valido (MD/RF/estranho fora ja na consulta).
        _seal_wl = "('C','FM','G','GM','I','IM','M','NM','P','SP','ST')"
        achievements_rows = list(reversed(conn.execute(
            f"SELECT seal, (SELECT COUNT(*) FROM achievements WHERE CAST(username AS TEXT) = ? AND CAST(seal AS TEXT) IN {_seal_wl}) AS total FROM achievements WHERE CAST(username AS TEXT) = ? AND CAST(seal AS TEXT) IN {_seal_wl} ORDER BY (earned_at IS NULL) ASC, earned_at DESC, rowid DESC LIMIT {AUTH_ACHIEVEMENTS_PAYLOAD_LIMIT}", (username, username)
        ).fetchall()))
        achievements_total = achievements_rows[0]['total'] if achievements_rows else 0
        # Beta 93: selo em BLOB era o único campo cru do payload — 500 no /auth/me.
        # Beta 346: selo removido (MD/RF) nunca volta no payload.
        achievements = [_as_text(r['seal']) for r in achievements_rows
                        if _as_text(r['seal']) in BOT_SEALS]
        # Beta 294 (19:07): ADM ganha catalogo premium completo.
        # Beta 297: quem resgatou o codigo ADM (unlock_all) tambem
        # — retroativo, idempotente, +100 pentacoins uma vez. O
        # promo nao seta is_admin (nem deve); a deteccao e pela
        # linha em promo_redemptions (has_adm_unlock).
        _inventory = _inventory_list(user['inventory'])
        _pentacoins_granted = 0
        if str(user['is_admin']).strip() == '1':  # is_admin saneado
            from core.pentacoin import grant_admin_premium
            _inventory = grant_admin_premium(conn, username, _inventory)
        else:
            from core.pentacoin import grant_adm_unlock_benefits, has_adm_unlock
            if has_adm_unlock(conn, username):
                _inventory, _pentacoins_granted = grant_adm_unlock_benefits(
                    conn, username, _inventory)
        
        # Calibração obrigatória foi excluída: rating começa em 400 e ajusta jogando.
        # Os campos abaixo ficam só por compatibilidade com clientes antigos.
        # Beta 72: coins/rating corrompidos (NULL/texto) viram número.
        def _safe_number(value, default=0):
            try:
                number = int(value)
            except (TypeError, ValueError, OverflowError):  # Beta 80: infinito escapava
                return default
            # Beta 85: inteiro gigante volta ao padrão (mesma regra do _safe_int).
            return number if abs(number) <= AUTH_PAYLOAD_NUMBER_SANE_CAP else default
        # Beta 81: calibration_games/display_name_changes crus vazavam texto
        # corrompido para o cliente (`or 0` só troca NULL/vazio); saneados
        # pelo mesmo _safe_number de coins/rating.
        cal_games = _safe_number(user['calibration_games'])
        # Beta 156 (300#149): saneia 1x (BLOB/surrogate viram texto
        # seguro) e so entao hasheia; avatar vazio tem hash vazio e
        # nunca conta como "inalterado" (cliente sem foto nao pode
        # ficar com foto velha de outra conta no mesmo aparelho).
        # Beta 307: sem ler o blob quando da p/ decidir pelo hash
        # gravado — sentinela '0' = sem foto confirmado pelo reparo
        # (Beta 306); hash gravado hex16 igual ao do cliente = foto
        # inalterada omitida. O ?avatar_hash= aqui e cru (sem a
        # validacao hex do mapa das listas), entao lixo gravado
        # nunca omite: cai p/ a fase 2, que le o blob, hasheia e
        # repara o hash guardado pelo valor lido na fase 1 (troca
        # de foto concorrente ja gravou avatar+hash novos, Beta 305,
        # e o UPDATE casa 0 linhas em vez de sobrescrever).
        _stored_avatar_hash = _as_text(user['avatar_hash']) \
            if 'avatar_hash' in user.keys() else ''
        if _stored_avatar_hash == '0':
            avatar_text = ''
            avatar_hash = ''
            avatar_unchanged = False
        elif len(_stored_avatar_hash) == AUTH_AVATAR_HASH_LENGTH \
                and all(c in '0123456789abcdef' for c in _stored_avatar_hash) \
                and isinstance(known_avatar_hash, str) \
                and known_avatar_hash == _stored_avatar_hash:
            avatar_text = ''
            avatar_hash = _stored_avatar_hash
            avatar_unchanged = True
        else:
            _blob_row = conn.execute(
                "SELECT avatar FROM users WHERE id = ?", (user['id'],)).fetchone()
            avatar_text = _as_text(_blob_row['avatar']) if _blob_row else ''
            avatar_hash = hashlib.sha256(
                avatar_text.encode('utf-8', 'replace')).hexdigest()[:AUTH_AVATAR_HASH_LENGTH] \
                if avatar_text else ''
            avatar_unchanged = bool(avatar_hash) and \
                isinstance(known_avatar_hash, str) and \
                known_avatar_hash == avatar_hash
            _target_avatar_hash = avatar_hash or '0'
            if 'avatar_hash' in user.keys() \
                    and _target_avatar_hash != _stored_avatar_hash:
                conn.execute(
                    "UPDATE users SET avatar_hash = ? WHERE id = ? "
                    "AND COALESCE(CAST(avatar_hash AS TEXT), '') = ?",
                    (_target_avatar_hash, user['id'], _stored_avatar_hash))
        _flags = _state_flags_at(conn, [
            f"password_changed:{username.casefold()}",
            f"google_email_changed:{username.casefold()}"])
        return {
            "success": True,
            "user_id": _safe_number(user['id']),  # Beta 110: id corrompido não vaza cru
            "username": username,
            "display_name": _as_text(user['display_name']) or username,  # Beta 92: BLOB não derruba o /auth/me
            "display_name_changes": _safe_number(user['display_name_changes']),
            "bio": _as_text(user['bio']),  # Beta 92
            "coins": _safe_number(user['coins']),
            # Beta 297: saldo ja inclui os 100P do unlock concedidos
            # nesta chamada (a linha foi lida antes da concessao).
            "pentacoins": (_safe_number(user['pentacoins']) if 'pentacoins' in user.keys() else 0) + _pentacoins_granted,
            "rating": _safe_number(user['rating'], NEW_ACCOUNT_RATING),  # Beta 181 (300#100): reserva = rating inicial
            "inventory": _inventory,  # Beta 110/294: lista; ADM com premium
            "achievements": achievements,
            "achievements_total": _safe_number(achievements_total),  # Beta 110 (300#155)
            "achievements_truncated": _safe_number(achievements_total) > len(achievements),
            "calibration_allowed": False,
            "calibration_games": cal_games,
            "calibrated": True,
            "avatar": '' if avatar_unchanged else avatar_text,
            "avatar_hash": avatar_hash,  # Beta 156 (300#149)
            "avatar_unchanged": avatar_unchanged,
            "google_linked": google_sub_sane(user['google_sub']),  # Beta 133 (500#327)
            # Ciclo 6: contrato da reautenticacao p/ a UI de
            # recuperacao (conta Google sem senha conhecida): a
            # prova aceita Google fresco <=600 s; logado, GET
            # /auth/google com a MESMA conta vinculada renova o
            # frescor (intent 'link', mesmo sub nao e vinculo novo
            # e o callback abre sessao google fresca) sem logout.
            # google_fresh diz se a janela ja esta aberta;
            # google_reauth_url e o caminho quando nao esta.
            "google_fresh": _google_session_fresh(),
            "google_reauth_url": ("/auth/google"
                                  if google_sub_sane(user['google_sub'])
                                  else None),
            "recovery_fresh_window_seconds":
                RECOVERY_FRESH_WINDOW_SECONDS,
            # Beta 138 (500#75): /auth/me e chamado toda hora; o
            # e-mail completo nao precisa viajar em cada resposta
            # (a tela so mostra qual conta esta vinculada). Vai
            # mascarado: 1a letra + dominio.
            "google_email": _masked_email(user['google_email']),
            "country_code": _as_text(user['country_code']),  # Beta 92
            # Beta 89: flags em texto ('0') são truthy em Python — saneia
            # com _safe_number como coins/rating (is_admin '0' dizia true).
            "country_locked": bool(_safe_number(user['country_locked'])),
            # Beta 117 (300#160): is_admin==1 saneado (Beta 151:
            # ADMIN_USERS nao concede sozinha); float 1.9 dizia
            # admin no payload e a porta negava. Ciclo 4: o valor
            # vem da linha ja lida acima (mesma regra
            # _is_admin_value da porta), sem reler users.
            "is_admin": bool(_is_admin_value(user['is_admin'])),
            "active_frame": _as_text(user['active_frame']),  # Beta 92
            "active_banner": _as_text(user['active_banner']),  # Beta 92
            "active_piece_skin": _as_text(user['active_piece_skin']),  # Beta 92
            "colorblind_mode": bool(_safe_number(user['colorblind_mode'])),
            "skip_animation": bool(_safe_number(user['skip_animation'])),
            # Beta 358: faixa da trilha gratis (1..7 saneado;
            # valor antigo 1..4 segue valido).
            "bgm_choice": max(1, min(7, int(_safe_number(user['bgm_choice'], 1)) or 1)),
            # Rodada 350: slot de nome equipado (allowlist + posse;
            # valor legado/corrompido ou sem posse nao vaza).
            "active_name_effect": (_as_text(user['active_name_effect'])
                if _as_text(user['active_name_effect']) in NAME_EFFECT_ITEMS
                and _as_text(user['active_name_effect']) in _inventory
                else ''),
            "confirm_moves": bool(_safe_number(user['confirm_moves'])),
            "show_seal": bool(_safe_number(user['show_seal'])),
            # Ciclo 2: NULL legado = ligado (so 0 explicito desliga)
            "show_opponent_piece_skin": user['show_opponent_piece_skin'] is None or _safe_number(user['show_opponent_piece_skin']) != 0,
            "recovery_code_created_at": (int(user['recovery_code_created_at']) if _safe_number(user['recovery_code_created_at']) else None),
            # Beta 135 (500#10/#68): quando a senha/e-mail Google
            # mudaram pela ultima vez (epoch ou None). As outras
            # sessoes/aparelhos leem daqui no /auth/me e avisam o
            # dono; a marca persiste ate a proxima troca (o cliente
            # guarda o ultimo instante ja avisado). Sem a marca,
            # troca feita em outro aparelho era silenciosa.
            # Ciclo 4: as duas marcas numa consulta so (antes 2).
            "password_changed_at": _flags[
                f"password_changed:{username.casefold()}"],
            "google_email_changed_at": _flags[
                f"google_email_changed:{username.casefold()}"],
            # Beta 136 (500#42): csrf fora do JSON — cliente usa meta+header.
            # Rodada 354/355: estado legal/Kids p/ modal de idade/
            # reaceite e trava Kids (sem dado pessoal novo).
            **_legal_payload_fields(conn, username,
                                    prefetched_row=prefetched_row),
        }

def _password_equals_nick(password, username) -> bool:
    """Beta 348 (QA-A4): senha = nick + simbolo e recusada.

    A comparacao antiga tirava os nao-alfanumericos so da senha e
    comparava com o nick cru: nick com separador ('mesmo_qaa') com
    senha 'mesmo_qaa!' nunca casava e passava. Agora os dois lados
    normalizam do mesmo jeito (so alfanumericos, casefold)."""
    if not isinstance(password, str) or not isinstance(username, str):
        return False
    nick = ''.join(ch for ch in username.casefold() if ch.isalnum())
    if not nick:
        return False
    return ''.join(ch for ch in password.casefold()
                   if ch.isalnum()) == nick


@auth_bp.route('/register', methods=['POST'])
@rate_limit(max_requests=AUTH_REGISTER_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS, by_ip=True)  # Beta 121: balde por IP (farm de alts)
def register():
    # Beta 134 (500#32): quem estava logado neste aparelho antes do
    # cadastro; o cliente usa para nao misturar dados locais da
    # conta anterior com a nova. Capturado antes do establish, que
    # limpa a sessao.
    """Cria conta com nick e senha e abre a sessao. Acesso: publico (nome reservado e politica de
    senha conferidos no servidor).
    """
    _previous_username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 97: corpo não-objeto não é 500
    # Beta 98: username/senha não-texto (lista/dict) viram '' — antes o
    # str() gravava a repr ("['x']") como senha da conta nova.
    # Beta 98 (conf. 5x): surrogate solitário é conferido no valor CRU —
    # depois do text_field ele já teria virado '?' e a senha passaria.
    if not _utf8_ok(data.get('username', '')) or not _utf8_ok(data.get('password', '')):
        return jsonify({"error": "Dados inválidos."}), 400
    # Beta 111 (#209): NFC — nome digitado em forma decomposta
    # (macOS/iOS) é o mesmo nome, não erro de validação nem conta gêmea.
    username = unicodedata.normalize('NFC', _text_field(data.get('username', '')).strip())
    password = _text_field(data.get('password', ''))

    if not validate_username(username):
        return jsonify({"error": "O nome de usuário deve ter de 3 a 25 caracteres (letras, números, espaço, _ - ou .)."}), 400
    if not password_meets_policy(password) or _password_equals_nick(password, username):
        return jsonify({
            "error": "A senha deve ter de 7 a 128 caracteres, incluir letra ou número e um símbolo, e ser diferente do nick."
        }), 400
        
    # Beta 72: nomes de ADMIN_USERS também são reservados — antes, qualquer
    # pessoa registrava o nick do administrador configurado e herdava
    # is_user_admin pelo nome. Beta 151: a lista nao concede mais
    # admin, mas o nick segue reservado contra imitacao do dono.
    # Beta 120: comparação pelo esqueleto confusável — homóglifo de
    # reservado/ADMIN_USERS ('ａｄｍｉｎ', 'аdmin') também é reservado.
    # Beta 143 (500#67): aceite dos termos registrado com versao e
    # instante. Cliente atual manda terms_accepted=true e a versao
    # que leu em /auth/config; versao velha (termos mudaram com a
    # pagina aberta) recusa p/ reler, sem pagar scrypt. Cliente
    # antigo sem o campo segue aceito sem registro (compatibilidade;
    # exigir quebraria app velho em cache) — Beta 163: o registro
    # dessa conta nasce no proximo login (ver login()).
    _terms_accepted = data.get('terms_accepted')
    _terms_version = data.get('terms_version')
    if _terms_accepted is not None and _terms_accepted is not True:
        return jsonify({"error": "Aceite os termos atuais para criar a conta."}), 400
    # Volta dos juizes 357: versao declarada obrigatoria, igual a
    # vigente — sem versao nao grava aceite em silencio.
    if _terms_version != TERMS_VERSION:
        return jsonify({"error": "Os textos mudaram. Recarregue a página, leia a versão atual e aceite."}), 400
    # Rodada 354/355 + juiz 2: idade + aceite dos DOIS textos,
    # validacao estrita (<13 nao cria conta comum). Sem idade ou
    # sem um dos aceites, cadastro novo nao nasce.
    _age_band, _band_error = _declared_band(data)
    if _band_error:
        return jsonify({"error": _band_error}), 400
    _privacy_accepted = data.get('privacy_accepted')
    _privacy_version = data.get('privacy_version')
    if _privacy_accepted is not None and _privacy_accepted is not True:
        return jsonify({"error": "Aceite a Política de Privacidade atual para criar a conta."}), 400
    if _privacy_version != PRIVACY_VERSION:
        return jsonify({"error": "Os textos mudaram. Recarregue a página, leia a versão atual e aceite."}), 400
    # Juiz 2 (3): cadastro novo sem idade/aceites e RECUSADO (sem
    # caminho legado p/ conta nova; carencia e so p/ conta antiga).
    if (_age_band is None or _terms_accepted is not True
            or _privacy_accepted is not True):
        return jsonify({"error": "Informe sua data de nascimento e aceite os Termos de Uso e a Política de Privacidade para criar a conta."}), 400
    if _age_band == 'under_13':
        return jsonify({
            "error": "Menor de 13 anos não cria conta comum. Um responsável maior de 18 anos cria a conta de criança em Configurações, com autorização e PIN.",
            "error_code": "guardian_required"}), 403
    skeleton = confusable_skeleton(username)
    # Beta 137 (300#152): regra única (reservados + prefixos +
    # ADMIN_USERS pelo esqueleto), sem copiar a lista aqui.
    # Integracao 1 (B1/B2): dono + equipe (admin_users) tambem sao
    # reservados; a conferencia que vale roda no banco abaixo (e de
    # novo dentro da trava), esta e so a rejeicao rapida sem banco.
    if is_reserved_name(username, ADMIN_USERS):
        return jsonify({"error": "Este nome de usuário é reservado."}), 400
    # Beta 129 (500#7): nick em uso recusa ANTES de pagar o scrypt.
    # Beta 130 (500#73): o cadastro revela nick em uso (enumeracao) de
    # proposito — sem isso o jogador nao sabe por que o cadastro falhou;
    # o login segue generico e o throttle limita a varredura em massa.
    # A varredura definitiva continua dentro do BEGIN IMMEDIATE (a
    # corrida de gemeas segue fechada); esta e so rejeicao rapida.
    def _nick_taken(conn):
        # Ciclo 9 (latencia): candidatos pelo indice de esqueleto +
        # fallback das linhas ainda NULL (backfill em andamento),
        # reverificando o predicado original em Python so neles —
        # mesmo booleano da varredura inteira, incl. a excecao do
        # display com grafia exata. Colisao de username exige
        # username_skeleton = skeleton e a de display exige
        # display_skeleton = skeleton, entao nenhum colidente com
        # colunas preenchidas fica fora dos candidatos.
        wanted = username_fold(username)
        for r in conn.execute(
                "SELECT username, display_name FROM users "
                "WHERE username_skeleton = ? OR display_skeleton = ? "
                "OR username_skeleton IS NULL "
                "OR display_skeleton IS NULL",
                (skeleton, skeleton)):
            if confusable_skeleton(_as_text(r['username'])) == skeleton:
                return True
            other_display = _as_text(r['display_name'])
            if other_display and confusable_skeleton(other_display) == skeleton and \
                    username_fold(other_display) != wanted:
                return True
        return False
    with get_db() as conn:
        # Integracao 1 (B1/B2): nick do dono/funcionario nao cadastra,
        # nem homoglifo dele; recusar ANTES de pagar o scrypt.
        if is_reserved_name(username, staff_reserved_names(conn)):
            return jsonify({"error": "Este nome de usuário é reservado."}), 400
        if _nick_taken(conn):
            return jsonify({"error": "Nome de usuário já está em uso."}), 409
    try:
        pwd_hash = hash_password(password)  # Beta 135 (500#22): sob o semaforo
    except PasswordHashBusy:
        return _hash_busy_response()
    try:
        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")  # Beta 100: varredura+insert serializados — gêmeas acentuadas simultâneas escapavam
            # Beta 99: LOWER() do SQLite só dobra ASCII ('josé99' e
            # 'JOSÉ99' coexistiam); casefold+NFC em Python fecha a gêmea.
            # Beta 120: esqueleto confusável fecha também a gêmea
            # homóglifa (cirílico/grego/largura cheia) de username
            # existente e de display_name alheio — neste último só a
            # variante homóglifa: nick igual à grafia exata do display
            # name de outra conta segue permitido, como antes.
            # Integracao 1 (B1): re-checa dono/equipe DENTRO da trava
            # (a criacao de funcionario toma a mesma trava global):
            # funcionario criado entre a rejeicao rapida e o insert
            # nao deixa o nick nascer dos dois lados.
            if is_reserved_name(username, staff_reserved_names(conn)):
                return jsonify({"error": "Este nome de usuário é reservado."}), 400
            if _nick_taken(conn):
                return jsonify({"error": "Nome de usuário já está em uso."}), 409
            cursor = conn.cursor()
            initial_coins = NEW_ACCOUNT_COINS  # Beta 137 (300#153)
            initial_is_admin = 0

            # Beta 52: conta nova já nasce "calibrated=1" (a calibração
            # obrigatória foi excluída; o flag é só compatibilidade e o
            # rating ranqueado liquida desde a primeira partida).
            cursor.execute(
                # Ciclo 9: colunas de esqueleto/fold gravadas no
                # nascimento (display nasce '' -> esqueleto ''; a
                # cura do boot troca p/ username anulando a coluna
                # e o backfill recomputa — nao mudar display_name
                # aqui, mudaria dado/payload).
                "INSERT INTO users (username, password, coins, rating, calibrated, is_admin, country_code, country_locked, username_skeleton, display_skeleton, username_fold, age_band, account_kind, profile_visibility, age_declared_at, legal_grace_until, password_set_by_user, account_created_at) VALUES (?, ?, ?, ?, 1, ?, '', 0, ?, '', ?, ?, 'standard', ?, ?, 0, 1, ?)",
                (username, pwd_hash, initial_coins, NEW_ACCOUNT_RATING, initial_is_admin, skeleton, username_fold(username),
                 _age_band,
                 'private' if _age_band == '13_17' else 'public',
                 int(time.time()), int(time.time()))
            )
            user_id = cursor.lastrowid
            # Beta 121 (anti-farm doar/presentear + excluir + recriar):
            # as 100 moedas iniciais ficam marcadas em server_state
            # (sem migração, como a marca do top-up do reset) e não são
            # doáveis/presenteáveis nas primeiras 24 h da conta — ver
            # _welcome_coins_locked em blueprints/social.py. Gastar na
            # loja/nome/clube segue livre; só a transferência a outra
            # conta/cofre espera. Recriar o mesmo nick regrava a marca.
            mark_new_account_welcome(conn, username, initial_coins)  # Beta 137 (300#153)
            # Rodada 354/355: aceite explicito na MESMA transacao da
            # conta, append-only em legal_acceptances por user_id
            # (nick recriado e outro user_id: sem heranca). A marca
            # antiga em server_state (Beta 143/163) nao e mais lida
            # nem regravada em silencio; apaga a obsoleta do nick.
            conn.execute(
                "DELETE FROM server_state WHERE key = ?",
                (f"terms_accepted:{username.casefold()}",))
            _documents = tuple(
                doc for doc, ok in (('terms', _terms_accepted),
                                    ('privacy', _privacy_accepted))
                if ok is True)
            if _documents:
                record_terms_acceptance(
                    conn, username, 'password_register',
                    documents=_documents)
        # Ciclo 8: nick reciclado nao herda o cache Bermuda em
        # memoria do dono anterior (import tardio: user importa
        # auth; pos-commit do cadastro, como reset/exclusao).
        from blueprints.user import invalidate_classic_profile_cache
        invalidate_classic_profile_cache(username)
        _payload = {
            "success": True,
            "user_id": user_id,
            "coins": initial_coins,
            "rating": NEW_ACCOUNT_RATING,
            "username": username,
            "is_admin": bool(initial_is_admin),
            "age_band": _age_band,
            "needs_legal_action": False,
            "terms_version": TERMS_VERSION,
            "privacy_version": PRIVACY_VERSION
        }
        # Beta 134 (500#32): so quando havia outra conta logada.
        if isinstance(_previous_username, str) and _previous_username \
                and _previous_username != username:
            _payload["previous_username"] = _previous_username
        response = jsonify(_payload)
        # Beta 72: cadastro é autenticação fresca (auth_time).
        # Beta 137 (500#71): mas o metodo e "register" — fresco nao
        # basta p/ vincular Google novo; exige re-login por senha.
        _established = establish_authenticated_session(username, response, fresh_authentication=True, auth_method="register")
        if _established.status_code == 200:
            # Beta 140 (500#76, parcial): auditoria sem PII.
            record_security_event('register', username=username)  # conn do cadastro ja fechou aqui  # Beta 150 (500#76)
        return _established
    except IntegrityError:
        return jsonify({"error": "Nome de usuário já está em uso."}), 409

@auth_bp.route('/login', methods=['POST'])
@rate_limit(max_requests=AUTH_LOGIN_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS, by_ip=True)  # Beta 121: idem
def login():
    # Beta 134 (500#32): idem cadastro — conta anterior da sessao,
    # capturada antes de o establish limpar a sessao.
    """Entra com nick e senha e abre a sessao. Acesso: publico com as credenciais da propria conta."""
    _previous_username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 97: corpo não-objeto não é 500
    # Beta 98: idem ao cadastro — não-texto é credencial inválida, não repr.
    # Beta 98 (conf. 5x): surrogate conferido no valor CRU (idem cadastro).
    if not _utf8_ok(data.get('username', '')) or not _utf8_ok(data.get('password', '')):
        return jsonify({"error": "Nick ou senha incorretos."}), 401
    # Beta 111 (#209): NFC — nome digitado em forma decomposta
    # (macOS/iOS) é o mesmo nome, não erro de validação nem conta gêmea.
    username = unicodedata.normalize('NFC', _text_field(data.get('username', '')).strip())
    password = _text_field(data.get('password', ''))
    if not username or not password:
        return jsonify({"error": "Nick ou senha incorretos."}), 401
    # Beta 93: senha com surrogate solitário (JSON \ud800) estoura
    # UnicodeEncodeError no check_password_hash/.encode() — 400, nunca 500.
    try:
        password.encode('utf-8')
        username.encode('utf-8')
    except (UnicodeEncodeError, UnicodeDecodeError):
        return jsonify({"error": "Nick ou senha incorretos."}), 401

    client_ip = request.remote_addr or 'unknown'
    if login_throttle.is_blocked(client_ip, username):
        # Beta 140 (500#76, parcial): bloqueio auditado, sem PII.
        record_security_event('login_blocked', username=username)  # Beta 150 (500#76)
        # Beta 135 (500#74): paga o hash dummy (sob o semaforo) antes
        # do 429 — responder na hora distinguia, pelo relogio, nick
        # bloqueado de nick livre/senha errada (que pagam o scrypt).
        try:
            check_password_limited(DUMMY_PASSWORD_HASH, password)
        except PasswordHashBusy:
            return _hash_busy_response()
        response = jsonify({"error": "Muitas tentativas de login. Aguarde alguns minutos e tente de novo."})
        response.headers['Retry-After'] = str(login_throttle.retry_after(client_ip, username) or AUTH_LOGIN_BLOCKED_RETRY_AFTER_FALLBACK_SECONDS)  # Beta 129 (500#15)
        return response, 429

    with get_db() as conn:
        # Beta 110 (300#156): a consulta buscava colunas nunca usadas;
        # CAST casa username gravado em BLOB (antes: 401 p/ a senha certa).
        # O COLLATE NOCASE só dobra ASCII: 'JOSÉ99' não achava a conta
        # 'josé99' que o cadastro (NFC+casefold) considera a mesma. Sem
        # acerto exato, localiza por NFC+casefold em Python, espelhando
        # o cadastro; o acerto exato vem primeiro para contas gêmeas
        # legadas (anteriores à regra) entrarem na conta digitada.
        user = conn.execute(
            "SELECT id, username, password, is_banned, ban_reason, ban_expires_at FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)
        ).fetchone()
        if not user:
            # Ciclo 9 (latencia): candidatos pelo indice de fold +
            # fallback NULL, reverificados em Python, ORDER BY id —
            # a ordem da varredura antiga (gemea legada ana/Ana:
            # login 'ANA' segue caindo na de menor id; o canonical
            # do social segue na ordem binaria do username).
            wanted = username_fold(username)
            user = next(
                (r for r in conn.execute(
                    "SELECT id, username, password, is_banned, ban_reason, ban_expires_at FROM users "
                    "WHERE username_fold = ? OR username_fold IS NULL ORDER BY id",
                    (wanted,))
                 if username_fold(_as_text(r['username'])) == wanted),
                None)
        if not user:
            # Hash de mentira: o tempo de resposta não revela se o nick existe.
            try:
                check_password_limited(DUMMY_PASSWORD_HASH, password)  # Beta 135 (500#22)
            except PasswordHashBusy:
                return _hash_busy_response()
            login_throttle.record_failure(client_ip, username)
            record_security_event('login_failed', username=username, conn=conn)  # Beta 150 (500#76)
            return jsonify({"error": "Nick ou senha incorretos."}), 401

        stored_password = _as_text(user['password'])
        # Beta 129 (500#4/#5/#6): parser com tetos (malformado e 401,
        # nunca 500 nem DoS), hash fraco migra e falha barata paga o
        # dummy para nao vazar o formato pelo relogio.
        # Beta 135 (500#22): tudo sob o semaforo; saturado e 429 sem
        # contar falha no throttle (fila nao e senha errada).
        try:
            valid_password, needs_rehash, expensive = verify_password(
                stored_password, password, raise_on_busy=True)
            if not valid_password and not expensive:
                check_password_limited(DUMMY_PASSWORD_HASH, password)
        except PasswordHashBusy:
            return _hash_busy_response()
        if not valid_password:
            login_throttle.record_failure(client_ip, username)
            record_security_event('login_failed', username=username, conn=conn)  # Beta 150 (500#76)
            return jsonify({"error": "Nick ou senha incorretos."}), 401
        is_banned, reason, ban_expires_at = resolve_user_ban_status(conn, user)
        if is_banned:
            msg = f"Conta suspensa pela administração: {reason}" if reason else "Conta suspensa pela administração."
            if ban_expires_at:
                msg += f" (até {ban_expires_at} UTC)"
            return jsonify({
                "error": msg,
                "banned": True,
                "ban_reason": reason,
                "ban_expires_at": ban_expires_at,
            }), 403
        login_throttle.reset(client_ip, username)

        if needs_rehash:  # Beta 129: legado, pbkdf2 e scrypt fraco migram
            try:
                new_hash = hash_password(password)  # Beta 135 (500#22)
            except PasswordHashBusy:
                return _hash_busy_response()
            conn.execute("UPDATE users SET password = ? WHERE id = ?", (new_hash, user['id']))
        # Beta 110 (300#156): rowcount conferido — conta apagada entre a
        # leitura e a escrita é 401, não 500 no establish.
        if conn.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user['id'],)).rowcount != 1:
            return jsonify({"error": "Nick ou senha incorretos."}), 401
        username = _as_text(user['username'])  # Beta 110: BLOB decodificado p/ a sessão
        # Beta 163 (500#67): conta sem registro de aceite (cliente
        # antigo no cadastro, conta anterior a Beta 143 ou versao
        # dos termos mudou) ganha o registro neste login — a tela
        # de entrada exibe os links dos termos e entrar e uso
        # continuado (via "password_login", sem fingir checkbox).
        # Registro valido da versao vigente nao e reescrito. Na
        # mesma transacao do last_login: senha provada e conta
        # existente (rowcount acima), nunca em login recusado.
        # Rodada 354/355: login NAO grava aceite. Quem esta sem
        # idade/aceite atual recebe needs_legal_action no payload
        # e a carencia registrada; o clique real acontece no
        # modal (blueprints/privacy.py).
        _state = _legal_account_state(conn, username)
        if _state:
            _ensure_legal_grace(conn, _state)

    # Beta 87 (C6): o payload era montado ANTES do establish (que limpa a
    # sessão e gera outro CSRF) — o token do corpo era o da sessão antiga
    # e toda escrita com ele dava 403. Estabelece primeiro, monta depois.
    # Beta 72: login por senha é autenticação fresca (auth_time).
    # Beta 137 (500#71): metodo "password" libera vinculo Google novo.
    response = establish_authenticated_session(username, jsonify({}), fresh_authentication=True, auth_method="password")
    # Beta 135 (500#30): corrida de revogacao no establish devolve
    # 401 sem sessao/cookie — nao montar payload de sucesso por cima.
    if response.status_code != 200:
        return response
    # Beta 140 (500#76, parcial): sucesso auditado, sem PII.
    record_security_event('login_success', username=username)  # Beta 150 (500#76)
    _payload = build_auth_payload(username)
    # Beta 134 (500#32): so quando a conta trocou de verdade.
    if isinstance(_previous_username, str) and _previous_username \
            and _previous_username != username:
        _payload["previous_username"] = _previous_username
    response.set_data(json.dumps(_payload))
    return response

@auth_bp.route('/auth/me', methods=['GET'])
# Beta 70: era um dos últimos GETs sem teto (chamado na abertura e ao
# voltar para a aba); 120/min por conta/IP não atrapalha o uso normal.
@rate_limit(max_requests=AUTH_ME_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def auth_me():
    """Dados da conta da sessao (perfil, rating, inventario). Acesso: logado; anonimo recebe 401."""
    username = session.get('username')
    # Juiz 3 volta 3: a linha legal ja veio na query unica de
    # identidade do before_request (g.legal_gate_row); reaproveita
    # em vez de reler users/legal_acceptances no /auth/me.
    _prefetched = getattr(g, 'legal_gate_row', None)
    if not isinstance(_prefetched, dict) or \
            _as_text(_prefetched.get('username')) != username:
        _prefetched = None
    payload = build_auth_payload(
        username, request.args.get('avatar_hash') or '',
        prefetched_row=_prefetched) \
        if isinstance(username, str) and username else None
    if not payload:
        # Beta 110 (300#161): limpar só a sessão deixava o cookie
        # persistente vivo p/ restaurar a conta que não existe mais.
        revoke_remember_token(remember_cookie_from_request(), expected_username=username)  # Beta 136: so token da propria conta
        return _end_session_response({"authenticated": False}), 401
    return jsonify(payload)

@auth_bp.route('/auth/country/detect', methods=['POST'])
@rate_limit(max_requests=AUTH_COUNTRY_DETECT_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def detect_country():
    """Contas com Google sem bandeira: define o país pela região do idioma do aparelho (uma única vez). Acesso: logado com conta Google vinculada, uma unica vez."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Entre na sua conta para continuar."}), 401
    with get_db() as conn:
        user = conn.execute("SELECT google_sub, country_code FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()  # Beta 110: BLOB
        if not user or not google_sub_sane(user['google_sub']):  # Beta 133 (500#327)
            return jsonify({"error": "Vincule uma conta Google para receber a bandeira."}), 403
        if _as_text(user['country_code']):
            return jsonify({"country_code": _as_text(user['country_code']), "detected": False})  # Beta 93: BLOB decodifica
        detected = country_from_accept_language(request.headers.get('Accept-Language', ''))
        if not detected:
            return jsonify({"country_code": "", "detected": False,
                            "message": "O idioma do aparelho não informa a região do país."})
        conn.execute("UPDATE users SET country_code = ?, country_locked = 1 WHERE CAST(username AS TEXT) = ? AND COALESCE(CAST(country_code AS TEXT), '') = ''",  # Beta 95: NULL não casava
                     (detected, username))
    return jsonify({"country_code": detected, "detected": True})


@auth_bp.route('/logout', methods=['POST'])
# Beta 72: teto folgado anti-martelada (logout normal é raro).
@rate_limit(max_requests=AUTH_LOGOUT_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def logout():
    # Beta 120: nenhum token pendente desta requisição pode voltar no
    # after_request por cima do clear (precedência do clear em xadrez.py).
    """Encerra a sessao atual e revoga o token deste aparelho. Acesso: qualquer sessao; idempotente
    sem login.
    """
    g.pending_remember_token = None
    g.clear_remember_cookie = True
    if session.get('username'):
        # Beta 140 (500#76, parcial): logout auditado, sem PII.
        record_security_event('logout', username=session.get('username'))  # Beta 150 (500#76)
        # Beta 87 (C2): logout explícito também derruba o predecessor em graça
        # de rotação (60 s) — antes ele restaurava a sessão após o logout.
        # Beta 139 (500#35): predecessores ANTES de revogar o token —
        # a familia e lida da linha do token apresentado; depois do
        # DELETE ela nao existe mais e o predecessor sobrevivia.
        # Beta 143 (500#25): remember lido pelo nome atual ou antigo (__Host-).
        revoke_rotated_predecessors(session.get('username') or '', remember_cookie_from_request())
        revoke_remember_token(remember_cookie_from_request(), expected_username=session.get('username'))  # Beta 136: idem
        # Beta 142 (500#23): apaga a familia inteira do aparelho —
        # copia antiga do cookie de sessao Flask morre junto (a
        # validacao exige linha da familia), sem derrubar os outros
        # aparelhos, que tem familias proprias.
        revoke_session_family(session.get('username') or '',
                              session.get('session_family'))
    else:
        # Beta 120: logout só com o cookie remember (sem sessão Flask):
        # o hook global não restaura mais neste endpoint; revoga o
        # token apresentado e os predecessores buscando o dono pelo
        # hash, sem estabelecer sessão nenhuma.
        revoke_remember_token_and_predecessors(
            remember_cookie_from_request())
    return _end_session_response({"success": True}, clear_site_data=True)  # Beta 129 (500#36)

@auth_bp.route('/auth/config', methods=['GET'])
@rate_limit(max_requests=AUTH_CONFIG_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def auth_config():
    """Configuracao publica do cliente (Google ligado ou nao, nome, versao). Acesso: publico."""
    configured = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
    return jsonify({
        "google_enabled": configured,
        "app_name": APP_NAME,
        "version": APP_VERSION,
        "terms_version": TERMS_VERSION,  # Beta 143 (500#67)
        "privacy_version": PRIVACY_VERSION,  # Rodada 354/355
        # Beta 97: tipo/persistência do banco não vão para endpoint público
        # (o cliente só usa google_enabled); /health mantém para monitoramento.
        # Beta 136 (500#42): idem; /auth/config anonimo nao cria sessao.
    })


@auth_bp.route('/account/password', methods=['POST'])
# Beta 69: era o único POST autenticado sensível sem rate limit — com uma
# sessão válida (cookie vazado), a senha atual podia ser testada sem teto.
# O limite é por usuário+endpoint, como no restante do app.
@rate_limit(max_requests=AUTH_PASSWORD_CHANGE_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def change_password():
    """Troca a senha da propria conta e derruba as outras sessoes. Acesso: logado, provando a senha
    atual.
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))  # Beta 97: corpo não-objeto não é 500
    current = data.get('current_password', '')
    new = data.get('new_password', '')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    if not password_meets_policy(new) or _password_equals_nick(new, username or ''):
        return jsonify({"error": "A senha deve ter de 7 a 128 caracteres, incluir letra ou número e um símbolo, e ser diferente do nick."}), 400
    with get_db() as conn:
        # Juiz 2 (10): conta de crianca troca senha so com o PIN do
        # responsavel (alem da senha atual).
        _state = _legal_account_state(conn, username)
        if _state and _state['is_child']:
            from blueprints.privacy import _verify_pin
            _pin_ok, _pin_error = _verify_pin(
                conn, _state['user_id'],
                data.get('current_pin', data.get('pin')))
            if not _pin_ok:
                return jsonify({"error": _pin_error,
                                "error_code":
                                "guardian_pin_required"}), 403
        user = conn.execute("SELECT password, auth_version FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()  # Beta 110: BLOB; Beta 121: auth_version p/ revogação saneada
        stored = _as_text(user['password']) if user else ''  # Beta 92: BLOB decodifica em vez de 500 na troca
        # Beta 110: senha legada em texto puro (sessão restaurada de antes
        # da migração) nunca trocava — 403 mesmo com a senha certa. Mesmo
        # critério do login: hash confere no hash, legado compara em
        # tempo constante; a troca grava hash novo.
        # Beta 129 (500#5): mesmo parser do login (malformado nao e 500).
        # Beta 135 (500#22): sob o semaforo; saturado e 429, sem trocar nada.
        try:
            _valid, _rehash, _expensive = verify_password(stored, current, raise_on_busy=True) \
                if isinstance(current, str) and _utf8_ok(current) and bool(stored) else (False, False, False)
            # Beta 136: verificacao barata (legado/malformado) paga o
            # dummy — tempo igual ao scrypt, sem vazar o formato.
            if not _expensive and isinstance(current, str) and _utf8_ok(current):
                check_password_limited(DUMMY_PASSWORD_HASH, current)
            valid = _valid
        except PasswordHashBusy:
            return _hash_busy_response()
        if not valid:
            # Beta 140 (500#76, parcial): falha auditada, sem PII.
            record_security_event('password_change_failed', username=username, conn=conn)  # Beta 150 (500#76)
            return jsonify({"error": "Senha atual incorreta."}), 403
        if new == current:  # Beta 97: trocar pela mesma senha não revoga nada à toa
            return jsonify({"error": "A nova senha deve ser diferente da atual."}), 400
        try:
            new_hash = hash_password(new)  # Beta 135 (500#22)
        except PasswordHashBusy:
            return _hash_busy_response()
        # Beta 121: versão saneada+1 em Python — COALESCE+1 cru com
        # auth_version 'lixo'/gigante não mudava a versão da sessão e
        # a troca de senha não revogava as outras sessões Flask.
        if conn.execute(
            "UPDATE users SET password = ?, auth_version = ?, recovery_code_hash = NULL, recovery_code_created_at = 0 WHERE CAST(username AS TEXT) = ?",
            (new_hash,
             next_auth_version(user['auth_version'] if user else None),
             username)).rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404  # Beta 110: sem sucesso fantasma
        # Beta 135 (500#10): marca da troca na mesma transacao — as
        # outras sessoes/aparelhos veem password_changed_at no
        # /auth/me e avisam o dono (antes a troca era silenciosa p/
        # quem nao fez). Persiste ate a proxima troca.
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (f"password_changed:{username.casefold()}", repr(time.time())))
    # Beta 72: trocar a senha NÃO desvincula o Google (o vínculo é do
    # dono da conta; desvincular sem aviso trancaria quem entra pelo
    # Google), mas revoga todas as sessões/remember-tokens como já fazia.
    revoke_user_sessions(username)
    record_security_event('password_changed', username=username)  # Beta 150 (500#76)
    return _end_session_response({"success": True, "message": "Senha alterada. Entre novamente."}, clear_site_data=True)  # Beta 129 (500#36)


# Ciclo 2: codigo de recuperacao de uso unico (cadastro nao coleta
# e-mail; sem provedor de envio). 80 bits, so hash no banco amarrado
# ao id, prova = senha atual ou Google fresco (sessao restaurada nao
# basta). Uso consome, revoga sessoes e entra com a senha nova.
_RECOVERY_ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ'


def _normalize_recovery_code(raw):
    if not isinstance(raw, str):
        return ''
    cleaned = re.sub(r'[\s-]', '', raw.strip().upper())
    if cleaned.startswith('CAPY'):
        cleaned = cleaned[4:]
    cleaned = cleaned.replace('O', '0').replace('I', '1').replace('L', '1')
    if len(cleaned) != 16 or any(ch not in _RECOVERY_ALPHABET for ch in cleaned):
        return ''
    return cleaned


def _recovery_hash(user_id, normalized):
    return hashlib.sha256(
        f'capy-recovery-v1:{user_id}:{normalized}'.encode()).hexdigest()


def _recovery_proof_ok(conn, username, data):
    """(ok, busy_response). Senha atual OU Google fresco <=600s."""
    if _google_session_fresh():
        return True, None
    current = data.get('current_password', '')
    user = conn.execute(
        "SELECT password FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    stored = _as_text(user['password']) if user else ''
    try:
        valid, _rehash, expensive = verify_password(
            stored, current, raise_on_busy=True) \
            if isinstance(current, str) and _utf8_ok(current) and stored \
            else (False, False, False)
        if not expensive and isinstance(current, str) and _utf8_ok(current):
            check_password_limited(DUMMY_PASSWORD_HASH, current)
    except PasswordHashBusy:
        return False, _hash_busy_response()
    return valid, None


def _recovery_proof_error(conn, username):
    """403 tratavel da prova de recuperacao (Ciclo 6).

    Conta criada pelo Google tem senha aleatoria desconhecida: o
    erro seco "Senha atual incorreta." era um beco. O caminho de
    reautenticacao ja existia no back (logado, GET /auth/google
    com a mesma conta vinculada renova o frescor sem logout —
    intent 'link', mesmo sub nao exige frescor e o callback abre
    sessao google fresca); faltava a UI saber disso. Contrato:
    code='recovery_proof_required', google_linked diz se ha
    Google p/ reautenticar, google_reauth_url e o destino (None
    sem vinculo: so senha), janela em
    recovery_fresh_window_seconds. Nada enfraquece: a prova
    continua senha atual OU Google fresco <=600 s. Cliente antigo
    ignora os campos e ve o mesmo erro de sempre.
    """
    row = conn.execute(
        "SELECT google_sub FROM users WHERE CAST(username AS TEXT) = ?",
        (username,)).fetchone()
    linked = bool(row) and google_sub_sane(row['google_sub'])
    return jsonify({
        "error": "Senha atual incorreta.",
        "code": "recovery_proof_required",
        "google_linked": linked,
        "google_fresh": _google_session_fresh(),
        "google_reauth_url": "/auth/google" if linked else None,
        "recovery_fresh_window_seconds": RECOVERY_FRESH_WINDOW_SECONDS,
    }), 403


@auth_bp.route('/account/recovery-code', methods=['POST'])
@rate_limit(max_requests=AUTH_PASSWORD_CHANGE_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def generate_recovery_code():
    """Gera codigo de recuperacao de uso unico (mostrado uma vez).
    Acesso: logado, provando senha atual ou Google fresco."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    with get_db() as conn:
        ok, busy = _recovery_proof_ok(conn, username, data)
        if busy:
            return busy
        if not ok:
            record_security_event('recovery_code_generate_failed',
                                  username=username, conn=conn)
            return _recovery_proof_error(conn, username)
        if _recovery_blocked_for_staff_name(conn, username):
            record_security_event('recovery_code_generate_failed',
                                  username=username, conn=conn)
            return jsonify({"error": "Código de recuperação indisponível para esta conta."}), 403
        row = conn.execute(
            "SELECT id FROM users WHERE CAST(username AS TEXT) = ?",
            (username,)).fetchone()
        if not row:
            return jsonify({"error": "Conta não encontrada."}), 404
        normalized = ''.join(secrets.choice(_RECOVERY_ALPHABET)
                             for _ in range(16))
        created_at = int(time.time())
        if conn.execute(
                "UPDATE users SET recovery_code_hash = ?, "
                "recovery_code_created_at = ? WHERE id = ?",
                (_recovery_hash(row['id'], normalized), created_at,
                 row['id'])).rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404
    record_security_event('recovery_code_generated', username=username)
    grouped = '-'.join(normalized[i:i + 4] for i in range(0, 16, 4))
    return jsonify({"success": True,
                    "recovery_code": f'CAPY-{grouped}',
                    "recovery_code_created_at": created_at})


@auth_bp.route('/account/recovery-code/revoke', methods=['POST'])
@rate_limit(max_requests=AUTH_PASSWORD_CHANGE_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def revoke_recovery_code():
    """Revoga o codigo de recuperacao vigente. Acesso: logado,
    provando senha atual ou Google fresco."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    data = _json_dict(request.get_json(silent=True))
    with get_db() as conn:
        ok, busy = _recovery_proof_ok(conn, username, data)
        if busy:
            return busy
        if not ok:
            record_security_event('recovery_code_generate_failed',
                                  username=username, conn=conn)
            return _recovery_proof_error(conn, username)
        conn.execute(
            "UPDATE users SET recovery_code_hash = NULL, "
            "recovery_code_created_at = 0 "
            "WHERE CAST(username AS TEXT) = ?", (username,))
    record_security_event('recovery_code_revoked', username=username)
    return jsonify({"success": True, "recovery_code_created_at": None})


@auth_bp.route('/auth/recovery/reset', methods=['POST'])
@rate_limit(max_requests=AUTH_REGISTER_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS, by_ip=True)
def recovery_reset():
    """Redefine a senha com nick + codigo de recuperacao.
    Acesso: publico (erro generico unico, throttle proprio)."""
    data = _json_dict(request.get_json(silent=True))
    username = _text_field(data.get('username', '')).strip()
    new = data.get('new_password', '')
    normalized = _normalize_recovery_code(data.get('recovery_code', ''))
    generic = (jsonify({"error": "Nick ou código de recuperação incorretos."}), 401)
    if not password_meets_policy(new) or _password_equals_nick(new, username):
        return jsonify({"error": "A senha deve ter de 7 a 128 caracteres, incluir letra ou número e um símbolo, e ser diferente do nick."}), 400
    # Ciclo 3 (P14): compara NORMALIZADO — a forma completa
    # CAPY-XXXX-... (prefixo/hifens/caixa) tambem e o codigo; antes
    # ela virava a senha e quem achasse o papel entrava depois do uso.
    # Simbolos fora tambem (codigo + '!' e o mesmo papel).
    if isinstance(new, str) and normalized and _normalize_recovery_code(
            re.sub(r'[^A-Za-z0-9]', '', new)) == normalized:
        return jsonify({"error": "A nova senha deve ser diferente do código de recuperação."}), 400
    client_ip = request.remote_addr or 'unknown'
    if recovery_throttle.is_blocked(client_ip, username):
        record_security_event('recovery_reset_blocked', username=username)
        response = jsonify({"error": "Muitas tentativas. Aguarde alguns minutos e tente de novo."})
        response.headers['Retry-After'] = str(
            recovery_throttle.retry_after(client_ip, username) or AUTH_RECOVERY_RETRY_FALLBACK_SECONDS)
        return response, 429
    with get_db() as conn:
        user = conn.execute(
            "SELECT id, username, auth_version, is_banned, ban_reason, "
            "ban_expires_at, recovery_code_hash FROM users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not user:
            # Ciclo 3 (P15): sem varrer users em Python (rota publica:
            # nick inexistente transferia a tabela inteira).
            # Ciclo 10 (adversarial P3): candidatos pelo indice de
            # fold + fallback NULL, igual ao login (ciclo 9) — o LIKE
            # antigo tinha comprimento fixo e a variante que muda de
            # tamanho no fold ('SSREI9' p/ conta 'ßrei9', İ, ﬀ) nunca
            # casava, embora o login aceitasse: codigo certo virava
            # 401 generico. Reverificacao NFC+casefold e ordem por
            # id iguais ao login; erro generico nao muda.
            wanted = username_fold(username)
            user = next(
                (r for r in conn.execute(
                    "SELECT id, username, auth_version, is_banned, "
                    "ban_reason, ban_expires_at, recovery_code_hash "
                    "FROM users WHERE username_fold = ? "
                    "OR username_fold IS NULL ORDER BY id", (wanted,))
                 if username_fold(_as_text(r['username'])) == wanted),
                None)
        stored_hash = _as_text(user['recovery_code_hash']) if user else ''
        if not re.fullmatch(r'[0-9a-f]{64}', stored_hash or ''):
            stored_hash = '0' * 64
        candidate = _recovery_hash(user['id'] if user else 0, normalized)
        if not user or not normalized or not hmac.compare_digest(
                candidate, stored_hash):
            recovery_throttle.record_failure(client_ip, username)
            record_security_event('recovery_reset_failed',
                                  username=username, conn=conn)
            return generic
        if _recovery_blocked_for_staff_name(
                conn, _as_text(user['username'])):
            # Mesmo erro generico: nao vira oraculo de nick da equipe.
            recovery_throttle.record_failure(client_ip, username)
            record_security_event('recovery_reset_failed',
                                  username=username, conn=conn)
            return generic
        is_banned, reason, ban_expires_at = resolve_user_ban_status(conn, user)
        if is_banned:
            msg = f"Conta suspensa pela administração: {reason}" if reason else "Conta suspensa pela administração."
            if ban_expires_at:
                msg += f" (até {ban_expires_at} UTC)"
            return jsonify({"error": msg, "banned": True,
                            "ban_reason": reason,
                            "ban_expires_at": ban_expires_at}), 403
        try:
            new_hash = hash_password(new)
        except PasswordHashBusy:
            return _hash_busy_response()
        real_username = _as_text(user['username'])
        if conn.execute(
                "UPDATE users SET password = ?, auth_version = ?, "
                "recovery_code_hash = NULL, recovery_code_created_at = 0 "
                "WHERE id = ? AND CAST(recovery_code_hash AS TEXT) = ?",
                (new_hash, next_auth_version(user['auth_version']),
                 user['id'], stored_hash)).rowcount != 1:
            recovery_throttle.record_failure(client_ip, username)
            return generic
        conn.execute(
            "INSERT INTO server_state (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (f"password_changed:{real_username.casefold()}",
             repr(time.time())))
        _state = _legal_account_state(conn, real_username)
        if _state:
            _ensure_legal_grace(conn, _state)
    revoke_user_sessions(real_username)
    recovery_throttle.reset(client_ip, username)
    record_security_event('recovery_reset_success', username=real_username)
    response = establish_authenticated_session(
        real_username, jsonify({}), fresh_authentication=True,
        auth_method="password")
    if response.status_code != 200:
        return jsonify({"success": True,
                        "message": "Senha alterada. Entre novamente."})
    payload = build_auth_payload(real_username)
    if payload is None:
        return jsonify({"success": True,
                        "message": "Senha alterada. Entre novamente."})
    response.set_data(json.dumps(
        {"success": True, **payload}, ensure_ascii=False))
    response.content_type = 'application/json'
    return response


@auth_bp.route('/account/logout_all', methods=['POST'])
# Beta 72: idem — teto folgado, só contra martelada.
@rate_limit(max_requests=AUTH_LOGOUT_ALL_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def logout_all():
    """Derruba todas as sessoes da propria conta. Acesso: logado (so a propria conta)."""
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado."}), 401
    with get_db() as conn:
        # Beta 121: idem troca de senha — lê e grava a versão saneada+1.
        row = conn.execute("SELECT auth_version FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
        if not row or conn.execute(
                "UPDATE users SET auth_version = ? WHERE CAST(username AS TEXT) = ?",
                (next_auth_version(row['auth_version']), username)).rowcount != 1:
            return jsonify({"error": "Conta não encontrada."}), 404
    revoke_user_sessions(username)
    record_security_event('logout_all', username=username)  # Beta 150 (500#76)
    return _end_session_response({"success": True}, clear_site_data=True)  # Beta 129 (500#36)


# Beta 149 (500#29): sessoes por aparelho. A lista mostra rotulo do
# aparelho, IP mascarado e datas (sem token/hash/UA cru); revogar um
# aparelho nao derruba os outros (sair de todos segue acima). Botao
# na tela e outra frente; o backend ja fecha o buraco de nao ter
# como derrubar so o aparelho perdido/roubado.
@auth_bp.route('/account/sessions', methods=['GET'])
@rate_limit(max_requests=AUTH_SESSIONS_LIST_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def list_account_sessions():
    """Lista os aparelhos/sessoes da propria conta, sem token nem IP cru. Acesso: logado (so a
    propria conta).
    """
    username = session.get('username')
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    return jsonify({"sessions": list_user_sessions(
        username,
        current_family=session.get('session_family'),
        current_token=remember_cookie_from_request())})


@auth_bp.route('/account/sessions/revoke', methods=['POST'])
@rate_limit(max_requests=AUTH_SESSION_REVOKE_RATE_LIMIT, window_seconds=AUTH_RATE_WINDOW_SECONDS)
def revoke_account_session():
    """Revoga uma sessao/aparelho da propria conta pelo id opaco. Acesso: logado (sessao alheia e
    inexistente respondem igual).
    """
    username = session.get('username')
    data = _json_dict(request.get_json(silent=True))
    if not username:
        return jsonify({"error": "Não autenticado.",
                        "error_code": "not_authenticated"}), 401
    # So o campo conhecido e texto no formato do identificador opaco:
    # corpo torto nao revoga nada (mesma regra das preferencias).
    if set(data) != {'id'} or not isinstance(data.get('id'), str):
        return jsonify({"error": "Dados inválidos.",
                        "error_code": "invalid_data"}), 400
    revoked_current = revoke_user_session(
        username, data['id'],
        current_family=session.get('session_family'),
        current_token=remember_cookie_from_request())
    if revoked_current is None:
        # Inexistente e de outra conta respondem igual: a lista e so
        # da propria conta, sem oraculo de sessao alheia.
        return jsonify({"error": "Sessão não encontrada.",
                        "error_code": "session_not_found"}), 404
    record_security_event('session_revoked', username=username)  # Beta 150 (500#76)
    if revoked_current:
        # Revogou o proprio aparelho: encerra ja, sem esperar a
        # proxima requisicao descobrir a familia morta.
        return _end_session_response(
            {"success": True, "revoked_current": True},
            clear_site_data=True)
    return jsonify({"success": True, "revoked_current": False})
