"""Idade, Modo Kids protegido e aceite legal (rodada 354/355).

Fonte unica das regras que o implementador C (moderacao/loja) e o
painel devem reusar em vez de copiar:

- faixas: under_13 | 13_17 | 18_plus | unknown (legado sem declarar)
- conta de crianca: account_kind='child' (criada pelo responsavel,
  com consentimento especifico + PIN) ou legado que declarou <13
- adulto com kids_lock: kids_lock_enabled=1 e sessao travada
  (session['kids_lock_active']) ate o PIN liberar
- crianca/kids_lock travado: allowlist server-side de endpoints
  (sem chat/DM/clubes/presentes/loja/perfil publico/contato com
  estranho/ranking/busca/presenca; bot sem chat e Estudos/Kids ok)
- legado unknown ou aceite desatualizado: carencia de 30 dias
  registrada (legal_grace_until); depois bloqueia social/loja ate
  declarar/reaceitar (bot/Estudos/Kids e direitos seguem abertos)
- aceite legal append-only em legal_acceptances por user_id;
  login NUNCA regrava aceite em silencio
- sync do progresso Kids/ABC: crianca/kids_lock so com
  consentimento vigente (kids_sync_consent=1); sem ele, so local

A guarda de rotas vive em xadrez.py (before_request) chamando
guard_decision(); os handlers de direitos/Kids vivem em
blueprints/privacy.py. Textos: /privacidade e /termos.
"""
import hashlib
import hmac
import re
import secrets
import time
from datetime import date

from core.config import (
    GUARDIAN_CONSENT_VERSION, LEGAL_GRACE_CUTOFF_EPOCH,
    LEGAL_GRACE_DAYS, PRIVACY_VERSION, TERMS_VERSION)
from core.sanitize import as_text as _as_text

AGE_BANDS = ('under_13', '13_17', '18_plus', 'unknown')
# Beta 359: so idades de 6 a 99 anos sao aceitas (cadastro,
# declaracao do legado e conta de crianca pelo responsavel);
# menor de 13 segue com as protecoes do Modo Kids.
AGE_MIN = 6
AGE_MAX = 99
AGE_RANGE_ERROR = 'A idade precisa ser entre 6 e 99 anos.'
ACCOUNT_KINDS = ('standard', 'child')
PIN_MIN_LEN = 4
PIN_MAX_LEN = 6
PIN_MAX_FAILURES = 5
PIN_LOCK_SECONDS = 15 * 60

# Endpoints que crianca / sessao kids_lock travada PODEM usar.
# Tudo fora daqui e 403 (allowlist, nao denylist: rota nova nasce
# fechada para crianca ate entrar aqui de proposito).
CHILD_ALLOWED_ENDPOINTS = frozenset({
    'index', 'health', 'static', 'service_worker', 'asset_links',
    'privacy_policy', 'terms_of_use', 'delete_account_info',
    'credits_page', 'report_page',  # paginas publicas (C)
    'robots_txt', 'csp_report',
    'auth.auth_me', 'auth.auth_config', 'auth.logout',
    # Estudos/Kids/ABC (sync conferido no handler: consentimento)
    'user.get_learning_progress', 'user.sync_learning_progress',
    'user.get_study_progress', 'user.sync_study_progress',
    # missoes/diplomas solo (vitrine publica fica fora)
    'user.list_missions', 'user.mark_titles_seen', 'user.claim_mission',
    'user.claim_all_missions', 'user.claim_daily_mission',
    'user.achievements_area', 'user.claim_diploma',
    # partida contra bot (criacao conferida: mode=bot; partida
    # existente conferida: adversario bot) e analise solo
    'game.game_create', 'game.game_state', 'game.game_move',
    'game.game_resign', 'game.game_abort', 'game.game_claim_draw',
    'game.game_claim_timeout', 'game.game_draw_offer',
    'game.game_takeback', 'game.game_replay', 'game.bot_move',
    'game.analysis_position', 'game.game_analysis',
    'game.game_active', 'game.game_restore',
    # Bermuda e torneio contra bots: solo, sem chat
    'user.classic_matchmake', 'user.classic_rematch',
    'tournament.tournament_catalog', 'tournament.tournament_create',
    'tournament.tournament_active', 'tournament.tournament_detail',
    'tournament.tournament_match_start',
    'tournament.tournament_abandon',
    'tournament.tournament_history',
    # convite online: rota responde 404 p/ crianca/trava (juiz 2)
    'tournament.online_tournament_invite_preview',
    'tournament.online_tournament_invite_join',
    # canal de seguranca com a administracao (nao e contato social)
    'admin.submit_bug_report',
    # direitos e trava Kids (handler exige PIN do responsavel)
    'privacy.legal_state', 'privacy.legal_declare',
    'privacy.legal_accept', 'privacy.export_account',
    'privacy.correct_country', 'privacy.profile_visibility',
    'privacy.revoke_consent', 'privacy.kids_unlock',
    'privacy.kids_disable', 'privacy.kids_change_pin',
    'privacy.set_password_google',
    'auth.change_password', 'auth.logout_all',
    'user.delete_account', 'user.unlink_google',
    # recurso contra sancao (responsavel pela conta de crianca)
    'moderation.my_sanctions', 'moderation.create_appeal',
    # Juiz 2 (5): crianca pode denunciar e ver as proprias
    # denuncias (entrada visivel no Kids/configuracoes).
    'moderation.create_report', 'moderation.my_reports',
})

