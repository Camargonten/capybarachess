"""Meu xadrez (Beta 350 central, renomeada na 351): as funções do desenho.

Tudo aqui é leitura de dado real do jogador ou treino amistoso.
Nenhuma rota cria moeda, rating, missão ou selo: partida de treino
nasce `restored=1` (blindagem existente da liquidação), série contra
bot liquida igual à partida fora da série e série com amigo é
amistosa (`rated=0`, `restored=1`).
"""
import json
import logging
import os
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import chess
from flask import Blueprint, Response, jsonify, request, session

from core.bot_identity import classic_bot_identity
from core.constants import (
    BOT_SEAL_BY_NUMBER, CLASSIC_MODES, OFFICIAL_BOT_NAMES,
    OFFICIAL_BOT_RATINGS, TIME_CONTROLS, is_preset_time_control,
    parse_time_control,
)
from core.daily_missions import add_daily_progress, server_today
from core.db import begin_scoped_transaction, get_db, insert_game, release_request_db
from core.engine import EngineBusyError, categorize_time_control, get_bot_move_fide
from core.immersao import (
    FINAIS, FINAIS_POR_ID, IMMERSAO_DDL, METAS, METAS_POR_ID, REPERTORIO,
    REPERTORIO_POR_ID, VANTAGEM_PECAS, board_from_fen, build_pgn_export,
    calendar_grid, daily_puzzle_index, final_objective_met, handicap_fen,
    opening_info_for_moves, parse_pgn, repertoire_status, series_state,
    streak, validate_puzzle_solution, week_start,
)
from core.sanitize import as_text as _as_text, json_dict as _json_dict
from core.sanitize import safe_int as _safe_int
from core.security import rate_limit

immersao_bp = Blueprint('immersao', __name__)
logger = logging.getLogger('capybara_immersao')
SP = ZoneInfo('America/Sao_Paulo')
FINISHED = ('checkmate', 'stalemate', 'insufficient_material',
            'dead_position', 'seventy_five_moves', 'fivefold_repetition',
            'threefold_repetition', 'fifty_moves', 'draw_agreed', 'draw',
            'resigned', 'timeout', 'finished')
STUDY_THEMES = ('attack', 'defense', 'mate1', 'mate2', 'mate3', 'pawn',
                'knight', 'bishop', 'queen', 'king')
THEME_NAMES = {'attack': 'Ataque', 'defense': 'Defesa', 'mate1': 'Mate em 1',
               'mate2': 'Mate em 2', 'mate3': 'Mate em 3', 'pawn': 'Peões',
               'knight': 'Cavalos', 'bishop': 'Bispos', 'queen': 'Dama',
               'king': 'Rei'}

_opening_cache = {}
_tables_ready = False
_tables_lock = threading.Lock()
_puzzles_cache = None


def ensure_immersao_tables():
    """DDL idempotente das tabelas da central (uma vez por processo)."""
    global _tables_ready
    if _tables_ready:
        return
    with _tables_lock:
        if _tables_ready:
            return
        with get_db() as conn:
            for ddl in IMMERSAO_DDL:
                conn.execute(ddl)
        _tables_ready = True


@immersao_bp.before_request
def _ensure_tables():
    ensure_immersao_tables()


def _now():
    return datetime.now(timezone.utc)


def _now_iso():
    return _now().isoformat()


def _parse_ts(value):
    """Timestamp gravado (ISO nosso ou CURRENT_TIMESTAMP UTC) -> aware."""
    text = _as_text(value).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _sp_day(value):
    parsed = _parse_ts(value)
    return parsed.astimezone(SP).date() if parsed else None


def _user():
    return session.get('username') or ''


def _err(message, status=400):
    return jsonify({'error': message}), status


def _puzzles():
    global _puzzles_cache
    if _puzzles_cache is None:
        path = os.path.join(os.path.dirname(__file__), '..', 'static',
                            'capybara-puzzles.js')
        try:
            raw = open(path, encoding='utf-8').read().strip()
            _puzzles_cache = json.loads(
                raw.removeprefix('window.CAPYBARA_PUZZLES = ')
                .removesuffix(';'))
        except (OSError, ValueError) as exc:
            logger.warning('problemas de Estudos ilegíveis: %s', exc)
            return []
    return _puzzles_cache


def _history_list(raw):
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, TypeError):
        return []
    return data if isinstance(data, list) else []


def _own_games(conn, username, limit=2000, light=False):
    # light: sem history/fen (Hoje não precisa e o JSON pesa).
    cols = ("id, white_user, black_user, game_type, time_initial, "
            "time_increment, status, winner, bot_number, bot_rating, "
            "bot_seal, classic_mode, classic_bot_number, rated, "
            "restored, assisted, created_at, updated_at") if light else (
            "id, white_user, black_user, game_type, time_initial, "
            "time_increment, fen, history, status, winner, bot_number, "
            "bot_rating, bot_seal, classic_mode, classic_bot_number, "
            "rated, restored, assisted, created_at, updated_at")
    rows = conn.execute(
        f"SELECT {cols} FROM games "
        "WHERE CAST(white_user AS TEXT) = ? OR CAST(black_user AS TEXT) = ? "
        "ORDER BY CAST(created_at AS TEXT) DESC LIMIT ?",
        (username, username, int(limit))).fetchall()
    return [dict(r) for r in rows]


def _player_color(row, username):
    if _as_text(row.get('white_user')) == username:
        return 'white'
    if _as_text(row.get('black_user')) == username:
        return 'black'
    return None


def _result_for(row, username):
    color = _player_color(row, username)
    winner = _as_text(row.get('winner'))
    if winner == 'draw':
        return 'draw'
    if winner in ('white', 'black') and color:
        return 'win' if winner == color else 'loss'
    return None


def _opponent(row, username):
    """Identidade canônica do adversário: oficial e Bermuda 31-41 são
    o mesmo bot; amigo é o nick; Stockfish genérico é o nome gravado."""
    color = _player_color(row, username)
    other = _as_text(row.get('black_user') if color == 'white'
                     else row.get('white_user'))
    classic_number = _safe_int(row.get('classic_bot_number'), 0)
    bot_number = _safe_int(row.get('bot_number'), 0)
    # Identidade canônica (volta 1 da 350): o oficial 1-11 é o
    # clássico 31-41 em todo caminho (aba Bots, torneio, série).
    # Linha antiga da aba Bots gravou classic_bot_number igual ao
    # bot_number (1-13), igual à lenda de mesmo número do catálogo
    # Bermuda: selo/nome gravados desambiguam (oficial tem selo do
    # bot ou o nome oficial; lenda não tem selo e tem outro nome).
    if 31 <= classic_number <= 41:
        number = classic_number - 30
        return {'chave': f'oficial:{number}', 'tipo': 'bot',
                'nome': OFFICIAL_BOT_NAMES.get(number, other),
                'bot_number': number,
                'bot_rating': OFFICIAL_BOT_RATINGS.get(number, 500)}
    if other.startswith('Bot:'):
        _seal = _as_text(row.get('bot_seal'))
        _official_legacy = (
            1 <= bot_number <= 13
            and classic_number == bot_number
            and (_seal == BOT_SEAL_BY_NUMBER.get(bot_number, '')
                 and _seal != ''
                 or other[5:].strip()
                 == OFFICIAL_BOT_NAMES.get(bot_number)))
        if 1 <= bot_number <= 13 and (
                classic_number == 0
                or _official_legacy
                or (bot_number <= 11
                    and classic_number == bot_number + 30)):
            return {'chave': f'oficial:{bot_number}', 'tipo': 'bot',
                    'nome': OFFICIAL_BOT_NAMES.get(bot_number, other[5:]),
                    'bot_number': bot_number,
                    'bot_rating': OFFICIAL_BOT_RATINGS.get(bot_number, 500)}
        if classic_number > 0:
            name, _country = classic_bot_identity(classic_number)
            return {'chave': f'bermuda:{classic_number}', 'tipo': 'bot',
                    'nome': name, 'bot_number': 0}
        if bot_number > 700:
            name, _country = classic_bot_identity(bot_number)
            return {'chave': f'bermuda:{bot_number}', 'tipo': 'bot',
                    'nome': name, 'bot_number': bot_number}
        return {'chave': f'generico:{other[5:]}', 'tipo': 'bot',
                'nome': other[5:], 'bot_number': 0}
    return {'chave': f'amigo:{other}', 'tipo': 'amigo', 'nome': other,
            'bot_number': 0}


def _clean_finished(games, username):
    """Encerradas que contam para rivalidade/estatística: sem
    restaurada/assistida (treino não infla placar)."""
    out = []
    for row in games:
        if _as_text(row.get('status')) not in FINISHED:
            continue
        if _safe_int(row.get('restored'), 0) or _safe_int(row.get('assisted'), 0):
            continue
        if _result_for(row, username) is None:
            continue
        out.append(row)
    return out


