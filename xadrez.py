"""Montagem do app Flask: config, hooks globais de segurança/sessão,
registro dos blueprints, páginas legais, health e OAuth do Google.

PUBLIC_ENDPOINTS/OWNER_FIELDS classificam cada rota: endpoint novo
precisa entrar num dos dois, senão o hook global barra ou vaza.
"""
import gzip
import hashlib
import os
import re
import secrets
import json
import logging
import time
from urllib.parse import urlencode, urlsplit
from datetime import timedelta
from flask import Flask, Response, g, jsonify, render_template, send_from_directory, session, request, redirect, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from authlib.integrations.flask_client import OAuth

from core.config import (
    BASE_DIR, APP_DEBUG, APP_NAME, APP_VERSION, PORT, SECRET_KEY, COOKIE_SECURE,
    GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET,
    SESSION_COOKIE_NAME, SESSION_LIFETIME_DAYS,  # Mescla Beta 344: ADMIN_USERS sem uso (reservados via staff_reserved_names)
    TRUST_PROXY, ALLOWED_HOSTS, SECRET_KEY_FALLBACKS, ENGINE_WARMUP  # Beta 136 (500#39/#40/#86)
)
from core.auth_sessions import (
    authenticate_remember_token_with_version, clear_remember_cookie, establish_authenticated_session,
    check_ban_and_identity, remember_cookie_from_request, restore_session_from_remember, revoke_remember_token, rotate_remember_token, session_identity_is_valid, set_remember_cookie  # Beta 142 (500#23/#24); Beta 143 (500#25)
)
from core.db import close_request_db, init_db, get_db, freeze_clocks_after_downtime, start_heartbeat_thread, resolve_user_ban_status  # Beta 337: import que faltava na 336; Beta 348: teardown da conexao unica
from core.metrics import record_burst_event  # Beta 152 (500#77): metrica/alerta de rajada
from core.security import _ISO_REGIONS, PasswordHashBusy, apply_security_headers, confusable_skeleton, country_from_accept_language, csrf_guard, get_csrf_token, google_sub_sane, hash_password, is_reserved_name, limiter, rate_limit, same_origin_guard, username_fold  # Beta 135: semaforo do scrypt (500#22); Beta 137: is_reserved_name único (300#152)
from core.bot_identity import classic_bot_country
from core.engine import warm_engine_pool  # Beta 141 (500#355)
from core.opening_book import warm_opening_book
from core.constants import CLASSIC_BONUS_BOTS, NEW_ACCOUNT_COINS, NEW_ACCOUNT_RATING, mark_new_account_welcome  # Beta 137 (300#153): conta nova numa fonte só
from blueprints.auth import auth_bp, staff_reserved_names  # Beta 163 (500#67): aceite tambem no Google; Integracao 1 (B1): dono/equipe reservados no nick gerado
from blueprints.game import game_bp
from blueprints.social import social_bp
from blueprints.user import invalidate_classic_profile_cache, user_bp  # Ciclo 8: cache Bermuda
from blueprints.admin import admin_bp
from blueprints.admin_api import admin_api_bp
from blueprints.tournament import tournament_bp  # Torneio contra bots
from blueprints.immersao import ensure_immersao_tables, immersao_bp  # Beta 350: central de imersão (19 funções)
from blueprints.privacy import privacy_bp  # Rodada 354/355: direitos LGPD/Kids
from blueprints.moderation import moderation_bp  # Rodada 354/355 (C): denuncias/recurso
from core.age_gate import guard_decision as _age_guard_decision  # Rodada 354/355: allowlist crianca/kids_lock + carencia legal


