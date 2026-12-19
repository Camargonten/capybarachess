"""Autenticação: cadastro, login (senha e Google via xadrez.py), sessão,
perfil público do próprio usuário e troca de senha.

Convenções: senha sempre com hash (legado em texto puro só é aceito para
migrar no login); conta Google exige autenticação fresca (<10 min) nas
operações sensíveis; respostas de erro são JSON {"error": ...} em pt,
traduzidas no cliente.
"""
import hashlib
import json
import os
import time
import unicodedata
from flask import Blueprint, g, jsonify, request, session
from core.db import IntegrityError, get_db, resolve_user_ban_status  # Beta 337: import que faltava na 336 (login quebrava)
from core.audit import record_security_event  # Beta 150 (500#76): trilha persistente sem PII
from core.config import APP_NAME, APP_VERSION, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, ADMIN_USERS, TERMS_VERSION  # Beta 143 (500#67)
from core.auth_sessions import end_session_response as _end_session_response, establish_authenticated_session, list_user_sessions, next_auth_version, remember_cookie_from_request, revoke_remember_token, revoke_remember_token_and_predecessors, revoke_rotated_predecessors, revoke_session_family, revoke_user_session, revoke_user_sessions  # Beta 121: next_auth_version saneado; Beta 142 (500#23): familia
from core.security import DUMMY_PASSWORD_HASH, PasswordHashBusy, check_password_limited, confusable_skeleton, country_from_accept_language, google_sub_sane, hash_password, is_reserved_name, login_throttle, password_meets_policy, rate_limit, validate_username, verify_password  # Beta 99: método de hash pinado; Beta 120: esqueleto confusável; Beta 135: semáforo do scrypt (500#22); Beta 137: is_reserved_name único (300#152)
from core.sanitize import as_text as _as_text, json_dict as _json_dict, text_field as _text_field  # Beta 95/97: helpers únicos; Beta 98: text_field
from core.constants import NEW_ACCOUNT_COINS, NEW_ACCOUNT_RATING, mark_new_account_welcome  # Beta 137 (300#153): conta nova numa fonte só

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
AUTH_BGM_MIN = 1  # musica de fundo: opcoes 1..4 no payload
AUTH_BGM_MAX = 4  # idem (teto da faixa)
AUTH_BGM_DEFAULT = 1  # padrao quando o gravado e ilegivel/ausente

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


def _state_flag_at(conn, key):
    # Beta 135 (500#10/#68): instante (epoch) de uma marca em
    # server_state, saneado — marca corrompida/futura vira None em
    # vez de vazar numero absurdo p/ o cliente avisar errado.
    row = conn.execute(
        "SELECT value FROM server_state WHERE key = ?", (key,)).fetchone()
    if not row:
        return None
    try:
        stamp = float(_as_text(row['value']))
    except (TypeError, ValueError, OverflowError):
        return None
    if stamp != stamp or stamp in (float('inf'), float('-inf')) \
            or not 0 < stamp <= time.time() + AUTH_STATE_FLAG_FUTURE_TOLERANCE_SECONDS:
        return None
    return stamp



