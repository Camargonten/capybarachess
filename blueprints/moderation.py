"""Denuncias e recurso (rodada 354/355, implementador C).

POST /moderation/reports espelha a autorizacao de leitura de cada
canal: sem acesso ao conteudo, 404 igual a inexistente. O snapshot
e do servidor. Repetir a mesma denuncia devolve o protocolo que
ja existe (idempotente). Crianca/kids_lock nao chegam aqui: a
guarda de core/age_gate.py fecha (prefixo moderation.).
Banido alcanca so sanctions/appeals (excecao na guarda global).
"""
import json
import time

from flask import Blueprint, jsonify, request, session

from core.db import begin_scoped_transaction, get_db
from core.moderation import (
    CATEGORIES, CLUB_FIELDS, PROFILE_FIELDS, TARGET_TYPES,
    new_protocol, priority_for)
from core.sanitize import (
    as_text as _as_text, json_dict as _json_dict,
    text_field as _text_field)
from core.security import rate_limit, verify_password

moderation_bp = Blueprint('moderation', __name__)

_NOT_FOUND = ({'error': 'Conteúdo não encontrado.'}, 404)


def _username():
    value = session.get('username')
    return value if isinstance(value, str) and value else None


def _int_id(raw):
    if isinstance(raw, bool):
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    return value if 1 <= value <= 2_147_483_647 else None


def _context(conn, table, where, params, id_col='id'):
    rows = conn.execute(
        f"SELECT sender, content FROM {table} WHERE {where} "
        f"ORDER BY CAST({id_col} AS INTEGER) DESC LIMIT 5",
        params).fetchall() if table != 'game_chat' else conn.execute(
        "SELECT sender, message AS content FROM game_chat "
        f"WHERE {where} ORDER BY CAST(id AS INTEGER) DESC LIMIT 5",
        params).fetchall()
    return json.dumps(
        [{'sender': _as_text(r['sender']),
          'content': _as_text(r['content'])[:500]}
         for r in reversed(rows)], ensure_ascii=False)