logging.basicConfig(
    level=logging.INFO if not APP_DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("capybara_app")

def _accepts_gzip(header) -> bool:
    """Accept-Encoding aceita gzip de verdade (Ciclo 3, P13).

    Token exato (xgzip nao casa) com q: gzip;q=0 e recusa explicita e
    vence o curinga; *;q>0 aceita sem gzip explicito. q invalido
    conta como recusa (identity sempre e legivel)."""
    if not isinstance(header, str) or not header:
        return False
    gzip_q = None
    star_q = None
    for part in header.split(','):
        pieces = [piece.strip() for piece in part.split(';')]
        token = pieces[0].lower()
        if token not in ('gzip', '*'):
            continue
        q = 1.0
        for param in pieces[1:]:
            if param.lower().startswith('q='):
                try:
                    q = float(param[2:].strip())
                except ValueError:
                    q = 0.0
                if q != q or q in (float('inf'), float('-inf')):
                    q = 0.0
        if token == 'gzip' and gzip_q is None:
            gzip_q = q
        elif token == '*' and star_q is None:
            star_q = q
    chosen = gzip_q if gzip_q is not None else star_q
    return chosen is not None and chosen > 0


def google_locale_country_code(profile: dict) -> str:
    locale = profile.get("locale", "")
    match = re.fullmatch(r"[A-Za-z]{2,3}[-_]([A-Za-z]{2})", locale) if isinstance(locale, str) else None
    country_code = match.group(1).upper() if match else ""
    # Beta 117: mesma whitelist ISO do Accept-Language.
    if country_code == "UK":
        country_code = "GB"
    return country_code if country_code in _ISO_REGIONS else ""

PUBLIC_ENDPOINTS = {
    "index", "health", "service_worker", "static", "asset_links", "privacy_policy", "terms_of_use", "delete_account_info", "robots_txt", "csp_report", "credits_page", "report_page",  # Beta 136 (500#417); Beta 141 (500#48) relatorio CSP publico; (C) creditos/denunciar publicos
    "admin_api.admin_api_health", "admin_api.admin_api_overview",
    "admin_api.admin_api_players", "admin_api.admin_api_player_detail",
    "admin_api.admin_api_ban_player", "admin_api.admin_api_unban_player",
    "admin_api.admin_api_send_gift", "admin_api.admin_api_gifts_list",
    "admin_api.admin_api_cancel_gift", "admin_api.admin_api_resend_gift", "admin_api.admin_api_audit", "admin_api.admin_api_bugs", "admin_api.admin_api_bug_status",
    "admin_api.admin_api_team", "admin_api.admin_api_auth_verify", "admin_api.admin_api_auth_status",
    "admin_api.admin_api_online_tournaments", "admin_api.admin_api_online_tournament_close",  # Beta 352 "admin_api.admin_api_team_status",
    "admin_api.admin_api_moderation_reports", "admin_api.admin_api_moderation_report_detail",
    "admin_api.admin_api_moderation_decide", "admin_api.admin_api_moderation_appeals",
    "admin_api.admin_api_moderation_appeal_decide",  # (C) fila de denuncias do painel
    "moderation.create_appeal",  # (C) banido recorre c/ nick+senha na rota
    "auth.register", "auth.login", "auth.logout", "auth.auth_me", "auth.auth_config", "auth.recovery_reset",
    "google_login", "google_callback",
    "social.ranking_online", "social.ranking_search",  # Beta 294
    "game.game_state", "game.game_create", "game.game_join", "game.game_move",
    "game.game_resign", "game.game_draw_offer", "game.game_takeback", "game.game_claim_timeout",
    "game.game_claim_draw",  # Beta 99: convidado reivindica empate como nas rotas irmãs
    "game.game_abort",  # Beta 104 (300#23): convidado aborta a própria partida de bot; a rota confere participante
    "game.bot_move"  # Beta 135 (500#154): convidado pede dica na própria partida de bot; a rota confere participante
}

OWNER_FIELDS = {
    ("user.classic_ranking", "GET"): ("username",),
    ("user.classic_matchmake", "POST"): ("username",),
    ("user.list_missions", "GET"): ("username",),
    ("user.claim_mission", "POST"): ("username",),
    ("user.claim_all_missions", "POST"): ("username",),
    ("user.update_avatar", "POST"): ("username",),
    ("user.reset_account", "POST"): ("username",),
    ("user.purchase", "POST"): ("username",),
    ("user.redeem_promo", "POST"): ("username",),
    ("user.profile_equip", "POST"): ("username",),
    ("user.profile_settings", "POST"): ("username",),
    ("social.search_users", "GET"): ("username",),
    ("social.send_friend_request", "POST"): ("sender",),
    ("social.respond_friend_request", "POST"): ("recipient",),
    ("social.list_friends", "GET"): ("username",),
}

# Beta 110 (300#167): uma lista só de prefixos de API p/ os handlers de
# erro — antes 404 e Exception divergiam e /missions, /account, /shop
# etc. devolviam HTML de erro p/ o cliente que espera JSON.
# Beta 138 (300#144): /classic e /calibrate (endpoint removido)
# tambem sao API — 404 JSON, nao redirect p/ a home.
# Ciclo 2 (auditoria Beta 340/341): /admin-api e /player-gifts tambem
# sao API — rota inexistente devolvia redirect HTML 302 p/ o painel,
# que espera JSON; agora devolve 404 JSON como as demais APIs.
# Ciclo 11 (adversarial P3): prefixos novos da API (messages/users/
# studies/notifications/achievements/matchmaking/gifts/presence/
# analysis/bot_move/bug-reports/redeem_promo e afins) faltavam — o
# 404 redirecionava p/ a home e o fetch do cliente recebia o HTML
# do index com 200. Lista = primeiros segmentos das rotas de API.
API_PATH_PREFIXES = ("/api", "/game", "/clubs", "/auth", "/profile", "/missions",
                     "/ranking", "/purchase", "/players", "/friends", "/challenges",
                     "/shop", "/account", "/classic", "/calibrate",
                     "/messages", "/users", "/studies", "/notifications",
                     "/achievements", "/matchmaking", "/gifts", "/presence",
                     "/analysis", "/bot_move", "/bug-reports", "/redeem_promo",
                     "/admin", "/admin-api", "/player-gifts", "/tournaments",
                     "/imersao",  # Beta 350: central de imersão
                     "/login", "/logout", "/register")

# Ciclo 2 (auditoria Beta 340/341): teto de profundidade do JSON de
# TODAS as rotas, igual ao da guarda da API interna (32). JSON
# aninhado milhares de niveis estourava RecursionError no parser
# global (500) antes de chegar a qualquer rota. Nenhum corpo
# legitimo do jogo passa de poucos niveis; 32 e folgado.
_MAX_JSON_DEPTH = 32


def _json_body_too_deep(raw: bytes) -> bool:
    """True se o corpo JSON aninha alem do teto, sem parsear nada.

    Mede a profundidade nos bytes crus, ignorando chaves/colchetes
    dentro de strings (texto legitimo com "{{{{" nao conta). Atalho:
    a profundidade nunca passa do total de aberturas, entao corpo
    com poucas aberturas nem precisa da varredura byte a byte —
    corpo grande legitimo (avatar em data-URI) nao paga o custo.
    """
    if raw.count(b"{") + raw.count(b"[") <= _MAX_JSON_DEPTH:
        return False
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
                return True
        elif byte in (0x7D, 0x5D):  # } ]
            depth = max(0, depth - 1)
    return False

oauth = OAuth()


class _CapybaraFlask(Flask):
    """Ciclo 15: a home (endpoint index) sai com ETag +
    private,no-cache p/ o navegador revalidar em vez de baixar
    ~327 KB gzip a cada navegacao. O corpo e identico p/ todo
    mundo (meta CSRF vazia desde o ciclo 2, token so no header
    X-CSRF-Token), entao o 'Vary: Cookie' que o Flask soma ao
    gravar a sessao (save_session, depois dos after_request)
    nao pode ficar nela: a sessao permanente e regravada a
    cada request (SESSION_REFRESH_EACH_REQUEST), o cookie muda
    sempre e o acerto do cache nunca aconteceria p/ logado.
    Tira so o Cookie do Vary, so no index com ETag; as demais
    rotas seguem com o Vary de sempre."""

    def process_response(self, response):
        response = super().process_response(response)
        if request.endpoint == "index" and response.headers.get("ETag"):
            vary = [part.strip() for part in
                    response.headers.get("Vary", "").split(",")
                    if part.strip() and part.strip().lower() != "cookie"]
            if vary:
                response.headers["Vary"] = ", ".join(vary)
            else:
                response.headers.pop("Vary", None)
        return response


def create_app():
    app = _CapybaraFlask(__name__, template_folder=os.path.join(BASE_DIR, "templates", "index.html"))
    # Beta 136 (500#39/#41): ProxyFix so atras de proxy confiavel
    # (Render ou TRUST_PROXY=true). Direto, X-Forwarded-For/Proto
    # forjados furavam rate-limit por IP e forcavam HSTS. Nunca
    # confiar em X-Forwarded-Host (envenenaria URLs OAuth/desafio).
    if TRUST_PROXY:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    app.config.update(
        SECRET_KEY=SECRET_KEY,
        SECRET_KEY_FALLBACKS=SECRET_KEY_FALLBACKS,  # Beta 136 (500#86): rotacao sem deslogar
        SESSION_COOKIE_NAME=SESSION_COOKIE_NAME,  # Beta 143 (500#25): __Host- em producao
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=COOKIE_SECURE,
        PERMANENT_SESSION_LIFETIME=timedelta(days=SESSION_LIFETIME_DAYS),
        SESSION_REFRESH_EACH_REQUEST=True,
        MAX_CONTENT_LENGTH=2 * 1024 * 1024
    )

    oauth.init_app(app)
    google = oauth.register(
        name="google",
        client_id=GOOGLE_CLIENT_ID or None,
        client_secret=GOOGLE_CLIENT_SECRET or None,
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},  # Beta 129 (500#61): PKCE
    )

    init_db()
    # Persistência: se o servidor ficou desligado, as partidas ativas voltam ao estado em que foram deixadas.
    downtime = freeze_clocks_after_downtime()
    if downtime:
        logging.getLogger("capybara").info("Servidor religado após %.0fs; relógios das partidas ativas congelados.", downtime)
    start_heartbeat_thread()

    app.register_blueprint(auth_bp)
    app.register_blueprint(game_bp)
    app.register_blueprint(social_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(admin_api_bp)
    app.register_blueprint(tournament_bp)
    app.register_blueprint(immersao_bp)
    app.register_blueprint(privacy_bp)  # Rodada 354/355
    app.register_blueprint(moderation_bp)  # Rodada 354/355 (C)
    ensure_immersao_tables()  # Beta 350: tabelas da central antes de qualquer rota (reset/exclusão apagam nelas)

    # Beta 348 (latencia): fecha/devolve a conexao unica da
    # requisicao (hook + rota) no fim do appcontext.
    app.teardown_appcontext(lambda _exc: close_request_db())

    @app.before_request
    def enforce_account_security():
        # Beta 136 (500#40, parcial): allowlist de Host quando o dono
        # configura ALLOWED_HOSTS; Host forjado nao chega as rotas
        # (callback OAuth/same-origin). Sem configurar, nada muda.
        if ALLOWED_HOSTS and (request.host or '').split(':')[0].lower() not in ALLOWED_HOSTS:
            return jsonify({"error": "Host nao reconhecido."}), 400
        if request.endpoint is None:
            return None
        # Beta 140 (500#417): teto folgado p/ arquivos estaticos
        # (900/min por IP): uso normal com SW/cache fica bem abaixo;
        # martelada de assets recebe 429 com Retry-After.
        if request.method in {"GET", "HEAD"} and request.path.startswith("/static/"):
            static_key = f"static:{request.remote_addr or 'unknown'}"
            if not limiter.is_allowed(static_key, 900, 60):
                response = jsonify({"error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."})
                response.headers["Retry-After"] = str(
                    limiter.retry_after(static_key, 900, 60) or 60)
                return response, 429
        if request.endpoint != "csp_report" and request.is_json and request.content_length:  # Beta 141 (500#48): Reporting API manda lista, nao dict
            # Ciclo 2: profundidade conferida nos bytes crus ANTES do
            # parser — get_json de JSON profundo demais levantava
            # RecursionError (500). get_data(cache=True) nao consome
            # o corpo: o get_json abaixo reaproveita os mesmos bytes.
            if _json_body_too_deep(request.get_data(cache=True) or b""):
                return jsonify({"error": "O corpo da requisição deve ser um objeto JSON."}), 400
            parsed_json = request.get_json(silent=True)
            if not isinstance(parsed_json, dict):
                return jsonify({"error": "O corpo da requisição deve ser um objeto JSON."}), 400
        origin_error = same_origin_guard()
        if origin_error:
            return origin_error

        # Restaura a conta pelo token persistente revogável. Isso sobrevive a
        # reinício do servidor e até troca da SECRET_KEY, se o banco persistir.
        # Beta 110 (300#165): login/cadastro NÃO restauram pelo remember —
        # senha errada devolvia 401 mas a sessão já estava autenticada
        # pela restauração (e o token era rotacionado à toa).
        # Beta 120: logout também NÃO restaura — só com o cookie remember
        # (sem sessão), restaurar criava sessão nova, o CSRF barrava com
        # 403 e a resposta ainda entregava um token novo válido: sair
        # era impossível e o token velho seguia vivo. O handler do
        # logout revoga o token apresentado pelo hash, sem sessão.
        if not session.get("username") and request.endpoint not in {"static", "service_worker", "asset_links", "auth.login", "auth.register", "auth.logout", "auth.recovery_reset", "csp_report"}:  # Beta 141 (500#48): relatorio nao restaura sessao
            remember_token = remember_cookie_from_request()  # Beta 143 (500#25): nome novo ou antigo
            if remember_token:
                # Beta 72: restauração FALHADA limitada por IP (30 falhas em
                # 5 min, teto folgado — uso normal falha no máximo 1x, com o
                # cookie velho limpo em seguida). Sem isto, token chutado
                # martelava o banco a cada requisição, sem teto nenhum.
                fail_key = f"remember-fail:{request.remote_addr or 'unknown'}"
                if limiter.peek_count(fail_key, 300) >= 30:
                    g.clear_remember_cookie = True
                    return jsonify({"error": "Muitas tentativas de restauração de sessão. Aguarde alguns minutos."}), 429
                remembered = authenticate_remember_token_with_version(remember_token)  # Beta 87 (C1)
                if remembered:
                    # Beta 67: rotação com graça de 60 s em vez de revogar já —
                    # requisições concorrentes com o cookie antigo (página +
                    # poll, duas abas) ainda restauram em vez de deslogar.
                    # Beta 72: restaurar NÃO é autenticação fresca (sem
                    # auth_time; vincular Google exige entrar de novo).
                    rotate_remember_token(remember_token)
                    establish_authenticated_session(remembered[0], expected_auth_version=remembered[1], family_id=remembered[2] if len(remembered) > 2 else None)  # Beta 87 (C1); Beta 139 familia
                else:
                    limiter.is_allowed(fail_key, 30, 300)
                    g.clear_remember_cookie = True

        username = session.get("username")
        if username:
            session.permanent = True
            # Rodada 354/355: retencao oportunista (1x/dia por
            # processo, thread, teto 20) — ver core/retention.py
            # docs/RETENCAO_DECISAO.md (sem cron pago sem ordem).
            try:
                from core.retention import maybe_run_opportunistic
                maybe_run_opportunistic()
            except Exception:
                pass
            # Ciclo 2: banimento+identidade numa leitura so (antes 2
            # contextos/SELECTs por requisicao logada). Logout segue so
            # identidade; ordem e excecoes preservadas (banimento falha
            # aberto, identidade nao).
            if request.endpoint not in {"index", "health", "static", "service_worker", "asset_links", "privacy_policy", "terms_of_use", "delete_account_info", "csp_report", "credits_page", "report_page"}:
                # (C) banido alcanca SO recurso/sancoes (e logout);
                # o resto segue barrado com a sessao preservada.
                _check_ban = request.endpoint not in {
                    "auth.logout", "moderation.my_sanctions",
                    "moderation.create_appeal"}
                try:
                    _ban, _identity_ok = check_ban_and_identity(_check_ban)
                except Exception:
                    _ban = None
                    _identity_ok = session_identity_is_valid()
                if _ban and _ban[0]:
                    _ban_reason, _ban_exp = _ban[1], _ban[2]
                    revoke_remember_token(remember_cookie_from_request(), expected_username=username)
                    revoke_remember_token(getattr(g, 'pending_remember_token', None))
                    g.pending_remember_token = None
                    session.clear()
                    g.clear_remember_cookie = True
                    _ban_msg = f"Conta suspensa pela administração: {_ban_reason}" if _ban_reason else "Conta suspensa pela administração."
                    if _ban_exp:
                        _ban_msg += f" (até {_ban_exp} UTC)"
                    return jsonify({
                        "error": _ban_msg,
                        "banned": True,
                        "ban_reason": _ban_reason,
                        "ban_expires_at": _ban_exp,
                    }), 403
                if not _identity_ok:
                    if restore_session_from_remember(
                            username, session.get("user_id"),
                            remember_cookie_from_request()):
                        username = session.get("username")
                    else:
                        revoke_remember_token(remember_cookie_from_request(), expected_username=username)
                        revoke_remember_token(getattr(g, 'pending_remember_token', None))
                        g.pending_remember_token = None
                        session.clear()
                        g.clear_remember_cookie = True
                        username = None
        csrf_error = csrf_guard()
        if csrf_error:
            return csrf_error
        # Rodada 354/355 (Kids/LGPD): crianca e sessao kids_lock
        # travada so alcancam a allowlist de core/age_gate.py
        # (bot sem chat, Estudos/Kids, direitos com PIN); legado
        # sem idade/aceite apos a carencia de 30 dias perde
        # social/loja ate declarar. Anonimo/convidado nao muda.
        if username and request.endpoint not in {
                "index", "health", "static", "service_worker",
                "asset_links", "privacy_policy", "terms_of_use",
                "delete_account_info", "robots_txt", "csp_report",
                # Juiz 3 volta 3: paginas publicas nao pagam SELECT
                # da guarda (mesma lista da checagem de banimento).
                "credits_page", "report_page"}:
            try:
                with get_db() as _guard_conn:
                    _allowed, _code, _message = _age_guard_decision(
                        _guard_conn, username, request.endpoint,
                        request.method, request.view_args or {},
                        bool(session.get("kids_lock_active")),
                        request.get_json(silent=True)
                        if request.is_json else None,
                        prefetched_row=getattr(
                            g, "legal_gate_row", None))
            except Exception:
                # Falha da guarda nao pode abrir social p/ crianca
                # nem derrubar o jogo de todo mundo: loga e segue
                # so p/ endpoint fora da area social/loja.
                logger.exception("age guard failed")
                _social = request.endpoint.startswith(
                    ("social.", "admin_api.", "admin.admin_")) \
                    or request.endpoint in {
                        "user.purchase", "user.shop_catalog",
                        "game.game_join", "game.game_chat_list",
                        "game.game_chat_send"}
                _allowed = not _social
                _code, _message = (
                    "kids_restricted",
                    "Esta área fica fechada no Modo Kids protegido.")
            if not _allowed:
                return jsonify({"error": _message,
                                "error_code": _code}), 403
        if request.endpoint in PUBLIC_ENDPOINTS or (request.endpoint and request.endpoint.startswith("static")):
            return None

        if not username:
            return jsonify({"error": "Entre na sua conta para continuar."}), 401

        owner_tuple = OWNER_FIELDS.get((request.endpoint, request.method), ())
        for field in owner_tuple:
            requested_username = request.args.get(field) if request.method == "GET" else (request.get_json(silent=True) or {}).get(field)
            if requested_username and requested_username != username:
                return jsonify({"error": "Esta sessão não tem permissão para acessar outra conta."}), 403

        if request.endpoint == "social.messages":
            data = request.args if request.method == "GET" else (request.get_json(silent=True) or {})
            owner_field = "user" if request.method == "GET" else "sender"
            if data.get(owner_field) != username:
                return jsonify({"error": "Esta sessão não tem permissão para acessar outra conta."}), 403

        return None

    @app.after_request
    def set_security_headers(response):
        # Ciclo 3 (P13): recusa de gzip (gzip;q=0, xgzip) normalizada
        # p/ identity antes de apply_security_headers, cujo gzip
        # generico em core/security.py ainda casa substring 'gzip' e
        # desfaria a recusa (home inclusive). Quando aquele parse for
        # corrigido la, esta ponte pode sair.
        _accept_encoding = request.headers.get('Accept-Encoding', '')
        if _accept_encoding and not _accepts_gzip(_accept_encoding):
            request.environ['HTTP_ACCEPT_ENCODING'] = 'identity'
        # Beta 120: limpar tem precedência sobre token pendente — se a
        # restauração emitiu token e logo depois a identidade caiu
        # (conta excluída/recriada) ou houve logout, o pendente não
        # pode ressuscitar o cookie que devia morrer.
        pending_token = getattr(g, 'pending_remember_token', None)
        if getattr(g, 'clear_remember_cookie', False):
            clear_remember_cookie(response)
        elif pending_token:
            set_remember_cookie(response, pending_token)
        # Beta 115 (MELHORIAS_500 #45): sem sessão o header vai VAZIO de
        # propósito — o wrapper JS limpa o token guardado. Antes o
        # header sumia no logout/401 e o cliente seguia mandando o
        # token da conta anterior nas escritas seguintes.
        response.headers['X-CSRF-Token'] = (
            get_csrf_token() if session.get('username') else '')
        # Beta 152 (500#77): metrica/alerta de rajada num ponto so —
        # after_request ve TODA resposta (rate-limit, handler de
        # erro, retorno manual da rota), sem cada rota precisar
        # lembrar de contar. Falha de OAuth e o redirect do
        # callback com google_error (todos os caminhos de recusa
        # usam esse formato); sucesso redireciona sem o parametro.
        # record_burst_event nunca levanta: metrica nao derruba a
        # resposta que ela esta medindo.
        if response.status_code == 429:
            record_burst_event("http_429")
        elif response.status_code >= 500:
            record_burst_event("http_5xx")
        if request.path == "/auth/google/callback" \
                and "google_error=" in response.headers.get("Location", ""):
            record_burst_event("oauth_failure")
        if (
            response.status_code == 200
            and not response.direct_passthrough
            and 'Content-Encoding' not in response.headers
            and response.mimetype in (
                'application/json', 'text/html', 'text/css',
                'application/javascript', 'text/javascript', 'image/svg+xml'
            )
        ):
            # Vary nas duas variantes (gzip e identity), P13.
            response.vary.add('Accept-Encoding')
            if _accepts_gzip(request.headers.get('Accept-Encoding', '')):
                raw_body = response.get_data()
                if len(raw_body) >= 1024:
                    compressed = gzip.compress(raw_body, compresslevel=5)
                    if len(compressed) < len(raw_body):
                        response.set_data(compressed)
                        response.headers['Content-Encoding'] = 'gzip'
                        response.headers['Content-Length'] = str(len(compressed))
        return apply_security_headers(response)

    @app.errorhandler(400)
    def bad_request_error(e):
        return jsonify({"error": "Requisição inválida."}), 400

    @app.errorhandler(401)
    def unauthorized_error(e):
        return jsonify({"error": "Acesso não autorizado."}), 401

    @app.errorhandler(403)
    def forbidden_error(e):
        return jsonify({"error": "Ação proibida para esta sessão."}), 403

    @app.errorhandler(404)
    def not_found_error(e):
        if request.path.startswith(API_PATH_PREFIXES):  # Beta 110 (300#167)
            return jsonify({"error": "Recurso não encontrado."}), 404
        return redirect("/")

    @app.errorhandler(429)
    def rate_limit_error(e):
        return jsonify({"error": "Limite de requisições excedido. Aguarde alguns instantes."}), 429

    @app.errorhandler(500)
    def internal_server_error(e):
        # Beta 110 (300#168): o request_id devolvido ao cliente agora vai
        # também ao log (dá p/ casar o relato com a stack) e o path é
        # sanitizado (controle/quebra de linha não forja linha de log).
        request_id = secrets.token_hex(6)
        safe_path = re.sub(r"[^\x20-\x7e]", "?", request.path)[:200]
        # Beta 135 (500#79): so tipo + request_id na linha — str(e)
        # pode carregar path/dado do usuario (PII) e quebra de linha
        # forjada; a stack completa segue no exc_info.
        logger.error("Internal error [%s] on %s: %s", request_id,
                     safe_path, type(e).__name__, exc_info=True)
        return jsonify({"error": "Erro interno no servidor. Tente novamente mais tarde.", "request_id": request_id}), 500

    @app.errorhandler(Exception)
    def unhandled_exception(e):
        if isinstance(e, HTTPException):
            if request.path.startswith(API_PATH_PREFIXES) or request.is_json:  # Beta 110 (300#167)
                # Beta 127 (500#78): nada de e.description cru (texto
                # interno/em ingles do Werkzeug) nem perder os headers
                # do erro (Allow no 405, Retry-After no 429/503).
                code = e.code or 500
                messages = {
                    400: "Requisição inválida.",
                    401: "Acesso não autorizado.",
                    403: "Ação proibida para esta sessão.",
                    404: "Recurso não encontrado.",
                    405: "Método não permitido para este recurso.",
                    413: "Conteúdo enviado é grande demais.",
                    415: "Formato de conteúdo não suportado.",
                    429: "Limite de requisições excedido. Aguarde alguns instantes.",
                }
                payload = {"error": messages.get(
                    code, "Requisição inválida." if code < 500
                    else "Erro interno no servidor. Tente novamente mais tarde.")}
                if code >= 500:
                    payload["request_id"] = secrets.token_hex(6)
                    # Beta 135 (500#79): idem — tipo, nao str(e).
                    logger.error(
                        "HTTP %s [%s] on %s: %s", code,
                        payload['request_id'],
                        re.sub(r'[^\x20-\x7e]', '?', request.path)[:200],
                        type(e).__name__)
                response = jsonify(payload)
                response.status_code = code
                for header in ("Allow", "Retry-After"):
                    if e.get_response().headers.get(header):
                        response.headers[header] = e.get_response().headers[header]
                return response
            return e
        # Beta 127 (500#78): request_id tambem aqui, casando cliente e log.
        request_id = secrets.token_hex(6)
        # Beta 135 (500#79): tipo + request_id, sem str(e); stack no exc_info.
        logger.error("Unhandled exception [%s] on %s: %s", request_id,
                     re.sub(r'[^\x20-\x7e]', '?', request.path)[:200],
                     type(e).__name__, exc_info=True)  # Beta 110 (300#168)
        if APP_DEBUG:
            raise e
        return jsonify({"error": "Ocorreu um erro inesperado no processamento.", "request_id": request_id}), 500

    # Ciclo 2: home identica p/ todos (meta CSRF vazia, como ja era no
    # shell offline; token chega no header X-CSRF-Token de toda resposta
    # e login/cadastro sao isentos). Corpo+gzip cacheados por versao e
    # mtime/tamanho do template: some ~45-80 ms de CPU por navegacao.
    # Ciclo 15 (latencia): ETag forte por representacao (hash do corpo
    # ja cacheado; gzip e identity tem ETags distintos) +
    # Cache-Control private,no-cache — o navegador guarda e REVALIDA
    # sempre (frescor igual ao no-store de antes: mudou o template, o
    # ETag muda e baixa inteiro), mas navegacao repetida vira 304 sem
    # os ~327 KB gzip. O 304 passa pelo after_request de sempre, entao
    # X-CSRF-Token fresco vai tambem nele; o corpo guardado tem meta
    # vazia, nada de token vaza. SW network-first: o fetch de
    # navegacao revalida no cache HTTP e recebe o corpo como 200 —
    # clone/stripCsrfToken e o fallback offline seguem os mesmos.
    _index_cache = {}

    @app.route("/")
    def index():
        """Pagina inicial do jogo (HTML cacheado, sem token no corpo). Acesso: publico."""
        template_path = os.path.join(BASE_DIR, "templates", "index.html", "index.html")
        try:
            stat = os.stat(template_path)
            cache_key = (APP_VERSION, stat.st_mtime_ns, stat.st_size)
        except OSError:
            cache_key = None
        cached = _index_cache.get(cache_key) if cache_key else None
        if cached is None:
            bonus_bots = [
                {"number": 701 + index, "name": name, "rating": rating, "country": classic_bot_country(701 + index)}
                for index, (name, rating) in enumerate(CLASSIC_BONUS_BOTS)
            ]
            body = render_template(
                "index.html", bonus_bots=bonus_bots, app_name=APP_NAME,
                app_version=APP_VERSION, csrf_token="").encode("utf-8")
            compressed = gzip.compress(body, compresslevel=6)
            cached = (body, compressed,
                      '"' + hashlib.sha256(body).hexdigest() + '"',
                      '"' + hashlib.sha256(compressed).hexdigest() + '"')
            if cache_key:
                _index_cache.clear()
                _index_cache[cache_key] = cached
        body, compressed, body_etag, gzip_etag = cached
        use_gzip = _accepts_gzip(request.headers.get('Accept-Encoding', ''))
        etag = gzip_etag if use_gzip else body_etag
        # If-None-Match: comparacao fraca (W/ casa), lista e '*'
        # valem p/ GET/HEAD; divergente/baixado de outra variante
        # (gzip x identity) devolve 200 inteiro.
        _inm = request.headers.get('If-None-Match', '')
        if _inm and any(
                candidate.strip() == '*'
                or candidate.strip().removeprefix('W/') == etag
                for candidate in _inm.split(',')):
            response = Response(status=304)
        elif use_gzip:
            response = Response(compressed, mimetype='text/html')
            response.headers['Content-Encoding'] = 'gzip'
        else:
            response = Response(body, mimetype='text/html')
        # 304 sem Content-Encoding/Content-Length: o Werkzeug
        # remove os headers de entidade e o navegador usa a
        # variante guardada que casou com o ETag.
        response.headers['ETag'] = etag
        response.headers['Cache-Control'] = 'private, no-cache'
        response.vary.add('Accept-Encoding')
        return response

    @app.route("/health")
    # Beta 72: teto bem folgado (monitoramento bate a cada poucos
    # segundos do mesmo IP); só corta martelada.
    @rate_limit(max_requests=600, window_seconds=60)
    def health():
        """Saude do servico: online, nome e versao (sem dados internos). Acesso: publico."""
        try:
            with get_db() as conn:
                conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            database_ok = True
        except Exception:
            logger.exception("Health check: banco indisponível.")
            database_ok = False
        # Beta 138 (300#169): health publico minimo — sem
        # ranked_matches hardcoded, sem expor persistencia do banco
        # nem estado de sessao. Cliente usa "online"; CI usa
        # "version".
        payload = {
            "online": database_ok,
            "app_name": APP_NAME,
            "version": APP_VERSION,
        }
        return jsonify(payload), (200 if database_ok else 503)

    # Beta 141 (500#48): destino dos relatorios de violacao de CSP
    # (report-to/report-uri). Publico, sem CSRF/sessao (isencoes no
    # hook e no csrf_guard), teto de ~16 KB, rate-limit por IP e log
    # saneado: so diretiva/disposicao e origem/caminho sem query —
    # nunca o corpo cru (pode trazer URL com token/id de partida).
    def _csp_log_url(value):
        if not isinstance(value, str) or not value:
            return "-"
        if value in {"inline", "eval", "data", "blob", "self"}:
            return value
        try:
            parts = urlsplit(value)
        except ValueError:
            return "-"
        host = (parts.hostname or "-")[:100]
        # Segmento longo = id/token provavel: nao vai p/ o log.
        path = "/".join(
            seg if len(seg) <= 24 else "..."
            for seg in parts.path.split("/")[:6])[:120]
        return re.sub(r"[^\x20-\x7e]", "?", f"{parts.scheme}://{host}{path}")

    def _csp_log_field(value):
        if not isinstance(value, str):
            return "-"
        return re.sub(r"[^A-Za-z0-9_\-]", "?", value)[:60] or "-"

    @app.route("/csp-report", methods=["POST"])
    @rate_limit(max_requests=30, window_seconds=60, by_ip=True)
    def csp_report():
        """Recebe relatorio de violacao de CSP do navegador e descarta (204). Acesso: publico."""
        if request.content_length and request.content_length > 16 * 1024:
            return Response(status=204)  # grande demais: descarta sem ler
        raw = request.stream.read(16 * 1024 + 1)
        if len(raw) > 16 * 1024:
            return Response(status=204)
        try:
            payload = json.loads(raw.decode("utf-8", "replace")) if raw else None
        except (ValueError, RecursionError):  # Ciclo 2: relatorio profundo demais e descartado, nao vira 500
            payload = None
        reports = []
        if isinstance(payload, dict) and isinstance(payload.get("csp-report"), dict):
            legacy = payload["csp-report"]  # formato report-uri
            reports.append((
                legacy.get("effective-directive") or legacy.get("violated-directive"),
                legacy.get("disposition"), legacy.get("blocked-uri"),
                legacy.get("document-uri")))
        elif isinstance(payload, list):  # formato Reporting API
            for item in payload[:5]:
                body = item.get("body") if isinstance(item, dict) else None
                if isinstance(body, dict):
                    reports.append((
                        body.get("effectiveDirective"), body.get("disposition"),
                        body.get("blockedURL"), body.get("documentURL")))
        for directive, disposition, blocked, document in reports:
            logger.warning(
                "CSP violacao diretiva=%s disposicao=%s bloqueado=%s documento=%s",
                _csp_log_field(directive), _csp_log_field(disposition),
                _csp_log_url(blocked), _csp_log_url(document))
        return Response(status=204)

    @app.route("/robots.txt")
    def robots_txt():
        # Beta 136 (500#417): APIs e areas de conta fora de indice/
        # raspagem educada; a pagina publica segue indexavel.
        """robots.txt: pagina publica indexavel, APIs e contas fora do indice. Acesso: publico."""
        body = ("User-agent: *\n"
                "Disallow: /auth/\nDisallow: /account/\n"
                "Disallow: /game/\nDisallow: /clubs/\n"
                "Disallow: /missions\nDisallow: /profile/\n"
                "Disallow: /friends\nDisallow: /challenges\n"
                "Disallow: /shop\nDisallow: /players\n"
                # Beta 140 (500#417): ranking/classico/API tambem fora.
                "Disallow: /ranking/\nDisallow: /classic/\n"
                "Disallow: /api/\n")
        return Response(body, mimetype="text/plain")

    @app.route("/sw.js")
    def service_worker():
        """Serve o service worker com escopo raiz e sem cache. Acesso: publico."""
        response = send_from_directory(os.path.join(BASE_DIR, "static"), "sw.js", mimetype="application/javascript")
        response.headers["Service-Worker-Allowed"] = "/"
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        return response

    @app.route("/.well-known/assetlinks.json")
    def asset_links():
        """Digital Asset Links: liga o site ao app Android (Trusted Web Activity) publicado na Play Store.

        Defina ANDROID_PACKAGE_NAME e ANDROID_SHA256_CERT_FINGERPRINTS (separadas por vírgula; use a
        impressão digital do certificado de ASSINATURA DA PLAY, em Play Console > Integridade do app).

        Acesso: publico.
        """
        package = os.environ.get("ANDROID_PACKAGE_NAME", "").strip()
        fingerprints = [f.strip().upper() for f in os.environ.get("ANDROID_SHA256_CERT_FINGERPRINTS", "").split(",") if f.strip()]
        statements = []
        if package and fingerprints:
            statements.append({
                "relation": ["delegate_permission/common.handle_all_urls"],
                "target": {"namespace": "android_app", "package_name": package, "sha256_cert_fingerprints": fingerprints},
            })
        response = jsonify(statements)
        response.headers["Cache-Control"] = "public, max-age=3600"
        return response

    @app.route("/privacidade")
    def privacy_policy():
        """Pagina da politica de privacidade. Acesso: publico."""
        return render_template("legal/privacy.html")

    @app.route("/termos")
    def terms_of_use():
        """Pagina dos termos de uso. Acesso: publico."""
        return render_template("legal/terms.html")

    @app.route("/excluir-conta")
    def delete_account_info():
        """Pagina com instrucoes para excluir a conta. Acesso: publico."""
        return render_template("legal/delete_account.html")

    @app.route("/creditos")
    def credits_page():
        """Creditos/licencas (NOTICE + terceiros). Acesso: publico."""
        def _read(rel):
            try:
                with open(os.path.join(BASE_DIR, rel),
                          encoding="utf-8") as fh:
                    return fh.read()
            except OSError:
                return ""
        return render_template(
            "legal/credits.html", notice_text=_read("NOTICE.md"),
            third_party_text=_read(os.path.join(
                "licenses", "THIRD_PARTY.md")))

    @app.route("/denunciar")
    def report_page():
        """Como denunciar: canais e prazos. Acesso: publico."""
        return render_template("legal/report.html")

    @app.route("/auth/google")
    # Beta 72: início do fluxo Google com teto folgado anti-martelada.
    @rate_limit(max_requests=30, window_seconds=60)
    def google_login():
        """Inicia o fluxo Google (login ou vinculo) gravando a intencao na sessao. Acesso: publico
        para entrar; logado para vincular.
        """
        if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
            return redirect("/?google_error=not_configured")  # Ciclo 1: navegacao nao cai em JSON cru
        # Beta 137 (500#66): intencao do fluxo gravada na sessao
        # ANTES de sair p/ o Google — "login" (deslogado) ou "link"
        # (logado, com o username esperado). O callback consome e
        # recusa divergencia: sem isto, o mesmo endpoint decidia
        # login/vinculo pelo estado da sessao na VOLTA, e trocar de
        # conta/deslogar em outra aba no meio do fluxo vinculava o
        # Google a conta errada (ou criava sessao p/ outra).
        current = session.get("username")
        linking = isinstance(current, str) and bool(current)
        session["google_intent"] = {
            "intent": "link" if linking else "login",
            "username": current if linking else None,
            "issued_at": time.time(),
        }
        # Beta 292 (correcao grave): seletor de contas SEMPRE, login e
        # vinculo. Antes so o vinculo forcava select_account; deslogado,
        # o Google reusava em silencio a conta do navegador e o Gabriel
        # entrava com outro e-mail e voltava para a mesma conta.
        return google.authorize_redirect(
            url_for("google_callback", _external=True),
            prompt="select_account")

    @app.route("/auth/google/callback")
    # Beta 79: mesmo teto do início do fluxo (30/min) — cada hit dispara a
    # troca de código no endpoint do Google; era o único endpoint de auth
    # sensível sem rate_limit.
    @rate_limit(max_requests=30, window_seconds=60)
    def google_callback():
        # Beta 137 (500#66): consome a intencao gravada no inicio do
        # fluxo (uso unico: replay do callback nao tem intencao e e
        # recusado). Divergencia entre intencao e sessao atual —
        # comecou "login" e voltou logado, comecou "link" p/ uma
        # conta e a sessao e outra/nenhuma, intencao velha (>30 min)
        # ou ausente — recusa sem vincular nem logar ninguem.
        """Retorno do Google: consome a intencao da sessao e entra ou vincula a conta. Acesso: so
        com intencao valida e recente gravada no inicio do fluxo.
        """
        intent = session.pop("google_intent", None)
        current = session.get("username")
        current = current if isinstance(current, str) and current else None
        issued_at = intent.get("issued_at") if isinstance(intent, dict) else None
        intent_ok = (
            isinstance(intent, dict)
            and isinstance(issued_at, (int, float))
            and not isinstance(issued_at, bool)
            and 0 <= time.time() - issued_at <= 1800
            and ((intent.get("intent") == "login"
                  and intent.get("username") is None and current is None)
                 or (intent.get("intent") == "link"
                     and isinstance(intent.get("username"), str)
                     and intent.get("username") == current)))
        if not intent_ok:
            return redirect("/?google_error=intent_mismatch")
        try:
            token = google.authorize_access_token()
            # Beta 129 (500#63): fallback so com resposta ok e objeto.
            profile = token.get("userinfo")
            if not profile:
                _resp = google.get("userinfo")
                profile = _resp.json() if getattr(_resp, "ok", False) else {}
        except Exception as err:
            # Beta 129 (500#70): so o tipo do erro no log (a excecao
            # pode carregar detalhe da resposta/token do Google).
            logger.warning("Google OAuth validation failed: %s", type(err).__name__)
            return redirect("/?google_error=validation_failed")

        # Beta 97: perfil inesperado (não-dict, sub não-string/gigante) é
        # recusado antes de qualquer consulta/bind com o valor.
        if not isinstance(profile, dict):
            return redirect("/?google_error=validation_failed")
        google_sub = profile.get("sub")
        if not isinstance(google_sub, str) or not google_sub.strip() or len(google_sub) > 255:
            return redirect("/?google_error=validation_failed")
        google_sub = google_sub.strip()
        email_value = profile.get("email", "")
        email = email_value.strip().lower() if isinstance(email_value, str) else ""
        # Beta 129 (500#62): formato/tamanho do e-mail conferidos
        # antes de gravar/exibir (perfil inesperado nao entra cru).
        if not google_sub or not email or len(email) > 254 or \
                not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or \
                profile.get("email_verified") is not True:
            return redirect("/?google_error=email_not_verified")
        # Se o Google não informar a região, usa a do idioma do aparelho (plano B, definida uma única vez).
        country_code = google_locale_country_code(profile) or country_from_accept_language(request.headers.get('Accept-Language', ''))

        def _sync_google_email(conn, account_username, stored_email):
            # Beta 135 (500#68): e-mail do Google so e gravado se
            # mudou de verdade. Antes todo login sobrescrevia em
            # silencio: se o e-mail da conta Google mudasse (ou a
            # conta fosse tomada), ninguem era avisado. Troca real
            # (havia um e-mail e veio outro) grava a marca
            # google_email_changed:<user> em server_state — o
            # /auth/me expoe google_email_changed_at p/ o cliente
            # avisar — e loga sem PII (sem nick, sem e-mails).
            # Primeiro vinculo (sem e-mail guardado) nao e troca.
            if isinstance(stored_email, bytes):  # Beta 110: BLOB decodificado
                stored_email = stored_email.decode("utf-8", "replace")
            old = stored_email.strip().lower() if isinstance(stored_email, str) else ""
            if old == email:
                return
            conn.execute(
                "UPDATE users SET google_email = ? WHERE CAST(username AS TEXT) = ?",
                (email, account_username))
            if old:
                conn.execute(
                    "INSERT INTO server_state (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (f"google_email_changed:{account_username.casefold()}",
                     repr(time.time())))
                logger.info("Google email changed for a linked account.")

        with get_db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            # Beta 163 (500#67): via do aceite conforme o ramo —
            # conta nova grava sempre (nick recriado nao herda);
            # conta existente so completa/atualiza o registro que
            # falta (ver record_terms_acceptance em blueprints/auth.py).
            terms_via = 'google_login'
            terms_refresh_only = True
            linked = conn.execute("SELECT username, google_email FROM users WHERE CAST(google_sub AS TEXT) = ?", (google_sub,)).fetchone()  # Beta 110: BLOB; Beta 135: google_email p/ detectar troca
            current_username = session.get("username")
            if current_username:
                current_account = conn.execute("SELECT google_sub, google_email FROM users WHERE CAST(username AS TEXT) = ?", (current_username,)).fetchone()  # Beta 110: BLOB; Beta 135: idem
                if not current_account:
                    session.clear()
                    return redirect("/")
                current_google_sub = current_account["google_sub"]
                if isinstance(current_google_sub, bytes):  # Beta 110: BLOB decodificado
                    current_google_sub = current_google_sub.decode("utf-8", "replace")
                # Beta 136: sub corrompido ('0'/'false'/curto) e 'nao vinculado' (google_sub_sane, Beta 133) — truthiness crua bloqueava o vinculo para sempre.
                if google_sub_sane(current_google_sub) and current_google_sub != google_sub:
                    return redirect("/?google_error=account_already_linked")
                linked_name = linked["username"] if linked else None
                if isinstance(linked_name, bytes):  # Beta 110: BLOB decodificado
                    linked_name = linked_name.decode("utf-8", "replace")
                if linked and linked_name != current_username:
                    return redirect("/?google_error=google_already_linked")
                # Beta 72: VINCULAR um Google novo a uma conta existente é
                # ação sensível (quem tem o Google passa a entrar sem a
                # senha): exige autenticação recente (<10 min por senha ou
                # Google). Sessão restaurada pelo remember-token ou antiga
                # não basta — a pessoa entra de novo e vincula em seguida.
                # Conta já vinculada a ESTE Google não é vínculo novo.
                if not google_sub_sane(current_google_sub):  # Beta 136: idem — vinculo novo exige frescor
                    auth_time = session.get("auth_time")
                    # Beta 137 (500#71): frescor nao basta — o metodo
                    # tem de ser "password" ou "google". Sessao de
                    # cadastro recem-criado ("register"), restaurada
                    # pelo remember-token ou antiga (sem auth_method)
                    # nao vincula: quem acabou de criar a conta entra
                    # de novo com a senha e vincula em seguida. Sem
                    # isto, uma sessao plantada/roubada logo apos o
                    # cadastro ganhava um Google permanente sem nunca
                    # provar a senha da conta.
                    # Beta 97: auth_time futuro (idade negativa) também recusa.
                    if session.get("auth_method") not in ("password", "google") or \
                            isinstance(auth_time, bool) or not isinstance(auth_time, (int, float)) or not (0 <= time.time() - auth_time <= 600):
                        return jsonify({
                            "error": "Por segurança, entre novamente com sua senha e "
                                     "vincule o Google em até 10 minutos."
                        }), 403
                username = current_username
                terms_via = 'google_link'  # Beta 163 (500#67)
                conn.execute("""
                    UPDATE users
                    SET google_sub = ?,
                        country_code = CASE WHEN country_code = '' THEN ? ELSE country_code END,
                        country_locked = CASE WHEN country_code = '' AND ? <> '' THEN 1 ELSE country_locked END
                    WHERE CAST(username AS TEXT) = ?
                """, (google_sub, country_code, country_code, username))  # Beta 110: BLOB; Beta 135: e-mail via _sync_google_email
                _sync_google_email(conn, username, current_account["google_email"])
            elif linked:
                username = linked["username"]
                if isinstance(username, bytes):  # Beta 110: BLOB decodificado p/ a sessão
                    username = username.decode("utf-8", "replace")
                _g_ban_row = conn.execute(
                    "SELECT username, is_banned, ban_reason, ban_expires_at FROM users WHERE CAST(username AS TEXT) = ?",
                    (username,),
                ).fetchone()
                _g_banned, _g_reason, _g_exp = resolve_user_ban_status(conn, _g_ban_row)
                if _g_banned:
                    conn.commit()
                    session.clear()
                    g.clear_remember_cookie = True
                    qs = urlencode({
                        "google_error": "banned",
                        "ban_reason": _g_reason[:200],
                        "ban_expires_at": _g_exp[:40],
                    })
                    return redirect(f"/?{qs}")
                conn.execute("""
                    UPDATE users
                    SET country_code = CASE WHEN country_code = '' THEN ? ELSE country_code END,
                        country_locked = CASE WHEN country_code = '' AND ? <> '' THEN 1 ELSE country_locked END
                    WHERE CAST(username AS TEXT) = ?
                """, (country_code, country_code, username))  # Beta 110: BLOB; Beta 135: e-mail via _sync_google_email
                _sync_google_email(conn, username, linked["google_email"])
            else:
                profile_name = profile.get("name") if isinstance(profile.get("name"), str) else ""
                base_username = re.sub(r"[^A-Za-z0-9_]", "_", profile_name or email.split("@", 1)[0]).strip("_")[:20] or "Jogador"
                # Beta 72: nick gerado respeita os reservados (inclusive
                # ADMIN_USERS — nome "Admin" no Google não vira admin) e o
                # tamanho mínimo de 3 do cadastro normal.
                # Beta 137 (300#152): reservados pela regra única
                # (esqueleto + prefixos + ADMIN_USERS), sem lista
                # copiada aqui — homóglifo de reservado também cai.
                if base_username.lower().startswith('convidado_'):
                    # Beta 72: sem isto o sufixo aleatório manteria o
                    # prefixo reservado e o laço abaixo nunca terminaria.
                    base_username = f"Jogador_{base_username}"[:20]
                username = base_username
                # Integracao 1 (B1/B2): nick gerado tambem desvia do
                # dono e de toda a equipe (admin_users), nao so de
                # ADMIN_USERS -- conta Google nova com nome de
                # funcionario abriria o legado/impersonaria a equipe.
                # Ja estamos na trava global (BEGIN IMMEDIATE acima).
                _staff_names = staff_reserved_names(conn)
                while (len(username) < 3 or is_reserved_name(username, _staff_names)
                       or conn.execute("SELECT 1 FROM users WHERE LOWER(username) = LOWER(?)", (username,)).fetchone()):
                    username = f"{base_username[:14]}_{secrets.token_hex(2)}"
                # Beta 135 (500#22): hash da conta nova sob o
                # semaforo do scrypt; saturado e 429 sem criar conta
                # (a transacao aberta ainda nao gravou nada).
                try:
                    password_hash = hash_password(secrets.token_urlsafe(32))
                except PasswordHashBusy:
                    response = jsonify({
                        "error": "Muitas requisições em curto intervalo. Aguarde alguns instantes."
                    })
                    response.headers['Retry-After'] = '1'
                    return response, 429

                initial_coins = NEW_ACCOUNT_COINS  # Beta 137 (300#153)
                initial_is_admin = 0

                # Beta 52: mesma regra da conta com senha — rating
                # inicial NEW_ACCOUNT_RATING (Beta 137, 300#153) e
                # calibrated=1 (sem calibração obrigatória).
                conn.execute(
                    # Ciclo 9: idem cadastro — esqueleto/fold no
                    # nascimento, display '' com esqueleto ''.
                    # Juiz 2 (3): Google nao informa idade nem
                    # aceite: conta nova nasce unknown SEM carencia
                    # (social/loja fechados ate declarar+aceitar no
                    # modal); senha aleatoria (password_set_by_user=0
                    # ate definir em Configuracoes com Google fresco).
                    "INSERT INTO users (username, password, coins, rating, calibrated, google_sub, google_email, country_code, country_locked, is_admin, username_skeleton, display_skeleton, username_fold, age_band, legal_grace_until, password_set_by_user, account_created_at) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, '', ?, 'unknown', 0, 0, ?)",
                    (username, password_hash, initial_coins, NEW_ACCOUNT_RATING, google_sub, email, country_code, 1 if country_code else 0, initial_is_admin, confusable_skeleton(username), username_fold(username), int(time.time()))
                )
                # Beta 122: conta Google nova ganha a MESMA marca de
                # moedas iniciais do cadastro com senha (Beta 121) —
                # sem ela, alt Google doava/presenteava as 100 moedas
                # na hora e furava a trava anti-farm de 24 h.
                mark_new_account_welcome(conn, username, initial_coins)  # Beta 137 (300#153)
                terms_via = 'google_signup'  # Beta 163 (500#67)
                terms_refresh_only = False

            # Beta 163 (500#67): aceite na MESMA transacao (BEGIN
            # IMMEDIATE acima) do cadastro/login/vinculo Google —
            # conta nova ja nasce com versao+instante; existente sem
            # registro (ou com versao velha) completa aqui, sem tela
            # nova nem bloqueio. Recusas acima retornam antes, sem
            # gravar aceite de quem nao entrou.
            # Rodada 354/355: Google nao grava aceite em
            # silencio; so garante a carencia registrada de quem
            # esta sem idade/aceite atual (modal na entrada).
            from core.age_gate import (
                account_state as _legal_state,
                ensure_legal_grace as _ensure_grace)
            _state = _legal_state(conn, username)
            if _state:
                _ensure_grace(conn, _state)
            conn.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE CAST(username AS TEXT) = ?", (username,))  # Beta 110: BLOB

        if terms_via == 'google_signup':
            # Ciclo 8: nick reciclado nao herda o cache Bermuda do
            # dono anterior (pos-commit, como reset/exclusao).
            invalidate_classic_profile_cache(username)
        # Beta 72: retorno do Google é autenticação fresca (auth_time).
        # Beta 137 (500#71): metodo "google" (libera vinculo futuro).
        return establish_authenticated_session(username, redirect("/"), fresh_authentication=True, auth_method="google")

    # Aquecimento no boot, junto: motor e livro de aberturas, so em
    # producao (ENGINE_WARMUP, mesma flag do motor; teste/dev seguem
    # preguicosos). Sem isso a 1a analise pos-deploy pagava a
    # abertura do Stockfish + a leitura/validacao do livro (~1,5 s
    # medidos nesta CPU) na espera do jogador. Falha de qualquer um
    # so loga/segue vazio: boot nunca cai por aquecimento, o
    # primeiro uso tenta pelo caminho normal.
    warm_engine_pool()  # Beta 141 (500#355): 1 motor quente so em producao; falha so loga
    if ENGINE_WARMUP:
        try:
            warm_opening_book()
        except Exception:
            logger.warning("Aquecimento do livro de aberturas falhou; primeira analise tenta de novo.", exc_info=True)
    return app

app = create_app()

if __name__ == "__main__":
    # Beta 129 (500#88): padrao so localhost; expor na rede e opt-in
    # explicito via HOST (o deploy usa gunicorn, nao este caminho).
    app.run(debug=APP_DEBUG, host=os.environ.get("HOST", "127.0.0.1"), port=PORT)