def _rivalries(games, username):
    table = {}
    for row in _clean_finished(games, username):
        opp = _opponent(row, username)
        entry = table.setdefault(opp['chave'], {
            **opp, 'vitorias': 0, 'empates': 0, 'derrotas': 0,
            'ultima_vitoria': None, 'ultimo_jogo': None})
        result = _result_for(row, username)
        entry[{'win': 'vitorias', 'draw': 'empates',
               'loss': 'derrotas'}[result]] += 1
        day = _sp_day(row.get('created_at'))
        if day and (entry['ultimo_jogo'] is None
                    or day.isoformat() > entry['ultimo_jogo']):
            entry['ultimo_jogo'] = day.isoformat()
        if result == 'win' and day and (
                entry['ultima_vitoria'] is None
                or day.isoformat() > entry['ultima_vitoria']):
            entry['ultima_vitoria'] = day.isoformat()
    return sorted(table.values(),
                  key=lambda e: (-(e['vitorias'] + e['empates']
                                   + e['derrotas']), e['nome']))


def _recent_games(games, username, limit=15):
    out = []
    for row in games:
        if _as_text(row.get('status')) not in FINISHED:
            continue
        opp = _opponent(row, username)
        history = _history_list(row.get('history'))
        ucis = [str(h.get('uci', '')) for h in history
                if isinstance(h, dict)]
        opening = opening_info_for_moves(ucis[:40])['abertura']
        out.append({
            'game_id': _as_text(row.get('id')), 'adversario': opp['nome'],
            'resultado': _result_for(row, username),
            'cor': _player_color(row, username),
            'ritmo': categorize_time_control(
                _safe_int(row.get('time_initial'), 0),
                _safe_int(row.get('time_increment'), 0)),
            'fen_final': _as_text(row.get('fen')),
            'data': (_sp_day(row.get('created_at')) or server_today()).isoformat(),
            'abertura': opening['nome'] if opening else None,
            'treino': bool(_safe_int(row.get('restored'), 0)),
        })
        if len(out) >= limit:
            break
    return out


def _statistics(conn, games, username):
    clean = _clean_finished(games, username)
    by_color = {c: {'v': 0, 'e': 0, 'd': 0} for c in ('white', 'black')}
    by_mode = {}
    openings = {}
    for row in clean:
        result = _result_for(row, username)
        key = {'win': 'v', 'draw': 'e', 'loss': 'd'}[result]
        color = _player_color(row, username)
        if color in by_color:
            by_color[color][key] += 1
        mode = categorize_time_control(_safe_int(row.get('time_initial'), 0),
                                       _safe_int(row.get('time_increment'), 0))
        by_mode.setdefault(mode, {'v': 0, 'e': 0, 'd': 0})[key] += 1
    for row in clean[:150]:
        history = _history_list(row.get('history'))
        ucis = tuple(str(h.get('uci', '')) for h in history[:24]
                     if isinstance(h, dict))
        if ucis not in _opening_cache:
            if len(_opening_cache) > 500:
                _opening_cache.clear()
            _opening_cache[ucis] = opening_info_for_moves(
                list(ucis))['abertura']
        opening = _opening_cache[ucis]
        if not opening:
            continue
        entry = openings.setdefault(opening['nome'],
                                    {'nome': opening['nome'],
                                     'v': 0, 'e': 0, 'd': 0})
        entry[{'win': 'v', 'draw': 'e', 'loss': 'd'}[
            _result_for(row, username)]] += 1
    opening_list = sorted(
        openings.values(),
        key=lambda e: -(e['v'] + e['e'] + e['d']))[:6]
    precision_values = _precision_values(conn, username)
    return {
        'partidas': len(clean), 'por_cor': by_color, 'por_ritmo': by_mode,
        'aberturas': opening_list,
        'precisao_media': (round(sum(precision_values)
                                 / len(precision_values), 1)
                           if precision_values else None),
        'analises_contadas': len(precision_values),
        'amostra_pequena': len(clean) < 10,
    }


def _precision_values(conn, username, start_day=None, end_day=None):
    # Precisão das análises já calculadas das próprias partidas.
    # Com janela (relatório semanal), só análise criada dentro dela
    # conta: precisão antiga não vira dado da semana (volta 1).
    precision_values = []
    try:
        rows = conn.execute(
            "SELECT a.payload, a.created_at, g.white_user "
            "FROM game_analysis a "
            "JOIN games g ON CAST(g.id AS TEXT) = CAST(a.game_id AS TEXT) "
            "WHERE CAST(g.white_user AS TEXT) = ? "
            "OR CAST(g.black_user AS TEXT) = ? "
            "ORDER BY CAST(a.created_at AS TEXT) DESC LIMIT 500",
            (username, username)).fetchall()
        for r in rows:
            if start_day is not None:
                day = _sp_day(r['created_at'])
                if day is None or not start_day <= day <= end_day:
                    continue
            if len(precision_values) >= 50:
                break
            try:
                payload = json.loads(r['payload'])
                side = ('white' if _as_text(r['white_user']) == username
                        else 'black')
                value = (payload.get('accuracy') or {}).get(side)
                if isinstance(value, (int, float)):
                    precision_values.append(float(value))
            except (ValueError, TypeError, AttributeError):
                continue
    except Exception:
        precision_values = []
    return precision_values


def _rating_series(conn, username):
    # Registros mais RECENTES (volta 1): ASC LIMIT 3000 mostrava os
    # mais antigos da conta veterana e o "atual" ficava velho.
    rows = conn.execute(
        "SELECT kind, mode, new_rating, created_at FROM "
        "game_rating_results WHERE CAST(username AS TEXT) = ? "
        "ORDER BY CAST(created_at AS TEXT) DESC LIMIT 3000",
        (username,)).fetchall()
    rows = list(reversed(rows))
    series = {}
    for r in rows:
        kind = _as_text(r['kind'])
        mode = _as_text(r['mode'])
        if kind not in ('online', 'bermuda') or mode not in CLASSIC_MODES:
            continue
        day = _sp_day(r['created_at'])
        if not day:
            continue
        series.setdefault(f'{kind}:{mode}', []).append(
            {'dia': day.isoformat(),
             'rating': _safe_int(r['new_rating'], 0)})
    out = []
    labels = {'online': 'Online', 'bermuda': 'Bermuda'}
    modes = {'bullet': 'Bullet', 'blitz': 'Blitz', 'rapid': 'Rápidas'}
    for key in sorted(series):
        kind, mode = key.split(':')
        points = series[key]
        # Um ponto por dia (o último) e teto de 120 pontos no gráfico.
        by_day = {}
        for p in points:
            by_day[p['dia']] = p['rating']
        points = [{'dia': d, 'rating': by_day[d]} for d in sorted(by_day)]
        recorde = max(p['rating'] for p in points)
        atual = points[-1]['rating']
        if len(points) > 120:
            step = len(points) / 120
            sampled = [points[int(i * step)] for i in range(120)]
            # O último ponto do gráfico é o rating atual de verdade,
            # não o penúltimo da amostragem.
            sampled[-1] = points[-1]
            points = sampled
        out.append({'chave': key, 'rotulo': f'{labels[kind]} {modes[mode]}',
                    'pontos': points,
                    'recorde': recorde,
                    'atual': atual})
    return out


def _activity_counts(conn, games, username):
    counts = {}
    for row in games:
        day = _sp_day(row.get('created_at'))
        if day:
            counts[day] = counts.get(day, 0) + 1
    rows = conn.execute(
        "SELECT solved_at FROM study_solved "
        "WHERE CAST(username AS TEXT) = ? LIMIT 5000",
        (username,)).fetchall()
    for r in rows:
        day = _sp_day(r['solved_at'])
        if day:
            counts[day] = counts.get(day, 0) + 1
    return counts


def _goal_counts(conn, games, username, since_day):
    counts = {'partidas': 0, 'vitorias': 0, 'vitorias_pretas': 0,
              'problemas': 0, 'analises': 0}
    for row in _clean_finished(games, username):
        day = _sp_day(row.get('created_at'))
        if not day or day < since_day:
            continue
        counts['partidas'] += 1
        if _result_for(row, username) == 'win':
            counts['vitorias'] += 1
            if _player_color(row, username) == 'black':
                counts['vitorias_pretas'] += 1
    placeholders = ','.join('?' * len(STUDY_THEMES))
    rows = conn.execute(
        f"SELECT solved_at FROM study_solved "
        f"WHERE CAST(username AS TEXT) = ? "
        f"AND CAST(theme AS TEXT) IN ({placeholders}) LIMIT 5000",
        (username, *STUDY_THEMES)).fetchall()
    counts['problemas'] = sum(
        1 for r in rows
        if (_sp_day(r['solved_at']) or since_day) >= since_day
        and _sp_day(r['solved_at']) is not None)
    rows = conn.execute(
        "SELECT a.created_at FROM game_analysis a "
        "JOIN games g ON CAST(g.id AS TEXT) = CAST(a.game_id AS TEXT) "
        "WHERE CAST(g.white_user AS TEXT) = ? "
        "OR CAST(g.black_user AS TEXT) = ? LIMIT 1000",
        (username, username)).fetchall()
    counts['analises'] = sum(
        1 for r in rows
        if _sp_day(r['created_at']) is not None
        and _sp_day(r['created_at']) >= since_day)
    return counts