# Sessao de adulto travada no Kids: subconjunto menor — quem esta
# com o aparelho e a crianca; direitos/aceite/exportacao so depois
# do PIN (unlock), nunca com a trava ligada.
KIDS_LOCK_ALLOWED_ENDPOINTS = CHILD_ALLOWED_ENDPOINTS - frozenset({
    'privacy.legal_declare', 'privacy.legal_accept',
    'privacy.export_account', 'privacy.correct_country',
    'privacy.profile_visibility', 'privacy.revoke_consent',
    'privacy.kids_disable', 'privacy.kids_change_pin',
    'privacy.set_password_google', 'auth.change_password',
    'auth.logout_all', 'user.delete_account', 'user.unlink_google',
    'moderation.my_sanctions', 'moderation.create_appeal',
    'moderation.create_report', 'moderation.my_reports',
})

# Social/loja bloqueados p/ legado unknown ou aceite velho DEPOIS
# da carencia (prefixos de endpoint). Bot/Estudos/Kids/direitos
# seguem abertos: ninguem perde o jogo solo por nao declarar.
SOCIAL_SHOP_PREFIXES = (
    'social.', 'admin_api.', 'admin.admin_', 'moderation.',
)
SOCIAL_SHOP_ENDPOINTS = frozenset({
    'user.purchase', 'user.shop_catalog', 'user.shop_pack_checkout',
    'user.shop_quote', 'user.shop_undo_purchase', 'user.wallet_ledger',
    'social.gift_quote',
    'user.redeem_promo', 'user.utilities_country',
    'user.classic_ranking', 'user.update_profile_name', 'user.update_profile_bio',
    'user.update_avatar', 'user.profile_equip',
    'user.save_showcase',
    'game.game_join', 'game.game_chat_list', 'game.game_chat_send',
    'game.ranked_queue_join', 'game.ranked_queue_status',
    'game.request_rematch', 'game.request_rematch_respond',
    'tournament.online_tournament_create',
    'tournament.online_tournament_mine',
    'tournament.online_tournament_invite_preview',
    'tournament.online_tournament_invite_join',
    'tournament.online_tournament_detail',
    'tournament.start_online_tournament',
    'immersao.immersao_rivalidade',
})


def age_on(birth, today=None):
    """Idade completa em anos; None se data invalida/futura."""
    if not isinstance(birth, date):
        return None
    today = today or date.today()
    if birth > today:
        return None
    years = today.year - birth.year - (
        (today.month, today.day) < (birth.month, birth.day))
    return years if 0 <= years <= 120 else None


def band_for_age(age):
    if age is None:
        return 'unknown'
    if age < 13:
        return 'under_13'
    if age < 18:
        return '13_17'
    return '18_plus'