def record_terms_acceptance(conn, username, via, refresh_outdated=False):
    # Beta 163 (500#67): fecha o parcial da Beta 143 — o aceite
    # (versao vigente + instante) tambem nasce no cadastro/login
    # Google e no proximo login de quem veio de cliente antigo sem
    # o campo. Decisao de UX: ninguem e bloqueado nem ve tela nova;
    # a tela de autenticacao ja exibe os links de Privacidade/
    # Termos nos dois modos (e o checkbox no modo cadastro) e os
    # termos dizem que criar conta/usar e concordar. O campo "via"
    # mantem o registro honesto: "password_register" e o checkbox
    # explicito; "google_signup"/"google_login"/"google_link"/
    # "password_login" sao o uso continuado apos aquela tela, sem
    # fingir um clique que nao houve. Com refresh_outdated, registro
    # valido da versao vigente e preservado (instante e via
    # originais — login repetido nao reescreve a prova); ausente,
    # corrompido ou de versao velha e (re)gravado. Sem refresh
    # (conta nova), grava por cima: nick recriado nao herda o aceite
    # do dono anterior. Roda na transacao do chamador, sem commit
    # proprio; devolve True se gravou.
    if not isinstance(username, str) or not username:
        return False  # Beta 163: username corrompido nao derruba o login
    key = f"terms_accepted:{username.casefold()}"
    if refresh_outdated:
        row = conn.execute(
            "SELECT value FROM server_state WHERE key = ?", (key,)).fetchone()
        if row:
            try:
                record = json.loads(_as_text(row['value']) or '')
            except ValueError:
                record = None
            if isinstance(record, dict) \
                    and record.get('version') == TERMS_VERSION:
                stamp = record.get('accepted_at')
                if isinstance(stamp, (int, float)) \
                        and not isinstance(stamp, bool) \
                        and 0 < stamp <= time.time() + AUTH_STATE_FLAG_FUTURE_TOLERANCE_SECONDS:
                    return False
    conn.execute(
        "INSERT INTO server_state (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, json.dumps({"version": TERMS_VERSION,
                          "accepted_at": int(time.time()),
                          "via": via})))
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
        if not r:
            return False
        value = r['is_admin']
        if isinstance(value, float):
            return value == 1.0 and value.is_integer() and value == 1  # Beta 99: 1.9 não trunca para admin
        try:
            return int(value) == 1
        except (TypeError, ValueError, OverflowError):
            return False
    if conn is not None:
        return _is_admin_row(conn.execute("SELECT is_admin FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone())  # Beta 110: username em BLOB
    with get_db() as own_conn:
        return _is_admin_row(own_conn.execute("SELECT is_admin FROM users WHERE CAST(username AS TEXT) = ?", (username,)).fetchone())  # Beta 110: idem

def build_auth_payload(username: str, known_avatar_hash: str = ''):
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
                     active_frame, active_banner, active_piece_skin, calibration_games, colorblind_mode, skip_animation, bgm_choice, confirm_moves, show_seal, pentacoins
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
        achievements_rows = list(reversed(conn.execute(
            f"SELECT seal, (SELECT COUNT(*) FROM achievements WHERE CAST(username AS TEXT) = ?) AS total FROM achievements WHERE CAST(username AS TEXT) = ? ORDER BY earned_at DESC, rowid DESC LIMIT {AUTH_ACHIEVEMENTS_PAYLOAD_LIMIT}", (username, username)
        ).fetchall()))
        achievements_total = achievements_rows[0]['total'] if achievements_rows else 0
        # Beta 93: selo em BLOB era o único campo cru do payload — 500 no /auth/me.
        achievements = [_as_text(r['seal']) for r in achievements_rows]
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
            # Beta 138 (500#75): /auth/me e chamado toda hora; o
            # e-mail completo nao precisa viajar em cada resposta
            # (a tela so mostra qual conta esta vinculada). Vai
            # mascarado: 1a letra + dominio.
            "google_email": _masked_email(user['google_email']),
            "country_code": _as_text(user['country_code']),  # Beta 92
            # Beta 89: flags em texto ('0') são truthy em Python — saneia
            # com _safe_number como coins/rating (is_admin '0' dizia true).
            "country_locked": bool(_safe_number(user['country_locked'])),
            # Beta 117 (300#160): fonte unica is_user_admin
            # (is_admin==1 saneado; Beta 151: ADMIN_USERS nao concede
            # sozinha); float 1.9 dizia admin no payload e a porta negava.
            "is_admin": bool(is_user_admin(username, conn)),
            "active_frame": _as_text(user['active_frame']),  # Beta 92
            "active_banner": _as_text(user['active_banner']),  # Beta 92
            "active_piece_skin": _as_text(user['active_piece_skin']),  # Beta 92
            "colorblind_mode": bool(_safe_number(user['colorblind_mode'])),
            "skip_animation": bool(_safe_number(user['skip_animation'])),
            "bgm_choice": max(AUTH_BGM_MIN, min(AUTH_BGM_MAX, _safe_number(user['bgm_choice'], AUTH_BGM_DEFAULT) or AUTH_BGM_DEFAULT)),  # Beta 87 (C8): texto corrompido saneado
            "confirm_moves": bool(_safe_number(user['confirm_moves'])),
            "show_seal": bool(_safe_number(user['show_seal'])),
            # Beta 135 (500#10/#68): quando a senha/e-mail Google
            # mudaram pela ultima vez (epoch ou None). As outras
            # sessoes/aparelhos leem daqui no /auth/me e avisam o
            # dono; a marca persiste ate a proxima troca (o cliente
            # guarda o ultimo instante ja avisado). Sem a marca,
            # troca feita em outro aparelho era silenciosa.
            "password_changed_at": _state_flag_at(
                conn, f"password_changed:{username.casefold()}"),
            "google_email_changed_at": _state_flag_at(
                conn, f"google_email_changed:{username.casefold()}"),
            # Beta 136 (500#42): csrf fora do JSON — cliente usa meta+header.
        }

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
    if not password_meets_policy(password) or ''.join(ch for ch in password.lower() if ch.isalnum()) == username.lower():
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
    if _terms_version is not None and _terms_version != TERMS_VERSION:
        return jsonify({"error": "Aceite os termos atuais para criar a conta."}), 400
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
        wanted = unicodedata.normalize('NFC', username).casefold()
        for r in conn.execute("SELECT username, display_name FROM users"):
            if confusable_skeleton(_as_text(r['username'])) == skeleton:
                return True
            other_display = _as_text(r['display_name'])
            if other_display and confusable_skeleton(other_display) == skeleton and \
                    unicodedata.normalize('NFC', other_display).casefold() != wanted:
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
                "INSERT INTO users (username, password, coins, rating, calibrated, is_admin, country_code, country_locked) VALUES (?, ?, ?, ?, 1, ?, '', 0)",
                (username, pwd_hash, initial_coins, NEW_ACCOUNT_RATING, initial_is_admin)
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
            # Beta 143 (500#67): aceite na MESMA transacao da conta —
            # conta sem registro ou registro sem conta nao existem.
            # Recriar o mesmo nick regrava (aceite novo, instante novo).
            # Beta 163: fonte unica (record_terms_acceptance, com a
            # via); cliente antigo sem o campo apaga registro obsoleto
            # de dono anterior do nick — sem aceite inventado e sem
            # heranca; o dele nasce no proximo login.
            if _terms_accepted is True:
                record_terms_acceptance(conn, username, 'password_register')
            else:
                conn.execute(
                    "DELETE FROM server_state WHERE key = ?",
                    (f"terms_accepted:{username.casefold()}",))
        _payload = {
            "success": True,
            "user_id": user_id,
            "coins": initial_coins,
            "rating": NEW_ACCOUNT_RATING,
            "username": username,
            "is_admin": bool(initial_is_admin)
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
            wanted = unicodedata.normalize('NFC', username).casefold()
            user = next(
                (r for r in conn.execute("SELECT id, username, password, is_banned, ban_reason, ban_expires_at FROM users")
                 if unicodedata.normalize('NFC', _as_text(r['username'])).casefold() == wanted),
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
        record_terms_acceptance(conn, username, 'password_login',
                                refresh_outdated=True)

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
    payload = build_auth_payload(username, request.args.get('avatar_hash') or '') if isinstance(username, str) and username else None  # Beta 156 (300#149)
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
    if not password_meets_policy(new) or (isinstance(new, str) and ''.join(ch for ch in new.lower() if ch.isalnum()) == (username or '').lower()):
        return jsonify({"error": "A senha deve ter de 7 a 128 caracteres, incluir letra ou número e um símbolo, e ser diferente do nick."}), 400
    with get_db() as conn:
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
            "UPDATE users SET password = ?, auth_version = ? WHERE CAST(username AS TEXT) = ?",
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