def _resolve_target(conn, reporter, target_type, target_id, field):
    """(reported_user, snapshot, context) ou None (404)."""
    if target_type == 'dm':
        mid = _int_id(target_id)
        if mid is None:
            return None
        row = conn.execute(
            "SELECT sender, recipient, content FROM messages "
            "WHERE id = ? AND CAST(recipient AS TEXT) = ? "
            "AND CAST(sender AS TEXT) != ?",
            (mid, reporter, reporter)).fetchone()
        if not row:
            return None
        ctx = _context(
            conn, 'messages',
            "((CAST(sender AS TEXT) = ? AND CAST(recipient AS TEXT) = ?) "
            "OR (CAST(sender AS TEXT) = ? AND CAST(recipient AS TEXT) = ?)) "
            "AND CAST(id AS INTEGER) <= ?",
            (reporter, _as_text(row['sender']),
             _as_text(row['sender']), reporter, mid))
        return _as_text(row['sender']), _as_text(row['content']), ctx
    if target_type == 'game_chat':
        mid = _int_id(target_id)
        if mid is None:
            return None
        row = conn.execute(
            "SELECT gc.sender, gc.message, gc.game_id, g.white_user, "
            "g.black_user, g.creator_user, g.status FROM game_chat gc "
            "JOIN games g ON CAST(g.id AS TEXT) = CAST(gc.game_id AS TEXT) "
            "WHERE gc.id = ? AND CAST(gc.sender AS TEXT) != ?",
            (mid, reporter)).fetchone()
        if not row:
            return None
        players = {_as_text(row['white_user']),
                   _as_text(row['black_user'])}
        if reporter not in players and not (
                _as_text(row['status']) == 'waiting'
                and reporter == _as_text(row['creator_user'])):
            return None
        ctx = _context(conn, 'game_chat',
                       "CAST(game_id AS TEXT) = ? AND CAST(id AS INTEGER) <= ?",
                       (_as_text(row['game_id']), mid))
        return _as_text(row['sender']), _as_text(row['message']), ctx
    if target_type == 'club_chat':
        mid = _int_id(target_id)
        if mid is None:
            return None
        row = conn.execute(
            "SELECT sender, content, club_id FROM club_messages "
            "WHERE id = ? AND CAST(sender AS TEXT) != ?",
            (mid, reporter)).fetchone()
        if not row or not conn.execute(
                "SELECT 1 FROM club_members WHERE club_id = ? "
                "AND CAST(username AS TEXT) = ?",
                (row['club_id'], reporter)).fetchone():
            return None
        ctx = _context(conn, 'club_messages',
                       "club_id = ? AND CAST(id AS INTEGER) <= ?",
                       (row['club_id'], mid))
        return _as_text(row['sender']), _as_text(row['content']), ctx
    if target_type == 'war_chat':
        mid = _int_id(target_id)
        if mid is None:
            return None
        row = conn.execute(
            "SELECT m.sender, m.content, m.war_id, w.club_a, w.club_b "
            "FROM club_war_messages m JOIN club_wars w ON w.id = m.war_id "
            "WHERE m.id = ? AND CAST(m.sender AS TEXT) != ?",
            (mid, reporter)).fetchone()
        if not row or not conn.execute(
                "SELECT 1 FROM club_members WHERE club_id IN (?, ?) "
                "AND CAST(username AS TEXT) = ?",
                (row['club_a'], row['club_b'], reporter)).fetchone():
            return None
        ctx = _context(conn, 'club_war_messages',
                       "war_id = ? AND CAST(id AS INTEGER) <= ?",
                       (row['war_id'], mid))
        return _as_text(row['sender']), _as_text(row['content']), ctx
    if target_type == 'profile':
        if field not in PROFILE_FIELDS:
            return None
        target = _text_field(target_id).strip()
        if not target or target == reporter:
            return None
        row = conn.execute(
            "SELECT username, display_name, bio, avatar_hash, "
            "util_status_text, util_title_text, age_band, "
            "account_kind, profile_visibility FROM users "
            "WHERE CAST(username AS TEXT) = ?", (target,)).fetchone()
        if not row:
            return None
        band = _as_text(row['age_band']) or 'unknown'
        kind = _as_text(row['account_kind']) or 'standard'
        if kind == 'child' or band == 'under_13':
            return None  # sem perfil publico: igual a inexistente
        if band == '13_17' and _as_text(
                row['profile_visibility']) != 'public' and not conn.execute(
                "SELECT 1 FROM friend_requests WHERE "
                "CAST(status AS TEXT) = 'accepted' AND "
                "((CAST(sender AS TEXT) = ? AND CAST(recipient AS TEXT) = ?) "
                "OR (CAST(sender AS TEXT) = ? AND CAST(recipient AS TEXT) = ?))",
                (reporter, target, target, reporter)).fetchone():
            return None
        values = {
            'display_name': _as_text(row['display_name']),
            'bio': _as_text(row['bio']),
            'avatar': _as_text(row['avatar_hash']),
            'status': _as_text(row['util_status_text']),
            'title': _as_text(row['util_title_text']),
            'showcase': '',
        }
        return target, values[field], ''
    if target_type == 'club':
        if field not in CLUB_FIELDS:
            return None
        cid = _int_id(target_id)
        if cid is None:
            return None
        row = conn.execute(
            "SELECT leader, privacy, name, description, announcement, "
            "slogan, rules, welcome_message, tag FROM clubs WHERE id = ?",
            (cid,)).fetchone()
        if not row:
            return None
        if _as_text(row['privacy']) != 'public' and not conn.execute(
                "SELECT 1 FROM club_members WHERE club_id = ? "
                "AND CAST(username AS TEXT) = ?",
                (cid, reporter)).fetchone():
            return None
        return _as_text(row['leader']), _as_text(row[field]), ''
    if target_type == 'gift':
        gid = _int_id(target_id)
        if gid is None:
            return None
        row = conn.execute(
            "SELECT sender, message, item_id FROM gift_requests "
            "WHERE id = ? AND CAST(recipient AS TEXT) = ? "
            "AND CAST(sender AS TEXT) != ?",
            (gid, reporter, reporter)).fetchone()
        if not row:
            return None
        return (_as_text(row['sender']),
                _as_text(row['message']) or _as_text(row['item_id']), '')
    return None