def parse_birthdate(raw, today=None):
    """'YYYY-MM-DD' -> (date, age, band) ou (None, None, None).

    A data de nascimento NAO e guardada: so a faixa derivada
    (minimizacao). Idade fora de 6..99 (Beta 359) e recusada,
    sem criar conta com faixa errada.
    """
    if not isinstance(raw, str):
        return None, None, None
    match = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})', raw.strip())
    if not match:
        return None, None, None
    try:
        birth = date(int(match[1]), int(match[2]), int(match[3]))
    except ValueError:
        return None, None, None
    age = age_on(birth, today)
    if age is None or not AGE_MIN <= age <= AGE_MAX:
        return None, None, None
    return birth, age, band_for_age(age)


# Beta 357 (UX da data): erro diz exatamente o que corrigir, sem
# "ano invalido" generico do seletor nativo. Mesmas frases no front
# (i18n nos 10 idiomas) e aqui, p/ cliente antigo tambem entender.
def _birthdate_error(day, month, year, today=None):
    today = today or date.today()
    if day is None:
        return 'Falta o dia de nascimento. Exemplo: 7.'
    if month is None:
        return 'Falta o mês de nascimento. Exemplo: 5 para maio.'
    if year is None:
        return 'Falta o ano de nascimento com 4 números. Exemplo: 1990.'
    if not 1 <= day <= 31:
        return 'O dia deve ser um número de 1 a 31.'
    if not 1 <= month <= 12:
        return 'O mês deve ser um número de 1 a 12.'
    try:
        birth = date(year, month, day)
    except ValueError:
        return ('Essa data não existe no calendário. '
                'Confira o dia e o mês.')
    if birth > today:
        return 'A data de nascimento não pode ser no futuro.'
    age = age_on(birth, today)
    if age is None or not AGE_MIN <= age <= AGE_MAX:
        return AGE_RANGE_ERROR
    return None


def _part_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r'\d{1,4}', value.strip()):
        return int(value.strip())
    return None


def declared_band(data, today=None):
    """Faixa declarada no corpo: SO birthdate_parts (dia/mes/ano)
    ou birthdate. Volta dos juizes 357: o atalho age_band sem data
    foi removido — faixa sem data nao declara idade em endpoint
    nenhum (cadastro, declaracao, conta de crianca, promocao).
    Devolve (band, erro) — band None = nao declarou nada.
    A data NAO e guardada: so a faixa."""
    if not isinstance(data, dict):
        return None, None
    parts = data.get('birthdate_parts')
    if isinstance(parts, dict) and any(
            parts.get(k) not in (None, '')
            for k in ('day', 'month', 'year')):
        day = _part_int(parts.get('day'))
        month = _part_int(parts.get('month'))
        year = _part_int(parts.get('year'))
        # Ano com menos de 4 numeros e digitacao parcial/ambigua
        # (ex.: 90): pede os 4 numeros em vez de adivinhar o seculo.
        raw_year = parts.get('year')
        if isinstance(raw_year, str) and raw_year.strip() \
                and len(raw_year.strip()) != 4:
            year = None
        error = _birthdate_error(day, month, year, today)
        if error:
            return None, error
        return band_for_age(age_on(date(year, month, day), today)), None
    raw_birth = data.get('birthdate')
    if raw_birth not in (None, ''):
        match = re.fullmatch(r'(\d{4})-(\d{2})-(\d{2})',
                             raw_birth.strip()) \
            if isinstance(raw_birth, str) else None
        if not match:
            return None, ('Informe o dia, o mês e o ano de '
                          'nascimento. Exemplo: 7, 5 e 1990.')
        day, month, year = (int(match[3]), int(match[2]),
                            int(match[1]))
        error = _birthdate_error(day, month, year, today)
        if error:
            return None, error
        return band_for_age(age_on(date(year, month, day), today)), None
    # age_band sozinho e ignorado de proposito (juiz 2): sem data
    # valida nao ha declaracao.
    return None, None


def pin_is_valid_format(pin):
    return (isinstance(pin, str)
            and PIN_MIN_LEN <= len(pin) <= PIN_MAX_LEN
            and pin.isdigit())


def hash_pin(pin):
    salt = secrets.token_hex(8)
    digest = hashlib.scrypt(
        pin.encode(), salt=bytes.fromhex(salt), n=2 ** 12, r=8, p=1,
        dklen=32).hex()
    return f'scrypt${salt}${digest}'