def _goal_payload(conn, games, username):
    today = server_today()
    monday = week_start(today)
    counts = _goal_counts(conn, games, username, monday)
    row = conn.execute(
        "SELECT goal_key, baseline FROM immersao_meta "
        "WHERE CAST(username AS TEXT) = ? AND CAST(semana AS TEXT) = ?",
        (username, monday.isoformat())).fetchone()
    current = None
    if row and _as_text(row['goal_key']) in METAS_POR_ID:
        meta = METAS_POR_ID[_as_text(row['goal_key'])]
        try:
            baseline = json.loads(row['baseline'] or '{}')
        except ValueError:
            baseline = {}
        base = _safe_int(baseline.get(meta['evento']), 0)
        progress = max(0, counts[meta['evento']] - base)
        current = {'id': meta['id'], 'nome': meta['nome'],
                   'alvo': meta['alvo'], 'progresso': min(progress,
                                                          meta['alvo']),
                   'cumprida': progress >= meta['alvo']}
    return {'semana': monday.isoformat(), 'atual': current,
            'opcoes': [{'id': m['id'], 'nome': m['nome'],
                        'alvo': m['alvo']} for m in METAS]}


def _weekly_report(conn, games, username, start_day, end_day):
    """Resumo do Camargo só com o que os dados mostram."""
    clean = [r for r in _clean_finished(games, username)
             if _sp_day(r.get('created_at')) is not None
             and start_day <= _sp_day(r.get('created_at')) <= end_day]
    wins = sum(1 for r in clean if _result_for(r, username) == 'win')
    draws = sum(1 for r in clean if _result_for(r, username) == 'draw')
    losses = len(clean) - wins - draws
    rows = conn.execute(
        "SELECT delta, created_at FROM game_rating_results "
        "WHERE CAST(username AS TEXT) = ? "
        "ORDER BY CAST(created_at AS TEXT) DESC LIMIT 3000",
        (username,)).fetchall()
    rating_delta = sum(_safe_int(r['delta'], 0) for r in rows
                       if _sp_day(r['created_at']) is not None
                       and start_day <= _sp_day(r['created_at']) <= end_day)
    # Tema mais fraco DA JANELA (volta 1): só problema resolvido
    # dentro dela conta; sem nenhum na janela, não inventa tema.
    theme_rows = conn.execute(
        "SELECT theme, solved_at FROM study_solved "
        "WHERE CAST(username AS TEXT) = ? "
        "ORDER BY CAST(solved_at AS TEXT) DESC LIMIT 5000",
        (username,)).fetchall()
    solved_by_theme = {}
    for r in theme_rows:
        day = _sp_day(r['solved_at'])
        if day is None or not start_day <= day <= end_day:
            continue
        theme = _as_text(r['theme'])
        if theme in STUDY_THEMES:
            solved_by_theme[theme] = solved_by_theme.get(theme, 0) + 1
    weakest = (min(STUDY_THEMES,
                   key=lambda t: solved_by_theme.get(t, 0))
               if solved_by_theme else None)
    precision = _precision_values(conn, username, start_day, end_day)
    return {
        'inicio': start_day.isoformat(), 'fim': end_day.isoformat(),
        'partidas': len(clean), 'vitorias': wins, 'empates': draws,
        'derrotas': losses, 'rating_delta': rating_delta,
        'precisao_media': (round(sum(precision) / len(precision), 1)
                           if precision else None),
        'tema_mais_fraco': ({'id': weakest,
                             'nome': THEME_NAMES[weakest],
                             'resolvidos': solved_by_theme.get(weakest, 0)}
                            if weakest else None),
    }


def _daily_payload(conn, username):
    today = server_today()
    puzzles = _puzzles()
    index = daily_puzzle_index(today, len(puzzles))
    puzzle = puzzles[index] if index >= 0 else None
    rows = conn.execute(
        "SELECT day, attempts FROM immersao_diario "
        "WHERE CAST(username AS TEXT) = ? ORDER BY CAST(day AS TEXT) DESC "
        "LIMIT 400", (username,)).fetchall()
    days = []
    today_attempts = None
    for r in rows:
        try:
            from datetime import date as _date
            days.append(_date.fromisoformat(_as_text(r['day'])))
        except ValueError:
            continue
        if _as_text(r['day']) == today.isoformat():
            today_attempts = _safe_int(r['attempts'], 1)
    return {
        'dia': today.isoformat(),
        'problema': ({'id': puzzle['id'], 'tema': puzzle['theme'],
                      'tema_nome': THEME_NAMES.get(puzzle['theme'],
                                                   puzzle['theme']),
                      'fen': puzzle['fen']} if puzzle else None),
        'resolvido_hoje': today_attempts is not None,
        'tentativas_hoje': today_attempts,
        'sequencia': streak(days, today),
    }


def _race_record(conn, username):
    row = conn.execute(
        "SELECT valor FROM immersao_recordes "
        "WHERE CAST(username AS TEXT) = ? AND CAST(chave AS TEXT) = 'corrida'",
        (username,)).fetchone()
    return _safe_int(row['valor'], 0) if row else 0


