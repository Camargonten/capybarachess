"""Moderacao (rodada 354/355, implementador C).

Fonte unica de categorias, prioridades, prazos e restricoes.
A denuncia guarda snapshot do servidor (nunca texto do denunciante
como prova); ocultar e reversivel (moderation_state), remover e
estado final da mensagem sem apagar a linha/prova.
"""
import secrets
import time

TARGET_TYPES = ('dm', 'game_chat', 'club_chat', 'war_chat',
                'profile', 'club', 'gift')
CATEGORIES = ('child_safety', 'sexual', 'harassment', 'hate',
              'threat', 'doxxing', 'spam', 'cheating', 'account_sale',
              'impersonation', 'other')
# p0: seguranca de crianca/sexual/ameaca/doxxing (24h);
# p1: assedio/odio (72h); p2: resto (7 dias).
_PRIORITY = {
    'child_safety': ('p0', 24 * 3600),
    'sexual': ('p0', 24 * 3600),
    'threat': ('p0', 24 * 3600),
    'doxxing': ('p0', 24 * 3600),
    'harassment': ('p1', 72 * 3600),
    'hate': ('p1', 72 * 3600),
}
PROFILE_FIELDS = ('display_name', 'bio', 'avatar', 'status', 'title',
                  'showcase')
CLUB_FIELDS = ('name', 'description', 'announcement', 'slogan',
               'rules', 'welcome_message', 'tag')
RESTRICTION_KINDS = ('chat', 'dm', 'social')
DECISIONS = ('hide', 'remove', 'restore', 'clear_field', 'warn',
             'restrict', 'ban', 'dismiss')
# Duracoes existentes de banimento (horas; 0 = permanente, so dono).
BAN_DURATIONS_HOURS = (0, 24, 72, 168, 720)
RESTRICTION_DURATIONS_HOURS = (24, 72, 168, 720, 2160)


def priority_for(category):
    return _PRIORITY.get(category, ('p2', 7 * 24 * 3600))


def new_protocol():
    return 'MOD-' + secrets.token_hex(5).upper()


def active_restrictions(conn, username, now=None):
    now = int(time.time()) if now is None else int(now)
    rows = conn.execute(
        "SELECT id, kind, reason, expires_at, report_id, created_at "
        "FROM moderation_sanctions WHERE CAST(username AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'active' "
        "AND CAST(kind AS TEXT) IN ('chat', 'dm', 'social') "
        "AND (expires_at = 0 OR expires_at > ?) ORDER BY id",
        (username, now)).fetchall()
    return rows


def restriction_for(conn, username, kinds, now=None):
    """Restricao vigente que cobre algum dos tipos pedidos."""
    wanted = set(kinds)
    for row in active_restrictions(conn, username, now):
        kind = row['kind']
        if isinstance(kind, bytes):
            kind = kind.decode('utf-8', 'replace')
        # 'social' cobre chat e dm; 'chat' cobre chats de partida/
        # clube/guerra; 'dm' so mensagem direta.
        if kind in wanted or kind == 'social':
            return row
    return None


def restriction_error(row):
    return ('Você está com uma restrição temporária de conversa. '
            'Veja o prazo em Configurações, em Minhas denúncias '
            'e sanções, ou peça revisão.')