@moderation_bp.route('/moderation/reports', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=3600)
def create_report():
    reporter = _username()
    if not reporter:
        return jsonify({'error': 'Não autenticado.'}), 401
    data = _json_dict(request.get_json(silent=True))
    target_type = _text_field(data.get('target_type')).strip()
    category = _text_field(data.get('category')).strip() or 'other'
    field = _text_field(data.get('field')).strip()
    detail = _text_field(data.get('detail')).strip()
    target_id = data.get('target_id')
    if target_type not in TARGET_TYPES or category not in CATEGORIES:
        return jsonify({'error': 'Denúncia inválida.'}), 400
    if len(detail) > 500 or len(field) > 40:
        return jsonify({'error': 'Denúncia inválida.'}), 400
    if isinstance(target_id, (dict, list, bool)) or target_id is None:
        return jsonify({'error': 'Denúncia inválida.'}), 400
    target_id = str(target_id).strip()[:80]
    with get_db() as conn:
        begin_scoped_transaction(conn, f'user:{reporter}')
        resolved = _resolve_target(
            conn, reporter, target_type, target_id, field)
        if resolved is None:
            return jsonify(_NOT_FOUND[0]), _NOT_FOUND[1]
        reported_user, snapshot, context = resolved
        existing = conn.execute(
            "SELECT id, protocol, priority, due_at, status FROM "
            "moderation_reports WHERE CAST(reporter AS TEXT) = ? "
            "AND CAST(target_type AS TEXT) = ? "
            "AND CAST(target_id AS TEXT) = ? "
            "AND CAST(field AS TEXT) = ? "
            "AND CAST(status AS TEXT) IN ('pending', 'triaged') "
            "ORDER BY id DESC LIMIT 1",
            (reporter, target_type, target_id, field)).fetchone()
        if existing:
            return jsonify({
                'success': True, 'already_reported': True,
                'id': existing['id'],
                'protocol': _as_text(existing['protocol']),
                'priority': _as_text(existing['priority']),
                'due_at': existing['due_at'],
                'status': _as_text(existing['status'])})
        priority, sla = priority_for(category)
        now = int(time.time())
        protocol = new_protocol()
        cur = conn.execute(
            "INSERT INTO moderation_reports (protocol, reporter, "
            "reported_user, target_type, target_id, field, category, "
            "detail, snapshot, context_snapshot, priority, status, "
            "due_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, "
            "?, ?, 'pending', ?, ?)",
            (protocol, reporter, reported_user, target_type,
             target_id, field, category, detail,
             snapshot[:1000], context[:4000], priority,
             now + sla, now))
        if target_type == 'dm':
            # Alias legado em sincronia (fila antiga/admin overview).
            conn.execute(
                "INSERT OR IGNORE INTO message_reports (message_id, "
                "reporter, reported_user, content_snapshot, reason) "
                "VALUES (?, ?, ?, ?, ?)",
                (int(target_id), reporter, reported_user,
                 snapshot[:500], detail))
    return jsonify({'success': True, 'already_reported': False,
                    'id': cur.lastrowid,
                    'protocol': protocol, 'priority': priority,
                    'due_at': now + sla, 'status': 'pending'}), 201