@immersao_bp.route('/imersao/hoje', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_hoje():
    username = _user()
    today = server_today()
    monday = week_start(today)
    with get_db() as conn:
        games = _own_games(conn, username, light=True)
        # Fecha o relatório da semana passada uma única vez (histórico).
        prev_monday = monday - timedelta(days=7)
        exists = conn.execute(
            "SELECT 1 FROM immersao_relatorios "
            "WHERE CAST(username AS TEXT) = ? AND CAST(semana AS TEXT) = ?",
            (username, prev_monday.isoformat())).fetchone()
        if not exists:
            report = _weekly_report(conn, games, username, prev_monday,
                                    prev_monday + timedelta(days=6))
            conn.execute(
                "INSERT OR IGNORE INTO immersao_relatorios "
                "(username, semana, payload, created_at) VALUES (?, ?, ?, ?)",
                (username, prev_monday.isoformat(), json.dumps(report),
                 _now_iso()))
        history_rows = conn.execute(
            "SELECT semana, payload FROM immersao_relatorios "
            "WHERE CAST(username AS TEXT) = ? "
            "ORDER BY CAST(semana AS TEXT) DESC LIMIT 8",
            (username,)).fetchall()
        history = []
        for r in history_rows:
            try:
                history.append({'semana': _as_text(r['semana']),
                                **json.loads(r['payload'])})
            except (ValueError, TypeError):
                continue
        counts = _activity_counts(conn, games, username)
        payload = {
            'diario': _daily_payload(conn, username),
            'calendario': {
                'grade': calendar_grid(counts, today),
                'sequencia_atividade': streak(list(counts), today),
                'dias_ativos': sum(1 for d in counts
                                   if d >= today - timedelta(days=118)),
            },
            'meta': _goal_payload(conn, games, username),
            'relatorio': _weekly_report(conn, games, username,
                                        today - timedelta(days=6), today),
            'historico_relatorios': history,
            'corrida_recorde': _race_record(conn, username),
        }
    return jsonify(payload)


@immersao_bp.route('/imersao/meu-jogo', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_meu_jogo():
    username = _user()
    with get_db() as conn:
        games = _own_games(conn, username)
        payload = {
            'rivalidades': _rivalries(games, username)[:12],
            'rating': _rating_series(conn, username),
            'estatisticas': _statistics(conn, games, username),
            'recentes': _recent_games(games, username),
        }
    return jsonify(payload)


@immersao_bp.route('/imersao/rivalidade', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_rivalidade():
    """Gancho p/ cartão do bot e perfil do amigo: ?chave=oficial:2
    ou ?chave=amigo:Nick."""
    username = _user()
    chave = (request.args.get('chave') or '').strip()[:80]
    if not chave:
        return _err('Informe o adversário.')
    with get_db() as conn:
        games = _own_games(conn, username)
    for entry in _rivalries(games, username):
        if entry['chave'] == chave:
            return jsonify({'rivalidade': entry})
    return jsonify({'rivalidade': None})


def _bots_payload():
    return [{'numero': n, 'nome': OFFICIAL_BOT_NAMES[n],
             'rating': OFFICIAL_BOT_RATINGS[n]} for n in sorted(OFFICIAL_BOT_NAMES)]


@immersao_bp.route('/imersao/treino', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_treino():
    username = _user()
    with get_db() as conn:
        games = _own_games(conn, username)
        done_rows = conn.execute(
            "SELECT chave FROM immersao_recordes "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(chave AS TEXT) LIKE 'final:%' AND valor > 0",
            (username,)).fetchall()
        done = {_as_text(r['chave'])[6:] for r in done_rows}
        sessions = _sessions_payload(conn, username, kind='repertorio')
        payload = {
            'finais': [{**{k: f[k] for k in
                           ('id', 'nome', 'cor', 'fen', 'objetivo',
                            'bot_rating', 'dica')},
                        'feito': f['id'] in done} for f in FINAIS],
            'repertorio': [{'id': r['id'], 'nome': r['nome'],
                            'cor': r['cor'], 'plano': r['plano']}
                           for r in REPERTORIO],
            'sessoes_repertorio': sessions,
            'corrida_recorde': _race_record(conn, username),
            'recentes': _recent_games(games, username, limit=10),
            'bots': _bots_payload(),
        }
    return jsonify(payload)


@immersao_bp.route('/imersao/diario/resolver', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def immersao_diario_resolver():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    today = server_today()
    puzzles = _puzzles()
    index = daily_puzzle_index(today, len(puzzles))
    if index < 0:
        return _err('Problema do dia indisponível agora.', 503)
    puzzle = puzzles[index]
    if not validate_puzzle_solution(puzzle, data.get('moves')):
        return _err('Essa sequência não resolve o problema de hoje.')
    attempts = data.get('attempts')
    attempts = attempts if isinstance(attempts, int) \
        and not isinstance(attempts, bool) else 1
    attempts = max(1, min(99, attempts))
    with get_db() as conn:
        inserted = conn.execute(
            "INSERT OR IGNORE INTO immersao_diario "
            "(username, day, puzzle_id, attempts, solved_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, today.isoformat(), puzzle['id'], attempts,
             _now_iso()))
        if inserted.rowcount == 1:
            # Beta 352: missao do dia do problema do dia (1x/dia).
            add_daily_progress(conn, username, {'daily_puzzle': 1})
        payload = _daily_payload(conn, username)
    return jsonify({'success': True, 'diario': payload})


@immersao_bp.route('/imersao/corrida/recorde', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_corrida_recorde():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    solved = data.get('solved')
    if isinstance(solved, bool) or not isinstance(solved, int) \
            or not 0 <= solved <= 60:
        # Teto plausível: 3 minutos, no mínimo ~3 s por problema.
        return _err('Resultado da corrida inválido.')
    with get_db() as conn:
        current = _race_record(conn, username)
        best = max(current, solved)
        conn.execute(
            "INSERT INTO immersao_recordes (username, chave, valor, "
            "atualizado_em) VALUES (?, 'corrida', ?, ?) "
            "ON CONFLICT(username, chave) DO UPDATE SET "
            "valor = excluded.valor, atualizado_em = excluded.atualizado_em",
            (username, best, _now_iso()))
        if solved >= 3:
            # Beta 352: missao do dia da corrida (so corrida de
            # verdade, 3+ problemas, sem farm de abrir e fechar).
            add_daily_progress(conn, username, {'race_runs': 1})
    return jsonify({'success': True, 'recorde': best,
                    'novo_recorde': solved > current})


@immersao_bp.route('/imersao/meta', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_meta():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    goal_key = data.get('goal_key')
    if goal_key not in METAS_POR_ID:
        return _err('Meta inválida.')
    today = server_today()
    monday = week_start(today)
    with get_db() as conn:
        games = _own_games(conn, username)
        counts = _goal_counts(conn, games, username, monday)
        # Trocar de meta zera o progresso da nova: baseline = agora.
        conn.execute(
            "INSERT INTO immersao_meta (username, semana, goal_key, "
            "baseline, chosen_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(username, semana) DO UPDATE SET "
            "goal_key = excluded.goal_key, baseline = excluded.baseline, "
            "chosen_at = excluded.chosen_at",
            (username, monday.isoformat(), goal_key, json.dumps(counts),
             _now_iso()))
        payload = _goal_payload(conn, games, username)
    return jsonify({'success': True, 'meta': payload})


@immersao_bp.route('/imersao/quiz/<game_id>', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60)
def immersao_quiz(game_id):
    """Onde eu errei: até 3 momentos críticos da análise já calculada.
    Sem análise, devolve precisa_analise (a tela dispara a análise
    existente e chama de novo). Só partida encerrada do próprio."""
    username = _user()
    with get_db() as conn:
        row = conn.execute(
            "SELECT white_user, black_user, history, status FROM games "
            "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row or username not in (_as_text(row['white_user']),
                                       _as_text(row['black_user'])):
            return _err('Partida não encontrada.', 404)
        if _as_text(row['status']) not in FINISHED:
            return _err('A partida ainda está em andamento.', 409)
        analysis_row = conn.execute(
            "SELECT payload FROM game_analysis "
            "WHERE CAST(game_id AS TEXT) = ?", (game_id,)).fetchone()
    if not analysis_row:
        return jsonify({'precisa_analise': True, 'momentos': []})
    try:
        payload = json.loads(analysis_row['payload'])
    except (ValueError, TypeError):
        return jsonify({'precisa_analise': True, 'momentos': []})
    player_color = 'white' if _as_text(row['white_user']) == username \
        else 'black'
    history = _history_list(row['history'])
    ucis = [str(h.get('uci', '')) for h in history if isinstance(h, dict)]
    board = chess.Board()
    fens_before = []
    for uci in ucis:
        fens_before.append(board.fen())
        try:
            board.push(chess.Move.from_uci(uci))
        except (ValueError, AssertionError):
            break
    grave = {'erro', 'gafe', 'capivara'}
    moments = []
    for move in payload.get('moves') or []:
        if not isinstance(move, dict):
            continue
        if move.get('color') != player_color \
                or move.get('category') not in grave:
            continue
        ply = _safe_int(move.get('ply'), 0)
        if not 1 <= ply <= len(fens_before):
            continue
        loss = 0.0
        try:
            loss = float(move.get('expected_best') or 0) \
                - float(move.get('expected_played') or 0)
        except (TypeError, ValueError):
            loss = 0.0
        positions = payload.get('positions') or []
        best_uci = None
        if ply - 1 < len(positions) and isinstance(positions[ply - 1], dict):
            best_uci = positions[ply - 1].get('best_uci')
        moments.append({
            'ply': ply, 'fen': fens_before[ply - 1],
            'jogou_san': move.get('san'), 'melhor_san': move.get('best_san'),
            'melhor_uci': best_uci, 'categoria': move.get('category'),
            'perda': round(loss, 1), 'cor': player_color,
        })
    moments.sort(key=lambda m: -m['perda'])
    moments = sorted(moments[:3], key=lambda m: m['ply'])
    return jsonify({'precisa_analise': False, 'momentos': moments,
                    'partida_limpa': not moments})


@immersao_bp.route('/imersao/abertura', methods=['POST'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_abertura():
    """Gancho p/ faixa da partida e replay: {moves:[uci]} ou {game_id}."""
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    moves = data.get('moves')
    if not isinstance(moves, list):
        game_id = data.get('game_id')
        if not isinstance(game_id, str) or not game_id:
            return _err('Informe os lances ou a partida.')
        with get_db() as conn:
            row = conn.execute(
                "SELECT white_user, black_user, history FROM games "
                "WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not row or username not in (_as_text(row['white_user']),
                                       _as_text(row['black_user'])):
            return _err('Partida não encontrada.', 404)
        moves = [str(h.get('uci', '')) for h in _history_list(row['history'])
                 if isinstance(h, dict)]
    moves = [str(m)[:5] for m in moves[:80] if isinstance(m, str)]
    return jsonify(opening_info_for_moves(moves))


# ------------------------------------------------------- criar partidas
class _EngineBusy(Exception):
    pass


def _bot_first_move(board, bot_rating):
    """Lance do bot validado, sem o sono artificial de 4 s (treino e
    correspondência não têm relógio do bot para proteger)."""
    import random as _random
    try:
        uci, _ms = get_bot_move_fide(board, bot_rating,
                                     remaining_time=None,
                                     raise_on_busy=True,
                                     min_think_seconds=0)
    except EngineBusyError:
        raise _EngineBusy() from None
    except RuntimeError:
        if bot_rating >= 1320:
            raise _EngineBusy() from None
        uci = _random.choice(list(board.legal_moves)).uci()
    if not uci:
        raise _EngineBusy()
    move = chess.Move.from_uci(str(uci).strip().lower())
    if not board.is_legal(move):
        raise _EngineBusy()
    return move


def _active_limit_error(conn, username):
    row = conn.execute(
        "SELECT COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'active' "
        "THEN 1 ELSE 0 END), 0) AS active_n, "
        "COALESCE(SUM(CASE WHEN CAST(status AS TEXT) = 'waiting' "
        "THEN 1 ELSE 0 END), 0) AS waiting_n FROM games "
        "WHERE CAST(white_user AS TEXT) = ? "
        "OR CAST(black_user AS TEXT) = ? "
        "OR CAST(creator_user AS TEXT) = ?",
        (username, username, username)).fetchone()
    if _safe_int(row['active_n'], 0) >= 3:
        return 'Conclua uma das suas partidas ativas antes de criar outra.'
    if _safe_int(row['active_n'], 0) + _safe_int(row['waiting_n'], 0) >= 10:
        return 'Você já tem desafios aguardando demais.'
    return None


def _create_bot_game(username, *, fen, player_color, bot_name, bot_rating,
                     time_control='180,2', restored=1, rated=0,
                     bot_number=0, seal='', classic_mode='',
                     classic_bot_number=0,
                     treino_kind=None, treino_meta=None):
    """Partida contra bot a partir de qualquer posição. Treino nasce
    restored=1: sem rating, moeda, missão nem selo (blindagem que a
    liquidação já respeita)."""
    board = chess.Board(fen)
    initial, increment = parse_time_control(time_control)
    history = []
    white_time = black_time = float(initial)
    bot_color = 'black' if player_color == 'white' else 'white'
    if (board.turn == chess.WHITE) == (bot_color == 'white'):
        started = time.time()
        move = _bot_first_move(board, bot_rating)
        history.append({'uci': move.uci(), 'san': board.san(move),
                        'turn': 'w' if board.turn == chess.WHITE else 'b'})
        board.push(move)
        elapsed = min(float(initial), time.time() - started)
        if bot_color == 'white':
            white_time = max(1.0, float(initial) - elapsed)
        else:
            black_time = max(1.0, float(initial) - elapsed)
        history[-1].update({'white_time': round(white_time, 1),
                            'black_time': round(black_time, 1)})
    game_id = secrets.token_urlsafe(18)
    white_user = username if player_color == 'white' else f'Bot: {bot_name}'
    black_user = f'Bot: {bot_name}' if player_color == 'white' else username
    with get_db() as conn:
        begin_scoped_transaction(conn, f'user-games:{username}')
        limit_error = _active_limit_error(conn, username)
        if limit_error:
            return None, limit_error
        insert_game(conn, game_id=game_id, white_user=white_user,
                    black_user=black_user, creator_user=username,
                    creator_color=player_color, game_type='bot',
                    time_initial=initial, time_increment=increment,
                    white_time=white_time, black_time=black_time,
                    last_move_time=time.time(), fen=board.fen(),
                    history=json.dumps(history),
                    turn='w' if board.turn == chess.WHITE else 'b',
                    status='active', bot_number=bot_number,
                    bot_rating=bot_rating, bot_seal=seal,
                    classic_mode=classic_mode,
                    classic_bot_number=classic_bot_number, rated=rated,
                    restored=restored)
        if treino_kind:
            conn.execute(
                "INSERT OR IGNORE INTO immersao_treinos "
                "(game_id, username, kind, meta, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (game_id, username, treino_kind,
                 json.dumps(treino_meta or {}), _now_iso()))
    return {'game_id': game_id, 'fen': board.fen(), 'history': history,
            'player_color': player_color, 'treino': bool(restored)}, None


def _create_friend_waiting(username, *, fen, creator_color, time_control,
                           treino_kind, treino_meta):
    """Desafio amistoso por link a partir de posição/vantagem: o amigo
    entra pelo fluxo de join que já existe. Amistoso sempre."""
    board = chess.Board(fen)
    initial, increment = parse_time_control(time_control)
    game_id = secrets.token_urlsafe(18)
    with get_db() as conn:
        begin_scoped_transaction(conn, f'user-games:{username}')
        limit_error = _active_limit_error(conn, username)
        if limit_error:
            return None, limit_error
        insert_game(conn, game_id=game_id, white_user=None, black_user=None,
                    creator_user=username, creator_color=creator_color,
                    game_type='pvp', time_initial=initial,
                    time_increment=increment, white_time=float(initial),
                    black_time=float(initial), last_move_time=None,
                    fen=board.fen(), history='[]',
                    turn='w' if board.turn == chess.WHITE else 'b',
                    status='waiting', rated=0, restored=1)
        conn.execute(
            "INSERT OR IGNORE INTO immersao_treinos "
            "(game_id, username, kind, meta, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (game_id, username, treino_kind,
             json.dumps(treino_meta or {}), _now_iso()))
    return {'game_id': game_id, 'join_path': f'/?join={game_id}',
            'treino': True}, None


def _valid_bot_rating(value, default=1500):
    if isinstance(value, bool) or not isinstance(value, int):
        return default
    return value if 200 <= value <= 3000 else None


def _valid_time_control(value):
    value = value if isinstance(value, str) else '180,2'
    return value if is_preset_time_control(value) else None


@immersao_bp.route('/imersao/posicao', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_posicao():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    try:
        board = board_from_fen(data.get('fen'))
    except ValueError as exc:
        return _err(str(exc))
    color = data.get('color') if data.get('color') in ('white', 'black') \
        else ('white' if board.turn == chess.WHITE else 'black')
    time_control = _valid_time_control(data.get('time_control'))
    if not time_control:
        return _err('Ritmo inválido.')
    # Anti-oráculo: posição igual/vizinha de partida ativa que vale
    # algo não vira treino contra o bot.
    from blueprints.game import _near_active_valuable
    with get_db() as conn:
        if _near_active_valuable(conn, board):
            return _err('Essa posição está numa partida ativa que vale '
                        'rating ou título. Termine ela primeiro.', 409)
    release_request_db()
    meta = {'start_fen': board.fen()}
    try:
        if data.get('modo') == 'amigo':
            payload, error = _create_friend_waiting(
                username, fen=board.fen(), creator_color=color,
                time_control=time_control, treino_kind='posicao',
                treino_meta=meta)
        else:
            rating = _valid_bot_rating(data.get('bot_rating'))
            if rating is None:
                return _err('Força do bot entre 200 e 3000.')
            payload, error = _create_bot_game(
                username, fen=board.fen(), player_color=color,
                bot_name=f'Treino {rating}', bot_rating=rating,
                time_control=time_control, treino_kind='posicao',
                treino_meta=meta)
    except _EngineBusy:
        return _err('O motor está ocupado agora. Tente de novo.', 503)
    if error:
        return _err(error, 409)
    return jsonify({'success': True, **payload})


@immersao_bp.route('/imersao/vantagem', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_vantagem():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    piece = data.get('piece')
    if piece not in VANTAGEM_PECAS:
        return _err('Escolha a peça da vantagem.')
    color = data.get('color') if data.get('color') in ('white', 'black') \
        else 'white'
    giver = color if data.get('sem_peca') == 'voce' else (
        'black' if color == 'white' else 'white')
    fen = handicap_fen(piece, giver)
    time_control = _valid_time_control(data.get('time_control'))
    if not time_control:
        return _err('Ritmo inválido.')
    meta = {'start_fen': fen, 'piece': piece, 'sem_peca': giver,
            'rotulo': VANTAGEM_PECAS[piece]['nome']}
    try:
        if data.get('alvo') == 'amigo':
            payload, error = _create_friend_waiting(
                username, fen=fen, creator_color=color,
                time_control=time_control, treino_kind='vantagem',
                treino_meta=meta)
        else:
            rating = _valid_bot_rating(data.get('bot_rating'))
            if rating is None:
                return _err('Força do bot entre 200 e 3000.')
            payload, error = _create_bot_game(
                username, fen=fen, player_color=color,
                bot_name=f'Treino {rating}', bot_rating=rating,
                time_control=time_control, treino_kind='vantagem',
                treino_meta=meta)
    except _EngineBusy:
        return _err('O motor está ocupado agora. Tente de novo.', 503)
    if error:
        return _err(error, 409)
    return jsonify({'success': True, 'com_vantagem': True, **payload})


@immersao_bp.route('/imersao/final/<final_id>/comecar', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_final_comecar(final_id):
    username = _user()
    final = FINAIS_POR_ID.get(final_id)
    if not final:
        return _err('Cenário não encontrado.', 404)
    try:
        payload, error = _create_bot_game(
            username, fen=final['fen'], player_color=final['cor'],
            bot_name=f"Final {final['bot_rating']}",
            bot_rating=final['bot_rating'], treino_kind='final',
            treino_meta={'final_id': final_id, 'start_fen': final['fen']})
    except _EngineBusy:
        return _err('O motor está ocupado agora. Tente de novo.', 503)
    if error:
        return _err(error, 409)
    return jsonify({'success': True, 'final': final['nome'],
                    'objetivo': final['objetivo'], **payload})


@immersao_bp.route('/imersao/final/conferir', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def immersao_final_conferir():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    game_id = data.get('game_id')
    if not isinstance(game_id, str) or not game_id:
        return _err('Informe a partida do cenário.')
    with get_db() as conn:
        treino = conn.execute(
            "SELECT kind, meta FROM immersao_treinos "
            "WHERE CAST(game_id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ?", (game_id, username)).fetchone()
        game = conn.execute(
            "SELECT white_user, black_user, status, winner, assisted "
            "FROM games WHERE CAST(id AS TEXT) = ?", (game_id,)).fetchone()
        if not treino or _as_text(treino['kind']) != 'final' or not game:
            return _err('Partida de cenário não encontrada.', 404)
        if _as_text(game['status']) not in FINISHED:
            return jsonify({'encerrada': False})
        try:
            final_id = json.loads(treino['meta'] or '{}').get('final_id')
        except ValueError:
            final_id = None
        final = FINAIS_POR_ID.get(final_id)
        if not final:
            return _err('Cenário não encontrado.', 404)
        result = _result_for(dict(game), username)
        # Com dica do motor o cenário não conta como cumprido.
        met = final_objective_met(final['objetivo'], result or '') \
            and not _safe_int(game['assisted'], 0)
        if met:
            conn.execute(
                "INSERT INTO immersao_recordes (username, chave, valor, "
                "atualizado_em) VALUES (?, ?, 1, ?) "
                "ON CONFLICT(username, chave) DO UPDATE SET valor = 1, "
                "atualizado_em = excluded.atualizado_em",
                (username, f'final:{final_id}', _now_iso()))
    return jsonify({'encerrada': True, 'resultado': result,
                    'objetivo_cumprido': met, 'final': final['nome']})


# --------------------------------------------------------------- sessões
def _session_payload(row):
    try:
        meta = json.loads(row['meta'] or '{}')
    except (ValueError, TypeError):
        meta = {}
    history = _history_list(row['history'])
    board_turn = None
    try:
        board_turn = 'white' if chess.Board(row['fen']).turn \
            == chess.WHITE else 'black'
    except (ValueError, AssertionError):
        pass
    return {'id': _as_text(row['id']), 'kind': _as_text(row['kind']),
            'fen': _as_text(row['fen']), 'history': history, 'meta': meta,
            'status': _as_text(row['status']),
            'result': _as_text(row['result']) or None,
            'sua_vez': board_turn == meta.get('cor')
            and _as_text(row['status']) == 'active',
            'expires_at': _as_text(row['expires_at']),
            'updated_at': _as_text(row['updated_at'])}


def _expire_sessions(conn, username):
    now = _now_iso()
    conn.execute(
        "UPDATE immersao_sessoes SET status = 'expired' "
        "WHERE CAST(username AS TEXT) = ? "
        "AND CAST(status AS TEXT) = 'active' "
        "AND CAST(expires_at AS TEXT) < ?", (username, now))


def _sessions_payload(conn, username, kind=None):
    _expire_sessions(conn, username)
    sql = ("SELECT * FROM immersao_sessoes "
           "WHERE CAST(username AS TEXT) = ? "
           "AND CAST(status AS TEXT) = 'active'")
    params = [username]
    if kind:
        sql += " AND CAST(kind AS TEXT) = ?"
        params.append(kind)
    sql += " ORDER BY CAST(updated_at AS TEXT) DESC LIMIT 5"
    return [_session_payload(dict(r))
            for r in conn.execute(sql, params).fetchall()]


def _session_end(board, player_color):
    """(status, result) se a posição encerrou, senão (None, None)."""
    if board.is_checkmate():
        winner = 'black' if board.turn == chess.WHITE else 'white'
        return 'finished', 'win' if winner == player_color else 'loss'
    if board.is_game_over(claim_draw=True):
        return 'finished', 'draw'
    return None, None


@immersao_bp.route('/imersao/repertorio/comecar', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_repertorio_comecar():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    line = REPERTORIO_POR_ID.get(data.get('line_id'))
    if not line:
        return _err('Linha não encontrada.', 404)
    rating = _valid_bot_rating(data.get('bot_rating'), default=1500)
    if rating is None:
        return _err('Força do bot entre 200 e 3000.')
    board = chess.Board()
    history = []
    # Jogador de pretas: o bot abre seguindo a linha.
    if line['cor'] == 'black' and line['linha']:
        move = chess.Move.from_uci(line['linha'][0])
        history.append({'uci': move.uci(), 'san': board.san(move),
                        'turn': 'w'})
        board.push(move)
    session_id = secrets.token_urlsafe(18)
    meta = {'line_id': line['id'], 'nome': line['nome'],
            'plano': line['plano'], 'cor': line['cor'],
            'bot_rating': rating, 'desviou_no_lance': None}
    now = _now()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO immersao_sessoes (id, username, kind, fen, "
            "history, meta, status, created_at, updated_at, expires_at) "
            "VALUES (?, ?, 'repertorio', ?, ?, ?, 'active', ?, ?, ?)",
            (session_id, username, board.fen(), json.dumps(history),
             json.dumps(meta), now.isoformat(), now.isoformat(),
             (now + timedelta(days=30)).isoformat()))
        row = conn.execute("SELECT * FROM immersao_sessoes "
                           "WHERE CAST(id AS TEXT) = ?",
                           (session_id,)).fetchone()
    return jsonify({'success': True, 'sessao': _session_payload(dict(row))})


@immersao_bp.route('/imersao/correspondencia/comecar', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def immersao_correspondencia_comecar():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    bot_number = data.get('bot_number')
    if isinstance(bot_number, bool) or not isinstance(bot_number, int) \
            or bot_number not in OFFICIAL_BOT_NAMES:
        return _err('Escolha um bot oficial.')
    color = data.get('color') if data.get('color') in ('white', 'black') \
        else 'white'
    with get_db() as conn:
        _expire_sessions(conn, username)
        active = conn.execute(
            "SELECT id FROM immersao_sessoes "
            "WHERE CAST(username AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = 'correspondencia' "
            "AND CAST(status AS TEXT) = 'active'",
            (username,)).fetchone()
    if active:
        return _err('Você já tem uma partida sem relógio ativa. '
                    'Termine ou desista dela primeiro.', 409)
    release_request_db()
    board = chess.Board()
    history = []
    rating = OFFICIAL_BOT_RATINGS[bot_number]
    if color == 'black':
        try:
            move = _bot_first_move(board, rating)
        except _EngineBusy:
            return _err('O motor está ocupado agora. Tente de novo.', 503)
        history.append({'uci': move.uci(), 'san': board.san(move),
                        'turn': 'w'})
        board.push(move)
    session_id = secrets.token_urlsafe(18)
    meta = {'bot_number': bot_number,
            'bot_nome': OFFICIAL_BOT_NAMES[bot_number],
            'bot_rating': rating, 'cor': color}
    now = _now()
    try:
        with get_db() as conn:
            conn.execute(
                "INSERT INTO immersao_sessoes (id, username, kind, fen, "
                "history, meta, status, created_at, updated_at, "
                "expires_at) VALUES (?, ?, 'correspondencia', ?, ?, ?, "
                "'active', ?, ?, ?)",
                (session_id, username, board.fen(), json.dumps(history),
                 json.dumps(meta), now.isoformat(), now.isoformat(),
                 (now + timedelta(days=14)).isoformat()))
            row = conn.execute("SELECT * FROM immersao_sessoes "
                               "WHERE CAST(id AS TEXT) = ?",
                               (session_id,)).fetchone()
    except Exception as exc:
        if 'unique' in str(exc).lower() or 'duplicate' in str(exc).lower():
            return _err('Você já tem uma partida sem relógio ativa.', 409)
        raise
    return jsonify({'success': True, 'sessao': _session_payload(dict(row))})


@immersao_bp.route('/imersao/sessao/<session_id>/lance', methods=['POST'])
@rate_limit(max_requests=30, window_seconds=60)
def immersao_sessao_lance(session_id):
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    uci = str(data.get('uci') or '').strip().lower()
    with get_db() as conn:
        _expire_sessions(conn, username)
        row = conn.execute(
            "SELECT * FROM immersao_sessoes WHERE CAST(id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ?",
            (session_id, username)).fetchone()
    if not row:
        return _err('Sessão não encontrada.', 404)
    row = dict(row)
    if _as_text(row['status']) != 'active':
        return _err('Essa sessão já terminou.', 409)
    meta = json.loads(row['meta'] or '{}')
    player_color = meta.get('cor', 'white')
    board = chess.Board(row['fen'])
    if (board.turn == chess.WHITE) != (player_color == 'white'):
        return _err('Não é a sua vez.', 409)
    try:
        move = chess.Move.from_uci(uci)
    except (ValueError, AssertionError):
        return _err('Lance inválido.')
    if not board.is_legal(move):
        return _err('Lance ilegal nessa posição.')
    history = _history_list(row['history'])
    history.append({'uci': move.uci(), 'san': board.san(move),
                    'turn': 'w' if board.turn == chess.WHITE else 'b'})
    board.push(move)
    status, result = _session_end(board, player_color)
    bot_move = None
    if status is None:
        # Bot responde: linha do repertório enquanto o jogador seguir,
        # senão motor na força declarada.
        line_move = None
        if _as_text(row['kind']) == 'repertorio':
            line = REPERTORIO_POR_ID.get(meta.get('line_id'))
            if line:
                info = repertoire_status(
                    line['linha'], [h['uci'] for h in history],
                    player_color)
                meta['desviou_no_lance'] = info['desviou_no_lance']
                line_move = info['proximo_lance_bot']
        if line_move:
            bot_move = chess.Move.from_uci(line_move)
            if not board.is_legal(bot_move):
                bot_move = None
        if bot_move is None:
            release_request_db()
            try:
                bot_move = _bot_first_move(
                    board, _safe_int(meta.get('bot_rating'), 1500))
            except _EngineBusy:
                return _err('O motor está ocupado agora. Seu lance não '
                            'foi gravado; tente de novo.', 503)
        history.append({'uci': bot_move.uci(), 'san': board.san(bot_move),
                        'turn': 'w' if board.turn == chess.WHITE else 'b'})
        board.push(bot_move)
        status, result = _session_end(board, player_color)
    now = _now()
    days = 14 if _as_text(row['kind']) == 'correspondencia' else 30
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE immersao_sessoes SET fen = ?, history = ?, meta = ?, "
            "status = ?, result = ?, updated_at = ?, expires_at = ? "
            "WHERE CAST(id AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active' "
            "AND CAST(updated_at AS TEXT) = ?",
            (board.fen(), json.dumps(history), json.dumps(meta),
             status or 'active', result, now.isoformat(),
             (now + timedelta(days=days)).isoformat(), session_id,
             _as_text(row['updated_at'])))
        if updated.rowcount < 1:
            return _err('A sessão mudou em outro aparelho. Recarregue.', 409)
        fresh = conn.execute("SELECT * FROM immersao_sessoes "
                             "WHERE CAST(id AS TEXT) = ?",
                             (session_id,)).fetchone()
    return jsonify({'success': True,
                    'sessao': _session_payload(dict(fresh))})


@immersao_bp.route('/imersao/sessao/<session_id>/desistir',
                   methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_sessao_desistir(session_id):
    username = _user()
    with get_db() as conn:
        updated = conn.execute(
            "UPDATE immersao_sessoes SET status = 'finished', "
            "result = 'loss', updated_at = ? "
            "WHERE CAST(id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active'",
            (_now_iso(), session_id, username))
        if updated.rowcount < 1:
            return _err('Sessão ativa não encontrada.', 404)
    return jsonify({'success': True})


@immersao_bp.route('/imersao/sessao/<session_id>/empate', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_sessao_empate(session_id):
    """Proposta de empate ao bot da sessão: aceita se não estiver
    ganhando material de verdade."""
    username = _user()
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM immersao_sessoes WHERE CAST(id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active'",
            (session_id, username)).fetchone()
    if not row:
        return _err('Sessão ativa não encontrada.', 404)
    meta = json.loads(row['meta'] or '{}')
    board = chess.Board(row['fen'])
    values = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3,
              chess.ROOK: 5, chess.QUEEN: 9}
    material = sum(values.get(p.piece_type, 0)
                   * (1 if p.color == chess.WHITE else -1)
                   for p in board.piece_map().values())
    player_material = material if meta.get('cor') == 'white' else -material
    if player_material < -2:
        return jsonify({'success': True, 'aceito': False})
    with get_db() as conn:
        conn.execute(
            "UPDATE immersao_sessoes SET status = 'finished', "
            "result = 'draw', updated_at = ? "
            "WHERE CAST(id AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active'",
            (_now_iso(), session_id))
    return jsonify({'success': True, 'aceito': True})


# ----------------------------------------------------------------- série
def _series_payload(conn, row, username):
    row = dict(row)
    partidas = conn.execute(
        "SELECT p.game_id, p.ordem, g.white_user, g.black_user, "
        "g.status, g.winner FROM immersao_serie_partidas p "
        "JOIN games g ON CAST(g.id AS TEXT) = CAST(p.game_id AS TEXT) "
        "WHERE CAST(p.serie_id AS TEXT) = ? ORDER BY p.ordem",
        (_as_text(row['id']),)).fetchall()
    criador = _as_text(row['criador'])
    if _as_text(row['oponente_tipo']) == 'bot':
        number = _safe_int(row['oponente'], 0)
        oponente_label = OFFICIAL_BOT_NAMES.get(number, 'Bot')
        oponente_id = f'Bot: {oponente_label}'
    else:
        oponente_label = _as_text(row['oponente'])
        oponente_id = oponente_label
    results = []
    active_game = waiting_game = None
    played = 0
    for p in partidas:
        status = _as_text(p['status'])
        if status == 'active':
            active_game = _as_text(p['game_id'])
        elif status == 'waiting':
            waiting_game = _as_text(p['game_id'])
        elif status in FINISHED:
            played += 1
            winner = _as_text(p['winner'])
            if winner == 'white':
                results.append(_as_text(p['white_user']))
            elif winner == 'black':
                results.append(_as_text(p['black_user']))
            else:
                results.append(None)
    state = series_state(results, criador, oponente_id,
                         _safe_int(row['alvo'], 2))
    status = _as_text(row['status'])
    if status == 'active' and state['encerrada'] and not active_game:
        status = 'finished'
        conn.execute(
            "UPDATE immersao_serie SET status = 'finished', "
            "vencedor = ?, updated_at = ? WHERE CAST(id AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active'",
            (state['campeao'], _now_iso(), _as_text(row['id'])))
    return {
        'id': _as_text(row['id']), 'tipo': _as_text(row['oponente_tipo']),
        'criador': criador, 'oponente': oponente_label,
        'oponente_numero': _safe_int(row['oponente'], 0)
        if _as_text(row['oponente_tipo']) == 'bot' else None,
        'bot_rating': _safe_int(row['bot_rating'], 0),
        'alvo': _safe_int(row['alvo'], 2),
        'melhor_de': _safe_int(row['alvo'], 2) * 2 - 1,
        'time_control': _as_text(row['time_control']),
        'status': status, 'vencedor': state['campeao']
        or (_as_text(row['vencedor']) or None),
        'placar_criador': state['vitorias_a'],
        'placar_oponente': state['vitorias_b'],
        'partidas_jogadas': played, 'teto_partidas': state['teto'],
        'proxima_cor_criador': 'white' if played % 2 == 0 else 'black',
        'partida_ativa': active_game, 'partida_aguardando': waiting_game,
        'sou_criador': username == criador,
        'expires_at': _as_text(row['expires_at']),
    }


def _expire_series(conn, username):
    rows = conn.execute(
        "SELECT id FROM immersao_serie "
        "WHERE CAST(status AS TEXT) IN ('pending', 'active') "
        "AND CAST(expires_at AS TEXT) < ? "
        "AND (CAST(criador AS TEXT) = ? OR CAST(oponente AS TEXT) = ?)",
        (_now_iso(), username, username)).fetchall()
    for r in rows:
        active = conn.execute(
            "SELECT 1 FROM immersao_serie_partidas p "
            "JOIN games g ON CAST(g.id AS TEXT) = CAST(p.game_id AS TEXT) "
            "WHERE CAST(p.serie_id AS TEXT) = ? "
            "AND CAST(g.status AS TEXT) IN ('active', 'waiting')",
            (_as_text(r['id']),)).fetchone()
        if not active:
            conn.execute(
                "UPDATE immersao_serie SET status = 'expired', "
                "updated_at = ? WHERE CAST(id AS TEXT) = ?",
                (_now_iso(), _as_text(r['id'])))


@immersao_bp.route('/imersao/jogar', methods=['GET'])
@rate_limit(max_requests=60, window_seconds=60)
def immersao_jogar():
    username = _user()
    with get_db() as conn:
        _expire_series(conn, username)
        rows = conn.execute(
            "SELECT * FROM immersao_serie "
            "WHERE CAST(criador AS TEXT) = ? "
            "OR (CAST(oponente_tipo AS TEXT) = 'amigo' "
            "AND CAST(oponente AS TEXT) = ?) "
            "ORDER BY CAST(updated_at AS TEXT) DESC LIMIT 10",
            (username, username)).fetchall()
        payload = {
            'series': [_series_payload(conn, r, username) for r in rows],
            'correspondencia': _sessions_payload(
                conn, username, kind='correspondencia'),
            'bots': _bots_payload(),
        }
    return jsonify(payload)


@immersao_bp.route('/imersao/serie', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def immersao_serie_criar():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    alvo = data.get('alvo')
    if alvo not in (2, 3):
        return _err('Série é melhor de 3 ou melhor de 5.')
    time_control = _valid_time_control(data.get('time_control'))
    if not time_control:
        return _err('Ritmo inválido.')
    tipo = data.get('tipo')
    now = _now()
    serie_id = secrets.token_urlsafe(18)
    if tipo == 'bot':
        bot_number = data.get('bot_number')
        if isinstance(bot_number, bool) \
                or not isinstance(bot_number, int) \
                or bot_number not in OFFICIAL_BOT_NAMES:
            return _err('Escolha um bot oficial.')
        oponente = str(bot_number)
        rating = OFFICIAL_BOT_RATINGS[bot_number]
        status = 'active'
    elif tipo == 'amigo':
        oponente = str(data.get('oponente') or '').strip()
        if not oponente or oponente == username or len(oponente) > 40:
            return _err('Informe o nick do amigo.')
        rating = 0
        status = 'pending'
        with get_db() as conn:
            exists = conn.execute(
                "SELECT 1 FROM users WHERE CAST(username AS TEXT) = ?",
                (oponente,)).fetchone()
            from core.db import block_between
            blocked = block_between(conn, username, oponente) \
                if exists else False
        if not exists:
            return _err('Jogador não encontrado.', 404)
        if blocked:
            return _err('Não foi possível convidar esse jogador.', 409)
    else:
        return _err('Tipo de série inválido.')
    with get_db() as conn:
        conn.execute(
            "INSERT INTO immersao_serie (id, criador, oponente_tipo, "
            "oponente, bot_rating, alvo, time_control, status, "
            "created_at, updated_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (serie_id, username, tipo, oponente, rating, alvo,
             time_control, status, now.isoformat(), now.isoformat(),
             (now + timedelta(days=7)).isoformat()))
        row = conn.execute("SELECT * FROM immersao_serie "
                           "WHERE CAST(id AS TEXT) = ?",
                           (serie_id,)).fetchone()
        payload = _series_payload(conn, row, username)
    return jsonify({'success': True, 'serie': payload})


def _series_row(conn, serie_id, username):
    row = conn.execute(
        "SELECT * FROM immersao_serie WHERE CAST(id AS TEXT) = ?",
        (serie_id,)).fetchone()
    if not row:
        return None
    row = dict(row)
    if username != _as_text(row['criador']) and not (
            _as_text(row['oponente_tipo']) == 'amigo'
            and username == _as_text(row['oponente'])):
        return None
    return row


@immersao_bp.route('/imersao/serie/<serie_id>/responder',
                   methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_serie_responder(serie_id):
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    with get_db() as conn:
        row = _series_row(conn, serie_id, username)
        if not row or _as_text(row['oponente_tipo']) != 'amigo' \
                or username != _as_text(row['oponente']):
            return _err('Convite não encontrado.', 404)
        if _as_text(row['status']) != 'pending':
            return _err('Esse convite já foi respondido.', 409)
        status = 'active' if data.get('aceitar') is True else 'recusada'
        now = _now()
        conn.execute(
            "UPDATE immersao_serie SET status = ?, updated_at = ?, "
            "expires_at = ? WHERE CAST(id AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'pending'",
            (status, now.isoformat(),
             (now + timedelta(days=7)).isoformat(), serie_id))
        fresh = conn.execute("SELECT * FROM immersao_serie "
                             "WHERE CAST(id AS TEXT) = ?",
                             (serie_id,)).fetchone()
        payload = _series_payload(conn, fresh, username)
    return jsonify({'success': True, 'serie': payload})


@immersao_bp.route('/imersao/serie/<serie_id>/proxima', methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_serie_proxima(serie_id):
    username = _user()
    with get_db() as conn:
        _expire_series(conn, username)
        row = _series_row(conn, serie_id, username)
        if not row:
            return _err('Série não encontrada.', 404)
        payload = _series_payload(conn, row, username)
    if payload['status'] != 'active':
        return _err('A série não está ativa.', 409)
    if payload['partida_ativa'] or payload['partida_aguardando']:
        return jsonify({'success': True, 'serie': payload,
                        'game_id': payload['partida_ativa']
                        or payload['partida_aguardando']})
    # Trava otimista: duas abas pedindo a próxima partida ao mesmo
    # tempo — só uma reivindica a vaga (updated_at muda).
    with get_db() as conn:
        claimed = conn.execute(
            "UPDATE immersao_serie SET updated_at = ? "
            "WHERE CAST(id AS TEXT) = ? "
            "AND CAST(updated_at AS TEXT) = ? "
            "AND CAST(status AS TEXT) = 'active'",
            (_now_iso(), serie_id, _as_text(row['updated_at'])))
        if claimed.rowcount < 1:
            return _err('A série mudou em outro aparelho. Recarregue.', 409)
    creator_color = payload['proxima_cor_criador']
    try:
        if payload['tipo'] == 'bot':
            if username != payload['criador']:
                return _err('Série não encontrada.', 404)
            number = payload['oponente_numero']
            initial, increment = parse_time_control(payload['time_control'])
            mode = categorize_time_control(initial, increment)
            # Igual à partida oficial fora da série: selo e Bermuda
            # pelas regras de sempre. Identidade canônica (volta 1):
            # oficial 1-11 entra como clássico 31-41 (liquida rating
            # Bermuda igual ao torneio); Capivara Carinhosa/Rei da Lagoa (12/13)
            # são amistosos: sem selo e sem classic_mode.
            oficial = 1 <= number <= 11
            game, error = _create_bot_game(
                username, fen=chess.STARTING_FEN,
                player_color=creator_color,
                bot_name=OFFICIAL_BOT_NAMES[number],
                bot_rating=OFFICIAL_BOT_RATINGS[number],
                time_control=payload['time_control'], restored=0,
                rated=1, bot_number=number,
                seal=BOT_SEAL_BY_NUMBER.get(number, '') if oficial else '',
                classic_mode=(mode if oficial and mode in CLASSIC_MODES
                              else ''),
                classic_bot_number=number + 30 if oficial else 0,
                treino_kind='serie', treino_meta={'serie_id': serie_id})
        else:
            my_color = creator_color if username == payload['criador'] \
                else ('black' if creator_color == 'white' else 'white')
            game, error = _create_friend_waiting(
                username, fen=chess.STARTING_FEN, creator_color=my_color,
                time_control=payload['time_control'],
                treino_kind='serie', treino_meta={'serie_id': serie_id})
    except _EngineBusy:
        return _err('O motor está ocupado agora. Tente de novo.', 503)
    if error:
        return _err(error, 409)
    now = _now()
    with get_db() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS n FROM immersao_serie_partidas "
            "WHERE CAST(serie_id AS TEXT) = ?", (serie_id,)).fetchone()
        conn.execute(
            "INSERT OR IGNORE INTO immersao_serie_partidas "
            "(serie_id, game_id, criador, ordem) VALUES (?, ?, ?, ?)",
            (serie_id, game['game_id'], payload['criador'],
             _safe_int(count['n'], 0) + 1))
        conn.execute(
            "UPDATE immersao_serie SET updated_at = ?, expires_at = ? "
            "WHERE CAST(id AS TEXT) = ?",
            (now.isoformat(), (now + timedelta(days=7)).isoformat(),
             serie_id))
        row = conn.execute("SELECT * FROM immersao_serie "
                           "WHERE CAST(id AS TEXT) = ?",
                           (serie_id,)).fetchone()
        payload = _series_payload(conn, row, username)
    return jsonify({'success': True, 'serie': payload, **game})


@immersao_bp.route('/imersao/serie/<serie_id>/abandonar',
                   methods=['POST'])
@rate_limit(max_requests=20, window_seconds=60)
def immersao_serie_abandonar(serie_id):
    username = _user()
    with get_db() as conn:
        row = _series_row(conn, serie_id, username)
        if not row:
            return _err('Série não encontrada.', 404)
        if _as_text(row['status']) not in ('active', 'pending'):
            return _err('A série já terminou.', 409)
        conn.execute(
            "UPDATE immersao_serie SET status = 'abandoned', "
            "updated_at = ? WHERE CAST(id AS TEXT) = ?",
            (_now_iso(), serie_id))
        fresh = conn.execute("SELECT * FROM immersao_serie "
                             "WHERE CAST(id AS TEXT) = ?",
                             (serie_id,)).fetchone()
        payload = _series_payload(conn, fresh, username)
    return jsonify({'success': True, 'serie': payload})


# -------------------------------------------------------- importar/exportar
@immersao_bp.route('/imersao/importar', methods=['POST'])
@rate_limit(max_requests=10, window_seconds=60)
def immersao_importar():
    username = _user()
    data = _json_dict(request.get_json(silent=True))
    try:
        parsed = parse_pgn(data.get('pgn'))
    except ValueError as exc:
        return _err(str(exc))
    # Anti-oráculo igual à posição: PGN que reproduz partida ativa
    # que vale algo não abre replay/análise no meio dela.
    from blueprints.game import _near_active_valuable
    board = chess.Board(parsed['fens'][-1])
    with get_db() as conn:
        if _near_active_valuable(conn, board):
            return _err('Essa partida está ativa valendo rating ou '
                        'título. Importe depois que terminar.', 409)
    release_request_db()
    session_id = secrets.token_urlsafe(18)
    now = _now()
    meta = {'headers': parsed['headers'], 'start_fen': parsed['start_fen'],
            'importado': True}
    history = [{'uci': u, 'san': s}
               for u, s in zip(parsed['ucis'], parsed['sans'])]
    with get_db() as conn:
        conn.execute(
            "INSERT INTO immersao_sessoes (id, username, kind, fen, "
            "history, meta, status, result, created_at, updated_at, "
            "expires_at) VALUES (?, ?, 'importado', ?, ?, ?, 'finished', "
            "?, ?, ?, ?)",
            (session_id, username, parsed['fens'][-1],
             json.dumps(history), json.dumps(meta), parsed['result'],
             now.isoformat(), now.isoformat(),
             (now + timedelta(days=365)).isoformat()))
    return jsonify({'success': True, 'id': session_id, 'importado': True,
                    **parsed})


@immersao_bp.route('/imersao/importado/<session_id>', methods=['GET'])
@rate_limit(max_requests=30, window_seconds=60)
def immersao_importado(session_id):
    username = _user()
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM immersao_sessoes WHERE CAST(id AS TEXT) = ? "
            "AND CAST(username AS TEXT) = ? "
            "AND CAST(kind AS TEXT) = 'importado'",
            (session_id, username)).fetchone()
    if not row:
        return _err('Partida importada não encontrada.', 404)
    meta = json.loads(row['meta'] or '{}')
    history = _history_list(row['history'])
    board = chess.Board(meta.get('start_fen') or chess.STARTING_FEN)
    fens = [board.fen()]
    for item in history:
        try:
            board.push(chess.Move.from_uci(item['uci']))
        except (ValueError, AssertionError, KeyError, TypeError):
            break
        fens.append(board.fen())
    return jsonify({'id': session_id, 'importado': True,
                    'headers': meta.get('headers') or {},
                    'sans': [h.get('san') for h in history],
                    'ucis': [h.get('uci') for h in history],
                    'fens': fens, 'result': _as_text(row['result'])})


@immersao_bp.route('/imersao/exportar', methods=['GET'])
@rate_limit(max_requests=10, window_seconds=60)
def immersao_exportar():
    username = _user()
    mes = (request.args.get('mes') or '').strip()
    import re as _re
    if not _re.fullmatch(r'\d{4}-\d{2}', mes):
        mes = server_today().strftime('%Y-%m')
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, white_user, black_user, history, winner, "
            "created_at FROM games "
            "WHERE (CAST(white_user AS TEXT) = ? "
            "OR CAST(black_user AS TEXT) = ?) "
            "AND substr(CAST(created_at AS TEXT), 1, 7) = ? "
            "ORDER BY CAST(created_at AS TEXT) ASC LIMIT 500",
            (username, username, mes)).fetchall()
        treinos = {}
        if rows:
            ids = [_as_text(r['id']) for r in rows]
            placeholders = ','.join('?' * len(ids))
            for t in conn.execute(
                    f"SELECT game_id, meta FROM immersao_treinos "
                    f"WHERE CAST(game_id AS TEXT) IN ({placeholders})",
                    ids).fetchall():
                try:
                    treinos[_as_text(t['game_id'])] = json.loads(
                        t['meta'] or '{}')
                except ValueError:
                    pass
    games = []
    for r in rows:
        history = _history_list(r['history'])
        day = _sp_day(r['created_at'])
        games.append({
            'white': _as_text(r['white_user']),
            'black': _as_text(r['black_user']),
            'winner': _as_text(r['winner']),
            'date': day.strftime('%Y.%m.%d') if day else '',
            'sans': [str(h.get('san')) for h in history
                     if isinstance(h, dict) and h.get('san')],
            'start_fen': (treinos.get(_as_text(r['id'])) or {}).get(
                'start_fen'),
        })
    body = build_pgn_export(games)
    return Response(body, mimetype='text/plain; charset=utf-8', headers={
        'Content-Disposition':
            f'attachment; filename="capybara-{mes}.pgn"'})