def check_pin(stored, pin):
    if not isinstance(pin, str) or not _as_text(stored):
        return False
    parts = _as_text(stored).split('$')
    if len(parts) != 3 or parts[0] != 'scrypt':
        return False
    try:
        digest = hashlib.scrypt(
            pin.encode(), salt=bytes.fromhex(parts[1]),
            n=2 ** 12, r=8, p=1, dklen=32).hex()
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(digest, parts[2])


def record_legal_acceptance(conn, user_id, username, document,
                            version, via):
    """Append-only: cada clique real vira uma linha nova."""
    conn.execute(
        "INSERT INTO legal_acceptances "
        "(user_id, username, document, version, via, accepted_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (user_id, username, document, version, via, int(time.time())))


def has_current_acceptance(conn, user_id, document, version):
    return bool(conn.execute(
        "SELECT 1 FROM legal_acceptances WHERE user_id = ? "
        "AND document = ? AND version = ? LIMIT 1",
        (user_id, document, version)).fetchone())


def record_guardian_consent(conn, child_user_id, guardian_user_id,
                            status, via):
    conn.execute(
        "INSERT INTO guardian_consents "
        "(child_user_id, guardian_user_id, scope, version, status, "
        "via, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (child_user_id, guardian_user_id, 'kids_account_and_sync',
         GUARDIAN_CONSENT_VERSION, status, via, int(time.time())))


def consent_is_active(conn, child_user_id):
    row = conn.execute(
        "SELECT status FROM guardian_consents "
        "WHERE child_user_id = ? ORDER BY id DESC LIMIT 1",
        (child_user_id,)).fetchone()
    return bool(row) and _as_text(row['status']) == 'active'


_USER_COLS = (
    "id, username, age_band, account_kind, guardian_user_id, "
    "profile_visibility, kids_lock_enabled, kids_sync_consent, "
    "legal_grace_until, age_declared_at, country_code, "
    "country_free_change_at, password_set_by_user, "
    "account_created_at, kids_pin_hash")