@moderation_bp.route('/moderation/reports/mine', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def my_reports():
    reporter = _username()
    if not reporter:
        return jsonify({'error': 'Não autenticado.'}), 401
    with get_db() as conn:
        rows = conn.execute(
            "SELECT protocol, target_type, category, priority, "
            "status, decision, due_at, created_at, decided_at FROM "
            "moderation_reports WHERE CAST(reporter AS TEXT) = ? "
            "ORDER BY id DESC LIMIT 100", (reporter,)).fetchall()
    return jsonify({'reports': [{
        'protocol': _as_text(r['protocol']),
        'target_type': _as_text(r['target_type']),
        'category': _as_text(r['category']),
        'priority': _as_text(r['priority']),
        'status': _as_text(r['status']),
        'decision': _as_text(r['decision']),
        'due_at': r['due_at'], 'created_at': r['created_at'],
        'decided_at': r['decided_at']} for r in rows]})


@moderation_bp.route('/moderation/sanctions/mine', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def my_sanctions():
    username = _username()
    if not username:
        return jsonify({'error': 'Não autenticado.'}), 401
    now = int(time.time())
    with get_db() as conn:
        rows = conn.execute(
            "SELECT s.id, s.kind, s.reason, s.status, s.expires_at, "
            "s.created_at, a.id AS appeal_id, a.status AS appeal_status "
            "FROM moderation_sanctions s LEFT JOIN moderation_appeals a "
            "ON a.sanction_id = s.id "
            "WHERE CAST(s.username AS TEXT) = ? ORDER BY s.id DESC "
            "LIMIT 50", (username,)).fetchall()
        user = conn.execute(
            "SELECT is_banned, ban_reason, ban_expires_at FROM users "
            "WHERE CAST(username AS TEXT) = ?", (username,)).fetchone()
    sanctions = [{
        'id': r['id'], 'kind': _as_text(r['kind']),
        'reason': _as_text(r['reason']),
        'status': _as_text(r['status']),
        'expires_at': r['expires_at'], 'created_at': r['created_at'],
        'active': _as_text(r['status']) == 'active' and (
            not r['expires_at'] or r['expires_at'] > now),
        'appeal_id': r['appeal_id'],
        'appeal_status': _as_text(r['appeal_status']),
        'can_appeal': r['appeal_id'] is None,
    } for r in rows]
    return jsonify({
        'sanctions': sanctions,
        'ban': {
            'is_banned': bool(user and str(user['is_banned']).strip() == '1'),
            'reason': _as_text(user['ban_reason']) if user else '',
            'expires_at': _as_text(user['ban_expires_at']) if user else '',
        },
        'appeal_email': 'camaleocamargo@gmail.com'})


@moderation_bp.route('/moderation/appeals', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=3600)
def create_appeal():
    """1 recurso por sancao. Banido alcanca so esta rota e a de
    sanções (guarda global); sem sancao registrada (ban antigo do
    painel), o recurso nasce ligado ao banimento vigente."""
    username = _username()
    data = _json_dict(request.get_json(silent=True))
    if not username:
        # Banido nao tem sessao (login recusado): prova nick+senha
        # so nesta rota. Erro generico igual p/ nick/senha errados.
        candidate = _text_field(data.get('username')).strip()
        password = data.get('password')
        if not candidate or not isinstance(password, str):
            return jsonify({'error': 'Não autenticado.'}), 401
        with get_db() as conn:
            row = conn.execute(
                "SELECT username, password, is_banned FROM users "
                "WHERE CAST(username AS TEXT) = ?",
                (candidate,)).fetchone()
        valid, _rehash, _expensive = verify_password(
            _as_text(row['password']) if row else '', password)
        if not row or not valid or str(row['is_banned']).strip() != '1':
            return jsonify({'error': 'Nick ou senha incorretos.'}), 401
        username = _as_text(row['username'])
    reason = _text_field(data.get('reason')).strip()
    if not reason or len(reason) > 1000:
        return jsonify({'error': 'Escreva o motivo do pedido de revisão.'}), 400
    sanction_id = _int_id(data.get('sanction_id')) \
        if data.get('sanction_id') is not None else None
    if data.get('sanction_id') is not None and sanction_id is None:
        return jsonify({'error': 'Sanção inválida.'}), 400
    now = int(time.time())
    with get_db() as conn:
        begin_scoped_transaction(conn, f'user:{username}')
        if sanction_id is None:
            # Ban vigente sem sancao de moderacao: cria a sancao
            # espelho para o recurso ter alvo unico (1 por ban).
            user = conn.execute(
                "SELECT is_banned, ban_reason FROM users "
                "WHERE CAST(username AS TEXT) = ?",
                (username,)).fetchone()
            if not user or str(user['is_banned']).strip() != '1':
                return jsonify({'error': 'Sanção não encontrada.'}), 404
            existing = conn.execute(
                "SELECT id FROM moderation_sanctions WHERE "
                "CAST(username AS TEXT) = ? AND CAST(kind AS TEXT) = 'ban' "
                "AND CAST(status AS TEXT) = 'active' ORDER BY id DESC "
                "LIMIT 1", (username,)).fetchone()
            if existing:
                sanction_id = existing['id']
            else:
                sanction_id = conn.execute(
                    "INSERT INTO moderation_sanctions (username, kind, "
                    "reason, created_by, status, expires_at, created_at) "
                    "VALUES (?, 'ban', ?, 'painel', 'active', 0, ?)",
                    (username, _as_text(user['ban_reason']), now)).lastrowid
        sanction = conn.execute(
            "SELECT id, report_id FROM moderation_sanctions "
            "WHERE id = ? AND CAST(username AS TEXT) = ?",
            (sanction_id, username)).fetchone()
        if not sanction:
            return jsonify({'error': 'Sanção não encontrada.'}), 404
        existing = conn.execute(
            "SELECT id, status FROM moderation_appeals "
            "WHERE sanction_id = ?", (sanction_id,)).fetchone()
        if existing:
            return jsonify({'success': True, 'already_appealed': True,
                            'appeal_id': existing['id'],
                            'status': _as_text(existing['status'])})
        appeal_id = conn.execute(
            "INSERT INTO moderation_appeals (sanction_id, report_id, "
            "username, reason, status, created_at) "
            "VALUES (?, ?, ?, ?, 'pending', ?)",
            (sanction_id, sanction['report_id'], username, reason,
             now)).lastrowid
    return jsonify({'success': True, 'already_appealed': False,
                    'appeal_id': appeal_id, 'status': 'pending'}), 201