def account_row(conn, username):
    if not isinstance(username, str) or not username:
        return None
    return conn.execute(
        f"SELECT {_USER_COLS} FROM users "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()


def _flag(value):
    try:
        return int(value) == 1
    except (TypeError, ValueError, OverflowError):
        return False


def _int_or_zero(value):
    try:
        return int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _row_get(row, key, default=None):
    try:
        return row[key]
    except (KeyError, IndexError, TypeError):
        return default


def state_from_row(row, session_locked=False, terms_ok=None,
                   privacy_ok=None, consent_active=None):
    """Estado a partir de linha ja lida (juiz 3: a query unica de
    identidade/banimento traz as colunas legais + aceites; a guarda
    nao faz SELECT extra por poll)."""
    if not row:
        return None
    band = _as_text(_row_get(row, 'age_band')) or 'unknown'
    if band not in AGE_BANDS:
        band = 'unknown'
    kind = _as_text(_row_get(row, 'account_kind')) or 'standard'
    if kind not in ACCOUNT_KINDS:
        kind = 'standard'
    is_child = kind == 'child' or band == 'under_13'
    if terms_ok is None:
        terms_ok = bool(_int_or_zero(_row_get(row, 'terms_current')))
    if privacy_ok is None:
        privacy_ok = bool(_int_or_zero(_row_get(row, 'privacy_current')))
    if consent_active is None:
        raw = _row_get(row, 'consent_active')
        consent_active = bool(_int_or_zero(raw)) if raw is not None \
            else None
    needs_age = band == 'unknown'
    needs_accept = not (terms_ok and privacy_ok)
    grace_until = _int_or_zero(_row_get(row, 'legal_grace_until'))
    created_at = _int_or_zero(_row_get(row, 'account_created_at'))
    # Juiz 2 (3): carencia so p/ conta anterior ao corte (0 = legado
    # anterior a coluna). Conta nova sem idade/aceite: sem carencia,
    # social/loja fechados ate declarar+aceitar.
    grace_eligible = created_at < LEGAL_GRACE_CUTOFF_EPOCH
    now = int(time.time())
    past_grace = (needs_age or needs_accept) and (
        not grace_eligible
        or (bool(grace_until) and now > grace_until))
    return {
        'user_id': _row_get(row, 'id'),
        'username': _as_text(_row_get(row, 'username')),
        'age_band': band,
        'account_kind': kind,
        'is_child': is_child,
        'is_teen': band == '13_17',
        'guardian_user_id': _row_get(row, 'guardian_user_id'),
        'profile_visibility': (
            _as_text(_row_get(row, 'profile_visibility'))
            if _as_text(_row_get(row, 'profile_visibility'))
            in ('public', 'private') else 'public'),
        'kids_lock_enabled': _flag(_row_get(row, 'kids_lock_enabled')),
        'kids_lock_active': bool(session_locked),
        'kids_sync_consent': _flag(_row_get(row, 'kids_sync_consent')),
        'has_kids_pin': bool(_as_text(_row_get(row, 'kids_pin_hash'))),
        'consent_active': consent_active if is_child else None,
        'terms_current': bool(terms_ok),
        'privacy_current': bool(privacy_ok),
        'needs_age_declaration': needs_age,
        'needs_legal_acceptance': needs_accept,
        'needs_legal_action': needs_age or needs_accept,
        'legal_grace_until': grace_until or None,
        'legal_grace_eligible': grace_eligible,
        'account_created_at': created_at or None,
        'past_legal_grace': bool(past_grace),
        'country_code': _as_text(_row_get(row, 'country_code')),
        'password_set_by_user': _flag(
            _row_get(row, 'password_set_by_user')),
    }


def account_state(conn, username, session_locked=False,
                  prefetched_row=None):
    """Estado legal/Kids da conta (payload do /auth/me e guarda).

    Com prefetched_row (linha da query unica de identidade), nao
    consulta o banco: aceites/consentimento vem nas colunas
    terms_current/privacy_current/consent_active da mesma linha."""
    if prefetched_row is not None:
        return state_from_row(prefetched_row, session_locked)
    row = account_row(conn, username)
    if not row:
        return None
    accepted = {(_as_text(r['document']), _as_text(r['version']))
                for r in conn.execute(
                    'SELECT document, version FROM legal_acceptances WHERE user_id = ? AND version IN (?, ?)',
                    (row['id'], TERMS_VERSION, PRIVACY_VERSION))}
    band = _as_text(row['age_band']) or 'unknown'
    kind = _as_text(row['account_kind']) or 'standard'
    is_child = kind == 'child' or band == 'under_13'
    return state_from_row(
        row, session_locked,
        terms_ok=('terms', TERMS_VERSION) in accepted,
        privacy_ok=('privacy', PRIVACY_VERSION) in accepted,
        consent_active=(consent_is_active(conn, row['id'])
                        if is_child else None))


def ensure_legal_grace(conn, state):
    """Registra a carencia de 30 dias na primeira vez que a conta
    legada (anterior ao corte) aparece sem idade/aceite. Conta nova
    nao ganha carencia. Nunca prorroga sozinha."""
    if not state or not state['needs_legal_action']:
        return state
    if state['legal_grace_until'] or not state.get(
            'legal_grace_eligible', True):
        return state
    until = int(time.time()) + LEGAL_GRACE_DAYS * 86400
    conn.execute(
        "UPDATE users SET legal_grace_until = ? WHERE id = ? "
        "AND COALESCE(CAST(legal_grace_until AS INTEGER), 0) = 0",
        (until, state['user_id']))
    state = dict(state)
    state['legal_grace_until'] = until
    return state


def kids_sync_allowed(state):
    """Sync Kids/ABC/Estudos: conta comum/adolescente segue como
    antes; crianca so com flag E consentimento vigente do
    responsavel; sessao travada so com a flag do adulto."""
    if not state:
        return False
    if state['is_child']:
        return bool(state['kids_sync_consent']
                    and state.get('consent_active'))
    if state['kids_lock_active']:
        return bool(state['kids_sync_consent'])
    return True


def is_child_username(conn, username):
    """Destinatario e conta de crianca? (juiz 2: adulto nao alcanca
    crianca por amigo/DM/presente/desafio/clube/torneio.)"""
    if not isinstance(username, str) or not username:
        return False
    row = conn.execute(
        "SELECT age_band, account_kind FROM users "
        "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    if not row:
        return False
    return (_as_text(row['account_kind']) == 'child'
            or _as_text(row['age_band']) == 'under_13')


def purge_child_social(conn, username):
    """Ao virar crianca: cancela pendentes, desfaz amizades, sai de
    clubes (transferindo lideranca ao membro mais antigo nao-crianca
    ou apagando clube solo) e sai de torneio online aguardando.
    Roda na transacao do chamador; tabelas ausentes sao puladas."""
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    if 'friend_requests' in tables:
        conn.execute(
            "DELETE FROM friend_requests WHERE "
            "CAST(sender AS TEXT) = ? OR CAST(recipient AS TEXT) = ?",
            (username, username))
    for table, cols in (
            ('direct_challenges', ('sender', 'recipient')),
            ('gift_requests', ('sender', 'recipient'))):
        if table in tables:
            conn.execute(
                f"UPDATE {table} SET status = 'cancelled' WHERE "
                f"CAST(status AS TEXT) = 'pending' AND "
                f"(CAST({cols[0]} AS TEXT) = ? OR "
                f"CAST({cols[1]} AS TEXT) = ?)",
                (username, username))
    if 'club_invites' in tables:
        conn.execute(
            "UPDATE club_invites SET status = 'cancelled' WHERE "
            "CAST(status AS TEXT) = 'pending' AND "
            "(CAST(inviter AS TEXT) = ? OR CAST(invitee AS TEXT) = ?)",
            (username, username))
    if 'club_join_requests' in tables:
        conn.execute(
            "DELETE FROM club_join_requests WHERE "
            "CAST(username AS TEXT) = ?", (username,))
    if 'online_tournament_players' in tables:
        conn.execute(
            "DELETE FROM online_tournament_players WHERE "
            "CAST(username AS TEXT) = ? AND tournament_id IN "
            "(SELECT id FROM online_tournaments WHERE "
            "CAST(status AS TEXT) = 'aguardando')", (username,))
    if 'ranked_queue' in tables:
        conn.execute(
            "DELETE FROM ranked_queue WHERE CAST(username AS TEXT) = ?",
            (username,))
    if 'club_members' in tables and 'clubs' in tables:
        club_ids = [r[0] for r in conn.execute(
            "SELECT club_id FROM club_members WHERE "
            "CAST(username AS TEXT) = ?", (username,)).fetchall()]
        for club_id in club_ids:
            club = conn.execute(
                "SELECT leader FROM clubs WHERE id = ?",
                (club_id,)).fetchone()
            if club and _as_text(club['leader']) == username:
                successor = conn.execute(
                    "SELECT cm.username FROM club_members cm "
                    "LEFT JOIN users u ON CAST(u.username AS TEXT) = "
                    "CAST(cm.username AS TEXT) WHERE cm.club_id = ? "
                    "AND CAST(cm.username AS TEXT) != ? AND "
                    "COALESCE(CAST(u.account_kind AS TEXT), "
                    "'standard') != 'child' AND "
                    "COALESCE(CAST(u.age_band AS TEXT), 'unknown') "
                    "!= 'under_13' ORDER BY cm.joined_at, cm.username "
                    "LIMIT 1", (club_id, username)).fetchone()
                if successor:
                    conn.execute(
                        "UPDATE clubs SET leader = ? WHERE id = ?",
                        (_as_text(successor[0]), club_id))
                    conn.execute(
                        "UPDATE club_members SET role = 'leader' "
                        "WHERE club_id = ? AND "
                        "CAST(username AS TEXT) = ?",
                        (club_id, _as_text(successor[0])))
                else:
                    conn.execute(
                        "DELETE FROM club_members WHERE club_id = ?",
                        (club_id,))
                    conn.execute(
                        "DELETE FROM clubs WHERE id = ?", (club_id,))
                    continue
            conn.execute(
                "DELETE FROM club_members WHERE club_id = ? AND "
                "CAST(username AS TEXT) = ?", (club_id, username))
            conn.execute(
                "UPDATE clubs SET member_count = (SELECT COUNT(*) "
                "FROM club_members WHERE club_id = ?) WHERE id = ?",
                (club_id, club_id))


def _game_is_bot_game(conn, game_id):
    # Juiz 3 volta 3: cast de id p/ texto impedia o indice da
    # PK e varria games a cada rota da crianca. id e token TEXT
    # (secrets.token_urlsafe), nao inteiro: busca direto pela PK
    # com o texto, sem cast (EXPLAIN: SEARCH ... id=?).
    game_id = _as_text(game_id).strip()
    if not game_id or len(game_id) > 128:
        return False
    row = conn.execute(
        "SELECT white_user, black_user, game_type FROM games "
        "WHERE id = ?", (game_id,)).fetchone()
    if not row:
        return False
    players = [_as_text(row['white_user']), _as_text(row['black_user'])]
    return (_as_text(row['game_type']) == 'bot'
            or any(p.startswith('Bot:') for p in players))


def guard_decision(conn, username, endpoint, method, view_args,
                   session_locked, request_json=None,
                   prefetched_row=None):
    """(permitido, codigo, mensagem). Chamado no before_request
    para toda rota com sessao; anonimo segue as regras de sempre
    (convidado contra bot nao muda). Com prefetched_row, zero
    SELECT extra (juiz 3)."""
    if not username or not endpoint:
        return True, None, None
    if endpoint.startswith('static'):
        return True, None, None
    state = account_state(conn, username, session_locked,
                          prefetched_row=prefetched_row)
    if state is None:
        return True, None, None  # identidade invalida: guarda de sempre
    restricted = state['is_child'] or session_locked
    if restricted:
        allowed = (KIDS_LOCK_ALLOWED_ENDPOINTS if session_locked
                   and not state['is_child']
                   else CHILD_ALLOWED_ENDPOINTS)
        if endpoint not in allowed:
            return (False, 'kids_restricted',
                    'Esta área fica fechada no Modo Kids protegido.')
        if endpoint == 'game.game_create':
            mode = (request_json or {}).get('mode', 'bot')
            if mode != 'bot':
                return (False, 'kids_restricted',
                        'No Modo Kids protegido só dá para jogar contra bots.')
        if endpoint.startswith('game.') and view_args \
                and view_args.get('game_id'):
            if not _game_is_bot_game(conn, view_args['game_id']):
                return (False, 'kids_restricted',
                        'No Modo Kids protegido só dá para jogar contra bots.')
        return True, None, None
    if state['needs_legal_action']:
        state = ensure_legal_grace(conn, state)
        if state['past_legal_grace'] and endpoint not in (
                'moderation.my_sanctions',
                'moderation.create_appeal',
                'moderation.create_report',
                'moderation.my_reports') and (
                endpoint in SOCIAL_SHOP_ENDPOINTS
                or endpoint.startswith(SOCIAL_SHOP_PREFIXES)):
            return (False, 'legal_action_required',
                    'Confirme sua idade e aceite os Termos de Uso e a Política de Privacidade para voltar às áreas sociais e à loja.')
        if endpoint == 'game.game_create' and state['past_legal_grace']:
            mode = (request_json or {}).get('mode', 'bot')
            if mode != 'bot':
                return (False, 'legal_action_required',
                        'Confirme sua idade e aceite os Termos de Uso e a Política de Privacidade para jogar online.')
    return True, None, None


def public_visible_sql(alias='u'):
    """Fragmento SQL: conta pode aparecer em ranking/busca/perfil
    publico. Crianca nunca; adolescente so se tornar o perfil
    publico de proposito (padrao privado). Legado unknown segue
    visivel durante a carencia (nao some sem necessidade)."""
    return (
        f"COALESCE(CAST({alias}.account_kind AS TEXT), 'standard') "
        f"<> 'child' "
        f"AND COALESCE(CAST({alias}.age_band AS TEXT), 'unknown') "
        f"<> 'under_13' "
        f"AND NOT (COALESCE(CAST({alias}.age_band AS TEXT), "
        f"'unknown') = '13_17' AND COALESCE(CAST("
        f"{alias}.profile_visibility AS TEXT), 'public') "
        f"<> 'public')")
